"""Brainstorm C pilot: exact-constraint propose-verify-refine for structure elucidation.

Methods (all share the same proposer backbone; no cheminformatics tool is given to the LLM):
  direct      one greedy answer
  sc@N        N samples, majority vote on constitution (InChIKey-14), tie -> earliest
  bon@N       same N samples, one extra LLM call picks the best (text self-ranking, no tools)
  vfilter@N   same N samples, exact verifier filters inconsistent ones, LLM picks among survivors
  pvr(K,R)    propose K candidates; exact verifier writes a report per candidate; R refinement rounds
              replace inconsistent candidates; LLM picks among consistent survivors
  pvrF(K,R)   ablation: verifier reports only the formula check (no symmetry / integration checks)
  pvrS(K,R)   ablation: the "verifier" is the LLM itself asked to check each candidate in text

Usage: .venv/bin/python scripts/brainstorm_C/elucidate.py --dataset molpuzzle --model deepseek-flash \
          --methods direct,sc4,bon4,vfilter4,pvr --K 4 --R 2 --limit 234 --tag pilot
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "brainstorm_C"))

from chemharness.llm import LLM, extract_json  # noqa: E402
import specverify as sv  # noqa: E402

RAW = ROOT / "runs" / "raw" / "brainstorm_C"
RES = ROOT / "runs" / "results" / "brainstorm_C"
RAW.mkdir(parents=True, exist_ok=True)
RES.mkdir(parents=True, exist_ok=True)

# RMB per 1M tokens (in, out) for cost accounting (DeepSeek off-peak USD*7.2; Zhipu list prices)
PRICE_RMB = {
    "deepseek-flash": (0.15 * 7.2, 0.60 * 7.2),
    "deepseek-v4-pro": (0.66 * 7.2, 1.98 * 7.2),
    "glm-4.5-air": (0.8, 2.0),
    "glm-4.5": (2.0, 8.0),
    "glm-4.6": (2.0, 8.0),
    "glm-4.7": (2.0, 8.0),
    "glm-5": (4.0, 18.0),
    "glm-5.1": (4.0, 18.0),
    "glm-5.2": (4.0, 18.0),
}

SYSTEM = ("You are an expert organic chemist specialising in structure elucidation from spectroscopic data. "
          "You reason carefully about the degree of unsaturation, molecular symmetry (how many distinct carbon "
          "environments a structure would show), 1H integration patterns and multiplicities. "
          "Write SMILES carefully: correct element counts, ring closures and valences.")


def data_block(item: dict) -> str:
    parts = [f"Molecular formula: {item['formula']}"]
    if item.get("c13"):
        parts.append(f"13C NMR peak list: {item['c13']}")
    if item.get("h1"):
        parts.append(f"1H NMR peak list: {item['h1']}")
    for k, v in (item.get("extra") or {}).items():
        parts.append(f"{k.replace('_', ' ')}: {v}")
    return "\n".join(parts)



def exact_facts(item: dict) -> str:
    """Program-derived exact facts from the data (no interpretation): DBE, 13C peak count, 1H integration groups."""
    tf = sv.parse_formula(item["formula"])
    lines = [f"- Degree of unsaturation (DBE) from the formula: {sv.dbe_of(tf):g}."]
    c13 = sv.parse_c13(item.get("c13") or "")
    if c13:
        if item["simulated"] and all(n is not None for _, n in c13):
            lines.append(f"- 13C: {len(c13)} lines with carbon counts {sorted([n for _, n in c13], reverse=True)} (total {sum(n for _, n in c13)} C). "
                         f"Symmetry-equivalent carbons give one line, so the structure has exactly these equivalence classes.")
        else:
            n = len(set(round(v, 2) for v, _ in c13))
            lines.append(f"- 13C: {n} distinct lines for {tf.get('C', 0)} carbons => at least {tf.get('C', 0) - n} pairs of symmetry-equivalent carbons "
                         f"(or overlapping/missing lines); the structure cannot have fewer than {n} inequivalent carbons.")
    groups = sv.parse_h1(item.get("h1") or "")
    ints = [g["nH"] for g in groups if g["nH"] is not None]
    if ints:
        tot = sum(ints)
        lines.append(f"- 1H: integration groups {sorted(ints, reverse=True)} (sum {tot} H of {tf.get('H', 0)} in the formula"
                     + (f"; {tf.get('H', 0) - tot} H not integrated, e.g. exchangeable OH/NH)" if tf.get('H', 0) > tot else ")")
                     + ". Each group is one or more sets of equivalent protons; a 9H singlet means a tert-butyl, a 6H singlet two equivalent methyls, etc.")
    return "\n".join(lines)


def prompt_direct(item: dict, pre: bool = False) -> list[dict]:
    pre_block = ("\n\nExact facts computed by a program from the data (use them as hard constraints):\n" + exact_facts(item)) if pre else ""
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content":
             "Determine the structure of the unknown compound from the data below.\n\n" + data_block(item) + pre_block +
             "\n\nThink step by step but concisely (degree of unsaturation, fragments from shifts/multiplicities, "
             "symmetry implied by the number of 13C signals, assembly); keep the reasoning under 300 words. "
             'Then give the final answer on the last line as JSON: {"smiles": "<SMILES>"}'}]


def prompt_propose(item: dict, K: int) -> list[dict]:
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content":
             "Determine the structure of the unknown compound from the data below.\n\n" + data_block(item) +
             f"\n\nThink step by step but concisely (degree of unsaturation, fragments from shifts/multiplicities, "
             f"symmetry implied by the number of 13C signals, assembly); keep the reasoning under 300 words. Then propose {K} DISTINCT candidate structures "
             f"(most likely first; include plausible alternative connectivities/regiochemistry). Final line must be JSON: "
             '{"candidates": ["<SMILES>", ...]}'}]


def prompt_refine(K_new: int, reports: str, consistent: list[str]) -> str:
    keep = ("Candidates already CONSISTENT with every exact constraint (keep them unless you are sure they are wrong): "
            + ", ".join(f"`{c}`" for c in consistent) + "\n\n") if consistent else ""
    return ("An exact structure checker (RDKit; formula, number of distinct carbon environments from molecular symmetry, "
            "and feasibility of the 1H integration pattern) examined your candidates:\n\n" + reports + "\n\n" + keep +
            f"Propose {K_new} NEW distinct candidate structures that fix the flagged items (match the formula exactly, "
            f"have the right number of inequivalent carbons, and reproduce the integration pattern). Think briefly, then "
            'answer on the last line with JSON: {"candidates": ["<SMILES>", ...]} listing ONLY the new candidates.')


def prompt_pick(item: dict, cands: list[str], note: str) -> list[dict]:
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content":
             "Data for an unknown compound:\n\n" + data_block(item) + "\n\n" + note +
             "Candidate structures:\n" + "\n".join(f"{i+1}. {c}" for i, c in enumerate(cands)) +
             "\n\nWhich single candidate best explains the chemical shifts, multiplicities and integrations? Think briefly, "
             'then answer on the last line with JSON: {"smiles": "<the chosen SMILES copied exactly>"}'}]


def prompt_selfcheck(item: dict, cands: list[str]) -> list[dict]:
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content":
             "Data for an unknown compound:\n\n" + data_block(item) + "\n\nCandidate structures:\n" +
             "\n".join(f"{i+1}. {c}" for i, c in enumerate(cands)) +
             "\n\nFor EACH candidate, check without any software: (F) does its molecular formula match exactly? "
             "(C) how many distinct carbon environments does it have, and does that agree with the number of 13C signals? "
             "(H) do its hydrogen environments reproduce the observed integration pattern? Write one short paragraph per "
             "candidate ending with CONSISTENT or INCONSISTENT and the reason. Then a final line of JSON: "
             '{"consistent": [<1-based indices of CONSISTENT candidates>]}'}]


# ----------------------------------------------------------------------------- helpers
def parse_cands(text: str, key: str = "candidates") -> list[str]:
    js = extract_json(text)
    out: list[str] = []
    if js and isinstance(js.get(key), list):
        for c in js[key]:
            if isinstance(c, str):
                cs = sv.canon(c.strip())
                if cs and cs not in out:
                    out.append(cs)
    return out


def parse_single(text: str) -> str | None:
    js = extract_json(text)
    if js and isinstance(js.get("smiles"), str):
        return sv.canon(js["smiles"].strip())
    return None


def usage_of(res) -> tuple[int, int]:
    u = res.usage or {}
    return int(u.get("prompt_tokens", 0) or 0), int(u.get("completion_tokens", 0) or 0)


class Runner:
    def __init__(self, model: str, dataset: str, tag: str, K: int, R: int, temp: float, max_tokens: int = 2800):
        self.llm = LLM()
        self.model, self.dataset, self.tag, self.K, self.R, self.temp = model, dataset, tag, K, R, temp
        self.max_tokens = max_tokens

    def chat(self, messages, seed=0, temperature=None, max_tokens=None):
        t = self.temp if temperature is None else temperature
        res = self.llm.chat(self.model, messages, tag=f"bC_{self.dataset}_{self.tag}", seed=seed,
                            temperature=t, max_tokens=max_tokens or self.max_tokens)
        return res

    def verify(self, item, smi, mode="full") -> sv.Report:
        rep = sv.verify(smi, item["formula"], item.get("c13"), item.get("h1"), simulated=item["simulated"], use_shift=(mode == "shift"))
        if mode == "formula":
            ok = rep.formula_ok
            text = rep.text.split("\n")[0] + "\n" + next((l for l in rep.text.split("\n") if "[F]" in l), "") + \
                "\n  => " + ("CONSISTENT with the formula." if ok else "INCONSISTENT: fix the formula.")
            return sv.Report(ok, rep.formula_ok, True, True, text, rep.facts, rep.details)
        return rep

    # ---- sampling-based family: shares N samples
    def samples(self, item, N) -> list[dict]:
        out = []
        for s in range(N):
            res = self.chat(prompt_direct(item), seed=s + 1, temperature=self.temp)
            pin, pout = usage_of(res)
            out.append({"smiles": parse_single(res.text), "pin": pin, "pout": pout, "err": res.error})
        return out

    def pick(self, item, cands: list[str], note: str = "") -> tuple[str | None, int, int]:
        if len(cands) == 1:
            return cands[0], 0, 0
        if not cands:
            return None, 0, 0
        res = self.chat(prompt_pick(item, cands, note), seed=0, temperature=0.0)
        pin, pout = usage_of(res)
        chosen = parse_single(res.text)
        if chosen not in cands:
            # tolerate re-serialisation: match by constitution
            keys = {sv.inchikey14(c): c for c in cands}
            chosen = keys.get(sv.inchikey14(chosen) if chosen else None, cands[0])
        return chosen, pin, pout

    def run_pvr(self, item, mode: str = "full") -> dict:
        """mode in {'full','formula','self'}"""
        K, R = self.K, self.R
        pin_t = pout_t = 0
        res = self.chat(prompt_propose(item, K), seed=0)
        pin, pout = usage_of(res); pin_t += pin; pout_t += pout
        cands = parse_cands(res.text)
        pool: list[str] = list(cands)
        history = [{"role": "system", "content": SYSTEM},
                   {"role": "user", "content": prompt_propose(item, K)[1]["content"]},
                   {"role": "assistant", "content": res.text}]
        rounds = []
        consistent: list[str] = []
        status: dict[str, bool] = {}
        for r in range(R + 1):
            # verify current candidates
            reports = []
            if mode == "self":
                to_check = [c for c in cands if c not in status]
                if to_check:
                    sres = self.chat(prompt_selfcheck(item, to_check), seed=r, temperature=0.0)
                    pin, pout = usage_of(sres); pin_t += pin; pout_t += pout
                    js = extract_json(sres.text) or {}
                    idx = set(int(i) for i in (js.get("consistent") or []) if str(i).isdigit())
                    for i, c in enumerate(to_check, 1):
                        status[c] = i in idx
                    reports.append(sres.text)
            else:
                for c in cands:
                    if c not in status:
                        rep = self.verify(item, c, mode)
                        status[c] = rep.ok
                        reports.append(rep.text)
            consistent = [c for c in pool if status.get(c)]
            rounds.append({"round": r, "cands": cands, "n_consistent": len(consistent)})
            if r == R or not cands and r > 0 and not reports:
                break
            n_new = K - min(len(consistent), K - 1) if consistent else K
            if len(consistent) >= K:
                break
            history.append({"role": "user", "content": prompt_refine(n_new, "\n\n".join(reports) if reports else "(no parsable candidates were found; propose again)", consistent)})
            res = self.chat(history, seed=r + 1)
            pin, pout = usage_of(res); pin_t += pin; pout_t += pout
            history.append({"role": "assistant", "content": res.text})
            new = [c for c in parse_cands(res.text) if c not in pool]
            pool += new
            cands = new
        consistent = [c for c in pool if status.get(c)]
        if consistent:
            final, pin, pout = self.pick(item, consistent, "All candidates below satisfy the exact formula/symmetry/integration constraints.\n")
            fallback = False
        else:
            final, pin, pout = self.pick(item, pool[-K:] if pool else [], "No candidate satisfied every exact constraint; choose the least wrong.\n")
            fallback = True
        pin_t += pin; pout_t += pout
        return {"final": final, "pool": pool, "consistent": consistent, "fallback": fallback, "rounds": rounds,
                "pin": pin_t, "pout": pout_t}


    def self_check(self, item, cands: list[str]) -> tuple[list[str], int, int]:
        """Ablation: the LLM itself judges consistency in text (no tools)."""
        if not cands:
            return [], 0, 0
        res = self.chat(prompt_selfcheck(item, cands), seed=0, temperature=0.0)
        pin, pout = usage_of(res)
        js = extract_json(res.text) or {}
        idx = set(int(i) for i in (js.get("consistent") or []) if str(i).isdigit())
        return [c for i, c in enumerate(cands, 1) if i in idx], pin, pout

    def run_iso(self, item, sample_smiles: list[str | None], R: int, mode: str = "full") -> dict:
        """ISOCHRON v2: independent samples -> exact filter -> refine with reports only if nothing survives -> pick."""
        pin_t = pout_t = 0
        pool: list[str] = []
        for s in sample_smiles:
            if s and s not in pool:
                pool.append(s)
        status = {c: self.verify(item, c, mode).ok for c in pool}
        reports = [self.verify(item, c, mode).text for c in pool]
        consistent = [c for c in pool if status[c]]
        rounds_used = 0
        K = max(len(sample_smiles), 2)
        if not consistent:
            history = [{"role": "system", "content": SYSTEM},
                       {"role": "user", "content": prompt_propose(item, K)[1]["content"]},
                       {"role": "assistant", "content": json.dumps({"candidates": pool}) if pool else '{"candidates": []}'}]
            for r in range(R):
                history.append({"role": "user", "content": prompt_refine(K, "\n\n".join(reports) if reports else "(no parsable candidates were found; propose again)", consistent)})
                res = self.chat(history, seed=100 + r)
                pin, pout = usage_of(res); pin_t += pin; pout_t += pout
                history.append({"role": "assistant", "content": res.text})
                new = [c for c in parse_cands(res.text) if c not in pool]
                rounds_used += 1
                reports = []
                for c in new:
                    rep = self.verify(item, c, mode)
                    status[c] = rep.ok
                    reports.append(rep.text)
                pool += new
                consistent = [c for c in pool if status.get(c)]
                if consistent:
                    break
        if consistent:
            final, pin, pout = self.pick(item, consistent, "All candidates below satisfy the exact formula/symmetry/integration constraints.\n")
            fallback = False
        else:
            final, pin, pout = self.pick(item, pool[-K:] if pool else [], "No candidate satisfied every exact constraint; choose the least wrong.\n")
            fallback = True
        pin_t += pin; pout_t += pout
        return {"final": final, "pool": pool, "consistent": consistent, "fallback": fallback, "rounds_used": rounds_used,
                "pin": pin_t, "pout": pout_t}


def score(item, smi: str | None) -> dict:
    gold = item["smiles"]
    gk = sv.inchikey14(gold)
    gc = sv.canon(gold)
    ok = smi is not None
    return {"exact": bool(ok and sv.canon(smi) == gc), "constitution": bool(ok and sv.inchikey14(smi) == gk), "valid": ok}


def failure_class(item, smi: str | None) -> str:
    """Which exact constraint does a (wrong) answer violate? none = passes all exact checks but is still wrong."""
    if smi is None:
        return "invalid"
    rep = sv.verify(smi, item["formula"], item.get("c13"), item.get("h1"), simulated=item["simulated"])
    tags = []
    if not rep.formula_ok:
        tags.append("F")
    if not rep.c_ok:
        tags.append("C")
    if not rep.h_ok:
        tags.append("H")
    return "+".join(tags) if tags else "none"


def bootstrap_ci(a: np.ndarray, b: np.ndarray | None = None, n=2000, seed=0):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), size=(n, len(a)))
    if b is None:
        m = a[idx].mean(1)
    else:
        m = (a[idx] - b[idx]).mean(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True, choices=["molpuzzle", "molquest"])
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--methods", default="direct,sc4,bon4,vfilter4,pvr")
    ap.add_argument("--K", type=int, default=4)
    ap.add_argument("--R", type=int, default=2)
    ap.add_argument("--temp", type=float, default=0.8)
    ap.add_argument("--limit", type=int, default=50)
    ap.add_argument("--max_heavy", type=int, default=32)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--tag", default="pilot")
    ap.add_argument("--max_tokens", type=int, default=2800)
    args = ap.parse_args()

    if args.dataset == "molpuzzle":
        items = sv.load_molpuzzle(ROOT / "data/raw/molpuzzle/Stage3.json")
    else:
        items = sv.load_molquest(ROOT / "data/raw/molquest/molecules_260201.json")
        items = [it for it in items if sv.graph_facts(it["smiles"]).n_heavy <= args.max_heavy and it.get("c13") and it.get("h1")]
    rng = random.Random(args.seed)
    rng.shuffle(items)
    items = items[:args.limit]
    methods = args.methods.split(",")
    runner = Runner(args.model, args.dataset, args.tag, args.K, args.R, args.temp, args.max_tokens)
    workers = args.workers or (24 if args.model.startswith("deepseek") else 3)
    N = max([int(m[2:]) for m in methods if m.startswith("sc")] + [int(m[3:]) for m in methods if m.startswith("bon")] +
            [int(m[7:]) for m in methods if m.startswith("vfilter")] + [int(m[3:]) for m in methods if m.startswith("iso") and m[3:].isdigit()]
            + [int(m[3:]) for m in methods if m[:3] in ("vfF", "vfS", "vfX")] + [int(m[4:]) for m in methods if m.startswith("isoX")] + [0])

    def work(item):
        rec = {"id": item["id"], "gold": item["smiles"], "formula": item["formula"], "n_heavy": sv.graph_facts(item["smiles"]).n_heavy,
               "chiral": sv.graph_facts(item["smiles"]).chiral, "methods": {}}
        if "direct" in methods:
            res = runner.chat(prompt_direct(item), seed=0, temperature=0.0)
            pin, pout = usage_of(res)
            smi = parse_single(res.text)
            rec["methods"]["direct"] = {"final": smi, "pin": pin, "pout": pout, "fail": failure_class(item, smi), **score(item, smi)}
        if "pre" in methods:
            res = runner.chat(prompt_direct(item, pre=True), seed=0, temperature=0.0)
            pin, pout = usage_of(res)
            smi = parse_single(res.text)
            rec["methods"]["pre"] = {"final": smi, "pin": pin, "pout": pout, "fail": failure_class(item, smi), **score(item, smi)}
        if "prevf4" in methods:
            samp_p = []
            for s_ in range(4):
                res = runner.chat(prompt_direct(item, pre=True), seed=s_ + 1, temperature=runner.temp)
                pin, pout = usage_of(res)
                samp_p.append({"smiles": parse_single(res.text), "pin": pin, "pout": pout})
            v = []
            for s_ in samp_p:
                if s_["smiles"] and s_["smiles"] not in v:
                    v.append(s_["smiles"])
            cons = [c for c in v if runner.verify(item, c).ok]
            gk = sv.inchikey14(item["smiles"])
            if cons:
                final, qi, qo = runner.pick(item, cons, "All candidates below satisfy the exact formula/symmetry/integration constraints.\n"); fb = False
            else:
                final, qi, qo = runner.pick(item, v, "No candidate satisfied every exact constraint; choose the least wrong.\n"); fb = True
            rec["methods"]["prevf4"] = {"final": final, "pin": sum(x["pin"] for x in samp_p) + qi, "pout": sum(x["pout"] for x in samp_p) + qo,
                                        "n_consistent": len(cons), "fallback": fb, "pool_recall": any(sv.inchikey14(c) == gk for c in v),
                                        "truth_in_consistent": any(sv.inchikey14(c) == gk for c in cons), **score(item, final)}
        if N:
            samp = runner.samples(item, N)
            pin = sum(s["pin"] for s in samp); pout = sum(s["pout"] for s in samp)
            smis = [s["smiles"] for s in samp]
            valid = [s for s in smis if s]
            keys = [sv.inchikey14(s) for s in valid]
            rec["samples"] = smis
            for m in methods:
                if m.startswith("sc"):
                    n = int(m[2:])
                    v = [s for s in smis[:n] if s]
                    if v:
                        cnt = Counter(sv.inchikey14(s) for s in v)
                        best = max(cnt.items(), key=lambda kv: (kv[1], -[sv.inchikey14(s) for s in v].index(kv[0])))[0]
                        final = next(s for s in v if sv.inchikey14(s) == best)
                    else:
                        final = None
                    p_in = sum(s["pin"] for s in samp[:n]); p_out = sum(s["pout"] for s in samp[:n])
                    rec["methods"][m] = {"final": final, "pin": p_in, "pout": p_out, "pool_recall": any(k == sv.inchikey14(item["smiles"]) for k in [sv.inchikey14(s) for s in v]), **score(item, final)}
                if m.startswith("bon"):
                    n = int(m[3:])
                    v = []
                    for s in smis[:n]:
                        if s and s not in v:
                            v.append(s)
                    final, qi, qo = runner.pick(item, v)
                    p_in = sum(s["pin"] for s in samp[:n]) + qi; p_out = sum(s["pout"] for s in samp[:n]) + qo
                    rec["methods"][m] = {"final": final, "pin": p_in, "pout": p_out, "n_distinct": len(v), **score(item, final)}
                if m.startswith("vfilter"):
                    n = int(m[7:])
                    v = []
                    for s in smis[:n]:
                        if s and s not in v:
                            v.append(s)
                    cons = [s for s in v if runner.verify(item, s).ok]
                    if cons:
                        final, qi, qo = runner.pick(item, cons, "All candidates below satisfy the exact formula/symmetry/integration constraints.\n")
                        fb = False
                    else:
                        final, qi, qo = runner.pick(item, v, "No candidate satisfied every exact constraint; choose the least wrong.\n")
                        fb = True
                    p_in = sum(s["pin"] for s in samp[:n]) + qi; p_out = sum(s["pout"] for s in samp[:n]) + qo
                    rec["methods"][m] = {"final": final, "pin": p_in, "pout": p_out, "n_consistent": len(cons), "fallback": fb,
                                         "truth_in_consistent": any(sv.inchikey14(c) == sv.inchikey14(item["smiles"]) for c in cons), **score(item, final)}
                if m.startswith("iso") and m[3:].isdigit():
                    n = int(m[3:])
                    out = runner.run_iso(item, smis[:n], runner.R)
                    gk = sv.inchikey14(item["smiles"])
                    out["pool_recall"] = any(sv.inchikey14(c) == gk for c in out["pool"])
                    out["truth_in_consistent"] = any(sv.inchikey14(c) == gk for c in out["consistent"])
                    out["n_consistent"] = len(out["consistent"]); out["pool_size"] = len(out["pool"])
                    out["pin"] += sum(s["pin"] for s in samp[:n]); out["pout"] += sum(s["pout"] for s in samp[:n])
                    out.update(score(item, out["final"]))
                    out["fail"] = failure_class(item, out["final"]) if not out["constitution"] else "correct"
                    rec["methods"][m] = out
                if m[:3] in ("vfF", "vfS", "vfX"):
                    n = int(m[3:])
                    v = []
                    for s in smis[:n]:
                        if s and s not in v:
                            v.append(s)
                    qi0 = qo0 = 0
                    if m[:3] == "vfS":
                        cons, qi0, qo0 = runner.self_check(item, v)
                    else:
                        mode = {"vfF": "formula", "vfX": "shift"}[m[:3]]
                        cons = [s for s in v if runner.verify(item, s, mode).ok]
                    if cons:
                        final, qi, qo = runner.pick(item, cons, "All candidates below satisfy the exact formula/symmetry/integration constraints.\n")
                        fb = False
                    else:
                        final, qi, qo = runner.pick(item, v, "No candidate satisfied every exact constraint; choose the least wrong.\n")
                        fb = True
                    p_in = sum(s["pin"] for s in samp[:n]) + qi + qi0; p_out = sum(s["pout"] for s in samp[:n]) + qo + qo0
                    rec["methods"][m] = {"final": final, "pin": p_in, "pout": p_out, "n_consistent": len(cons), "fallback": fb,
                                         "truth_in_consistent": any(sv.inchikey14(c) == sv.inchikey14(item["smiles"]) for c in cons), **score(item, final)}
                if m.startswith("isoX"):
                    n = int(m[4:])
                    out = runner.run_iso(item, smis[:n], runner.R, mode="shift")
                    gk = sv.inchikey14(item["smiles"])
                    out["pool_recall"] = any(sv.inchikey14(c) == gk for c in out["pool"])
                    out["truth_in_consistent"] = any(sv.inchikey14(c) == gk for c in out["consistent"])
                    out["n_consistent"] = len(out["consistent"]); out["pool_size"] = len(out["pool"])
                    out["pin"] += sum(s["pin"] for s in samp[:n]); out["pout"] += sum(s["pout"] for s in samp[:n])
                    out.update(score(item, out["final"]))
                    out["fail"] = failure_class(item, out["final"]) if not out["constitution"] else "correct"
                    rec["methods"][m] = out
        for m in methods:
            if m in ("pvr", "pvrF", "pvrS"):
                mode = {"pvr": "full", "pvrF": "formula", "pvrS": "self"}[m]
                out = runner.run_pvr(item, mode)
                gk = sv.inchikey14(item["smiles"])
                out["pool_recall"] = any(sv.inchikey14(c) == gk for c in out["pool"])
                out["pool_size"] = len(out["pool"])
                out["n_consistent"] = len(out["consistent"])
                out.update(score(item, out["final"]))
                out["fail"] = failure_class(item, out["final"]) if not out["constitution"] else "correct"
                rec["methods"][m] = out
        return rec

    t0 = time.time()
    recs = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(work, it) for it in items]
        for i, f in enumerate(as_completed(futs), 1):
            try:
                recs.append(f.result())
            except Exception as e:  # noqa: BLE001
                print("ERR", repr(e), file=sys.stderr)
            if i % 20 == 0 or i == len(items):
                print(f"  {i}/{len(items)} done, {time.time()-t0:.0f}s", file=sys.stderr)
    recs.sort(key=lambda r: r["id"])
    out_raw = RAW / f"{args.dataset}_{args.model}_{args.tag}.jsonl"
    with open(out_raw, "w") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # ---- summary
    price = PRICE_RMB.get(args.model.split(":")[0], (0, 0))
    summ = {"dataset": args.dataset, "model": args.model, "n": len(recs), "K": args.K, "R": args.R, "temp": args.temp, "methods": {}}
    ms = [m for m in methods if all(m in r["methods"] for r in recs)]
    arrs = {}
    for m in ms:
        ex_ = np.array([r["methods"][m]["exact"] for r in recs], float)
        co = np.array([r["methods"][m]["constitution"] for r in recs], float)
        arrs[m] = (ex_, co)
        pin = sum(r["methods"][m]["pin"] for r in recs); pout = sum(r["methods"][m]["pout"] for r in recs)
        d = {"exact": float(ex_.mean()), "exact_ci": bootstrap_ci(ex_), "constitution": float(co.mean()), "constitution_ci": bootstrap_ci(co),
             "tokens_in_per_item": pin / len(recs), "tokens_out_per_item": pout / len(recs),
             "cost_rmb_total": (pin * price[0] + pout * price[1]) / 1e6}
        for k in ("pool_recall", "fallback"):
            vals = [r["methods"][m].get(k) for r in recs if k in r["methods"][m]]
            if vals:
                d[k] = float(np.mean([bool(v) for v in vals]))
        if m in ("direct", "pvr", "pvrF", "pvrS"):
            d["failure_classes_of_wrong"] = dict(Counter(r["methods"][m].get("fail", "?") for r in recs if not r["methods"][m]["constitution"]))
        summ["methods"][m] = d
    if "direct" in arrs:
        for m in ms:
            if m != "direct":
                summ["methods"][m]["delta_constitution_vs_direct"] = float(arrs[m][1].mean() - arrs["direct"][1].mean())
                summ["methods"][m]["delta_constitution_ci"] = bootstrap_ci(arrs[m][1], arrs["direct"][1])
                summ["methods"][m]["delta_exact_vs_direct"] = float(arrs[m][0].mean() - arrs["direct"][0].mean())
                summ["methods"][m]["delta_exact_ci"] = bootstrap_ci(arrs[m][0], arrs["direct"][0])
    out_sum = RES / f"{args.dataset}_{args.model}_{args.tag}.json"
    json.dump(summ, open(out_sum, "w"), indent=1)
    print(json.dumps(summ, indent=1))
    print("raw:", out_raw, "\nsummary:", out_sum)


if __name__ == "__main__":
    main()

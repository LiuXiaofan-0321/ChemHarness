"""LLM mechanistic-role annotations: for each table and factor, "which elementary step does this factor mainly act on,
and which substrate feature does that step depend on?"

The model sees only the reaction class, the factor names and the substrate list (names / SMILES), plus the list of
substrate attributes that vary between campaigns (so that its answer can be turned into a routing). No yields, no
condition levels, no results. 3 samples per (model, table) at temperature 0.7; the per-factor attribute is the
majority (plurality, ties broken by sample order and flagged).
Models: gpt-6.2-sol, gpt-6-luna (OpenAI-compatible relay; max 2 concurrent requests, max_tokens 8000) and glm-4.7.
Tags mr_role_<TABLE>. Writes runs/results/mech_role/llm_roles/<model>__<TABLE>.json.
Usage: .venv/bin/python -I scripts/mech_role/elicit_roles.py --models gpt-6.2-sol gpt-6-luna glm-4.7 --tables ...
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tables as T  # noqa: E402
from chemharness.llm import LLM, extract_json  # noqa: E402

OUTDIR = T.OUT / "llm_roles"
N_SAMPLES, TEMP = 3, 0.7

FACTOR_TEXT = {
    ("SUZUKI", "ligand"): "ligand (phosphine ligand on Pd)", ("SUZUKI", "base"): "base", ("SUZUKI", "solvent"): "solvent",
    ("BH", "ligand"): "ligand (biaryl phosphine on Pd)", ("BH", "base"): "base (organic superbase)",
    ("BH", "additive"): "additive (substituted isoxazole)",
    ("AMIDE", "activator"): "activator (coupling reagent)", ("AMIDE", "base"): "base (organic amine base)",
    ("AMIDE", "solvent"): "solvent",
    ("DEOXYF", "fluoride"): "sulfonyl fluoride reagent", ("DEOXYF", "base"): "base (amidine / guanidine / phosphazene)",
    ("ARYL", "ligand"): "phosphine ligand on Pd",
}

SYSTEM = "You are an expert physical organic and organometallic chemist. Reply with one JSON object only."

TEMPLATE = """A set of high-throughput screening campaigns was run for one reaction on the same grid of reaction conditions. The campaigns differ only in the substrate(s) listed below.

Reaction class: {reaction}

Condition factors varied in every campaign:
{factors}

Substrates (each campaign uses {combo}):
{subs}

Substrate attributes that differ between campaigns:
{attrs}

Question. For each condition factor: which elementary step of the reaction mechanism does this factor mainly act on, and which substrate feature does that step depend on? Then pick the ONE attribute from the list above that best captures that substrate feature, or "none" if the step depends on no substrate feature that differs between these campaigns.

Return exactly this JSON object and nothing else:
{{{keys}}}"""


def messages(table: str) -> list[dict]:
    cs = T.load(table)
    facs = cs[0].factors
    subs = T.unique_substrates(cs)
    sub_lines = []
    for comp, lst in subs.items():
        sub_lines.append(f"{comp.replace('_', ' ')}s ({len(lst)}):")
        for nm, smi in lst:
            sub_lines.append(f"  - {nm}: {smi}" if nm != smi else f"  - {smi}")
    combo = " and ".join(f"one {c.replace('_', ' ')}" for c in subs)
    if table == "SUZUKI":
        combo += "; all 12 combinations were run"
    elif table == "ARYL":
        combo += "; all 64 combinations were run"
    attrs = "\n".join(f"- {k}: {v}" for k, v in T.ATTRS[table].items())
    opts = "|".join(list(T.ATTRS[table]) + ["none"])
    keys = ", ".join(f'"{f}": {{"step": "<elementary step>", "substrate_feature": "<feature, free text>", '
                     f'"attribute": "<{opts}>", "reason": "<one sentence>"}}' for f in facs)
    user = TEMPLATE.format(reaction=T.REACTION[table], factors="\n".join(f"- {f}: {FACTOR_TEXT[(table, f)]}" for f in facs),
                           combo=combo, subs="\n".join(sub_lines), attrs=attrs, keys=keys)
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def parse(d: dict | None, table: str) -> dict | None:
    if not isinstance(d, dict):
        return None
    out = {}
    allowed = set(T.ATTRS[table]) | {"none"}
    for f in T.FACTORS[table]:
        v = d.get(f)
        if not isinstance(v, dict):
            return None
        a = str(v.get("attribute", "")).strip()
        a = a if a in allowed else a.lower()
        if a not in allowed:
            return None
        out[f] = {"step": str(v.get("step", "")), "substrate_feature": str(v.get("substrate_feature", "")),
                  "attribute": a, "reason": str(v.get("reason", ""))}
    return out


def majority(parsed: list[dict]) -> dict:
    out = {}
    ok = [p for p in parsed if p]
    for f in (ok[0] if ok else {}):
        votes = [p[f]["attribute"] for p in ok]
        cnt = Counter(votes)
        top = max(cnt.values())
        winner = next(v for v in votes if cnt[v] == top)          # tie -> first sample's choice among the tied
        steps = [p[f]["step"] for p in ok if p[f]["attribute"] == winner]
        out[f] = {"attribute": winner, "votes": dict(cnt), "n_valid": len(ok), "majority": top >= 2,
                  "step": steps[0] if steps else ""}
    return out


def mt(model: str) -> int:
    return 8000 if model.startswith("gpt-") else 3000


def run_model(model: str, tables: list[str], log) -> None:
    llm = LLM()
    workers = 2 if model.startswith("gpt-") else 3
    for tb in tables:
        msgs = messages(tb)
        jobs = [dict(messages=msgs, tag=f"mr_role_{tb}", max_tokens=mt(model), temperature=TEMP, seed=s)
                for s in range(N_SAMPLES)]
        t0 = time.time()
        rs = llm.batch(model, jobs, workers=workers)
        parsed = [parse(extract_json(r.text), tb) for r in rs]
        rec = {"model": model, "table": tb, "temperature": TEMP, "n_samples": N_SAMPLES, "messages": msgs,
               "samples": [{"text": r.text, "error": r.error, "cached": r.cached, "usage": r.usage,
                            "model_reported": r.model_reported, "parsed": p} for r, p in zip(rs, parsed)],
               "majority": majority(parsed)}
        OUTDIR.mkdir(parents=True, exist_ok=True)
        (OUTDIR / f"{model}__{tb}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False))
        errs = [r.error for r in rs if r.error]
        log(f"{model} {tb}: valid {sum(p is not None for p in parsed)}/{N_SAMPLES} errors {errs[:1]} "
            f"routing { {f: v['attribute'] for f, v in rec['majority'].items()} } ({time.time() - t0:.0f}s)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["gpt-6.2-sol", "gpt-6-luna", "glm-4.7"])
    ap.add_argument("--tables", nargs="+", default=list(T.TABLES))
    ap.add_argument("--print-prompt", default=None)
    a = ap.parse_args()
    if a.print_prompt:
        for m in messages(a.print_prompt):
            print(f"--- {m['role']}\n{m['content']}")
        return
    lock = threading.Lock()

    def log(s):
        with lock:
            print(time.strftime("%H:%M:%S"), s, flush=True)

    gpt = [m for m in a.models if m.startswith("gpt-")]
    other = [m for m in a.models if not m.startswith("gpt-")]
    # GPT models one after another (max 2 concurrent relay requests in total); other providers in parallel
    th = [threading.Thread(target=lambda: [run_model(m, a.tables, log) for m in gpt])]
    th += [threading.Thread(target=run_model, args=(m, a.tables, log)) for m in other]
    for t in th:
        t.start()
    for t in th:
        t.join()
    log("STAGE elicit-done")


if __name__ == "__main__":
    main()

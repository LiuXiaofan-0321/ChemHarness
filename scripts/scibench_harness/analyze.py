"""Compute-matched comparison on SciBench chemistry: accuracy (229 and 223 versions), calls / tokens / cost per
item, paired item-level bootstrap CIs against direct CoT, ablations and the error-class breakdown.

Usage: python scripts/scibench_harness/analyze.py --models glm-4.7 glm-4.5-air
Writes runs/results/scibench_harness/results.json and tables.md
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sbh import RAW, RES, isclose, load_e6_arm, load_version, read_jsonl, score  # noqa: E402
from run_harness import HARD, final_value  # noqa: E402

from chemharness.llm import PRICES  # noqa: E402

CNY_PER_USD = 7.2
VERSIONS = ("v229", "v223")


def price_cny(model: str) -> tuple[float, float]:
    p = PRICES.get(("zhipu", model)) or PRICES.get(("deepseek", model)) or (0.0, 0.0)
    return p[0] * CNY_PER_USD, p[1] * CNY_PER_USD


# ------------------------------------------------------------------ arms: (key, run) -> {pred, calls, in, out}
def arm_e6(model: str, arm: str) -> dict[int, dict[str, dict]]:
    recs = load_e6_arm(model, arm)
    out: dict[int, dict] = {}
    for (k, s), r in recs.items():
        out.setdefault(s, {})[k] = {"pred": r.get("pred"), "calls": 1, "in": r["usage"].get("in") or 0, "out": r["usage"].get("out") or 0}
    return out


def sc_vote(preds):
    vals = [p for p in preds if p is not None]
    if not vals:
        return None
    best, bestn = None, -1
    for v in vals:
        n = sum(1 for w in vals if isclose(v, w))
        if n > bestn:
            best, bestn = v, n
    return best


def arm_sc(model: str, n: int, seeds_per_run: list[list[int]]) -> dict[int, dict]:
    recs = {}
    for r in read_jsonl(RAW / model / "sc.jsonl"):
        if not r.get("error"):
            recs[(r["key"], r["seed"])] = r
    for r in load_e6_arm(model, "sc").values():
        recs.setdefault((r["key"], r["seed"]), r)
    out = {}
    for s, seeds in enumerate(seeds_per_run):
        d = {}
        keys = {k for k, _ in recs}
        for k in keys:
            rs = [recs.get((k, x)) for x in seeds]
            rs = [r for r in rs if r]
            if len(rs) < len(seeds):
                continue
            d[k] = {"pred": sc_vote([r.get("pred") for r in rs]), "calls": len(rs),
                    "in": sum(r["usage"].get("in") or 0 for r in rs), "out": sum(r["usage"].get("out") or 0 for r in rs)}
        if d:
            out[s] = d
    return out


def arm_stream(model: str, fname: str) -> dict[int, dict]:
    """Records from <fname> plus any per-seed files <stem>_s*.jsonl (runs produced in parallel processes)."""
    out = {}
    recs = list(read_jsonl(RAW / model / fname))
    for extra in sorted((RAW / model).glob(fname.replace(".jsonl", "_s*.jsonl"))):
        recs.extend(read_jsonl(extra))
    for r in recs:
        if any(c.get("error") for c in r["calls"]):
            continue  # API failures (account outage) are not model failures
        out.setdefault(r["seed"], {})[r["key"]] = {
            "pred": r.get("pred"), "calls": len(r["calls"]),
            "in": sum(c["usage"]["in"] for c in r["calls"]), "out": sum(c["usage"]["out"] for c in r["calls"]),
            "extra": {k: r.get(k) for k in ("agree", "admitted", "n_retrieved", "score", "nl_pred", "pot_pred")}}
    return out


def harness_arms(model: str, fname: str) -> dict[str, dict[int, dict]]:
    """All harness variants from one record file (no extra calls)."""
    recs = read_jsonl(RAW / model / fname)
    arms: dict[str, dict[int, dict]] = {}

    def put(name, s, k, pred, calls, tin, tout, extra=None):
        arms.setdefault(name, {}).setdefault(s, {})[k] = {"pred": pred, "calls": calls, "in": tin, "out": tout, "extra": extra or {}}

    for r in recs:
        k, s = r["key"], r["seed"]
        a0 = r.get("attempt0") or {}
        if a0.get("error"):
            continue
        d = r.get("direct_pred")
        usage = {c["stage"]: c["usage"] for c in r["calls"]}
        u0 = usage.get("attempt0", {"in": 0, "out": 0})
        u1 = usage.get("repair1")
        u2 = usage.get("repair2")
        c1 = 1 + (1 if u1 else 0)
        c2 = 1 + (1 if u2 else 0)
        i1, o1 = u0["in"] + (u1["in"] if u1 else 0), u0["out"] + (u1["out"] if u1 else 0)
        i2, o2 = u0["in"] + (u2["in"] if u2 else 0), u0["out"] + (u2["out"] if u2 else 0)
        dr = next((x for x in r["calls"] if x["stage"] == "attempt0"), None)
        # direct call tokens are counted for the cross-check arms (they consume the CoT answer)
        v0 = (a0.get("trusted") or {}).get("value")
        h1 = final_value(r, "repair1")
        h2 = final_value(r, "repair2")
        put("H1 structure+checks+repair", s, k, h1, c1, i1, o1, {"a0_fail": (a0.get("trusted") or {}).get("failures", []),
                                                               "tab": a0.get("n_tabulated", 0), "kind": a0.get("kind")})
        put("H1 + fallback to CoT", s, k, h1 if h1 is not None else d, c1, i1, o1)
        put("H2 = H1 + CoT cross-check", s, k, h2, c2, i2, o2)
        put("H2 + fallback to CoT", s, k, h2 if h2 is not None else d, c2, i2, o2)
        # ablations
        put("abl: no repair (attempt0 only)", s, k, v0, 1, u0["in"], u0["out"])
        put("abl: no sign rule", s, k, final_value(r, "repair1", "trusted", "value_nosign"), c1, i1, o1)
        hard0 = any(f in HARD for f in (a0.get("trusted") or {}).get("failures", []))
        put("abl: no magnitude check", s, k, h1 if hard0 else v0, 1 + (1 if hard0 and u1 else 0), i1 if hard0 else u0["in"], o1 if hard0 else u0["out"])
        put("abl: values from the model", s, k, final_value(r, "repair1", "model", "value"), c1, i1, o1)
        est = (r.get("repair1") or a0).get("estimate") if r.get("repair1") and not r["repair1"].get("error") else a0.get("estimate")
        put("abl: model's own estimate (no evaluation)", s, k, est, c1, i1, o1)
        put("abl: no sign rule + values from model", s, k, final_value(r, "repair1", "model", "value_nosign"), c1, i1, o1)
    return arms


# ------------------------------------------------------------------ scoring
def acc_matrix(arm: dict[int, dict], items) -> np.ndarray | None:
    """runs x items boolean (NaN where missing)."""
    runs = sorted(arm)
    if not runs:
        return None
    M = np.full((len(runs), len(items)), np.nan)
    for ri, s in enumerate(runs):
        for j, it in enumerate(items):
            r = arm[s].get(it.key)
            if r is not None:
                M[ri, j] = float(score(r["pred"], it))
    return M


def paired_boot(a: np.ndarray, b: np.ndarray, n=4000, seed=0):
    """Paired item-level bootstrap CI of mean(a-b) in percentage points; a, b are per-item accuracies (run means)."""
    rng = np.random.default_rng(seed)
    d = a - b
    idx = rng.integers(0, len(d), size=(n, len(d)))
    m = d[idx].mean(axis=1) * 100
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def summarize(name: str, arm: dict[int, dict], items_by_v: dict, model: str, ref_item_acc: dict) -> dict:
    pin, pout = price_cny(model)
    out = {"arm": name, "runs": len(arm)}
    for v, items in items_by_v.items():
        M = acc_matrix(arm, items)
        if M is None:
            continue
        cov = np.mean(~np.isnan(M))
        per_run = np.nanmean(M, axis=1) * 100
        item_acc = np.nanmean(M, axis=0)
        mask = ~np.isnan(item_acc)          # items this arm covers (partial runs): paired comparison on these only
        item_acc = np.where(mask, item_acc, 0.0)
        rec = {"acc_mean": float(per_run.mean()), "acc_sd": float(per_run.std(ddof=1)) if len(per_run) > 1 else 0.0,
               "acc_runs": [float(x) for x in per_run], "coverage": float(cov), "n": len(items), "n_covered": int(mask.sum())}
        if ref_item_acc.get(v) is not None and mask.any():
            lo, hi = paired_boot(item_acc[mask], ref_item_acc[v][mask])
            rec["delta_vs_direct"] = float((item_acc[mask] - ref_item_acc[v][mask]).mean() * 100)
            rec["direct_on_covered"] = float(ref_item_acc[v][mask].mean() * 100)
            rec["ci95"] = [lo, hi]
        rec["_item_acc"] = item_acc
        out[v] = rec
    # compute per item (all runs, union prompts)
    calls, tin, tout, n = 0, 0, 0, 0
    for s in arm:
        for k, r in arm[s].items():
            calls += r["calls"]; tin += r["in"]; tout += r["out"]; n += 1
    if n:
        out["calls_per_item"] = calls / n
        out["tokens_in_per_item"] = tin / n
        out["tokens_out_per_item"] = tout / n
        out["cny_per_item"] = (tin * pin + tout * pout) / 1e6 / n
        out["total_cny"] = (tin * pin + tout * pout) / 1e6
    return out


def error_classes(arm: dict[int, dict], items) -> dict:
    """Per-run average counts of wrong answers by class (v229 items): sign flip, power-of-ten, 5-15% off, other, no answer."""
    cat = {"sign": 0, "pow10": 0, "5-15%": 0, "genuine": 0, "none": 0}
    runs = sorted(arm)
    for s in runs:
        for it in items:
            r = arm[s].get(it.key)
            if r is None:
                continue
            a = r["pred"]
            if a is None:
                cat["none"] += 1
                continue
            if score(a, it):
                continue
            g = it.gold
            ratio = abs(a / g) if (a and g) else None
            if isclose(-a, g) or (it.pow10 and isclose(-a, it.answer_number)):
                cat["sign"] += 1
            elif ratio and round(math.log10(ratio)) != 0 and abs(math.log10(ratio) - round(math.log10(ratio))) < 0.03:
                cat["pow10"] += 1
            elif ratio and abs(a / g - 1) < 0.15:
                cat["5-15%"] += 1
            else:
                cat["genuine"] += 1
    return {k: v / max(1, len(runs)) for k, v in cat.items()}


def harness_diagnostics(model: str, fname: str, items229) -> dict:
    recs = read_jsonl(RAW / model / fname)
    keys229 = {it.key for it in items229}
    recs = [r for r in recs if r["key"] in keys229 and not (r.get("attempt0") or {}).get("error")]
    n = len(recs)
    if not n:
        return {}
    fails = {}
    for r in recs:
        for f in (r["attempt0"].get("trusted") or {}).get("failures", []):
            fails[f] = fails.get(f, 0) + 1
    a0_ok = sum(1 for r in recs if (r["attempt0"].get("trusted") or {}).get("value") is not None)
    rep = [r for r in recs if r.get("repair1") and not r["repair1"].get("error")]
    rep_ok = sum(1 for r in rep if (r["repair1"].get("trusted") or {}).get("value") is not None)
    flips = sum(1 for r in recs if (r["attempt0"].get("trusted") or {}).get("sign_flipped"))
    autof = sum(1 for r in recs if r["attempt0"].get("autofilled"))
    soft_unit = sum(1 for r in recs if "requested_unit_inconsistent" in (r["attempt0"].get("trusted") or {}).get("failures", []))
    tab = sum(1 for r in recs if (r["attempt0"].get("n_tabulated") or 0) > 0)
    kinds = {}
    for r in recs:
        kd = r["attempt0"].get("kind") or "?"
        kinds[kd] = kinds.get(kd, 0) + 1
    return {"records": n, "attempt0_failures_per_record": {k: v / n for k, v in sorted(fails.items(), key=lambda x: -x[1])},
            "attempt0_has_value": a0_ok / n, "repair1_called": len(rep) / n, "repair1_recovered": rep_ok / max(1, len(rep)),
            "sign_rule_applied": flips / n, "uses_tabulated_data": tab / n, "constants_autofilled": autof / n,
            "requested_unit_inconsistent": soft_unit / n, "kinds": {k: v / n for k, v in kinds.items()}}


def fmt(rec, v):
    if v not in rec:
        return "–"
    r = rec[v]
    s = f"{r['acc_mean']:.1f}"
    if rec["runs"] > 1:
        s += f" ± {r['acc_sd']:.1f}"
    if "ci95" in r:
        s += f" ({r['delta_vs_direct']:+.1f} [{r['ci95'][0]:+.1f}, {r['ci95'][1]:+.1f}])"
    if r["coverage"] < 0.999:
        s += f" [{r['n_covered']} items; direct on same {r.get('direct_on_covered', 0):.1f}]"
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["glm-4.7"])
    args = ap.parse_args()
    items_by_v = {v: load_version(v) for v in VERSIONS}
    results, md = {}, []
    md.append("# SciBench chemistry: structure harness vs. baselines and competitor memories\n")
    md.append("Accuracy in % (mean ± sd over runs); in parentheses the paired item-level difference to direct CoT with a 95% bootstrap CI. "
              "Calls / tokens / cost are per item, averaged over runs. Prices: Zhipu list prices (CNY per 1M tokens).\n")
    for model in args.models:
        arms: dict[str, dict[int, dict]] = {}
        arms["direct CoT (T=0)"] = arm_e6(model, "direct")
        arms["PoT (T=0, sandbox)"] = arm_e6(model, "pot")
        sc2 = arm_sc(model, 2, [[100, 101]])
        if sc2:
            arms["self-consistency @2 (T=0.7; tie -> first sample)"] = sc2
        sc = arm_sc(model, 3, [[100, 101, 102], [103, 104, 105]])
        if sc:
            arms["self-consistency @3 (T=0.7)"] = sc
        sc5 = arm_sc(model, 5, [[100, 101, 102, 103, 104]])
        if sc5:
            arms["self-consistency @5 (T=0.7)"] = sc5
        dual = arm_stream(model, "dual.jsonl")
        if dual:
            arms["dual-stream memory (ICLR'27 re-impl.)"] = dual
        ca = arm_stream(model, "chemagent.jsonl")
        if ca:
            arms["ChemAgent-style memory (ICLR'25 re-impl.)"] = ca
        arms.update(harness_arms(model, "harness_base.jsonl"))
        for name, a in harness_arms(model, "harness_tmpl.jsonl").items():
            if name.startswith("H1 ") or name.startswith("H2 "):
                arms[name.replace("H1", "H1+template memory").replace("H2", "H2+template memory")] = a
        # null baseline (no LLM)
        from run_baselines import null_baseline
        from sbh import prompt_units
        P = prompt_units()
        arms["abl: no LLM structure (last number in text)"] = {0: {k: {"pred": null_baseline(P[k]["text"]), "calls": 0, "in": 0, "out": 0} for k in P}}

        ref = {}
        for v, items in items_by_v.items():
            M = acc_matrix(arms["direct CoT (T=0)"], items)
            ia = np.nanmean(M, axis=0)
            ref[v] = np.where(np.isnan(ia), 0.0, ia)
        summ = {name: summarize(name, a, items_by_v, model, ref) for name, a in arms.items() if a}
        res_m = {"arms": {}, "error_classes_v229": {}, "harness_diagnostics": harness_diagnostics(model, "harness_base.jsonl", items_by_v["v229"])}
        for name, s in summ.items():
            res_m["arms"][name] = {k: ({kk: vv for kk, vv in v.items() if kk != "_item_acc"} if isinstance(v, dict) else v)
                                   for k, v in s.items()}
        for name in arms:
            if arms[name]:
                res_m["error_classes_v229"][name] = error_classes(arms[name], items_by_v["v229"])
        # dual-stream admission stats
        if dual:
            adm = [(r["extra"]["agree"], score(r["pred"], it)) for s in dual for it in items_by_v["v229"] for r in [dual[s].get(it.key)] if r]
            n_adm = sum(1 for a, _ in adm if a)
            res_m["dual_admission"] = {"admitted_frac": n_adm / max(1, len(adm)), "admitted_precision": sum(1 for a, c in adm if a and c) / max(1, n_adm)}
        if ca:
            adm = [(r["extra"]["admitted"], score(r["pred"], it)) for s in ca for it in items_by_v["v229"] for r in [ca[s].get(it.key)] if r]
            n_adm = sum(1 for a, _ in adm if a)
            res_m["chemagent_admission"] = {"admitted_frac": n_adm / max(1, len(adm)), "admitted_precision": sum(1 for a, c in adm if a and c) / max(1, n_adm)}
        # ablation: structure written without a derivation first (prompt v1, partial run) vs v2 on the same (key, run) pairs
        v1 = harness_arms(model, "harness_v1_noreason.jsonl")
        if v1:
            v2 = arms["H1 structure+checks+repair"]
            sub = {}
            for v, items in items_by_v.items():
                a = b = n = 0
                for sd in v1["H1 structure+checks+repair"]:
                    for k, r in v1["H1 structure+checks+repair"][sd].items():
                        it = next((x for x in items if x.key == k), None)
                        r2 = v2.get(sd, {}).get(k)
                        if it is None or r2 is None:
                            continue
                        n += 1; a += score(r["pred"], it); b += score(r2["pred"], it)
                if n:
                    sub[v] = {"n_pairs": n, "acc_v1_no_derivation": 100 * a / n, "acc_v2_derivation_first": 100 * b / n}
            res_m["ablation_no_derivation_subset"] = sub
        results[model] = res_m

        md.append(f"\n## {model}\n")
        md.append("| arm | runs | 229-item acc | 223-item acc | calls/item | tok in/out per item | CNY/item |")
        md.append("| --- | --- | --- | --- | --- | --- | --- |")
        for name, s in summ.items():
            md.append(f"| {name} | {s['runs']} | {fmt(s, 'v229')} | {fmt(s, 'v223')} | {s.get('calls_per_item', 0):.2f} | "
                      f"{s.get('tokens_in_per_item', 0):.0f} / {s.get('tokens_out_per_item', 0):.0f} | {s.get('cny_per_item', 0):.4f} |")
        md.append("\n### Error classes (229 items, wrong answers per run)\n")
        md.append("| arm | sign flip | power of ten | 5–15% off | genuine | no answer | total wrong |")
        md.append("| --- | --- | --- | --- | --- | --- | --- |")
        for name, ec in res_m["error_classes_v229"].items():
            md.append(f"| {name} | {ec['sign']:.1f} | {ec['pow10']:.1f} | {ec['5-15%']:.1f} | {ec['genuine']:.1f} | {ec['none']:.1f} | {sum(ec.values()):.1f} |")
        hd = res_m["harness_diagnostics"]
        if hd:
            md.append("\n### Harness diagnostics (229 items, all runs)\n")
            md.append(f"- records {hd['records']}; attempt0 evaluates to a value: {hd['attempt0_has_value']*100:.1f}%; repair called: {hd['repair1_called']*100:.1f}%; "
                      f"repair recovers a value: {hd['repair1_recovered']*100:.1f}%; sign rule applied: {hd['sign_rule_applied']*100:.1f}%; "
                      f"structures using model-recalled tabulated data: {hd['uses_tabulated_data']*100:.1f}%; constants auto-filled from the catalogue: "
                      f"{hd['constants_autofilled']*100:.1f}%; dataset unit inconsistent with result (reported in declared unit): {hd['requested_unit_inconsistent']*100:.1f}%")
            md.append("- attempt0 failure types per record: " + ", ".join(f"{k} {v*100:.1f}%" for k, v in hd["attempt0_failures_per_record"].items()))
            md.append("- declared kinds: " + ", ".join(f"{k} {v*100:.1f}%" for k, v in hd["kinds"].items()))
        if res_m.get("ablation_no_derivation_subset"):
            for v, d in res_m["ablation_no_derivation_subset"].items():
                md.append(f"- ablation (prompt without derivation, {v}, {d['n_pairs']} paired item-runs): no-derivation structure {d['acc_v1_no_derivation']:.1f}% vs derivation-first {d['acc_v2_derivation_first']:.1f}%")
        if "dual_admission" in res_m:
            da = res_m["dual_admission"]
            md.append(f"\n- dual-stream: admitted {da['admitted_frac']*100:.1f}% of items, admitted precision {da['admitted_precision']*100:.1f}%")
        if "chemagent_admission" in res_m:
            da = res_m["chemagent_admission"]
            md.append(f"- ChemAgent-style: self-admitted {da['admitted_frac']*100:.1f}% of items, admitted precision {da['admitted_precision']*100:.1f}%")
    RES.mkdir(parents=True, exist_ok=True)
    (RES / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False, default=float))
    (RES / "tables.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()

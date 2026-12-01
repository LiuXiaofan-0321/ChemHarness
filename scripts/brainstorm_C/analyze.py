"""Aggregate brainstorm_C raw records into tables: accuracy (+bootstrap CI), paired deltas vs direct,
token cost, failure classes of wrong answers, PVR diagnostics, size bins, cross-backbone shared errors.

Usage: .venv/bin/python scripts/brainstorm_C/analyze.py runs/raw/brainstorm_C/molpuzzle_deepseek-flash_main.jsonl [more.jsonl]
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "brainstorm_C"))
import specverify as sv  # noqa: E402

PRICE_RMB = {"deepseek-flash": (0.15 * 7.2, 0.60 * 7.2), "deepseek-v4-pro": (0.66 * 7.2, 1.98 * 7.2),
             "glm-4.5-air": (0.8, 2.0), "glm-4.5": (2.0, 8.0), "glm-4.7": (2.0, 8.0), "glm-5": (4.0, 18.0),
             "glm-5.1": (4.0, 18.0), "glm-5.2": (4.0, 18.0), "glm-5.3": (4.0, 18.0)}
ORDER = ["direct", "pre", "prevf4", "sc4", "sc8", "bon4", "bon8", "vfilter4", "vfilter8", "vfF4", "vfS4", "vfX4", "iso4", "isoX4", "pvr", "pvrF", "pvrS"]
LABEL = {"direct": "direct (1 greedy)", "sc4": "self-consistency@4", "bon4": "best-of-4 + LLM self-rank",
         "vfilter4": "4 samples + exact filter (F,C,H) + LLM pick", "sc8": "self-consistency@8", "bon8": "best-of-8 + LLM self-rank",
         "vfilter8": "8 samples + exact filter (F,C,H) + LLM pick", "vfF4": "ablation: 4 samples + formula-only filter + pick",
         "vfS4": "ablation: 4 samples + LLM self-check filter + pick", "vfX4": "4 samples + exact filter (F,C,H + 13C shift windows) + pick",
         "isoX4": "ISOCHRON v2 with shift windows", "pre": "direct + program-derived exact facts in prompt",
         "prevf4": "4 samples with exact facts + exact filter + pick", "iso4": "ISOCHRON v2 (4 samples → filter → refine if none survive → pick)", "pvr": "ISOCHRON PVR (K=4,R=2)",
         "pvrF": "ablation: formula-only verifier", "pvrS": "ablation: LLM self-check as verifier"}


def ci(a, b=None, n=4000, seed=0):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), size=(n, len(a)))
    m = a[idx].mean(1) if b is None else (a[idx] - b[idx]).mean(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def load(path):
    recs = [json.loads(l) for l in open(path)]
    name = Path(path).stem  # dataset_model_tag
    ds, model, tag = name.split("_", 2)
    return ds, model, tag, recs


def table(ds, model, recs):
    price = PRICE_RMB.get(model.split(":")[0], (0, 0))
    methods = [m for m in ORDER if all(m in r["methods"] for r in recs)]
    # drop items where any arm hit an API error (no tokens and no answer) so that all arms are compared on the same clean subset
    def errored(r):
        return any((r["methods"][m].get("final") is None and r["methods"][m].get("pin", 1) == 0) for m in methods)
    n_err = sum(1 for r in recs if errored(r))
    if n_err:
        recs = [r for r in recs if not errored(r)]
        print(f"(dropped {n_err} items with failed API calls in at least one arm; stats on the remaining {len(recs)})")
    base = np.array([r["methods"]["direct"]["constitution"] for r in recs], float) if "direct" in methods else None
    base_ex = np.array([r["methods"]["direct"]["exact"] for r in recs], float) if "direct" in methods else None
    lines = [f"### {ds} · {model} · n={len(recs)}", "",
             "| method | constitution acc (95% CI) | exact (isomeric) acc | Δ constitution vs direct (paired 95% CI) | tokens in/out per item | RMB per item |",
             "|---|---|---|---|---|---|"]
    for m in methods:
        co = np.array([r["methods"][m]["constitution"] for r in recs], float)
        ex = np.array([r["methods"][m]["exact"] for r in recs], float)
        pin = np.mean([r["methods"][m]["pin"] for r in recs]); pout = np.mean([r["methods"][m]["pout"] for r in recs])
        cost = (pin * price[0] + pout * price[1]) / 1e6
        lo, hi = ci(co)
        d = ""
        if base is not None and m != "direct":
            dlo, dhi = ci(co, base)
            d = f"{(co.mean()-base.mean())*100:+.1f} [{dlo*100:+.1f}, {dhi*100:+.1f}]"
        lines.append(f"| {LABEL.get(m, m)} | {co.mean()*100:.1f} [{lo*100:.1f}, {hi*100:.1f}] | {ex.mean()*100:.1f} | {d} | {pin:.0f} / {pout:.0f} | {cost:.3f} |")
    lines.append("")
    # failure classes
    for m in ("direct", "pre", "pvr"):
        if m in methods:
            wrong = [r for r in recs if not r["methods"][m]["constitution"]]
            fc = Counter(r["methods"][m].get("fail", "?") for r in wrong)
            # recompute for pvr (fail field is 'correct' when right)
            if m in ("pvr",):
                fc = Counter()
                for r in wrong:
                    smi = r["methods"][m]["final"]
                    fc[classify(r, smi, ds)] += 1
            tot = len(wrong)
            viol = sum(v for k, v in fc.items() if k not in ("none",))
            lines.append(f"- **{LABEL[m]}**: {tot} wrong of {len(recs)}; wrong answers violating an exact constraint: "
                         f"{viol}/{tot} ({(viol/tot*100 if tot else 0):.0f}%). Classes: " +
                         ", ".join(f"{k}={v}" for k, v in sorted(fc.items(), key=lambda kv: -kv[1])) +
                         "  (F=formula, C=13C environment count, H=1H integration feasibility, none=passes all exact checks but wrong, invalid=no parsable SMILES)")
    # pvr diagnostics
    if "pvr" in methods:
        pr = np.mean([r["methods"]["pvr"]["pool_recall"] for r in recs])
        fb = np.mean([r["methods"]["pvr"]["fallback"] for r in recs])
        ps = np.mean([r["methods"]["pvr"]["pool_size"] for r in recs])
        nc = np.mean([r["methods"]["pvr"]["n_consistent"] for r in recs])
        # truth proposed in round 0 vs later
        r0 = later = 0
        for r in recs:
            gk = sv.inchikey14(r["gold"])
            rounds = r["methods"]["pvr"]["rounds"]
            in0 = any(sv.inchikey14(c) == gk for c in rounds[0]["cands"]) if rounds else False
            inl = any(sv.inchikey14(c) == gk for rd in rounds[1:] for c in rd["cands"])
            r0 += in0; later += (inl and not in0)
        lines.append(f"- **PVR diagnostics**: pool recall (truth proposed in any round) {pr*100:.1f}% (round 0: {r0/len(recs)*100:.1f}%, "
                     f"recovered by refinement: {later/len(recs)*100:+.1f} pp); mean pool {ps:.1f}, mean #consistent {nc:.1f}; "
                     f"fallback (no consistent candidate) {fb*100:.1f}%.")
        # accuracy conditional on consistency
        cons_right = sum(1 for r in recs if r["methods"]["pvr"]["n_consistent"] > 0 and r["methods"]["pvr"]["constitution"])
        cons_n = sum(1 for r in recs if r["methods"]["pvr"]["n_consistent"] > 0)
        lines.append(f"- accuracy when ≥1 consistent candidate exists: {cons_right}/{cons_n} = {(cons_right/cons_n*100 if cons_n else 0):.1f}%; "
                     f"when none: {sum(1 for r in recs if r['methods']['pvr']['n_consistent']==0 and r['methods']['pvr']['constitution'])}/{len(recs)-cons_n}.")
    for m in ("vfilter4", "vfilter8", "vfF4", "vfS4", "vfX4", "iso4", "isoX4", "prevf4"):
        if m in methods and "truth_in_consistent" in recs[0]["methods"][m]:
            tic = [r for r in recs if r["methods"][m].get("truth_in_consistent")]
            right = sum(1 for r in tic if r["methods"][m]["constitution"])
            fb = np.mean([r["methods"][m]["fallback"] for r in recs])
            nc = np.mean([r["methods"][m]["n_consistent"] for r in recs])
            extra = ""
            if m.startswith("iso"):
                extra = f"; refinement triggered on {sum(1 for r in recs if r['methods'][m]['rounds_used']>0)} items, pool recall {np.mean([r['methods'][m]['pool_recall'] for r in recs])*100:.1f}%"
            lines.append(f"- **{LABEL[m]}**: truth among consistent candidates in {len(tic)}/{len(recs)} items (oracle ceiling {len(tic)/len(recs)*100:.1f}%); "
                         f"LLM pick correct in {right}/{len(tic)} of those; mean #consistent {nc:.1f}; fallback {fb*100:.1f}%{extra}.")
    if "sc4" in methods:
        pr = np.mean([r["methods"]["sc4"].get("pool_recall", False) for r in recs])
        lines.append(f"- self-consistency@4 pool recall (truth among the 4 samples): {pr*100:.1f}%.")
    # size bins
    bins = [(0, 10), (11, 15), (16, 20), (21, 40)]
    rows = []
    for lo, hi in bins:
        sub = [r for r in recs if lo <= r["n_heavy"] <= hi]
        if not sub:
            continue
        cells = [f"{np.mean([r['methods'][m]['constitution'] for r in sub])*100:.0f}" for m in methods]
        rows.append(f"| {lo}–{hi} heavy atoms (n={len(sub)}) | " + " | ".join(cells) + " |")
    if rows:
        lines += ["", "| size | " + " | ".join(methods) + " |", "|---|" + "---|" * len(methods)] + rows
    lines.append("")
    return "\n".join(lines)


def classify(r, smi, ds):
    if smi is None:
        return "invalid"
    item = {"formula": r["formula"], "simulated": ds == "molpuzzle"}
    # need spectra: reload datasets lazily
    data = DATA[ds].get(r["id"])
    if data is None:
        return "?"
    rep = sv.verify(smi, data["formula"], data.get("c13"), data.get("h1"), simulated=data["simulated"])
    tags = [t for t, ok in (("F", rep.formula_ok), ("C", rep.c_ok), ("H", rep.h_ok)) if not ok]
    return "+".join(tags) if tags else "none"


ROOT = Path(__file__).resolve().parents[2]
DATA = {}


def shared_errors(runs):
    """Cross-backbone: do different backbones fail on the same items under direct, and are those failures constraint-violations?"""
    by_ds = defaultdict(dict)
    for ds, model, tag, recs in runs:
        if "direct" in recs[0]["methods"]:
            by_ds[ds][model] = {r["id"]: r for r in recs}
    out = []
    for ds, models in by_ds.items():
        names = list(models)
        if len(names) < 2:
            continue
        common = set.intersection(*(set(models[m]) for m in names))
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = names[i], names[j]
                wa = {k for k in common if not models[a][k]["methods"]["direct"]["constitution"]}
                wb = {k for k in common if not models[b][k]["methods"]["direct"]["constitution"]}
                both = wa & wb
                exp = len(wa) * len(wb) / max(len(common), 1)
                viol_both = sum(1 for k in both if models[a][k]["methods"]["direct"].get("fail") not in ("none",) or models[b][k]["methods"]["direct"].get("fail") not in ("none",))
                same_wrong = sum(1 for k in both if models[a][k]["methods"]["direct"]["final"] and models[b][k]["methods"]["direct"]["final"]
                                 and sv.inchikey14(models[a][k]["methods"]["direct"]["final"]) == sv.inchikey14(models[b][k]["methods"]["direct"]["final"]))
                pvr_fix = sum(1 for k in both if "pvr" in models[a][k]["methods"] and models[a][k]["methods"]["pvr"]["constitution"])
                out.append(f"- {ds}: {a} wrong {len(wa)}/{len(common)}, {b} wrong {len(wb)}/{len(common)}; both wrong {len(both)} "
                           f"(expected if independent {exp:.1f}); of the shared failures {viol_both} violate an exact constraint in at least one model, "
                           f"{same_wrong} pick the same wrong constitution; ISOCHRON({a}) fixes {pvr_fix}/{len(both)} of the shared failures.")
    return "\n".join(out)


def main():
    DATA["molpuzzle"] = {d["id"]: d for d in sv.load_molpuzzle(ROOT / "data/raw/molpuzzle/Stage3.json")}
    DATA["molquest"] = {d["id"]: d for d in sv.load_molquest(ROOT / "data/raw/molquest/molecules_260201.json")}
    runs = [load(p) for p in sys.argv[1:]]
    for ds, model, tag, recs in runs:
        print(table(ds, model, recs))
    se = shared_errors(runs)
    if se:
        print("### Cross-backbone shared errors (direct answers)\n" + se + "\n")


if __name__ == "__main__":
    main()

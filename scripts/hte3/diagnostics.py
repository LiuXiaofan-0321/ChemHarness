"""Why does (or doesn't) factor-routed transfer help on a table? Three diagnostics, no LLM.

1. Additivity: R^2 of a main-effects-only (one-hot, OLS) model of relative yield within each campaign, and of the
   main effects + all two-factor interactions model. Low additive R^2 = the harness's main-effect prior cannot carry
   the structure that matters.
2. Cross-campaign agreement of per-factor main effects (Pearson r over levels), split by whether the two campaigns
   share each attribute (what DataLearnedStructure sees with all campaigns as sources).
3. A full-condition transfer prior (mean centred relative yield of the same condition in the other campaigns, uniform
   weights) run through the packaged SequentialPlanner (loco, 10 seeds) — a diagnostic of what interaction-carrying
   transfer could give; it is not part of the harness's FactorRoutedTransfer.
Writes runs/results/hte3/diagnostics.json and diagnostics.md.
Usage: .venv/bin/python -I scripts/hte3/diagnostics.py
"""
from __future__ import annotations

import itertools
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hte3_data as D  # noqa: E402
from eval_harness import OUT, boot, summ, fmt  # noqa: E402
from chemharness.acquire import SequentialPlanner  # noqa: E402
from chemharness.memory import main_effects  # noqa: E402


def onehot(c, pairs=False):
    cols = []
    for f in c.factors:
        for lv in sorted({next(iter(x[f])) for x in c.cands}):
            cols.append([1.0 if next(iter(x[f])) == lv else 0.0 for x in c.cands])
    if pairs:
        for f1, f2 in itertools.combinations(c.factors, 2):
            l1 = sorted({next(iter(x[f1])) for x in c.cands})
            l2 = sorted({next(iter(x[f2])) for x in c.cands})
            for a in l1:
                for b in l2:
                    cols.append([1.0 if (next(iter(x[f1])) == a and next(iter(x[f2])) == b) else 0.0 for x in c.cands])
    return np.array(cols).T


def r2(X, y):
    X = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    return float(1 - res.var() / y.var())


def table_diag(table):
    cs = D.load_table(table)
    attrs = D.TABLE_ATTRS[table]
    out = {"additive_r2": {}, "pairwise_r2": {}}
    for c in cs:
        out["additive_r2"][c.name] = r2(onehot(c), c.rel)
        out["pairwise_r2"][c.name] = r2(onehot(c, pairs=True), c.rel)
    effs = {c.name: main_effects(c.source().observations, c.factors) for c in cs}
    agree = {}
    for f in cs[0].factors:
        rs = defaultdict(list)
        allr = []
        for c1, c2 in itertools.combinations(cs, 2):
            e1, e2 = effs[c1.name][f], effs[c2.name][f]
            lv = [x for x in e1 if x in e2]
            r = float(np.corrcoef([e1[x] for x in lv], [e2[x] for x in lv])[0, 1])
            allr.append(r)
            for a in attrs:
                rs[(a, c1.attrs[a] == c2.attrs[a])].append(r)
        agree[f] = {"all": float(np.mean(allr))}
        for a in attrs:
            agree[f][a] = {"same": float(np.mean(rs[(a, True)])) if rs[(a, True)] else None,
                           "diff": float(np.mean(rs[(a, False)])) if rs[(a, False)] else None,
                           "n_same": len(rs[(a, True)]), "n_diff": len(rs[(a, False)])}
    out["main_effect_agreement"] = agree
    # full-condition uniform transfer through the packaged planner (diagnostic)
    per = {}
    for t in cs:
        S = [c for c in cs if c.name != t.name]
        maps = [{x: r - s.rel.mean() for x, r in zip(s.cands, s.rel)} for s in S]
        p = np.array([np.mean([m[x] for m in maps if x in m]) if any(x in m for m in maps) else 0.0 for x in t.cands])
        rel = t.rel
        rs = []
        for seed in range(10):
            tr = SequentialPlanner(t.cands, alpha=10.0, seed=seed).run(p, lambda j: float(rel[j]), budget=20)
            rs.append(summ(tr.values))
        per[t.name] = {k: float(np.mean([r[k] for r in rs])) for k in rs[0]}
    out["full_uniform_loco"] = {"per_campaign": per, "steps": boot([v["steps"] for v in per.values()]),
                                "best5": boot([v["best5"] for v in per.values()])}
    return out


def main():
    res = {tb: table_diag(tb) for tb in ("AMIDE", "SUZUKI", "BH")}
    (OUT / "diagnostics.json").write_text(json.dumps(res, indent=1))
    L = ["# hte3 diagnostics (scripts/hte3/diagnostics.py)", ""]
    L.append("| table | additive R² (mean, min–max) | + two-factor interactions R² | full-condition uniform transfer, loco steps [CI] |")
    L.append("|---|---|---|---|")
    for tb, r in res.items():
        a = np.array(list(r["additive_r2"].values()))
        p = np.array(list(r["pairwise_r2"].values()))
        L.append(f"| {tb} | {a.mean():.2f} ({a.min():.2f}–{a.max():.2f}) | {p.mean():.2f} ({p.min():.2f}–{p.max():.2f}) | "
                 f"{fmt(r['full_uniform_loco']['steps'])} |")
    for tb, r in res.items():
        L.append(f"\n## {tb}: mean Pearson r of per-factor main effects between campaign pairs (same / different attribute value)\n")
        attrs = D.TABLE_ATTRS[tb]
        L.append("| factor | all pairs | " + " | ".join(attrs) + " |")
        L.append("|---|---|" + "---|" * len(attrs))
        for f, v in r["main_effect_agreement"].items():
            cells = []
            for a in attrs:
                s, d = v[a]["same"], v[a]["diff"]
                cells.append(f"{s:.2f} / {d:.2f}" if s is not None and d is not None else "–")
            L.append(f"| {f} | {v['all']:.2f} | " + " | ".join(cells) + " |")
    (OUT / "diagnostics.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()

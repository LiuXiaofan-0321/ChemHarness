"""Exploratory pooled comparison over all five held-out tables (H1, H2, H3, K, C).

Not pre-registered: the per-table numbers come from the frozen runs (holdout.json, contextual.json, holdout_v2/rows.json);
this script only pools them. Equal-weight mean over tables; 95 % CI from a stratified bootstrap over targets within tables
(4,000 resamples). Writes runs/results/heldout_pooled/pooled.{json,md}.
"""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
H = json.load(open(ROOT / "runs/results/arcgp/holdout.json"))["tables"]
C = json.load(open(ROOT / "runs/results/arcgp/contextual.json"))["holdout"]["rows"]
N = json.load(open(ROOT / "runs/results/holdout_v2/rows.json"))["rows"]
TABLES = ["H1", "H2", "H3", "K", "C"]


def arms(tb):
    out = {}
    rows = N[tb] if tb in N else H[tb]["rows"]
    for r in rows:
        for a, v in r["res"].items():
            out.setdefault("cgp" if a == "contextual_gp" else a, {})[r["target"]] = v["steps"]
    if tb not in N:
        out["cgp"] = {r["target"]: r["steps"] for r in C[tb]}
    return out


D = {tb: arms(tb) for tb in TABLES}
PAIRS = [("v3", "cgp"), ("v3", "rgpe"), ("v3", "mtgp"), ("v3", "uniform"), ("cgp", "rgpe"), ("cgp", "mtgp"), ("cgp", "uniform")]
rng = np.random.default_rng(20261203)
res, md = {}, ["# Exploratory: all five held-out tables pooled (not pre-registered)", "",
               "Mean steps to 95 %; d = left − right per table [95 % target-bootstrap CI]; pooled = equal-weight mean over tables "
               "[stratified bootstrap]. Lower is better.", "",
               "| pair | " + " | ".join(TABLES) + " | pooled |", "|---|" + "---|" * (len(TABLES) + 1)]
means = {tb: {a: float(np.mean(list(D[tb][a].values()))) for a in ("v3", "cgp", "rgpe", "mtgp", "uniform", "cold")} for tb in TABLES}
for a, b in PAIRS:
    diffs = {}
    for tb in TABLES:
        t = sorted(set(D[tb][a]) & set(D[tb][b]))
        diffs[tb] = np.array([D[tb][a][x] - D[tb][b][x] for x in t])
    boots = np.zeros((4000, len(TABLES)))
    for j, tb in enumerate(TABLES):
        v = diffs[tb]
        boots[:, j] = v[rng.integers(0, len(v), (4000, len(v)))].mean(1)
    cells, per = [], {}
    for j, tb in enumerate(TABLES):
        lo, hi = np.percentile(boots[:, j], [2.5, 97.5])
        per[tb] = [float(diffs[tb].mean()), float(lo), float(hi)]
        cells.append(f"{diffs[tb].mean():+.2f} [{lo:+.2f}, {hi:+.2f}]")
    pm = boots.mean(1)
    pooled = [float(np.mean([diffs[tb].mean() for tb in TABLES])), *map(float, np.percentile(pm, [2.5, 97.5]))]
    res[f"{a}-{b}"] = {"per_table": per, "pooled": pooled}
    md.append(f"| {a} − {b} | " + " | ".join(cells) + f" | **{pooled[0]:+.2f} [{pooled[1]:+.2f}, {pooled[2]:+.2f}]** |")
md += ["", "Mean steps: " + "; ".join(f"{tb}: " + ", ".join(f"{a} {m:.2f}" for a, m in means[tb].items()) for tb in TABLES)]
out = ROOT / "runs/results/heldout_pooled"
json.dump({"means": means, "pairs": res}, open(out / "pooled.json", "w"), indent=1)
(out / "pooled.md").write_text("\n".join(md) + "\n")
print("\n".join(md))

"""Diagnostic for experiment 2: how well does the LLM attribute-value similarity match the data?
Empirical value similarity for axis a, attribute q, values (u, v): mean Spearman of the axis-a profiles of
campaign pairs that differ ONLY in attribute q (u vs v) and agree on every other elicited attribute.
(Uses all campaigns; this is an evaluation diagnostic, never an input to any method.)
Reports, per model/variant/table, the Pearson correlation between LLM and empirical similarities over all
(axis, attribute, value pair) cells, and the empirical matrix itself.
Usage: .venv/bin/python -I scripts/brainstorm_B/valsim_truth.py > runs/results/brainstorm_B/valsim_truth_v6.md
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hte_data as H  # noqa: E402
from headroom import axis_profile  # noqa: E402
from valsim_eval import load_valsim, VS_MODELS, VARIANTS  # noqa: E402
from elicit_valsim import VS_ATTRS  # noqa: E402

OUT = H.ROOT / "runs" / "results" / "brainstorm_B"


def empirical(cs, table):
    profs = {c.id: axis_profile(c) for c in cs}
    out = {}
    for a in cs[0].axes:
        for q in VS_ATTRS[table]:
            others = [x for x in VS_ATTRS[table] if x != q]
            vals = sorted({c.context[q] for c in cs})
            for u, v in itertools.combinations(vals, 2):
                rs = []
                for c1 in cs:
                    for c2 in cs:
                        if c1.context[q] == u and c2.context[q] == v and all(c1.context[o] == c2.context[o] for o in others):
                            lv = sorted(set(profs[c1.id][a]) & set(profs[c2.id][a]))
                            rs.append(spearmanr([profs[c1.id][a][x] for x in lv], [profs[c2.id][a][x] for x in lv]).statistic)
                out[(a, q, u, v)] = float(np.nanmean(rs)) if rs else float("nan")
    return out


def main():
    res = {}
    for tb in ("SUZUKI", "BH"):
        cs = H.suzuki_campaigns() if tb == "SUZUKI" else H.bh_campaigns()
        emp = empirical(cs, tb)
        print(f"\n## {tb}: empirical value similarity (mean Spearman of axis profiles, campaigns differing only in that attribute)")
        print("| axis | attribute | value pair | empirical | " + " | ".join(f"{m} {v}" for m in VS_MODELS for v in VARIANTS) + " |")
        print("|---|---|---|---|" + "---|" * (len(VS_MODELS) * len(VARIANTS)))
        vss = {(m, v): load_valsim(m, v, tb) for m in VS_MODELS for v in VARIANTS}
        for (a, q, u, w), e in emp.items():
            cells = [f"{vss[k]['axes'][a][q]['sim'][(u, w)]:.2f}" if vss[k] else "–" for k in vss]
            print(f"| {a} | {q} | {u} ~ {w} | {e:.2f} | " + " | ".join(cells) + " |")
        print(f"\n{tb}: Pearson / Spearman (LLM vs empirical) over {len(emp)} cells; and within each attribute")
        res[tb] = {"empirical": {"|".join(k): v for k, v in emp.items()}, "corr": {}}
        for k, VS in vss.items():
            if VS is None:
                continue
            keys = [kk for kk in emp if not np.isnan(emp[kk])]
            x = np.array([VS["axes"][a][q]["sim"][(u, w)] for a, q, u, w in keys])
            y = np.array([emp[kk] for kk in keys])
            row = {"all": [float(np.corrcoef(x, y)[0, 1]), float(spearmanr(x, y).statistic)]}
            for q in VS_ATTRS[tb]:
                idx = [i for i, kk in enumerate(keys) if kk[1] == q]
                row[q] = [float(np.corrcoef(x[idx], y[idx])[0, 1]), float(spearmanr(x[idx], y[idx]).statistic)]
            res[tb]["corr"]["|".join(k)] = row
            print(f"- {k[0]} {k[1]}: " + "; ".join(f"{q}: r={v[0]:+.2f}, rho={v[1]:+.2f}" for q, v in row.items()))
    (OUT / "valsim_truth_v6.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()

"""Compact summary of few_source_v6.json: paired deltas (campaign bootstrap) against chosen references,
plus deltas pooled over LLM configurations (per campaign: mean over configs of the per-draw paired delta).
Usage: .venv/bin/python -I scripts/brainstorm_B/few_source_summary.py > runs/results/brainstorm_B/few_source_v6_summary.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from headroom import boot  # noqa: E402

OUT = HERE.parents[1] / "runs" / "results" / "brainstorm_B"
KINDS = ["llm", "comb_llm", "llm_struct", "comb_struct"]


def cell(b):
    star = "*" if (b["hi"] < 0 or b["lo"] > 0) else ""
    return f"{b['mean']:+.2f} [{b['lo']:+.1f}, {b['hi']:+.1f}]{star}"


def delta(per, k, arm, ref):
    byc, rc = per[k][arm], per[k][ref]
    cids = sorted(byc)
    return boot([float(np.mean(np.array(byc[c]) - np.array(rc[c]))) for c in cids])


def pooled(per, k, arms, ref):
    cids = sorted(per[k][ref])
    vals = []
    for c in cids:
        vals.append(float(np.mean([np.mean(np.array(per[k][a][c]) - np.array(per[k][ref][c])) for a in arms])))
    return boot(vals)


def main():
    d = json.loads((OUT / "few_source_v6.json").read_text())
    for tb, D in d["tables"].items():
        per = D["per_campaign_steps"]
        S = D["summary"]
        ks = sorted(per, key=int)
        arms = sorted(per[ks[0]])
        configs = sorted({a.split("|", 1)[1] for a in arms if a.split("|")[0] == "llm_struct"})
        print(f"\n## {tb}: steps to >=95% (mean [95% CI], campaign bootstrap; 30 subsets x 3 seeds per target and k)")
        base = ["uniform", "data_struct", "flat_struct|none|equal", "comb_flat|none|equal", "rule", "oracle"]
        print("| k | " + " | ".join(b.split("|")[0] for b in base) + " |")
        print("|---|" + "---|" * len(base))
        for k in ks:
            print(f"| {k} | " + " | ".join(f"{S[k][b]['steps']['mean']:.2f} [{S[k][b]['steps']['lo']:.1f}, {S[k][b]['steps']['hi']:.1f}]" for b in base) + " |")
        for ref in ("data_struct", "flat_struct|none|equal", "rule"):
            print(f"\n### {tb}: paired delta vs {ref.split('|')[0]} (steps; negative = faster; * = CI excludes 0)")
            print("| arm | config | " + " | ".join(f"k={k}" for k in ks) + " |")
            print("|---|---|" + "---|" * len(ks))
            for kind in KINDS:
                cfg_arms = [f"{kind}|{c}" for c in configs if f"{kind}|{c}" in per[ks[0]]]
                for a in cfg_arms:
                    print(f"| {kind} | {a.split('|', 1)[1]} | " + " | ".join(cell(delta(per, k, a, ref)) for k in ks) + " |")
                print(f"| {kind} | pooled over {len(cfg_arms)} configs | " + " | ".join(cell(pooled(per, k, cfg_arms, ref)) for k in ks) + " |")
            if ref == "data_struct":
                for a in ("flat_struct|none|equal", "comb_flat|none|equal", "rule", "uniform"):
                    print(f"| {a.split('|')[0]} | no LLM | " + " | ".join(cell(delta(per, k, a, ref)) for k in ks) + " |")
        print(f"\n### {tb}: combined posterior minus its own prior (comb - pure LLM arm)")
        print("| arm | config | " + " | ".join(f"k={k}" for k in ks) + " |")
        print("|---|---|" + "---|" * len(ks))
        for kind, prior in (("comb_llm", "llm"), ("comb_struct", "llm_struct")):
            cfg = [c for c in configs if f"{kind}|{c}" in per[ks[0]]]
            for c in cfg:
                print(f"| {kind} | {c} | " + " | ".join(cell(delta(per, k, f"{kind}|{c}", f"{prior}|{c}")) for k in ks) + " |")


if __name__ == "__main__":
    main()

"""Compact cross-model summary of cast_eval v4 outputs: steps to >=95% (mean [95% CI]) per method, table, split.
Usage: .venv/bin/python -I scripts/brainstorm_B/summarise.py [--tag _v4]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hte_data as H  # noqa: E402

OUT = H.ROOT / "runs" / "results" / "brainstorm_B"
METHODS = ["random", "cold", "gp_bo_dft", "llm_axis_prior", "uniform", "uniform_full", "data_mtbo", "data_struct", "tanimoto",
           "dft", "dft_rule", "llm_noaxis", "llm_full", "llm_struct", "llm", "llm_hybrid", "llm_x_data", "rule", "oracle"]


def fmt(b, key="steps"):
    if b is None:
        return "–"
    return f"{b[key]['mean']:.2f} [{b[key]['lo']:.1f}, {b[key]['hi']:.1f}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="_v4")
    args = ap.parse_args()
    files = sorted(OUT.glob(f"cast_eval__*{args.tag}.json"))
    runs = {}
    for f in files:
        name = f.stem.replace("cast_eval__", "").replace(args.tag, "")
        runs[name] = json.loads(f.read_text())
    gp = {}
    for name, d in runs.items():
        for tb in d:
            for ho in d[tb]:
                a = d[tb][ho]["agg"]
                if "gp_bo_dft" in a:
                    gp[(tb, ho)] = a["gp_bo_dft"]
    for tb in ("SUZUKI", "BH"):
        for ho in (["loco", "lg", "nu"] if tb == "SUZUKI" else ["loco", "hal", "arene"]):
            cols = [n for n in runs if tb in runs[n] and ho in runs[n][tb]]
            if not cols:
                continue
            print(f"\n### {tb} | holdout = {ho} | steps to >=95% of campaign max within 20 picks (mean [95% CI over held-out campaigns]); d = paired delta vs uniform")
            print("| method | " + " | ".join(cols) + " |")
            print("|---|" + "---|" * len(cols))
            for m in METHODS:
                cells = []
                for n in cols:
                    a = runs[n][tb][ho]["agg"]
                    b = a.get(m) or (gp.get((tb, ho)) if m == "gp_bo_dft" else None)
                    if b is None:
                        cells.append("–")
                        continue
                    s = fmt(b)
                    if "d_steps_vs_uniform" in b and m != "uniform":
                        d = b["d_steps_vs_uniform"]
                        s += f" (d {d['mean']:+.1f} [{d['lo']:+.1f}, {d['hi']:+.1f}])"
                    cells.append(s)
                if all(c == "–" for c in cells):
                    continue
                print(f"| {m} | " + " | ".join(cells) + " |")
    # best@k summary for the main method vs uniform on Suzuki loco
    print("\n### best relative yield after k experiments (SUZUKI loco)")
    print("| run | method | best@1 | best@3 | best@5 | best@10 | best@20 |")
    print("|---|---|---|---|---|---|---|")
    for n in runs:
        if "SUZUKI" not in runs[n]:
            continue
        a = runs[n]["SUZUKI"]["loco"]["agg"]
        for m in ("random", "cold", "uniform", "data_struct", "llm", "rule", "oracle"):
            if m in a:
                print(f"| {n} | {m} | " + " | ".join(f"{a[m][k]['mean']:.3f}" for k in ("best1", "best3", "best5", "best10", "best20")) + " |")


if __name__ == "__main__":
    main()

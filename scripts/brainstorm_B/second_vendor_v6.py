"""Experiment 3 summary: LLM-dependent rows of the cache-only cast_eval v6 runs (GLM-4.7 BH named, GLM-4.7 Suzuki
masked, GLM-4.7 Suzuki named re-run with llm_struct, DeepSeek-Flash named/masked re-run of the interrupted v5).
Paired deltas (campaign bootstrap) vs uniform and vs data_struct; for hybrids vs uniform_hybrid.
Also checks that the no-LLM methods are bit-identical to cast_eval__deepseek-v4-pro__named_v5.json.
Usage: .venv/bin/python -I scripts/brainstorm_B/second_vendor_v6.py > runs/results/brainstorm_B/second_vendor_v6.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from headroom import boot  # noqa: E402

OUT = HERE.parents[1] / "runs" / "results" / "brainstorm_B"
RUNS = [("glm-4.7", "named"), ("glm-4.7", "masked"), ("deepseek-flash", "named"), ("deepseek-flash", "masked")]
ARMS = ["llm_axis_prior", "llm", "llm_struct", "llm_cal_attr", "llm_hybrid", "llm_x_data"]
NONLLM = ["random", "cold", "uniform", "uniform_full", "uniform_hybrid", "uniform_auto", "data_mtbo", "data_struct",
          "data_struct_auto", "tanimoto", "dft", "dft_rule", "rule", "oracle"]


def d(pc, a, r):
    cids = sorted(pc[a])
    return boot([pc[a][c]["steps"] - pc[r][c]["steps"] for c in cids])


def f(b, s=True):
    sg = "+" if s else ""
    star = "*" if (b["hi"] < 0 or b["lo"] > 0) and s else ""
    return f"{b['mean']:{sg}.2f} [{b['lo']:{sg}.1f}, {b['hi']:{sg}.1f}]{star}"


def main():
    ref = json.loads((OUT / "cast_eval__deepseek-v4-pro__named_v5.json").read_text())
    print("| run | table | holdout | arm | steps | d vs uniform | d vs data_struct | d vs uniform_hybrid |")
    print("|---|---|---|---|---|---|---|---|")
    checks = []
    for m, v in RUNS:
        fp = OUT / f"cast_eval__{m}__{v}_v6.json"
        if not fp.exists():
            continue
        R = json.loads(fp.read_text())
        for tb, H in R.items():
            for ho, X in H.items():
                pc = X["per_campaign"]
                nd = sum(abs(pc[a][c][k] - ref[tb][ho]["per_campaign"][a][c][k]) > 1e-12
                         for a in NONLLM if a in pc for c in pc[a] for k in pc[a][c])
                checks.append(f"{m} {v} {tb} {ho}: {nd} differences in no-LLM methods vs v4-pro named_v5")
                for a in ARMS:
                    if a not in pc:
                        continue
                    st = boot([pc[a][c]["steps"] for c in sorted(pc[a])])
                    hy = f(d(pc, a, "uniform_hybrid")) if a == "llm_hybrid" else "–"
                    print(f"| {m} {v} | {tb} | {ho} | {a} | {f(st, False)} | {f(d(pc, a, 'uniform'))} | {f(d(pc, a, 'data_struct'))} | {hy} |")
    print()
    for c in checks:
        print("- " + c)


if __name__ == "__main__":
    main()

"""Learning-curve figure for Study 3: binned, campaign-clustered steps vs number of completed campaigns.
Reads runs/results/ht_structure/{trust,trust_top5}_summary.json; writes runs/results/ht_structure/trust_curve.png."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402

ARMS = [("flat/hybrid", "no-LLM flat/hybrid", "#555555", "-"), ("data", "data structure", "#1f77b4", "-"),
        ("llm:glm-4.5-air", "LLM structure (GLM-4.5-Air)", "#d62728", "-"),
        ("trust:glm-4.5-air", "trust(LLM, data)", "#2ca02c", "-"), ("trust:nollm", "trust(no-LLM default, data)", "#9467bd", "--")]
BINS = ["k1-2", "k3-4", "k5-7", "k8+"]


def main():
    fig, axes = plt.subplots(2, 3, figsize=(13, 7), sharex=True)
    for row, sub in enumerate(("trust", "trust_top5")):
        S = json.loads((C.OUT / f"{sub}_summary.json").read_text())
        for col, tb in enumerate(C.TABLES):
            ax = axes[row, col]
            for arm, lab, colr, ls in ARMS:
                b = S[tb]["bins"][arm]
                m = [b[x]["mean"] for x in BINS]
                lo = [b[x]["ci"][0] for x in BINS]
                hi = [b[x]["ci"][1] for x in BINS]
                ax.plot(range(4), m, ls, color=colr, label=lab, marker="o", ms=3)
                ax.fill_between(range(4), lo, hi, color=colr, alpha=0.08)
            ax.set_xticks(range(4), BINS)
            ax.set_title(f"{tb} — {'agreement reward (pre-specified)' if sub == 'trust' else 'top-5 reward + order claim (post hoc)'}", fontsize=9)
            if col == 0:
                ax.set_ylabel("experiments to ≥95% of max")
    axes[0, 0].legend(fontsize=7)
    fig.supxlabel("completed campaigns before the target (stream position)")
    fig.tight_layout()
    fig.savefig(C.OUT / "trust_curve.png", dpi=150)
    print("wrote", C.OUT / "trust_curve.png")


if __name__ == "__main__":
    main()

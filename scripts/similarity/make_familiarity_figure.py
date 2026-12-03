"""Figure: LLM + measured rows vs the separable reading, on familiar and unfamiliar RxnOptBench questions (A2).

Reads runs/results/similarity/a1a2.json (pooled scope). Writes paper/fig_familiarity.{png,pdf}.
Usage: .venv/bin/python -I scripts/similarity/make_familiarity_figure.py
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
R = json.load(open(ROOT / "runs/results/similarity/a1a2.json"))["A2"]["pooled"]
MODELS = [("glm-4.5-air", "GLM\n4.5-Air"), ("glm-4.7", "GLM\n4.7"), ("gpt-6-luna", "GPT-6\nLuna")]
C_LLM, C_SEP, INK, MUTED = "#2a78d6", "#eb6834", "#2b2b29", "#8a8a85"

plt.rcParams.update({"font.size": 7.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": INK,
                     "ytick.color": MUTED, "font.family": "DejaVu Sans"})
fig, axes = plt.subplots(1, 2, figsize=(3.3, 1.75), sharey=True)
w = 0.36
for ax, st, title in zip(axes, ("familiar", "unfamiliar"), ("Familiar questions", "Unfamiliar questions")):
    for i, (m, lab) in enumerate(MODELS):
        v = R[m]["strata"][st]
        ax.bar(i - w / 2 - 0.01, v["refs"], w, color=C_LLM, edgecolor="white", linewidth=0.6)
        ax.bar(i + w / 2 + 0.01, v["sep"], w, color=C_SEP, edgecolor="white", linewidth=0.6)
        ax.plot([i - w - 0.04, i + w + 0.04], [v["chance"]] * 2, color=INK, lw=0.9, ls=(0, (2, 1.5)))
    ax.set_title(title, fontsize=7.5, color=INK, pad=3)
    ax.set_xticks(range(3))
    ax.set_xticklabels([l for _, l in MODELS], fontsize=6.2)
    ax.set_ylim(0, 0.85)
    ax.grid(axis="y", color="#e6e6e3", lw=0.5)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
axes[0].set_ylabel("accuracy")
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

fig.legend(handles=[Patch(color=C_LLM, label="LLM + measured rows"), Patch(color=C_SEP, label="separable reading (no LLM)"),
                    Line2D([], [], color=INK, lw=0.9, ls=(0, (2, 1.5)), label="chance")],
           loc="lower center", ncol=3, frameon=False, fontsize=6.2, bbox_to_anchor=(0.5, -0.02), handlelength=1.4,
           columnspacing=0.9)
fig.tight_layout(rect=(0, 0.06, 1, 1), w_pad=0.6)
fig.savefig(ROOT / "paper/fig_familiarity.png", dpi=250, bbox_inches="tight")
fig.savefig(ROOT / "paper/fig_familiarity.pdf", bbox_inches="tight")
print("wrote paper/fig_familiarity.{png,pdf}")

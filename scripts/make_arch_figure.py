"""Fig. 2: ChemHarness architecture (matplotlib, no external renderer)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

BLUE, LBLUE, GREEN, LGREEN, GREY, INK = "#1f5aa6", "#e8f0fa", "#2e7d4f", "#eaf5ee", "#7a7a7a", "#1d1d1f"
fig, ax = plt.subplots(figsize=(14, 7))
ax.set_xlim(0, 143); ax.set_ylim(0, 70); ax.axis("off")


def box(x, y, w, h, title, lines=(), fc=LBLUE, ec=BLUE, tc=BLUE, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.0", fc=fc, ec=ec, lw=1.4, ls=ls))
    ax.text(x + w / 2, y + h - 1.6, title, ha="center", va="top", fontsize=9, weight="bold", color=tc)
    for i, t in enumerate(lines):
        ax.text(x + w / 2, y + h - 4.9 - 2.5 * i, t, ha="center", va="top", fontsize=7.4, color=INK)


def arrow(p, q, color=BLUE, ls="-", lw=1.4):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=11, color=color, lw=lw, ls=ls))


def path(points, color, lw=1.6, ls="-"):
    xs, ys = zip(*points[:-1])
    ax.plot(list(xs) + [points[-1][0]], list(ys) + [points[-1][1]], color=color, lw=lw, ls=ls, solid_capstyle="round")
    arrow(points[-2], points[-1], color=color, ls=ls, lw=lw)


def label(x, y, t, color, ha="left"):
    ax.text(x, y, t, fontsize=7.4, color=color, style="italic", ha=ha, va="center")


ax.text(1, 68.6, "ChemHarness — the model supplies structure, experiments supply values, memory stores only what the model cannot know",
        fontsize=10.5, weight="bold", color=INK, va="top")

# language model (structure only)
box(32, 56.5, 74, 6, "Language model:  identity · routing · fallback  —  never values", [], fc="#f4f4f4", ec=GREY, tc=GREY, ls="--")

# tasks
box(1, 41, 19, 9, "Static question", ["screening table", "+ precedent rows"], fc="white", ec=GREY, tc=INK)
box(1, 30, 19, 9, "Sequential campaign", ["new substrate,", "experiment budget"], fc="white", ec=GREY, tc=INK)
box(1, 7, 19, 9, "Structure elucidation", ["formula +", "NMR peak lists"], fc="white", ec=GREY, tc=INK)

# harness layers
box(24, 30, 22, 20, "L1  Design compiler", ["identity resolution", "InChIKey · numbers · absences", "factors × levels", "design graph", "design centre"])
box(51, 41, 24, 9, "L2b  Structure oracle", ["which data matter for which factor", "structure gate (leave-one-out)"])
box(51, 30, 24, 9, "L2  Experimental memory", ["ledger: measurements only", "main effects · provenance"])
box(80, 30, 24, 20, "L3  Decision", ["design-structured decoding", "level transfer · design centre", "sequential acquisition", "routed prior + online ridge"])
box(109, 36, 13, 14, "L4  Gates", ["Hedge / EXP3", "no-harm bound", "disagree → abstain"])
box(126, 36, 13, 14, "Output", ["decision +", "provenance", "design / data /", "structure / LLM"], fc="white", ec=INK, tc=INK)
box(80, 5, 24, 12.4, "L5  Exact verification", ["LLM proposes candidates", "check formula · symmetry · ¹H", "LLM ranks the survivors"])
box(109, 5, 30, 12.4, "Experiment / measured data", ["the only source of values", "precedent rows · own runs · past campaigns"], fc=LGREEN, ec=GREEN, tc=GREEN)

# main flow
arrow((20.4, 45.5), (23.6, 43)); arrow((20.4, 34.5), (23.6, 37))
arrow((46.4, 44), (50.6, 45.5)); arrow((46.4, 36), (50.6, 34.5))
arrow((75.4, 45.5), (79.6, 44)); arrow((75.4, 34.5), (79.6, 36))
arrow((104.4, 43), (108.6, 43)); arrow((122.4, 43), (125.6, 43))
arrow((20.4, 11.2), (79.6, 11.2))
path([(92, 4.6), (92, 2.2), (141.2, 2.2), (141.2, 40), (139.4, 40)], INK, lw=1.4)

# value loop: decision -> experiment -> ledger
path([(97, 29.6), (97, 26.2), (124, 26.2), (124, 17.4)], GREEN)
label(110.5, 27.6, "run experiment", GREEN, ha="center")
path([(114, 17.4), (114, 22.4), (63, 22.4), (63, 29.6)], GREEN, lw=2.0)
label(88, 23.9, "measurements → ledger (values)", GREEN, ha="center")

# structure from the LLM (dashed)
for x, t in [(35, "identity"), (63, "routing"), (92, "fallback")]:
    arrow((x, 56.1), (x, 50.4), color=GREY, ls="--", lw=1.1)
    label(x + 0.8, 53.2, t, GREY)

fig.savefig("paper/fig_architecture.png", dpi=200, bbox_inches="tight")
fig.savefig("paper/fig_architecture.pdf", bbox_inches="tight")
print("ok")

"""Figure 1 of the paper: ARC-GP schematic (no in-graphic title; ICML asks for captions only).

Writes paper/fig_arcgp.png and paper/fig_arcgp.pdf.  Usage: .venv/bin/python scripts/make_arcgp_figure.py
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

INK, GREY, BLUE, LBLUE, GREEN, LGREEN, ORANGE, LORANGE = (
    "#222222", "#888888", "#2b5d9b", "#e8f0fa", "#2e7d4f", "#e7f4ec", "#b5651d", "#fbeee2")

fig, ax = plt.subplots(figsize=(13, 5.2))
ax.set_xlim(0, 130)
ax.set_ylim(0, 52)
ax.axis("off")


def box(x, y, w, h, title, lines=(), fc=LBLUE, ec=BLUE, tc=BLUE, ls="-", fs=8.6):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=fc, ec=ec, lw=1.2, ls=ls))
    ax.text(x + w / 2, y + h - 1.5, title, ha="center", va="top", fontsize=fs, weight="bold", color=tc)
    for i, t in enumerate(lines):
        ax.text(x + w / 2, y + h - 4.6 - 2.45 * i, t, ha="center", va="top", fontsize=7.1, color=INK)


def arrow(x0, y0, x1, y1, color=INK, text=None, tx=None, ty=None, ls="-"):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=1.1, ls=ls, shrinkA=0, shrinkB=0))
    if text:
        ax.text(tx if tx is not None else (x0 + x1) / 2, ty if ty is not None else (y0 + y1) / 2 + 1.2, text,
                fontsize=6.9, color=color, style="italic", ha="center")


# 1. completed source campaigns
box(1, 26, 20, 22, "Completed campaigns", ["C tasks, each fully", "measured on the same", "factorial grid x = (x¹,…,xᵐ)", "", "context z_c:", "attributes a₁…a_K,", "fingerprint, text"],
    fc="white", ec=GREY, tc=INK)

# 2. ANOVA decomposition
box(27, 26, 22, 22, "ANOVA terms e", ["main effects x¹, x², x³", "pairs x¹×x², …", "remainder", "", "y_c(x) = Σ_e f_{c,e}(x)", "orthogonal projectors P_e"], fc=LBLUE)
arrow(21.5, 37, 26.5, 37)

# 3. per-term support lattice
box(55, 26, 26, 22, "Per-term task covariance", ["K_e(c,c') = s_e² Σ_b π_b G_b(c,c')", "support S_e ∈ additive lattice:", "private · pool · route(a)", "route(a+b) · similarity · …", "", "source evidence in closed form", "(levels act as replicates)"], fc=LBLUE)
arrow(49.5, 37, 54.5, 37)

# 4. decision-focused weights
box(87, 26, 20, 22, "Structure weights", ["w(S) ∝ π(S)·exp(−η L_dec(S))", "L_dec: leave-one-source-out", "steps to 95% (sources only)", "", "η → ∞: hard gates", "η → 0: prior"], fc=LGREEN, ec=GREEN, tc=GREEN)
arrow(81.5, 37, 86.5, 37)

# 5. target
box(112, 26, 17, 22, "New campaign", ["zero-shot prior from", "kriging rows of K_e", "", "observe y_t(x)", "→ re-weight S", "→ EI averaged over S"], fc="white", ec=GREY, tc=INK)
arrow(107.5, 37, 111.5, 37)
ax.annotate("", xy=(120.5, 25.4), xytext=(120.5, 21), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.0))
ax.annotate("", xy=(117.5, 21), xytext=(117.5, 25.4), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.0))
ax.text(124, 23, "loop", fontsize=6.9, style="italic", color=INK, va="center")
box(112, 9, 17, 11, "Experiment", ["measured value", "enters the ledger"], fc=LGREEN, ec=GREEN, tc=GREEN)

# LLM prior and corners
box(55, 5, 26, 14, "LLM structural prior", ["(optional)", "role votes tilt π(S_e) toward", "proposed attributes; never values"], fc="#f4f4f4", ec=GREY, tc=GREY, ls="--")
arrow(68, 19.4, 68, 25.4, color=GREY, ls="--")
box(1, 5, 48, 14, "Heuristics recovered as exact corners", ["attribute routing · flat attributes · similarity weighting · uniform",
                                                            "data-learned routing · structure gate · transfer-form gate · ridge corrector",
                                                            "static rules (level rule, design centre, LLM fallback) = zero sources"],
    fc=LORANGE, ec=ORANGE, tc=ORANGE)
ax.annotate("", xy=(97, 25.4), xytext=(49.6, 15.5),
            arrowprops=dict(arrowstyle="<|-", color=ORANGE, lw=0.9, ls=":", connectionstyle="arc3,rad=-0.12"))
ax.text(84, 21.2, "special cases (limits of w and S)", fontsize=6.9, color=ORANGE, style="italic", ha="center")

fig.savefig("paper/fig_arcgp.png", dpi=200, bbox_inches="tight")
fig.savefig("paper/fig_arcgp.pdf", bbox_inches="tight")
print("wrote paper/fig_arcgp.{png,pdf}")

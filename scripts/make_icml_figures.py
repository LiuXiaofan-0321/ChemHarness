"""Publication-grade ICML figures directly adapted from top-venue plotting code
(ChenLiu-1996/figures4papers: figure_MACL, figure_VIGIL, figure_Brainteaser).

Design principles adopted directly from published Nature MI / NeurIPS / ICLR code:
  1. Pure white canvas (no tinted subplot background cards, no noisy gridlines).
  2. Real Arial/Helvetica typography registered from system TrueType fonts.
  3. High-DPI wide master canvases (figsize ~ 22 x 5.6 in, 18-26pt font, 2.2pt spines)
     so typography, bar proportions, and tick geometry stay razor-sharp when scaled.
  4. Iconic pastel-vs-royal-navy editorial hierarchy (#0F4D92 focal color for ARC,
     #6F94BE steel blue for ARC-C, airy pastels #DADADA / #B5DFE2 / #F3CEC7 / #DFC2E0
     for baselines so our method stands out immediately).
  5. Crisp horizontal numeric labels cleanly placed above bars (no rotated inside-bar text,
     no cluttered floating rounded boxes over data, one unified figure-level bottom legend).

Usage (WSL):
  /home/steven/.pptx_venv/bin/python scripts/make_icml_figures.py
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT_DIRS = [ROOT / "paper" / "icml" / "figs", ROOT / "paper" / "figs"]
for d in OUT_DIRS:
    d.mkdir(parents=True, exist_ok=True)

# Register genuine Arial (Helvetica-metric) TrueType fonts from Windows mount in WSL
WIN_FONTS = Path("/mnt/c/Windows/Fonts")
for fname in ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"):
    fp = WIN_FONTS / fname
    if fp.exists():
        fm.fontManager.addfont(str(fp))

# Exact editorial color palette adapted from figure_MACL & figure_VIGIL
C_NAVY = "#0F4D92"       # Focal color: ARC (primary) / Structured reading / Leaving grp
C_STEEL = "#6F94BE"      # Secondary focal: ARC-C (Card)
C_CYAN = "#B5DFE2"       # Airy pastel cyan: +Data / Nearest suffices / TF-IDF
C_BLUSH = "#F3CEC7"      # Airy pastel blush: Misleading nearest / LLM-prior zone
C_ROSE = "#D88F8A"       # Deeper rose accent for warm bar contrast / Boron rgt
C_MINT = "#C4E8BD"       # Airy pastel mint
C_LILAC = "#DFC2E0"      # Airy pastel lilac: Attributes / Similarity
C_GRAY = "#DADADA"       # Whisper light gray: No Data / Ablated / Tanimoto
C_DARK = "#111111"       # Crisp black spines & primary text
C_SUB = "#555555"        # Secondary text
C_CRIMSON = "#B22222"    # High-contrast editorial reference line


def apply_macl_style() -> None:
    """Shared top-conference styling adapted directly from figure_MACL/plot_exp_qa.py."""
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "mathtext.fontset": "stixsans",
        "font.size": 18,
        "axes.facecolor": "white",
        "figure.facecolor": "white",
        "axes.edgecolor": C_DARK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 2.2,
        "xtick.color": C_DARK,
        "ytick.color": C_DARK,
        "text.color": C_DARK,
        "legend.frameon": False,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })


def save_fig(fig: plt.Figure, stem: str) -> None:
    for d in OUT_DIRS:
        fig.savefig(d / f"{stem}.png", dpi=300, bbox_inches="tight", pad_inches=0.14, facecolor="white")
        fig.savefig(d / f"{stem}.pdf", bbox_inches="tight", pad_inches=0.14, facecolor="white")
    plt.close(fig)
    print(f"wrote {stem}.{{png,pdf}}")


def style_axes_macl(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_linewidth(2.2)
    ax.spines["bottom"].set_linewidth(2.2)
    ax.tick_params(labelsize=18, length=7, width=2.0, pad=6)


# =============================================================================
# Figure 2: Empirical Diagnosis (adapted from figure_MACL aggregate bars)
# =============================================================================
def make_fig_diagnosis() -> None:
    apply_macl_style()
    a1a2 = json.loads((ROOT / "runs/results/similarity/a1a2.json").read_text())["A2"]["pooled"]
    a3_full = json.loads((ROOT / "runs/results/a3/a3.json").read_text())
    a3_mean = a3_full["mean"]["targets"]

    fig, axes = plt.subplots(1, 3, figsize=(23.5, 6.2), gridspec_kw={"width_ratios": [1.18, 0.96, 1.18]})
    fig.subplots_adjust(wspace=0.34, bottom=0.23, top=0.86)

    # --- Panel (a): Familiarity Reliance on RxnOptBench ---
    ax = axes[0]
    models = [("glm-4.5-air", "GLM\n4.5A"), ("glm-4.7", "GLM\n4.7"), ("gpt-6-luna", "GPT-6")]
    xs_fam = np.array([0.0, 1.05, 2.10])
    xs_unf = np.array([3.55, 4.60, 5.65])
    w = 0.38

    for xs, st in [(xs_fam, "familiar"), (xs_unf, "unfamiliar")]:
        for i, (m, _) in enumerate(models):
            v = a1a2[m]["strata"][st]
            r_val, s_val, ch_val = v["refs"] * 100, v["sep"] * 100, v["chance"] * 100
            ax.bar(xs[i] - w / 2 - 0.02, r_val, w, color=C_CYAN, edgecolor="none", zorder=2)
            ax.bar(xs[i] + w / 2 + 0.02, s_val, w, color=C_NAVY, edgecolor="none", zorder=2)
            ax.plot([xs[i] - w - 0.06, xs[i] + w + 0.06], [ch_val, ch_val],
                    color=C_DARK, lw=2.4, ls=(0, (5, 3)), zorder=4)
            if st == "unfamiliar":
                ax.text(xs[i] - w / 2 - 0.02, r_val + 2.2, f"{r_val:.0f}", ha="center", va="bottom",
                        fontsize=15.5, color=C_SUB, fontweight="bold")
                ax.text(xs[i] + w / 2 + 0.02, s_val + 2.2, f"{s_val:.0f}", ha="center", va="bottom",
                        fontsize=15.5, color=C_NAVY, fontweight="bold")

    ax.axvline(2.825, color="#CCCCCC", lw=1.8, ls="--")
    ax.text(1.05, 86, "Familiar", ha="center", va="center", fontsize=19, fontweight="bold")
    ax.text(4.60, 86, "Unfamiliar", ha="center", va="center", fontsize=19, fontweight="bold")
    ax.text(4.60, 62, "At chance (~25%)", ha="center", va="center", fontsize=16,
            color=C_CRIMSON, style="italic", fontweight="bold")
    ax.set_xticks(np.concatenate([xs_fam, xs_unf]))
    ax.set_xticklabels([lbl for _, lbl in models] * 2, fontsize=16)
    ax.set_xlim(-0.62, 6.27)
    ax.set_ylim(0, 95)
    ax.set_yticks([0, 20, 40, 60, 80])
    ax.set_ylabel("Accuracy (%)", fontsize=21, labelpad=10)
    ax.set_title("(a) Familiarity reliance gap", fontsize=22, fontweight="bold", pad=16)
    style_axes_macl(ax)

    # --- Panel (b): Surface vs. Effect Alignment (horizontal bars + single-table dots) ---
    ax = axes[1]
    specs_b = [
        ("a", "Morgan\nTanimoto", C_GRAY),
        ("b", "TF-IDF\ntext", C_CYAN),
        ("c", "Attribute\ncount", C_LILAC),
        ("d", "ARC\nlearned", C_NAVY),
    ]
    tables_a3 = ["H1", "H2", "H3", "K", "C"]
    yb = np.arange(len(specs_b))
    for yi, (code, _, col) in enumerate(specs_b):
        mean_v = a3_mean[code]["mean_spearman"]
        ax.barh(yi, mean_v, height=0.56, color=col, edgecolor="none", zorder=2)
        t_vals = [a3_full["tables"][t]["targets"][code]["mean_spearman"]
                  for t in tables_a3 if a3_full["tables"][t]["targets"].get(code) is not None]
        offs = np.linspace(-0.20, 0.20, len(t_vals))
        for tv, dj in zip(t_vals, offs):
            ax.scatter(tv, yi + dj, s=70, color=C_DARK if code == "d" else "#444444",
                       alpha=0.50, edgecolor="white", lw=0.8, zorder=4)
        ax.text(mean_v + 0.032, yi, f"{mean_v:.2f}", va="center", ha="left", fontsize=18.5,
                fontweight="bold" if code == "d" else "normal",
                color=C_NAVY if code == "d" else C_DARK,
                bbox=dict(boxstyle="square,pad=0.05", fc="white", ec="none", alpha=0.78), zorder=5)

    ax.annotate("Chan-Lam (0.03)", xy=(0.03, 1.15), xytext=(0.24, 1.48),
                fontsize=14.5, color=C_SUB, ha="left", va="center",
                arrowprops=dict(arrowstyle="-", color=C_SUB, lw=1.4))
    ax.annotate("H3 (0.72)", xy=(0.71, 3.0), xytext=(0.50, 2.52),
                fontsize=15.5, color=C_NAVY, fontweight="bold", ha="center", va="center",
                arrowprops=dict(arrowstyle="->", color=C_NAVY, lw=1.8, shrinkA=2, shrinkB=4))

    ax.set_yticks(yb)
    ax.set_yticklabels([lbl for _, lbl, _ in specs_b], fontsize=17.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 0.78)
    ax.set_xticks([0.0, 0.2, 0.4, 0.6])
    ax.set_xlabel("Spearman with effect sim.", fontsize=20, labelpad=10)
    ax.set_title("(b) Surface vs. effect alignment", fontsize=22, fontweight="bold", pad=16)
    style_axes_macl(ax)

    # --- Panel (c): Nearest-Case Trap (9 Held-out Tables, Z) ---
    ax = axes[2]
    m_c = ["Qwen3", "Llama3", "GLM\n4.5A", "GLM\n4.7", "GPT-6"]
    suff_vals = [72.3, 65.9, 74.2, 62.4, 80.5]
    misl_vals = [6.1, 6.5, 3.9, 10.0, 9.1]
    xc = np.arange(len(m_c))
    wc = 0.36
    ax.bar(xc - wc / 2 - 0.02, suff_vals, wc, color=C_CYAN, edgecolor="none", zorder=2)
    ax.bar(xc + wc / 2 + 0.02, misl_vals, wc, color=C_ROSE, edgecolor="none", zorder=2)
    for i, mv in enumerate(misl_vals):
        ax.text(xc[i] + wc / 2 + 0.02, max(mv, 8.6) + 2.5, f"{mv:.1f}", ha="center", va="bottom",
                fontsize=15.5, color=C_CRIMSON, fontweight="bold")
    ax.axhline(8.6, color=C_DARK, lw=2.3, ls=(0, (6, 4)), zorder=3)
    ax.axhline(30.8, color=C_NAVY, lw=3.0, ls="-", zorder=4)
    ax.text(2.0, 33.8, "ARC recovery (30–32%)", ha="center", va="bottom",
            fontsize=16.5, fontweight="bold", color=C_NAVY,
            bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.88))
    ax.set_xticks(xc)
    ax.set_xticklabels(m_c, fontsize=16)
    ax.set_ylim(0, 95)
    ax.set_yticks([0, 20, 40, 60, 80])
    ax.set_ylabel("Accuracy (%)", fontsize=21, labelpad=10)
    ax.set_title("(c) Nearest-case trap (9 tables)", fontsize=22, fontweight="bold", pad=16)
    style_axes_macl(ax)

    # Unified figure-level bottom legend (MACL style)
    handles = [
        Patch(fc=C_CYAN, label="LLM + rows / Nearest suffices"),
        Patch(fc=C_ROSE, label="Nearest misleads"),
        Patch(fc=C_NAVY, label="Structured reading / ARC"),
        Line2D([0], [0], color=C_DARK, lw=2.5, ls=(0, (6, 4)), label="Random chance"),
        Line2D([0], [0], marker="o", ls="None", ms=9, mfc="#444444", mec="white", alpha=0.65, label="Single table (H1–C)"),
    ]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.005),
               ncols=5, fontsize=17.5, columnspacing=1.2, handlelength=1.8)

    save_fig(fig, "fig_diagnosis")


# =============================================================================
# Figure 4: Main Evaluation (adapted from figure_MACL aggregate bars, ZERO P)
# =============================================================================
def make_fig_main_results() -> None:
    apply_macl_style()
    plug = json.loads((ROOT / "runs/results/plugin/results.json").read_text())
    api = json.loads((ROOT / "runs/results/plugin/api_results.json").read_text())

    fig, axes = plt.subplots(1, 3, figsize=(23.5, 6.2), gridspec_kw={"width_ratios": [1.26, 1.15, 0.98]})
    fig.subplots_adjust(wspace=0.33, bottom=0.23, top=0.86)

    # --- Panel (a): Horizontal Grouped Bar Gains Across 4 LLMs ---
    ax = axes[0]
    rows_a = [
        ("Qwen3", plug["backbones"]["qwen3-8b"]["rxnopt"]["test"]["acc"]["A1"] * 100,
                  plug["backbones"]["qwen3-8b"]["rxnopt"]["test"]["acc"]["A3"] * 100,
                  plug["backbones"]["qwen3-8b"]["rxnopt"]["test"]["acc"]["A2"] * 100, "+6.0"),
        ("Llama3", plug["backbones"]["llama-3.1-8b"]["rxnopt"]["test"]["acc"]["A1"] * 100,
                   plug["backbones"]["llama-3.1-8b"]["rxnopt"]["test"]["acc"]["A3"] * 100,
                   plug["backbones"]["llama-3.1-8b"]["rxnopt"]["test"]["acc"]["A2"] * 100, "+9.3"),
        ("GPT-6", api["gpt-6-luna"]["rxnopt_test"]["acc"]["A1"] * 100, None,
                  api["gpt-6-luna"]["rxnopt_test"]["acc"]["A2"] * 100, "+8.4"),
        ("GLM-4.7", api["glm-4.7"]["rxnopt_test"]["acc"]["A1"] * 100, None,
                    api["glm-4.7"]["rxnopt_test"]["acc"]["A2"] * 100, "+1.2"),
        ("Qwen3 ", plug["backbones"]["qwen3-8b"]["heldout"]["Z|all"]["acc"]["A1"] * 100,
                   plug["backbones"]["qwen3-8b"]["heldout"]["Z|all"]["acc"]["A3"] * 100,
                   plug["backbones"]["qwen3-8b"]["heldout"]["Z|all"]["acc"]["A2"] * 100, "+11.7"),
        ("Llama3 ", plug["backbones"]["llama-3.1-8b"]["heldout"]["Z|all"]["acc"]["A1"] * 100,
                    plug["backbones"]["llama-3.1-8b"]["heldout"]["Z|all"]["acc"]["A3"] * 100,
                    plug["backbones"]["llama-3.1-8b"]["heldout"]["Z|all"]["acc"]["A2"] * 100, "+10.9"),
        ("GPT-6 ", api["gpt-6-luna"]["heldout_Z"]["acc"]["A1"] * 100, None,
                   api["gpt-6-luna"]["heldout_Z"]["acc"]["A2"] * 100, "+4.7"),
        ("GLM-4.7 ", api["glm-4.7"]["heldout_Z"]["acc"]["A1"] * 100, None,
                     api["glm-4.7"]["heldout_Z"]["acc"]["A2"] * 100, "+4.7"),
    ]
    ys = np.array([0.35, 1.30, 2.25, 3.20, 4.95, 5.90, 6.85, 7.80])
    bh = 0.34
    for y, (_, a1, gate, card, dtxt) in zip(ys, rows_a):
        best_arc = max([x for x in (gate, card) if x is not None])
        ax.barh(y - bh / 2 - 0.02, a1, height=bh, color=C_CYAN, edgecolor="none", zorder=2)
        if gate is not None:
            ax.barh(y + bh / 2 + 0.02, best_arc, height=bh, color=C_STEEL if card > gate else C_NAVY, edgecolor="none", zorder=2)
            ax.barh(y + bh / 2 + 0.02, gate, height=bh, color=C_NAVY, edgecolor="none", zorder=3)
        else:
            ax.barh(y + bh / 2 + 0.02, card, height=bh, color=C_NAVY, edgecolor="none", zorder=2)
        ax.text(best_arc + 1.3, y + 0.05, dtxt, va="center", ha="left", fontsize=15.5,
                fontweight="bold", color=C_NAVY)

    ax.axhline(4.08, color="#CCCCCC", lw=1.8, ls="--")
    ax.text(1.5, -0.35, "RxnOpt Test (n = 817)", ha="left", va="center", fontsize=15.5,
            fontweight="bold", color=C_SUB)
    ax.text(1.5, 4.38, "Held-out Z (n = 420)", ha="left", va="center", fontsize=15.5,
            fontweight="bold", color=C_SUB)
    ax.set_yticks(ys)
    ax.set_yticklabels([r[0] for r in rows_a], fontsize=16.5)
    ax.set_ylim(-0.75, 8.35)
    ax.invert_yaxis()
    ax.set_xlim(0, 72)
    ax.set_xticks([0, 20, 40, 60])
    ax.set_xlabel("Accuracy (%)", fontsize=20, labelpad=10)
    ax.set_title("(a) Cross-backbone gains", fontsize=22, fontweight="bold", pad=16)
    style_axes_macl(ax)

    # --- Panel (b): Misleading Retrieval Recovery (MACL flat bars + clean top labels) ---
    ax = axes[1]
    groups_b = [
        ("Qwen3", plug["backbones"]["qwen3-8b"]["heldout"]["Z|misleads"]["acc"]),
        ("Llama3", plug["backbones"]["llama-3.1-8b"]["heldout"]["Z|misleads"]["acc"]),
        ("Qwen3 ", plug["backbones"]["qwen3-8b"]["heldout"]["R|misleads"]["acc"]),
        ("Llama3 ", plug["backbones"]["llama-3.1-8b"]["heldout"]["R|misleads"]["acc"]),
    ]
    xb = np.array([0.0, 1.18, 2.72, 3.90])
    wb = 0.21
    offs = [-1.56 * wb, -0.52 * wb, 0.52 * wb, 1.56 * wb]
    arms_b = [("A0", C_GRAY), ("A1", C_ROSE), ("A3", C_NAVY), ("A2", C_STEEL)]
    for off, (arm, col) in zip(offs, arms_b):
        vals = [g[1][arm] * 100 for g in groups_b]
        ax.bar(xb + off, vals, wb, color=col, edgecolor="none", zorder=2)
        if arm == "A1":
            for i, v in enumerate(vals):
                ax.text(xb[i] + off, v + 1.0, f"{v:.1f}", ha="center", va="bottom",
                        fontsize=12.5, color=C_CRIMSON, fontweight="bold",
                        bbox=dict(boxstyle="square,pad=0.05", fc="white", ec="none", alpha=0.82), zorder=5)
        elif arm == "A2":
            for i, v in enumerate(vals):
                ax.text(xb[i] + off + 0.02, v + 1.0, f"{v:.1f}", ha="center", va="bottom",
                        fontsize=14.5, color=C_NAVY, fontweight="bold")

    ax.axvline(1.95, color="#CCCCCC", lw=1.8, ls="--")
    ax.text(0.59, 38.0, "Setting Z (n=300)", ha="center", va="center", fontsize=17.5, fontweight="bold")
    ax.text(3.31, 38.0, "Setting R (n=264)", ha="center", va="center", fontsize=17.5, fontweight="bold")
    ax.set_xticks(xb)
    ax.set_xticklabels([g[0] for g in groups_b], fontsize=17)
    ax.set_ylim(0, 42)
    ax.set_yticks([0, 10, 20, 30, 40])
    ax.set_ylabel("Accuracy (%)", fontsize=21, labelpad=10)
    ax.set_title("(b) Where similarity misleads", fontsize=22, fontweight="bold", pad=16)
    style_axes_macl(ax)

    # --- Panel (c): Position-Bias Elimination (MACL clean grouped bars) ---
    ax = axes[2]
    d_q = plug["diagnostics"]["qwen3-8b"]["order_agreement"]
    d_l = plug["diagnostics"]["llama-3.1-8b"]["order_agreement"]
    a0_c = [d_q["rxnopt|A0"] * 100, d_l["rxnopt|A0"] * 100, d_q["heldout|A0"] * 100, d_l["heldout|A0"] * 100]
    a1_c = [d_q["rxnopt|A1"] * 100, d_l["rxnopt|A1"] * 100, d_q["heldout|A1"] * 100, d_l["heldout|A1"] * 100]
    a2_c = [d_q["rxnopt|A2"] * 100, d_l["rxnopt|A2"] * 100, d_q["heldout|A2"] * 100, d_l["heldout|A2"] * 100]
    xc = np.array([0.0, 1.05, 2.40, 3.45])
    wc = 0.26
    ax.bar(xc - wc - 0.02, a0_c, wc, color=C_GRAY, edgecolor="none", zorder=2)
    ax.bar(xc, a1_c, wc, color=C_CYAN, edgecolor="none", zorder=2)
    ax.bar(xc + wc + 0.02, a2_c, wc, color=C_NAVY, edgecolor="none", zorder=2)
    for i, v in enumerate(a2_c):
        ax.text(xc[i] + wc + 0.02, v + 2.2, f"{v:.0f}%", ha="center", va="bottom",
                fontsize=15.5, color=C_NAVY, fontweight="bold")
    ax.axvline(1.725, color="#CCCCCC", lw=1.8, ls="--")
    ax.text(0.525, 95, "RxnOpt", ha="center", va="center", fontsize=18, fontweight="bold")
    ax.text(2.925, 95, "Held-out", ha="center", va="center", fontsize=18, fontweight="bold")
    ax.set_xticks(xc)
    ax.set_xticklabels(["Qwen3", "Llama3", "Qwen3", "Llama3"], fontsize=16)
    ax.set_ylim(0, 104)
    ax.set_yticks([0, 20, 40, 60, 80, 100])
    ax.set_ylabel("Fwd/Rev agreement (%)", fontsize=20, labelpad=10)
    ax.set_title("(c) Position-bias mitigation", fontsize=22, fontweight="bold", pad=16)
    style_axes_macl(ax)

    # Unified figure-level bottom legend
    handles = [
        Patch(fc=C_GRAY, label="No Data"),
        Patch(fc=C_CYAN, label="+Data (rows / overall)"),
        Patch(fc=C_ROSE, label="+Data (misleading sim.)"),
        Patch(fc=C_NAVY, label="ARC (Gate / API Card)"),
        Patch(fc=C_STEEL, label="ARC-C (Open Card)"),
    ]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.005),
               ncols=5, fontsize=17.5, columnspacing=1.2, handlelength=1.8)

    save_fig(fig, "fig_main_results")


# =============================================================================
# Figure 5: Mechanism Deep Dive (MACL editorial palette, ZERO P baseline)
# =============================================================================
def make_fig_analysis() -> None:
    apply_macl_style()
    plug = json.loads((ROOT / "runs/results/plugin/results.json").read_text())
    folds = plug["backbones"]["llama-3.1-8b"]["gates"]["A3"]["rxnopt_folds"]
    th = np.median(np.array([[f[1], f[2], f[3]] for f in folds]), axis=0)
    t0, t1, t2 = float(th[0]), float(th[1]), float(th[2])

    fig, axes = plt.subplots(1, 3, figsize=(23.5, 6.2), gridspec_kw={"width_ratios": [1.08, 1.15, 1.05]})
    fig.subplots_adjust(wspace=0.35, bottom=0.23, top=0.86)

    # --- Panel (a): 2D Epistemic Gate Phase Surface (pure editorial blush -> white -> royal navy) ---
    ax = axes[0]
    g_grid = np.linspace(0.0, 3.0, 200)
    c_grid = np.linspace(0.0, 1.0, 200)
    GG, CC = np.meshgrid(g_grid, c_grid)
    LOG_LAM = t0 + t1 * GG + t2 * CC

    cmap = LinearSegmentedColormap.from_list(
        "macl_phase", ["#D88F8A", "#F3CEC7", "#FFFFFF", "#B7CAE2", "#0F4D92"]
    )
    cf = ax.contourf(GG, CC, LOG_LAM, levels=np.linspace(-5.5, 4.5, 21), cmap=cmap, extend="both", alpha=0.92)
    ax.contour(GG, CC, LOG_LAM, levels=[0.0], colors=[C_DARK], linewidths=2.8, linestyles="--")

    # Direct unboxed editorial text annotations (crisp dark navy & crimson contrast)
    ax.text(0.88, 0.82, "LLM-Prior Synergy\n(mix: 5/5 RxnOpt)\nLlama3 Fam. +8.9",
            ha="center", va="center", fontsize=15.5, fontweight="bold", color="#5C1E1B")
    ax.text(2.05, 0.22, "Effect-Dominant\n(plug: 17/18 Held-out)\nUnfam. +10.5–17.5",
            ha="center", va="center", fontsize=15.0, fontweight="bold", color="#072242",
            bbox=dict(boxstyle="square,pad=0.14", fc="white", ec="none", alpha=0.72))
    ax.text(1.86, 0.62, r"$\lambda = 1$", rotation=33, ha="center", va="center",
            fontsize=17, fontweight="bold", color=C_DARK)

    ax.set_xlabel(r"Engine margin $g = z_{(1)} - z_{(2)}$", fontsize=20, labelpad=10)
    ax.set_ylabel(r"LLM certainty $c = 1 - H/\log n$", fontsize=20, labelpad=10)
    ax.set_title("(a) Epistemic gate phase surface", fontsize=22, fontweight="bold", pad=16)
    ax.set_xlim(0.0, 3.0)
    ax.set_ylim(0.0, 1.0)
    ax.set_xticks([0, 1, 2, 3])
    ax.set_yticks([0.0, 0.5, 1.0])
    style_axes_macl(ax)

    # --- Panel (b): Internal Structural Ablations (MACL flat grouped vertical bars) ---
    ax = axes[1]
    labels_b = ["5-Tbl\nMisl.", "9-Tbl\nMisl.", "9-Tbl\nAll (Z)", "9-Tbl\nAll (R)"]
    full_vals = [37.9, 29.6, 39.2, 41.8]
    abl_vals = [17.8, 18.8, 35.7, 33.4]
    xb = np.array([0.0, 1.05, 2.40, 3.45])
    wb = 0.36
    ax.bar(xb - wb / 2 - 0.02, abl_vals, wb, color=C_GRAY, edgecolor="none", zorder=2)
    ax.bar(xb + wb / 2 + 0.02, full_vals, wb, color=C_NAVY, edgecolor="none", zorder=2)
    for i, (av, fv) in enumerate(zip(abl_vals, full_vals)):
        ax.text(xb[i] - wb / 2 - 0.02, av + 1.2, f"{av:.1f}", ha="center", va="bottom",
                fontsize=15.5, color=C_SUB)
        ax.text(xb[i] + wb / 2 + 0.02, fv + 1.2, f"{fv:.1f}", ha="center", va="bottom",
                fontsize=16, color=C_NAVY, fontweight="bold")
    ax.axvline(1.725, color="#CCCCCC", lw=1.8, ls="--")
    ax.text(0.525, 49.0, "vs. Shared", ha="center", va="center", fontsize=17.5, fontweight="bold")
    ax.text(2.925, 49.0, "vs. Top-3", ha="center", va="center", fontsize=17.5, fontweight="bold")
    ax.set_xticks(xb)
    ax.set_xticklabels(labels_b, fontsize=16)
    ax.set_ylim(0, 54)
    ax.set_yticks([0, 10, 20, 30, 40, 50])
    ax.set_ylabel("Accuracy (%)", fontsize=21, labelpad=10)
    ax.set_title("(b) Internal ablations", fontsize=22, fontweight="bold", pad=16)
    style_axes_macl(ax)

    # --- Panel (c): Learned Mechanistic Routing (Suzuki T1, MACL pastel + navy stacked bars) ---
    ax = axes[2]
    terms = ["Ligand\n(Ox. Add.)", "Base\n(Transmet.)", "Solvent\n(Transmet.)"]
    weights = np.array([
        [0.30, 0.40, 0.20, 0.10],
        [0.20, 0.00, 0.80, 0.00],
        [0.10, 0.00, 0.90, 0.00],
    ])
    comp_cols = [C_GRAY, C_NAVY, C_ROSE, C_LILAC]
    yc = np.arange(len(terms))
    left = np.zeros(len(terms))
    for j in range(weights.shape[1]):
        w_col = weights[:, j]
        ax.barh(yc, w_col, left=left, height=0.52, color=comp_cols[j], edgecolor="white", lw=2.0, zorder=2)
        for i, val in enumerate(w_col):
            if val >= 0.09:
                txt_col = "white" if comp_cols[j] in (C_NAVY, C_ROSE) else C_DARK
                ax.text(left[i] + val / 2, yc[i], f"{val:.1f}", ha="center", va="center",
                        fontsize=16.5, fontweight="bold", color=txt_col, zorder=4)
        left += w_col
    ax.set_yticks(yc)
    ax.set_yticklabels(terms, fontsize=17, fontweight="bold")
    ax.invert_yaxis()
    ax.set_xlim(0, 1.0)
    ax.set_xticks([0.0, 0.5, 1.0])
    ax.set_xlabel("Learned routing weight", fontsize=20, labelpad=10)
    ax.set_title("(c) Suzuki (T1) routing", fontsize=22, fontweight="bold", pad=16)
    style_axes_macl(ax)

    # Unified figure-level bottom legend covering all panels cleanly
    handles = [
        Patch(fc=C_NAVY, label="ARC (Full) / Leaving grp"),
        Patch(fc=C_GRAY, label="Ablated / Universal"),
        Patch(fc=C_ROSE, label="Boron rgt / LLM-prior"),
        Patch(fc=C_LILAC, label="Similarity"),
        Line2D([0], [0], color=C_DARK, lw=2.6, ls="--", label=r"Phase boundary ($\lambda=1$)"),
    ]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.005),
               ncols=5, fontsize=17.5, columnspacing=1.2, handlelength=1.8)

    save_fig(fig, "fig_analysis")


if __name__ == "__main__":
    make_fig_diagnosis()
    make_fig_main_results()
    make_fig_analysis()

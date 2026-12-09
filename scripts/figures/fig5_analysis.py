"""Figure 5: what the gate, the engine's structure and the learned routing do.

(a) RxnOptBench (1,160 questions), per open-weight backbone: questions binned by the engine's margin g and the LLM's
    certainty c. Tile colour and number: accuracy of the engine alone minus accuracy of the LLM alone (points).
    The bar in each tile: share of its questions for which the cross-fitted Logit Gate set lambda > 1.
    Source: runs/results/plugin/gate_phase.json (aggregates written by scripts/figures/gate_phase.py).
(b) Engine ablations on the nine held-out tables with 95% CIs (runs/results/test_L3/results.json): ARC-GP with all
    sources, one structure shared by all terms (contextual GP), and only the three most similar sources.
(c) Suzuki screen T1: Pearson correlation of main effects between every pair of the 12 campaigns (measured; ligand
    effect ordered by leaving group, base effect ordered by boron reagent), and the routing weights ARC-GP learns
    (runs/results/arcgp/heterogeneity.json).

Usage: .venv/bin/python -I scripts/figures/fig5_analysis.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from matplotlib.patches import Rectangle

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figlib as F  # noqa: E402
import t1data as D  # noqa: E402

W, H = 6.75, 2.20
R = F.ROOT / "runs" / "results"
KERNEL_COL = {"universal": F.GD, "leaving group": F.LIG, "boron reagent": F.BASE, "similarity": F.G3}


def panel_a(ax):
    d = json.loads((R / "plugin/gate_phase.json").read_text())
    res = json.loads((R / "plugin/results.json").read_text())["backbones"]
    F.T(ax, 0.08, H - 0.13, "(a)", 8.0, F.INK, "bold")
    F.T(ax, 0.29, H - 0.13, "Where the engine beats the LLM,", 7.6, F.INK, "semibold")
    F.T(ax, 0.29, H - 0.255, "and where the gate trusts it", 7.6, F.INK, "semibold")
    cm = F.cmap([F.G3, F.G1, "#ffffff", F.ARC_L, F.ARC])
    tw, th = 0.285, 0.232
    y0 = 0.72
    xs0 = {"qwen3-8b": 0.63, "llama-3.1-8b": 1.69}
    names = {"qwen3-8b": "Qwen3", "llama-3.1-8b": "Llama3"}
    vmax = 40.0
    for tag, x0 in xs0.items():
        b = d["backbones"][tag]
        F.T(ax, x0 + 1.5 * tw, y0 + 4 * th + 0.075, names[tag], 6.6, F.INK, "bold", ha="center")
        for cell in b["cells"]:
            xb, yb = x0 + cell["g_bin"] * tw, y0 + cell["c_bin"] * th
            if cell["n"] < 10:
                ax.add_patch(Rectangle((xb + 0.01, yb + 0.01), tw - 0.02, th - 0.02, fc=F.G_T, ec="none", zorder=2))
                F.T(ax, xb + tw / 2, yb + th / 2, "$n$<10", 4.8, F.MUTED, ha="center")
                continue
            v = 100 * (cell["engine"] - cell["llm"])
            col = cm(0.5 + 0.5 * np.clip(v / vmax, -1, 1))
            ax.add_patch(Rectangle((xb + 0.01, yb + 0.01), tw - 0.02, th - 0.02, fc=col, ec="none", zorder=2))
            dark = v > 24
            F.T(ax, xb + tw / 2, yb + th / 2 + 0.03, f"{v:+.0f}".replace("-", "−"), 6.2, "white" if dark else F.INK, "semibold", ha="center")
            # share of questions where the fitted gate sets lambda > 1
            bx, bw_, bh_ = xb + 0.045, tw - 0.09, 0.028
            ax.add_patch(Rectangle((bx, yb + 0.042), bw_, bh_, fc="white", ec="none", zorder=3, alpha=0.9))
            ax.add_patch(Rectangle((bx, yb + 0.042), bw_ * cell["share_lambda_gt1"], bh_, fc=F.INK, ec="none", zorder=4))
        for j, lab in enumerate(("tie", "≈ 2", "> 2.25")):
            F.T(ax, x0 + (j + 0.5) * tw, y0 - 0.07, lab, 5.6, F.SUB, ha="center")
        F.T(ax, x0 + 1.5 * tw, y0 - 0.185, "engine margin $g$", 6.2, F.SUB, ha="center")
        print("a:", tag, [(c["c_bin"], c["g_bin"], c["n"], None if c["n"] < 10 else round(100 * (c["engine"] - c["llm"]), 1),
                           None if c["n"] < 10 else round(c["share_lambda_gt1"], 2)) for c in b["cells"]])
    for i, lab in enumerate(("0–.25", ".25–.5", ".5–.75", ".75–1")):
        F.T(ax, xs0["qwen3-8b"] - 0.04, y0 + (i + 0.5) * th, lab, 5.6, F.SUB, ha="right")
    F.T(ax, 0.13, y0 + 2 * th, "LLM certainty $c$", 6.2, F.SUB, ha="center", rot=90)
    # keys
    ky = 0.345
    kx = 0.30
    n = 40
    ax.pcolormesh(np.linspace(kx, kx + 0.62, n + 1), [ky - 0.03, ky + 0.03], np.linspace(0, 1, n)[None, :], cmap=cm, vmin=0, vmax=1,
                  edgecolors="face", linewidth=0.1, zorder=3)
    F.T(ax, kx - 0.03, ky - 0.003, "−40", 5.4, F.SUB, ha="right")
    F.T(ax, kx + 0.65, ky - 0.003, "+40", 5.4, F.SUB)
    F.T(ax, kx + 0.31, ky - 0.105, "LLM better      engine better", 5.4, F.SUB, ha="center")
    F.T(ax, kx + 0.31, ky + 0.095, "engine − LLM accuracy (points)", 5.6, F.SUB, ha="center")
    bx = 1.50
    ax.add_patch(Rectangle((bx, ky - 0.014), 0.20, 0.028, fc="white", ec=F.G2, lw=0.4, zorder=3))
    ax.add_patch(Rectangle((bx, ky - 0.014), 0.13, 0.028, fc=F.INK, ec="none", zorder=4))
    F.T(ax, bx + 0.25, ky + 0.045, "share of questions where", 5.6, F.SUB)
    F.T(ax, bx + 0.25, ky - 0.05, r"the gate sets $\lambda > 1$", 5.6, F.SUB)
    plug_folds = sum(f[0] == "plug" for b_ in res.values() for f in b_["gates"]["A3"]["heldout_folds"])
    tot_folds = sum(len(b_["gates"]["A3"]["heldout_folds"]) for b_ in res.values())
    F.T(ax, 0.10, 0.10, f"held-out tables: the gate picks engine-only in {plug_folds} of {tot_folds} folds", 5.6, F.SUB)


def panel_b(fig, ax_c):
    l3 = json.loads((R / "test_L3/results.json").read_text())
    x_t = 2.84
    F.T(ax_c, x_t, H - 0.13, "(b)", 8.0, F.INK, "bold")
    F.T(ax_c, x_t + 0.21, H - 0.13, "Engine ablations,", 7.6, F.INK, "semibold")
    F.T(ax_c, x_t + 0.21, H - 0.255, "nine held-out tables", 7.6, F.INK, "semibold")
    ax = F.inset(fig, 3.20, 0.57, 1.44, 1.22)
    variants = [("arc_all", "ARC-GP (full)", F.ARC), ("cgp", "one shared structure", F.G3), ("arc_3", "top-3 similar sources only", F.GD)]
    groups = [("Z", "all", "all\n(Z)"), ("Z", "misleads", "misleads\n(Z)"), ("R", "all", "all\n(R)"), ("R", "misleads", "misleads\n(R)")]
    ax.set_xlim(-0.52, 3.52)
    ax.set_ylim(0, 56)
    F.style_axis(ax)
    bw = 0.215
    for gi, (st, stratum, _) in enumerate(groups):
        for k, (arm, _, col) in enumerate(variants):
            if stratum == "all":
                e = l3["full"]["settings"][st]["arms"][arm]["acc"]
            else:
                e = l3["accuracy_by_stratum"][st][arm][stratum]
            v, lo, hi = 100 * e["est"], 100 * e["ci"][0], 100 * e["ci"][1]
            x = gi + (k - 1) * (bw + 0.05)
            F.rbar(ax, x, v, bw, col, r=0.018)
            ax.plot([x, x], [lo, hi], color=F.INK, lw=0.6, zorder=5)
            ax.text(x, hi + 0.8, f"{v:.0f}", ha="center", va="bottom", fontsize=5.3, color=F.INK, fontweight="semibold" if k == 0 else "regular")
            print("b:", st, stratum, arm, "%.1f [%.1f, %.1f]" % (v, lo, hi))
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels([g[2] for g in groups], fontsize=5.8, linespacing=0.95)
    ax.tick_params(axis="x", length=0)
    ax.set_yticks([0, 20, 40])
    ax.set_ylabel("accuracy (%)")
    # legend inside the canvas, under the axes
    y = 0.215
    x = 2.90
    for _, lab, col in variants:
        F.rbox(ax_c, x, y - 0.035, 0.09, 0.07, fc=col, ec="none", r=0.015, z=4)
        F.T(ax_c, x + 0.12, y - 0.003, lab, 5.6, F.SUB)
        if lab.startswith("one"):
            y -= 0.115
            x = 2.90
        else:
            x += 0.12 + F.text_w(lab, 5.6) + 0.10


def panel_c(ax):
    x_t = 4.86
    F.T(ax, x_t, H - 0.13, "(c)", 8.0, F.INK, "bold")
    F.T(ax, x_t + 0.21, H - 0.13, "Suzuki screen: measured effect", 7.6, F.INK, "semibold")
    F.T(ax, x_t + 0.21, H - 0.255, "similarity and learned routing", 7.6, F.INK, "semibold")
    route = D.routing_weights()
    cs = 0.053
    my = 1.045
    specs = [("ligand", "Ligand_SMILES", [(a, b) for a in D.LGS for b in D.BORONS], D.LGS, 3, F.LIG, 5.16, "grouped by leaving group"),
             ("base", "Base_SMILES", [(a, b) for b in D.BORONS for a in D.LGS], [D.BORON_TEX[b] for b in D.BORONS], 4, F.BASE, 5.99,
              "grouped by boron reagent")]
    for term, fac, order, glabels, gsize, col, mx, note in specs:
        M = np.array([[D.effect_corr(a, b, fac) for b in order] for a in order])
        cmap_ = F.cmap([F.G3, F.G1, "#ffffff", col])
        n = len(order)
        ax.pcolormesh(np.linspace(mx, mx + n * cs, n + 1), np.linspace(my + n * cs, my, n + 1), M, cmap=cmap_, vmin=-1, vmax=1,
                      edgecolors="face", linewidth=0.1, zorder=3)
        for k in range(gsize, n, gsize):                      # group separators
            ax.plot([mx + k * cs, mx + k * cs], [my, my + n * cs], color="white", lw=1.0, zorder=4)
            ax.plot([mx, mx + n * cs], [my + n * cs - k * cs] * 2, color="white", lw=1.0, zorder=4)
        for gi, lab in enumerate(glabels):
            if term == "ligand":
                F.T(ax, mx - 0.03, my + n * cs - (gi + 0.5) * gsize * cs, lab, 5.0, F.SUB, ha="right")
                F.T(ax, mx + (gi + 0.5) * gsize * cs, my + n * cs + 0.05, lab, 4.8, F.SUB, ha="center")
            else:
                F.T(ax, mx + (gi + 0.5) * gsize * cs, my + n * cs + 0.05, lab, 4.8, F.SUB, ha="center")
        F.T(ax, mx + n * cs / 2, my + n * cs + 0.155, f"{term} effect", 6.2, F.INK, "bold", ha="center")
        # colour key: Pearson r from -1 (grey) to +1 (factor colour)
        ax.pcolormesh(np.linspace(mx + 0.10, mx + n * cs - 0.10, 41), [my - 0.085, my - 0.05], np.linspace(-1, 1, 40)[None, :], cmap=cmap_,
                      vmin=-1, vmax=1, edgecolors="face", linewidth=0.1, zorder=3)
        ax.add_patch(Rectangle((mx + 0.10, my - 0.085), n * cs - 0.20, 0.035, fc="none", ec=F.G1, lw=0.3, zorder=4))
        F.T(ax, mx + 0.075, my - 0.069, "−1", 4.8, F.SUB, ha="right")
        F.T(ax, mx + n * cs - 0.075, my - 0.069, "+1", 4.8, F.SUB)
        # model-free summary: mean r for pairs that share exactly one feature
        same_lg = np.array([[a[0] == b[0] for b in order] for a in order])
        same_b = np.array([[a[1] == b[1] for b in order] for a in order])
        r_lg, r_b = M[same_lg & ~same_b].mean(), M[same_b & ~same_lg].mean()
        print(f"c: {term} effect, mean r: same leaving group only {r_lg:+.2f}, same boron reagent only {r_b:+.2f}, neither "
              f"{M[~same_lg & ~same_b].mean():+.2f}")
    # learned routing weights
    wx, ww, hh = 5.16, 1.51, 0.085
    wy = 0.67
    F.T(ax, wx, wy + 0.105, r"learned weights $\pi_e$", 5.6, F.SUB, ha="left")
    F.T(ax, wx + ww / 2, wy + 0.215, "Pearson $r$ of measured main effects between campaigns", 5.0, F.MUTED, ha="center")
    for i, term in enumerate(("ligand", "base", "solvent")):
        y = wy - i * 0.118
        F.T(ax, wx - 0.03, y - 0.003, term, 5.6, F.INK, "semibold", ha="right")
        x = wx
        for kname in ("universal", "leaving group", "boron reagent", "similarity"):
            v = route[term].get(kname, 0.0)
            if v <= 0:
                continue
            F.rbox(ax, x + 0.006, y - hh / 2, ww * v - 0.012, hh, fc=KERNEL_COL[kname], ec="none", r=0.015, z=4)
            if ww * v > 0.13:
                F.T(ax, x + ww * v / 2, y - 0.004, f"{v:.1f}", 5.4, F.INK if kname == "universal" else "white", "bold", ha="center")
            x += ww * v
        print("c:", term, route[term])
    for r_, names_ in enumerate((("universal", "leaving group"), ("boron reagent", "similarity"))):
        x = 4.90
        for kname in names_:
            F.rbox(ax, x, 0.215 - r_ * 0.115 - 0.03, 0.08, 0.06, fc=KERNEL_COL[kname], ec="none", r=0.012, z=4)
            F.T(ax, x + 0.105, 0.215 - r_ * 0.115 - 0.003, kname, 5.6, F.SUB)
            x += 0.72


def main():
    fig, ax = F.canvas(W, H)
    panel_a(ax)
    panel_b(fig, ax)
    panel_c(ax)
    for x in (2.74, 4.74):
        ax.plot([x, x], [0.08, H - 0.32], color=F.GRID, lw=0.6, zorder=1)
    F.save(fig, "fig_analysis")


if __name__ == "__main__":
    main()

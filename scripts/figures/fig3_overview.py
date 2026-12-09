"""Figure 3: ARC versus description-space retrieval, on the running Suzuki example of Figure 1.

Top band    the conventional route: rank past cases by one similarity, paste the top-k into the prompt.
Bottom band ARC: measured yields -> ANOVA terms -> per-term relatedness -> decision-aligned weights -> frozen-LLM
            interface (Logit Gate for open weights, Evidence Card for APIs).

Every number in the figure is computed here from data/raw/hte_suzuki (Perera et al. 2018), from the ARC-GP code
(chemharness/arcgp.py, v3 preset, target held out) or read from runs/results:
  * Tanimoto ranking of the past substrate pairs, the nearest case's best condition and its yield on the target
  * routing weights pi_e: runs/results/arcgp/heterogeneity.json (MAP direction per main term, all twelve campaigns)
  * 'target borrows from': mixture-averaged kriging weights of the held-out target on the 11 completed campaigns
  * walk of the zero-shot ranking (rank of the first condition within 95% of the target's optimum)
  * accuracy where the nearest case misleads: runs/results/plugin/results.json (Z|misleads, arms A1 / A3 / A2)
The option scores drawn in stage 4 and the ranking on the Evidence Card are schematic (no numbers shown); the card's
three lines follow what scripts/plugin/common.py:card() actually writes.

Usage: .venv/bin/python -I scripts/figures/fig3_overview.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from matplotlib.patches import Circle, Rectangle

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figlib as F  # noqa: E402
import t1data as D  # noqa: E402

W = 6.75
BY0, BH = 0.05, 2.34                      # ARC band
TY0, TH = BY0 + BH + 0.20, 0.67           # conventional band
H = TY0 + TH + 0.10
TERM_COL = {"ligand": (F.LIG, F.LIG_M, F.LIG_T), "base": (F.BASE, F.BASE_M, F.BASE_T), "solvent": (F.SOLV, F.SOLV_M, F.SOLV_T)}
FACTOR = {"ligand": "Ligand_SMILES", "base": "Base_SMILES", "solvent": "Solvent_SMILES"}
KERNEL_COL = {"universal": F.GD, "leaving group": F.LIG, "boron reagent": F.BASE, "similarity": F.G3}
LG_SMI = {"Cl": "Clc1ccc2ncccc2c1", "Br": "Brc1ccc2ncccc2c1", "I": "Ic1ccc2ncccc2c1", "OTf": "[*]c1ccc2ncccc2c1"}
NUC_SMI = "Cc1ccc2c(cnn2[*])c1[*]"           # atoms 9 (N-substituent, THP) and 11 (boron group) are labels


def electrophile(lg):
    return F.prep_mol(LG_SMI[lg], labels={0: "TfO"} if lg == "OTf" else None)


def nucleophile(boron):
    return F.prep_mol(NUC_SMI, labels={9: "THP", 11: D.BORON_RD[boron]})


def chip_pair(ax, x, y, key, size=5.8, h=0.115):
    """[leaving group][boron reagent] chips; returns the right edge."""
    x0, w = F.pill(ax, x, y, key[0], size, fc=F.LIG_T, color=F.INK, ha="left", padx=0.04, h=h)
    x1, w1 = F.pill(ax, x0 + w + 0.025, y, D.BORON_TEX[key[1]], size, fc=F.BASE_T, color=F.INK, ha="left", padx=0.04, h=h)
    return x1 + w1


def rng(lo, hi):
    """'6%' or '30-32%' from two accuracies."""
    return f"{lo:.0f}%" if round(lo) == round(hi) else f"{lo:.0f}–{hi:.0f}%"


def stage(ax, x, y, n, title, color=F.ARC):
    F.badge(ax, x + 0.075, y, n, r=0.072, fc=color, size=6.2)
    F.T(ax, x + 0.185, y - 0.003, title, 7.0, F.INK, "semibold")


def minibars(ax, x, yc, w, h, vals, color, z=6):
    """Centred bar strip (positive up, negative down) in a w x h box centred vertically on yc."""
    vals = np.asarray(vals, float)
    bw = w / len(vals)
    s = (h / 2) / np.abs(vals).max()
    ax.plot([x - 0.01, x + w + 0.01], [yc, yc], color=F.AXIS, lw=0.5, zorder=z - 1, solid_capstyle="butt")
    for i, v in enumerate(vals):
        ax.add_patch(Rectangle((x + i * bw + bw * 0.14, yc if v >= 0 else yc + v * s), bw * 0.72, abs(v) * s, fc=color,
                               ec="none", zorder=z))


def conventional(ax, story, lo_d, hi_d):
    top = TY0 + TH
    F.rbox(ax, 0.05, TY0, 6.65, TH, fc=F.G_T, ec=F.G2, lw=0.7, r=0.09, ls=(0, (3, 2)), z=1)
    hx, hw = F.pill(ax, 0.20, top, "Conventional", 7.6, fc=F.G3, color="white", weight="bold", ha="left", padx=0.08, h=0.17, z=3)
    F.T(ax, hx + hw + 0.07, top - 0.004, "one description-space similarity for every condition", 7.0, F.SUB, "semibold",
        va="center", z=4, bbox=dict(fc="white", ec="none", pad=1.6))
    cy = TY0 + TH / 2 - 0.04
    sub = top - 0.175                                         # small heading line inside the band

    # target card
    F.rbox(ax, 0.15, TY0 + 0.06, 1.30, TH - 0.16, fc="white", ec=F.G1, lw=0.6, r=0.06, z=2)
    F.T(ax, 0.22, sub, "new substrate pair", 5.6, F.MUTED, "semibold")
    F.draw_mol(ax, electrophile("Cl"), 0.47, cy - 0.055, bond=0.086, lw=0.6, halos={0: F.LIG_M})
    F.T(ax, 0.78, cy - 0.055, "+", 7.5, F.SUB, ha="center")
    F.draw_mol(ax, nucleophile("B(OH)2"), 1.12, cy - 0.055, bond=0.086, lw=0.6, halos={11: F.BASE_M})
    F.chevron(ax, 1.49, 1.63, cy, 0.15, F.G2)

    # past cases ranked by one similarity
    x0 = 1.68
    F.T(ax, x0, sub, "past cases ranked by fingerprint / text similarity", 5.6, F.MUTED, "semibold")
    for i, (key, sim) in enumerate(story["ranked"][:3]):
        y = cy + 0.065 - i * 0.135
        F.T(ax, x0 + 0.03, y, str(i + 1), 6.0, F.SUB, "bold", ha="center")
        chip_pair(ax, x0 + 0.10, y, key)
        bx = x0 + 0.86
        F.rbox(ax, bx, y - 0.032, 0.42, 0.064, fc="white", ec="none", r=0.02, z=3)
        F.rbox(ax, bx, y - 0.032, 0.42 * sim, 0.064, fc=F.G3 if i == 0 else F.G2, ec="none", r=0.02, z=4)
        F.T(ax, bx + 0.46, y - 0.003, f"{sim:.2f}", 6.0, F.INK, "semibold" if i == 0 else "regular")
    F.chevron(ax, 3.33, 3.47, cy, 0.15, F.G2)

    # prompt -> frozen LLM
    F.icon(ax, "page-facing-up", 3.70, cy + 0.045, 0.25)
    F.T(ax, 3.70, cy - 0.175, "top-$k$ cases in\nthe prompt (+Data)", 5.6, F.SUB, ha="center", ls=1.05)
    F.arrow(ax, (3.88, cy + 0.045), (4.11, cy + 0.045), F.G3, lw=0.8, head=4.5)
    F.icon(ax, "robot", 4.30, cy + 0.045, 0.27)
    F.icon(ax, "snowflake", 4.43, cy + 0.155, 0.11)
    F.T(ax, 4.30, cy - 0.175, "frozen\nLLM", 5.6, F.SUB, ha="center", ls=1.05)
    F.chevron(ax, 4.58, 4.72, cy, 0.15, F.G2)

    # outcome
    ox, oy0, oy1 = 4.77, TY0 + 0.07, top - 0.07
    F.rbox(ax, ox, oy0, 6.60 - ox, oy1 - oy0, fc=F.BAD_T, ec="#efb3b0", lw=0.6, r=0.06, z=2)
    F.icon(ax, "cross-mark", ox + 0.15, oy1 - 0.115, 0.12)
    F.T(ax, ox + 0.27, oy1 - 0.115, "follows the nearest case", 6.6, F.INK, "bold")
    lig, base, solv = story["nearest_best_names"]
    F.T(ax, ox + 0.09, oy1 - 0.245, f"its best condition ({lig} · {base} · {solv})", 5.7, F.SUB)
    F.rich(ax, ox + 0.09, oy1 - 0.345,
           [("gives ", {"color": F.SUB}), (f"{story['yield_on_target']:.0f}% yield", {"weight": "bold"}),
            (f" here; the optimum is {story['target_best']:.0f}%", {"color": F.SUB})], 5.7)
    F.rich(ax, ox + 0.09, oy0 + 0.07,
           [("9 held-out tables, nearest case misleads: ", {"color": F.SUB}), (rng(lo_d, hi_d), {"weight": "bold"})], 5.7)


def arc_band(ax, story, fit, route, lo_d, hi_d, lo_a, hi_a):
    top = BY0 + BH
    F.rbox(ax, 0.05, BY0, 6.65, BH, fc=F.ARC_T, ec=F.ARC_M, lw=0.8, r=0.09, z=1)
    hx, hw = F.pill(ax, 0.20, top, "ARC", 7.6, fc=F.ARC, color="white", weight="bold", ha="left", padx=0.08, h=0.17, z=3)
    tag = "relatedness learned from measurements, separately for each condition"
    F.rbox(ax, hx + hw + 0.05, top - 0.09, F.text_w(tag, 7.0, "semibold") + 0.27, 0.18, fc="white", ec="none", r=0.03, z=3.5)
    F.icon(ax, "electric-plug", hx + hw + 0.14, top, 0.15, z=5)
    F.T(ax, hx + hw + 0.25, top - 0.004, tag, 7.0, F.ARC_D, "semibold", va="center", z=5)

    sy = top - 0.21                                           # stage titles
    fy = sy - 0.15                                            # formula / sub-caption line
    pitch, lane_h = 0.405, 0.36
    lanes = {"ligand": fy - 0.40, "base": fy - 0.40 - pitch, "solvent": fy - 0.40 - 2 * pitch}
    card_top = lanes["ligand"] + lane_h / 2 + 0.12            # top of the white cards of stages 1, 4, 5
    card_bot = 0.375
    mid = lanes["base"]

    # ---------------------------------------------------------------- (1) measured yields
    stage(ax, 0.14, sy, 1, "Measured yields")
    F.T(ax, 0.165, fy, "4 leaving groups × 3 boron reagents", 5.3, F.SUB)
    F.rbox(ax, 0.13, card_bot, 1.23, card_top - card_bot, fc="white", ec=F.ARC_M, lw=0.6, r=0.05, z=2)
    gx, tw, tH, gap = 0.445, 0.275, 0.183, 0.025
    gtop = card_top - 0.145
    ycm = F.cmap(F.SEQ_PLUM)
    for j, b in enumerate(D.BORONS):
        F.T(ax, gx + j * (tw + gap) + tw / 2, gtop + 0.06, D.BORON_TEX[b], 5.6, F.INK, "semibold", ha="center")
    for i, lg in enumerate(D.LGS):
        yb = gtop - (i + 1) * tH - i * gap
        F.T(ax, gx - 0.045, yb + tH / 2, lg, 5.6, F.INK, "semibold", ha="right")
        for j, b in enumerate(D.BORONS):
            xb = gx + j * (tw + gap)
            if (lg, b) == D.TARGET:
                F.rbox(ax, xb, yb, tw, tH, fc="white", ec=F.ARC, lw=0.8, r=0.02, ls=(0, (2, 1.2)), z=4)
                F.T(ax, xb + tw / 2, yb + tH / 2 - 0.004, "?", 8.0, F.ARC, "bold", ha="center")
                continue
            t = D.tile((lg, b))[::-1] / 100.0
            ny, nx = t.shape
            ax.pcolormesh(np.linspace(xb, xb + tw, nx + 1), np.linspace(yb, yb + tH, ny + 1), t, cmap=ycm, vmin=0, vmax=1,
                          edgecolors="face", linewidth=0.15, zorder=3)
            ax.add_patch(Rectangle((xb, yb), tw, tH, fc="none", ec="white", lw=0.5, zorder=4))
    gbot = gtop - 4 * tH - 3 * gap
    cby = gbot - 0.10
    ax.pcolormesh(np.linspace(gx, gx + 0.42, 41), [cby, cby + 0.045], np.linspace(0, 1, 40)[None, :], cmap=ycm, vmin=0, vmax=1,
                  edgecolors="face", linewidth=0.1, zorder=3)
    F.T(ax, gx + 0.46, cby + 0.02, "yield 0–100%", 5.3, F.SUB)
    F.T(ax, 0.19, gbot - 0.205, "11 completed campaigns + target", 5.6, F.INK, "semibold")
    F.T(ax, 0.19, gbot - 0.30, "each tile: 7 bases × 11 ligands", 5.3, F.SUB)
    cyx = card_bot + 0.205
    F.T(ax, 0.19, cyx, "context", 5.3, F.SUB)
    x_, w_ = F.pill(ax, 0.50, cyx, "leaving group", 5.3, fc=F.LIG_T, color=F.INK, weight="semibold", ha="left", padx=0.035, h=0.105)
    F.pill(ax, x_ + w_ + 0.025, cyx, "boron", 5.3, fc=F.BASE_T, color=F.INK, weight="semibold", ha="left", padx=0.035, h=0.105)
    F.T(ax, 0.50, cyx - 0.11, "+ fingerprint similarity", 5.3, F.SUB)
    F.chevron(ax, 1.39, 1.52, mid, 0.15, F.ARC_M)

    # ---------------------------------------------------------------- (2) ANOVA terms and (3) factor-routed kernels
    lx0, lx1 = 1.56, 3.88
    stage(ax, 1.56, sy, 2, "ANOVA terms")
    stage(ax, 2.47, sy, 3, "Factor-routed kernels")
    F.T(ax, 1.585, fy, r"$y_c(x)=\Sigma_e\, f_e^{(c)}(x)$", 6.3, F.SUB)
    F.T(ax, 2.495, fy, r"$K^{(e)} = s_e^2\, \Sigma_b\, \pi_{e,b}\, G_b$", 6.3, F.SUB)
    ex_key = ("Cl", "Bpin")
    srcs = fit["sources"]
    vmax = max(max(w) for w in fit["weights"].values())
    wcm = F.cmap(["#ffffff", F.ARC_L, F.ARC, F.ARC_D])
    px, pw, ph = lx0 + 0.91, 0.78, 0.105
    for term, yc in lanes.items():
        c, cm_, ct = TERM_COL[term]
        F.rbox(ax, lx0, yc - lane_h / 2, lx1 - lx0, lane_h, fc="white", ec=cm_, lw=0.6, r=0.05, z=2)
        F.rbox(ax, lx0, yc - lane_h / 2, 0.045, lane_h, fc=c, ec="none", r=0.02, z=3)
        F.pill(ax, lx0 + 0.10, yc + 0.095, term, 6.0, fc=ct, color=F.INK, weight="bold", ha="left", padx=0.045, h=0.115)
        eff = D.main_effect(ex_key, FACTOR[term]).reindex(D.level_order(FACTOR[term])).values
        minibars(ax, lx0 + 0.12, yc - 0.08, {"ligand": 0.60, "base": 0.42, "solvent": 0.27}[term], 0.125, eff, c)
        F.arrow(ax, (lx0 + 0.78, yc), (lx0 + 0.90, yc), F.G2, lw=0.7, head=4)
        x = px
        for kname in ("universal", "leaving group", "boron reagent", "similarity"):
            v = route[term].get(kname, 0.0)
            if v <= 0:
                continue
            F.rbox(ax, x + 0.006, yc - ph / 2, pw * v - 0.012, ph, fc=KERNEL_COL[kname], ec="none", r=0.018, z=4)
            if pw * v > 0.13:
                F.T(ax, x + pw * v / 2, yc - 0.004, f"{v:.1f}", 5.6, "white" if kname != "universal" else F.INK, "bold", ha="center")
            x += pw * v
        F.arrow(ax, (px + pw + 0.03, yc), (px + pw + 0.15, yc), F.G2, lw=0.7, head=4)
        # how much the held-out target borrows from each completed campaign (kriging weights), laid out as in (1)
        mx, cw_, chh = px + pw + 0.19, 0.098, 0.072
        wts = dict(zip(srcs, fit["weights"][term]))
        my0 = yc - 2 * chh
        for i, lg in enumerate(D.LGS):
            for j, b in enumerate(D.BORONS):
                xb, yb = mx + j * cw_, my0 + (3 - i) * chh
                if (lg, b) == D.TARGET:
                    ax.add_patch(Rectangle((xb + 0.006, yb + 0.006), cw_ - 0.012, chh - 0.012, fc="white", ec=F.ARC, lw=0.6,
                                           ls=(0, (1.5, 1)), zorder=4))
                    continue
                v = max(wts[(lg, b)], 0.0) / vmax
                ax.add_patch(Rectangle((xb + 0.006, yb + 0.006), cw_ - 0.012, chh - 0.012, fc=wcm(v), ec=F.G1, lw=0.3, zorder=4))
    hy = lanes["ligand"] + lane_h / 2 + 0.055
    F.T(ax, px + 0.006, hy, r"learned weights $\pi_e$", 5.3, F.SUB)
    F.T(ax, lx1 - 0.01, hy, "target borrows from", 5.3, F.SUB, ha="right")
    ly = lanes["solvent"] - lane_h / 2 - 0.095
    F.T(ax, lx0 + 0.005, ly, "effects in one campaign", 5.3, F.SUB)
    F.T(ax, lx0 + 0.005, ly - 0.105, "+ interaction terms", 5.3, F.SUB)
    for r_, names in enumerate((("universal", "leaving group"), ("boron reagent", "similarity"))):
        kx = px
        for kname in names:
            F.rbox(ax, kx, ly - r_ * 0.105 - 0.03, 0.075, 0.06, fc=KERNEL_COL[kname], ec="none", r=0.012, z=4)
            F.T(ax, kx + 0.095, ly - r_ * 0.105 - 0.003, kname, 5.3, F.SUB)
            kx += 0.60
    F.T(ax, lx1 - 0.01, ly, "weight", 5.3, F.SUB, ha="right")
    ax.pcolormesh(np.linspace(lx1 - 0.32, lx1 - 0.01, 31), [ly - 0.13, ly - 0.085], np.linspace(0, 1, 30)[None, :], cmap=wcm, vmin=0,
                  vmax=1, edgecolors="face", linewidth=0.1, zorder=3)
    ax.add_patch(Rectangle((lx1 - 0.32, ly - 0.13), 0.31, 0.045, fc="none", ec=F.G1, lw=0.3, zorder=4))
    F.T(ax, lx1 - 0.35, ly - 0.108, "0", 4.8, F.MUTED, ha="right")
    F.chevron(ax, 3.91, 4.04, mid, 0.15, F.ARC_M)

    # ---------------------------------------------------------------- (4) decision-aligned Gibbs weights
    dx, dw = 4.07, 1.02
    T_ = card_top
    stage(ax, dx - 0.01, sy, 4, "Gibbs weights")
    F.T(ax, dx + 0.015, fy, "decision-aligned (walk loss)", 5.3, F.SUB)
    F.rbox(ax, dx, card_bot, dw, T_ - card_bot, fc="white", ec=F.ARC_M, lw=0.6, r=0.05, z=2)
    F.T(ax, dx + dw / 2, T_ - 0.125, r"$w_\eta(\mathcal{S}) \propto \pi(\mathcal{S})\,e^{-\eta\,\Sigma_s\, l_s(\mathcal{S})}$", 6.4, F.INK, ha="center")
    F.T(ax, dx + 0.07, T_ - 0.28, "walk loss $l_s$: rank of the first", 5.3, F.SUB)
    F.T(ax, dx + 0.07, T_ - 0.37, "near-optimal condition", 5.3, F.SUB)
    n_show, sq, sgap = 8, 0.088, 0.018                       # ARC's zero-shot ranking of the held-out target (real)
    sx0 = dx + (dw - (n_show * sq + (n_show - 1) * sgap)) / 2
    yq = T_ - 0.585
    gcm = F.cmap(F.SEQ_PLUM)
    for i, v in enumerate(fit["top_rel"][:n_show]):
        xq = sx0 + i * (sq + sgap)
        F.rbox(ax, xq, yq, sq, sq, fc=gcm(v), ec=F.G2, lw=0.3, r=0.015, z=4)
        F.T(ax, xq + sq / 2, yq - 0.055, str(i + 1), 4.8, F.MUTED, ha="center")
        if i + 1 == fit["walk"]:
            ax.add_patch(Circle((xq + sq / 2, yq + sq / 2), sq * 0.86, fc="none", ec=F.INK, lw=0.8, zorder=6))
    F.T(ax, dx + dw / 2, T_ - 0.735, "example: the new target", 5.3, F.SUB, ha="center")
    F.rich(ax, dx + dw / 2, T_ - 0.85, [("first hit at rank ", {"color": F.SUB}), (f"{fit['walk']}", {"weight": "bold"}),
                                        (f" of {story['n_conditions']}", {"color": F.SUB})], 5.7, ha="center")
    F.rich(ax, dx + dw / 2, T_ - 0.95, [("nearest case alone: ", {"color": F.SUB}), (f"{story['walk_nearest']}", {"weight": "bold"})],
           5.7, ha="center")
    ax.plot([dx + 0.08, dx + dw - 0.08], [T_ - 1.045] * 2, color=F.GRID, lw=0.6, zorder=3)
    F.T(ax, dx + 0.07, T_ - 1.13, "evidence for the options", 5.3, F.SUB)
    F.T(ax, dx + dw - 0.07, T_ - 1.13, "$z$", 6.3, F.INK, ha="right")
    zs = [0.42, 0.95, 0.30, 0.62]                             # schematic option scores
    bx0, bwid, yb0, bhh = dx + 0.12, 0.105, card_bot + 0.10, 0.20
    for i, v in enumerate(zs):
        xb = bx0 + i * 0.155
        F.rbox(ax, xb, yb0, bwid, bhh * v, fc=F.ARC if v == max(zs) else F.ARC_M, ec="none", r=0.015, z=4)
        F.T(ax, xb + bwid / 2, yb0 - 0.045, "ABCD"[i], 5.0, F.SUB, ha="center")
    gxm = bx0 + 4 * 0.155 + 0.01
    ax.plot([gxm, gxm], [yb0 + bhh * 0.62, yb0 + bhh * 0.95], color=F.INK, lw=0.6, zorder=5)
    for yy in (yb0 + bhh * 0.62, yb0 + bhh * 0.95):
        ax.plot([gxm - 0.02, gxm], [yy, yy], color=F.INK, lw=0.6, zorder=5)
    F.T(ax, gxm + 0.035, yb0 + bhh * 0.785, "$g$", 6.3, F.INK)

    # ---------------------------------------------------------------- (5) dual frozen-LLM interface
    ix, iw = 5.25, 1.35
    stage(ax, ix - 0.02, sy, 5, "Frozen-LLM interface")
    F.T(ax, ix + 0.005, fy, "the LLM stays frozen in both modes", 5.3, F.SUB)
    gh = 0.70
    gy0 = T_ - gh
    cy0, ch_ = card_bot, T_ - gh - 0.10 - card_bot
    ya = (card_bot + T_) / 2
    F.elbow(ax, [(dx + dw, ya), (dx + dw + 0.08, ya), (dx + dw + 0.08, gy0 + gh / 2), (ix, gy0 + gh / 2)], F.ARC, lw=0.9, head=5, r=0.04)
    F.elbow(ax, [(dx + dw, ya), (dx + dw + 0.08, ya), (dx + dw + 0.08, cy0 + ch_ / 2), (ix, cy0 + ch_ / 2)], F.ARC, lw=0.9, head=5, r=0.04)
    # 5a Logit Gate (open weights)
    F.rbox(ax, ix, gy0, iw, gh, fc="white", ec=F.GOLD, lw=0.7, r=0.05, z=2)
    F.T(ax, ix + 0.07, gy0 + gh - 0.095, "Logit Gate", 6.6, F.INK, "bold")
    F.T(ax, ix + 0.07, gy0 + gh - 0.20, "open weights: Qwen3, Llama3", 5.2, F.SUB)
    F.icon(ax, "robot", ix + iw - 0.16, gy0 + gh - 0.15, 0.20)
    F.icon(ax, "snowflake", ix + iw - 0.07, gy0 + gh - 0.07, 0.085)
    F.T(ax, ix + 0.07, gy0 + gh - 0.33, r"$s(x)=\log p_{\mathrm{LLM}}(x)+\lambda\,z(x)$", 6.2, F.INK)
    F.T(ax, ix + 0.07, gy0 + gh - 0.455, r"$\lambda=\exp(\theta_0+\theta_1 g+\theta_2 c)$", 6.2, F.INK)
    F.icon(ax, "fire", ix + 0.115, gy0 + 0.10, 0.11)
    F.T(ax, ix + 0.20, gy0 + 0.14, r"3 parameters $\theta$, fitted with", 5.2, F.SUB)
    F.T(ax, ix + 0.20, gy0 + 0.055, "the engine's own walk loss", 5.2, F.SUB)
    # 5b Evidence Card (APIs)
    F.rbox(ax, ix, cy0, iw, ch_, fc="white", ec=F.G2, lw=0.7, r=0.05, z=2)
    F.T(ax, ix + 0.07, cy0 + ch_ - 0.095, "Evidence Card", 6.6, F.INK, "bold")
    F.T(ax, ix + 0.07, cy0 + ch_ - 0.20, "APIs: GLM-4.7, GPT-6-Luna", 5.2, F.SUB)
    F.icon(ax, "robot", ix + iw - 0.16, cy0 + ch_ - 0.15, 0.20)
    F.icon(ax, "snowflake", ix + iw - 0.07, cy0 + ch_ - 0.07, 0.085)
    kx0, ky0, kw, kh = ix + 0.07, cy0 + 0.15, iw - 0.14, 0.355
    F.rbox(ax, kx0, ky0, kw, kh, fc=F.ARC_T, ec=F.ARC_M, lw=0.5, r=0.03, z=3)
    # the card as scripts/plugin/common.py:card() writes it: what the evidence is, a score per option, the ranking
    F.T(ax, kx0 + 0.05, ky0 + kh - 0.07, "from the measurements only:", 5.3, F.SUB)
    F.T(ax, kx0 + 0.05, ky0 + kh - 0.175, "standardised score per option", 5.3, F.SUB)
    F.T(ax, kx0 + 0.05, ky0 + kh - 0.283, "ranking   B  ›  D  ›  A  ›  C", 5.3, F.INK, "semibold")
    F.T(ax, ix + 0.07, cy0 + 0.075, "prepended to the prompt; no training", 5.2, F.SUB)

    # ---------------------------------------------------------------- footer
    fty = BY0 + 0.165
    F.icon(ax, "snowflake", 0.21, fty, 0.11)
    F.T(ax, 0.30, fty - 0.003, "LLM weights stay frozen; the LLM never supplies values", 5.8, F.SUB)
    tail = [("9 held-out tables, nearest case misleads:  ", {"color": F.SUB}), (rng(lo_d, hi_d), {"weight": "bold"}),
            ("  →  ", {"color": F.SUB}), (rng(lo_a, hi_a), {"weight": "bold", "color": F.ARC_D})]
    tw_ = sum(F.text_w(t, 5.8, k.get("weight", "regular")) for t, k in tail)
    F.icon(ax, "check-mark-button", 6.58 - tw_ - 0.10, fty, 0.11)
    F.rich(ax, 6.58 - tw_, fty - 0.003, tail, 5.8)


def main():
    fig, ax = F.canvas(W, H)
    story = D.nearest_case_story()
    fit = D.arc_fit()
    route = D.routing_weights()
    res = json.loads((F.ROOT / "runs/results/plugin/results.json").read_text())["backbones"]
    mis = {a: [res[b]["heldout"]["Z|misleads"]["acc"][a] * 100 for b in ("qwen3-8b", "llama-3.1-8b")] for a in ("A1", "A2", "A3")}
    lo_d, hi_d = min(mis["A1"]), max(mis["A1"])
    lo_a, hi_a = min(mis["A3"] + mis["A2"]), max(mis["A3"] + mis["A2"])
    conventional(ax, story, lo_d, hi_d)
    arc_band(ax, story, fit, route, lo_d, hi_d, lo_a, hi_a)
    F.save(fig, "fig_arc_overview")
    print("H = %.2f in" % H)
    print("nearest:", story["nearest"], "best", story["nearest_best_names"], "yield on target", story["yield_on_target"],
          "target best", story["target_best"], "walk nearest", story["walk_nearest"], "ARC walk", fit["walk"])
    print("misleads A1", mis["A1"], "A3", mis["A3"], "A2", mis["A2"])
    print("kriging weights:", {t: dict(zip(["|".join(s) for s in fit["sources"]], np.round(w, 2))) for t, w in fit["weights"].items()})


if __name__ == "__main__":
    main()

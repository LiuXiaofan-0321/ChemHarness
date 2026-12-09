"""Figure 1: relatedness depends on the condition (Suzuki-Miyaura screen T1, Perera et al. 2018).

(a) The catalytic cycle: the ligand acts on oxidative addition, which sees the leaving group; the base acts on
    transmetalation, which sees the boron reagent. Structures are drawn by RDKit.
(b) Measured data. For the target 6-chloroquinoline + indazolyl boronic acid, three past substrate pairs with almost
    the same fingerprint similarity (mean Morgan-2 Tanimoto of the two partners) and the Pearson correlation of their
    ligand and base main effects (on relative yield) with the target's.

All numbers are computed from data/raw/hte_suzuki/experiment_index.csv by scripts/figures/t1data.py.
Usage: .venv/bin/python -I scripts/figures/fig1_mechanism.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from matplotlib.patches import Rectangle

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figlib as F  # noqa: E402
import t1data as D  # noqa: E402

W, H = 6.75, 2.44
LG_SMI = {"Cl": "Clc1ccc2ncccc2c1", "Br": "Brc1ccc2ncccc2c1", "I": "Ic1ccc2ncccc2c1", "OTf": "[*]c1ccc2ncccc2c1"}
NUC_SMI = "Cc1ccc2c(cnn2[*])c1[*]"            # atom 9: N-substituent (THP), atom 11: boron group
ROWS = [(("Cl", "Bpin"), "same leaving group", "lg"), (("Br", "B(OH)2"), "same boron reagent", "boron"),
        (("Cl", "BF3K"), "nearest by fingerprint", "near")]


def electrophile(lg):
    return F.prep_mol(LG_SMI[lg], labels={0: "TfO"} if lg == "OTf" else None)


def nucleophile(boron):
    return F.prep_mol(NUC_SMI, labels={9: "THP", 11: D.BORON_RD[boron]})


def pair(ax, x, y, key, bond=0.084, shared=(True, True)):
    """Draw electrophile + nucleophile centred vertically on y, starting at x. Shared features get a colour halo,
    features that differ from the target a grey one. Returns the right edge."""
    e, n = electrophile(key[0]), nucleophile(key[1])
    we, _ = F.mol_size(e, bond)
    wn, _ = F.mol_size(n, bond)
    F.draw_mol(ax, e, x + we / 2, y, bond=bond, lw=0.6, halos={0: F.LIG_M if shared[0] else F.G1})
    F.T(ax, x + we + 0.065, y, "+", 7.0, F.SUB, ha="center")
    F.draw_mol(ax, n, x + we + 0.13 + wn / 2, y, bond=bond, lw=0.6, halos={11: F.BASE_M if shared[1] else F.G1})
    return x + we + 0.13 + wn


def panel_a(ax):
    F.T(ax, 0.08, H - 0.13, "(a)", 8.0, F.INK, "bold")
    F.T(ax, 0.29, H - 0.13, "Each condition acts on one step of the catalytic cycle", 7.6, F.INK, "semibold")
    C, R = np.array([0.95, 1.16]), 0.60
    # the cycle: oxidative addition (ligand, blue), transmetalation (base, orange), reductive elimination
    F.arc_arrow(ax, C, R, 70, -21, F.LIG, lw=2.0, head=0.10)
    F.arc_arrow(ax, C, R, -61, -119, F.BASE, lw=2.0, head=0.10)
    F.arc_arrow(ax, C, R, -159, -250, F.G2, lw=2.0, head=0.10)
    node = lambda th: C + R * np.array([np.cos(np.radians(th)), np.sin(np.radians(th))])  # noqa: E731
    for th, lab in ((90, r"L$_n$Pd$^{0}$"), (-40, r"Ar–Pd$^{\mathrm{II}}$–X"), (220, r"Ar–Pd$^{\mathrm{II}}$–Ar$'$")):
        p = node(th)
        F.pill(ax, p[0], p[1], lab, 6.2, fc="white", ec=F.G2, color=F.INK, weight="semibold", padx=0.05, h=0.15, lw=0.6)
    F.T(ax, C[0] + 0.27, C[1] + 0.25, "oxidative\naddition", 5.9, F.LIG_D, "semibold", ha="center", ls=1.0)
    F.T(ax, C[0] - 0.27, C[1] + 0.25, "reductive\nelimination", 5.9, F.SUB, "semibold", ha="center", ls=1.0)
    F.T(ax, C[0], C[1] - 0.15, "transmetalation", 5.9, F.BASE_D, "semibold", ha="center")
    # product leaves
    pr = node(152)
    F.arrow(ax, (pr[0] - 0.045, pr[1] + 0.03), (0.21, 1.92), F.G2, lw=1.0, head=5.5, rad=-0.22)
    F.T(ax, 0.25, 2.03, r"Ar–Ar$'$", 6.4, F.INK, "semibold", ha="center")
    F.T(ax, 0.25, 2.14, "product", 5.4, F.MUTED, ha="center")

    # callout: ligand -> oxidative addition -> leaving group
    cx0, cw = 1.84, 1.44
    y0, ch = 1.33, 0.84
    F.rbox(ax, cx0, y0, cw, ch, fc=F.LIG_T, ec=F.LIG_M, lw=0.7, r=0.07, z=2)
    xp, wp = F.pill(ax, cx0 + 0.08, y0 + ch - 0.14, "Ligand", 6.8, fc=F.LIG, color="white", weight="bold", ha="left", padx=0.06, h=0.16)
    F.T(ax, xp + wp + 0.05, y0 + ch - 0.143, "acts on oxidative addition,", 6.0, F.INK)
    F.icon(ax, "eye", cx0 + 0.16, y0 + ch - 0.33, 0.13)
    F.rich(ax, cx0 + 0.27, y0 + ch - 0.333, [("which sees the ", {}), ("leaving group", {"weight": "bold"})], 6.1)
    e = electrophile("Cl")
    F.draw_mol(ax, e, cx0 + 0.33, y0 + 0.215, bond=0.092, lw=0.65, halos={0: F.LIG_M})
    F.T(ax, cx0 + 0.33, y0 + 0.05, "Ar–X", 5.6, F.SUB, "semibold", ha="center")
    F.T(ax, cx0 + 0.66, y0 + 0.285, "X =", 5.8, F.SUB)
    x = cx0 + 0.66
    for lab in ("Cl", "Br", "I", "OTf"):
        x0_, w_ = F.pill(ax, x, y0 + 0.145, lab, 5.8, fc="white", ec=F.LIG_M, color=F.INK, weight="semibold", ha="left", padx=0.04,
                         h=0.125, lw=0.6)
        x = x0_ + w_ + 0.03
    a_in = node(26)
    F.arrow(ax, (cx0, y0 + 0.30), (a_in[0] + 0.035, a_in[1] + 0.012), F.LIG, lw=1.2, head=6, rad=0.18)

    # callout: base -> transmetalation -> boron reagent
    y1 = 0.07
    F.rbox(ax, cx0, y1, cw, ch, fc=F.BASE_T, ec=F.BASE_M, lw=0.7, r=0.07, z=2)
    xp, wp = F.pill(ax, cx0 + 0.08, y1 + ch - 0.14, "Base", 6.8, fc=F.BASE, color="white", weight="bold", ha="left", padx=0.06, h=0.16)
    F.T(ax, xp + wp + 0.05, y1 + ch - 0.143, "acts on transmetalation,", 6.0, F.INK)
    F.icon(ax, "eye", cx0 + 0.16, y1 + ch - 0.33, 0.13)
    F.rich(ax, cx0 + 0.27, y1 + ch - 0.333, [("which sees the ", {}), ("boron reagent", {"weight": "bold"})], 6.1)
    n = nucleophile("B(OH)2")
    F.draw_mol(ax, n, cx0 + 0.32, y1 + 0.235, bond=0.082, lw=0.65, halos={11: F.BASE_M})
    F.T(ax, cx0 + 0.66, y1 + 0.365, r"Ar$'$–[B], [B] =", 5.8, F.SUB)
    x = cx0 + 0.66
    for i, lab in enumerate((r"B(OH)$_2$", "Bpin", r"BF$_3$K")):
        if i == 2:
            x = cx0 + 0.66
        x0_, w_ = F.pill(ax, x, y1 + (0.225 if i < 2 else 0.09), lab, 5.8, fc="white", ec=F.BASE_M, color=F.INK, weight="semibold",
                         ha="left", padx=0.04, h=0.125, lw=0.6)
        x = x0_ + w_ + 0.03
    b_in = node(-80)
    F.arrow(ax, (cx0, y1 + 0.38), (b_in[0] + 0.015, b_in[1] - 0.04), F.BASE, lw=1.2, head=6, rad=-0.2)

    # take-away between the two callouts
    F.T(ax, cx0 + cw / 2, (y0 + y1 + ch) / 2 + 0.055, "one reaction, two conditions:", 6.2, F.SUB, "semibold", ha="center", style="italic")
    F.T(ax, cx0 + cw / 2, (y0 + y1 + ch) / 2 - 0.055, "two different sets of related substrates", 6.2, F.INK, "semibold", ha="center",
        style="italic")


def panel_b(ax):
    bx = 3.46
    F.T(ax, bx, H - 0.13, "(b)", 8.0, F.INK, "bold")
    F.T(ax, bx + 0.21, H - 0.13, "Equally similar in description, not in effect", 7.6, F.INK, "semibold")
    F.T(ax, 6.68, H - 0.133, "measured, 12 × 308 screen", 5.8, F.MUTED, ha="right")
    # columns
    sx, sw = bx + 1.10, 0.42                             # similarity bars
    ex0, ex1, lo, hi = 5.52, 6.44, -0.65, 1.05           # effect axis (inches) and its data range
    X = lambda v: ex0 + (v - lo) / (hi - lo) * (ex1 - ex0)   # noqa: E731
    hy = H - 0.36
    F.T(ax, bx + 0.02, hy, "substrate pair", 5.8, F.SUB, "semibold")
    F.T(ax, sx, hy, "fingerprint\nsimilarity", 5.8, F.SUB, "semibold", ha="left", ls=1.0)
    F.T(ax, (ex0 + ex1) / 2, hy, "correlation of its effects\nwith the target's", 5.8, F.SUB, "semibold", ha="center", ls=1.0)
    rh = 0.425
    ty = hy - 0.13 - rh / 2                               # target row centre
    F.rbox(ax, bx - 0.03, ty - rh / 2 + 0.01, 6.71 - bx, rh - 0.02, fc=F.G_T, ec="none", r=0.05, z=1)
    pair(ax, bx + 0.05, ty, D.TARGET)
    F.pill(ax, sx, ty + 0.10, "target", 5.5, fc=F.INK, color="white", weight="bold", ha="left", padx=0.05, h=0.11)
    lx = sx
    for lab, col in (("ligand effect", F.LIG), ("base effect", F.BASE)):   # legend in the target row
        F.rbox(ax, lx, ty - 0.105, 0.11, 0.07, fc=col, ec="none", r=0.02, z=4)
        F.T(ax, lx + 0.15, ty - 0.073, lab, 6.0, F.INK)
        lx += 0.15 + F.text_w(lab, 6.0) + 0.16
    ys = [ty - (i + 1) * rh for i in range(3)]
    ybot = ys[-1] - rh / 2 + 0.03
    for v in (-0.5, 0.0, 0.5, 1.0):                         # grid of the effect axis
        ax.plot([X(v), X(v)], [ybot, ys[0] + rh / 2 - 0.03], color=F.AXIS if v == 0 else F.GRID, lw=0.6 if v == 0 else 0.5, zorder=1)
        F.T(ax, X(v), ybot - 0.07, f"{v:g}".replace("-", "−"), 5.6, F.SUB, ha="center")
    F.T(ax, (ex0 + ex1) / 2, ybot - 0.18, "Pearson $r$ of main effects", 5.8, F.SUB, ha="center")
    for (key, tag, kind), y in zip(ROWS, ys):
        if y != ys[0]:
            ax.plot([bx, 6.66], [y + rh / 2, y + rh / 2], color=F.GRID, lw=0.5, zorder=1)
        shared = (key[0] == D.TARGET[0], key[1] == D.TARGET[1])
        pair(ax, bx + 0.05, y, key, shared=shared)
        fc = {"lg": F.LIG_T, "boron": F.BASE_T, "near": F.G_T}[kind]
        F.pill(ax, sx, y + 0.10, tag, 5.5, fc=fc, color=F.INK, weight="semibold", ha="left", padx=0.045, h=0.11)
        sim = D.tanimoto(D.TARGET, key)                     # fingerprint similarity
        F.rbox(ax, sx, y - 0.10, sw, 0.075, fc=F.G_T, ec="none", r=0.02, z=2)
        F.rbox(ax, sx, y - 0.10, sw * sim, 0.075, fc=F.G3, ec="none", r=0.02, z=3)
        F.T(ax, sx + sw + 0.04, y - 0.065, f"{sim:.2f}", 6.2, F.INK, "semibold")
        for fac, col, dy in (("Ligand_SMILES", F.LIG, 0.01), ("Base_SMILES", F.BASE, -0.10)):   # effect correlations
            r = D.effect_corr(D.TARGET, key, fac)
            x0, x1 = sorted((X(0), X(r)))
            F.rbox(ax, x0, y + dy - 0.04, max(x1 - x0, 0.012), 0.08, fc=col, ec="none", r=0.02, z=3)
            ax.add_patch(Rectangle((X(0) - (0.02 if r < 0 else 0), y + dy - 0.04), 0.02, 0.08, fc=col, ec="none", zorder=3))
            F.T(ax, max(X(r), X(0)) + 0.03, y + dy - 0.003, f"{r:+.2f}".replace("-", "−"), 5.9, F.INK,
                "semibold" if abs(r) > 0.5 else "regular", ha="left")
            print(key, D.FNAME[fac], round(r, 3), "tanimoto", round(sim, 3))
    F.T(ax, sx + sw / 2, ybot - 0.07, "almost equal", 5.6, F.SUB, ha="center", style="italic")


def main():
    fig, ax = F.canvas(W, H)
    panel_a(ax)
    ax.plot([3.34, 3.34], [0.08, H - 0.26], color=F.GRID, lw=0.6, zorder=1)
    panel_b(ax)
    F.save(fig, "fig_mechanism")


if __name__ == "__main__":
    main()

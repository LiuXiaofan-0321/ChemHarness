"""Figures for the transfer-kernel analysis.

fig_kernel.png          one panel per factor: mean agreement (Pearson r of main-effect profiles) of campaign pairs that
                        do / do not share the role feature, and of pairs in the lower / upper half of Tanimoto and of
                        text similarity; 95% campaign-bootstrap CIs; dashed line = mean agreement (no similarity).
fig_kernel_partial.png  partial correlations (role | Tanimoto, text; Tanimoto | role, text; text | role, Tanimoto) with
                        campaign-bootstrap CIs, one row per factor.
Colours: first three slots of the validated categorical palette (blue / orange / aqua), plus distinct marker shapes so
the figure reads in greyscale print.
Usage: .venv/bin/python -I scripts/mech_role/plot_kernel.py --tables SUZUKI BH AMIDE DEOXYF ARYL
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tables as T  # noqa: E402

COL = {"role": "#2a78d6", "tanimoto": "#eb6834", "text": "#1baf7a"}
MRK = {"role": "o", "tanimoto": "s", "text": "^"}
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#d9d8d4"
NB = 2000
NAMES = {"SUZUKI": "Suzuki", "BH": "Buchwald-Hartwig", "AMIDE": "Amide", "DEOXYF": "Deoxyfluor.*",
         "ARYL": "C-H arylation*"}


def group_ci(y, g, i, j, n, rng):
    """Mean of y over pairs with g True, campaign-bootstrap CI (resample campaigns, keep pairs of two drawn campaigns)."""
    pt = float(np.mean(y[g])) if g.any() else np.nan
    bs = []
    for _ in range(NB):
        cnt = np.bincount(rng.integers(0, n, n), minlength=n)
        w = cnt[i] * cnt[j] * g
        if w.sum() > 0:
            bs.append(float((w * y).sum() / w.sum()))
    return pt, (np.percentile(bs, 2.5), np.percentile(bs, 97.5)) if bs else (np.nan, np.nan)


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=7.5)
    ax.yaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables", nargs="+", default=list(T.TABLES))
    a = ap.parse_args()
    rng = np.random.default_rng(0)
    panels = []
    for tb in a.tables:
        p = T.OUT / "kernel" / f"{tb}.json"
        if not p.exists():
            continue
        d = json.loads(p.read_text())
        for f, r in d["factor"].items():
            panels.append((tb, f, r, d["n_campaigns"]))
    ncol = 3
    nrow = int(np.ceil(len(panels) / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(7.2, 2.05 * nrow), sharey=True)
    axes = np.atleast_2d(axes)
    for k, (tb, f, r, n) in enumerate(panels):
        ax = axes[k // ncol, k % ncol]
        style(ax)
        sc = r["pairs_scatter"]
        y = np.array(sc["y"])
        i, j = np.array(sc["i"]), np.array(sc["j"])
        ok = ~np.isnan(y)
        y, i, j = y[ok], i[ok], j[ok]
        b, c = np.array(sc["b"])[ok], np.array(sc["c"])[ok]
        groups = []
        if sc["a"] is not None:
            av = np.array(sc["a"])[ok] == 1
            groups.append(("role", ~av, av, "role\nfeature"))
        else:
            groups.append(("role", None, None, "role\nfeature"))
        groups.append(("tanimoto", b <= np.median(b), b > np.median(b), "Tanimoto"))
        groups.append(("text", c <= np.median(c), c > np.median(c), "text"))
        ax.axhline(float(np.mean(y)), color=MUTED, lw=0.9, ls=(0, (4, 3)), zorder=1)
        for gi, (key, lo, hi, lab) in enumerate(groups):
            x0 = gi * 1.0
            if lo is None:
                ax.text(x0 + 0.15, -0.7, "role feature\nconstant", ha="center", va="center", fontsize=6.5, color=MUTED)
                continue
            pts = []
            for xx, g, filled in ((x0, lo, False), (x0 + 0.3, hi, True)):
                m, (l, h) = group_ci(y, g, i, j, n, rng)
                pts.append((xx, m))
                ax.plot([xx, xx], [l, h], color=COL[key], lw=1.2, zorder=2)
                ax.plot(xx, m, MRK[key], ms=5.5, mfc=COL[key] if filled else "white", mec=COL[key], mew=1.3, zorder=3)
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=COL[key], lw=1.0, zorder=2)
        ax.set_xticks([0.15, 1.15, 2.15])
        ax.set_xticklabels([g[3] for g in groups], fontsize=7)
        ax.set_xlim(-0.35, 2.65)
        ax.set_ylim(-1.0, 1.0)
        pa = r["pearson"]["point"]
        ci = r["pearson"]["ci"]
        role = r["role_attr"] or "none"
        title = f"{NAMES[tb]}: {f}  (role: {role})"
        ax.set_title(title, fontsize=7.5, color=INK, loc="left")
        if "coef_a" in pa:
            ca = ci.get("coef_a", [np.nan, np.nan])
            ax.text(0.98, 0.04, f"role | Tan, text: {pa['coef_a']:+.2f} [{ca[0]:+.2f}, {ca[1]:+.2f}]",
                    transform=ax.transAxes, ha="right", va="bottom", fontsize=6.3, color=INK)
        if k % ncol == 0:
            ax.set_ylabel("profile agreement (r)", fontsize=7.5, color=INK)
    for k in range(len(panels), nrow * ncol):
        axes[k // ncol, k % ncol].axis("off")
    handles = [plt.Line2D([], [], marker="o", ls="", mfc="white", mec=INK, label="not shared / lower half"),
               plt.Line2D([], [], marker="o", ls="", mfc=INK, mec=INK, label="shared / upper half"),
               plt.Line2D([], [], color=MUTED, ls=(0, (4, 3)), label="mean agreement (no similarity)")]
    handles += [plt.Line2D([], [], marker=MRK[k], color=COL[k], label=lab)
                for k, lab in (("role", "role feature"), ("tanimoto", "Tanimoto (substrates)"), ("text", "text (names+SMILES)"))]
    fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=6.8, frameon=False, bbox_to_anchor=(0.5, 0.012))
    if any(p[0] in T.NEW_TABLES for p in panels):
        fig.text(0.5, 0.002, "* roles pre-registered before any outcome statistic", fontsize=6.3, color=MUTED, ha="center")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    out = T.OUT / "fig_kernel.png"
    fig.savefig(out, dpi=220)
    print("wrote", out)

    # partial correlations forest
    fig, ax = plt.subplots(figsize=(6.4, 0.34 * len(panels) + 0.9))
    style(ax)
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=GRID, lw=0.6)
    labels = []
    for k, (tb, f, r, n) in enumerate(panels):
        yk = len(panels) - 1 - k
        labels.append((yk, f"{NAMES[tb]}: {f} ({r['role_attr'] or 'none'})"))
        for o, key, nm in ((0.22, "role", "pr_a"), (0.0, "tanimoto", "pr_b"), (-0.22, "text", "pr_c")):
            v = r["pearson"]["point"].get(nm)
            ci = r["pearson"]["ci"].get(nm)
            if v is None or ci is None:
                continue
            ax.plot(ci[:2], [yk + o] * 2, color=COL[key], lw=1.3)
            ax.plot(v, yk + o, MRK[key], color=COL[key], ms=5)
    ax.axvline(0, color=MUTED, lw=0.9)
    ax.set_yticks([l[0] for l in labels])
    ax.set_yticklabels([l[1] for l in labels], fontsize=7)
    ax.set_xlabel("partial correlation with profile agreement (95% campaign-bootstrap CI)", fontsize=7.5)
    handles = [plt.Line2D([], [], marker=MRK[k], color=COL[k], label=lab)
               for k, lab in (("role", "role feature | Tanimoto, text"), ("tanimoto", "Tanimoto | role, text"),
                              ("text", "text | role, Tanimoto"))]
    ax.legend(handles=handles, fontsize=6.8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3)
    fig.tight_layout()
    out = T.OUT / "fig_kernel_partial.png"
    fig.savefig(out, dpi=220)
    print("wrote", out)


if __name__ == "__main__":
    main()

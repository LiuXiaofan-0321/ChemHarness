"""Figure 2: why LLMs given data fall short (three panels, one visual language: grey = LLM + data, plum = effect space).

(a) RxnOptBench, accuracy by familiarity stratum for three LLMs shown the measured rows and for the structured
    reading of the same rows (runs/results/similarity/a1a2.json, A2 pooled; pre-registered strata).
(b) Spearman correlation of a similarity with effect similarity on five held-out tables, per-target mean
    (runs/results/a3/a3.json): three description-space similarities and the relatedness ARC learns.
(c) Nine held-out tables, zero-shot setting Z: accuracy where the nearest case suffices and where it misleads, for
    five LLMs given the similar cases, the same LLMs with no data, and ARC
    (runs/results/plugin/results.json for Qwen3 / Llama3; runs/results/test_L3/results.json for the API LLMs).

Usage: .venv/bin/python -I scripts/figures/fig2_diagnosis.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figlib as F  # noqa: E402

W, H = 6.75, 1.92
R = F.ROOT / "runs" / "results"


def marker_line(ax, xs, ys, color, marker="o", lw=1.3, ms=3.6, z=4, alpha=1.0):
    ax.plot(xs, ys, color=color, lw=lw, zorder=z, alpha=alpha, solid_capstyle="round")
    ax.plot(xs, ys, ls="none", marker=marker, ms=ms, mfc=color, mec="white", mew=0.7, zorder=z + 0.5, alpha=alpha)


def panel_a(fig):
    d = json.loads((R / "similarity/a1a2.json").read_text())["A2"]["pooled"]
    models = [("glm-4.5-air", "GLM-4.5-Air", "o"), ("glm-4.7", "GLM-4.7", "s"), ("gpt-6-luna", "GPT-6-Luna", "^")]
    strata = ["familiar", "mixed", "unfamiliar"]
    ax = F.inset(fig, 0.36, 0.57, 1.84, 1.07)
    ax.set_xlim(-0.30, 3.50)
    ax.set_ylim(0, 90)
    F.style_axis(ax)
    xs = np.arange(3)
    chance = [100 * np.mean([d[m]["strata"][s]["chance"] for m, _, _ in models]) for s in strata]
    ax.plot(xs, chance, color=F.INK, lw=0.8, ls=(0, (1, 1.6)), zorder=3)
    llm, sep = {}, {}
    for m, _, mk in models:
        llm[m] = [100 * d[m]["strata"][s]["refs"] for s in strata]
        sep[m] = [100 * d[m]["strata"][s]["sep"] for s in strata]
        marker_line(ax, xs, sep[m], F.ARC, mk, lw=1.1, ms=3.4)
        marker_line(ax, xs, llm[m], F.G3, mk, lw=1.1, ms=3.4)
    ax.set_xticks(xs)
    ax.set_xticklabels(["familiar", "intermediate", "unfamiliar"])
    ax.set_yticks([0, 25, 50, 75])
    ax.set_ylabel("accuracy (%)")
    ax.tick_params(axis="x", length=0)
    # direct labels at the unfamiliar end
    s_lo, s_hi = min(v[2] for v in sep.values()), max(v[2] for v in sep.values())
    l_lo, l_hi = min(v[2] for v in llm.values()), max(v[2] for v in llm.values())
    ax.text(2.20, s_hi + 13.0, "structured reading", fontsize=6.0, color=F.INK, fontweight="semibold", va="center")
    ax.text(2.20, s_hi + 4.5, f"{s_lo:.0f}–{s_hi:.0f}%", fontsize=6.2, color=F.INK, fontweight="bold", va="center")
    ax.text(2.20, l_lo - 5.0, "LLM + rows", fontsize=6.0, color=F.INK, fontweight="semibold", va="center")
    ax.text(2.20, l_lo - 13.5, f"{l_lo:.0f}–{l_hi:.0f}% (chance)", fontsize=6.2, color=F.INK, fontweight="bold", va="center")
    ax.text(0.42, chance[0] - 12.5, "chance", fontsize=5.6, color=F.SUB, va="center", ha="center", style="italic")
    gaps = [100 * d[m]["tests"]["unfamiliar: sep - refs"][0] for m, _, _ in models]
    xb = 2.13
    ax.plot([xb, xb], [l_hi + 3.5, s_lo - 3.5], color=F.INK, lw=0.6, zorder=5)
    ax.text(xb + 0.07, (l_hi + s_lo) / 2, f"+{min(gaps):.0f}–{max(gaps):.0f} pts", fontsize=5.8, color=F.SUB, va="center")
    for i, (_, name, mk) in enumerate(models):                       # marker key for the three backbones
        ax.plot([2.27], [84 - i * 8.2], ls="none", marker=mk, ms=3.2, mfc=F.G3, mec="white", mew=0.6, zorder=6, clip_on=False)
        ax.text(2.40, 84 - i * 8.2 - 0.4, name, fontsize=5.2, color=F.SUB, va="center")
    F.panel_title(ax, "a", "Accuracy tracks familiarity", size=7.6, dy=0.075, x=-0.17)
    print("panel a: unfamiliar LLM+rows", [round(v[2], 1) for v in llm.values()], "structured", [round(v[2], 1) for v in sep.values()],
          "gap", [round(g, 1) for g in gaps], "chance", [round(c, 1) for c in chance])
    return models


def panel_b(fig):
    a3 = json.loads((R / "a3/a3.json").read_text())
    rows = [("a", "Fingerprint\n(Tanimoto)"), ("b", "Text\n(TF-IDF)"), ("c", "Matching\nattributes"), ("d", "ARC\nlearned")]
    tables = ["H1", "H2", "H3", "K", "C"]
    ax = F.inset(fig, 3.14, 0.57, 1.36, 1.07)
    ax.set_xlim(0, 0.80)
    ax.set_ylim(3.62, -0.62)
    F.style_axis(ax, grid="x")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    for i, (code, lab) in enumerate(rows):
        mean = a3["mean"]["targets"][code]["mean_spearman"]
        ours = code == "d"
        F.rbar(ax, i, mean, 0.34, F.ARC if ours else F.G2, horizontal=True, z=3)
        vals = [(t, a3["tables"][t]["targets"][code]["mean_spearman"]) for t in tables if a3["tables"][t]["targets"].get(code)]
        for (t, v), dy in zip(vals, np.linspace(-0.22, 0.22, len(vals))):
            ax.plot([v], [i + dy], ls="none", marker="o", ms=3.0, mfc=F.ARC_D if ours else F.G3, mec="white", mew=0.6, zorder=5)
            if code == "b" and t == "C":
                ax.annotate("Chan–Lam", (v, i + dy), xytext=(0.33, i + 0.40), fontsize=5.4, color=F.SUB, va="center",
                            arrowprops=dict(arrowstyle="-", color=F.MUTED, lw=0.5, shrinkA=0.5, shrinkB=2))
            if code == "d" and t == "H3":
                ax.text(v, i + dy - 0.26, "H3", fontsize=5.4, color=F.SUB, va="center", ha="center")
        ax.text(1.045, i, f"{mean:.2f}", fontsize=6.6, color=F.INK, fontweight="bold" if ours else "semibold", va="center", ha="left",
                transform=ax.get_yaxis_transform(), clip_on=False)
        print("panel b:", code, round(mean, 3), [(t, round(v, 2)) for t, v in vals])
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([lab for _, lab in rows], linespacing=0.95)
    for lab in ax.get_yticklabels():
        lab.set_color(F.INK)
    ax.get_yticklabels()[-1].set_fontweight("bold")
    ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8])
    ax.set_xlabel("Spearman with effect similarity")
    # bracket: description space
    tr = ax.get_yaxis_transform()
    ax.plot([-0.475, -0.475], [-0.42, 2.42], color=F.G2, lw=0.9, transform=tr, clip_on=False, solid_capstyle="round")
    ax.text(-0.525, 1.0, "description space", rotation=90, fontsize=5.6, color=F.SUB, ha="center", va="center", transform=tr)
    ax.plot([-0.475, -0.475], [2.62, 3.42], color=F.ARC, lw=0.9, transform=tr, clip_on=False, solid_capstyle="round")
    ax.text(-0.525, 3.02, "effect", rotation=90, fontsize=5.6, color=F.SUB, ha="center", va="center", transform=tr)
    ax.text(1.045, -0.56, "mean", fontsize=5.4, color=F.MUTED, va="center", ha="left", transform=tr, clip_on=False)
    F.panel_title(ax, "b", "Looking alike ≠ responding alike", size=7.6, dy=0.075, x=-0.56)


def panel_c(fig):
    pl = json.loads((R / "plugin/results.json").read_text())["backbones"]
    l3 = json.loads((R / "test_L3/results.json").read_text())
    z = l3["accuracy_by_stratum"]["Z"]
    data, nodata, arc = {}, {}, {}
    for b, name in (("qwen3-8b", "Qwen3"), ("llama-3.1-8b", "Llama3")):
        h = pl[b]["heldout"]
        data[name] = [100 * h["Z|suffices"]["acc"]["A1"], 100 * h["Z|misleads"]["acc"]["A1"]]
        nodata[name] = [100 * h["Z|suffices"]["acc"]["A0"], 100 * h["Z|misleads"]["acc"]["A0"]]
        for arm, tag in (("A3", "ARC"), ("A2", "ARC-C")):
            arc[f"{tag}({name})"] = [100 * h["Z|suffices"]["acc"][arm], 100 * h["Z|misleads"]["acc"][arm]]
    for b, name in (("glm-4.5-air", "GLM-4.5-Air"), ("glm-4.7", "GLM-4.7"), ("gpt-6-luna", "GPT-6-Luna")):
        data[name] = [100 * z[f"{b}|llm_retrieval"][s]["est"] for s in ("suffices", "misleads")]
        nodata[name] = [100 * z[f"{b}|llm_knowledge"][s]["est"] for s in ("suffices", "misleads")]
    ch = l3["full"]["settings"]["Z"]["chance_by_stratum"]
    chance = [100 * ch["suffices"]["est"], 100 * ch["misleads"]["est"]]
    ax = F.inset(fig, 5.18, 0.57, 1.50, 1.07)
    ax.set_xlim(-0.62, 1.66)
    ax.set_ylim(0, 90)
    F.style_axis(ax)
    xs = [0, 1]
    ax.plot(xs, chance, color=F.INK, lw=0.8, ls=(0, (1, 1.6)), zorder=3)
    nd = np.mean(list(nodata.values()), axis=0)
    ax.plot(xs, nd, color=F.GD, lw=1.3, zorder=3, solid_capstyle="round")
    A = np.array(list(arc.values()))
    ax.fill_between(xs, A.min(0), A.max(0), color=F.ARC_L, lw=0, zorder=3)
    marker_line(ax, xs, A.mean(0), F.ARC, "o", lw=1.5, ms=4.0, z=5)
    for name, v in data.items():
        marker_line(ax, xs, v, F.G3, "o", lw=1.1, ms=3.2, z=4)
    D_ = np.array(list(data.values()))
    ax.set_xticks(xs)
    ax.set_xticklabels(["nearest case\nsuffices", "nearest case\nmisleads"], linespacing=0.95)
    ax.tick_params(axis="x", length=0)
    ax.set_yticks([0, 25, 50, 75])
    ax.set_ylabel("accuracy (%)")
    # direct labels
    ax.text(-0.08, D_[:, 0].max() + 3.5, f"{D_[:, 0].min():.0f}–{D_[:, 0].max():.0f}%", fontsize=6.0, color=F.INK, fontweight="bold", ha="right", va="center")
    ax.text(1.08, A[:, 1].mean() + 9.5, "ARC", fontsize=6.2, color=F.INK, fontweight="bold", va="center")
    ax.text(1.08, A[:, 1].mean() + 1.0, f"{A[:, 1].min():.0f}–{A[:, 1].max():.0f}%", fontsize=6.0, color=F.INK, fontweight="bold", va="center")
    ax.text(1.08, D_[:, 1].mean() - 1.5, f"{D_[:, 1].min():.0f}–{D_[:, 1].max():.0f}%", fontsize=6.0, color=F.INK, fontweight="bold", va="center")
    ax.text(0.45, 60, "5 LLMs +\nsimilar cases", fontsize=5.8, color=F.INK, fontweight="semibold", ha="left", va="center", linespacing=0.95)
    ax.text(-0.08, nd[0] + 5.5, "no data", fontsize=5.4, color=F.SUB, ha="right", va="center", style="italic")
    ax.text(-0.08, chance[0] - 5.5, "chance", fontsize=5.4, color=F.SUB, ha="right", va="center", style="italic")
    F.panel_title(ax, "c", "The nearest-case trap", size=7.6, dy=0.075, x=-0.19)
    print("panel c: +data", {k: [round(x, 1) for x in v] for k, v in data.items()})
    print("         no data", {k: [round(x, 1) for x in v] for k, v in nodata.items()}, "mean", nd.round(1))
    print("         ARC", {k: [round(x, 1) for x in v] for k, v in arc.items()}, "chance", [round(c, 1) for c in chance])


def main():
    fig, ax = F.canvas(W, H)
    panel_a(fig)
    panel_b(fig)
    panel_c(fig)
    # one legend for the shared encoding
    y = 0.075
    items = [("LLM + data (measured rows / similar cases)", {"color": F.G3, "kind": "dot", "r": 0.032}),
             ("effect space (structured reading / ARC)", {"color": F.ARC, "kind": "dot", "r": 0.032}),
             ("LLM, no data", {"color": F.GD, "kind": "line", "lw": 1.4})]
    tot = sum(0.11 + 0.04 + F.text_w(lab, 6.2) + 0.22 for lab, _ in items) + 0.17 + F.text_w("chance", 6.2)
    x = (W - tot) / 2
    x = F.legend_row(ax, x, y, items, size=6.2, gap=0.22)
    ax.plot([x, x + 0.13], [y, y], color=F.INK, lw=0.8, ls=(0, (1, 1.6)))
    F.T(ax, x + 0.17, y - 0.003, "chance", 6.2, F.SUB)
    F.save(fig, "fig_diagnosis")


if __name__ == "__main__":
    main()

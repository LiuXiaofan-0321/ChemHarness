"""Figure 4: main results.

(a) Accuracy of each frozen LLM given the data (+Data) and with ARC, on the RxnOptBench test split and on the nine
    held-out tables (setting Z); right: the paired gain over +Data with its 95% bootstrap CI.
    Open-weight LLMs: ARC = Logit Gate (arm A3), ARC-C = Evidence Card (arm A2). API LLMs: Evidence Card (A2).
(b) Accuracy where the nearest case misleads (settings Z and R): no data (A0), +Data (A1), ARC (A3), ARC-C (A2).
(c) Share of questions answered identically in the forward and the reversed option order.

Data: runs/results/plugin/results.json (Qwen3-8B, Llama-3.1-8B), runs/results/plugin/api_results.json (GLM-4.7,
GPT-6-Luna). Usage: .venv/bin/python -I scripts/figures/fig4_main_results.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from matplotlib.patches import Circle, Polygon

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figlib as F  # noqa: E402

W, H = 6.75, 2.22
R = F.ROOT / "runs" / "results" / "plugin"
C_ND, C_DATA, C_GATE, C_CARD = "white", F.G3, F.ARC, F.ARC_M      # "no data" is hollow (grey outline)
EC_ND = F.G2


def dot(ax, x, y, color, r=0.036, z=6):
    hollow = color == C_ND
    ax.add_patch(Circle((x, y), r - (0.008 if hollow else 0), fc=color, ec=EC_ND if hollow else "white", lw=0.8 if hollow else 0.7, zorder=z))


def diamond(ax, x, y, color, r=0.044, z=6):
    ax.add_patch(Polygon([(x - r, y), (x, y + r), (x + r, y), (x, y - r)], closed=True, fc=color, ec="white", lw=0.7, zorder=z))


def panel_a(ax, plug, api):
    rows = []                                              # (group, label, +Data, gate, card, d_gate, d_card)
    for grp, key_o, key_a in (("RxnOptBench test", ("rxnopt", "test"), "rxnopt_test"), ("Held-out tables (Z)", ("heldout", "Z|all"), "heldout_Z")):
        for b, name in (("qwen3-8b", "Qwen3"), ("llama-3.1-8b", "Llama3")):
            e = plug["backbones"][b][key_o[0]][key_o[1]]
            rows.append((grp, name, 100 * e["acc"]["A1"], 100 * e["acc"]["A3"], 100 * e["acc"]["A2"], e["A3-A1"], e["A2-A1"], e["n"]))
        for b, name in (("gpt-6-luna", "GPT-6-Luna"), ("glm-4.7", "GLM-4.7")):
            e = api[b][key_a]
            rows.append((grp, name, 100 * e["acc"]["A1"], None, 100 * e["acc"]["A2"], None, e["A2-A1"], e["n"]))
    F.T(ax, 0.08, H - 0.13, "(a)", 8.0, F.INK, "bold")
    F.T(ax, 0.29, H - 0.13, "ARC lifts every LLM over the same LLM given the data", 7.6, F.INK, "semibold")
    lx = 0.80                                              # right edge of the row labels
    ax0, ax1, lo, hi = 0.92, 2.30, 25.0, 60.0              # accuracy axis
    fx0, fx1, flo, fhi = 2.60, 3.42, -5.0, 20.0            # gain axis
    X = lambda v: ax0 + (v - lo) / (hi - lo) * (ax1 - ax0)      # noqa: E731
    FX = lambda v: fx0 + (v - flo) / (fhi - flo) * (fx1 - fx0)  # noqa: E731
    top, rh, gh = H - 0.43, 0.134, 0.125
    y = top
    ys = []
    last = None
    for r in rows:
        if r[0] != last:
            if last is not None:
                y -= 0.045
            F.T(ax, 0.08, y, f"{r[0]}", 6.2, F.INK, "bold")
            F.T(ax, 0.08 + F.text_w(r[0] + " ", 6.2, "bold"), y - 0.002, f"$n$ = {r[7]}", 5.8, F.SUB)
            y -= gh
            last = r[0]
        ys.append(y)
        y -= rh
    ybot = ys[-1] - rh / 2 - 0.02
    ytop = top - gh / 2 + 0.01
    # axes furniture
    for v in (30, 40, 50, 60):
        ax.plot([X(v), X(v)], [ybot, ytop + 0.02], color=F.GRID, lw=0.5, zorder=1)
        F.T(ax, X(v), ybot - 0.075, f"{v}", 5.8, F.SUB, ha="center")
    F.T(ax, (ax0 + ax1) / 2, ybot - 0.19, "accuracy (%)", 6.2, F.SUB, ha="center")
    for v in (0, 10, 20):
        ax.plot([FX(v), FX(v)], [ybot, ytop + 0.02], color=F.AXIS if v == 0 else F.GRID, lw=0.6 if v == 0 else 0.5, zorder=1)
        F.T(ax, FX(v), ybot - 0.075, f"{v:+d}" if v else "0", 5.8, F.SUB, ha="center")
    F.T(ax, (fx0 + fx1) / 2, ybot - 0.19, "gain over +Data (points, 95% CI)", 6.2, F.SUB, ha="center")
    for r, yy in zip(rows, ys):
        _, name, a1, gate, card, dg, dc, _ = r
        F.T(ax, lx, yy - 0.003, name, 6.3, F.INK, ha="right")
        best = max(v for v in (gate, card) if v is not None)
        ax.plot([X(a1), X(best)], [yy, yy], color=F.G1, lw=2.2, zorder=3, solid_capstyle="round")
        dot(ax, X(a1), yy, C_DATA)
        if card is not None:
            diamond(ax, X(card), yy, C_CARD, z=6 if gate is None or card >= gate else 5)
        if gate is not None:
            dot(ax, X(gate), yy, C_GATE, z=7 if card is None or gate > card else 6.5)
        F.T(ax, X(a1) - 0.065, yy - 0.003, f"{a1:.1f}", 5.6, F.SUB, ha="right")
        F.T(ax, X(best) + 0.07, yy - 0.003, f"{best:.1f}", 5.8, F.INK, "semibold")
        # forest: paired gains with CI
        items = [(dg, C_GATE, "o", 0.034 if dc is not None and dg is not None else 0.0)] if dg is not None else []
        items += [(dc, C_CARD, "d", -0.034 if dg is not None else 0.0)]
        for d, col, mk, dy in items:
            ax.plot([FX(100 * d["lo"]), FX(100 * d["hi"])], [yy + dy, yy + dy], color=col, lw=1.0, zorder=4, solid_capstyle="butt")
            (dot if mk == "o" else diamond)(ax, FX(100 * d["est"]), yy + dy, col, 0.030 if mk == "o" else 0.036)
        main = dg if dg is not None else dc
        F.T(ax, fx1 + 0.07, yy - 0.003, f"{100 * main['est']:+.1f}", 5.8, F.INK, "semibold")
        print("a:", r[0], name, "+Data %.1f gate %s card %.1f | d_gate %s d_card %+.1f [%.1f, %.1f] p=%.4f" % (
            a1, "%.1f" % gate if gate is not None else "-", card,
            "%+.1f [%.1f, %.1f] p=%.4f" % (100 * dg["est"], 100 * dg["lo"], 100 * dg["hi"], dg["p"]) if dg else "-",
            100 * dc["est"], 100 * dc["lo"], 100 * dc["hi"], dc["p"]))
    return ybot


def panel_b(fig, ax_c, plug, ybot_a):
    F.T(ax_c, 3.78, H - 0.13, "(b)", 8.0, F.INK, "bold")
    F.T(ax_c, 3.99, H - 0.13, "Where the nearest case misleads", 7.6, F.INK, "semibold")
    y0 = ybot_a
    ax = F.inset(fig, 4.10, y0, 1.28, H - 0.40 - y0)
    groups = [("Z", "qwen3-8b", "Qwen3"), ("Z", "llama-3.1-8b", "Llama3"), ("R", "qwen3-8b", "Qwen3"), ("R", "llama-3.1-8b", "Llama3")]
    xs = [0, 1.12, 2.62, 3.74]
    ax.set_xlim(-0.62, 4.36)
    ax.set_ylim(0, 44)
    F.style_axis(ax)
    arms = [("A0", C_ND), ("A1", C_DATA), ("A3", C_GATE), ("A2", C_CARD)]
    bw = 0.20
    for x, (st, b, name) in zip(xs, groups):
        acc = plug["backbones"][b]["heldout"][f"{st}|misleads"]["acc"]
        for k, (arm, col) in enumerate(arms):
            v = 100 * acc[arm]
            if arm == "A0":
                F.rbar(ax, x + (k - 1.5) * (bw + 0.03), v, bw - 0.03, col, r=0.018, ec=EC_ND, lw=0.8)
            else:
                F.rbar(ax, x + (k - 1.5) * (bw + 0.03), v, bw, col, r=0.018)
            if arm in ("A1", "A3"):
                ax.text(x + (k - 1.5) * (bw + 0.03), v + 1.0, f"{v:.0f}", ha="center", va="bottom", fontsize=5.6, color=F.INK,
                        fontweight="semibold" if arm == "A3" else "regular")
        print("b:", st, name, {a: round(100 * acc[a], 1) for a, _ in arms})
    ax.set_xticks(xs)
    ax.set_xticklabels(["Qwen3", "Llama3", "Qwen3", "Llama3"], fontsize=6.0)
    ax.tick_params(axis="x", length=0)
    ax.set_yticks([0, 10, 20, 30, 40])
    ax.set_ylabel("accuracy (%)")
    n = {st: plug["backbones"]["qwen3-8b"]["heldout"][f"{st}|misleads"]["n"] for st in ("Z", "R")}
    for xc, st, lab in ((0.56, "Z", "zero-shot (Z)"), (3.18, "R", "4 target rows (R)")):
        ax.text(xc, 42.3, lab, ha="center", va="center", fontsize=6.0, color=F.INK, fontweight="semibold")
        ax.text(xc, 38.4, f"$n$ = {n[st]}", ha="center", va="center", fontsize=5.6, color=F.SUB)
    ax.plot([1.87, 1.87], [0, 44], color=F.GRID, lw=0.6)


def panel_c(ax, plug, ybot_a):
    x0 = 5.62
    F.T(ax, x0, H - 0.13, "(c)", 8.0, F.INK, "bold")
    F.T(ax, x0 + 0.21, H - 0.13, "Same answer in", 7.6, F.INK, "semibold")
    F.T(ax, x0 + 0.21, H - 0.255, "both option orders", 7.6, F.INK, "semibold")
    ax0, ax1 = 6.02, 6.60
    X = lambda v: ax0 + v / 100 * (ax1 - ax0)   # noqa: E731
    rows = [("RxnOptBench", "rxnopt", "qwen3-8b", "Qwen3"), ("RxnOptBench", "rxnopt", "llama-3.1-8b", "Llama3"),
            ("Held-out", "heldout", "qwen3-8b", "Qwen3"), ("Held-out", "heldout", "llama-3.1-8b", "Llama3")]
    top, rh, gh = H - 0.52, 0.19, 0.125
    y, ys, last = top, [], None
    for r in rows:
        if r[0] != last:
            if last is not None:
                y -= 0.06
            F.T(ax, x0, y, r[0], 6.2, F.INK, "bold")
            y -= gh + 0.01
            last = r[0]
        ys.append(y)
        y -= rh
    ybot = ybot_a
    for v in (0, 50, 100):
        ax.plot([X(v), X(v)], [ybot, top - gh / 2 + 0.03], color=F.GRID, lw=0.5, zorder=1)
        F.T(ax, X(v), ybot - 0.075, f"{v}", 5.8, F.SUB, ha="center")
    F.T(ax, (ax0 + ax1) / 2, ybot - 0.19, "agreement (%)", 6.2, F.SUB, ha="center")
    for (grp, key, b, name), yy in zip(rows, ys):
        d = plug["diagnostics"][b]["order_agreement"]
        v0, v1, v2 = (100 * d[f"{key}|{a}"] for a in ("A0", "A1", "A2"))
        F.T(ax, ax0 - 0.07, yy - 0.003, name, 6.3, F.INK, ha="right")
        ax.plot([X(min(v0, v1)), X(v2)], [yy, yy], color=F.G1, lw=2.2, zorder=3, solid_capstyle="round")
        dot(ax, X(v0), yy, C_ND, 0.032, z=5)
        dot(ax, X(v1), yy, C_DATA, z=6)
        diamond(ax, X(v2), yy, C_CARD, z=7)
        F.T(ax, X(v2), yy + 0.085, f"{v2:.0f}", 5.8, F.INK, "semibold", ha="center")
        F.T(ax, X(v1), yy + 0.085, f"{v1:.0f}", 5.6, F.SUB, ha="center")
        print("c:", grp, name, "no data %.1f +Data %.1f card %.1f" % (v0, v1, v2))


def main():
    plug = json.loads((R / "results.json").read_text())
    api = json.loads((R / "api_results.json").read_text())
    fig, ax = F.canvas(W, H)
    ybot = panel_a(ax, plug, api)
    panel_b(fig, ax, plug, ybot)
    panel_c(ax, plug, ybot)
    # legend
    y = 0.075
    items = (("no data", C_ND, "o"), ("+Data", C_DATA, "o"), ("ARC (Logit Gate)", C_GATE, "o"),
             ("ARC-C, and ARC on API models (Evidence Card)", C_CARD, "d"))
    tot = sum(0.11 + F.text_w(lab, 6.2) + 0.24 for lab, _, _ in items) - 0.24
    x = (W - tot) / 2
    for lab, col, mk in items:
        (dot if mk == "o" else diamond)(ax, x + 0.04, y, col, 0.034 if mk == "o" else 0.04)
        F.T(ax, x + 0.11, y - 0.003, lab, 6.2, F.SUB)
        x += 0.11 + F.text_w(lab, 6.2) + 0.24
    F.save(fig, "fig_main_results")


if __name__ == "__main__":
    main()

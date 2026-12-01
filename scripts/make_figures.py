"""Figures for the report (PNG, runs/results/fig_*.png). Reads the JSON results written by the
analysis scripts; skips a figure when its input is missing."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import datetime as dt  # noqa: E402
import matplotlib.dates as mdates  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "runs" / "results"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
C_GLM, C_DS = "#3b6ea8", "#c4572c"


def fig_priors():
    p = RES / "e2_priors.json"
    if not p.exists():
        return
    d = json.loads(p.read_text())
    ms = sorted(d["models"].values(), key=lambda m: m["release"])
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.2), gridspec_kw={"width_ratios": [1.3, 1.3, 0.8]})
    # (a) accuracy by release date
    for m in ms:
        c = C_GLM if m["vendor"] == "zhipu" else C_DS
        x = dt.date.fromisoformat(m["release"])
        ax[0].scatter(x, m["acc"], color=c, s=40)
        ax[0].annotate(m["label"].replace(" (think low)", "*"), (x, m["acc"]), fontsize=7,
                       xytext=(4, 2), textcoords="offset points")
    ax[0].axhline(d["random_acc"], color="grey", ls="--", lw=1)
    ax[0].text(dt.date.fromisoformat(ms[0]["release"]), d["random_acc"] + 0.004, "random choice", fontsize=8, color="grey")
    ax[0].set_ylabel("top-1 accuracy (stateless)")
    ax[0].set_title("(a) Accuracy vs model release date", fontsize=10)
    ax[0].xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax[0].tick_params(axis="x", rotation=30, labelsize=8)
    # (b) explained variance
    ax[1].bar(range(len(ms)), [m["r2_within"] for m in ms], color=[C_GLM if m["vendor"] == "zhipu" else C_DS for m in ms])
    ax[1].axhline(d["ensemble_r2_cv"], color="k", lw=1)
    ax[1].text(0, d["ensemble_r2_cv"] + 0.003, f"all models combined (CV) = {d['ensemble_r2_cv']:.2f}", fontsize=8)
    ax[1].set_xticks(range(len(ms)))
    ax[1].set_xticklabels([m["label"].replace(" (think low)", "*") for m in ms], rotation=60, ha="right", fontsize=7)
    ax[1].set_ylabel("R² of outcome within a question")
    ax[1].set_title("(b) Outcome variance explained by each model", fontsize=10)
    # (c) consensus errors
    ax[2].bar(["observed", "chance"],
              [d["same_wrong_option_rate"], d["same_wrong_option_chance"]], color=["#555", "#bbb"])
    ax[2].set_title(f"(c) Shared errors ({100*d['frac_items_all_wrong']:.0f}% of questions\nmissed by every model)", fontsize=10)
    ax[2].set_ylabel("probability two wrong models agree")
    fig.tight_layout()
    fig.savefig(RES / "fig_e2_priors.png", dpi=160)
    plt.close(fig)


def fig_crossfit():
    p = RES / "e2_crossfit.json"
    if not p.exists():
        return
    d = json.loads(p.read_text())
    pri = json.loads((RES / "e2_priors.json").read_text())["models"] if (RES / "e2_priors.json").exists() else {}
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    for i, mode in enumerate(("near", "far")):
        for fs, c in (("chem", "#2a7d4f"), ("text", "#999"), ("identity", "#b58b2a"), ("none", "#ccc")):
            xs, ys, lo, hi = [], [], [], []
            for k, v in d.items():
                md, m, f = k.split("|")
                if md != mode or f != fs or m == "no_llm":
                    continue
                acc0 = v["acc@0"]
                xs.append(acc0)
                ys.append(v["dacc@1.0"])
                lo.append(v["dacc_ci@1.0"][0])
                hi.append(v["dacc_ci@1.0"][1])
            if xs:
                xs, ys = np.array(xs), np.array(ys)
                ax[i].errorbar(xs, ys, yerr=[ys - np.array(lo), np.array(hi) - ys], fmt="o", color=c, label=fs, capsize=2, ms=4)
        ax[i].axhline(0, color="k", lw=0.8)
        ax[i].set_xlabel("stateless accuracy of the backbone (model strength)")
        ax[i].set_ylabel("Δ accuracy from the ledger (κ = 1)")
        ax[i].set_title(f"{mode}-transfer (cross-fitted by paper{'' if mode == 'near' else ' and class'})")
        ax[i].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(RES / "fig_e2_crossfit.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    fig_priors()
    fig_crossfit()
    print(sorted(p.name for p in RES.glob("fig_*.png")))

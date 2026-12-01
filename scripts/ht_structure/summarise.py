"""Summaries with campaign-clustered bootstrap CIs for the three ht_structure studies.

Per-target values are means over draws (or stream orders) and 10 seeds; CIs resample held-out campaigns (4000);
deltas are paired on the same campaigns. "pooled k1-4" = per-campaign mean over k = 1..4 first. "all tables" =
mean of the three table means, bootstrap stratified by table.
Writes runs/results/ht_structure/{interaction,cold,trust}_summary.{md,json}.
Usage: .venv/bin/python -I scripts/ht_structure/summarise.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402

RNG_SEED = 0


def ci(v, rng):
    lo, hi = C.boot_ci(np.asarray(v, float), rng)
    return [lo, hi]


def strat_ci(vs: list, rng, B=C.B_BOOT):
    """Mean of per-table means; bootstrap campaigns within each table."""
    ms = np.zeros(B)
    for v in vs:
        v = np.asarray(v, float)
        idx = rng.integers(0, len(v), (B, len(v)))
        ms += v[idx].mean(1)
    ms /= len(vs)
    return [float(np.percentile(ms, 2.5)), float(np.percentile(ms, 97.5))]


def fmt(m, c, sign=False):
    s = "+" if sign else ""
    return f"{m:{s}.2f} [{c[0]:{s}.1f}, {c[1]:{s}.1f}]"


def star(c):
    return "*" if c[0] > 0 or c[1] < 0 else ""


# ---------------------------------------------------------------------------------------------- Study 1
INTER_ARMS = ["flat/main", "flat/hybrid", "flat/auto", "flat/allpairs", "flat/datapairs", "nollm/gate",
              "llm:glm-4.7/sheet", "llm:glm-4.7/sheet-noroute", "llm:glm-4.7/gatedpairs", "llm:glm-4.7/gate",
              "llm:glm-4.5-air/sheet", "llm:glm-4.5-air/sheet-noroute", "llm:glm-4.5-air/gatedpairs", "llm:glm-4.5-air/gate",
              "rand/sheet", "rand/gate"]
REFS = ("flat/hybrid", "flat/auto", "nollm/gate")
REGS = ("k1", "k2", "k3", "k4", "k5", "loco")


def load_inter(table):
    d = C.OUT / "interaction"
    out = {}
    for reg in REGS:
        fp = d / f"{table}__{reg}.json"
        if fp.exists():
            out[reg] = json.loads(fp.read_text())
    return out


def summarise_interaction():
    rng = np.random.default_rng(RNG_SEED)
    res, lines = {}, ["# Study 1 — interaction structure (steps to >= 95% of max; mean [95% CI over campaigns])", ""]
    pooled_all = {}
    for tb in C.TABLES:
        R = load_inter(tb)
        if not R:
            continue
        res[tb] = {}
        regs = [r for r in REGS if r in R]
        per = {reg: {a: np.array(v) for a, v in R[reg]["per_target"].items()} for reg in regs}
        few = [r for r in ("k1", "k2", "k3", "k4") if r in per]
        if len(few) == 4:
            per["pooled k1-4"] = {a: np.mean([per[r][a] for r in few], 0) for a in per["k1"]}
        cols = regs + (["pooled k1-4"] if "pooled k1-4" in per else [])
        # hindsight-best subset per regime (in-sample reference)
        for reg in cols:
            subs = {a: v for a, v in per[reg].items() if a.startswith("subset:")}
            best = min(subs, key=lambda a: subs[a].mean())
            per[reg]["hindsight-best-subset"] = subs[best]
            res[tb].setdefault("hindsight_best", {})[reg] = best
        arms = INTER_ARMS + ["hindsight-best-subset"]
        sheets = R[regs[0]]["sheets"]
        lines += [f"## {tb} ({len(R[regs[0]]['targets'])} campaigns)", "",
                  "LLM sheets: " + "; ".join(f"{m}: form={s['form']}, declared={s['declared']}" for m, s in sheets.items()), "",
                  "| arm | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
        for a in arms:
            row = []
            for reg in cols:
                v = per[reg][a]
                c = ci(v, rng)
                res[tb].setdefault(a, {})[reg] = {"mean": float(v.mean()), "ci": c, "per_target": v.tolist()}
                row.append(f"{v.mean():.2f} [{c[0]:.1f}, {c[1]:.1f}]")
            lines.append(f"| {a} | " + " | ".join(row) + " |")
        for ref in REFS:
            lines += ["", f"Paired Δ vs {ref} (negative = fewer experiments; * = CI excludes 0)", "",
                      "| arm | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
            for a in arms:
                if a == ref:
                    continue
                row = []
                for reg in cols:
                    d = per[reg][a] - per[reg][ref]
                    c = ci(d, rng)
                    res[tb][a][reg].setdefault("delta", {})[ref] = {"mean": float(d.mean()), "ci": c}
                    row.append(f"{d.mean():+.2f} [{c[0]:+.1f}, {c[1]:+.1f}]{star(c)}")
                lines.append(f"| {a} | " + " | ".join(row) + " |")
        lines.append("")
        if "pooled k1-4" in per:
            pooled_all[tb] = per["pooled k1-4"]
        for reg in ("loco",):
            pooled_all.setdefault("_loco", {})[tb] = per[reg] if reg in per else None
    if len(pooled_all) >= 4:
        lines += ["## All three tables (mean of table means; bootstrap stratified by table)", "",
                  "| arm | pooled k1-4 | Δ vs flat/hybrid | Δ vs flat/auto | LOCO | Δ vs flat/hybrid (LOCO) |", "|---|---|---|---|---|---|"]
        res["ALL"] = {}
        for a in INTER_ARMS:
            v = [pooled_all[tb][a] for tb in C.TABLES]
            m = float(np.mean([x.mean() for x in v]))
            c = strat_ci(v, rng)
            dh = [pooled_all[tb][a] - pooled_all[tb]["flat/hybrid"] for tb in C.TABLES]
            da = [pooled_all[tb][a] - pooled_all[tb]["flat/auto"] for tb in C.TABLES]
            mh, ch = float(np.mean([x.mean() for x in dh])), strat_ci(dh, rng)
            ma, ca = float(np.mean([x.mean() for x in da])), strat_ci(da, rng)
            lv = [pooled_all["_loco"][tb][a] for tb in C.TABLES]
            ml, cl = float(np.mean([x.mean() for x in lv])), strat_ci(lv, rng)
            dl = [pooled_all["_loco"][tb][a] - pooled_all["_loco"][tb]["flat/hybrid"] for tb in C.TABLES]
            mdl, cdl = float(np.mean([x.mean() for x in dl])), strat_ci(dl, rng)
            res["ALL"][a] = {"pooled_k1_4": [m, c], "d_hybrid": [mh, ch], "d_auto": [ma, ca], "loco": [ml, cl], "d_hybrid_loco": [mdl, cdl]}
            lines.append(f"| {a} | {fmt(m, c)} | {fmt(mh, ch, True)}{star(ch)} | {fmt(ma, ca, True)}{star(ca)} | "
                         f"{fmt(ml, cl)} | {fmt(mdl, cdl, True)}{star(cdl)} |")
    # LLM-removal ablation: same slot, LLM declaration vs no-LLM replacements (paired, per table and all tables)
    abl = [("llm:{m}/sheet", "rand/sheet"), ("llm:{m}/sheet", "flat/allpairs"), ("llm:{m}/sheet", "flat/hybrid"),
           ("llm:{m}/sheet", "flat/auto"), ("llm:{m}/sheet", "flat/datapairs"),
           ("llm:{m}/gate", "rand/gate"), ("llm:{m}/gate", "nollm/gate"), ("llm:{m}/gatedpairs", "flat/datapairs")]
    lines += ["", "## LLM-removal ablation (paired Δ, LLM arm − same slot without the LLM; * = CI excludes 0)", "",
              "| comparison | " + " | ".join(f"{tb} k1-4" for tb in C.TABLES) + " | all k1-4 | " +
              " | ".join(f"{tb} LOCO" for tb in C.TABLES) + " | all LOCO |", "|---|" + "---|" * 8]
    res["ablation"] = {}
    for m in ("glm-4.7", "glm-4.5-air"):
        for a0, b in abl:
            a = a0.format(m=m)
            row = []
            for reg in ("pooled", "loco"):
                ds = []
                for tb in C.TABLES:
                    src = pooled_all[tb] if reg == "pooled" else pooled_all["_loco"][tb]
                    d = src[a] - src[b]
                    ds.append(d)
                    c = ci(d, rng)
                    res["ablation"].setdefault(f"{a} − {b}", {})[f"{tb}:{reg}"] = [float(d.mean()), c]
                    row.append(f"{d.mean():+.2f} [{c[0]:+.1f}, {c[1]:+.1f}]{star(c)}")
                mm, cc = float(np.mean([x.mean() for x in ds])), strat_ci(ds, rng)
                res["ablation"][f"{a} − {b}"][f"ALL:{reg}"] = [mm, cc]
                row.append(f"{mm:+.2f} [{cc[0]:+.1f}, {cc[1]:+.1f}]{star(cc)}")
            lines.append(f"| {a} − {b} | " + " | ".join(row) + " |")
    (C.OUT / "interaction_summary.md").write_text("\n".join(lines) + "\n")
    (C.OUT / "interaction_summary.json").write_text(json.dumps(res, indent=1))
    print("\n".join(lines[-25:]))


# ---------------------------------------------------------------------------------------------- Study 2
def summarise_cold():
    rng = np.random.default_rng(RNG_SEED)
    res, lines = {}, ["# Study 2 — cold start (steps; Δ vs greedy; * = CI excludes 0)", ""]
    for tb in C.TABLES:
        fp = C.OUT / "cold" / f"{tb}.json"
        if not fp.exists():
            continue
        R = json.loads(fp.read_text())
        res[tb] = {"llm_top_factor": R["llm_top_factor"],
                   "true_top_factor_counts": {f: list(R["true_top_factor"].values()).count(f) for f in set(R["true_top_factor"].values())}}
        lines += [f"## {tb}", "", f"LLM top factor: {R['llm_top_factor']}; data top factor (other campaigns): "
                  f"{res[tb]['true_top_factor_counts']}", "", "| arm | k0 | k1 | k2 |", "|---|---|---|---|"]
        regs = ["k0", "k1", "k2"]
        arms = list(R["regimes"]["k0"]["per_target"])
        for a in arms:
            row = []
            for reg in regs:
                v = np.array(R["regimes"][reg]["per_target"][a])
                d = v - np.array(R["regimes"][reg]["per_target"]["greedy"])
                c, cd = ci(v, rng), ci(d, rng)
                res[tb].setdefault(a, {})[reg] = {"mean": float(v.mean()), "ci": c, "d_greedy": [float(d.mean()), cd]}
                row.append(f"{v.mean():.2f} ({d.mean():+.2f} [{cd[0]:+.1f}, {cd[1]:+.1f}]{star(cd)})")
            lines.append(f"| {a} | " + " | ".join(row) + " |")
        lines.append("")
    (C.OUT / "cold_summary.md").write_text("\n".join(lines) + "\n")
    (C.OUT / "cold_summary.json").write_text(json.dumps(res, indent=1))
    print("\n".join(lines))


# ---------------------------------------------------------------------------------------------- Study 3
BINS = {"k1-2": (1, 2), "k3-4": (3, 4), "k5-7": (5, 7), "k8+": (8, 99)}


def summarise_trust(sub: str = "trust"):
    rng = np.random.default_rng(RNG_SEED)
    title = "Study 3 — trust learning over a campaign stream (30 orders x 10 seeds)" + (
        {"trust": "", "trust_order": "; POST HOC variant with the interaction-order claim",
         "trust_top5": "; POST HOC variant: order claim + objective-aligned (top-5) counterfactual reward"}[sub])
    res, lines = {}, [f"# {title}", ""]
    curves = {}
    allbins = {}
    for tb in C.TABLES:
        fp = C.OUT / sub / f"{tb}.json"
        if not fp.exists():
            continue
        R = json.loads(fp.read_text())
        targets = R["targets"]
        S = {a: np.array(v) for a, v in R["steps"].items()}           # [order, position]
        N = S["data"].shape[1]
        names = sorted(set(targets[0]))
        models = [a.split(":", 1)[1] for a in S if a.startswith("llm:")]
        curve = {a: S[a].mean(0).tolist() for a in S}
        curves[tb] = curve
        res[tb] = {"curve": curve, "bins": {}, "trust": {}}

        def per_campaign(arm, lo, hi):
            acc = {n: [] for n in names}
            for oi, order in enumerate(targets):
                for pos in range(max(lo, 1), min(hi, N - 1) + 1):
                    acc[order[pos]].append(S[arm][oi, pos])
            return np.array([np.mean(acc[n]) for n in names if acc[n]])
        lines += [f"## {tb}", "", "Learning curve (mean steps by stream position k = number of completed campaigns):", "",
                  "| arm | " + " | ".join(str(k) for k in range(N)) + " |", "|---|" + "---|" * N]
        for a in sorted(S):
            lines.append(f"| {a} | " + " | ".join(f"{x:.1f}" for x in curve[a]) + " |")
        lines += ["", "Binned, campaign-clustered (per campaign mean over its occurrences in the bin):", "",
                  "| arm | " + " | ".join(BINS) + " |", "|---|" + "---|" * len(BINS)]
        binned = {a: {b: per_campaign(a, *r) for b, r in BINS.items()} for a in S}
        allbins[tb] = binned
        for a in sorted(S):
            row = []
            for b in BINS:
                v = binned[a][b]
                c = ci(v, rng)
                res[tb]["bins"].setdefault(a, {})[b] = {"mean": float(v.mean()), "ci": c}
                row.append(f"{v.mean():.2f} [{c[0]:.1f}, {c[1]:.1f}]")
            lines.append(f"| {a} | " + " | ".join(row) + " |")
        comps = []
        for m in models:
            comps += [(f"trust:{m}", f"llm:{m}"), (f"trust:{m}", "data"), (f"trust:{m}", "flat/hybrid"),
                      (f"trust:{m}", "trust:nollm"), (f"gated:{m}", "data"), (f"llm:{m}", "data")]
        comps += [("trust:nollm", "data"), ("trust:nollm", "flat/hybrid"), ("data", "flat/hybrid")]
        lines += ["", "Paired Δ (first − second; * = CI excludes 0):", "", "| comparison | " + " | ".join(BINS) + " |",
                  "|---|" + "---|" * len(BINS)]
        for a, b in comps:
            row = []
            for bn in BINS:
                d = binned[a][bn] - binned[b][bn]
                c = ci(d, rng)
                res[tb]["bins"][a].setdefault(bn, {}).setdefault("delta", {})[b] = {"mean": float(d.mean()), "ci": c}
                row.append(f"{d.mean():+.2f} [{c[0]:+.1f}, {c[1]:+.1f}]{star(c)}")
            lines.append(f"| {a} − {b} | " + " | ".join(row) + " |")
        # worst shortfall of trust vs the better / either expert along the curve
        lines += ["", "Trust vs experts along the curve (k = 1..N-1): max over k of (trust − min(llm, data)) and of "
                  "(trust − max(llm, data)):", ""]
        for m in models:
            tr, ll, da = np.array(curve[f"trust:{m}"]), np.array(curve[f"llm:{m}"]), np.array(curve["data"])
            gap_best = (tr - np.minimum(ll, da))[1:]
            gap_worst = (tr - np.maximum(ll, da))[1:]
            res[tb]["trust"].setdefault(m, {})["gap_vs_better_max"] = float(gap_best.max())
            res[tb]["trust"][m]["gap_vs_better_mean"] = float(gap_best.mean())
            res[tb]["trust"][m]["gap_vs_worse_max"] = float(gap_worst.max())
            lines.append(f"- {m}: vs better expert max {gap_best.max():+.2f}, mean {gap_best.mean():+.2f}; "
                         f"vs worse expert max {gap_worst.max():+.2f}")
        # trust trajectories
        lines += ["", "Mean trust in the LLM (tau) per claim before the campaign at position k:", ""]
        for m, traj in R["trust"].items():
            claims = list(traj[0][0])
            tau = {c: np.mean([[traj[o][p][c] for p in range(N)] for o in range(len(traj))], 0) for c in claims}
            res[tb]["trust"].setdefault(m, {})["tau"] = {c: v.tolist() for c, v in tau.items()}
            lines.append(f"- {m}: " + "; ".join(f"{c} " + "→".join(f"{tau[c][p]:.2f}" for p in (1, 3, 5, N - 1)) for c in claims))
        lines.append("")
    if len(allbins) == 3:
        lines += ["## All three tables (GLM backbones; mean of table means, bootstrap stratified by table)", "",
                  "| arm or comparison | " + " | ".join(BINS) + " |", "|---|" + "---|" * len(BINS)]
        res["ALL"] = {}
        rows = [("flat/hybrid", None), ("data", None), ("trust:nollm", None)]
        for m in ("glm-4.7", "glm-4.5-air"):
            rows += [(f"llm:{m}", None), (f"trust:{m}", None), (f"gated:{m}", None)]
        for m in ("glm-4.7", "glm-4.5-air"):
            rows += [(f"trust:{m}", f"llm:{m}"), (f"trust:{m}", "data"), (f"trust:{m}", "trust:nollm"),
                     (f"trust:{m}", "flat/hybrid"), (f"llm:{m}", "data")]
        rows += [("trust:nollm", "data"), ("trust:nollm", "flat/hybrid")]
        for a, b in rows:
            cells = []
            for bn in BINS:
                vs = [allbins[tb][a][bn] - (allbins[tb][b][bn] if b else 0.0) for tb in C.TABLES]
                mm, cc = float(np.mean([v.mean() for v in vs])), strat_ci(vs, rng)
                res["ALL"].setdefault(a if b is None else f"{a} − {b}", {})[bn] = [mm, cc]
                cells.append(f"{mm:+.2f} [{cc[0]:+.1f}, {cc[1]:+.1f}]{star(cc)}" if b else f"{mm:.2f} [{cc[0]:.1f}, {cc[1]:.1f}]")
            lines.append(f"| {a if b is None else a + ' − ' + b} | " + " | ".join(cells) + " |")
    (C.OUT / f"{sub}_summary.md").write_text("\n".join(lines) + "\n")
    (C.OUT / f"{sub}_summary.json").write_text(json.dumps(res, indent=1))
    print("\n".join(lines))


if __name__ == "__main__":
    which = sys.argv[1:] or ["interaction", "cold", "trust"]
    if "interaction" in which:
        summarise_interaction()
    if "cold" in which:
        summarise_cold()
    if "trust" in which:
        summarise_trust()
    if "trust_order" in which:
        summarise_trust("trust_order")
    if "trust_top5" in which:
        summarise_trust("trust_top5")

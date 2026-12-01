#!/usr/bin/env python
"""Metrics for E5 from episodes.jsonl files (CPU only, seconds).

Per episode: D(t) = num_newly_discovered_stable after t queries (MADE's own
curve, recomputed against the current hull at every step), mSUN count/fraction
and normalised AUDC (2/B^2 * integral of D) as computed by MADE.
Relative metrics follow arXiv 2601.20996 Sec. 3.3, with the baseline curve
D_b(t) = mean over the baseline policy's episodes on the same system:
    EF = D_pi(B) / D_b(B)                (capped at 100 as in MADE's code)
    AF = t_b(k) / t_pi(k),  k = D_b(B)   (first t reaching k; 0 if never reached)
    if D_b(B) = 0: AF = B when D_pi(B) > 0 (paper, App. B.3), else 1.
The paper does not print k and t; we use the end of the budget (the defaults of
MADE's DiscoveryCurveMetrics) and also report EF at B/2.

Paired comparison: for every (seed, system), policy X minus the stateless
policy (default greedy) on mSUN count and AUDC, with a cluster bootstrap over
systems (95% CI) and a sign-flip permutation test.

Usage:
  python gpu_tasks/made/analyze_made.py runs/gpu/made/e5 runs/gpu/made/made_baselines \
      --baseline made:random_generator_baseline --reference greedy
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from gpu_tasks.common.io_utils import read_jsonl, write_json  # noqa: E402


def curve(ep: dict, budget: int) -> list[float]:
    d = [0.0] * (budget + 1)
    for row in ep.get("curve", []):
        q = int(row.get("queries_used") or 0)
        if 0 < q <= budget:
            d[q] = float(row.get("num_newly_discovered_stable") or 0)
    for t in range(1, budget + 1):  # carry forward if a step is missing
        if not any(int(r.get("queries_used") or 0) == t for r in ep.get("curve", [])):
            d[t] = d[t - 1]
    return d


def first_reach(d: list[float], k: float) -> float:
    for t, v in enumerate(d):
        if v >= k - 1e-9:
            return float(t)
    return math.inf


def af_ef(d: list[float], db: list[float], budget: int) -> dict:
    """AF/EF in two conventions (the paper does not print k and t):
    AF, EF        MADE's DiscoveryCurveMetrics defaults: k = D_b(B) (mean baseline final count), EF at t = B.
    AF_half       notebooks/results_analysis_utils.py style: k = max(1, D_pi(B) // 2); if the baseline
                  never reaches k, t_b is censored at B (a conservative lower bound; flagged).
    EF_half       EF at t = B // 2.
    Paper rule (App. B.3): if the baseline finds nothing, AF = B (when the policy finds something)."""
    out = {}
    kb = db[budget]
    if kb <= 0:
        out["AF"] = float(budget) if d[budget] > 0 else 1.0
    else:
        tp, tb = first_reach(d, kb), first_reach(db, kb)
        out["AF"] = 0.0 if math.isinf(tp) else (tb / tp if tp > 0 else float(budget))
    k2 = max(1.0, float(int(d[budget] // 2)))
    tp2 = first_reach(d, k2)
    if db[budget] <= 0:
        out["AF_half"], out["AF_half_censored"] = (float(budget) if d[budget] > 0 else 1.0), 0
    elif math.isinf(tp2):
        out["AF_half"], out["AF_half_censored"] = 0.0, 0
    else:
        tb2 = first_reach(db, k2)
        cens = math.isinf(tb2)
        out["AF_half"], out["AF_half_censored"] = (float(budget) if cens else tb2) / max(tp2, 1.0), int(cens)
    out["EF"] = min(d[budget] / max(db[budget], 1e-8), 100.0)
    h = budget // 2
    out["EF_half"] = min(d[h] / max(db[h], 1e-8), 100.0)
    return out


def mean_sem(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    if not xs:
        return None, None, 0
    m = sum(xs) / len(xs)
    if len(xs) < 2:
        return m, None, len(xs)
    v = sum((x - m) ** 2 for x in xs) / (len(xs) - 1)
    return m, math.sqrt(v / len(xs)), len(xs)


def cluster_bootstrap(diffs_by_system: dict[str, list[float]], n: int = 5000, seed: int = 0):
    rng = random.Random(seed)
    systems = list(diffs_by_system)
    if not systems:
        return None, None
    means = []
    for _ in range(n):
        pick = [rng.choice(systems) for _ in systems]
        vals = [v for s in pick for v in diffs_by_system[s]]
        means.append(sum(vals) / len(vals))
    means.sort()
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


def sign_flip_p(diffs: list[float], n: int = 20000, seed: int = 0) -> float | None:
    if not diffs:
        return None
    rng = random.Random(seed)
    obs = abs(sum(diffs))
    hits = sum(abs(sum(d if rng.random() < 0.5 else -d for d in diffs)) >= obs - 1e-12 for _ in range(n))
    return (hits + 1) / (n + 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dirs", nargs="+", type=Path)
    ap.add_argument("--baseline", default="made:random_generator_baseline")
    ap.add_argument("--reference", default="greedy", help="stateless policy for paired differences")
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    eps = [e for d in a.run_dirs for e in read_jsonl(d / "episodes.jsonl")]
    out = a.out or (a.run_dirs[0] / "analysis")
    out.mkdir(parents=True, exist_ok=True)
    budget = max(int(e.get("budget", 50)) for e in eps)
    base = defaultdict(list)
    for e in eps:
        if e["policy"] == a.baseline:
            base[e["system"]].append(curve(e, budget))
    base_mean = {s: [sum(c[t] for c in cs) / len(cs) for t in range(budget + 1)] for s, cs in base.items()}

    rows = []
    for e in eps:
        d = curve(e, budget)
        row = {"policy": e["policy"], "phase": e["phase"], "system": e["system"],
               "system_class": e.get("system_class"), "seed": e["seed"], "msun_count": e.get("msun_count"),
               "msun_fraction": e.get("msun_fraction"), "audc": e.get("audc"), "D_B": d[budget],
               "llm_cost_usd": (e.get("llm") or {}).get("cost_usd"),
               "oracle_seconds": ((e.get("oracle") or {}).get("init_seconds") or 0)
               + ((e.get("oracle") or {}).get("query_seconds") or 0)}
        if e["system"] in base_mean:
            row.update(af_ef(d, base_mean[e["system"]], budget))
        rows.append(row)
    with open(out / "episodes_table.csv", "w", newline="") as f:
        keys = sorted({k for r in rows for k in r})
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)

    summary = {"budget": budget, "baseline": a.baseline, "n_baseline_systems": len(base_mean), "by_policy_phase": {}}
    groups = defaultdict(list)
    for r in rows:
        groups[(r["policy"], r["phase"])].append(r)
        groups[(r["policy"], f"{r['phase']}:{r['system_class']}")].append(r)
    for (pol, ph), rs in sorted(groups.items()):
        summary["by_policy_phase"][f"{pol} | {ph}"] = {
            m: dict(zip(("mean", "sem", "n"), mean_sem([r.get(m) for r in rs])))
            for m in ("AF", "AF_half", "AF_half_censored", "EF", "EF_half", "audc", "msun_count", "msun_fraction",
                      "llm_cost_usd", "oracle_seconds")}

    # paired differences vs the stateless reference
    idx = {(r["policy"], r["phase"], r["system"], r["seed"]): r for r in rows}
    paired = {}
    for pol in sorted({r["policy"] for r in rows} - {a.reference, a.baseline}):
        for ph in sorted({r["phase"] for r in rows}):
            for m in ("msun_count", "audc"):
                by_sys = defaultdict(list)
                for (p, phase, s, seed), r in idx.items():
                    if p != pol or phase != ph:
                        continue
                    ref = idx.get((a.reference, ph, s, seed))
                    if ref is None or r.get(m) is None or ref.get(m) is None:
                        continue
                    by_sys[s].append(r[m] - ref[m])
                diffs = [v for vs in by_sys.values() for v in vs]
                if not diffs:
                    continue
                lo, hi = cluster_bootstrap(by_sys)
                paired[f"{pol} - {a.reference} | {ph} | {m}"] = {
                    "mean_diff": sum(diffs) / len(diffs), "ci95": [lo, hi], "n_pairs": len(diffs),
                    "n_systems": len(by_sys), "p_sign_flip": sign_flip_p(diffs),
                    "wins": sum(d > 0 for d in diffs), "losses": sum(d < 0 for d in diffs)}
    summary["paired_vs_reference"] = paired
    write_json(out / "summary.json", summary)

    try:  # optional figure: mean discovery curves per policy and phase
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        phases = sorted({e["phase"] for e in eps})
        fig, axes = plt.subplots(1, len(phases), figsize=(5 * len(phases), 4), squeeze=False)
        for ax, ph in zip(axes[0], phases):
            for pol in sorted({e["policy"] for e in eps}):
                cs = [curve(e, budget) for e in eps if e["policy"] == pol and e["phase"] == ph]
                if cs:
                    ax.plot(range(budget + 1), [sum(c[t] for c in cs) / len(cs) for t in range(budget + 1)], label=pol)
            ax.set_title(ph)
            ax.set_xlabel("oracle queries")
            ax.set_ylabel("new stable structures (mean)")
            ax.legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(out / "discovery_curves.png", dpi=120)
    except Exception as ex:  # noqa: BLE001
        print("plot skipped:", ex)
    print(json.dumps({k: v for k, v in summary.items() if k != "by_policy_phase"}, indent=1)[:3000])
    print(f"wrote {out}")


if __name__ == "__main__":
    main()

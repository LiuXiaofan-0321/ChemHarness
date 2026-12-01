"""Study 2 — Cold start (k = 0, 1, 2 completed campaigns): does an LLM-proposed first batch help?

The LLM structure sheet ranks the factors by expected importance (elicit_structure.py; no values). A first batch is
run, then the packaged SequentialPlanner's greedy corrected-prior rule continues to the budget of 20. Arms:
  greedy        no batch. k = 0: zero prior (the planner's first picks are random tie-breaks);
                k >= 1: flat-attribute hybrid transfer prior (the data-driven start; best no-LLM arm)
  random4       4 random conditions, then greedy
  lhs4 / lhs8   Latin-hypercube-style batch: every factor's levels as evenly covered as possible, random pairing
  dopt4 / dopt8 greedy D-optimal batch for the one-hot main-effects model (random start)
  ofat:llm:<m>  one experiment per level of the LLM's top-ranked factor (capped at 10 levels); the other factors are
                balanced at random (k = 0) or, for k >= 1, each experiment is the best-prior condition at that level
                (stratified exploitation: values from the data prior, the stratifying factor from the LLM)
  ofat:true     same with the factor whose main effects vary most in the OTHER campaigns (data reference; at k = 0
                it uses information a real cold start would not have)
  ofat:rand     same, averaged over all factors (LLM-removal ablation: a random factor choice)
k = 1, 2 use the few-source draws of Study 1 (common.few_source_draws). 10 seeds; batch randomness is sha256-seeded.
Writes runs/results/ht_structure/cold/<TABLE>.json.
Usage: .venv/bin/python -I scripts/ht_structure/eval_cold.py --workers 2
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402
import elicit_structure as E  # noqa: E402
from chemharness.structure import FlatAttributeStructure  # noqa: E402

OUTDIR = C.OUT / "cold"
MAX_OFAT = 10
MODELS = ("glm-4.7", "glm-4.5-air")


def lv_arrays(T, t):
    return {f: np.array([next(iter(c[f])) for c in T.by[t].cands], dtype=object) for f in T.factors}


def find(lv, assign, used):
    mask = np.ones(len(next(iter(lv.values()))), bool)
    for f, v in assign.items():
        mask &= lv[f] == v
    for j in np.where(mask)[0]:
        if int(j) not in used:
            return int(j)
    return None


def lhs_batch(T, t, m, rng):
    lv = lv_arrays(T, t)
    U = {f: sorted(set(lv[f])) for f in T.factors}
    for _ in range(500):
        want = {f: rng.permutation(np.resize(rng.permutation(U[f]), m)) for f in T.factors}
        used = []
        for i in range(m):
            j = find(lv, {f: want[f][i] for f in T.factors}, used)
            if j is None:
                break
            used.append(j)
        if len(used) == m:
            return used
    return [int(x) for x in rng.choice(len(T.by[t].cands), m, replace=False)]


def dopt_batch(T, t, m, rng):
    X = np.hstack([T.planner(t).corr.Phi, np.ones((len(T.by[t].cands), 1))])
    n = len(X)
    S = [int(rng.integers(n))]
    for _ in range(m - 1):
        Mi = np.linalg.inv(X[S].T @ X[S] + 1e-3 * np.eye(X.shape[1]))
        g = np.einsum("ij,jk,ik->i", X, Mi, X) + rng.random(n) * 1e-9
        g[S] = -np.inf
        S.append(int(np.argmax(g)))
    return S


def ofat_batch(T, t, factor, rng, prior=None):
    """One experiment per level of `factor` (<= MAX_OFAT levels). Without a prior: other factors balanced at random;
    with a prior: the best-prior condition at each level (levels ranked by their best prior when capped)."""
    lv = lv_arrays(T, t)
    levels = sorted(set(lv[factor]))
    if prior is None:
        if len(levels) > MAX_OFAT:
            levels = list(rng.choice(levels, MAX_OFAT, replace=False))
        others = [f for f in T.factors if f != factor]
        U = {f: sorted(set(lv[f])) for f in others}
        for _ in range(500):
            want = {f: rng.permutation(np.resize(rng.permutation(U[f]), len(levels))) for f in others}
            used = []
            for i, L in enumerate(levels):
                j = find(lv, {factor: L, **{f: want[f][i] for f in others}}, used)
                if j is None:
                    break
                used.append(j)
            if len(used) == len(levels):
                return used
        return [int(rng.choice(np.where(lv[factor] == L)[0])) for L in levels]
    best = {}
    for L in levels:
        idx = np.where(lv[factor] == L)[0]
        best[L] = int(idx[np.argmax(prior[idx] + rng.random(len(idx)) * 1e-9)])
    order = sorted(levels, key=lambda L: -prior[best[L]])[:MAX_OFAT]
    return [best[L] for L in order]


def true_top_factor(T, t):
    var = {f: np.mean([np.var(list(T._me[s][f].values())) for s in T.names if s != t]) for f in T.factors}
    return max(var, key=var.get)


def run_batch_arm(T, t, prior, make_batch, tag):
    out = []
    for sd in range(C.SEEDS):
        rng = np.random.default_rng(C.stable_seed("ht_cold", T.name, t, tag, sd))
        pl = T.planner(t)
        pl.rng = np.random.default_rng(sd)
        batch = make_batch(rng)
        out.append(C.run_with_batch(pl, prior, T.by[t].rel, batch, C.BUDGET).steps_to(C.HIT, C.CENSOR))
    return float(np.mean(out))


def evaluate_table(table: str) -> str:
    fp = OUTDIR / f"{table}.json"
    if fp.exists():
        return str(fp)
    t0 = time.time()
    T = C.Table(table)
    flat = FlatAttributeStructure(T.attrs)
    tops = {m: E.load(m, table)["aggregate"]["factor_rank"][0] for m in MODELS}
    res = {"table": table, "llm_top_factor": tops, "true_top_factor": {}, "regimes": {}}
    for k in (0, 1, 2):
        per = {}
        for t in T.names:
            res["true_top_factor"][t] = true_top_factor(T, t)
            draws = [()] if k == 0 else C.few_source_draws(T.names, t, k)
            acc = {}
            for d in draws:
                srcn = list(d)
                if srcn:
                    prior = T.form_prior(t, flat.weights(T.target_campaign(t), T.sources(srcn), T.factors), "hybrid", srcn)
                    pr = prior
                else:
                    prior = np.zeros(len(T.by[t].cands))
                    pr = None
                tag = "|".join(srcn)
                arms = {"greedy": float(np.mean(T.run(t, prior))),
                        "random4": run_batch_arm(T, t, prior, lambda r: [int(x) for x in r.choice(len(prior), 4, replace=False)], "r4" + tag),
                        "lhs4": run_batch_arm(T, t, prior, lambda r: lhs_batch(T, t, 4, r), "l4" + tag),
                        "lhs8": run_batch_arm(T, t, prior, lambda r: lhs_batch(T, t, 8, r), "l8" + tag),
                        "dopt4": run_batch_arm(T, t, prior, lambda r: dopt_batch(T, t, 4, r), "d4" + tag),
                        "dopt8": run_batch_arm(T, t, prior, lambda r: dopt_batch(T, t, 8, r), "d8" + tag)}
                for m, f in tops.items():
                    arms[f"ofat:llm:{m}"] = run_batch_arm(T, t, prior, lambda r, f=f: ofat_batch(T, t, f, r, pr), "o" + f + tag)
                ft = res["true_top_factor"][t]
                arms["ofat:true"] = run_batch_arm(T, t, prior, lambda r: ofat_batch(T, t, ft, r, pr), "o" + ft + tag)
                arms["ofat:rand"] = float(np.mean([run_batch_arm(T, t, prior, lambda r, f=f: ofat_batch(T, t, f, r, pr), "o" + f + tag)
                                                   for f in T.factors]))
                for a, v in arms.items():
                    acc.setdefault(a, []).append(v)
            for a, v in acc.items():
                per.setdefault(a, []).append(float(np.mean(v)))
        res["regimes"][f"k{k}"] = {"k": k, "per_target": per}
        print(f"{table} k{k}: " + ", ".join(f"{a}={np.mean(v):.2f}" for a, v in per.items()), flush=True)
    res["targets"] = T.names
    res["seconds"] = time.time() - t0
    OUTDIR.mkdir(parents=True, exist_ok=True)
    fp.write_text(json.dumps(res, indent=1))
    return str(fp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables", nargs="+", default=list(C.TABLES))
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    with Pool(min(args.workers, 2)) as pool:
        for r in pool.imap_unordered(evaluate_table, args.tables):
            print("wrote", r, flush=True)


if __name__ == "__main__":
    main()

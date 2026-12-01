"""Brainstorm B v6, experiment 1: decisive few-source test (k = 2..5 completed source campaigns).

Question: when only k = 2-5 completed campaigns exist (too few for data to learn the axis-wise transfer
structure), does the LLM-elicited structure beat the no-LLM learned structure (data_struct)?

For each table (SUZUKI 12 campaigns, BH 15), each held-out target t and each k, draw 30 distinct random
k-subsets of the other campaigns with a deterministic seed (sha256, not the per-process-salted hash()).
On every subset, all arms share the subset, the additive axis-wise prior form of cast_eval, and the same
budgeted greedy search with online ridge (cast_eval.search_static, 3 tie-break seeds):
  uniform, rule (hand chemistry rule, reference), oracle (NNLS on target data, reference),
  data_struct          no LLM: regress empirical source-source axis transferability on attribute agreement
  llm|M|V              LLM pairwise axis-wise scores (cached sim/ files)
  llm_struct|M|V       LLM one-shot attribute->axis structure (cached struct/ files)
  comb_llm|M|V         NEW: LLM pairwise scores as prior mean, data_struct-style regression as posterior:
  comb_struct|M|V      NEW: same with llm_struct as the prior mean.
  flat_struct, comb_flat   no-LLM control: equal attribute weights on every axis (score = fraction of matching
                       substrate attributes), alone and as the prior mean of the same posterior.
     score_a(t,s) = mu_a(t,s) + f(t,s).delta_a,  delta_a = argmin sum_{i<j in S} (y_ij - mu_ij - x_ij.delta)^2 + tau|delta|^2
     with y_ij the empirical Spearman of the two sources' axis profiles, x_ij = [1, attribute agreement],
     mu_ij the symmetrised LLM score. tau (prior strength) and the weight sharpness gamma are chosen jointly
     by leave-one-source-out on the sources only; ties (no information, e.g. k = 2) go to the largest tau
     (keep the prior) and gamma = 8.
Gamma for every arm: leave-one-source-out on the sources (cast_eval.calibrate_gamma); when all gammas tie
(LOSO uninformative) the default 8.0 is used (as learning_curve.py did for small k).
Metric: steps to >= 95% of the target max (21 = censored). Per target: mean over draws and seeds.
CIs: bootstrap over held-out campaigns (campaign-clustered), 4000 resamples; paired deltas per draw.
No LLM calls (cache files only).
Usage: .venv/bin/python -I scripts/brainstorm_B/few_source.py --tables SUZUKI BH --workers 4
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hte_data as H  # noqa: E402
import cast_eval as C  # noqa: E402
from headroom import axis_profile, oracle_axis_weights, uniform, boot  # noqa: E402

OUT = C.OUT
TAG = "_v6"
K = (2, 3, 4, 5)
GAMMAS = C.GAMMAS
GAMMA_DEFAULT = 8.0
TAUS = (0.1, 0.3, 1.0, 3.0, 10.0, 1e6)   # 1e6 = pure LLM prior
TAU_PRIOR_ONLY = 1e5
MODELS = ("deepseek-v4-pro", "deepseek-flash", "glm-4.7")
VARIANTS = ("named", "masked")


def stable_seed(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest(), 16) % (2 ** 31)


# ------------------------------------------------------------------ precomputed table
class Table:
    def __init__(self, name: str):
        self.name = name
        self.cs = H.suzuki_campaigns() if name == "SUZUKI" else H.bh_campaigns()
        self.N = len(self.cs)
        self.axes = self.cs[0].axes
        self.levels = {a: sorted({x[i] for c in self.cs for x in c.cands}) for i, a in enumerate(self.axes)}
        profs = [axis_profile(c) for c in self.cs]
        self.L, self.P = {}, {a: np.zeros((self.N, len(self.levels[a]))) for a in self.axes}
        for ci, c in enumerate(self.cs):
            for i, a in enumerate(self.axes):
                lv = {v: j for j, v in enumerate(self.levels[a])}
                self.L[(ci, a)] = np.array([lv[x[i]] for x in c.cands])
                for v, m in profs[ci][a].items():
                    self.P[a][ci, lv[v]] = m
        # empirical axis-wise transferability between campaigns (Spearman of axis profiles), NaN if < 3 levels
        from scipy.stats import spearmanr
        self.E = {}
        for a in self.axes:
            E = np.full((self.N, self.N), np.nan)
            for i in range(self.N):
                for j in range(self.N):
                    if i == j:
                        continue
                    lv = sorted(set(profs[i][a]) & set(profs[j][a]))
                    if len(lv) < 3:
                        continue
                    r = spearmanr([profs[i][a][v] for v in lv], [profs[j][a][v] for v in lv]).statistic
                    E[i, j] = 0.0 if np.isnan(r) else r
            self.E[a] = E
        self.attrs = C.ATTRS[name]
        self.AV = np.array([[c.context[q] for q in self.attrs] for c in self.cs], dtype=object)
        self.rank_rel = [rankdata(c.rel) for c in self.cs]
        self.Phi = [H.onehot(c)[0] for c in self.cs]
        # LLM caches -> (N, N) matrices per axis: [target i, source j]
        self.llm = {}
        for m in MODELS:
            for v in VARIANTS:
                sim = C.load_llm_sim(m, v, name)
                if sim is not None:
                    mats = {}
                    for a in self.axes:
                        M = np.full((self.N, self.N), 0.5)
                        for i, t in enumerate(self.cs):
                            for j, s in enumerate(self.cs):
                                sc = sim.get(t.id, {}).get(s.id, {}).get("scores")
                                if i != j and sc:
                                    M[i, j] = sc[a]
                        mats[a] = M
                    self.llm[("llm", m, v)] = mats
                st = C.load_struct(m, v, name)
                if st is not None:
                    W, attrs = st
                    mats = {}
                    for a in self.axes:
                        w = np.array([W[a][q] for q in attrs])
                        M = np.ones((self.N, self.N))
                        if w.sum() > 0:
                            for i in range(self.N):
                                for j in range(self.N):
                                    agree = np.array([1.0 if self.cs[i].context[q] == self.cs[j].context[q] else 0.0 for q in attrs])
                                    M[i, j] = float((w * agree).sum() / w.sum())
                        mats[a] = M
                    self.llm[("llm_struct", m, v)] = mats
        # no-LLM control (added in v6 after the first pass): equal attribute weights for every axis
        # ("similar substrates transfer"), same code path as llm_struct / comb_struct
        mats = {}
        for a in self.axes:
            M = np.zeros((self.N, self.N))
            for i in range(self.N):
                M[i] = self.agree(i, list(range(self.N))).mean(1)
            mats[a] = M
        self.llm[("flat_struct", "none", "equal")] = mats

    def agree(self, i, js) -> np.ndarray:
        return (self.AV[js] == self.AV[i]).astype(float)

    def prior(self, ti: int, S: list, w: dict) -> np.ndarray:
        p = np.zeros(self.cs[ti].n)
        for a in self.axes:
            p += (w[a] @ self.P[a][S])[self.L[(ti, a)]]
        return p

    def spearman(self, p, ti) -> float:
        if p.std() <= 0:
            return 0.0
        return float(np.corrcoef(rankdata(p), self.rank_rel[ti])[0, 1])


# ------------------------------------------------------------------ score functions (target index, source indices)
def ds_scores(T: Table, ti: int, S: list) -> dict:
    """== cast_eval.data_struct_scores on precomputed matrices."""
    k = len(S)
    out = {}
    for a in T.axes:
        if k < 3:
            out[a] = np.ones(k)
            continue
        X, y = [], []
        for ii in range(k):
            for jj in range(ii + 1, k):
                e = T.E[a][S[ii], S[jj]]
                if np.isnan(e):
                    continue
                X.append(np.concatenate([[1.0], T.agree(S[ii], [S[jj]])[0]]))
                y.append(e)
        X, y = np.array(X), np.array(y)
        beta = np.linalg.solve(X.T @ X + 0.1 * np.eye(X.shape[1]), X.T @ y)
        f = np.hstack([np.ones((k, 1)), T.agree(ti, S)])
        out[a] = np.clip(f @ beta, 0.0, 1.0)
    return out


def mat_scores(mats: dict, ti: int, S: list) -> dict:
    return {a: mats[a][ti, S].copy() for a in mats}


def comb_scores(T: Table, mats: dict, ti: int, S: list, tau: float) -> dict:
    """LLM score as prior mean, data_struct-style ridge regression of the residual as posterior."""
    k = len(S)
    out = {}
    for a in T.axes:
        mu_t = mats[a][ti, S]
        if k < 2 or tau >= TAU_PRIOR_ONLY:
            out[a] = np.clip(mu_t, 0.0, 1.0)
            continue
        X, r = [], []
        for ii in range(k):
            for jj in range(ii + 1, k):
                e = T.E[a][S[ii], S[jj]]
                if np.isnan(e):
                    continue
                mu = 0.5 * (mats[a][S[ii], S[jj]] + mats[a][S[jj], S[ii]])
                X.append(np.concatenate([[1.0], T.agree(S[ii], [S[jj]])[0]]))
                r.append(e - mu)
        if not X:
            out[a] = np.clip(mu_t, 0.0, 1.0)
            continue
        X, r = np.array(X), np.array(r)
        delta = np.linalg.solve(X.T @ X + tau * np.eye(X.shape[1]), X.T @ r)
        f = np.hstack([np.ones((k, 1)), T.agree(ti, S)])
        out[a] = np.clip(mu_t + f @ delta, 0.0, 1.0)
    return out


def weights(sc: dict, g: float) -> dict:
    return {a: C.power_weights(v, g) for a, v in sc.items()}


def calibrate(T: Table, score_fn, S: list) -> float:
    """LOSO on sources (as cast_eval.calibrate_gamma); all-tie -> GAMMA_DEFAULT."""
    vals = np.zeros(len(GAMMAS))
    for i, pt in enumerate(S):
        Sp = [s for j, s in enumerate(S) if j != i]
        sc = score_fn(pt, Sp)
        for gi, g in enumerate(GAMMAS):
            vals[gi] += T.spearman(T.prior(pt, Sp, weights(sc, g)), pt)
    vals /= len(S)
    if vals.max() - vals.min() < 1e-9:
        return GAMMA_DEFAULT
    return float(GAMMAS[int(np.argmax(vals))])


def calibrate_comb(T: Table, mats: dict, S: list) -> tuple[float, float]:
    M = np.zeros((len(TAUS), len(GAMMAS)))
    for i, pt in enumerate(S):
        Sp = [s for j, s in enumerate(S) if j != i]
        for ti_, tau in enumerate(TAUS):
            sc = comb_scores(T, mats, pt, Sp, tau)
            for gi, g in enumerate(GAMMAS):
                M[ti_, gi] += T.spearman(T.prior(pt, Sp, weights(sc, g)), pt)
    M /= len(S)
    best = M.max()
    cands = sorted(((ti_, gi) for ti_ in range(len(TAUS)) for gi in range(len(GAMMAS))),
                   key=lambda z: (-TAUS[z[0]], abs(np.log2(GAMMAS[z[1]] / GAMMA_DEFAULT)), GAMMAS[z[1]]))
    for ti_, gi in cands:
        if M[ti_, gi] >= best - 1e-9:
            return TAUS[ti_], GAMMAS[gi]
    raise RuntimeError


# ------------------------------------------------------------------ one (target, k) job
_T: dict = {}


def draw_subsets(T: Table, ti: int, k: int, n_draws: int) -> list:
    others = [j for j in range(T.N) if j != ti]
    rng = np.random.default_rng(stable_seed("few_source_v6", T.name, T.cs[ti].id, k))
    from math import comb
    n_draws = min(n_draws, comb(len(others), k))
    seen, out = set(), []
    while len(out) < n_draws:
        S = tuple(sorted(int(x) for x in rng.choice(others, k, replace=False)))
        if S not in seen:
            seen.add(S)
            out.append(list(S))
    return out


def run_job(args):
    table, ti, k, n_draws, seeds = args
    T = _T[table]
    t = T.cs[ti]
    rec = defaultdict(list)     # arm -> per-draw mean steps
    rec5 = defaultdict(list)    # arm -> per-draw mean best@5
    params = defaultdict(list)  # arm -> chosen (gamma) or (tau, gamma)
    subsets = draw_subsets(T, ti, k, n_draws)
    for S in subsets:
        Sc = [T.cs[j] for j in S]
        W = {"uniform": {a: uniform(k) for a in T.axes}, "rule": C.rule_weights(t, Sc), "oracle": oracle_axis_weights(t, Sc)}
        fn = lambda pt, Sp: ds_scores(T, pt, Sp)
        g = calibrate(T, fn, S)
        W["data_struct"] = weights(fn(ti, S), g)
        params["data_struct"].append(g)
        for (kind, m, v), mats in T.llm.items():
            nm = f"{kind}|{m}|{v}"
            fn = lambda pt, Sp, mats=mats: mat_scores(mats, pt, Sp)
            g = calibrate(T, fn, S)
            W[nm] = weights(fn(ti, S), g)
            params[nm].append(g)
            cn = {"llm": "comb_llm", "llm_struct": "comb_struct", "flat_struct": "comb_flat"}[kind] + f"|{m}|{v}"
            tau, gc = calibrate_comb(T, mats, S)
            W[cn] = weights(comb_scores(T, mats, ti, S, tau), gc)
            params[cn].append((tau, gc))
        for nm, w in W.items():
            p = T.prior(ti, S, w)
            rs = [C.search_static(t.rel, p, T.Phi[ti], sd) for sd in range(seeds)]
            rec[nm].append(float(np.mean([r["steps"] for r in rs])))
            rec5[nm].append(float(np.mean([r["best5"] for r in rs])))
    return table, t.id, k, {"steps": dict(rec), "best5": dict(rec5), "params": dict(params),
                            "subsets": [[T.cs[j].id for j in S] for S in subsets]}


def init_worker(tables):
    for tb in tables:
        _T[tb] = Table(tb)


# ------------------------------------------------------------------ checks against the original implementations
def self_check(T: Table, n=20):
    from headroom import additive_prior
    rng = np.random.default_rng(0)
    for _ in range(n):
        ti = int(rng.integers(T.N))
        others = [j for j in range(T.N) if j != ti]
        k = int(rng.integers(2, 6))
        S = list(rng.choice(others, k, replace=False))
        Sc = [T.cs[j] for j in S]
        t = T.cs[ti]
        w = {a: rng.dirichlet(np.ones(k)) for a in T.axes}
        assert np.allclose(T.prior(ti, S, w), additive_prior(t, Sc, w), atol=1e-12)
        a1, a2 = ds_scores(T, ti, S), C.data_struct_scores(t, Sc)
        assert all(np.allclose(a1[a], a2[a], atol=1e-10) for a in T.axes)
        for (kind, m, v), mats in T.llm.items():
            if kind == "flat_struct":
                ref = {a: np.array([np.mean([t.context[q] == s.context[q] for q in T.attrs]) for s in Sc]) for a in T.axes}
            elif kind == "llm":
                ref = C.llm_scores(C.load_llm_sim(m, v, T.name), t, Sc)
            else:
                ref = C.struct_scores(C.load_struct(m, v, T.name), t, Sc)
            got = mat_scores(mats, ti, S)
            assert all(np.allclose(got[a], ref[a], atol=1e-12) for a in T.axes), (kind, m, v)
            # comb with tau -> inf equals the prior
            cc = comb_scores(T, mats, ti, S, 1e6)
            assert all(np.allclose(cc[a], np.clip(ref[a], 0, 1)) for a in T.axes)
        from scipy.stats import spearmanr
        p = T.prior(ti, S, w)
        assert abs(T.spearman(p, ti) - spearmanr(p, t.rel).statistic) < 1e-10
    print(f"self-check {T.name}: ok ({n} random cases; arms: {sorted('|'.join(k) for k in T.llm)})", flush=True)


# ------------------------------------------------------------------ aggregation
def summarise(res: dict, table: str, ref="data_struct") -> dict:
    out = {}
    for k, byarm in res.items():
        out[k] = {}
        cids = sorted(byarm["uniform"])
        for arm, byc in byarm.items():
            means = [float(np.mean(byc[c])) for c in cids]
            row = {"steps": boot(means)}
            for r in (ref, "uniform"):
                if arm != r:
                    d = [float(np.mean(np.array(byc[c]) - np.array(byarm[r][c]))) for c in cids]
                    row[f"d_vs_{r}"] = boot(d)
                    # draw-level win/loss counts vs ref (paired on the same subset)
                    diffs = np.concatenate([np.array(byc[c]) - np.array(byarm[r][c]) for c in cids])
                    row[f"wlt_vs_{r}"] = [int((diffs < 0).sum()), int((diffs > 0).sum()), int((diffs == 0).sum())]
            out[k][arm] = row
    return out


def fmt(b, sign=False):
    s = "+" if sign else ""
    return f"{b['mean']:{s}.2f} [{b['lo']:{s}.1f}, {b['hi']:{s}.1f}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables", nargs="+", default=["SUZUKI", "BH"])
    ap.add_argument("--draws", type=int, default=30)
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    t0 = time.time()
    init_worker(args.tables)
    for tb in args.tables:
        self_check(_T[tb])
    if args.check:
        return
    jobs = [(tb, ti, k, args.draws, args.seeds) for tb in args.tables for ti in range(_T[tb].N) for k in K]
    raw = {tb: defaultdict(lambda: defaultdict(dict)) for tb in args.tables}
    raw5 = {tb: defaultdict(lambda: defaultdict(dict)) for tb in args.tables}
    meta = {tb: defaultdict(dict) for tb in args.tables}
    with Pool(args.workers, initializer=init_worker, initargs=(args.tables,)) as pool:
        for n, (tb, cid, k, r) in enumerate(pool.imap_unordered(run_job, jobs), 1):
            for arm, v in r["steps"].items():
                raw[tb][k][arm][cid] = v
                raw5[tb][k][arm][cid] = r["best5"][arm]
            meta[tb][k][cid] = {"params": r["params"], "subsets": r["subsets"]}
            if n % 10 == 0 or n == len(jobs):
                print(f"  {n}/{len(jobs)} jobs  {time.time() - t0:.0f}s", flush=True)
    full = {}
    for tb in args.tables:
        res = {k: {a: dict(v) for a, v in raw[tb][k].items()} for k in K}
        summ = summarise(res, tb)
        full[tb] = {"summary": {str(k): v for k, v in summ.items()},
                    "per_campaign_steps": {str(k): v for k, v in res.items()},
                    "per_campaign_best5": {str(k): {a: dict(v) for a, v in raw5[tb][k].items()} for k in K},
                    "meta": {str(k): v for k, v in meta[tb].items()}}
        print_tables(tb, summ)
    fp = OUT / f"few_source{TAG}.json"
    fp.write_text(json.dumps({"config": {"K": K, "draws": args.draws, "seeds": args.seeds, "taus": TAUS, "gammas": GAMMAS,
                                         "gamma_default": GAMMA_DEFAULT}, "tables": full}, indent=1))
    print(f"\nwrote {fp}  ({time.time() - t0:.0f}s)")


def print_tables(tb, summ):
    arms = sorted({a for k in summ for a in summ[k]})
    base = ["uniform", "data_struct", "rule", "oracle"]
    print(f"\n### {tb}: steps to >=95% (mean over campaigns [95% CI, campaign bootstrap]); k = number of source campaigns")
    print("| k | " + " | ".join(base) + " |")
    print("|---|" + "---|" * len(base))
    for k in K:
        print(f"| {k} | " + " | ".join(fmt(summ[k][a]["steps"]) for a in base) + " |")
    print(f"\n### {tb}: LLM arms, paired delta vs data_struct (negative = LLM faster); draw-level W/L/T")
    print("| arm | " + " | ".join(f"k={k}: steps; d vs data_struct" for k in K) + " |")
    print("|---|" + "---|" * len(K))
    for a in arms:
        if a in base:
            continue
        cells = []
        for k in K:
            r = summ[k][a]
            w = r["wlt_vs_data_struct"]
            cells.append(f"{r['steps']['mean']:.2f}; {fmt(r['d_vs_data_struct'], True)} ({w[0]}/{w[1]}/{w[2]})")
        print(f"| {a} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()

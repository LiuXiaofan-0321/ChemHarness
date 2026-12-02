"""Transfer Bayesian-optimisation baselines for the sequential benchmark of seq_eval.py: RGPE and a multi-task GP (ICM).

Protocol (identical to seq_eval.py, whose constants and metric are imported, not copied): the same five tables
(tables.load), leave-one-campaign-out (sources = every other campaign of the table, as in seq_eval.job), the same budget
(seq_eval.BUDGET: 20 for SUZUKI / BH / AMIDE, 8 for DEOXYF / ARYL), the same seeds (seq_eval.SEEDS), the same oracle
(the experiment returns the target's relative yield rel[j]) and the same metric (seq_eval.steps: first step with relative
yield >= 0.95, budget + 1 if never reached). Per-campaign means over seeds are paired by campaign name with the arms in
runs/results/mech_role/seq/<TABLE>.json; CIs are seq_eval.boot (campaign bootstrap, 4000 resamples).

Start. seq_eval has no initial design: every arm's first two experiments are the two best candidates of its own
source-derived prior (the online corrector starts after 2 observations; the seed only sets a 1e-9 tie-break jitter),
so there is no common first point to copy. Both baselines follow the same protocol, which is also the RGPE paper's
(v4 Sec. 5.2 / 6.1: methods that standardise observations start from two meta-learned configurations): no random /
space-filling design; the first two experiments are the two best candidates of the equal-weight mean of the
standardised source-GP posterior means (= RGPE's ensemble mean under its uniform small-data weights), and the model
takes over from two observations (with one observation the standardised target value is 0 and carries no
information). Ties are broken by a seeded random order. How often the first pick and the first two picks coincide with
each reference arm's is recorded (first_pick in the JSON).

GP model (both baselines). Conditions are one-hot encoded per factor; the kernel is the exponentiated Hamming kernel
k(x, x') = sf2 * exp(-sum_f [x_f != x'_f] / ell_f), i.e. an RBF on the one-hot encoding with one length-scale per factor
(the categorical kernel of the RGPE paper's SMAC3 setup). Outputs are standardised per task (zero mean, unit variance;
the target with its own observations so far; a single observation is only centred), so rel vs raw yield is immaterial.
Hyperparameters: MAP by L-BFGS-B with the priors of the RGPE paper's setup: top-hat (bounds 0.01-100) on ell_f,
log-normal(0, 1) on sf2, horseshoe(scale 0.1) on the noise variance; three deterministic restarts. Source GPs are fitted
once per campaign on its full table; the target GP is refitted after every experiment (from two observations on).

RGPE (Feurer, Letham, Hutter, Bakshy, "Practical transfer learning for Bayesian optimization", arXiv 1802.02219v4):
  base models   one GP per source campaign (fixed), plus the target GP
  ranking loss  number of misranked ordered pairs of target observations (v4 Eq. 3); for the target model, leave-one-out
                predictions with fixed hyperparameters, f_-k(x_k) vs f_-k(x_l) (v1 Eq. 2; v4 Eq. 4 as rendered compares
                f_-k(x_k) with y_l, which also penalises the diagonal)
  weights       S = 1000 bootstrap resamples of the target observations (v4 Algorithm 1); w_i = share of resamples in
                which model i has the lowest loss, ties split evenly (v4 Eq. 5); uniform weights with < 3 observations
  dilution      before weighting, base model i is dropped with probability 1 - (1 - n_t / H) * mean_s 1[l_i,s < l_t,s]
                (v4 Eq. 9), H = budget
  ensemble      mean sum_i w_i mu_i, variance sum_i w_i^2 var_i (latent); expected improvement over the best
                standardised target observation, maximised over the unmeasured candidates
Multi-task GP (intrinsic coregionalisation model, Bonilla et al. 2007):
  tasks         target + the k = 5 source campaigns most correlated (Pearson) with the target's observations so far;
                with < 3 observations or constant observations: the 5 most central sources (highest mean correlation
                with the other sources over the grid, a target-agnostic choice)
  covariance    B[i, j] * k_x(x, x') + noise, B = w w^T + diag(v) (rank 1); k_x is the Hamming kernel with unit scale
                and per-factor length-scales fixed per target to the median of the source GPs' MAP values (the joint
                likelihood is dominated by >= 5 x 20 source points vs <= 20 target points); w, v and a shared noise are
                re-estimated by MAP (w ~ N(0, 1), log v ~ N(log 0.1, 1.5^2), horseshoe(0.1) noise) after every experiment
  inference     exact, using the Kronecker structure of the fully observed sources (BH: 1-2 of 264 cells missing per
                source are imputed with that source GP's posterior mean, < 1% of source cells)
  acquisition   expected improvement on the target task's latent posterior over the best standardised observation
EI is evaluated in log space (asymptotic expansion for z < -6) so that tiny values never tie.

Packages: numpy and scipy (scipy.optimize L-BFGS-B, scipy.linalg; scipy is scikit-learn's own dependency and already
used by kernel.py). No new packages, no LLM calls.
Sensitivity (--sensitivity; primary settings above were fixed before any result): RGPE without the dilution drop, ICM
of rank 2, ICM with k = 10 and with all sources. Reported separately; the primary arms are unchanged.
Usage: .venv/bin/python -I scripts/mech_role/transfer_bo.py --workers 8 --sensitivity
Writes runs/results/mech_role/transfer_bo.json and transfer_bo.md.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")                            # one BLAS thread per worker process

import argparse
import json
import multiprocessing as mp
import sys
import time
import warnings
from pathlib import Path

import numpy as np
from scipy.linalg import cho_factor, cho_solve, solve_triangular
from scipy.optimize import minimize
from scipy.special import ndtr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import seq_eval as SE  # noqa: E402  (BUDGET, SEEDS, steps, boot, build_arms)
import tables as T  # noqa: E402
from chemharness.harness import ChemHarness  # noqa: E402

OUT_JSON = T.OUT / "transfer_bo.json"
OUT_MD = T.OUT / "transfer_bo.md"
SEQ = T.OUT / "seq"
REFS = ("chem_role", "data", "tanimoto", "uniform")          # paired comparisons asked for
CONTEXT = ("random", "cold", "flat")                          # shown in the means table only
S_BOOT = 1000                                                 # RGPE bootstrap resamples (paper: S = 1000)
K_MTGP = 5                                                    # ICM source tasks
N_INIT = 2                                                    # meta-learned start (see docstring)
RANK = 1                                                      # ICM rank
DILUTION = "v4"                                               # RGPE weight dilution: v4 Eq. 9 | none (sensitivity)
LOG2PI = np.log(2 * np.pi)

# bounds and priors (log scale)
B_SF2, B_ELL, B_SN2 = (np.log(1e-3), np.log(1e2)), (np.log(1e-2), np.log(1e2)), (np.log(1e-6), np.log(10.0))
HS_SCALE = 0.1


# ------------------------------------------------------------------------------------------------ grid
def build_grid(cs):
    """Union of all campaigns' conditions (= the full factorial) with integer level codes per factor."""
    keys, pos = [], {}
    for c in cs:
        for x in c.cands:
            if x not in pos:
                pos[x] = len(keys)
                keys.append(x)
    factors = list(cs[0].factors)
    lev = {f: sorted({next(iter(x[f])) for x in keys}) for f in factors}
    codes = np.array([[lev[f].index(next(iter(x[f]))) for f in factors] for x in keys], int)
    return {"keys": keys, "pos": pos, "codes": codes, "factors": factors}


def hamming(La, Lb):
    """F x a x b mismatch indicators."""
    return (La.T[:, :, None] != Lb.T[:, None, :]).astype(float)


def horseshoe_nlp(lsn):
    """-log horseshoe prior on the noise variance (SMAC3 approximation) and its derivative w.r.t. log variance."""
    u = 3.0 * (HS_SCALE / np.exp(lsn)) ** 2
    l1 = np.log1p(u)
    return -np.log(l1), 2 * u / ((1 + u) * l1)


# ------------------------------------------------------------------------------------------------ single-task GP
class HammingGP:
    """Zero-mean GP on standardised outputs, exponentiated Hamming kernel, MAP hyperparameters."""

    def __init__(self, Lobs, y):
        y = np.asarray(y, float)
        self.Lo = Lobs
        self.F = Lobs.shape[1]
        self.mu0 = float(y.mean()) if len(y) else 0.0
        sd = float(y.std()) if len(y) > 1 else 0.0
        self.sd0 = sd if sd > 1e-12 else 1.0
        self.y = (y - self.mu0) / self.sd0
        self.D = hamming(Lobs, Lobs)
        self.p = np.r_[0.0, np.zeros(self.F), np.log(0.01)]          # defaults (used with one observation)

    def _unpack(self, p):
        return np.exp(p[0]), np.exp(p[1:1 + self.F]), np.exp(p[-1])

    def _nlp(self, p):
        sf2, ell, sn2 = self._unpack(p)
        n = len(self.y)
        R = np.exp(-np.tensordot(1 / ell, self.D, 1))
        K = sf2 * R + (sn2 + 1e-9) * np.eye(n)
        try:
            cf = cho_factor(K, lower=True)
        except np.linalg.LinAlgError:
            return 1e10, np.zeros_like(p)
        a = cho_solve(cf, self.y)
        nll = 0.5 * self.y @ a + np.log(np.diag(cf[0])).sum()
        W = np.outer(a, a) - cho_solve(cf, np.eye(n))
        sR = sf2 * R
        g = np.empty_like(p)
        g[0] = -0.5 * np.sum(W * sR)
        for f in range(self.F):
            g[1 + f] = -0.5 * np.sum(W * sR * self.D[f]) / ell[f]
        g[-1] = -0.5 * np.trace(W) * sn2
        hs, dhs = horseshoe_nlp(p[-1])
        return nll + 0.5 * p[0] ** 2 + hs, g + np.r_[p[0], np.zeros(self.F), dhs]

    def fit(self):
        if len(self.y) >= 2:
            bounds = [B_SF2] + [B_ELL] * self.F + [B_SN2]
            best = None
            for le in (0.0, np.log(0.3), np.log(3.0)):
                x0 = np.r_[0.0, np.full(self.F, le), np.log(0.1)]
                r = minimize(self._nlp, x0, jac=True, method="L-BFGS-B", bounds=bounds)
                if best is None or r.fun < best.fun:
                    best = r
            self.p = best.x
        self._prep()
        return self

    def _prep(self):
        sf2, ell, sn2 = self._unpack(self.p)
        self.sf2, self.ell, self.sn2 = sf2, ell, sn2
        K = sf2 * np.exp(-np.tensordot(1 / ell, self.D, 1)) + (sn2 + 1e-9) * np.eye(len(self.y))
        self.cf = cho_factor(K, lower=True)
        self.alpha = cho_solve(self.cf, self.y)

    def predict(self, Lc):
        """Latent posterior mean and variance at conditions Lc (standardised scale)."""
        Ks = self.sf2 * np.exp(-np.tensordot(1 / self.ell, hamming(Lc, self.Lo), 1))
        mu = Ks @ self.alpha
        v = solve_triangular(self.cf[0], Ks.T, lower=True)
        return mu, np.maximum(self.sf2 - (v ** 2).sum(0), 1e-12)

    def loo_matrix(self):
        """F[k, l] = prediction at x_l of the GP fitted without observation k (fixed hyperparameters)."""
        n = len(self.y)
        R = self.sf2 * np.exp(-np.tensordot(1 / self.ell, self.D, 1))
        out = np.zeros((n, n))
        for k in range(n):
            m = np.arange(n) != k
            cf = cho_factor(R[np.ix_(m, m)] + (self.sn2 + 1e-9) * np.eye(n - 1), lower=True)
            out[k] = R[:, m] @ cho_solve(cf, self.y[m])
        return out


# ------------------------------------------------------------------------------------------------ ICM
class ICM:
    """Rank-1 ICM over (sources fully observed on the grid) + target (observed at O); exact inference via the
    eigendecompositions of B_SS and K_x. Joint log likelihood = log p(Y_S) + log p(y_O | Y_S)."""

    def __init__(self, Qx, lx, YS, O, yO):
        self.Qx, self.lx = Qx, lx
        self.QtY = Qx.T @ YS
        self.k = YS.shape[1]
        self.O = np.asarray(O, int)
        self.QO = Qx[self.O]
        self.yO = np.asarray(yO, float)

    def _unpack(self, p):
        k1, r = self.k + 1, RANK
        W, v, s2 = p[:k1 * r].reshape(k1, r), np.exp(p[k1 * r:k1 * (r + 1)]), np.exp(p[-1])
        return W @ W.T + np.diag(v), s2

    def _parts(self, p):
        B, s2 = self._unpack(p)
        k = self.k
        lB, QB = np.linalg.eigh(B[:k, :k])
        Z = self.QtY @ QB
        D = self.lx[:, None] * np.maximum(lB, 0)[None, :] + s2
        c = QB.T @ B[:k, k]
        h = (Z / D) @ c
        g = (c ** 2 / D).sum(1)
        e = np.maximum(B[k, k] * self.lx - self.lx ** 2 * g, 0.0)      # stage-1 target covariance, eigenbasis of K_x
        mcoef = self.lx * h                                              # stage-1 target mean = Qx @ mcoef
        return B, s2, Z, D, e, mcoef

    def nlp(self, p):
        B, s2, Z, D, e, mcoef = self._parts(p)
        ll = -0.5 * (Z ** 2 / D).sum() - 0.5 * np.log(D).sum()
        n = len(self.O)
        S_OO = (self.QO * e) @ self.QO.T + (s2 + 1e-9) * np.eye(n)
        try:
            cf = cho_factor(S_OO, lower=True)
        except np.linalg.LinAlgError:
            return 1e10
        r = self.yO - self.QO @ mcoef
        ll += -0.5 * r @ cho_solve(cf, r) - np.log(np.diag(cf[0])).sum()
        k1, r = self.k + 1, RANK
        prior = (0.5 * (p[:k1 * r] ** 2).sum() + 0.5 * (((p[k1 * r:k1 * (r + 1)] - np.log(0.1)) / 1.5) ** 2).sum()
                 + horseshoe_nlp(p[-1])[0])
        return -ll + prior

    def fit(self, warm=None):
        k1, r = self.k + 1, RANK
        bounds = [(-3.0, 3.0)] * (k1 * r) + [(np.log(1e-4), np.log(10.0))] * k1 + [B_SN2]
        starts = []
        for wt, lv in ((0.5, np.log(0.3)), (0.0, np.log(1.0))):
            W0 = np.full((k1, r), 0.1)
            W0[:, 0] = np.r_[np.full(self.k, 0.8), wt]
            starts.append(np.r_[W0.ravel(), np.full(self.k, np.log(0.3)), lv, np.log(0.05)])
        if warm is not None:
            starts.append(warm)
        best = None
        for x0 in starts:
            r = minimize(self.nlp, x0, method="L-BFGS-B", bounds=bounds)
            if best is None or r.fun < best.fun:
                best = r
        self.p = best.x
        return self

    def predict(self):
        """Target-task latent posterior mean and variance on the whole grid."""
        B, s2, Z, D, e, mcoef = self._parts(self.p)
        m = self.Qx @ mcoef
        S_gO = (self.Qx * e) @ self.QO.T
        diag = (self.Qx ** 2) @ e
        n = len(self.O)
        cf = cho_factor((self.QO * e) @ self.QO.T + (s2 + 1e-9) * np.eye(n), lower=True)
        mu = m + S_gO @ cho_solve(cf, self.yO - m[self.O])
        V = solve_triangular(cf[0], S_gO.T, lower=True)
        return mu, np.maximum(diag - (V ** 2).sum(0), 1e-12)

    def task_corr(self):
        B, _ = self._unpack(self.p)
        d = np.sqrt(np.diag(B))
        return (B[:self.k, self.k] / (d[:self.k] * d[self.k])).tolist()


# ------------------------------------------------------------------------------------------------ acquisition
def log_ei(mu, sd, best):
    sd = np.maximum(sd, 1e-12)
    z = (mu - best) / sd
    out = np.empty_like(z)
    hi = z > -6
    zh = z[hi]
    out[hi] = np.log(np.maximum(zh * ndtr(zh) + np.exp(-0.5 * zh ** 2) / np.sqrt(2 * np.pi), 1e-300))
    zl = z[~hi]
    out[~hi] = -0.5 * zl ** 2 - 0.5 * LOG2PI - 2 * np.log(-zl) + np.log1p(-3 / zl ** 2 + 15 / zl ** 4)
    return out + np.log(sd)


def pick(score, measured, order):
    s = np.array(score, float)
    s[list(measured)] = -np.inf
    return int(order[np.argmax(s[order])])          # first maximum in a seeded random order = random tie-break


def standardise(y):
    y = np.asarray(y, float)
    sd = y.std() if len(y) > 1 else 0.0
    return (y - y.mean()) / (sd if sd > 1e-12 else 1.0)


# ------------------------------------------------------------------------------------------------ source fits
GRIDS: dict = {}
SRC: dict = {}


def fit_source(args):
    table, ci = args
    cs = T.load(table)
    G = GRIDS[table]
    c = cs[ci]
    idx = np.array([G["pos"][x] for x in c.cands])
    gp = HammingGP(G["codes"][idx], c.y).fit()
    mu, var = gp.predict(G["codes"])
    ys = mu.copy()
    ys[idx] = gp.y                                    # data where observed, GP mean where the source lacks the cell
    return c.name, {"mu": mu, "var": var, "ys": ys, "ell": gp.ell, "sf2": gp.sf2, "sn2": gp.sn2,
                    "n_missing": int(len(G["keys"]) - len(idx))}


# ------------------------------------------------------------------------------------------------ the two planners
SRC_T: dict = {}                                       # SRC[table] inside a job


def run_rgpe(t, srcs, tidx, codes, budget, seed, cache):
    rel = t.rel
    Nt = len(tidx)
    order = np.random.default_rng(seed).permutation(Nt)
    rng = np.random.default_rng([seed, 17])
    mu_b = np.array([SRC_T[s]["mu"][tidx] for s in srcs])            # base models on the target's candidates
    var_b = np.array([SRC_T[s]["var"][tidx] for s in srcs])
    m = len(srcs)
    measured, diag = [], []
    for _ in range(min(budget, Nt)):
        n = len(measured)
        if n < N_INIT:
            score = mu_b.mean(0)
            diag.append({"w_target": 1 / (m + 1), "kept": m})
        else:
            y = rel[measured]
            ys = standardise(y)
            key = tuple(measured)
            if key not in cache:
                gp = HammingGP(codes[tidx[measured]], y).fit()
                mt, vt = gp.predict(codes[tidx])
                cache[key] = (mt, vt, gp.loo_matrix() if n >= 3 else None)
            mt, vt, Fl = cache[key]
            if n < 3:
                w = np.full(m + 1, 1 / (m + 1))
                kept = m
            else:
                P = mu_b[:, measured]                                   # m x n base predictions at observations
                yl = y[:, None] < y[None, :]
                M = np.concatenate([(P[:, :, None] < P[:, None, :]) ^ yl[None],
                                    ((np.diag(Fl)[:, None] < Fl) ^ yl)[None]]).astype(float)
                idx = rng.integers(0, n, (S_BOOT, n))
                C = np.zeros((S_BOOT, n))
                np.add.at(C, (np.repeat(np.arange(S_BOOT), n), idx.ravel()), 1.0)
                L = np.einsum("sa,mab,sb->sm", C, M, C)                 # S x (m + 1), last column = target
                p_keep = (1 - n / budget) * (L[:, :m] < L[:, [m]]).mean(0)
                keep = np.r_[rng.random(m) < p_keep, True]
                if DILUTION == "none":
                    keep[:] = True
                Lk = np.where(keep[None, :], L, np.inf)
                ismin = Lk == Lk.min(1, keepdims=True)
                w = (ismin / ismin.sum(1, keepdims=True)).mean(0)
                kept = int(keep[:m].sum())
            mu = w[:m] @ mu_b + w[m] * mt
            var = (w[:m] ** 2) @ var_b + w[m] ** 2 * vt
            score = log_ei(mu, np.sqrt(var), ys.max())
            diag.append({"w_target": float(w[m]), "kept": kept})
        measured.append(pick(score, measured, order))
    return measured, diag


def run_mtgp(t, srcs, tidx, Qx, lx, YS, central, budget, seed, cache):
    rel = t.rel
    Nt = len(tidx)
    order = np.random.default_rng(seed).permutation(Nt)
    mu_b0 = np.array([SRC_T[s]["mu"][tidx] for s in srcs]).mean(0)
    measured, diag, warm = [], [], {}
    for _ in range(min(budget, Nt)):
        n = len(measured)
        if n < N_INIT:
            score = mu_b0
            diag.append(None)
        else:
            key = tuple(measured)
            if key not in cache:
                y = rel[measured]
                O = tidx[measured]
                if n >= 3 and y.std() > 1e-12:
                    with np.errstate(invalid="ignore", divide="ignore"):
                        r = np.array([np.corrcoef(y, YS[O, i])[0, 1] for i in range(len(srcs))])
                    r = np.where(np.isfinite(r), r, -np.inf)
                    sel = sorted(np.argsort(-r, kind="stable")[:K_MTGP].tolist())
                    how = "corr"
                else:
                    sel = sorted(central[:K_MTGP])
                    how = "central"
                icm = ICM(Qx, lx, YS[:, sel], O, standardise(y)).fit(warm.get(tuple(sel)))
                mu, var = icm.predict()
                cache[key] = (mu[tidx], var[tidx], standardise(y).max(), icm.p, sel,
                              {"sel": [srcs[i] for i in sel], "how": how, "rho": icm.task_corr()})
            mu, var, best, p, sel, info = cache[key]
            warm[tuple(sel)] = p
            score = log_ei(mu, np.sqrt(var), best)
            diag.append(info)
        measured.append(pick(score, measured, order))
    return measured, diag


# ------------------------------------------------------------------------------------------------ job
def ref_rows(table):
    d = json.loads((SEQ / f"{table}.json").read_text())
    return d, {r["target"]: r for r in d["rows"]}


def job(args):
    table, ti, cfg = args
    global SRC_T, K_MTGP, RANK, DILUTION
    SRC_T = SRC[table]
    K_MTGP, RANK, DILUTION = cfg["k"], cfg["rank"], cfg["dilution"]
    cs = T.load(table)
    G = GRIDS[table]
    t = cs[ti]
    budget, seeds = SE.BUDGET[table], SE.SEEDS[table]
    srcs = [c.name for c in cs if c.name != t.name]
    tidx = np.array([G["pos"][x] for x in t.cands])
    codes = G["codes"]
    rel = t.rel
    out = {"target": t.name, "res": {}, "first_pick": {}, "first2": {}, "first_rel": {}, "diag": {}}
    t0 = time.time()

    # RGPE
    if "rgpe" in cfg["arms"]:
        cache, st, fp, dg = {}, [], [], None
        for s in range(seeds):
            picks, d = run_rgpe(t, srcs, tidx, codes, budget, s, cache)
            st.append(SE.steps(rel[picks], budget))
            fp.append(picks[:2])
            dg = dg or d
        out["res"]["rgpe"] = {"steps": float(np.mean(st)), "per_seed": st}
        out["first2"]["rgpe"] = fp
        out["diag"]["rgpe_seed0"] = dg
    if "mtgp" in cfg["arms"]:
        mtgp_block(t, srcs, tidx, codes, budget, seeds, rel, out)
    if cfg["repro"]:
        repro_block(table, cs, t, budget, seeds, rel, out)
    for a, v in out["first2"].items():
        out["first_pick"][a] = [x[0] for x in v]
        out["first_rel"][a] = float(np.mean(rel[[x[0] for x in v]]))
    out["sec"] = round(time.time() - t0, 1)
    return out


def mtgp_block(t, srcs, tidx, codes, budget, seeds, rel, out):

    # MTGP: input kernel fixed per target from the source GPs; eigendecomposition once
    ell = np.median(np.array([SRC_T[s]["ell"] for s in srcs]), 0)
    Kx = np.exp(-np.tensordot(1 / ell, hamming(codes, codes), 1))
    lx, Qx = np.linalg.eigh(Kx)
    lx = np.maximum(lx, 0.0)
    YS = np.array([SRC_T[s]["ys"] for s in srcs]).T                     # N x m (standardised, imputed)
    with np.errstate(invalid="ignore", divide="ignore"):
        Cm = np.corrcoef(YS.T)
    np.fill_diagonal(Cm, np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)       # an all-zero campaign (ARYL) has no correlations
        cen = np.nanmean(np.where(np.isfinite(Cm), Cm, np.nan), 1)
    central = np.argsort(-np.where(np.isfinite(cen), cen, -np.inf), kind="stable").tolist()
    cache, st, fp, dg = {}, [], [], None
    for s in range(seeds):
        picks, d = run_mtgp(t, srcs, tidx, Qx, lx, YS, central, budget, s, cache)
        st.append(SE.steps(rel[picks], budget))
        fp.append(picks[:2])
        dg = dg or d
    out["res"]["mtgp"] = {"steps": float(np.mean(st)), "per_seed": st}
    out["first2"]["mtgp"] = fp
    out["diag"]["mtgp_seed0"] = dg
    out["diag"]["mtgp_ell"] = ell.tolist()


def repro_block(table, cs, t, budget, seeds, rel, out):
    """Reference arms re-run with the harness and the recorded transfer form: reproduction check + first picks."""
    _, refrow = ref_rows(table)
    rr = refrow[t.name]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)       # DataLearnedStructure on the all-zero ARYL campaign
        arms = SE.build_arms(table, cs)
    S = [c.source() for c in cs if c.name != t.name]
    out["repro"] = {}
    for a in REFS:
        form = rr["form"][a]
        stp, fpa = [], []
        for s in range(seeds):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                tr = ChemHarness(structure=arms[a]).optimise(t.target(), t.cands, lambda j: float(rel[j]), S, t.factors,
                                                         budget=budget, seed=s, form=form)
            stp.append(SE.steps(tr.values, budget))
            fpa.append(tr.picks[:2])
        out["repro"][a] = {"rerun": float(np.mean(stp)), "json": rr["res"][a]["steps"]}
        out["first2"][a] = fpa


# ------------------------------------------------------------------------------------------------ summary
# sensitivity variants (--sensitivity): (name, arm, overrides of the primary configuration)
SENS = (("rgpe_no_dilution", "rgpe", {"dilution": "none"}),
        ("mtgp_rank2", "mtgp", {"rank": 2}),
        ("mtgp_k10", "mtgp", {"k": 10}),
        ("mtgp_all_sources", "mtgp", {"k": 10 ** 6}))


def sens_summary(table, rows, arm, main_rows) -> dict:
    rng = np.random.default_rng(0)
    _, refrow = ref_rows(table)
    names = [r["target"] for r in rows]
    v = np.array([r["res"][arm]["steps"] for r in rows])
    base = {r["target"]: r["res"][arm]["steps"] for r in main_rows}
    out = {"mean": float(v.mean()), "ci": SE.boot(v, rng), "per_campaign": v.tolist(), "paired": {}}
    for ref in REFS:
        dd = v - np.array([refrow[nm]["res"][ref]["steps"] for nm in names])
        out["paired"][ref] = {"d": float(dd.mean()), "ci": SE.boot(dd, rng)}
    dd = v - np.array([base[nm] for nm in names])
    out["paired"]["primary"] = {"d": float(dd.mean()), "ci": SE.boot(dd, rng)}
    return out


def summarise(table, rows) -> dict:
    rng = np.random.default_rng(0)
    d, refrow = ref_rows(table)
    names = [r["target"] for r in rows]
    ours = {a: np.array([r["res"][a]["steps"] for r in rows]) for a in ("rgpe", "mtgp")}
    refs = {a: np.array([refrow[nm]["res"][a]["steps"] for nm in names]) for a in REFS + CONTEXT}
    arms = {}
    for a, v in {**ours, **refs}.items():
        arms[a] = {"mean": float(v.mean()), "ci": SE.boot(v, rng), "per_campaign": v.tolist(),
                   "source": "transfer_bo" if a in ours else "seq json"}
    paired = {}
    for a, v in ours.items():
        paired[a] = {}
        for ref in REFS + (("mtgp",) if a == "rgpe" else ()):
            w = refs[ref] if ref in refs else ours[ref]
            dd = v - w
            paired[a][ref] = {"d": float(dd.mean()), "ci": SE.boot(dd, rng), "n_fewer": int((dd < 0).sum()),
                              "n_more": int((dd > 0).sum()), "n_tie": int((dd == 0).sum())}
    first = {}
    for a in ("rgpe", "mtgp"):
        first[a] = {"rel_first": float(np.mean([r["first_rel"][a] for r in rows]))}
        for ref in REFS:
            same = [np.mean(np.array(r["first_pick"][a]) == np.array(r["first_pick"][ref])) for r in rows]
            first[a][f"same_as_{ref}"] = float(np.mean(same))
            same2 = [np.mean([set(x) == set(y) for x, y in zip(r["first2"][a], r["first2"][ref])]) for r in rows]
            first[a][f"same2_as_{ref}"] = float(np.mean(same2))
    first_ref = {a: float(np.mean([r["first_rel"][a] for r in rows])) for a in REFS}
    repro = {a: float(max(abs(r["repro"][a]["rerun"] - r["repro"][a]["json"]) for r in rows)) for a in REFS}
    wt = [np.mean([x["w_target"] for x in r["diag"]["rgpe_seed0"][3:]]) for r in rows
          if len(r["diag"]["rgpe_seed0"]) > 3]
    corr_sel = [x["how"] == "corr" for r in rows for x in r["diag"]["mtgp_seed0"] if x]
    return {"table": table, "budget": SE.BUDGET[table], "seeds": SE.SEEDS[table], "n_campaigns": len(rows),
            "seq_json_n_campaigns": d["n_campaigns"], "arms": arms, "paired": paired, "first_pick": first,
            "first_pick_rel_refs": first_ref, "repro_max_abs_diff": repro,
            "rgpe_mean_target_weight_from_n3": float(np.mean(wt)) if wt else None,
            "mtgp_share_steps_corr_selected": float(np.mean(corr_sel)) if corr_sel else None,
            "source_gp_missing_cells": {k: v["n_missing"] for k, v in SRC[table].items() if v["n_missing"]},
            "rows": rows}


def fmt_ci(e):
    return f"{e['mean']:.2f} [{e['ci'][0]:.2f}, {e['ci'][1]:.2f}]"


def write_md(res: dict, path: Path):
    tbs = [t for t in T.TABLES if t in res["tables"]]
    L = ["# Transfer-BO baselines (RGPE, multi-task GP) on the sequential benchmark", "",
         "Generated by `scripts/mech_role/transfer_bo.py` (full protocol and modelling choices in its docstring). "
         "Metric: experiments to the first relative yield >= 0.95 (budget + 1 if never reached), leave-one-campaign-"
         "out, same tables, budgets, seeds and metric as `seq_eval.py`; per-campaign means over seeds; 95% CIs by "
         "campaign bootstrap (4000). Reference arms are read from `runs/results/mech_role/seq/<TABLE>.json` and "
         "paired by campaign. Lower is better.", "",
         "## Mean steps to 95% [95% CI]", "",
         "| arm | " + " | ".join(f"{t} (B={res['tables'][t]['budget']}, n={res['tables'][t]['n_campaigns']})" for t in tbs) + " |",
         "|---|" + "---|" * len(tbs)]
    for a in ("rgpe", "mtgp") + REFS + CONTEXT:
        L.append(f"| {a} | " + " | ".join(fmt_ci(res["tables"][t]["arms"][a]) for t in tbs) + " |")
    L += ["", "## Paired differences (baseline minus reference; negative = baseline needs fewer experiments)", "",
          "Mean difference [95% CI]; (campaigns fewer / more / tied).", ""]
    for a in ("rgpe", "mtgp"):
        L += [f"### {a}", "", "| vs | " + " | ".join(tbs) + " |", "|---|" + "---|" * len(tbs)]
        for ref in res["tables"][tbs[0]]["paired"][a]:
            cells = []
            for t in tbs:
                p = res["tables"][t]["paired"][a][ref]
                cells.append(f"{p['d']:+.2f} [{p['ci'][0]:+.2f}, {p['ci'][1]:+.2f}] ({p['n_fewer']}/{p['n_more']}/{p['n_tie']})")
            L.append(f"| {ref} | " + " | ".join(cells) + " |")
        L.append("")
    L += ["## Start and pairing checks", "",
          "`seq_eval.py` has no initial design: each arm's first two experiments are the two best candidates of its "
          "own source-derived prior (the online corrector starts after two observations; the seed only breaks ties). "
          "There is therefore no common first point to copy, so an exact match is impossible. Both baselines follow "
          "the same protocol, which is also the RGPE paper's for methods that standardise observations (two "
          "meta-learned starting configurations): their first two experiments are the two best candidates of the "
          "equal-weight mean of the standardised source-GP posterior means (identical for RGPE and MTGP), and the "
          "model takes over from two observations. Share of (campaign, seed) runs whose first pick (first two picks, "
          "as a set) equals the reference arm's, and mean relative yield of the first pick:", "",
          "| | " + " | ".join(tbs) + " |", "|---|" + "---|" * len(tbs)]
    for ref in REFS:
        L.append(f"| first pick = {ref} | " + " | ".join(f"{res['tables'][t]['first_pick']['rgpe'][f'same_as_{ref}']:.2f}"
                                                        for t in tbs) + " |")
    for ref in REFS:
        L.append(f"| first two picks = {ref}'s | " + " | ".join(
            f"{res['tables'][t]['first_pick']['rgpe'][f'same2_as_{ref}']:.2f}" for t in tbs) + " |")
    for a in ("rgpe", "mtgp"):
        L.append(f"| rel. yield of first pick, {a} | " + " | ".join(f"{res['tables'][t]['first_pick'][a]['rel_first']:.2f}"
                                                                for t in tbs) + " |")
    for ref in REFS:
        L.append(f"| rel. yield of first pick, {ref} | " + " | ".join(f"{res['tables'][t]['first_pick_rel_refs'][ref]:.2f}"
                                                                  for t in tbs) + " |")
    L += ["", "Reproduction check: re-running the four reference arms with the harness, the recorded transfer form and "
          "the same seeds gives per-campaign steps that differ from the seq JSONs by at most: " +
          "; ".join(f"{t} " + ", ".join(f"{a} {v:g}" for a, v in res["tables"][t]["repro_max_abs_diff"].items())
                    for t in tbs) + ".", "",
          "## Diagnostics", "",
          "| | " + " | ".join(tbs) + " |", "|---|" + "---|" * len(tbs),
          "| RGPE mean target-model weight (steps with >= 3 observations, seed 0) | " +
          " | ".join(f"{res['tables'][t]['rgpe_mean_target_weight_from_n3']:.2f}" for t in tbs) + " |",
          "| MTGP share of steps with sources selected by correlation (else central) | " +
          " | ".join(f"{res['tables'][t]['mtgp_share_steps_corr_selected']:.2f}" for t in tbs) + " |", "",
          "Missing source cells imputed for the ICM (BH only): " +
          ", ".join(f"{t}: {sum(res['tables'][t]['source_gp_missing_cells'].values())} cells over "
                    f"{len(res['tables'][t]['source_gp_missing_cells'])} campaigns" for t in tbs
                    if res['tables'][t]['source_gp_missing_cells']) + ".", "",
          "## Choices and deviations", "",
          "- Kernel: exponentiated Hamming kernel on the factor levels (RBF on the one-hot encoding with one "
          "length-scale per factor); outputs standardised per task; MAP hyperparameters (top-hat 0.01-100 on "
          "length-scales, log-normal(0,1) on signal variance, horseshoe(0.1) on noise), L-BFGS-B, 3 restarts.",
          "- RGPE follows arXiv 1802.02219v4: bootstrap over target observations (S = 1000), ranking loss on "
          "ordered pairs, ties in the argmin split evenly, uniform weights below 3 observations, randomised "
          "weight-dilution drop (Eq. 9, horizon = budget). The target model's loss uses leave-one-out predictions "
          "with fixed hyperparameters compared with each other, f_-k(x_k) vs f_-k(x_l) (v1 Eq. 2); v4 Eq. 4 as "
          "rendered compares f_-k(x_k) with y_l.",
          "- Multi-task GP: rank-1 ICM over the target and the 5 sources most correlated with the target's "
          "observations (5 most central sources while < 3 or constant observations); input length-scales fixed per "
          "target at the median of the source GPs' MAP values, task covariance and noise re-estimated by MAP after "
          "every experiment. k = 5 was fixed before any result; all sources (up to 63 for ARYL, i.e. 129 task-"
          "covariance and noise parameters re-fitted after every experiment, about 10 min on 8 CPUs) and k = 10 are "
          "reported as sensitivity variants below.",
          "- EI in log space; ties broken by a seeded random order. The ICM and the target GP are deterministic given "
          "the experiments so far, so seeds change the ICM only through tie-breaks; for RGPE they also change the "
          "bootstrap and the dilution draws.",
          ""]
    sv = [n for n, _, _ in SENS if all(n in res["tables"][t].get("sensitivity", {}) for t in tbs)]
    if sv:
        L += ["## Sensitivity (primary settings fixed before results; variants for robustness only)", "",
              "Variants: RGPE without the weight-dilution drop; ICM of rank 2; ICM with the 10 most correlated "
              "sources; ICM with all sources. Mean steps [95% CI], then paired difference vs the primary arm and vs "
              "chem_role / uniform [95% CI].", "",
              "| variant | " + " | ".join(tbs) + " |", "|---|" + "---|" * len(tbs)]
        for nmv in sv:
            L.append(f"| {nmv} | " + " | ".join(fmt_ci(res["tables"][t]["sensitivity"][nmv]) for t in tbs) + " |")
        for ref in ("primary", "chem_role", "uniform"):
            for nmv in sv:
                cells = []
                for t in tbs:
                    q = res["tables"][t]["sensitivity"][nmv]["paired"][ref]
                    cells.append(f"{q['d']:+.2f} [{q['ci'][0]:+.2f}, {q['ci'][1]:+.2f}]")
                L.append(f"| {nmv} - {ref} | " + " | ".join(cells) + " |")
        L.append("")
    path.write_text("\n".join(L))


def main():
    global K_MTGP, RANK, DILUTION
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables", nargs="+", default=list(T.TABLES))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out-json", default=str(OUT_JSON))
    ap.add_argument("--out-md", default=str(OUT_MD))
    ap.add_argument("--k-mtgp", type=int, default=K_MTGP, help="exploration only (primary: 5)")
    ap.add_argument("--rank", type=int, default=RANK, help="exploration only (primary: 1)")
    ap.add_argument("--dilution", choices=("v4", "none"), default=DILUTION, help="exploration only (primary: v4)")
    ap.add_argument("--sensitivity", action="store_true", help="also run the SENS variants")
    a = ap.parse_args()
    K_MTGP, RANK, DILUTION = a.k_mtgp, a.rank, a.dilution
    cfg = {"arms": ("rgpe", "mtgp"), "repro": True, "k": K_MTGP, "rank": RANK, "dilution": DILUTION}
    ctx = mp.get_context("fork")
    res = {"script": "scripts/mech_role/transfer_bo.py", "settings": {
        "S_boot": S_BOOT, "k_mtgp": K_MTGP, "icm_rank": RANK, "rgpe_dilution": DILUTION, "n_init": N_INIT, "kernel": "exponentiated Hamming (per-factor ell)",
        "priors": "ell top-hat [0.01, 100]; sf2 lognormal(0,1); noise horseshoe(0.1); ICM w~N(0,1), log v~N(log .1, 1.5)",
        "budget": SE.BUDGET, "seeds": SE.SEEDS}, "tables": {}}
    for tb in a.tables:
        t0 = time.time()
        cs = T.load(tb)
        GRIDS[tb] = build_grid(cs)
        with ctx.Pool(a.workers) as p:
            SRC[tb] = dict(p.map(fit_source, [(tb, i) for i in range(len(cs))], chunksize=1))
        print(f"{tb}: {len(cs)} source GPs in {time.time() - t0:.0f}s", flush=True)
        n = len(cs) if a.limit is None else a.limit
        with ctx.Pool(a.workers) as p:
            rows = p.map(job, [(tb, i, cfg) for i in range(n)], chunksize=1)
        s = summarise(tb, rows)
        res["tables"][tb] = s
        print(f"{tb} done in {time.time() - t0:.0f}s: " + ", ".join(f"{k} {v['mean']:.2f}" for k, v in s["arms"].items())
              + f"; repro {s['repro_max_abs_diff']}", flush=True)
        if a.sensitivity:
            s["sensitivity"] = {}
            for nmv, arm, over in SENS:
                t1 = time.time()
                c2 = {**cfg, **over, "arms": (arm,), "repro": False}
                with ctx.Pool(a.workers) as p:
                    rv = p.map(job, [(tb, i, c2) for i in range(n)], chunksize=1)
                s["sensitivity"][nmv] = sens_summary(tb, rv, arm, rows)
                s["sensitivity"][nmv]["config"] = {k: v for k, v in c2.items() if k != "repro"}
                print(f"   {tb} {nmv}: {s['sensitivity'][nmv]['mean']:.2f} ({time.time() - t1:.0f}s)", flush=True)
    Path(a.out_json).write_text(json.dumps(res, indent=1))
    write_md(res, Path(a.out_md))
    print("STAGE transfer-bo-done", flush=True)


if __name__ == "__main__":
    main()

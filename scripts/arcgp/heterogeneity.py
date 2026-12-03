"""Structural heterogeneity across ANOVA terms: a proposition, its source-only plug-in estimate H, and a post hoc test
of the prediction that ARC-GP's gain over shared-task-kernel baselines grows with H.

Question. ARC-GP v3 beats a contextual GP (Krause & Ong 2011: one context kernel k_z shared by every input direction)
clearly on T1 and ties on T2-T5 and H1-H3. ARC-GP's theory (SYNTHESIS Corollary 1) says a shared task kernel pays
when different ANOVA terms prefer different task covariances. The proposition in heterogeneity.md quantifies this:
the expected zero-shot log-score deficit (per contrast column, variance-weighted over main terms) of the best shared
coregionalisation, relative to per-term structure, equals Het >= 0; Het = 0 iff one routing direction attains every
term's optimum.

Class (ARC-GP's Stage-1 family, re-parametrised so the routing direction can be tied across terms)
    T(phi, rho) = rho (phi_0 11^T + sum_{b in S} phi_b G_b) + (1 - rho) I
S a support of ARC-GP's lattice over the named context kernels (attribute matches + similarity), phi on the simplex
over {0} + S (named elements >= 0.1, step 0.1), rho in {0 (private), 0.1, ..., 0.9}. Per-term class: all (phi, rho);
shared class: one phi for all main terms, rho per term (the contextual GP's family: K_e = lambda_e k_z + sigma^2 I).

Estimators (no step count, no optimisation run and no ARC-GP output enters any of them)
  H (PRIMARY, plug-in of Het): with Lhat_e(T) = mean over held-out sources j of log q_T(b_je | b_-j,e) / d_e, the exact
      leave-one-source-out (LOSO) Student-t predictive (task covariance T, scale Jeffreys-integrated on the other
      sources; closed form from one inverse per node),
          H = sum_e eps_e max_T Lhat_e(T)  -  max_phi sum_e eps_e max_rho Lhat_e(T(phi, rho)),
      eps_e = mean share of a standardised source's variance in main term e. H >= 0; H = 0 on one-factor grids.
  H_cv: the same comparison with the per-term and shared choices made on the other held-out sources only and scored
      on j (removes the optimism of the in-sample max; can be negative).
  H_bayes: the index defined FIRST in this analysis (before the proposition was requested): LOSO log pseudo-Bayes
      factor of the per-term vs shared model with every posterior (over S, phi, rho, scale) on the other sources,
      variance-weighted per contrast dimension. Its null result was seen before H and H_cv were defined; reported.
  (heterogeneity.json also keeps the other variants computed in the first pass: support-tied, direction+share tied,
   unweighted joint, all ANOVA terms.)
Levels: table = LOSO over all non-constant tasks (campaign-bootstrap CI over held-out tasks, 4000). Target, source-only
= the same on the target's own source set with held-out sources weighted by context similarity to the target (mean
over named kernels of G_b(j, t)). Target, ORACLE (mechanism check, not a predictor; uses the target's grid outcomes,
never its steps) = the target's H_cv row in the table-level computation.

Gains: per-task steps of v3 minus contextual GP / RGPE / MTGP (frozen files dev_v3.json, holdout.json,
contextual.json, mech_role/transfer_bo.json); d < 0 = v3 better. Prediction: corr(H, d) < 0.
Statistics: n = 8 tables: Spearman / Pearson with exact permutation p (8! orderings), inverse-variance WLS of d on H,
joint within-table campaign-bootstrap CIs (conditional on the 8 tables). Target level: pooled OLS with table fixed
effects, stratified bootstrap, within-table permutation p.

Synthetic worlds (scripts/arcgp/synthetic.py, regenerated from their seeds): Het is computed exactly from the
planted per-term covariances K*_e + r_e I (target-conditional and LOSO over the sources), with true variance-share
weights, on the class above restricted to the kernels identifiable on the sources. Tests: H vs Het (estimation);
Het vs the stage-1 zero-shot excess loss of the shared fit (part b); Het vs campaign gains (part c), when
synthetic_raw_campaign.json.gz exists.

Usage: .venv/bin/python -I scripts/arcgp/heterogeneity.py run --workers 8         (real tables + report)
       .venv/bin/python -I scripts/arcgp/heterogeneity.py synthetic --workers 3   (synthetic Het; re-run after part c)
       .venv/bin/python -I scripts/arcgp/heterogeneity.py report
Writes runs/results/arcgp/heterogeneity.json, heterogeneity.md, heterogeneity_scatter.png,
heterogeneity_synthetic.json.gz. CPU only, no LLM calls.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import gzip
import itertools
import json
import multiprocessing as mp
import sys
import time
import warnings
from pathlib import Path

import numpy as np
from scipy.special import gammaln, logsumexp

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "mech_role"))
sys.path.insert(0, str(ROOT / "scripts" / "arcgp"))

from chemharness import arcgp as A  # noqa: E402

OUT = ROOT / "runs" / "results" / "arcgp"
OUT_JSON, OUT_MD, OUT_PNG = OUT / "heterogeneity.json", OUT / "heterogeneity.md", OUT / "heterogeneity_scatter.png"
OUT_SYN = OUT / "heterogeneity_synthetic.json.gz"
TABLES = (("T1", "SUZUKI", "dev"), ("T2", "BH", "dev"), ("T3", "AMIDE", "dev"), ("T4", "DEOXYF", "dev"),
          ("T5", "ARYL", "dev"), ("H1", "H1", "holdout"), ("H2", "H2", "holdout"), ("H3", "H3", "holdout"))
STEP, PHI_MIN = 0.1, 0.1
RHOS = np.round(np.arange(1, 10) * 0.1, 10)          # transfer shares; rho = 0 (private) is handled separately
NR = len(RHOS)
LOG_P_RHO = -np.log(NR + 1.0)                         # uniform over {0, 0.1, ..., 0.9}
BAYES = ("route", "supp", "all", "joint", "allterms")  # first-pass (Bayesian) variants; 'route' = H_bayes
INDICES = ("plug", "cv", "bayes")                      # H (primary), H_cv, H_bayes
LABEL = {"plug": "H (plug-in, primary)", "cv": "H_cv (cross-validated choice)", "bayes": "H_bayes (first-defined)"}
NB = 4000
REFS = ("cgp", "rgpe", "mtgp")
REF_LABEL = {"cgp": "contextual GP", "rgpe": "RGPE", "mtgp": "MTGP"}
LOGPI = float(np.log(np.pi))


# ================================================================================================ data
def table_data(tb: str, kind: str) -> dict:
    if kind == "dev":
        import run_loco as R
        return R.table_data(tb)
    import run_holdout as HO
    return HO.table_data(tb)


def boot_idx(k: int, n: int) -> np.ndarray:
    """Campaign-bootstrap index sets for table k (shared by H and the gains: joint resampling)."""
    return np.random.default_rng([17, k]).integers(0, n, (NB, n))


# ================================================================================================ grid
def direction_grid(names: list):
    """Routing directions over the dictionary `names` (must contain '0' and 'I'): every support S of the lattice over
    the named kernels (S = () is pool) with phi on the simplex over {0} + S (named elements >= PHI_MIN, step STEP).
    Returns supports, dirs (n_dir, B) (weight on 'I' = 0), support index of each direction, log p(direction) (ARC-GP's
    size prior x uniform within support) and log p(support)."""
    named = [n for n in names if n not in ("0", "I")]
    K = len(named)
    n, m = int(round(1 / STEP)), int(round(PHI_MIN / STEP))
    sups, dirs, sod = [], [], []
    for k in range(K + 1):
        for S in itertools.combinations(named, k):
            si = len(sups)
            sups.append(S)
            rows = [(n,)] if k == 0 else [(c[0],) + tuple(x + m for x in c[1:]) for c in A._compositions(n - m * k, k + 1)]
            for r in rows:
                v = np.zeros(len(names))
                v[names.index("0")] = r[0] / n
                for b, x in zip(S, r[1:]):
                    v[names.index(b)] = x / n
                dirs.append(v)
                sod.append(si)
    sod = np.array(sod)
    size = np.array([len(S) for S in sups])
    lps = -np.log(K + 1.0) - np.log(np.array([(size == s).sum() for s in size], float))
    nphi = np.bincount(sod, minlength=len(sups))
    lpd = lps[sod] - np.log(nphi[sod])
    return sups, np.array(dirs), sod, lpd, lps


def node_matrices(G: np.ndarray, names: list, dirs: np.ndarray) -> np.ndarray:
    """Task covariances of every node: row 0 = private (I), then (direction, rho) direction-major. (1 + n_dir NR, n, n)"""
    iI = names.index("I")
    Pi = RHOS[None, :, None] * dirs[:, None, :]
    Pi[:, :, iI] += 1.0 - RHOS[None, :]
    T = np.einsum("nb,bij->nij", Pi.reshape(-1, len(names)), G)
    return np.concatenate([np.eye(G.shape[1])[None], T])


def _lml(logdet, Q, n_tasks: int, d: int):
    """Jeffreys-integrated log marginal likelihood of n_tasks x d contrasts with task covariance s^2 T (x) I_d."""
    nn = n_tasks * d
    return -(d / 2) * logdet - (nn / 2) * np.log(np.maximum(Q, 1e-300)) + gammaln(nn / 2) - (nn / 2) * LOGPI


def node_lml(G: np.ndarray, names: list, Ws: list, ds: list, chunk: int = 1024):
    """Per term: log marginal likelihood on all C tasks, LA (n_dir, 10), and with each task j left out, LJ (n_dir, 10,
    C). Column 0 = private (T = I, the same for every direction), columns 1..9 = rho in RHOS. Closed form from one
    inverse per node: logdet T_-j = logdet T + log (T^-1)_jj, Q_-j = Q - (T^-1 W T^-1)_jj / (T^-1)_jj."""
    _, dirs, _, _, _ = direction_grid(names)
    C = G.shape[1]
    iI = names.index("I")
    E = len(Ws)
    LA = [np.empty((len(dirs), NR + 1)) for _ in range(E)]
    LJ = [np.empty((len(dirs), NR + 1, C)) for _ in range(E)]
    for e, (W, d) in enumerate(zip(Ws, ds)):                  # private node
        Q = float(np.trace(W))
        LA[e][:, 0] = _lml(0.0, Q, C, d)
        LJ[e][:, 0, :] = _lml(0.0, Q - np.diag(W), C - 1, d)[None]
    for s in range(0, len(dirs), chunk):
        D = dirs[s:s + chunk]
        Pi = RHOS[None, :, None] * D[:, None, :]                  # (nd, 9, B)
        Pi[:, :, iI] += 1.0 - RHOS[None, :]
        Pi = Pi.reshape(-1, len(names))
        T = np.einsum("nb,bij->nij", Pi, G)
        Ti = np.linalg.inv(T)
        _, logdet = np.linalg.slogdet(T)
        dg = np.diagonal(Ti, axis1=1, axis2=2)
        for e, (W, d) in enumerate(zip(Ws, ds)):
            AW = Ti @ W
            Q = np.trace(AW, axis1=1, axis2=2)
            TWT = np.einsum("nik,nki->ni", AW, Ti)
            la = _lml(logdet, Q, C, d)
            lj = _lml(logdet[:, None] + np.log(dg), Q[:, None] - TWT / dg, C - 1, d)
            LA[e][s:s + len(D), 1:] = la.reshape(len(D), NR)
            LJ[e][s:s + len(D), 1:, :] = lj.reshape(len(D), NR, C)
    return LA, LJ


def node_logq(LA, LJ) -> list:
    """Per term the LOSO predictive log density log q_T(b_j | b_-j) of every node (rows: private, then (dir, rho)
    direction-major) for every held-out task (columns): (1 + n_dir NR, C). Predictive = ML(all) / ML(-j)."""
    out = []
    for la, lj in zip(LA, LJ):
        lq = la[:, :, None] - lj
        out.append(np.vstack([lq[0, 0][None], lq[:, 1:, :].reshape(-1, lq.shape[2])]))
    return out


# ================================================================================================ plug-in and cv
def _shared_best(S: list, eps, n_dir: int):
    """S[e]: (n_nodes, K) per-term scores (higher = better). Per direction, each term takes its best rho (or private);
    returns the shared value (K,), the arg direction (K,) and per term the chosen node for each direction."""
    K = S[0].shape[1]
    tot = np.zeros((n_dir, K))
    nodes = []
    for e, Se in enumerate(S):
        R = Se[1:].reshape(n_dir, NR, K)
        k = R.argmax(1)
        v = R.max(1)
        usep = Se[0][None] >= v
        tot += eps[e] * np.where(usep, Se[0][None], v)
        nodes.append(np.where(usep, 0, 1 + np.arange(n_dir)[:, None] * NR + k))
    a = tot.argmax(0)
    return tot.max(0), a, nodes


def plug(logq: list, eps, ds, n_dir: int, Wt: np.ndarray) -> np.ndarray:
    """Plug-in H for each column of Wt (C, K) (held-out task weights, columns summing to 1)."""
    S = [lq @ Wt / d for lq, d in zip(logq, ds)]
    free = sum(e * s.max(0) for e, s in zip(eps, S))
    shared, _, _ = _shared_best(S, eps, n_dir)
    return free - shared


def plug_boot(logq, eps, ds, n_dir, idx: np.ndarray, chunk: int = 250) -> np.ndarray:
    C = logq[0].shape[1]
    out = []
    for s in range(0, len(idx), chunk):
        I = idx[s:s + chunk]
        Wt = np.stack([np.bincount(r, minlength=C) for r in I], 1) / C
        out.append(plug(logq, eps, ds, n_dir, Wt))
    return np.concatenate(out)


def cv_rows(logq: list, eps, ds, n_dir: int) -> np.ndarray:
    """Per held-out task j: per-term and shared choices made on the other held-out tasks, scored on j."""
    C = logq[0].shape[1]
    tot = [lq.sum(1) for lq in logq]
    Wt = (np.ones((C, C)) - np.eye(C)) / (C - 1)              # column j = leave j out
    S = [lq @ Wt / d for lq, d in zip(logq, ds)]
    free_sel = [s.argmax(0) for s in S]
    _, a, nodes = _shared_best(S, eps, n_dir)
    j = np.arange(C)
    return sum(e * (lq[fs, j] - lq[nd[a, j], j]) / d
               for e, lq, fs, nd, d in zip(eps, logq, free_sel, nodes, ds))


# ================================================================================================ Bayesian variants
def _shared_per_term(lp, MA, MJ):
    """Per-term LOSO predictive under one hypothesis h shared by all terms (posterior over h on the other tasks)."""
    SJ = sum(MJ)
    den = logsumexp(lp[:, None] + SJ, axis=0)
    per = np.stack([logsumexp(lp[:, None] + SJ - MJ[e] + MA[e][:, None], axis=0) - den for e in range(len(MA))])
    joint = logsumexp(lp + sum(MA)) - den
    return per, joint


def _free_per_term(lp, MA, MJ):
    return np.stack([logsumexp(lp + MA[e]) - logsumexp(lp[:, None] + MJ[e], axis=0) for e in range(len(MA))])


def bayes_scores(names: list, LA, LJ, main: list) -> dict:
    """First-pass Bayesian LOSO variants (per-term vs shared posterior predictive)."""
    sups, dirs, sod, lpd, lps = direction_grid(names)
    E = len(LA)
    MA = [logsumexp(LOG_P_RHO + LA[e], axis=1) for e in range(E)]
    MJ = [logsumexp(LOG_P_RHO + LJ[e], axis=1) for e in range(E)]
    bounds = np.r_[np.flatnonzero(np.diff(np.r_[-1, sod])), len(sod)]
    lin = -np.log(np.bincount(sod))[sod]
    SA = [np.array([logsumexp(lin[a:b] + MA[e][a:b]) for a, b in zip(bounds[:-1], bounds[1:])]) for e in range(E)]
    SJ = [np.stack([logsumexp(lin[a:b, None] + MJ[e][a:b], axis=0) for a, b in zip(bounds[:-1], bounds[1:])])
          for e in range(E)]
    lpn = np.r_[LOG_P_RHO, (lpd[:, None] + LOG_P_RHO + np.zeros(NR)).ravel()]
    NA = [np.r_[LA[e][0, 0], LA[e][:, 1:].ravel()] for e in range(E)]
    NJ = [np.vstack([LJ[e][0, 0][None], LJ[e][:, 1:, :].reshape(-1, LJ[e].shape[2])]) for e in range(E)]

    def pick(X, idx):
        return [X[i] for i in idx]

    out = {}
    for label, terms in (("main", main), ("allterms", list(range(E)))):
        free = _free_per_term(lpd, pick(MA, terms), pick(MJ, terms))
        sr, srj = _shared_per_term(lpd, pick(MA, terms), pick(MJ, terms))
        out[label] = {"free": free, "route": sr, "route_joint": srj}
        if label == "main":
            out[label]["supp"] = _shared_per_term(lps, pick(SA, terms), pick(SJ, terms))[0]
            out[label]["all"] = _shared_per_term(lpn, pick(NA, terms), pick(NJ, terms))[0]
    post = []
    for e in main:
        lsp = lps + SA[e]
        ps = np.exp(lsp - logsumexp(lsp))
        k = int(np.argmax(lpd + MA[e]))
        post.append({"support_post": {("+".join(x[2:] if x.startswith("a:") else x for x in S) or "pool"):
                                      round(float(p), 3) for S, p in zip(sups, ps) if p >= 0.01},
                     "map_direction": {nm: round(float(w), 2) for nm, w in zip(names, dirs[k]) if w > 0}})
    ks = int(np.argmax(lpd + sum(MA[e] for e in main)))
    out["interp"] = {"free": post, "shared_map_direction": {nm: round(float(w), 2) for nm, w in zip(names, dirs[ks])
                                                            if w > 0}}
    return out


def bayes_rows(sc: dict, eps, ds, main: list) -> dict:
    m, a = sc["main"], sc["allterms"]
    wm = (eps[main] / ds[main])[:, None]
    wa = (eps / ds)[:, None]
    return {"route": (wm * (m["free"] - m["route"])).sum(0), "supp": (wm * (m["free"] - m["supp"])).sum(0),
            "all": (wm * (m["free"] - m["all"])).sum(0), "joint": m["free"].sum(0) - m["route_joint"],
            "allterms": (wa * (a["free"] - a["route"])).sum(0)}


# ================================================================================================ one task set
def source_set_scores(Ys: np.ndarray, basis: A.AnovaBasis, G: np.ndarray, names: list, w: np.ndarray | None = None,
                      boot: np.ndarray | None = None, bayes: bool = True) -> dict:
    """Every index on one set of C standardised tasks (Ys) with kernels G (B, C, C). w: held-out task weights for the
    plug-in (None = uniform). boot: bootstrap index sets for the plug-in."""
    C = len(Ys)
    main = [e for e, t in enumerate(basis.terms) if t.kind == "main"]
    Ws = [basis.project(Ys, t) @ basis.project(Ys, t).T for t in basis.terms]
    ds = np.array([t.d for t in basis.terms], float)
    eps = np.array([np.trace(W) / (C * basis.N) for W in Ws])
    out = {"eps": eps.tolist(), "d": ds.tolist(), "main": main}
    if len(main) == 1:                                   # FREE == SHARED on one main term: every index is exactly 0
        out.update({"plug": 0.0, "plug_unw": 0.0, "cv_rows": [0.0] * C, "plug_boot": None,
                    "bayes_rows": {v: [0.0] * C for v in BAYES}, "n_dir": 0})
        return out
    _, dirs, _, _, _ = direction_grid(names)
    n_dir = len(dirs)
    which = main if not bayes else list(range(len(basis.terms)))
    LA, LJ = node_lml(G, names, [Ws[e] for e in which], [int(ds[e]) for e in which])
    pos = [which.index(e) for e in main]
    lq = node_logq([LA[i] for i in pos], [LJ[i] for i in pos])
    em, dm = eps[main], ds[main]
    u = np.ones((C, 1)) / C
    out["plug_unw"] = float(plug(lq, em, dm, n_dir, u)[0])
    out["plug"] = out["plug_unw"] if w is None else float(plug(lq, em, dm, n_dir, (w / w.sum())[:, None])[0])
    out["plug_boot"] = None if boot is None else plug_boot(lq, em, dm, n_dir, boot).tolist()
    out["cv_rows"] = cv_rows(lq, em, dm, n_dir).tolist()
    out["n_dir"] = n_dir
    if bayes:
        sc = bayes_scores(names, LA, LJ, main)
        out["bayes_rows"] = {k: v.tolist() for k, v in bayes_rows(sc, eps, ds, main).items()}
        out["bayes_per_term"] = (sc["main"]["free"] - sc["main"]["route"]).tolist()
        out["interp"] = sc["interp"]
    return out


def set_job(args):
    """('table', k, None) = all non-constant tasks of table k; ('target', k, ti) = target ti's source set."""
    level, k, ti = args
    warnings.simplefilter("ignore", RuntimeWarning)
    t0 = time.time()
    short, tb, kind = TABLES[k]
    d = table_data(tb, kind)
    basis, names = d["basis"], d["names"]
    ok = [i for i in range(len(names)) if not d["const"][i]]
    tasks = ok if level == "table" else [i for i in ok if i != ti]
    C = len(tasks)
    Ys, _, keep = A.prepare_sources(d["Y"][tasks], basis)
    assert keep.all()
    res = {"level": level, "table": short, "target": None if ti is None else names[ti],
           "held": [names[i] for i in tasks], "terms": [t.name for t in basis.terms]}
    if level == "table":
        Dset = d["D"].restrict(tasks)
        sc = source_set_scores(Ys, basis, Dset.G, Dset.names, boot=boot_idx(k, C))
    else:
        Dset = d["D"].restrict(tasks, ti)
        named = [b for b, nm in enumerate(Dset.names) if nm not in ("0", "I")]
        w = Dset.G[named][:, :C, C].mean(0) if named else np.zeros(C)
        w = w if w.sum() > 0 else np.ones(C)
        sc = source_set_scores(Ys, basis, Dset.G[:, :C, :C], Dset.names, w=w)
        res["ctx_w"] = w.tolist()
        res["H_t"] = {"plug": sc["plug"], "plug_unw": sc["plug_unw"],
                      "cv": float(np.dot(w, sc["cv_rows"]) / w.sum()),
                      "bayes": float(np.dot(w, sc["bayes_rows"]["route"]) / w.sum()),
                      "bayes_unw": float(np.mean(sc["bayes_rows"]["route"]))}
        for key in ("plug_boot", "interp"):
            sc.pop(key, None)
    res["kernels"] = Dset.names
    res.update(sc)
    res["sec"] = round(time.time() - t0, 2)
    return res


# ================================================================================================ exact Het (synthetic)
def het_exact(Sig: list, G: np.ndarray, names: list, wts: np.ndarray, target: int | None = None,
              tie_share: bool = False) -> float:
    """Het of the proposition for known per-term covariances Sig[e] (n x n) on the class above (kernels G (B, n, n)).
    target None: risk = mean over all n tasks of the scale-profiled conditional KL D_j = 1/2 log(1 + delta_j / v*_j);
    target = t: D_t only. Het = min_phi sum_e w_e min_rho R_e - sum_e w_e min_T R_e. tie_share (EXPLORATORY, added
    after the campaign results were seen): the shared class also ties rho (one node for every term, as in the
    synthetic 'shared' arm): min_T sum_e w_e R_e(T) - sum_e w_e min_T R_e."""
    _, dirs, _, _, _ = direction_grid(names)
    T = node_matrices(G, names, dirs)
    Lam = np.linalg.inv(T)
    R = []
    for S in Sig:
        Ls = np.linalg.inv(S)
        if target is None:
            M = Lam / np.diagonal(Lam, axis1=1, axis2=2)[:, :, None] - (Ls / np.diag(Ls)[:, None])[None]
            dlt = np.einsum("nij,jk,nik->ni", M, S, M)
            R.append((0.5 * np.log1p(dlt * np.diag(Ls)[None])).mean(1))
        else:
            m = Lam[:, target, :] / Lam[:, target, target][:, None] - (Ls[target] / Ls[target, target])[None]
            dlt = np.einsum("ni,ij,nj->n", m, S, m)
            R.append(0.5 * np.log1p(dlt * Ls[target, target]))
    floor = sum(w * r.min() for w, r in zip(wts, R))
    if tie_share:
        return float(sum(w * r for w, r in zip(wts, R)).min() - floor)
    best_shared, _, _ = _shared_best([-r[:, None] for r in R], wts, len(dirs))   # = -min_phi sum_e w_e min_rho R_e
    return float(-best_shared[0] - floor)


def synth_job(args):
    """One synthetic world (part 'stage1' seeds [11, ...] or 'campaign' seeds [22, ...]): exact Het (LOSO over the
    sources, and target-conditional) and the plug-in H / H_cv from the sources' standardised responses."""
    part, kind, C, L, noise, rep = args
    warnings.simplefilter("ignore")
    import synthetic as SY
    seed = [11 if part == "stage1" else 22, list(SY.WORLDS).index(kind), C, L, int(noise * 100), rep]
    w = SY.make_world(kind, C, L, noise, int(np.random.SeedSequence(seed).generate_state(1)[0]))
    B = w["basis"]
    N = B.N
    src, t = list(range(C)), C
    Dt = w["D"].restrict(src, t)
    main = [tt for tt in B.terms if tt.kind == "main"]
    wts = np.array([(SY.SHARE[tt.name] + noise ** 2 * tt.d / N) / (1 + noise ** 2 * (N - 1) / N) for tt in main])
    Sig_all = [w["K"][tt.name] + w["r"][tt.name] * np.eye(C + 1) for tt in main]
    rec = {"part": part, "kind": kind, "C": C, "L": L, "noise": noise, "rep": rep, "kernels": Dt.names}
    rec["het_tgt"] = het_exact(Sig_all, Dt.G, Dt.names, wts, target=C)
    rec["het_tie_tgt"] = het_exact(Sig_all, Dt.G, Dt.names, wts, target=C, tie_share=True)
    rec["het_src"] = het_exact([S[:C, :C] for S in Sig_all], Dt.G[:, :C, :C], Dt.names, wts) if C >= 2 else 0.0
    Ys, _, keep = A.prepare_sources(w["Y"][src], B)
    if C >= 3 and keep.all():
        sc = source_set_scores(Ys, B, Dt.G[:, :C, :C], Dt.names, bayes=False)
        rec["H"] = sc["plug"]
        rec["H_cv"] = float(np.mean(sc["cv_rows"]))
    else:
        rec["H"] = rec["H_cv"] = None
    return rec


# ================================================================================================ self-check
def selfcheck(seed: int = 0) -> dict:
    """(1) closed-form leave-one-out marginal likelihood = direct computation on the reduced set; (2) every index is 0
    with one main term; (3) planted different routing gives H > 0 and larger than shared routing; (4) exact Het is 0
    when both terms share one planted covariance and > 0 when they route through different attributes; (5) the
    profiled conditional KL formula matches a Monte-Carlo log-score deficit."""
    rng = np.random.default_rng(seed)
    attrs = {"a": [0, 0, 1, 1, 2, 2, 0, 1, 2, 0], "b": [0, 1, 0, 1, 0, 1, 1, 0, 1, 0]}
    D = A.build_dictionary(attrs)
    C = len(attrs["a"])
    W0 = rng.normal(size=(C, 4))
    W0 = W0 @ W0.T
    LA, LJ = node_lml(D.G, D.names, [W0], [4])
    _, dirs, _, _, _ = direction_grid(D.names)
    k, r, j = 7, 4, 3
    pi = RHOS[r - 1] * dirs[k]
    pi[D.names.index("I")] += 1 - RHOS[r - 1]
    T = np.einsum("b,bij->ij", pi, D.G)
    keep = [i for i in range(C) if i != j]
    Tm = T[np.ix_(keep, keep)]
    direct = _lml(np.linalg.slogdet(Tm)[1], np.trace(np.linalg.solve(Tm, W0[np.ix_(keep, keep)])), C - 1, 4)
    ok1 = bool(np.isclose(direct, LJ[0][k, r, j]))
    B1 = A.AnovaBasis((5,), ["f"])
    Y1 = rng.normal(size=(C, 5))
    s1 = source_set_scores(A.prepare_sources(Y1, B1)[0], B1, D.G, D.names)
    ok2 = bool(s1["plug"] == 0 and np.allclose(s1["cv_rows"], 0))

    def planted(route1, route2, seed2):
        g = np.random.default_rng(seed2)
        B = A.AnovaBasis((6, 6), ["f1", "f2"])
        n = 24
        at = {"a": list(np.arange(n) % 4), "b": list((np.arange(n) // 4) % 6)}
        Dp = A.build_dictionary(at)
        Y = np.zeros((n, B.N))
        Ks = []
        for f, rt in ((0, route1), (1, route2)):
            K = 0.1 * np.ones((n, n)) + 0.8 * Dp[f"a:{rt}"] + 0.1 * np.eye(n)
            Ks.append(K)
            Z = np.linalg.cholesky(K) @ g.normal(size=(n, B.shape[f]))
            Y += Z[:, B.codes[:, f]]
        Y += 0.3 * g.normal(size=Y.shape)
        sc = source_set_scores(A.prepare_sources(Y, B)[0], B, Dp.G, Dp.names, bayes=False)
        het = het_exact(Ks, Dp.G, Dp.names, np.array([0.5, 0.5]))
        return sc["plug"], float(np.mean(sc["cv_rows"])), het

    diff = [planted("a", "b", 100 + i) for i in range(3)]
    same = [planted("a", "a", 200 + i) for i in range(3)]
    ok3 = bool(min(x[0] for x in diff) > max(x[0] for x in same))
    ok4 = bool(all(abs(x[2]) < 1e-9 for x in same) and all(x[2] > 0.01 for x in diff))
    # (5) Monte Carlo: E[log p*(b_j|b_-j) - log q(b_j|b_-j)] at the best scale = 1/2 log(1 + delta / v*)
    S = 0.2 + 0.6 * D["a:a"] + 0.2 * np.eye(C)
    Tq = 0.2 + 0.6 * D["a:b"] + 0.2 * np.eye(C)
    Ls, Lq = np.linalg.inv(S), np.linalg.inv(Tq)
    jj = 2
    a = Lq[jj] / Lq[jj, jj] - Ls[jj] / Ls[jj, jj]
    dlt, vs = float(a @ S @ a), 1.0 / Ls[jj, jj]
    X = np.linalg.cholesky(S) @ rng.normal(size=(C, 200000))
    ms, mq = -(Ls[jj] @ X - Ls[jj, jj] * X[jj]) / Ls[jj, jj], -(Lq[jj] @ X - Lq[jj, jj] * X[jj]) / Lq[jj, jj]
    vq = vs + dlt
    lp_s = -0.5 * (np.log(2 * np.pi * vs) + (X[jj] - ms) ** 2 / vs)
    lp_q = -0.5 * (np.log(2 * np.pi * vq) + (X[jj] - mq) ** 2 / vq)
    ok5 = bool(abs((lp_s - lp_q).mean() - 0.5 * np.log1p(dlt / vs)) < 0.01)
    return {"loo_identity": ok1, "one_term_zero": ok2, "planted_different_(H,H_cv,Het)": diff,
            "planted_same_(H,H_cv,Het)": same, "plug_ordering": ok3, "het_exact_zero_iff_shared": ok4,
            "kl_formula_monte_carlo": ok5, "pass": ok1 and ok2 and ok3 and ok4 and ok5}


# ================================================================================================ compute
def compute(workers: int) -> dict:
    jobs = []
    for k, (_, tb, kind) in enumerate(TABLES):
        d = table_data(tb, kind)
        jobs.append(("table", k, None))
        jobs += [("target", k, ti) for ti in range(len(d["names"]))]
    t0 = time.time()
    with mp.get_context("fork").Pool(workers) as pool:
        res = pool.map(set_job, jobs, chunksize=1)
    out = {"tables": {}}
    for short, tb, kind in TABLES:
        out["tables"][short] = {"name": tb, "kind": kind,
                                "table": next(r for r in res if r["level"] == "table" and r["table"] == short),
                                "targets": [r for r in res if r["level"] == "target" and r["table"] == short]}
    out["sec"] = round(time.time() - t0, 1)
    return out


SYN_STAGE1 = dict(C=(6, 12, 24), L=(4, 8, 16), noise=(0.1, 0.5), reps=10)


def compute_synthetic(workers: int) -> list:
    import synthetic as SY
    jobs = [("stage1", k, C, L, nz, r) for k in SY.WORLDS for C in SYN_STAGE1["C"] for L in SYN_STAGE1["L"]
            for nz in SYN_STAGE1["noise"] for r in range(SYN_STAGE1["reps"])]
    camp = OUT / "synthetic_raw_campaign.json.gz"
    if camp.exists():
        rows = json.loads(gzip.decompress(camp.read_bytes()))
        jobs += [("campaign", r["kind"], r["C"], r["L"], r["noise"], r["rep"]) for r in rows]
    with mp.get_context("fork").Pool(workers) as pool:
        return pool.map(synth_job, jobs, chunksize=4)


# ================================================================================================ gains
def gains(tb: str, kind: str) -> dict:
    """ref -> {task: steps(v3) - steps(ref)} from the frozen result files (d < 0: v3 needs fewer steps)."""
    cj = json.loads((OUT / "contextual.json").read_text())
    if kind == "dev":
        dv = json.loads((OUT / "dev_v3.json").read_text())
        v3 = {r["target"]: r["res"]["v3"]["steps"] for r in dv["raw"][tb]["arc"]}
        tbo = json.loads((ROOT / "runs" / "results" / "mech_role" / "transfer_bo.json").read_text())["tables"][tb]
        ref = {a: {r["target"]: r["res"][a]["steps"] for r in tbo["rows"]} for a in ("rgpe", "mtgp")}
        ref["cgp"] = {r["target"]: r["steps"] for r in cj["dev"]["rows"][tb]}
    else:
        rows = json.loads((OUT / "holdout.json").read_text())["tables"][tb]["rows"]
        v3 = {r["target"]: r["res"]["v3"]["steps"] for r in rows}
        ref = {a: {r["target"]: r["res"][a]["steps"] for r in rows} for a in ("rgpe", "mtgp")}
        ref["cgp"] = {r["target"]: r["steps"] for r in cj["holdout"]["rows"][tb]}
    return {a: {t: v3[t] - ref[a][t] for t in v3} for a in REFS}


# ================================================================================================ statistics
def _rank(x):
    from scipy.stats import rankdata
    return rankdata(x)


def _pearson(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    xc, yc = x - x.mean(), y - y.mean()
    den = np.sqrt((xc ** 2).sum() * (yc ** 2).sum())
    return float((xc * yc).sum() / den) if den > 0 else float("nan")


def _spearman(x, y):
    return _pearson(_rank(x), _rank(y))


def _wls_line(x, y, w):
    x, y, w = (np.asarray(v, float) for v in (x, y, w))
    xm, ym = (w * x).sum() / w.sum(), (w * y).sum() / w.sum()
    sxx = (w * (x - xm) ** 2).sum()
    b = float((w * (x - xm) * (y - ym)).sum() / sxx) if sxx > 0 else float("nan")
    return float(ym - b * xm), b


def _wls(x, y, w):
    return _wls_line(x, y, w)[1]


def perm_p(stat, x, y, w=None) -> float:
    """Exact two-sided permutation p over all orderings of x (n <= 9)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    obs = stat(x, y) if w is None else stat(x, y, w)
    if not np.isfinite(obs):
        return float("nan")
    vals = np.array([stat(x[list(p)], y) if w is None else stat(x[list(p)], y, w)
                     for p in itertools.permutations(range(len(x)))])
    return float(np.mean(np.abs(vals) >= abs(obs) - 1e-12))


def _ci(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] if len(v) else [float("nan")] * 2


def table_series(raw: dict, G: dict, index: str, ref: str, keep: list) -> dict:
    """Per table: point H, bootstrap draws of H and of the mean gain under the same resampled tasks."""
    H, D, Hb, Db = [], [], [], []
    for s in keep:
        k = [x[0] for x in TABLES].index(s)
        tab = raw["tables"][s]["table"]
        held = tab["held"]
        g = np.array([G[s][ref][t] for t in held])
        idx = boot_idx(k, len(held))
        if index == "plug":
            h0 = tab["plug"]
            hb = np.zeros(NB) if tab["plug_boot"] is None else np.array(tab["plug_boot"])
        else:
            rows = np.array(tab["cv_rows"] if index == "cv" else tab["bayes_rows"][index if index in BAYES else "route"])
            h0, hb = float(rows.mean()), rows[idx].mean(1)
        extra = [t for t in G[s][ref] if t not in held]          # constant tasks: targets, never held out (T5 only)
        ge = np.array([G[s][ref][t] for t in extra])
        D.append(float(np.r_[g, ge].mean()))
        Db.append((g[idx].sum(1) + ge.sum()) / (len(g) + len(ge)))
        H.append(h0)
        Hb.append(hb)
    return {"H": np.array(H), "d": np.array(D), "Hb": np.stack(Hb, 1), "Db": np.stack(Db, 1)}


def table_level(raw: dict, G: dict, index: str, ref: str, keep=None) -> dict:
    keep = keep or [s for s, _, _ in TABLES]
    t = table_series(raw, G, index, ref, keep)
    H, D, Hb, Db = t["H"], t["d"], t["Hb"], t["Db"]
    SE = Db.std(0)
    w = 1.0 / np.maximum(SE, 1e-6) ** 2
    a, b = _wls_line(H, D, w)
    return {"tables": keep, "H": H.tolist(), "H_ci": [_ci(Hb[:, k]) for k in range(len(keep))], "d": D.tolist(),
            "d_ci": [_ci(Db[:, k]) for k in range(len(keep))], "d_se": SE.tolist(),
            "spearman": _spearman(H, D), "spearman_perm_p": perm_p(_spearman, H, D),
            "spearman_boot_ci": _ci([_spearman(Hb[i], Db[i]) for i in range(NB)]),
            "pearson": _pearson(H, D), "pearson_perm_p": perm_p(_pearson, H, D),
            "pearson_boot_ci": _ci([_pearson(Hb[i], Db[i]) for i in range(NB)]),
            "wls_intercept": a, "wls_slope": b, "wls_perm_p": perm_p(_wls, H, D, w),
            "wls_boot_ci": _ci([_wls(Hb[i], Db[i], w) for i in range(NB)]), "n": len(keep)}


def fe_test(X: list, Y: list, rng, nperm: int = 10000, nboot: int = NB) -> dict:
    """Pooled association with group fixed effects: within-group demeaned OLS slope and Spearman; stratified
    bootstrap CIs; within-group permutation p."""
    def stat(Xl, Yl):
        xt = np.concatenate([x - x.mean() for x in Xl])
        yt = np.concatenate([y - y.mean() for y in Yl])
        sxx = (xt ** 2).sum()
        b = float((xt * yt).sum() / sxx) if sxx > 0 else float("nan")
        return b, (_spearman(xt, yt) if xt.std() > 0 and yt.std() > 0 else float("nan"))

    b, rho = stat(X, Y)
    bb, rb = [], []
    for _ in range(nboot):
        I = [rng.integers(0, len(x), len(x)) for x in X]
        s_ = stat([x[i] for x, i in zip(X, I)], [y[i] for y, i in zip(Y, I)])
        bb.append(s_[0])
        rb.append(s_[1])
    pb, pr = [], []
    for _ in range(nperm):
        s_ = stat([rng.permutation(x) for x in X], Y)
        pb.append(s_[0])
        pr.append(s_[1])
    pb, pr = np.array(pb), np.array(pr)
    return {"slope": b, "slope_boot_ci": _ci(bb),
            "slope_perm_p": float(np.nanmean(np.abs(pb) >= abs(b) - 1e-15)) if np.isfinite(b) else None,
            "spearman_within": rho, "spearman_within_boot_ci": _ci(rb),
            "spearman_within_perm_p": float(np.nanmean(np.abs(pr) >= abs(rho) - 1e-15)) if np.isfinite(rho) else None,
            "n": int(sum(len(x) for x in X)), "n_with_variation": int(sum(len(x) for x in X if x.std() > 0))}


def target_level(raw: dict, G: dict, ref: str, xkey: str, rng) -> dict:
    """xkey: 'src:plug' / 'src:cv' / 'src:bayes' (source-only H_t on the target's source set, context-weighted),
    'src:plug_unw' (unweighted), 'own:cv' / 'own:bayes' (ORACLE: the target's own row of the table-level
    computation)."""
    kind, idx = xkey.split(":")
    X, Y = [], []
    for s, _, _ in TABLES:
        tab = raw["tables"][s]
        names = list(G[s][ref].keys())
        if kind == "own":
            rows = tab["table"]["cv_rows"] if idx == "cv" else tab["table"]["bayes_rows"]["route"]
            x = dict(zip(tab["table"]["held"], rows))
        else:
            x = {r["target"]: r["H_t"][idx] for r in tab["targets"]}
        xs = np.array([x.get(t, np.nan) for t in names], float)
        ys = np.array([G[s][ref][t] for t in names], float)
        ok = np.isfinite(xs)
        X.append(xs[ok])
        Y.append(ys[ok])
    return {"x": xkey, "ref": ref, **fe_test(X, Y, rng)}


def analyse(raw: dict) -> dict:
    G = {s: gains(tb, kind) for s, tb, kind in TABLES}
    out = {"table_level": {}, "target_level": {}, "sensitivity": {}}
    for index in INDICES + tuple(v for v in BAYES if v != "route"):
        out["table_level"][index] = {ref: table_level(raw, G, index, ref) for ref in REFS}
    multi = [s for s, _, _ in TABLES if raw["tables"][s]["table"]["n_dir"] > 0]
    no_t1 = [s for s, _, _ in TABLES if s != "T1"]
    for label, keep in (("multi_factor_only", multi), ("without_T1", no_t1)):
        out["sensitivity"][label] = {ref: table_level(raw, G, "plug", ref, keep) for ref in REFS}
    for i, xkey in enumerate(("src:plug", "src:plug_unw", "src:cv", "src:bayes", "own:cv", "own:bayes")):
        out["target_level"][xkey] = {ref: target_level(raw, G, ref, xkey, np.random.default_rng([9, i, j]))
                                     for j, ref in enumerate(REFS)}
    out["agreement"] = {s: {"H_all_tasks": raw["tables"][s]["table"]["plug"],
                            "mean_target_source_set": float(np.mean([r["H_t"]["plug_unw"]
                                                                     for r in raw["tables"][s]["targets"]]))}
                        for s, _, _ in TABLES}
    out["gains_per_target"] = G
    return out


def analyse_synthetic(rows: list) -> dict:
    """Estimation (H vs exact Het) and prediction (exact Het / H vs zero-shot excess loss and campaign gains)."""
    import synthetic as SY
    out = {}
    key = lambda r: (r["kind"], r["C"], r["L"], r["noise"], r["rep"])  # noqa: E731
    st1 = [r for r in rows if r["part"] == "stage1"]
    raw1 = {key(r): r for r in json.loads(gzip.decompress((OUT / "synthetic_raw_stage1.json.gz").read_bytes()))}
    ok = [r for r in st1 if r["H"] is not None]
    out["n_stage1"] = len(st1)
    out["estimation"] = {"spearman_H_het_src": _spearman([r["H"] for r in ok], [r["het_src"] for r in ok]),
                         "spearman_Hcv_het_src": _spearman([r["H_cv"] for r in ok], [r["het_src"] for r in ok]),
                         "spearman_H_het_tgt": _spearman([r["H"] for r in ok], [r["het_tgt"] for r in ok]),
                         "spearman_het_src_het_tgt": _spearman([r["het_src"] for r in ok], [r["het_tgt"] for r in ok]),
                         "n": len(ok)}
    by_kind = {}
    for kd in SY.WORLDS:
        rr = [r for r in ok if r["kind"] == kd]
        by_kind[kd] = {"het_tgt_mean": float(np.mean([r["het_tgt"] for r in rr])),
                       "het_src_mean": float(np.mean([r["het_src"] for r in rr])),
                       "H_mean": float(np.mean([r["H"] for r in rr])),
                       "H_cv_mean": float(np.mean([r["H_cv"] for r in rr])), "n": len(rr)}
    out["by_kind"] = by_kind
    # zero-shot (part b): variance-weighted excess loss of the shared fit over ARC's per-term fit, main terms
    xs, ys, grp = [], [], []
    for r in st1:
        z = raw1[key(r)]["zero_shot_loss"]
        wl = {"f0": SY.SHARE["f0"], "f1": SY.SHARE["f1"]}
        exc = sum(wl[t] * (z["shared"][t] - z["arc"][t]) for t in wl) / sum(wl.values())
        xs.append(r["het_tgt"])
        ys.append(exc)
        grp.append((r["kind"], r["C"], r["L"], r["noise"]))
    out["zero_shot"] = _strat(xs, ys, grp, np.random.default_rng(5))
    camp = [r for r in rows if r["part"] == "campaign"]
    out["n_campaign"] = len(camp)
    if camp:
        rawc = {key(r): r for r in json.loads(gzip.decompress((OUT / "synthetic_raw_campaign.json.gz").read_bytes()))}
        out["campaign"] = {}
        for ref in ("contextual_gp", "rgpe", "mtgp", "shared"):
            for xk in ("het_tgt", "H"):
                for sub, cond in (("all", lambda r: True), ("L>=4", lambda r: r["L"] >= 4)):
                    rr = [r for r in camp if r[xk] is not None and cond(r)]
                    xs = [r[xk] for r in rr]
                    ys = [rawc[key(r)]["steps"]["v3"] - rawc[key(r)]["steps"][ref] for r in rr]
                    grp = [(r["kind"], r["C"], r["L"], r["noise"]) for r in rr]
                    out["campaign"][f"v3-{ref}|{xk}|{sub}"] = _strat(xs, ys, grp, np.random.default_rng(6))
        for ref in ("contextual_gp", "shared", "rgpe", "mtgp"):        # EXPLORATORY: share tied as well
            rr = [r for r in camp if r["L"] >= 4]
            out["campaign"][f"v3-{ref}|het_tie_tgt (exploratory)|L>=4"] = _strat(
                [r["het_tie_tgt"] for r in rr], [rawc[key(r)]["steps"]["v3"] - rawc[key(r)]["steps"][ref] for r in rr],
                [(r["kind"], r["C"], r["L"], r["noise"]) for r in rr], np.random.default_rng(8))
        rr = [r for r in camp if r["L"] >= 4]
        out["campaign"]["shared-oracle|het_tgt|L>=4"] = _strat(
            [r["het_tgt"] for r in rr], [rawc[key(r)]["steps"]["shared"] - rawc[key(r)]["steps"]["oracle"] for r in rr],
            [(r["kind"], r["C"], r["L"], r["noise"]) for r in rr], np.random.default_rng(7))
        means = {}
        for r in camp:
            g = (r["kind"], r["C"], r["L"], r["noise"])
            m = means.setdefault(g, {"het": [], "d_cgp": []})
            m["het"].append(r["het_tgt"])
            m["d_cgp"].append(rawc[key(r)]["steps"]["v3"] - rawc[key(r)]["steps"]["contextual_gp"])
        out["campaign_by_kind"] = {}
        for kd in SY.WORLDS:
            rr = [r for r in camp if r["kind"] == kd and r["L"] >= 4]
            out["campaign_by_kind"][kd] = {
                "het_tgt_mean": float(np.mean([r["het_tgt"] for r in rr])),
                "het_tie_tgt_mean": float(np.mean([r["het_tie_tgt"] for r in rr])),
                **{f"v3-{ref}": float(np.mean([rawc[key(r)]["steps"]["v3"] - rawc[key(r)]["steps"][ref] for r in rr]))
                   for ref in ("contextual_gp", "rgpe", "mtgp", "shared")}, "n": len(rr)}
    return out


def _strat(xs, ys, grp, rng) -> dict:
    """Overall Spearman with bootstrap CI, plus within-stratum (fixed-effects) slope / Spearman with permutation p."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    idx = rng.integers(0, len(xs), (500, len(xs)))
    out = {"n": len(xs), "spearman": _spearman(xs, ys),
           "spearman_boot_ci": _ci([_spearman(xs[i], ys[i]) for i in idx])}
    groups = {}
    for x, y, g in zip(xs, ys, grp):
        groups.setdefault(g, ([], []))
        groups[g][0].append(x)
        groups[g][1].append(y)
    X = [np.array(v[0]) for v in groups.values()]
    Y = [np.array(v[1]) for v in groups.values()]
    out["within"] = fe_test(X, Y, rng, nperm=1000, nboot=500)
    return out


# ================================================================================================ outputs
def fnum(x, k=3):
    return "nan" if x is None or not np.isfinite(x) else f"{x:+.{k}f}"


def fci(c, k=3):
    return f"[{c[0]:+.{k}f}, {c[1]:+.{k}f}]"


def fp(p):
    return "nan" if p is None or not np.isfinite(p) else (f"{p:.3f}" if p >= 0.001 else "<0.001")


OFFSETS = {"T5": (6, 6), "H2": (6, -12), "T2": (6, -12), "T3": (-16, 7), "H3": (-20, -12), "T4": (-8, 7),
           "H1": (6, 4), "T1": (6, 4)}
KIND_OFFSETS = {"single": (6, 5), "interaction": (-62, -13), "additive": (6, 4), "similarity": (6, 4),
                "private": (6, 6)}


def plot(res: dict):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    ink, muted, grid, surf = "#0b0b0b", "#52514e", "#dddcd7", "#fcfcfb"
    col = {"dev": "#2a78d6", "holdout": "#eb6834"}
    mk = {"dev": "o", "holdout": "s"}
    plt.rcParams.update({"axes.edgecolor": muted, "axes.labelcolor": ink, "xtick.color": muted, "ytick.color": muted,
                         "font.size": 9, "axes.titlesize": 10, "axes.spines.top": False, "axes.spines.right": False})
    syn = res.get("synthetic_analysis")
    ncol = 4 if syn and syn.get("n_campaign") else 3
    fig, axes = plt.subplots(1, ncol, figsize=(4 * ncol, 4), facecolor=surf)
    kinds = {s: k for s, _, k in TABLES}
    for ax, ref in zip(axes, REFS):
        r = res["analysis"]["table_level"]["plug"][ref]
        ax.set_facecolor(surf)
        ax.axhline(0, color=grid, lw=1, zorder=0)
        for s, h, hc, d, dc in zip(r["tables"], r["H"], r["H_ci"], r["d"], r["d_ci"]):
            k = kinds[s]
            ax.errorbar(h, d, xerr=[[h - hc[0]], [hc[1] - h]], yerr=[[d - dc[0]], [dc[1] - d]], fmt="none",
                        ecolor=col[k], elinewidth=1, alpha=0.6, zorder=2)
            ax.plot(h, d, mk[k], ms=8, color=col[k], mec=surf, mew=2, zorder=3)
            ax.annotate(s, (h, d), xytext=OFFSETS.get(s, (6, 4)), textcoords="offset points", color=ink, fontsize=8)
        xs = np.linspace(0, max(c[1] for c in r["H_ci"]), 50)
        ax.plot(xs, r["wls_intercept"] + r["wls_slope"] * xs, color=muted, lw=1.5, ls="--", zorder=1)
        ax.set_title(f"8 tables: v3 - {REF_LABEL[ref]}", color=ink, loc="left")
        ax.set_xlabel("H (plug-in Het; nats per contrast column)")
        ax.set_ylabel("d = steps(v3) - steps(ref)  (< 0: v3 better)")
        ax.text(0.02, 0.03, f"Spearman {r['spearman']:+.2f} (exact perm. p {fp(r['spearman_perm_p'])})\n"
                            f"WLS slope {r['wls_slope']:+.0f} (perm. p {fp(r['wls_perm_p'])}); n = 8",
                transform=ax.transAxes, fontsize=8, color=muted, va="bottom")
    axes[0].legend(handles=[Line2D([], [], marker=mk[k], ls="", color=col[k], ms=7, label=lab)
                            for k, lab in (("dev", "development table"), ("holdout", "holdout table"))],
                   loc="upper right", frameon=False, fontsize=8)
    if ncol == 4:
        ax = axes[3]
        ax.set_facecolor(surf)
        sa = res["synthetic_analysis"]["campaign_by_kind"]
        for i, (kd, v) in enumerate(sa.items()):
            ax.plot(v["het_tgt_mean"], v["v3-contextual_gp"], "o", ms=8, color="#2a78d6", mec=surf, mew=2)
            ax.annotate(kd, (v["het_tgt_mean"], v["v3-contextual_gp"]), xytext=KIND_OFFSETS.get(kd, (6, 4)),
                        textcoords="offset points", fontsize=8, color=ink)
        ax.axhline(0, color=grid, lw=1, zorder=0)
        w = res["synthetic_analysis"]["campaign"]["v3-contextual_gp|het_tgt|L>=4"]
        ax.set_title("synthetic worlds (L >= 4, 1200 per kind): v3 - CGP", color=ink, loc="left")
        ax.set_xlabel("exact Het (target), world-kind mean")
        ax.set_ylabel("mean d (steps)")
        ax.text(0.98, 0.97, f"per world: Spearman {w['spearman']:+.2f}\nwithin cell: {w['within']['spearman_within']:+.2f}"
                            f" (perm. p {fp(w['within']['spearman_within_perm_p'])})\nn = {w['n']} worlds",
                transform=ax.transAxes, fontsize=8, color=muted, va="top", ha="right")
        ax.margins(x=0.15, y=0.15)
    fig.suptitle("ARC-GP gain vs structural heterogeneity (post hoc; 95% campaign-bootstrap CIs)", x=0.01, ha="left",
                 color=ink, fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(OUT_PNG, dpi=150, facecolor=surf)
    plt.close(fig)


PROPOSITION = r"""## Proposition (what H estimates)

**Setting** (SYNTHESIS Lemma 1 and Theorem 1):
- There are n tasks on a full factorial grid. For each ANOVA term e, the d_e contrast columns of B_e are i.i.d.
  N(0, Σ*_e).
- The per-term class is 𝒯 = {T(φ, ρ) = ρ G_φ + (1 − ρ) I}, where G_φ = φ_0 11ᵀ + Σ_{b∈S} φ_b G_b is a routing
  direction over the context dictionary (support S in ARC-GP's lattice) and ρ ∈ [0, 1) is the transferred share.
- The shared class 𝒮 assigns T_e = T(φ, ρ_e): one φ for every main term, ρ_e per term.
- The contextual GP is in 𝒮. Its kernel k_z ⊗ k_x + σ²I, with k_x exponentiated Hamming, is
  Σ_e (λ_e k_z + σ² I) ⊗ P_e by Lemma 1. With k_z = θ_0 11ᵀ + Σ_b θ_b G_b + θ_I I, the non-identity part of every
  term's task covariance has the same direction ∝ (θ_0, θ_b).

**Loss.** A model with task covariance s²T predicts task j's column from the other tasks by the Gaussian conditional
(mean −Λ_{j,−j} b_{−j} / Λ_jj, variance s² / Λ_jj, Λ = T⁻¹). Its expected log-score deficit per column, minimised
over the scale separately for each held-out task, is

  D_j(Σ* ‖ T) = min_{s²} E KL(p*(b_j | b_{−j}) ‖ q_{s²T}(b_j | b_{−j})) = ½ log(1 + δ_j(T) / v*_j).

Here δ_j(T) is the excess mean-squared error of T's kriging mean over the Bayes predictor, and v*_j = 1 / (Σ*⁻¹)_jj is
the Bayes risk. Let R_e(T) = mean_j D_j(Σ*_e ‖ T) (or D_t for one target t), and let w_e ≥ 0 be variance shares.

**Proposition.** Assume every Σ*_e lies in 𝒯 up to scale (well-specified, as in Theorem 1). For every shared assignment
(T_e)_e ∈ 𝒮 (in particular the contextual GP's) and any per-term scales s_e²:

  Σ_e w_e mean_j E KL(p*_e(b_j | b_{−j}) ‖ q_{s_e² T_e}(b_j | b_{−j}))  ≥  Σ_e w_e R_e(T_e)  ≥  Het := min_φ Σ_e w_e min_ρ R_e(T(φ, ρ))  ≥  0.

The true per-term model has deficit 0, so Het lower-bounds the excess zero-shot log-score risk of every shared
coregionalisation over per-term structure. Moreover:
1. Het = 0 iff one direction φ gives R_e = 0 for every positively weighted term. That is, all terms with a non-zero
   transferred share use the same support and weights; private terms (ρ_e = 0) fit any φ.
2. Under (A3), Het > 0 as soon as two such terms differ in (S, φ).
3. In squared loss, the excess zero-shot MSE of the kriging mean is v*_j (e^{2 D_j} − 1) ≥ 2 v*_j D_j.

*Misspecified case / finite grid.* Het_𝒯 := min_φ Σ_e w_e [min_ρ R_e(T(φ, ρ)) − min_{T∈𝒯} R_e(T)] is exactly the
profiled-risk excess of the best shared member over the best per-term member of 𝒯. It reduces to Het when Σ*_e is on
the grid. This class-relative version is what H estimates and what the synthetic study computes exactly.

**Proof sketch.**
1. By Lemma 1 the terms are independent and the predictive of task j factorises over terms. The log score is therefore
   a sum over terms and over the d_e i.i.d. columns, and per column it depends on T_e only.
2. For Gaussians, E KL(N(m*, v*) ‖ N(m, v)) = ½[(v* + δ)/v − 1 + log(v/v*)] with δ = E(m − m*)². Minimising over v
   gives v = v* + δ and the value ½ log(1 + δ/v*). One scale per term cannot do better than the per-task minimum,
   which gives the first inequality; the same identity gives part 3.
3. Over 𝒮 the shares ρ_e enter different terms, so min over 𝒮 = min_φ Σ_e w_e min_ρ R_e(T(φ, ρ)) = Het.
4. Het ≥ 0 because KL ≥ 0. All D_j vanish iff the conditional-mean coefficients Λ_{jk}/Λ_jj match for every j. Then
   Λ = DΛ* with D diagonal, and symmetry forces D ∝ I when the precision graph is connected (π_0 > 0 couples all
   tasks). So R_e = 0 iff T ∝ Σ*_e, which gives part 1.
5. By (A3), different (S, φ) with ρ > 0 give non-proportional T, so no common φ zeroes both risks (part 2). This is
   SYNTHESIS Corollary 1 in quantitative form: Het is the excess risk a shared coregionalisation cannot remove.
6. **Estimation.** Replace E KL by the LOSO empirical log score: the Student-t predictive with one scale per term
   integrated on the other tasks, which estimates −(entropy + KL), so entropies cancel in differences. Optimise over
   the same finite grid. This gives the plug-in H of Het_𝒯 (LOSO over the sources). Per column the LOSO score is a
   mean over d_e i.i.d. columns, so for fixed n, H → Het_𝒯 as d_e → ∞ (concentration as in Theorem 1(ii)), up to the
   per-task vs per-term scale difference above. The in-sample max adds an upward bias of order log|grid| / d_e;
   H_cv removes it.

**What the proposition does not say.**
- It is about a zero-shot log-score / MSE gap, not about steps to 95 %. The steps metric depends on the top of the
  ranking (the bulk-vs-tail mismatch, DIAGNOSIS_v2 §4), on the target phase and on inference details. "The gain in
  steps grows with H" is a heuristic consequence, and that is what is tested below.
- RGPE and MTGP share one task structure across terms but are not restricted to the context dictionary. The
  proposition makes no exact statement about them.
"""


def write_md(res: dict):
    raw, an = res["raw"], res["analysis"]
    sc = raw["selfcheck"]
    L = ["# Structural heterogeneity H: proposition, source-only estimate, and a post hoc test against ARC-GP's gains",
         "", "Generated by `scripts/arcgp/heterogeneity.py`. CPU only, no LLM calls.", "",
         "**Status.** This is a post hoc analysis: every gain below was seen before any index was defined. H uses only "
         "completed source tasks' grids; no step count, optimisation run or ARC-GP output enters it. The index was "
         "defined in two passes, both reported:",
         "1. First, a Bayesian LOSO pseudo-Bayes factor (H_bayes). Its table-level correlations were computed and seen "
         "(null).",
         "2. Then, at the coordinator's request, the proposition below and its plug-in estimate H (primary) plus a "
         "cross-validated version H_cv. These were fixed before their correlations were computed, but after H_bayes's "
         "null had been seen.",
         "", "Real-table evidence: n = 8 tables (two of them one-factor, where H = 0 by construction).", "", PROPOSITION,
         "Self-check (in the script):",
         f"- Closed-form LOO equals direct refits: {sc['loo_identity']}.",
         f"- One-term problems give exactly 0: {sc['one_term_zero']}.",
         f"- Planted different routing gives larger H than shared routing: {sc['plug_ordering']}. "
         "(H, H_cv, Het) different = "
         + "; ".join("(" + ", ".join(f"{v:.3f}" for v in x) + ")" for x in sc["planted_different_(H,H_cv,Het)"])
         + "; same = " + "; ".join("(" + ", ".join(f"{v:.4f}" for v in x) + ")" for x in sc["planted_same_(H,H_cv,Het)"])
         + ".",
         f"- Exact Het is 0 iff the routing is shared: {sc['het_exact_zero_iff_shared']}.",
         f"- The KL formula matches a Monte-Carlo log-score deficit: {sc['kl_formula_monte_carlo']}.", ""]
    tl = an["table_level"]
    L += ["## H per table (95% campaign-bootstrap CI over held-out tasks) and gains", "",
          "| table | tasks | main terms | H (primary) | H_cv | H_bayes | v3 - CGP | v3 - RGPE | v3 - MTGP |",
          "|---|---|---|---|---|---|---|---|---|"]
    for k, (s, tb, kind) in enumerate(TABLES):
        t = raw["tables"][s]["table"]
        c = [f"{tl[ix]['cgp']['H'][k]:+.4f} {fci(tl[ix]['cgp']['H_ci'][k], 4)}" for ix in INDICES]
        g = [f"{tl['plug'][ref]['d'][k]:+.2f} {fci(tl['plug'][ref]['d_ci'][k], 2)}" for ref in REFS]
        L.append(f"| {s}{' ' + tb if tb != s else ''} ({kind}) | {len(t['held'])} | {len(t['main'])} | "
                 + " | ".join(c) + " | " + " | ".join(g) + " |")
    L += ["", "Posterior routing of the main terms on all tasks (interpretation only; per-term LOSO difference = "
          "H_bayes contribution in nats per held-out task):", ""]
    for s, tb, kind in TABLES:
        t = raw["tables"][s]["table"]
        if not t.get("interp"):
            L.append(f"- {s}: one factor; H = 0 by construction.")
            continue
        pt = np.array(t["bayes_per_term"]).mean(1)
        parts = []
        for e, (ei, f) in enumerate(zip(t["main"], t["interp"]["free"])):
            top = max(f["support_post"], key=f["support_post"].get)
            parts.append(f"{t['terms'][ei]} (eps {t['eps'][ei]:.2f}, d {int(t['d'][ei])}): {pt[e]:+.3f}; top support "
                         f"{top} ({f['support_post'][top]:.2f}); MAP phi {f['map_direction']}")
        L.append(f"- {s}: " + "; ".join(parts) + f". Shared MAP phi {t['interp']['shared_map_direction']}.")
    L += ["", "## Table level: association of H with the gain (n = 8)", "",
          "Method:",
          "- Spearman and Pearson with exact permutation p over all 8! orderings.",
          "- WLS = inverse-variance weighted least squares of d on H.",
          "- Bootstrap CIs resample tasks within each table (H and d jointly). They are conditional on these 8 tables "
          "and ignore which tables were sampled.",
          "- Prediction: a negative association.", "",
          "| index | reference | Spearman [boot CI] (perm p) | Pearson [boot CI] (perm p) | WLS slope [boot CI] (perm p) |",
          "|---|---|---|---|---|"]
    for ix in tl:
        for ref in REFS:
            r = tl[ix][ref]
            name = {"plug": "H (primary)", "cv": "H_cv", "bayes": "H_bayes"}.get(ix, f"first-pass {ix}")
            L.append(f"| {name} | {REF_LABEL[ref]} | {r['spearman']:+.2f} {fci(r['spearman_boot_ci'], 2)} "
                     f"({fp(r['spearman_perm_p'])}) | {r['pearson']:+.2f} {fci(r['pearson_boot_ci'], 2)} "
                     f"({fp(r['pearson_perm_p'])}) | {r['wls_slope']:+.1f} {fci(r['wls_boot_ci'], 1)} "
                     f"({fp(r['wls_perm_p'])}) |")
    L += ["", "Sensitivity (primary H):", "",
          "| subset | reference | n | Spearman (perm p) | Pearson (perm p) | WLS slope (perm p) |",
          "|---|---|---|---|---|---|"]
    for lab, dd in an["sensitivity"].items():
        for ref in REFS:
            r = dd[ref]
            L.append(f"| {lab} | {REF_LABEL[ref]} | {r['n']} | {r['spearman']:+.2f} ({fp(r['spearman_perm_p'])}) | "
                     f"{r['pearson']:+.2f} ({fp(r['pearson_perm_p'])}) | {r['wls_slope']:+.1f} ({fp(r['wls_perm_p'])}) |")
    L += ["", "## Target level: pooled across tables with table fixed effects", "",
          "Method:",
          "- y = per-target gain. The slope is the within-table demeaned OLS slope; within-table Spearman is the rank "
          "correlation of the demeaned values.",
          "- CIs from a stratified bootstrap; p from 10 000 within-table permutations.",
          "- One-factor tables have x = 0 and drop out.", "",
          "Indices:",
          "- `src:*` (source-only): the index on the target's own source set, held-out sources weighted by context "
          "similarity to the target.",
          "- `src:plug_unw`: unweighted. Within a table it varies only through which task is missing.",
          "- `own:*` (**oracle, not a predictor**): the target's own LOSO row. It uses the target's grid, never its "
          "steps.", "",
          "| x | reference | slope [boot CI] (perm p) | within-table Spearman [boot CI] (perm p) | targets with variation |",
          "|---|---|---|---|---|"]
    for xk, dd in an["target_level"].items():
        for ref in REFS:
            r = dd[ref]
            L.append(f"| {xk} | {REF_LABEL[ref]} | {fnum(r['slope'], 1)} {fci(r['slope_boot_ci'], 1)} "
                     f"({fp(r['slope_perm_p'])}) | {fnum(r['spearman_within'], 2)} {fci(r['spearman_within_boot_ci'], 2)} "
                     f"({fp(r['spearman_within_perm_p'])}) | {r['n_with_variation']} / {r['n']} |")
    L += ["", "Check (table-level H on all tasks / mean over targets of H on each target's source set): "
          + "; ".join(f"{s} {v['H_all_tasks']:+.4f} / {v['mean_target_source_set']:+.4f}"
                      for s, v in an["agreement"].items()), ""]
    syn = res.get("synthetic_analysis")
    if syn:
        L += ["## Synthetic worlds (exact Het known)", "",
              "Worlds are regenerated from `scripts/arcgp/synthetic.py`'s seeds. Exact Het uses the planted K*_e + r_e I "
              "and the true variance shares, on the class above restricted to kernels identifiable on the sources.",
              "- `het_tgt`: the target's conditional risk.",
              "- `het_src`: LOSO over the sources (what H estimates).", "",
              f"Stage-1 subsample: {syn['n_stage1']} worlds (C {SYN_STAGE1['C']}, L {SYN_STAGE1['L']}, noise "
              f"{SYN_STAGE1['noise']}, {SYN_STAGE1['reps']} replicates per cell and world kind).", "",
              "| world kind | mean Het (target) | mean Het (sources) | mean H | mean H_cv | n |", "|---|---|---|---|---|---|"]
        for kd, v in syn["by_kind"].items():
            L.append(f"| {kd} | {v['het_tgt_mean']:.4f} | {v['het_src_mean']:.4f} | {v['H_mean']:.4f} | "
                     f"{v['H_cv_mean']:+.4f} | {v['n']} |")
        e = syn["estimation"]
        z = syn["zero_shot"]
        L += ["", f"Estimation (Spearman over worlds):",
              f"- H vs Het (sources): {e['spearman_H_het_src']:+.2f}.",
              f"- H_cv vs Het (sources): {e['spearman_Hcv_het_src']:+.2f}.",
              f"- H vs Het (target): {e['spearman_H_het_tgt']:+.2f}.",
              f"- Het (sources) vs Het (target): {e['spearman_het_src_het_tgt']:+.2f}.",
              f"- n = {e['n']}.", "",
              "Zero-shot prediction (part b data): Het (target) vs the variance-weighted excess zero-shot loss "
              "(1 − cos²) of the shared fit over ARC's per-term fit:",
              f"- Spearman {z['spearman']:+.2f} {fci(z['spearman_boot_ci'], 2)}.",
              f"- Within-cell Spearman {fnum(z['within']['spearman_within'], 2)} "
              f"{fci(z['within']['spearman_within_boot_ci'], 2)} (perm p {fp(z['within']['spearman_within_perm_p'])}).",
              f"- n = {z['n']}.", ""]
        if syn.get("n_campaign"):
            L += [f"Campaign gains (part c, {syn['n_campaign']} worlds). Within-cell = fixed effects for "
                  "(kind, C, L, noise); prediction: negative.", "",
                  "| gain | x | worlds | n | Spearman [CI] | within-cell Spearman [CI] (perm p) | within slope [CI] |",
                  "|---|---|---|---|---|---|---|"]
            for k_, r in syn["campaign"].items():
                parts = k_.split("|")
                w = r["within"]
                L.append(f"| {parts[0]} | {parts[1]} | {parts[2]} | {r['n']} | {r['spearman']:+.2f} "
                         f"{fci(r['spearman_boot_ci'], 2)} | {fnum(w['spearman_within'], 2)} "
                         f"{fci(w['spearman_within_boot_ci'], 2)} ({fp(w['spearman_within_perm_p'])}) | "
                         f"{fnum(w['slope'], 1)} {fci(w['slope_boot_ci'], 1)} |")
            L += ["", "| world kind (L >= 4) | mean Het (target) | mean Het, share tied (exploratory) | v3 - CGP | v3 - RGPE "
                  "| v3 - MTGP | v3 - shared | n |", "|---|---|---|---|---|---|---|---|"]
            for kd, v in syn["campaign_by_kind"].items():
                L.append(f"| {kd} | {v['het_tgt_mean']:.4f} | {v['het_tie_tgt_mean']:.4f} | {v['v3-contextual_gp']:+.2f} | "
                         f"{v['v3-rgpe']:+.2f} | "
                         f"{v['v3-mtgp']:+.2f} | {v['v3-shared']:+.2f} | {v['n']} |")
        else:
            L += ["Campaign gains (part c): `synthetic_raw_campaign.json.gz` did not exist when this file was written "
                  "(the campaign stage was still running). Re-run `heterogeneity.py synthetic` then `report`.", ""]
    L += ["", "![H vs gain](heterogeneity_scatter.png)", "", "## Reading", ""] + res.get("reading", [])
    if res.get("exploratory_analysis"):
        L += expl_md(res)
    OUT_MD.write_text("\n".join(L) + "\n")


# ================================================================================================ EXPLORATORY (post hoc)
# Defined after the primary result (and the synthetic campaign result) was seen, at the coordinator's request.
#   V1 full-covariance heterogeneity: the shared class ties the whole normalised task covariance (direction AND
#      transferred share; one node for every main term, per-term scale only). Plug-in on the tables; exact Het_full in
#      the synthetic worlds.
#   V2 decision-based heterogeneity: LOSO walk-loss gap on the sources (steps to the first cell >= 95 % of the
#      held-out source's max when its cells are visited in decreasing order of the zero-shot mean, capped at budget
#      + 1) between the best single shared node and the best per-term nodes (coordinate descent started at the best
#      shared node, so the gap is >= 0). Main terms only; interactions private (zero mean).
EXPL_SYN = dict(C=(3, 6, 12, 24), L=(4, 8, 16), noise=(0.1, 0.5), reps=20)


def plug_full(logq: list, eps, ds, Wt: np.ndarray) -> np.ndarray:
    """V1 plug-in for each column of Wt: sum_e eps_e max_T Lhat_e(T) - max_T sum_e eps_e Lhat_e(T)."""
    S = [lq @ Wt / d for lq, d in zip(logq, ds)]
    return sum(e * s.max(0) for e, s in zip(eps, S)) - sum(e * s for e, s in zip(eps, S)).max(0)


def _loso_mean(Lam: np.ndarray, Z: np.ndarray) -> np.ndarray:
    """LOSO kriging means of every task's term contrasts (k, C, N) under task precisions Lam (k, C, C)."""
    return Z[None] - (Lam @ Z) / np.diagonal(Lam, axis1=1, axis2=2)[:, :, None]


def decision_gap(Zs: list, Lam: np.ndarray, near: np.ndarray, obs: np.ndarray, cap: float, chunk: int = 128):
    """V2 on one task set. Zs: per main term the standardised projections (C, N); Lam: node precisions (n, C, C).
    Returns (gap, per-held-out-task gap rows, shared node, per-term nodes)."""
    def scan(base, Z):
        out = []
        for s in range(0, len(Lam), chunk):
            out.append(A.walk_steps(base[None] + _loso_mean(Lam[s:s + chunk], Z), near, obs, cap))
        return np.concatenate(out)                                    # (n, C)

    E = len(Zs)
    zero = np.zeros_like(Zs[0])
    Wsh = scan(zero, sum(Zs))
    nsh = int(np.argmin(Wsh.mean(1)))
    sel = [nsh] * E
    Mt = [_loso_mean(Lam[[nsh]], Z)[0] for Z in Zs]
    cur = float(Wsh[nsh].mean())
    for _ in range(6):
        changed = False
        for e in range(E):
            W = scan(sum(Mt[f] for f in range(E) if f != e), Zs[e]).mean(1)
            k = int(np.argmin(W))
            if W[k] < cur - 1e-12:
                sel[e], cur, changed = k, float(W[k]), True
                Mt[e] = _loso_mean(Lam[[k]], Zs[e])[0]
        if not changed:
            break
    wf = A.walk_steps(sum(Mt), near, obs, cap)
    rows = Wsh[nsh] - wf
    return float(rows.mean()), rows, nsh, sel


def expl_table_job(k: int) -> dict:
    """V1 and V2 on table k (all non-constant tasks)."""
    warnings.simplefilter("ignore", RuntimeWarning)
    t0 = time.time()
    short, tb, kind = TABLES[k]
    d = table_data(tb, kind)
    basis, names = d["basis"], d["names"]
    tasks = [i for i in range(len(names)) if not d["const"][i]]
    C = len(tasks)
    out = {"table": short, "held": [names[i] for i in tasks]}
    main = [e for e, t in enumerate(basis.terms) if t.kind == "main"]
    if len(main) == 1:
        out.update({"v1": 0.0, "v1_boot": None, "v2": 0.0, "v2_rows": [0.0] * C, "sec": 0.0})
        return out
    Ys, _, _ = A.prepare_sources(d["Y"][tasks], basis)
    Dset = d["D"].restrict(tasks)
    Zs = [basis.project(Ys, basis.terms[e]) for e in main]
    Ws = [Z @ Z.T for Z in Zs]
    ds = np.array([basis.terms[e].d for e in main], float)
    eps = np.array([np.trace(W) / (C * basis.N) for W in Ws])
    LA, LJ = node_lml(Dset.G, Dset.names, Ws, list(ds.astype(int)))
    lq = node_logq(LA, LJ)
    out["v1"] = float(plug_full(lq, eps, ds, np.ones((C, 1)) / C)[0])
    idx = boot_idx(k, C)
    out["v1_boot"] = np.concatenate([plug_full(lq, eps, ds, np.stack([np.bincount(r, minlength=C) for r in idx[s:s + 250]],
                                                                     1) / C) for s in range(0, NB, 250)]).tolist()
    _, dirs, _, _, _ = direction_grid(Dset.names)
    Lam = np.linalg.inv(node_matrices(Dset.G, Dset.names, dirs))
    Yr = d["Y"][tasks]
    obs = ~np.isnan(Yr)
    near = obs & (np.where(obs, Yr, -np.inf) >= 0.95 * np.nanmax(Yr, axis=1, keepdims=True))
    budget = (__import__("seq_eval").BUDGET[tb] if kind == "dev" else __import__("run_holdout").BUDGET[tb])
    gap, rows, nsh, sel = decision_gap(Zs, Lam, near, obs, budget + 1.0)
    out.update({"v2": gap, "v2_rows": rows.tolist(), "v2_shared_node": nsh, "v2_per_term_nodes": sel,
                "budget": budget, "sec": round(time.time() - t0, 1)})
    return out


def expl_synth_job(args):
    """Campaign world (seeds of synthetic.py part c): exact Het_full (target), V2 plug-in on the sources, and two
    'true-structure' V2 quantities: LOSO walk gap on the sources with the planted per-term covariances vs the
    population-best single node (dec_true_src), and the same on the target (dec_oracle_tgt; uses the target's grid)."""
    kind, C, L, noise, rep = args
    warnings.simplefilter("ignore")
    import synthetic as SY
    seed = [22, list(SY.WORLDS).index(kind), C, L, int(noise * 100), rep]
    w = SY.make_world(kind, C, L, noise, int(np.random.SeedSequence(seed).generate_state(1)[0]))
    B = w["basis"]
    N = B.N
    cap = SY.BUDGET[N] + 1.0
    src, t = list(range(C)), C
    Dt = w["D"].restrict(src, t)
    main = [tt for tt in B.terms if tt.kind == "main"]
    wts = np.array([(SY.SHARE[tt.name] + noise ** 2 * tt.d / N) / (1 + noise ** 2 * (N - 1) / N) for tt in main])
    Sig = [w["K"][tt.name] + w["r"][tt.name] * np.eye(C + 1) for tt in main]
    rec = {"kind": kind, "C": C, "L": L, "noise": noise, "rep": rep}
    rec["het_full_tgt"] = het_exact(Sig, Dt.G, Dt.names, wts, target=C, tie_share=True)
    _, dirs, _, _, _ = direction_grid(Dt.names)
    Tall = node_matrices(Dt.G, Dt.names, dirs)                       # nodes on sources + target
    Ys, _, keep = A.prepare_sources(w["Y"][src], B)
    Zs = [B.project(Ys, tt) for tt in main]
    Yr = w["Y"][src]
    obs = np.ones_like(Yr, bool)
    near = Yr >= 0.95 * Yr.max(1, keepdims=True)
    Lam_src = np.linalg.inv(Tall[:, :C, :C])
    rec["dec_H"] = decision_gap(Zs, Lam_src, near, obs, cap)[0] if (C >= 3 and keep.all()) else None

    def best_node(Ss, target):
        Lam = np.linalg.inv(Tall if target is not None else Tall[:, :C, :C])
        R = 0.0
        for S, wt in zip(Ss, wts):
            Ls = np.linalg.inv(S)
            if target is None:
                M = Lam / np.diagonal(Lam, axis1=1, axis2=2)[:, :, None] - (Ls / np.diag(Ls)[:, None])[None]
                dl = np.einsum("nij,jk,nik->ni", M, S, M)
                R = R + wt * (0.5 * np.log1p(dl * np.diag(Ls)[None])).mean(1)
            else:
                m = Lam[:, target, :] / Lam[:, target, target][:, None] - (Ls[target] / Ls[target, target])[None]
                R = R + wt * 0.5 * np.log1p(np.einsum("ni,ij,nj->n", m, S, m) * Ls[target, target])
        return int(np.argmin(R))

    if C >= 2:
        nsrc = best_node([S[:C, :C] for S in Sig], None)
        true_mean = sum(_loso_mean(np.linalg.inv(S[:C, :C])[None], Z)[0] for S, Z in zip(Sig, Zs))
        sh_mean = _loso_mean(Lam_src[[nsrc]], sum(Zs))[0]
        rec["dec_true_src"] = float((A.walk_steps(sh_mean, near, obs, cap) - A.walk_steps(true_mean, near, obs, cap)).mean())
    else:
        rec["dec_true_src"] = None
    ntg = best_node(Sig, C)
    y = w["Y"][t]
    neart = y >= 0.95 * y.max()
    mt = sum(np.linalg.solve(S[:C, :C], S[:C, C]) @ Z for S, Z in zip(Sig, Zs))
    ms = np.linalg.solve(Tall[ntg][:C, :C], Tall[ntg][:C, C]) @ sum(Zs)
    ot = np.ones(N, bool)
    rec["dec_oracle_tgt"] = float(A.walk_steps(ms, neart, ot, cap) - A.walk_steps(mt, neart, ot, cap))
    return rec


def run_exploratory(workers: int) -> dict:
    with mp.get_context("fork").Pool(workers) as pool:
        tabs = pool.map(expl_table_job, range(len(TABLES)), chunksize=1)
        import synthetic as SY
        jobs = [(k, C, L, nz, r) for k in SY.WORLDS for C in EXPL_SYN["C"] for L in EXPL_SYN["L"]
                for nz in EXPL_SYN["noise"] for r in range(EXPL_SYN["reps"])]
        syn = pool.map(expl_synth_job, jobs, chunksize=4)
    return {"tables": tabs, "synthetic": syn}


def analyse_exploratory(ex: dict, raw: dict) -> dict:
    G = {s: gains(tb, kind) for s, tb, kind in TABLES}
    out = {"tables": {}, "corr": {}, "synthetic": {}}
    keep = [s for s, _, _ in TABLES]
    for v in ("v1", "v2"):
        H, D = [], {ref: [] for ref in REFS}
        for k, (s, _, _) in enumerate(TABLES):
            t = ex["tables"][k]
            held = t["held"]
            if v == "v1":
                h0 = t["v1"]
                hb = np.zeros(NB) if t["v1_boot"] is None else np.array(t["v1_boot"])
            else:
                rows = np.array(t["v2_rows"])
                h0 = float(rows.mean())
                hb = rows[boot_idx(k, len(held))].mean(1)
            out["tables"].setdefault(s, {})[v] = {"H": h0, "ci": _ci(hb)}
            H.append(h0)
            for ref in REFS:
                D[ref].append(float(np.mean(list(G[s][ref].values()))))
        H = np.array(H)
        for ref in REFS:
            dd = np.array(D[ref])
            out["corr"][f"{v}|{ref}"] = {"spearman": _spearman(H, dd), "perm_p": perm_p(_spearman, H, dd),
                                         "multi_factor_spearman": _spearman(H[[0, 1, 2, 3, 5, 7]], dd[[0, 1, 2, 3, 5, 7]]),
                                         "multi_factor_perm_p": perm_p(_spearman, H[[0, 1, 2, 3, 5, 7]],
                                                                       dd[[0, 1, 2, 3, 5, 7]])}
    rawc = {(r["kind"], r["C"], r["L"], r["noise"], r["rep"]): r
            for r in json.loads(gzip.decompress((OUT / "synthetic_raw_campaign.json.gz").read_bytes()))}
    syn = ex["synthetic"]
    out["synthetic"]["n"] = len(syn)
    for x in ("het_full_tgt", "dec_H", "dec_true_src", "dec_oracle_tgt"):
        for ref in ("contextual_gp", "rgpe", "mtgp"):
            rr = [r for r in syn if r[x] is not None]
            key = lambda r: (r["kind"], r["C"], r["L"], r["noise"], r["rep"])  # noqa: E731
            out["synthetic"][f"{x}|{ref}"] = _strat(
                [r[x] for r in rr], [rawc[key(r)]["steps"]["v3"] - rawc[key(r)]["steps"][ref] for r in rr],
                [(r["kind"], r["C"], r["L"], r["noise"]) for r in rr], np.random.default_rng(11))
    out["synthetic"]["by_kind"] = {}
    import synthetic as SY
    for kd in SY.WORLDS:
        rr = [r for r in syn if r["kind"] == kd]
        out["synthetic"]["by_kind"][kd] = {x: float(np.mean([r[x] for r in rr if r[x] is not None]))
                                           for x in ("het_full_tgt", "dec_H", "dec_true_src", "dec_oracle_tgt")}
    return out


EXPL_PROP = """**Variant 1: proposition modification.**
- Replace the shared class 𝒮 by 𝒮_full = {T_e = T for every main term} (one normalised task covariance, per-term
  scale only). Define Het_full := min_T Σ_e w_e R_e(T) − Σ_e w_e min_{T'∈𝒯} R_e(T').
- The proof is unchanged (steps 1–4 with the min taken over a single node). Every member of 𝒮_full has excess risk
  ≥ Het_full, and Het_full ≥ Het because 𝒮_full ⊂ 𝒮.
- Het_full = 0 iff one normalised covariance (same support, same weights and same transferred share) attains every
  positively weighted term's optimum. One private term next to one transferring term therefore gives Het_full > 0,
  while Het = 0.
- Scope: ICM-type models (one coregionalisation matrix for every term, no term-specific nugget) and the synthetic
  'shared' arm lie in 𝒮_full. The contextual GP does not quite: its K_e = λ_e k_z + σ²I lets the transferred share
  vary with λ_e along a one-parameter path. Het_full is therefore a lower bound for ICM-type models, and only a
  heuristic for the contextual GP.
"""


def expl_md(res: dict) -> list:
    an = res["exploratory_analysis"]
    ex = res["exploratory"]
    L = ["", "## Exploratory (post hoc) indices", "",
         "**These two variants were defined after the primary result (and the synthetic campaign result) had been "
         "seen**, at the coordinator's request. They are exploratory. 2 variants × 3 baselines = 6 table-level tests "
         "were run; no multiplicity correction is applied. Every result is reported whatever it shows.", "",
         "- **V1, full-covariance heterogeneity.** The shared class also ties the transferred share. Plug-in on the "
         "tables (nats per contrast column, variance-weighted); exact Het_full (target) in the synthetic worlds.",
         "- **V2, decision-based heterogeneity.** LOSO walk-loss gap in steps on the sources: steps to the first cell "
         "≥ 95 % of the held-out source's maximum when cells are visited in decreasing order of the zero-shot mean, "
         "capped at budget + 1, comparing the best single shared node with the best per-term nodes.",
         "  - The per-term nodes are found by coordinate descent from the best shared node, so the gap is ≥ 0.",
         "  - Main terms only; interactions are private.",
         "  - The table CIs bootstrap held-out sources with the selection held fixed, so they ignore selection "
         "uncertainty, and the plug-in is biased upward.", "", EXPL_PROP,
         "| table | V1 [95% CI] | V2 steps [95% CI] | v3 - CGP | v3 - RGPE | v3 - MTGP |", "|---|---|---|---|---|---|"]
    G = res["analysis"]["gains_per_target"]
    for s, _, _ in TABLES:
        t = an["tables"][s]
        g = [f"{np.mean(list(G[s][ref].values())):+.2f}" for ref in REFS]
        L.append(f"| {s} | {t['v1']['H']:+.4f} {fci(t['v1']['ci'], 4)} | {t['v2']['H']:+.2f} {fci(t['v2']['ci'], 2)} | "
                 + " | ".join(g) + " |")
    L += ["", "Table level, n = 8, Spearman with exact permutation p (all 8! orderings). In parentheses: the 6 "
          "multi-factor tables (both variants are 0 by construction on T5 and H2). Prediction: negative.", "",
          "| variant | v3 - contextual GP | v3 - RGPE | v3 - MTGP |", "|---|---|---|---|"]
    for v, lab in (("v1", "V1 full-covariance"), ("v2", "V2 decision (walk)")):
        cells = []
        for ref in REFS:
            c = an["corr"][f"{v}|{ref}"]
            cells.append(f"{c['spearman']:+.2f} (p {fp(c['perm_p'])}); 6 tables {c['multi_factor_spearman']:+.2f} "
                         f"(p {fp(c['multi_factor_perm_p'])})")
        L.append(f"| {lab} | " + " | ".join(cells) + " |")
    sy = an["synthetic"]
    L += ["", f"Synthetic campaign worlds: {sy['n']} worlds (C {EXPL_SYN['C']}, L {EXPL_SYN['L']}, noise "
          f"{EXPL_SYN['noise']}, replicates 0–{EXPL_SYN['reps'] - 1} of part c). Gains are part c's steps. Within-cell "
          "means fixed effects for (kind, C, L, noise); prediction: negative.",
          "- `het_full_tgt`: exact V1 on the target.",
          "- `dec_H`: the V2 plug-in on the sources.",
          "- `dec_true_src`: V2 on the sources with the planted per-term covariances against the population-best "
          "single node (no structure estimation).",
          "- `dec_oracle_tgt`: the same on the target's own walk. This uses the target's grid, so it is an oracle and "
          "partly mechanical.", "",
          "| x | reference | n | within-cell Spearman [CI] (perm p) | overall Spearman |", "|---|---|---|---|---|"]
    for k_, r in sy.items():
        if "|" not in k_:
            continue
        x, ref = k_.split("|")
        w = r["within"]
        L.append(f"| {x} | {ref} | {r['n']} | {fnum(w['spearman_within'], 2)} {fci(w['spearman_within_boot_ci'], 2)} "
                 f"({fp(w['spearman_within_perm_p'])}) | {r['spearman']:+.2f} |")
    L += ["", "| world kind | mean het_full_tgt | mean dec_H | mean dec_true_src | mean dec_oracle_tgt |",
          "|---|---|---|---|---|"]
    for kd, v in sy["by_kind"].items():
        L.append(f"| {kd} | {v['het_full_tgt']:.4f} | {v['dec_H']:+.2f} | {v['dec_true_src']:+.2f} | "
                 f"{v['dec_oracle_tgt']:+.2f} |")
    c = an["corr"]
    ps = [c[f"{v}|{ref}"]["perm_p"] for v in ("v1", "v2") for ref in REFS]
    order = sorted(an["tables"], key=lambda s: -an["tables"][s]["v1"]["H"])
    L += ["", "**Reading (exploratory).**",
          f"- V1 ranks the tables {', '.join(order)}. It is the only index that puts T1 first.",
          f"- Against v3 - contextual GP, V1 gives Spearman {c['v1|cgp']['spearman']:+.2f} (exact p "
          f"{fp(c['v1|cgp']['perm_p'])}), and {c['v1|cgp']['multi_factor_spearman']:+.2f} (p "
          f"{fp(c['v1|cgp']['multi_factor_perm_p'])}) on the 6 multi-factor tables.",
          f"- {sum(p_ < 0.05 for p_ in ps)} of the 6 tests have p < 0.05 (uncorrected; p values "
          + ", ".join(fp(p_) for p_ in ps) + ").",
          "- Both variants were chosen after seeing that T1 drives the gain and that 'private' worlds show the "
          "largest synthetic gain. So these p values are not confirmatory.",
          "- In the synthetic worlds, the structural quantities (exact V1, V2 plug-in, V2 with true structures) have "
          "within-cell |Spearman| ≤ 0.07 with every gain.",
          "- Only the oracle V2 on the target's own walk reaches -0.14 against v3 - contextual GP. That quantity uses "
          "the target's grid, so the association is partly mechanical.",
          "- V2 does reproduce the across-kind pattern: 'private' worlds have the largest V2."]
    return L


def reading(res: dict) -> list:
    """Plain verdict lines with the numbers pulled from the analysis."""
    an, raw = res["analysis"], res["raw"]
    tl, sen = an["table_level"], an["sensitivity"]
    p = tl["plug"]
    order = sorted([(s, h) for s, h in zip(p["cgp"]["tables"], p["cgp"]["H"]) if h > 0], key=lambda x: -x[1])
    rank_t1 = [s for s, _ in order].index("T1") + 1 if "T1" in [s for s, _ in order] else None
    L = ["**Real tables.**",
         "- H is small everywhere: at most " + f"{max(p['cgp']['H']):.4f}" + " nats per contrast column.",
         "- The debiased H_cv has a CI covering 0 on every table, so no table shows routing heterogeneity "
         "distinguishable from selection noise.",
         f"- T1, the one table where v3 clearly beats the contextual GP, ranks {rank_t1} of {len(order)} multi-factor "
         "tables by H. T2, T3 and H3 have higher H and no significant gain over the contextual GP."]
    for ref in REFS:
        r, m = p[ref], sen["multi_factor_only"][ref]
        L.append(f"- v3 - {REF_LABEL[ref]}: Spearman {r['spearman']:+.2f} (exact p {fp(r['spearman_perm_p'])}), "
                 f"WLS slope {r['wls_slope']:+.0f} (perm p {fp(r['wls_perm_p'])}). On the 6 multi-factor tables only: "
                 f"Spearman {m['spearman']:+.2f} (p {fp(m['spearman_perm_p'])}).")
    sig = []
    for ix, dd in tl.items():
        for ref in REFS:
            for st in ("spearman", "pearson", "wls"):
                pv = dd[ref][f"{st}_perm_p"]
                val = dd[ref]["wls_slope" if st == "wls" else st]
                if pv is not None and pv < 0.05:
                    sig.append(f"{ix} / {REF_LABEL[ref]} / {st} {val:+.2f} (p {fp(pv)}, "
                               f"{'predicted sign' if val < 0 else 'WRONG sign'})")
    tgt = [(xk, ref, r["slope_perm_p"], r["slope"]) for xk, dd in an["target_level"].items() for ref, r in dd.items()
           if r["slope_perm_p"] is not None]
    best = min(tgt, key=lambda x: x[2])
    L += ["- The negative 8-table sign comes from the two one-factor tables, where H = 0 by construction and the gain "
          "is about 0. Among tables where H can vary, there is no association.",
          f"- Table-level tests with permutation p < 0.05, over all {len(tl)} indices x 3 references x 3 statistics: "
          + ("; ".join(sig) if sig else "none")
          + ". Uncorrected; with this many indices and n = 8, none survives multiplicity.",
          f"- Target level: no fixed-effects slope reaches permutation p < 0.05. The smallest is {best[0]} vs "
          f"{REF_LABEL[best[1]]}: slope {best[3]:+.1f}, p {fp(best[2])}, "
          f"{'predicted sign' if best[3] < 0 else 'wrong sign'}.", ""]
    syn = res.get("synthetic_analysis")
    if syn:
        e, z = syn["estimation"], syn["zero_shot"]
        L += ["**Synthetic worlds (exact Het).**",
              f"- The estimator works: H vs exact Het on the sources, Spearman {e['spearman_H_het_src']:+.2f}. In the "
              f"'private' kind, Het = 0 exactly and H is about 0.",
              f"- The proposition's own prediction holds: exact Het predicts the shared fit's excess zero-shot loss over "
              f"ARC's per-term fit (within-cell Spearman {z['within']['spearman_within']:+.2f}, perm p "
              f"{fp(z['within']['spearman_within_perm_p'])})."]
        if syn.get("n_campaign"):
            c = syn["campaign"]
            g = lambda k: c[k]["within"]  # noqa: E731
            L += [f"- Steps are a different matter. Within cells, exact target Het has a significant but very small "
                  f"association with v3 - contextual GP (Spearman {g('v3-contextual_gp|het_tgt|L>=4')['spearman_within']:+.2f}, "
                  f"p {fp(g('v3-contextual_gp|het_tgt|L>=4')['spearman_within_perm_p'])}), v3 - shared "
                  f"({g('v3-shared|het_tgt|L>=4')['spearman_within']:+.2f}) and v3 - MTGP "
                  f"({g('v3-mtgp|het_tgt|L>=4')['spearman_within']:+.2f}).",
                  f"- The source-only estimate H has no within-cell association with steps (v3 - contextual GP "
                  f"{g('v3-contextual_gp|H|L>=4')['spearman_within']:+.2f}).",
                  "- Across world kinds, the 'private' kind (Het = 0) shows the LARGEST mean gain of v3 over the contextual "
                  "GP. v3's gain over the contextual GP is therefore not explained by routing heterogeneity in these "
                  "worlds.",
                  "- Exploratory, added after these results were seen: a share-tied Het, where the shared class also "
                  "ties the transferred share, as the synthetic 'shared' arm does and the contextual GP nearly does.",
                  f"  - Within cells it is again only weakly associated: v3 - contextual GP "
                  f"{g('v3-contextual_gp|het_tie_tgt (exploratory)|L>=4')['spearman_within']:+.2f}, v3 - shared "
                  f"{g('v3-shared|het_tie_tgt (exploratory)|L>=4')['spearman_within']:+.2f}.",
                  "  - It does not explain the across-kind pattern either: 'private' worlds have mid-range tied Het but "
                  "the largest gain.",
                  "  - So most of v3's synthetic step gain over the contextual GP comes from channels outside both "
                  "indices: inference, the target phase, interaction handling and the kernel family."]
        L.append("")
    L += ["**Verdict.**",
          "- The proposition is a correct statement about zero-shot log-score / MSE risk, and H is a good estimator of "
          "its quantity.",
          "- The data do not support 'ARC-GP's step gain appears where H is large' as a prediction confirmed by these "
          "8 tables. The synthetic worlds show the routing-heterogeneity channel exists but is a minor part of the "
          "step gain.",
          "- It is presented honestly as 'Corollary 1 quantified, plus a zero-shot test'. It is not a claim that steps "
          "scale with H.",
          "- This is a post hoc analysis: the gains were seen before H was defined."]
    return L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "synthetic", "report", "selfcheck", "plot", "exploratory"])
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    warnings.simplefilter("ignore", RuntimeWarning)
    if a.cmd == "selfcheck":
        print(json.dumps(selfcheck(), indent=1, default=float))
        return
    if a.cmd == "plot":
        plot(json.loads(OUT_JSON.read_text()))
        return
    if a.cmd == "exploratory":                     # post hoc variants; appended, primary results untouched
        res = json.loads(OUT_JSON.read_text())
        res["exploratory"] = run_exploratory(min(a.workers, 8))
        res["exploratory_analysis"] = analyse_exploratory(res["exploratory"], res["raw"])
        OUT_JSON.write_text(json.dumps(res, indent=1, default=float))
        write_md(res)
        print(f"wrote {OUT_JSON}, {OUT_MD}")
        return
    res = json.loads(OUT_JSON.read_text()) if OUT_JSON.exists() and a.cmd != "run" else {}
    if a.cmd == "run":
        sc = selfcheck()
        assert sc["pass"], sc
        raw = compute(min(a.workers, 8))
        raw["selfcheck"] = sc
        res["raw"] = raw
    if a.cmd == "synthetic":
        rows = compute_synthetic(min(a.workers, 8))
        OUT_SYN.write_bytes(gzip.compress(json.dumps(rows, default=float).encode()))
    if OUT_SYN.exists():
        res["synthetic_analysis"] = analyse_synthetic(json.loads(gzip.decompress(OUT_SYN.read_bytes())))
    res["analysis"] = analyse(res["raw"])
    res["reading"] = reading(res)
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    OUT_JSON.write_text(json.dumps(res, indent=1, default=float))
    write_md(res)
    plot(res)
    print(f"wrote {OUT_JSON}, {OUT_MD}, {OUT_PNG}")


if __name__ == "__main__":
    main()

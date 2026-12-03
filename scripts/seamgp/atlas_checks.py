"""SEAM-GP atlas validity (spec §7.3 items 1-3; gate G5 of §8.7). Stage A with the hierarchy (Stage-D hyperparameters
of meta_loto.json, fold 'ALL' for item 2/3 summaries computed per table with that table's own LOTO fold).

Canonical shares (Appendix C): per context component m_q = min_{c != c'} K_q(c, c') over the table's tasks;
U = pi_0 + sum_q pi_q m_q, X = sum_q pi_q (1 - m_q), I = pi_I; a term's readout is the p_A mixture over its options
(private: I = 1; pool: U = pi_0).

1. Synthetic calibration. For every main term of T1-T5 (its C, d_e and distance dictionary): worlds drawn from the
   hierarchical prior (r = 1, theta ~ prior), B_e ~ N(0, T(theta*)) with d_e columns, Stage A refitted; RMSE of the
   canonical shares (U, X, I) and coverage of 90 % intervals from 200 Laplace draws of the MAP mode, by the active
   learnability index (>= 10 vs < 10). Pass: RMSE <= 0.08 where Lambda_active >= 10 and coverage in [0.85, 0.95].
2. Split-half reliability on tables with >= 24 tasks (T4, T5): 20 random halves; Spearman of the per-term canonical
   (U, X, I) and term shares rho_e (T4) between halves (one vector per split over all terms of the two tables); median
   over splits. Pass: >= 0.6.
3. Proper score. Leave-one-task-out predictive log density of the held-out task's term coordinates B_{e,j} given the
   other tasks (Stage A refitted without j; plug-in scale Q / dof; p_A mixture over options) for SEAM-GP against the
   shared-routing fit (omega -> 0, seam_shared) and the universal-only model (pool); summed over terms. Pass: SEAM-GP
   beats both on >= 3 of 5 tables.

Writes runs/results/seamgp/atlas_checks.{json,md}. Usage: .venv/bin/python -I scripts/seamgp/atlas_checks.py --workers 7
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import multiprocessing as mp  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import warnings  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
from scipy.special import logsumexp  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seamcommon as CM  # noqa: E402

from chemharness import arcgp as A  # noqa: E402
from chemharness import seamgp as SG  # noqa: E402

OUT_JSON, OUT_MD = CM.OUT / "atlas_checks.json", CM.OUT / "atlas_checks.md"
TABLES = ("SUZUKI", "BH", "AMIDE", "DEOXYF", "ARYL")
CFG = SG.SeamConfig(draws=8, n_random=4)


def meta_of(tb: str) -> SG.MetaPrior:
    return SG.MetaPrior.from_dict(json.loads((CM.OUT / "meta_loto.json").read_text())["folds"][tb])


def canonical(md: SG.Mode, tm: SG.TermModel, th=None) -> np.ndarray:
    th = md.theta if th is None else th
    if md.kind == "private":
        return np.array([0.0, 0.0, 1.0])
    a, U = tm.split(th)
    _, pi = tm.pis(a)
    K = tm.comps(U, tm.Ds)
    iu = np.triu_indices(tm.C, 1)
    u, x = pi[0], 0.0
    for q in range(tm.r):
        mq = float(K[q][iu].min())
        u += pi[1 + q] * mq
        x += pi[1 + q] * (1 - mq)
    return np.array([u, x, pi[-1]])


def term_readout(o: SG.TermOptions, dist: SG.Distances, C: int) -> np.ndarray:
    p = np.exp(o.log_post())
    out = np.zeros(3)
    for pm, md in zip(p, o.modes):
        tm = SG.TermModel(dist.D, o.term.d, o.W, max(md.r, 0), None, 0.1, n_src=C)
        out = out + pm * canonical(md, tm)
    return out


def table_setup(tb: str, src=None):
    import run_loco as R
    d = R.table_data(tb)
    allsrc = [i for i in range(len(d["cs"])) if not d["const"][i]]
    src = allsrc if src is None else src
    dist = CM.restrict(CM.table_distances(tb), src, None)
    Ys, _, _ = A.prepare_sources(d["Y"][src], d["basis"])
    return d, dist, Ys, src


# ------------------------------------------------------------------------------------------------ item 1
def synth_job(args):
    tb, e, rep = args
    warnings.simplefilter("ignore", RuntimeWarning)
    d, dist, Ys, src = table_setup(tb)
    basis = d["basis"]
    term = basis.terms[e]
    C = len(src)
    meta = meta_of(tb)
    rng = np.random.default_rng([rep, e, len(tb)])
    m0 = meta.centre(dist.cls)
    pr = SG.TermPrior(tuple(meta.alpha["main"]), m0, meta.omega0)
    tm = SG.TermModel(dist.D, term.d, np.eye(C), 1, None, 0.1, n_src=C)
    s = rng.dirichlet(np.asarray(pr.alpha) + 0.0)
    th = np.r_[np.log(np.maximum(s[:2], 1e-6) / s[2]), m0 + pr.omega * rng.standard_normal(dist.G)]
    T = tm.T(th)
    B = np.linalg.cholesky(T) @ rng.standard_normal((C, term.d))
    W = B @ B.T
    truth = canonical(SG.Mode("ctx", 1, "t", th, 0, 0, 0), tm)
    o = SG.fit_term(term, W, np.zeros((C, basis.N)), dist, C, pr, S=200, K_modes=3, n_random=4, maxiter=150,
                    r_set=(1,), seed=[rep, e], has_target=False)
    p = np.exp(o.log_post())
    best = max((i for i, m in enumerate(o.modes) if m.kind == "ctx"), key=lambda i: p[i])
    md = o.modes[best]
    tmf = SG.TermModel(dist.D, term.d, W, 1, None, 0.1, n_src=C)
    est = canonical(md, tmf)
    draws = np.array([canonical(md, tmf, x) for x in md.draws])
    lo, hi = np.percentile(draws, 5, 0), np.percentile(draws, 95, 0)
    return {"table": tb, "term": term.name, "rep": rep, "err": (est - truth).tolist(),
            "cover": ((truth >= lo) & (truth <= hi)).tolist(), "lam_active": md.lam_active, "lam": md.lam}


# ------------------------------------------------------------------------------------------------ item 2
def half_job(args):
    tb, rep = args
    warnings.simplefilter("ignore", RuntimeWarning)
    import run_loco as R
    d = R.table_data(tb)
    allsrc = [i for i in range(len(d["cs"])) if not d["const"][i]]
    rng = np.random.default_rng([rep, 3])
    perm = rng.permutation(allsrc)
    halves = [sorted(perm[: len(perm) // 2]), sorted(perm[len(perm) // 2:])]
    out = []
    for h in halves:
        dd, dist, Ys, src = table_setup(tb, list(h))
        res = SG.stage_a(dd["basis"], Ys, dist, meta_of(tb), len(src), CFG, seed=rep, has_target=False)
        S_e = np.array([float((dd["basis"].project(Ys, t) ** 2).sum()) for t in dd["basis"].terms])
        rho = S_e / S_e.sum()
        vec = []
        for e, o in enumerate(res["opts"]):
            vec += term_readout(o, dist, len(src)).tolist() + ([float(rho[e])] if len(res["opts"]) > 1 else [])
        out.append(vec)
    return {"table": tb, "rep": rep, "h1": out[0], "h2": out[1]}


# ------------------------------------------------------------------------------------------------ item 3
def _pred_logpdf(o: SG.TermOptions, Bj: np.ndarray, dist: SG.Distances, C: int, j_pos: int) -> float:
    """log p(B_j | B_-j) under the p_A mixture of a fit on all tasks except j (j is row j_pos of dist, the target)."""
    p = np.exp(o.log_post())
    lps = []
    for pm, md in zip(p, o.modes):
        if pm <= 0:
            continue
        if md.kind == "private":
            w, k_tt = np.zeros(C), 1.0
        else:
            tm = SG.TermModel(dist.D, o.term.d, o.W, md.r, None, 0.1, n_src=C)
            Tf = tm.T(md.theta, full=True)
            w = np.linalg.solve(Tf[:C, :C], Tf[:C, C])
            k_tt = float(Tf[C, C] - Tf[:C, C] @ w)
        s2 = float(np.trace(np.linalg.solve(np.eye(C) if md.kind == "private" else
                                            SG.TermModel(dist.D, o.term.d, o.W, md.r, None, 0.1, n_src=C).T(md.theta),
                                            o.W))) / max(C * o.term.d - 2, 1)
        mu = w @ o.PY_basis
        v = max(s2 * k_tt, 1e-12)
        lps.append(math.log(pm) + float(-0.5 * (Bj.size * (SG.LOG2PI + math.log(v)) + ((Bj - mu) ** 2).sum() / v)))
    return float(logsumexp(lps))


def score_job(args):
    tb, j = args
    warnings.simplefilter("ignore", RuntimeWarning)
    import run_loco as R
    d = R.table_data(tb)
    basis = d["basis"]
    allsrc = [i for i in range(len(d["cs"])) if not d["const"][i]]
    src = [i for i in allsrc if i != j]
    Ys_all, _, _ = A.prepare_sources(d["Y"][allsrc], basis)
    Ys = Ys_all[[allsrc.index(i) for i in src]]
    yj = Ys_all[allsrc.index(j)]
    dist = CM.restrict(CM.table_distances(tb), src, j)
    meta = meta_of(tb)
    C = len(src)
    out = {}
    fits = {"seam": SG.stage_a(basis, Ys, dist, meta, C, CFG, seed=j)["opts"],
            "shared": SG.fit_shared(basis, Ys, dist, meta, C, CFG, seed=j)["opts"],
            "universal": SG.stage_a(basis, Ys, dist, meta, C, CFG, seed=j, r_set=(0,), rounds=1)["opts"]}
    for name, opts in fits.items():
        tot = 0.0
        for e, (o, t) in enumerate(zip(opts, basis.terms)):
            Phi = basis.phi(t)
            o.PY_basis = Ys @ Phi
            if name == "universal":                                  # pool only (no private, no context)
                keep = [i for i, m in enumerate(o.modes) if m.kind == "pool"]
                o = SG.TermOptions(o.term, [o.modes[i] for i in keep], np.zeros(len(keep)), o.logZ[keep], o.W, o.PY,
                                   o.prior, o.groups, o.S)
                o.PY_basis = Ys @ Phi
            # W in the orthonormal basis equals the Gram of the projections
            tot += _pred_logpdf(o, yj @ Phi, dist, C, C)
        out[name] = tot
    return {"table": tb, "j": j, **out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("--reps", type=int, default=12)
    a = ap.parse_args()
    import run_loco as R
    t0 = time.time()
    ctx = mp.get_context("fork")
    syn_jobs = [(tb, e, rep) for tb in TABLES for e, t in enumerate(R.table_data(tb)["basis"].terms)
                if t.kind == "main" for rep in range(a.reps)]
    half_jobs = [(tb, rep) for tb in ("DEOXYF", "ARYL") for rep in range(20)]
    sc_jobs = [(tb, j) for tb in TABLES for j in range(len(R.table_data(tb)["cs"])) if not R.table_data(tb)["const"][j]]
    with ctx.Pool(a.workers) as p:
        syn = p.map(synth_job, syn_jobs, chunksize=2)
        half = p.map(half_job, half_jobs, chunksize=1)
        sco = p.map(score_job, sc_jobs, chunksize=2)
    # item 1
    err = np.array([r["err"] for r in syn])
    cov = np.array([r["cover"] for r in syn], float)
    lam = np.array([r["lam_active"] for r in syn])
    hi = lam >= 10
    item1 = {"n": len(syn), "n_lam_ge_10": int(hi.sum()),
             "rmse_all": np.sqrt((err ** 2).mean(0)).tolist(),
             "rmse_lam_ge_10": np.sqrt((err[hi] ** 2).mean(0)).tolist() if hi.any() else None,
             "rmse_lam_lt_10": np.sqrt((err[~hi] ** 2).mean(0)).tolist() if (~hi).any() else None,
             "coverage_90": cov.mean(0).tolist(), "coverage_lam_ge_10": cov[hi].mean(0).tolist() if hi.any() else None}
    r1 = item1["rmse_lam_ge_10"]
    item1["pass"] = bool(r1 is not None and max(r1) <= 0.08 and all(0.85 <= c <= 0.95 for c in item1["coverage_90"]))
    # item 2
    rhos = []
    for rep in range(20):
        h1 = sum([r["h1"] for r in half if r["rep"] == rep], [])
        h2 = sum([r["h2"] for r in half if r["rep"] == rep], [])
        rhos.append(float(spearmanr(h1, h2).correlation))
    item2 = {"median_spearman": float(np.median(rhos)), "spearman": rhos, "pass": bool(np.median(rhos) >= 0.6)}
    # item 3
    per = {}
    for tb in TABLES:
        rs = [r for r in sco if r["table"] == tb]
        per[tb] = {k: float(np.sum([r[k] for r in rs])) for k in ("seam", "shared", "universal")}
        per[tb]["beats_both"] = bool(per[tb]["seam"] > per[tb]["shared"] and per[tb]["seam"] > per[tb]["universal"])
    nb = sum(v["beats_both"] for v in per.values())
    item3 = {"per_table": per, "n_tables_beating_both": nb, "pass": bool(nb >= 3)}
    gate = {"item1_synthetic": item1["pass"], "item2_split_half": item2["pass"], "item3_proper_score": item3["pass"],
            "pass": bool(item1["pass"] and item2["pass"] and item3["pass"])}
    out = {"item1": item1, "item2": item2, "item3": item3, "gate": gate, "sec": round(time.time() - t0, 1)}
    OUT_JSON.write_text(json.dumps(out, indent=1))
    L = ["# SEAM-GP atlas validity checks (spec §7.3 items 1-3, gate G5)", "",
         "Generated by `scripts/seamgp/atlas_checks.py` (method in its docstring).", "",
         f"1. Synthetic calibration ({item1['n']} worlds at the main terms' (C, d_e, G); {item1['n_lam_ge_10']} with "
         f"active learnability >= 10): RMSE of canonical (U, X, I) all {np.round(item1['rmse_all'], 3).tolist()}, "
         f"Λ ≥ 10 {np.round(item1['rmse_lam_ge_10'], 3).tolist() if item1['rmse_lam_ge_10'] else '–'}, "
         f"Λ < 10 {np.round(item1['rmse_lam_lt_10'], 3).tolist() if item1['rmse_lam_lt_10'] else '–'}; coverage of "
         f"90 % Laplace intervals {np.round(item1['coverage_90'], 2).tolist()}. Pass: {item1['pass']}.",
         f"2. Split-half reliability (T4, T5; 20 splits): median Spearman {item2['median_spearman']:.2f}. "
         f"Pass: {item2['pass']}.",
         "3. LOSO predictive log density of held-out term coordinates (sum over tasks and terms): " +
         "; ".join(f"{CM.SHORT[tb]} SEAM {v['seam']:.1f} / shared {v['shared']:.1f} / universal {v['universal']:.1f}"
                   for tb, v in per.items()) + f". SEAM best on {nb} of 5. Pass: {item3['pass']}.", "",
         f"G5: {'pass' if gate['pass'] else 'fail'} ({json.dumps(gate)})."]
    OUT_MD.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()

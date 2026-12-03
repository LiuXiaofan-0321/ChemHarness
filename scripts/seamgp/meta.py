"""SEAM-GP Stage D (spec §3.5, §8.2): hyperpriors of the hierarchy fitted leave-one-table-out on T1-T5.

For every development table t, Stage A (+ A3) on all non-constant tasks of t (all are sources; no target). The
hyperparameters of fold k are fitted on the four other tables:
  alpha_k (k in main / pair / remainder): type-II maximum likelihood of sum_{tables, terms of kind k}
      log sum_options pi_s Z_option(alpha), Laplace evidence re-evaluated at the fixed modes (the prior Hessian of the
      share block re-computed, the likelihood Hessian kept), Nelder-Mead on log alpha with a log-normal (sd 1)
      hyper-hyper prior around the starting values; the three kinds separate.
  m_class (attr / fp / desc), s0: Gaussian fit of the tables' type-II centres m_table (as class totals,
      m_g + log n_c) with an N(start, 1) hyper-hyper prior on m_class and a log-normal on s0 (floor 0.25).
  omega0: median of the tables' type-II omega (the starting omega of A3; A3 re-learns omega per target).
Two passes (modes refitted at the pass-1 hyperparameters). The fit on all five tables is the one frozen for the
holdouts. Writes runs/results/seamgp/meta_loto.json.

Usage: .venv/bin/python -I scripts/seamgp/meta.py --workers 8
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
from scipy.optimize import minimize  # noqa: E402
from scipy.special import logsumexp  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seamcommon as CM  # noqa: E402

from chemharness import arcgp as A  # noqa: E402
from chemharness import seamgp as SG  # noqa: E402

OUT_JSON = CM.OUT / "meta_loto.json"
START = SG.MetaPrior()


def table_fit(args):
    """Stage A + A3 on all tasks of one table under the hyperprior `meta` (dict). Returns the modes needed for the
    fixed-mode type-II (likelihood value / Hessian, theta, kind, r, structural prior) and the A3 outputs."""
    tb, meta_d, seed = args
    warnings.simplefilter("ignore", RuntimeWarning)
    import run_loco as R
    d = R.table_data(tb)
    basis = d["basis"]
    src = [i for i in range(len(d["cs"])) if not d["const"][i]]
    dist = CM.restrict(CM.table_distances(tb), src, None)
    Ys, _, _ = A.prepare_sources(d["Y"][src], basis)
    meta = SG.MetaPrior.from_dict(meta_d)
    res = SG.stage_a(basis, Ys, dist, meta, len(src), SG.SeamConfig(), seed=seed, has_target=False)
    terms = []
    for e, o in enumerate(res["opts"]):
        modes = []
        for md in o.modes:
            modes.append({"kind": md.kind, "r": md.r, "theta": md.theta, "lik": md.lik, "logZ": md.logZ,
                          "Hlik": md.Hlik})
        terms.append({"kind": o.term.kind, "d": o.term.d, "log_pi": o.log_pi, "modes": modes, "W": res["W"][e]})
    cls = dist.cls
    m_tot = {c: [float(res["m_table"][g] + math.log(cls.count(c))) for g in range(dist.G) if cls[g] == c]
             for c in SG.CLASSES}
    return {"table": tb, "terms": terms, "m_table": res["m_table"], "omega": res["omega"], "m_tot": m_tot,
            "G": dist.G, "C": len(src), "D": dist.D}


def _logZ_alpha(md: dict, alpha, omega: float, m: np.ndarray, tm: SG.TermModel) -> float:
    """Laplace log evidence of a stored mode under share prior alpha (fixed mode; U-block prior unchanged)."""
    if md["kind"] == "private":
        return md["logZ"]
    th = md["theta"]
    pr = SG.TermPrior(tuple(alpha), m, omega)
    na = tm.na
    a = th[:na]
    Hpa = np.zeros((na, na))
    for k in range(na):
        e = np.zeros(na)
        e[k] = 1e-4 * max(1.0, abs(a[k]))
        Hpa[k] = -(SG.log_prior_a(a + e, tm.k, alpha)[1] - SG.log_prior_a(a - e, tm.k, alpha)[1]) / (2 * e[k])
    H = md["Hlik"].copy()
    H[:na, :na] += 0.5 * (Hpa + Hpa.T)
    if tm.p > na:
        H[na:, na:] += np.eye(tm.p - na) / omega ** 2
    lam = np.maximum(np.linalg.eigvalsh(H), 1e-6)
    return md["lik"] + SG._prior_value(tm, pr, th) + 0.5 * tm.p * SG.LOG2PI - 0.5 * float(np.log(lam).sum())


def fit_hyper(fits: list, start: SG.MetaPrior) -> SG.MetaPrior:
    """Stage-D hyperparameters from table fits (see module docstring)."""
    out = SG.MetaPrior(alpha=dict(start.alpha), m_class=dict(start.m_class), s0=start.s0, omega0=start.omega0)
    # alpha per kind
    for kind in SG.KINDS:
        items = []
        for f in fits:
            m = f["m_table"]
            for t in f["terms"]:
                if t["kind"] != kind:
                    continue
                tms = {}
                for md in t["modes"]:
                    if md["kind"] != "private" and md["r"] not in tms:
                        tms[md["r"]] = SG.TermModel(f["D"], t["d"], t["W"], md["r"], None, 0.1, n_src=f["C"])
                items.append((t, tms, m, f["omega"]))
        if not items:
            continue
        la0 = np.log(np.asarray(start.alpha[kind], float))

        def obj(la):
            al = np.exp(la)
            tot = -0.5 * float(((la - la0) ** 2).sum())
            for t, tms, m, om in items:
                lz = [_logZ_alpha(md, al, om, m, tms.get(md["r"])) for md in t["modes"]]
                tot += float(logsumexp(t["log_pi"] + np.array(lz)))
            return -tot
        r = minimize(obj, la0, method="Nelder-Mead", options={"maxiter": 120, "xatol": 1e-2, "fatol": 1e-2})
        out.alpha[kind] = tuple(float(x) for x in np.exp(r.x))
    # m_class, s0 (Gaussian with hyper-hyper priors), omega0
    res2, mc = [], {}
    for c in SG.CLASSES:
        vals = [v for f in fits for v in f["m_tot"].get(c, [])]
        if not vals:
            continue
        n, s2 = len(vals), out.s0 ** 2
        mc[c] = (start.m_class[c] / 1.0 + sum(vals) / s2) / (1.0 + n / s2)
        res2 += [v - mc[c] for v in vals]
    out.m_class.update(mc)
    if res2:
        out.s0 = float(max(0.25, math.sqrt((np.sum(np.square(res2)) + 1.0) / (len(res2) + 1))))
    out.omega0 = float(np.median([f["omega"] for f in fits]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    import tables as T
    t0 = time.time()
    tabs = list(T.TABLES)
    ctx = mp.get_context("fork")
    CM.log_config({"script": "meta.py", "event": "start", "start_hyper": START.as_dict()})
    with ctx.Pool(min(a.workers, 8)) as p:
        pass1 = dict(zip(tabs, p.map(table_fit, [(tb, START.as_dict(), 0) for tb in tabs])))
    folds = {k: fit_hyper([pass1[t] for t in tabs if t != k], START) for k in tabs + ["ALL"]}
    print(f"pass 1 {time.time() - t0:.0f}s", flush=True)
    jobs = [(t, folds[k].as_dict(), 1) for k in tabs + ["ALL"] for t in tabs if t != k]
    with ctx.Pool(min(a.workers, 8)) as p:
        rs = p.map(table_fit, jobs)
    pass2 = {}
    for (t, md, _), r in zip(jobs, rs):
        pass2.setdefault(json.dumps(md, sort_keys=True), {})[t] = r
    final = {}
    for k in tabs + ["ALL"]:
        fs = pass2[json.dumps(folds[k].as_dict(), sort_keys=True)]
        final[k] = fit_hyper([fs[t] for t in tabs if t != k], folds[k])
    out = {"start": START.as_dict(), "folds": {k: v.as_dict() for k, v in final.items()},
           "pass1": {k: v.as_dict() for k, v in folds.items()},
           "per_table_pass1": {t: {"omega": pass1[t]["omega"], "m_tot": pass1[t]["m_tot"]} for t in tabs},
           "note": "fold k = hyperparameters fitted on the other development tables (used for table k's LOTO run); "
                   "ALL = fitted on all five (frozen for the holdouts)", "sec": round(time.time() - t0, 1)}
    OUT_JSON.write_text(json.dumps(out, indent=1))
    CM.log_config({"script": "meta.py", "event": "done", "folds": out["folds"]})
    for k, v in final.items():
        print(k, json.dumps(v.as_dict()))
    print(f"done {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()

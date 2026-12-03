"""Fallback-A diagnostic (spec §9, §8.5): refit LOSO for the continuous member set. For every held-out source j the
hierarchical Stage A is re-run on the other C - 1 sources (distances restricted and rescaled on them, j as the
prediction row); each outer option is matched to the refit mode of the same kind (and r) with the nearest T on the
common sources (Frobenius); the held-out means of j are the refit modes' kriging draws. Weights: decision Gibbs with
lambda = 0 (the configuration WAHl, whose lambda is fixed, so no inner replays are needed); Stage 2 from the outer fit as
in WAHl. Compared with WAHl (fixed-theta LOSO) target by target: if the refit variant recovers v3's steps, fixed-theta
leakage explains the failure of the continuous members; if not, it does not.

Usage: .venv/bin/python -I scripts/seamgp/refit_check.py --tables SUZUKI BH AMIDE --workers 7
Writes runs/results/seamgp/refit_check.json.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import json  # noqa: E402
import multiprocessing as mp  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import warnings  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seamcommon as CM  # noqa: E402
import pipeline as PL  # noqa: E402

from chemharness import arcgp as A  # noqa: E402
from chemharness import seamgp as SG  # noqa: E402

OUT_JSON = CM.OUT / "refit_check.json"


def _match(md_out: SG.Mode, T_out: np.ndarray, cands: list) -> SG.Mode | None:
    best, bd = None, np.inf
    for md, T in cands:
        dd = float(np.linalg.norm(T - T_out))
        if dd < bd:
            best, bd = md, dd
    return best


def job(args):
    tb, ti, meta_d = args
    warnings.simplefilter("ignore", RuntimeWarning)
    import run_loco as R
    import seq_eval as SE
    d = R.table_data(tb)
    basis = d["basis"]
    src = [i for i in range(len(d["cs"])) if i != ti and not d["const"][i]]
    dist = CM.restrict(CM.table_distances(tb), src, ti)
    Y = d["Y"][src]
    C = len(src)
    budget = SE.BUDGET[tb]
    cap = budget + 1
    meta = SG.MetaPrior.from_dict(meta_d)
    cfg = SG.SeamConfig()
    Ys, sigma, _ = A.prepare_sources(Y, basis)
    res = SG.stage_a(basis, Ys, dist, meta, C, cfg, seed=ti)
    opts = res["opts"]
    ms = SG.continuous_members(basis, opts, Y, cfg)
    loss_fixed = SG.member_losses(ms.held, ms.main, ms.rows, ms.Mtau(), ms.near, ms.obs, cap, ms.S)
    src_dist = SG.Distances(dist.names, dist.cls, dist.D[:, :C, :C], [], None, {})
    held = {e: ms.held[e].copy() for e in ms.main}
    MT = [x.copy() for x in ms.MT]
    for j in range(C):
        keep = [i for i in range(C) if i != j]
        dj = src_dist.restrict(keep, j)
        rj = SG.stage_a(basis, Ys[keep], dj, meta, C - 1, cfg, seed=1000 * ti + j + 1)
        for e, (o, oj) in enumerate(zip(opts, rj["opts"])):
            cands = {}
            for md in oj.modes:
                if md.kind == "private":
                    continue
                tm = SG.TermModel(dj.D, oj.term.d, oj.W, md.r, None, 0.1, n_src=C - 1)
                cands.setdefault(md.r, []).append((md, tm.T(md.theta)))
            allc = [x for v in cands.values() for x in v]
            means = []
            for md in o.modes:
                if md.kind == "private":
                    means.append(np.zeros((cfg.draws, basis.N)))
                    continue
                tmo = SG.TermModel(dist.D, o.term.d, o.W, md.r, None, 0.1, n_src=C)
                T_out = tmo.T(md.theta)[np.ix_(keep, keep)]
                mj = _match(md, T_out, cands.get(md.r, allc) or allc)
                if mj is None:
                    means.append(np.zeros((cfg.draws, basis.N)))
                    continue
                mm = mj.w @ o.PY[keep]                                   # (S_j, N)
                means.append(mm[np.minimum(np.arange(cfg.draws), len(mm) - 1)])
            means = np.stack(means)                                       # (k, S, N)
            if e in ms.main:
                held[e][:, :, j] = means
            else:
                k = ms.inter.index(e)
                lp = oj.log_post()
                pv = np.array([m.kind == "private" for m in oj.modes])
                p = np.where(pv, 0.0, np.exp(lp))
                p = p / p.sum() if p.sum() > 0 else p
                mt = np.zeros(basis.N)
                for pm, md in zip(p, oj.modes):
                    if pm > 0:
                        mt = mt + pm * (md.w @ o.PY[keep]).mean(0)
                MT[k][j] = mt
    Mt = np.einsum("ti,ink->tnk", ms.taus, np.stack(MT)) if ms.inter else ms.Mtau()
    loss_refit = SG.member_losses(held, ms.main, ms.rows, Mt, ms.near, ms.obs, cap, ms.S)
    t = d["cs"][ti]
    srcobj = SG.StageTwoSource(basis, PL.ARC_CFG, res["PY"], sigma)
    c = SG.shapley_config((1, 1, 1, 0))
    out = {"table": tb, "ti": ti, "target": t.name}
    for name, loss in (("fixed", loss_fixed), ("refit", loss_refit)):
        lw, eta = SG.weights_for(ms, loss, c, 0.0)
        plan = SG.plan_from(ms, lw, c.cap)
        tm = A.TargetModel(srcobj, d["idx"][ti], plan=plan)
        st, _, _ = PL.run_campaigns(tm, PL.ARC_CFG, t.y, t.rel, budget, SE.SEEDS[tb], SE.steps)
        pw = np.exp(lw - lw.max())
        pw /= pw.sum()
        out[name] = {"steps": float(np.mean(st)), "per_seed": st, "walk": PL.zero_shot_walk(tm, t.rel, budget),
                     "min_mean_walk": float(loss.min() / ms.n * (cap - 1) + 1),
                     "mean_walk_w": float(pw @ loss / ms.n * (cap - 1) + 1), "ess": float(1 / np.sum(pw ** 2))}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("--tables", nargs="+", default=["SUZUKI", "BH", "AMIDE"])
    ap.add_argument("--out", default=str(OUT_JSON))
    a = ap.parse_args()
    import run_loco as R
    meta = json.loads((CM.OUT / "meta_loto.json").read_text())["folds"]
    jobs = [(tb, i, meta[tb]) for tb in a.tables for i in range(len(R.table_data(tb)["cs"]))]
    CM.log_config({"script": "refit_check.py", "event": "start", "tables": a.tables})
    t0 = time.time()
    with mp.get_context("fork").Pool(a.workers) as p:
        rows = p.map(job, jobs, chunksize=1)
    dev = {(json.loads(x)["table"], json.loads(x)["ti"]): json.loads(x)
           for x in (CM.OUT / "dev_rows.jsonl").read_text().splitlines()}
    summ = {}
    for tb in a.tables:
        rs = [r for r in rows if r["table"] == tb]
        f = np.array([r["fixed"]["steps"] for r in rs])
        rf = np.array([r["refit"]["steps"] for r in rs])
        v3 = np.array([dev[(tb, r["ti"])]["res"]["Wahl"]["steps"] for r in rs])
        wahl = np.array([dev[(tb, r["ti"])]["res"]["WAHl"]["steps"] for r in rs])
        summ[tb] = {"n": len(rs), "fixed_theta": float(f.mean()), "refit": float(rf.mean()), "v3": float(v3.mean()),
                    "WAHl_dev_rows": float(wahl.mean()), "fixed_equals_dev_rows": int((f == wahl).sum()),
                    "refit_minus_fixed": float((rf - f).mean()), "refit_minus_v3": float((rf - v3).mean()),
                    "min_mean_walk_fixed": float(np.mean([r["fixed"]["min_mean_walk"] for r in rs])),
                    "min_mean_walk_refit": float(np.mean([r["refit"]["min_mean_walk"] for r in rs])),
                    "mean_walk_w_fixed": float(np.mean([r["fixed"]["mean_walk_w"] for r in rs])),
                    "mean_walk_w_refit": float(np.mean([r["refit"]["mean_walk_w"] for r in rs]))}
    Path(a.out).write_text(json.dumps({"summary": summ, "rows": rows, "sec": round(time.time() - t0, 1)}, indent=1))
    CM.log_config({"script": "refit_check.py", "event": "done", "summary": summ})
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()

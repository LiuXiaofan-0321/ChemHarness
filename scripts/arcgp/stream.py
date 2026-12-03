"""Task-stream protocol for ARC-GP v3 on the development tables T1-T5 (SYNTHESIS §4.3, DIAGNOSIS_v2 §6.5; tests the
claim of SYNTHESIS Theorem 2: a structural prior from LLM role votes is worth completed tasks when few are available and
costs little when many are).

Protocol
  tasks     the non-constant tasks of a table; 20 fixed random orders per table (rng seeded by table and order index)
  stream    for k in K = (1, 2, 3, 4, 6, 8): sources = the first k tasks of the order, target = task k + 1
  arms      v3        preset('v3') (frozen), no LLM prior
            v3_llm    preset('v3') + inclusion-tilt prior from the pooled role votes of 3 LLMs
                      (runs/results/mech_role/llm_roles/*__<T>.json, no new calls); rho = the leave-one-table-out
                      empirical-Bayes value stored in dev_v3.json (fitted on the other four tables' full data)
            corners   uniform, flat, data, tanimoto (data-only ARC-GP corners, gated transfer form, ridge Stage 2,
                      relative observations -- exactly the recorded heuristic arms; arcgp.Corner)
            rgpe, mtgp  scripts/mech_role/transfer_bo.py, primary settings, sources = the k stream sources
  k = 1     v3's decision weights need >= 2 held-out sources (nested leave-one-source-out). With n = 0 held-out
            sources the Gibbs weights equal the prior; we run the frozen evidence model preset('v2', gate='none'),
            whose posterior with one source also equals the prior (every attribute / similarity kernel is
            unidentifiable on one source and is dropped), for both v3 and v3_llm. With k <= 2 no attribute kernel is
            identifiable (on two sources it equals 11^T or I), so attribute votes cannot act; 'none' votes still tilt
            pool against private (q(pool) = share of 'none'), which is the only channel of the prior at k = 1, 2.
  metric    steps to the first relative response >= 0.95 on the target (seq_eval.steps, budget seq_eval.BUDGET),
            mean over seq_eval.SEEDS tie-break seeds; paired over (order, k)
  structure evidence-preferred support per main term = the MAP support of the Stage-1 evidence posterior fitted on all
            tasks of the table (v2 lattice, size prior, no LLM). Reported per k: mean over main terms of the posterior
            mass on it (Stage-1 evidence posterior, i.e. Theorem 2's object, with and without the tilt; and v3's Gibbs
            marginal), and the share of main terms whose evidence-preferred support is identifiable from k sources.
  tests     d = v3_llm - v3 per k (steps; log mass), bootstrap over orders within a table (4000) and over (table, order)
            pooled; Theorem 2 predicts d < 0 at small k and d -> 0 at large k.

Usage: .venv/bin/python -I scripts/arcgp/stream.py run --workers 8 [--tables ...] [--orders 20]
       .venv/bin/python -I scripts/arcgp/stream.py report
Writes runs/results/arcgp/stream.json, stream.md, stream_curve.png (raw rows in stream_raw.json).
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import json
import multiprocessing as mp
import sys
import time
import warnings
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "mech_role"))
sys.path.insert(0, str(ROOT / "scripts" / "arcgp"))
import kernel as KR  # noqa: E402
import run_loco as R  # noqa: E402
import seq_eval as SE  # noqa: E402
import tables as T  # noqa: E402
import transfer_bo as TB  # noqa: E402

from chemharness import arcgp as A  # noqa: E402

OUT = ROOT / "runs" / "results" / "arcgp"
OUT_JSON, OUT_MD, OUT_PNG, RAW = OUT / "stream.json", OUT / "stream.md", OUT / "stream_curve.png", OUT / "stream_raw.json"
ROLES = T.OUT / "llm_roles"
KS = (1, 2, 3, 4, 6, 8)
N_ORDERS = 20
ARMS = ("v3", "v3_llm", "uniform", "flat", "data", "tanimoto", "rgpe", "mtgp")
SHORT = R.SHORT


# ------------------------------------------------------------------------------------------------ setup
def tasks(tb: str) -> list:
    d = R.table_data(tb)
    return [i for i in range(len(d["cs"])) if not d["const"][i]]


def orders(tb: str, n_orders: int) -> list:
    tk = tasks(tb)
    ti = list(T.TABLES).index(tb)
    return [np.random.default_rng([2026, ti, o]).permutation(tk).tolist() for o in range(n_orders)]


def preferred(tb: str) -> dict:
    """Evidence-preferred support per main term: MAP of the Stage-1 evidence posterior on all non-constant tasks."""
    d = R.table_data(tb)
    tk = tasks(tb)
    arc = A.ARCGP(d["basis"], A.preset("v2", gate="none")).fit(d["Y"][tk], d["D"].restrict(tk))
    return {f.term.name: {"map": max(f.posterior_dict(), key=f.posterior_dict().get),
                          "p": max(f.posterior_dict().values())} for f in arc.fits if f.term.kind == "main"}


def rho_llm(tb: str) -> float:
    d = json.loads((OUT / "dev_v3.json").read_text())
    return float(d.get("rho_eb", {}).get(tb, {}).get("rho", 0.25))


_PREF: dict = {}


# ------------------------------------------------------------------------------------------------ arms
def arc_campaigns(tm, acq, y, rel, budget, seeds):
    Na = len(y)
    cache, st = {}, []
    for s in range(seeds):
        order = np.random.default_rng(s).permutation(Na)
        meas = []
        for _ in range(min(budget, Na)):
            k = tuple(meas)
            if k not in cache:
                cache[k] = A.acquire(tm, meas, y[meas], acq)
            meas.append(TB.pick(cache[k], meas, order))
        st.append(SE.steps(rel[meas], budget))
    return st


def structure_mass(arc, pref: dict) -> dict:
    ev, gb = [], []
    present = []
    for f in arc.fits:
        if f.term.kind != "main":
            continue
        h = pref[f.term.name]["map"]
        pd_ = f.posterior_dict()
        ev.append(pd_.get(h, 0.0))
        present.append(h in pd_)
        if arc.decision is not None:
            gb.append(arc.decision["marginals"][f.term.name].get(h, 0.0))
    out = {"evidence": float(np.mean(ev)), "identifiable": float(np.mean(present))}
    if gb:
        out["gibbs"] = float(np.mean(gb))
    return out


def corner_specs(tb: str, cs):
    attrs = tuple(T.ATTRS[tb])
    out = {"uniform": (A.corner_spec("uniform"), None), "flat": (A.corner_spec("flat", attrs=attrs), None),
           "data": (A.corner_spec("data", attrs=attrs), None)}
    out["tanimoto"] = (A.corner_spec("similarity"), KR.tanimoto_matrices(cs)[0])
    return out


def tbo(tb, srcs_i, ti, budget, seeds):
    """RGPE and MTGP as transfer_bo.job / run_holdout.tbo_job, with the stream's sources only."""
    cs = T.load(tb)
    TB.SRC_T = TB.SRC[tb]
    TB.K_MTGP, TB.RANK, TB.DILUTION = 5, 1, "v4"
    G = TB.GRIDS[tb]
    t = cs[ti]
    srcs = [cs[i].name for i in srcs_i]
    tidx = np.array([G["pos"][x] for x in t.cands])
    codes = G["codes"]
    rel = t.rel
    out = {}
    cache, st = {}, []
    for s in range(seeds):
        pk, _ = TB.run_rgpe(t, srcs, tidx, codes, budget, s, cache)
        st.append(SE.steps(rel[pk], budget))
    out["rgpe"] = st
    ell = np.median(np.array([TB.SRC_T[s]["ell"] for s in srcs]), 0)
    Kx = np.exp(-np.tensordot(1 / ell, TB.hamming(codes, codes), 1))
    lx, Qx = np.linalg.eigh(Kx)
    lx = np.maximum(lx, 0.0)
    YS = np.array([TB.SRC_T[s]["ys"] for s in srcs]).T
    if len(srcs) > 1:
        with np.errstate(invalid="ignore", divide="ignore"):
            Cm = np.corrcoef(YS.T)
        np.fill_diagonal(Cm, np.nan)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            cen = np.nanmean(np.where(np.isfinite(Cm), Cm, np.nan), 1)
        central = np.argsort(-np.where(np.isfinite(cen), cen, -np.inf), kind="stable").tolist()
    else:
        central = [0]
    cache, st = {}, []
    for s in range(seeds):
        pk, _ = TB.run_mtgp(t, srcs, tidx, Qx, lx, YS, central, budget, s, cache)
        st.append(SE.steps(rel[pk], budget))
    out["mtgp"] = st
    return out


def job(args):
    tb, o, k, order = args
    warnings.simplefilter("ignore")
    t0 = time.time()
    d = R.table_data(tb)
    cs, basis = d["cs"], d["basis"]
    src, ti = list(order[:k]), int(order[k])
    t = cs[ti]
    budget, seeds = SE.BUDGET[tb], SE.SEEDS[tb]
    Dt = d["D"].restrict(src, ti)
    Y = d["Y"][src]
    avail = d["idx"][ti]
    y, rel = t.y, t.rel
    pref = _PREF[tb]
    rec = {"table": tb, "order": o, "k": k, "target": t.name, "sources": [cs[i].name for i in src], "steps": {},
           "mass": {}, "kernels": [n for n in Dt.names if n not in ("0", "I")]}
    votes = A.load_role_votes(tb, ROLES)
    rho = rho_llm(tb)
    held = A.nested_loso(Y, basis, Dt, A.preset("v2")) if k >= 2 else None
    for arm in ("v3", "v3_llm"):
        kw = {"votes": votes, "rho": rho} if arm == "v3_llm" else {}
        cfg = A.preset("v3") if k >= 2 else A.preset("v2", gate="none")
        arc = A.ARCGP(basis, cfg).fit(Y, Dt, walk_cap=budget + 1, held=held, **kw)
        rec["steps"][arm] = arc_campaigns(arc.target_model(avail), cfg.acquisition, y, rel, budget, seeds)
        rec["mass"][arm] = structure_mass(arc, pref)
    attrs = {a: [c.attrs[a] for c in cs] for a in T.ATTRS[tb]}
    for name, (spec, sim) in corner_specs(tb, cs).items():
        spec = A.CornerSpec(**{**spec.__dict__, "form": "gate" if basis.m > 1 else "main"})
        co = A.Corner(spec, basis, d["Y"], attrs, sim, d["idx"])
        prior, _, _ = co.target_prior(ti, src)
        rec["steps"][name] = [SE.steps(rel[co.campaign(ti, src, rel, budget, s, prior)], budget) for s in range(seeds)]
    rec["steps"].update(tbo(tb, src, ti, budget, seeds))
    rec["steps"] = {a: float(np.mean(v)) for a, v in rec["steps"].items()}
    rec["sec"] = round(time.time() - t0, 1)
    return rec


# ------------------------------------------------------------------------------------------------ summary
def boot(v, rng, nb=4000):
    v = np.asarray(v, float)
    idx = rng.integers(0, len(v), (nb, len(v)))
    m = v[idx].mean(1)
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def boot_cluster(v, groups, rng, nb=4000):
    """Bootstrap of the mean over clusters (resample orders; each order contributes its mean)."""
    keys = sorted(set(groups))
    g = np.array([np.mean([x for x, gg in zip(v, groups) if gg == kk]) for kk in keys])
    return boot(g, rng, nb)


def summarise(rows: list) -> dict:
    rng = np.random.default_rng(0)
    out = {"tables": {}, "pooled": {}, "preferred": {tb: _PREF.get(tb) for tb in sorted({r["table"] for r in rows})}}
    tbs = [tb for tb in T.TABLES if any(r["table"] == tb for r in rows)]
    for tb in tbs + ["pooled"]:
        rs_tb = [r for r in rows if (tb == "pooled" or r["table"] == tb)]
        res = {}
        for k in KS:
            rs = [r for r in rs_tb if r["k"] == k]
            if not rs:
                continue
            grp = [(r["table"], r["order"]) for r in rs]
            e = {"n": len(rs), "steps": {}, "d_llm": {}, "mass": {}}
            for a in ARMS:
                v = [r["steps"][a] for r in rs]
                e["steps"][a] = {"mean": float(np.mean(v)), "ci": boot_cluster(v, grp, rng)}
            dd = [r["steps"]["v3_llm"] - r["steps"]["v3"] for r in rs]
            e["d_llm"]["steps"] = {"d": float(np.mean(dd)), "ci": boot_cluster(dd, grp, rng),
                                   "n_fewer": int(sum(x < 0 for x in dd)), "n_more": int(sum(x > 0 for x in dd))}
            for a in ("rgpe", "mtgp", "uniform", "data"):
                dd2 = [r["steps"]["v3"] - r["steps"][a] for r in rs]
                e.setdefault("d_v3", {})[a] = {"d": float(np.mean(dd2)), "ci": boot_cluster(dd2, grp, rng)}
            for a in ("v3", "v3_llm"):
                ev = [r["mass"][a]["evidence"] for r in rs]
                gb = [r["mass"][a].get("gibbs", np.nan) for r in rs]
                e["mass"][a] = {"evidence": float(np.mean(ev)), "evidence_ci": boot_cluster(ev, grp, rng),
                                "gibbs": float(np.nanmean(gb)) if np.isfinite(gb).any() else float("nan")}
            dm = [np.log(max(r["mass"]["v3_llm"]["evidence"], 1e-12)) - np.log(max(r["mass"]["v3"]["evidence"], 1e-12))
                  for r in rs]
            e["d_llm"]["log_mass"] = {"d": float(np.mean(dm)), "ci": boot_cluster(dm, grp, rng)}
            e["identifiable"] = float(np.mean([r["mass"]["v3"]["identifiable"] for r in rs]))
            e["n_attr_kernels"] = float(np.mean([sum(n.startswith("a:") for n in r["kernels"]) for r in rs]))
            res[f"k{k}"] = e
        (out["pooled"] if tb == "pooled" else out["tables"]).update({tb: res} if tb != "pooled" else res)
    return out


def _f(e):
    return f"{e['mean']:.2f} [{e['ci'][0]:.2f}, {e['ci'][1]:.2f}]"


def _d(e):
    return f"{e['d']:+.2f} [{e['ci'][0]:+.2f}, {e['ci'][1]:+.2f}]"


def write_md(res: dict):
    L = ["# Task stream on T1-T5: value of the LLM structural prior vs number of completed tasks", "",
         "Generated by `scripts/arcgp/stream.py` (protocol in its docstring). 20 fixed random task orders per table; "
         "after k completed tasks the next one is the target. Steps to 95% (lower is better), mean over orders "
         "(and tie-break seeds); 95% CIs by bootstrap over orders (pooled: over (table, order)). The LLM prior is the "
         "inclusion tilt of the frozen v3 with rho from leave-one-table-out empirical Bayes (dev_v3.json): " +
         ", ".join(f"{SHORT[tb]} {rho_llm(tb):.2f}" for tb in T.TABLES) + ".", ""]
    pref = res["summary"]["preferred"]
    L += ["Evidence-preferred supports (all tasks, no LLM): " + "; ".join(
        f"{SHORT[tb]} " + ", ".join(f"{t}={v['map']} ({v['p']:.2f})" for t, v in p.items()) for tb, p in pref.items() if p),
        ""]
    blocks = [("pooled", res["summary"]["pooled"])] + list(res["summary"]["tables"].items())
    for tb, e in blocks:
        L += [f"## {'Pooled over tables' if tb == 'pooled' else SHORT[tb] + ' ' + tb}", "",
              "| k | " + " | ".join(ARMS) + " | v3_llm - v3 (steps) | v3_llm - v3 (log mass) | mass on pref. "
              "(v3 / v3_llm; Gibbs v3 / v3_llm) | pref. identifiable | attr. kernels |",
              "|---|" + "---|" * (len(ARMS) + 5)]
        for kk, x in e.items():
            L.append(f"| {kk[1:]} | " + " | ".join(_f(x["steps"][a]) for a in ARMS) +
                     f" | {_d(x['d_llm']['steps'])} | {_d(x['d_llm']['log_mass'])} | "
                     f"{x['mass']['v3']['evidence']:.2f} / {x['mass']['v3_llm']['evidence']:.2f}; "
                     f"{x['mass']['v3']['gibbs']:.2f} / {x['mass']['v3_llm']['gibbs']:.2f} | "
                     f"{x['identifiable']:.2f} | {x['n_attr_kernels']:.1f} |")
        L.append("")
    L += ["## v3 minus baselines (pooled)", "", "| k | " + " | ".join(f"v3 - {a}" for a in ("rgpe", "mtgp", "uniform", "data")) + " |",
          "|---|---|---|---|---|"]
    for kk, x in res["summary"]["pooled"].items():
        L.append(f"| {kk[1:]} | " + " | ".join(_d(x["d_v3"][a]) for a in ("rgpe", "mtgp", "uniform", "data")) + " |")
    if res.get("reading"):
        L += ["", "## Reading", ""] + [f"- {x}" for x in res["reading"]]
    OUT_MD.write_text("\n".join(L) + "\n")


def plot(res: dict):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    # validated reference categorical palette (dataviz skill), fixed slot per entity; stream.md tables = table view
    pal = {"v3": "#2a78d6", "v3_llm": "#eb6834", "uniform": "#e34948", "flat": "#eda100", "data": "#1baf7a",
           "tanimoto": "#e87ba4", "rgpe": "#008300", "mtgp": "#6250d6"}
    ink, muted = "#0b0b0b", "#52514e"
    plt.rcParams.update({"axes.edgecolor": muted, "xtick.color": muted, "ytick.color": muted,
                         "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})
    P = res["summary"]["pooled"]
    ks = [int(k[1:]) for k in P]
    fig, ax = plt.subplots(1, 3, figsize=(16, 5))
    a_ = ax[0]
    for arm in ARMS:
        a_.plot(ks, [P[f"k{k}"]["steps"][arm]["mean"] for k in ks], marker="o", ms=3.5, color=pal[arm],
                lw=2.4 if arm.startswith("v3") else 1.0, label=arm)
    for arm in ("v3", "v3_llm"):
        a_.fill_between(ks, [P[f"k{k}"]["steps"][arm]["ci"][0] for k in ks],
                        [P[f"k{k}"]["steps"][arm]["ci"][1] for k in ks], color=pal[arm], alpha=0.10)
    a_.set_title("steps to 95% on the next task (pooled T1-T5, 100 orders)")
    a_.set_xlabel("completed source tasks k")
    a_.set_ylabel("steps to 95%")
    a_.legend(fontsize=7, frameon=False, ncol=2, loc="upper right")
    b_ = ax[1]
    for tb, e in res["summary"]["tables"].items():
        y = [e[f"k{k}"]["d_llm"]["steps"]["d"] for k in ks]
        b_.plot(ks, y, color=muted, lw=0.8, alpha=0.7)
        b_.annotate(SHORT[tb], (ks[-1], y[-1]), xytext=(4, 0), textcoords="offset points", fontsize=7, color=muted,
                    va="center")
    d = [P[f"k{k}"]["d_llm"]["steps"] for k in ks]
    b_.plot(ks, [x["d"] for x in d], marker="o", ms=4, color=pal["v3_llm"], lw=2.4, label="pooled (95% CI)")
    b_.fill_between(ks, [x["ci"][0] for x in d], [x["ci"][1] for x in d], color=pal["v3_llm"], alpha=0.15)
    b_.axhline(0, color=ink, lw=0.7)
    b_.set_title("value of the LLM prior: v3_llm - v3 (steps; < 0 = prior helps)")
    b_.set_xlabel("completed source tasks k")
    b_.set_ylabel("paired difference in steps")
    b_.legend(fontsize=8, frameon=False, loc="lower right")
    c_ = ax[2]
    for arm in ("v3", "v3_llm"):
        c_.plot(ks, [P[f"k{k}"]["mass"][arm]["evidence"] for k in ks], marker="o", ms=4, color=pal[arm], lw=2.0,
                label=f"{arm}: Stage-1 posterior mass")
    c_.plot(ks, [P[f"k{k}"]["identifiable"] for k in ks], ls="--", color=muted, lw=1.2,
            label="share of terms with the preferred support identifiable")
    c_.set_ylim(0, 1.02)
    c_.set_title("mass on the evidence-preferred support (pooled)")
    c_.set_xlabel("completed source tasks k")
    c_.set_ylabel("probability / share")
    c_.legend(fontsize=7, frameon=False, loc="upper left")
    for x in ax:
        x.set_xticks(ks)
        x.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUT_PNG, dpi=150)
    plt.close(fig)


# ------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("run", "report", "smoke"))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--tables", nargs="+", default=list(T.TABLES))
    ap.add_argument("--orders", type=int, default=N_ORDERS)
    a = ap.parse_args()
    warnings.simplefilter("ignore")
    for tb in T.TABLES:
        _PREF[tb] = preferred(tb)
    if a.cmd == "report":
        res = json.loads(OUT_JSON.read_text())
        rows = json.loads(RAW.read_text())
        res["summary"] = summarise(rows)
        res["protocol"] = __doc__
        OUT_JSON.write_text(json.dumps(res, indent=1, default=str))
        write_md(res)
        plot(res)
        return
    ctx = mp.get_context("fork")
    rows = json.loads(RAW.read_text()) if (RAW.exists() and a.cmd == "run") else []
    done = {(r["table"], r["order"], r["k"]) for r in rows}
    for tb in a.tables:
        t0 = time.time()
        cs = T.load(tb)
        TB.GRIDS[tb] = TB.build_grid(cs)
        with ctx.Pool(a.workers) as p:
            TB.SRC[tb] = dict(p.map(TB.fit_source, [(tb, i) for i in range(len(cs))], chunksize=1))
        ords = orders(tb, a.orders)
        jobs = [(tb, o, k, ords[o]) for o in range(len(ords)) for k in KS if (tb, o, k) not in done and k < len(ords[o])]
        if a.cmd == "smoke":
            jobs = jobs[:2] + [j for j in jobs if j[2] == 8][:1]
            for j in jobs:
                print(job(j))
            return
        with ctx.Pool(a.workers) as p:
            new = p.map(job, jobs, chunksize=1)
        rows += new
        RAW.write_text(json.dumps(rows))
        print(f"[stream] {tb}: {len(new)} configs, {time.time() - t0:.0f}s", flush=True)
    res = {"protocol": __doc__, "ks": KS, "orders": a.orders, "rho": {tb: rho_llm(tb) for tb in T.TABLES},
           "summary": summarise(rows), "finished": time.strftime("%Y-%m-%d %H:%M:%S")}
    OUT_JSON.write_text(json.dumps(res, indent=1, default=str))
    write_md(res)
    plot(res)
    print("STAGE stream-done", flush=True)


if __name__ == "__main__":
    main()

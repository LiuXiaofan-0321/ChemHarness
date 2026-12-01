"""Brainstorm B v6, experiment 2b: does LLM attribute-VALUE similarity help when the target's attribute value
was never seen in any source campaign (Suzuki holdouts lg / nu, BH holdouts hal / arene)?

Same additive axis-wise prior and budgeted search as cast_eval (search_static, 10 tie-break seeds, gamma by
leave-one-source-out on the sources only via cast_eval.calibrate_gamma). New arms per (model, variant) of the
value-similarity elicitation (elicit_valsim.py, 3 samples averaged):
  vs       score_a(t,s) = sum_q imp_aq * sim_aq(t_q, s_q) / sum_q imp_aq    (LLM importance x LLM value similarity)
  vs_id    same importances, identity value similarity (ablation: removes the value-similarity information)
  ds_vs    data_struct regression (importance learned from completed campaigns) with LLM value similarity
           as soft agreement features instead of 0/1 agreement (BH 'ring' stays 0/1)
Reference arms (identical code to cast_eval): uniform, data_struct, rule, dft, dft_rule, tanimoto, oracle, and the
cached glm-4.7 pairwise llm / llm_struct arms. No LLM calls.
Usage: .venv/bin/python -I scripts/brainstorm_B/valsim_eval.py --tables SUZUKI BH --seeds 10
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hte_data as H  # noqa: E402
import headroom as HR  # noqa: E402
import cast_eval as C  # noqa: E402

OUT = C.OUT
TAG = "_v6"
VS_MODELS = ("glm-4.7", "glm-4.5-air")
VARIANTS = ("named", "masked")
CACHED_LLM = (("glm-4.7", "named"), ("glm-4.7", "masked"))
HOLDOUTS = {"SUZUKI": ["loco", "lg", "nu"], "BH": ["loco", "hal", "arene"]}

# memoise axis profiles (pure function of the campaign; speeds up the unchanged cast_eval/headroom code)
_orig_profile = HR.axis_profile
_PROF = {}


def _profile(c):
    key = (c.table, c.id)
    if key not in _PROF:
        _PROF[key] = _orig_profile(c)
    return _PROF[key]


HR.axis_profile = _profile
C.axis_profile = _profile


def load_valsim(model, variant, table):
    fp = OUT / "valsim" / f"{model}__{variant}__{table}.json"
    if not fp.exists():
        return None
    d = json.loads(fp.read_text())
    out = {}
    for axis, samples in d["samples"].items():
        ok = [s["parsed"] for s in samples.values() if s["parsed"]]
        if not ok:
            return None
        out[axis] = {}
        for q in d["attrs"]:
            imp = float(np.mean([p[q]["importance"] for p in ok]))
            sim = {}
            for pk in ok[0][q]["sim"]:
                a, b = pk.split("|", 1)
                v = float(np.mean([p[q]["sim"][pk] for p in ok]))
                sim[(a, b)] = sim[(b, a)] = v
            out[axis][q] = {"imp": imp, "sim": sim}
    return {"attrs": d["attrs"], "axes": out}


def vsim(VS, axis, q, a, b):
    return 1.0 if a == b else VS["axes"][axis][q]["sim"][(a, b)]


def vs_scores(VS, t, sources, identity=False):
    out = {}
    for a in t.axes:
        qs = VS["attrs"]
        w = np.array([VS["axes"][a][q]["imp"] for q in qs])
        if w.sum() <= 0:
            out[a] = np.ones(len(sources))
            continue
        sc = []
        for s in sources:
            agree = np.array([(1.0 if t.context[q] == s.context[q] else 0.0) if identity
                              else vsim(VS, a, q, t.context[q], s.context[q]) for q in qs])
            sc.append(float((w * agree).sum() / w.sum()))
        out[a] = np.array(sc)
    return out


def ds_vs_scores(VS, t, sources):
    """cast_eval.data_struct_scores with LLM value similarity as soft agreement features."""
    attrs = C.ATTRS[t.table]
    k = len(sources)
    profs = [HR.axis_profile(s) for s in sources]

    def feat(x, y, a):
        return [1.0] + [vsim(VS, a, q, x.context[q], y.context[q]) if q in VS["attrs"]
                        else (1.0 if x.context[q] == y.context[q] else 0.0) for q in attrs]
    out = {}
    for a in t.axes:
        if k < 3:
            out[a] = np.ones(k)
            continue
        X, y = [], []
        for i in range(k):
            for j in range(i + 1, k):
                lv = sorted(set(profs[i][a]) & set(profs[j][a]))
                if len(lv) < 3:
                    continue
                r = spearmanr([profs[i][a][v] for v in lv], [profs[j][a][v] for v in lv]).statistic
                X.append(feat(sources[i], sources[j], a))
                y.append(0.0 if np.isnan(r) else r)
        X, y = np.array(X), np.array(y)
        beta = np.linalg.solve(X.T @ X + 0.1 * np.eye(X.shape[1]), X.T @ y)
        f = np.array([feat(t, s, a) for s in sources])
        out[a] = np.clip(f @ beta, 0.0, 1.0)
    return out


def dft_all(tt, SS):
    d = C.dft_sim(tt, SS)
    m = np.mean(list(d.values()), axis=0)
    return {a: m for a in tt.axes}


def dft_ruled(tt, SS):
    d = C.dft_sim(tt, SS)
    if tt.table == "SUZUKI":
        return {"ligand": d["electrophile"], "base": d["nucleophile"], "solvent": d["nucleophile"]}
    return {a: d["aryl_halide"] for a in tt.axes}


_CTX = {}


def setup(tables):
    for tb in tables:
        cs = H.suzuki_campaigns() if tb == "SUZUKI" else H.bh_campaigns()
        sims = {(m, v): C.load_llm_sim(m, v, tb) for m, v in CACHED_LLM}
        structs = {(m, v): C.load_struct(m, v, tb) for m, v in CACHED_LLM}
        vss = {(m, v): load_valsim(m, v, tb) for m in VS_MODELS for v in VARIANTS}
        _CTX[tb] = {"cs": cs, "sims": {k: x for k, x in sims.items() if x is not None},
                    "structs": {k: x for k, x in structs.items() if x is not None},
                    "vss": {k: x for k, x in vss.items() if x is not None}}


def run_job(args):
    tb, ho, ti, seeds = args
    ctx = _CTX[tb]
    cs = ctx["cs"]
    t = cs[ti]
    S = C.sources_for(t, cs, ho)
    n = len(S)
    Phi, _ = H.onehot(t)
    W, gam = {}, {}
    W["uniform"] = {a: HR.uniform(n) for a in t.axes}
    W["rule"] = C.rule_weights(t, S)
    W["oracle"] = HR.oracle_axis_weights(t, S)
    fns = {"data_struct": C.data_struct_scores,
           "tanimoto": lambda tt, SS: {a: C.fingerprint_sim(tt, SS) for a in tt.axes},
           "dft": dft_all, "dft_rule": dft_ruled}
    for (m, v), sim in ctx["sims"].items():
        fns[f"llm|{m}|{v}"] = lambda tt, SS, sim=sim: C.llm_scores(sim, tt, SS)
    for (m, v), st in ctx["structs"].items():
        fns[f"llm_struct|{m}|{v}"] = lambda tt, SS, st=st: C.struct_scores(st, tt, SS)
    for (m, v), VS in ctx["vss"].items():
        fns[f"vs|{m}|{v}"] = lambda tt, SS, VS=VS: vs_scores(VS, tt, SS)
        fns[f"vs_id|{m}|{v}"] = lambda tt, SS, VS=VS: vs_scores(VS, tt, SS, identity=True)
        fns[f"ds_vs|{m}|{v}"] = lambda tt, SS, VS=VS: ds_vs_scores(VS, tt, SS)
    for name, fn in fns.items():
        g = C.calibrate_gamma(fn, S)
        gam[name] = g
        W[name] = {a: C.power_weights(x, g) for a, x in fn(t, S).items()}
    per, diag, wts = {}, {}, {}
    for name, w in W.items():
        p = HR.additive_prior(t, S, w)
        rs = [C.search_static(t.rel, p, Phi, sd) for sd in range(seeds)]
        per[name] = {m: float(np.mean([r[m] for r in rs])) for m in rs[0]}
        diag[name] = {"spearman": float(spearmanr(p, t.rel).statistic) if p.std() > 0 else 0.0, "top1": HR.top1(p, t.rel)}
        wts[name] = {a: [round(float(x), 4) for x in w[a]] for a in t.axes}
    return tb, ho, t.id, {"per": per, "diag": diag, "gamma": gam, "sources": [s.id for s in S], "weights": wts}


def aggregate(rows: dict) -> dict:
    """rows: cid -> result; returns arm -> metrics with campaign bootstrap and paired deltas."""
    cids = sorted(rows)
    arms = list(rows[cids[0]]["per"])
    agg = {}
    for arm in arms:
        a = {"steps": HR.boot([rows[c]["per"][arm]["steps"] for c in cids]),
             "reached": HR.boot([rows[c]["per"][arm]["reached"] for c in cids]),
             "best5": HR.boot([rows[c]["per"][arm]["best5"] for c in cids]),
             "prior_top1": HR.boot([rows[c]["diag"][arm]["top1"] for c in cids]),
             "prior_spearman": HR.boot([rows[c]["diag"][arm]["spearman"] for c in cids])}
        refs = ["uniform", "data_struct", "dft_rule", "rule"]
        parts = arm.split("|")
        if parts[0] in ("vs", "ds_vs") and len(parts) == 3:
            refs.append(f"vs_id|{parts[1]}|{parts[2]}")
        for r in refs:
            if r != arm and r in rows[cids[0]]["per"]:
                a[f"d_vs_{r}"] = HR.boot([rows[c]["per"][arm]["steps"] - rows[c]["per"][r]["steps"] for c in cids])
        agg[arm] = a
    return agg


def fmt(b, sign=False):
    s = "+" if sign else ""
    return f"{b['mean']:{s}.2f} [{b['lo']:{s}.1f}, {b['hi']:{s}.1f}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables", nargs="+", default=["SUZUKI", "BH"])
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    setup(args.tables)
    for tb in args.tables:
        print(f"{tb}: value-sim files {sorted('|'.join(k) for k in _CTX[tb]['vss'])}", flush=True)
    jobs = [(tb, ho, ti, args.seeds) for tb in args.tables for ho in HOLDOUTS[tb] for ti in range(len(_CTX[tb]["cs"]))]
    raw = defaultdict(dict)
    with Pool(args.workers, initializer=setup, initargs=(args.tables,)) as pool:
        for tb, ho, cid, r in pool.imap_unordered(run_job, jobs):
            raw[(tb, ho)][cid] = r
    out = {}
    for tb in args.tables:
        out[tb] = {}
        for ho in HOLDOUTS[tb]:
            rows = raw[(tb, ho)]
            agg = aggregate(rows)
            out[tb][ho] = {"agg": agg, "per_campaign": rows}
            print(f"\n### {tb} | holdout={ho} | n={len(rows)} | steps to >=95% mean [95% CI over campaigns]; paired deltas")
            print("| arm | steps | d vs uniform | d vs data_struct | d vs dft_rule | d vs vs_id (same model) | prior top-1 | prior Spearman |")
            print("|---|---|---|---|---|---|---|---|")
            for arm, a in agg.items():
                vid = [k for k in a if k.startswith("d_vs_vs_id")]
                print(f"| {arm} | {fmt(a['steps'])} | " +
                      " | ".join(fmt(a[k], True) if k in a else "–" for k in ("d_vs_uniform", "d_vs_data_struct", "d_vs_dft_rule")) +
                      f" | {fmt(a[vid[0]], True) if vid else '–'} | {a['prior_top1']['mean']:.3f} | {a['prior_spearman']['mean']:.2f} |")
    fp = OUT / f"valsim_eval{TAG}.json"
    fp.write_text(json.dumps(out, indent=1))
    print(f"\nwrote {fp}")


if __name__ == "__main__":
    main()

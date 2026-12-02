"""ARC-GP phase 1 (SYNTHESIS.md §4.8, checkpoints G1-G3): structure recovery and leave-one-campaign-out evaluation.

Protocol (identical to scripts/mech_role/seq_eval.py and transfer_bo.py, whose constants are imported, not copied):
five tables (tables.load), leave-one-campaign-out (sources = every other non-constant campaign of the table), budget
seq_eval.BUDGET (20 / 20 / 20 / 8 / 8), seeds seq_eval.SEEDS (5 / 5 / 10 / 10 / 5; seeds only break ties, plus the
draws of Thompson sampling), metric seq_eval.steps on the target's relative yield (first step with rel >= 0.95, budget
+ 1 if never reached), campaign-bootstrap CIs seq_eval.boot (4000). The model observes the target's raw yields (spec
§1.3); TCampaign.rel is used only for the metric. Candidates = the target's measured cells; ties broken by
transfer_bo.pick (first maximum in a seeded random order). Paired comparisons by campaign name against the arms in
runs/results/mech_role/seq/<TABLE>.json (chem_role, data, tanimoto, uniform: the recorded gate arms) and
runs/results/mech_role/transfer_bo.json (rgpe, mtgp). Two-sided campaign-bootstrap p-values, Holm-adjusted over the
6 references x 5 tables of one configuration.

Model: chemharness/arcgp.py with the spec's defaults (ARCConfig). Dictionary per table: G_0, one attribute-match
kernel per tables.ATTRS attribute (de-duplicated; per target, kernels not identifiable on the sources are dropped),
Morgan-fingerprint Tanimoto (kernel.tanimoto_matrices, mean over substrate components), I. No LLM in G2 / G3 (rho = 0);
the LLM prior (vote shares from runs/results/mech_role/llm_roles/*.json, no new calls) is reported in G1 only.

Subcommands
  g1                       structure posterior per table / term on all campaigns (and its LOCO mean), with and without
                           the LLM prior; rank report; the six G1 checks; theta LOTO fit (diagnostic)
  loco --name N [opts]     LOCO run of one configuration on T1-T5 (--terms main|full, --acq nop|greedy|ei|ts,
                           --score evidence|loo, any ARCConfig field via --set key=value)
  report                   recompute checks and rewrite phase1.md from phase1.json
Every invocation is appended to runs/results/arcgp/config_log.jsonl.
Usage: .venv/bin/python -I scripts/arcgp/run_loco.py loco --name g2_main_nop --terms main --acq nop --workers 8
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
import kernel as K  # noqa: E402
import seq_eval as SE  # noqa: E402
import tables as T  # noqa: E402
import transfer_bo as TB  # noqa: E402

from chemharness import arcgp as A  # noqa: E402

OUT = ROOT / "runs" / "results" / "arcgp"
OUT_JSON = OUT / "phase1.json"
OUT_MD = OUT / "phase1.md"
LOG = OUT / "config_log.jsonl"
REFS_SEQ = ("chem_role", "data", "tanimoto", "uniform")
REFS_TBO = ("rgpe", "mtgp")
REFS = REFS_SEQ + REFS_TBO
SHORT = {"SUZUKI": "T1", "BH": "T2", "AMIDE": "T3", "DEOXYF": "T4", "ARYL": "T5"}


# ------------------------------------------------------------------------------------------------ data
_DATA: dict = {}


def table_data(tb: str) -> dict:
    """Grid tensor (union of levels over campaigns, sorted), raw responses (C, N) with NaN, candidate -> cell index,
    the table's dictionary and constant-campaign flags."""
    if tb in _DATA:
        return _DATA[tb]
    cs = T.load(tb)
    factors = list(cs[0].factors)
    lev = {f: sorted({next(iter(x[f])) for c in cs for x in c.cands}) for f in factors}
    shape = tuple(len(lev[f]) for f in factors)
    basis = A.AnovaBasis(shape, factors)
    Y = np.full((len(cs), basis.N), np.nan)
    idx = []
    for i, c in enumerate(cs):
        ii = np.array([np.ravel_multi_index(tuple(lev[f].index(next(iter(x[f]))) for f in factors), shape)
                       for x in c.cands])
        Y[i, ii] = c.y
        idx.append(ii)
    attrs = {a: [c.attrs[a] for c in cs] for a in T.ATTRS[tb]}
    sim, _ = K.tanimoto_matrices(cs)
    D = A.build_dictionary(attrs, sim)
    const = np.array([c.y.std() < 1e-9 for c in cs])
    _DATA[tb] = {"cs": cs, "factors": factors, "shape": shape, "basis": basis, "Y": Y, "idx": idx, "D": D,
                 "const": const, "names": [c.name for c in cs]}
    return _DATA[tb]


def llm_votes(tb: str) -> dict:
    """model -> factor -> vote counts (majority block of each role file); plus 'pooled' = sum over models."""
    out = {}
    for p in sorted((T.OUT / "llm_roles").glob(f"*__{tb}.json")):
        d = json.loads(p.read_text())
        out[d["model"]] = {f: dict(v["votes"]) for f, v in (d.get("majority") or {}).items()}
    pooled = {}
    for m in out.values():
        for f, v in m.items():
            for a, n in v.items():
                pooled.setdefault(f, {}).setdefault(a, 0)
                pooled[f][a] += n
    out["pooled"] = pooled
    return out


# ------------------------------------------------------------------------------------------------ G1
G1_CHECKS = (("T1 ligand: route:leaving_group >= 0.9", "SUZUKI", "ligand", "route:leaving_group"),
             ("T1 base: route:boron_species >= 0.9", "SUZUKI", "base", "route:boron_species"),
             ("T2 additive: route:halogen >= 0.9", "BH", "additive", "route:halogen"),
             ("T5 ligand: route:aryl_bromide >= 0.9", "ARYL", "ligand", "route:aryl_bromide"))


def g1_table(tb: str, cfg: A.ARCConfig) -> dict:
    d = table_data(tb)
    C = len(d["cs"])
    src_all = [i for i in range(C) if not d["const"][i]]
    D_all = d["D"].restrict(src_all)
    arc = A.ARCGP(d["basis"], cfg).fit(d["Y"][src_all], D_all)
    out = {"n_sources": len(src_all), "dictionary": D_all.names, "dropped": D_all.dropped,
           "rank": D_all.rank_report(), "terms": {}}
    votes = llm_votes(tb)
    extra = A.two_attribute_hypotheses(D_all, cfg.step, cfg.pi_min) if cfg.use_sim else \
        [h for h in A.two_attribute_hypotheses(D_all, cfg.step, cfg.pi_min) if not h.name.endswith("+sim")]
    for e, f in enumerate(arc.fits):
        out["terms"][f.term.name] = {"kind": f.term.kind, "d": f.term.d,
                                     "energy_share": f.energy / d["basis"].N,
                                     "log_ev": dict(zip([h.name for h in f.hyps], f.log_ev.round(3).tolist())),
                                     "post": f.posterior_dict(), "llm": {}}
        if f.term.kind == "main" and extra:
            # diagnostic only: log Bayes factors vs pool of the ablation's two-attribute supports
            W = arc.PY[e] @ arc.PY[e].T
            tf = A.term_fit(f.term, list(f.hyps) + extra, W, D_all, len(src_all), np.zeros(len(f.hyps) + len(extra)))
            ev = dict(zip([h.name for h in tf.hyps], tf.log_ev))
            out["terms"][f.term.name]["logbf_vs_pool_incl_two_attribute"] = {k: round(v - ev["pool"], 2)
                                                                            for k, v in ev.items()}
    for model, v in votes.items():
        arc_l = A.ARCGP(d["basis"], cfg).fit(d["Y"][src_all], D_all, votes=v)
        for f in arc_l.fits:
            if f.term.name in v:
                out["terms"][f.term.name]["llm"][model] = {"votes": v[f.term.name], "rho": arc_l.rho[f.term.name],
                                                           "post": f.posterior_dict()}
    # LOCO mean of the no-LLM posterior (the source sets actually used in G2 / G3) and the A3 rank report
    acc, ranks = {}, []
    for ti in range(C):
        src = [i for i in src_all if i != ti]
        Dt = d["D"].restrict(src, ti)
        ranks.append(Dt.rank_report(len(src)))
        a2 = A.ARCGP(d["basis"], cfg).fit(d["Y"][src], Dt)
        for f in a2.fits:
            for h, p in f.posterior_dict().items():
                acc.setdefault(f.term.name, {}).setdefault(h, []).append(p)
    for tn, hs in acc.items():
        out["terms"][tn]["post_loco_mean"] = {h: float(np.mean(v)) for h, v in hs.items()}
    out["rank_loco"] = {"min_rank_deficit": int(min(r["rank"] - r["n_kernels"] for r in ranks)),
                        "min_sv_ratio": float(min(r["sv_ratio"] for r in ranks))}
    out["_records"] = [(f.hyps, f.log_ev, A.vote_shares(votes["pooled"][f.term.name], f.hyps))
                       for f in arc.fits if f.term.name in votes["pooled"]]
    return out


def g1_checks(res: dict) -> dict:
    checks = []
    for label, tb, term, h in G1_CHECKS:
        p = res[tb]["terms"][term]["post"].get(h, 0.0)
        checks.append({"check": label, "value": round(p, 3), "pass": bool(p >= 0.9)})
    am = res["AMIDE"]["terms"]
    mx = {t: max(v for h, v in am[t]["post"].items() if h != "private") for t in ("activator", "base", "solvent")}
    checks.append({"check": "T3 mains: max non-private posterior <= 0.6",
                   "value": {k: round(v, 3) for k, v in mx.items()}, "pass": bool(max(mx.values()) <= 0.6)})
    db = res["DEOXYF"]["terms"]["base"]["post"]
    top = max(db, key=db.get)
    checks.append({"check": "T4 base: MAP in {route:degree, route:cyclic}", "value": f"{top} ({db[top]:.3f})",
                   "pass": top in ("route:degree", "route:cyclic")})
    n = sum(c["pass"] for c in checks)
    return {"checks": checks, "n_pass": n, "pass": n >= 5}


def run_g1(cfg: A.ARCConfig) -> dict:
    res = {tb: g1_table(tb, cfg) for tb in T.TABLES}
    # theta LOTO fit (diagnostic only; G2 / G3 use no LLM)
    theta = {}
    for tb in T.TABLES:
        recs = [r for t2 in T.TABLES if t2 != tb for r in res[t2]["_records"]]
        th, deg = A.fit_trust(recs)
        theta[tb] = {"theta": th, "degenerate": deg, "used": list(A.THETA_DEFAULT) if deg else th}
    for tb in T.TABLES:
        res[tb].pop("_records")
    return {"config": cfg.as_dict(), "tables": res, "theta_loto": theta, "checks": g1_checks(res)}


# ------------------------------------------------------------------------------------------------ LOCO
def job(args):
    tb, ti, cfgd = args
    t0 = time.time()
    cfg = A.ARCConfig(**cfgd)
    d = table_data(tb)
    t = d["cs"][ti]
    C = len(d["cs"])
    budget, seeds = SE.BUDGET[tb], SE.SEEDS[tb]
    src = [i for i in range(C) if i != ti and not d["const"][i]]
    Dt = d["D"].restrict(src, ti)
    arc = A.ARCGP(d["basis"], cfg).fit(d["Y"][src], Dt)
    avail = d["idx"][ti]
    tm = arc.target_model(avail)
    y, rel = t.y, t.rel
    Na = len(avail)
    cache, st, first, picks0 = {}, [], [], None
    for s in range(seeds):
        order = np.random.default_rng(s).permutation(Na)
        rng = np.random.default_rng([s, 23])
        measured = []
        for _ in range(min(budget, Na)):
            key = tuple(measured)
            if cfg.acquisition == "ts" and measured:
                if key not in cache:
                    cache[key] = tm.condition(measured, y[measured])
                score = A.ts_scores(cache[key], tm, measured, rng, measured)
            else:
                if key not in cache:
                    cache[key] = A.acquire(tm, measured, y[measured], cfg.acquisition)
                score = cache[key]
            measured.append(TB.pick(score, measured, order))
        st.append(SE.steps(rel[measured], budget))
        first.append(float(rel[measured[0]]))
        if s == 0:
            picks0 = measured
    fin = tm.condition(picks0, y[picks0])
    return {"target": t.name, "steps": float(np.mean(st)), "per_seed": st, "first_rel": float(np.mean(first)),
            "n_sources": len(src), "n_structures": tm.n_structures, "dropped": Dt.dropped,
            "stage1_post": arc.structure_posterior(),
            "final_post_seed0": tm.term_marginals(fin.log_post_S),
            "beta_bar": arc.beta_bar(), "sec": round(time.time() - t0, 1)}


def ref_rows(tb: str) -> dict:
    seq = json.loads((T.OUT / "seq" / f"{tb}.json").read_text())
    tbo = json.loads((T.OUT / "transfer_bo.json").read_text())["tables"][tb]
    out = {}
    for r in seq["rows"]:
        out.setdefault(r["target"], {}).update({a: r["res"][a]["steps"] for a in REFS_SEQ})
    for r in tbo["rows"]:
        out.setdefault(r["target"], {}).update({a: r["res"][a]["steps"] for a in REFS_TBO})
    return out


def boot_p(dd: np.ndarray, rng) -> float:
    """Two-sided campaign-bootstrap p-value of mean(dd) = 0."""
    if np.all(dd == 0):
        return 1.0
    idx = rng.integers(0, len(dd), (SE.NB, len(dd)))
    m = dd[idx].mean(1)
    return float(min(1.0, 2 * min((m <= 0).mean(), (m >= 0).mean())))


def summarise(tb: str, rows: list) -> dict:
    rng = np.random.default_rng(0)
    names = [r["target"] for r in rows]
    v = np.array([r["steps"] for r in rows])
    refs = ref_rows(tb)
    out = {"table": tb, "budget": SE.BUDGET[tb], "seeds": SE.SEEDS[tb], "n_campaigns": len(rows),
           "mean": float(v.mean()), "ci": SE.boot(v, rng), "per_campaign": v.tolist(),
           "first_rel": float(np.mean([r["first_rel"] for r in rows])),
           "mean_structures": float(np.mean([r["n_structures"] for r in rows])),
           "sec_total": float(sum(r["sec"] for r in rows)), "refs": {}, "paired": {}}
    prng = np.random.default_rng(1)
    for a in REFS:
        w = np.array([refs[nm][a] for nm in names])
        dd = v - w
        out["refs"][a] = {"mean": float(w.mean()), "ci": SE.boot(w, rng)}
        out["paired"][a] = {"d": float(dd.mean()), "ci": SE.boot(dd, rng), "p": boot_p(dd, prng),
                            "n_fewer": int((dd < 0).sum()), "n_more": int((dd > 0).sum()), "n_tie": int((dd == 0).sum())}
    return out


def holm(res_run: dict):
    items = [(tb, a, res_run["tables"][tb]["paired"][a]["p"]) for tb in res_run["tables"] for a in REFS]
    order = sorted(range(len(items)), key=lambda i: items[i][2])
    m, run = len(items), 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (m - k) * items[i][2]))
        tb, a, _ = items[i]
        res_run["tables"][tb]["paired"][a]["p_holm"] = run


def run_loco(name: str, cfg: A.ARCConfig, tables, workers: int, limit=None) -> dict:
    ctx = mp.get_context("fork")
    out = {"config": cfg.as_dict(), "tables": {}, "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    for tb in tables:
        t0 = time.time()
        d = table_data(tb)
        n = len(d["cs"]) if limit is None else limit
        with ctx.Pool(workers) as p:
            rows = p.map(job, [(tb, i, cfg.as_dict()) for i in range(n)], chunksize=1)
        s = summarise(tb, rows)
        s["rows"] = rows
        out["tables"][tb] = s
        print(f"[{name}] {tb}: {s['mean']:.2f} [{s['ci'][0]:.2f}, {s['ci'][1]:.2f}]  " +
              " ".join(f"{a} {s['paired'][a]['d']:+.2f}" for a in REFS) +
              f"  |S| {s['mean_structures']:.0f}  {time.time() - t0:.0f}s", flush=True)
    if set(out["tables"]) == set(T.TABLES):
        holm(out)
    out["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    return out


# ------------------------------------------------------------------------------------------------ recalibration
# G2 no-go action (spec §4.8): "recalibrate (beta prior, pi_min, standardisation)". Candidates are fixed in advance from
# the §1.11 sweeps, one change at a time from the defaults; the selection criterion is the held-out posterior predictive
# log density (LPD) of every unobserved cell of each LOCO target after n in RECAL_N random observations (RECAL_DRAWS
# draws each; per-table mean, then mean over the five tables of the difference to the default). The steps-to-95%
# metric is not used. The candidate with the largest positive gain is adopted once; if none beats the default, the
# defaults stand.
RECAL_CANDIDATES = (("default", {}), ("sigma_beta=0.25", {"sigma_beta": 0.25}), ("sigma_beta=1", {"sigma_beta": 1.0}),
                    ("pi_min=0.05 (step 0.05)", {"pi_min": 0.05, "step": 0.05}), ("pi_min=0.2", {"pi_min": 0.2}),
                    ("standardise=rank", {"standardise": "rank"}))
RECAL_N, RECAL_DRAWS = (2, 4, 8), 3


def recal_job(args):
    tb, ti, cfgd = args
    cfg = A.ARCConfig(**cfgd)
    d = table_data(tb)
    t = d["cs"][ti]
    if t.y.std() < 1e-9:
        return None
    src = [i for i in range(len(d["cs"])) if i != ti and not d["const"][i]]
    arc = A.ARCGP(d["basis"], cfg).fit(d["Y"][src], d["D"].restrict(src, ti))
    tm = arc.target_model(d["idx"][ti])
    y = t.y
    vals = []
    for n in RECAL_N:
        for r in range(RECAL_DRAWS):
            O = np.random.default_rng([ti, n, r]).choice(len(y), n, replace=False)
            lp = A.predictive_logpdf(tm, tm.condition(O, y[O]), y)
            mask = np.ones(len(y), bool)
            mask[O] = False
            vals.append(float(lp[mask].mean()))
    return float(np.mean(vals))


def run_recal(base: dict, workers: int) -> dict:
    ctx = mp.get_context("fork")
    out = {"base": base, "criterion": "mean over tables of per-table mean held-out LPD gain vs default",
           "n_obs": RECAL_N, "draws": RECAL_DRAWS, "candidates": {}}
    for nm, over in RECAL_CANDIDATES:
        cfgd = {**base, **over}
        per = {}
        for tb in T.TABLES:
            table_data(tb)
            with ctx.Pool(workers) as p:
                v = p.map(recal_job, [(tb, i, cfgd) for i in range(len(T.load(tb)))], chunksize=1)
            per[tb] = float(np.mean([x for x in v if x is not None]))
        out["candidates"][nm] = {"overrides": over, "lpd": per}
        print(f"[recal] {nm}: " + ", ".join(f"{SHORT[tb]} {v:.3f}" for tb, v in per.items()), flush=True)
    dflt = out["candidates"]["default"]["lpd"]
    for nm, c in out["candidates"].items():
        c["gain_per_table"] = {tb: c["lpd"][tb] - dflt[tb] for tb in T.TABLES}
        c["gain"] = float(np.mean(list(c["gain_per_table"].values())))
    best = max(out["candidates"], key=lambda k: out["candidates"][k]["gain"])
    out["chosen"] = best if out["candidates"][best]["gain"] > 0 else "default"
    return out


# ------------------------------------------------------------------------------------------------ checks
def paired_runs(res: dict, a: str, b: str, tables) -> dict:
    """Paired difference run a - run b per table and on the pooled campaigns of `tables`."""
    rng = np.random.default_rng(2)
    out = {}
    pool = []
    for tb in tables:
        ra = {r["target"]: r["steps"] for r in res["runs"][a]["tables"][tb]["rows"]}
        rb = {r["target"]: r["steps"] for r in res["runs"][b]["tables"][tb]["rows"]}
        dd = np.array([ra[k] - rb[k] for k in ra])
        pool.append(dd)
        out[tb] = {"d": float(dd.mean()), "ci": SE.boot(dd, rng)}
    allv = np.concatenate(pool)
    out["pooled"] = {"d": float(allv.mean()), "ci": SE.boot(allv, rng),
                     "mean_of_table_means": float(np.mean([out[tb]["d"] for tb in tables]))}
    return out


def checks(res: dict) -> dict:
    out = {}
    runs = res.get("runs", {})

    def m(run, tb):
        return runs[run]["tables"][tb]["mean"]

    for g2 in [k for k in runs if runs[k].get("role", "").startswith("G2")]:
        if not all(tb in runs[g2]["tables"] for tb in ("SUZUKI", "BH", "ARYL")):
            continue
        c = [{"check": "T1 <= 3.5", "value": round(m(g2, "SUZUKI"), 2), "pass": m(g2, "SUZUKI") <= 3.5},
             {"check": "T2 <= 4.8", "value": round(m(g2, "BH"), 2), "pass": m(g2, "BH") <= 4.8},
             {"check": "T5 <= 3.1", "value": round(m(g2, "ARYL"), 2), "pass": m(g2, "ARYL") <= 3.1}]
        out[g2] = {"checks": c, "pass": all(x["pass"] for x in c)}
    for g3 in [k for k in runs if runs[k].get("role", "").startswith("G3") and runs[k].get("compare_main")]:
        main = runs[g3]["compare_main"]
        if main not in runs or not all(tb in runs[g3]["tables"] for tb in T.TABLES):
            continue
        c = []
        for tb in ("SUZUKI", "BH"):
            dd = m(g3, tb) - m(main, tb)
            c.append({"check": f"{SHORT[tb]} full <= main-only ({main}) + 0.3",
                      "value": f"{m(g3, tb):.2f} vs {m(main, tb):.2f} (d {dd:+.2f})", "pass": dd <= 0.3})
        c.append({"check": "T3 <= 9.5", "value": round(m(g3, "AMIDE"), 2), "pass": m(g3, "AMIDE") <= 9.5})
        c.append({"check": "T4 <= 2.7", "value": round(m(g3, "DEOXYF"), 2), "pass": m(g3, "DEOXYF") <= 2.7})
        pair = None
        if runs[g3].get("compare_greedy") in runs:
            pair = (g3, runs[g3]["compare_greedy"])
        elif runs[g3].get("compare_nop") in runs:
            pair = (runs[g3]["compare_nop"], g3)
        acq = None
        if pair:
            pr = paired_runs(res, pair[0], pair[1], ("SUZUKI", "BH"))
            acq = {"check": f"NOP - greedy <= +0.3 ({pair[0]} - {pair[1]}, paired, T1 + T2 campaigns pooled)",
                   "value": f"{pr['pooled']['d']:+.2f} [{pr['pooled']['ci'][0]:+.2f}, {pr['pooled']['ci'][1]:+.2f}]; "
                            f"T1 {pr['SUZUKI']['d']:+.2f}, T2 {pr['BH']['d']:+.2f}",
                   "pass": pr["pooled"]["d"] <= 0.3}
        model_pass = all(x["pass"] for x in c)
        out[g3] = {"checks": c + ([acq] if acq else []), "model_pass": model_pass,
                   "acq_pass": acq["pass"] if acq else None, "pass": model_pass and (acq["pass"] if acq else True)}
    return out


# ------------------------------------------------------------------------------------------------ markdown
def fmt(e):
    return f"{e['mean']:.2f} [{e['ci'][0]:.2f}, {e['ci'][1]:.2f}]"


def fmt_d(p):
    star = "" if p.get("p_holm", 1.0) < 0.05 else " n.s."
    return f"{p['d']:+.2f} [{p['ci'][0]:+.2f}, {p['ci'][1]:+.2f}] ({p['n_fewer']}/{p['n_more']}/{p['n_tie']}){star}"


def write_md(res: dict):
    L = ["# ARC-GP phase 1 (checkpoints G1-G3)", "",
         "Generated by `scripts/arcgp/run_loco.py` from `phase1.json`. Model: `chemharness/arcgp.py` "
         "(spec: `research/algo_brainstorm/SYNTHESIS.md` §1, defaults §1.11). Protocol: leave-one-campaign-out, "
         "budgets / seeds / metric of `seq_eval.py`; per-campaign means over seeds; 95% campaign-bootstrap CIs (4000). "
         "Lower is better. References paired by campaign from `runs/results/mech_role/seq/*.json` and "
         "`transfer_bo.json`.", ""]
    ck0 = res.get("checks", {})
    if ck0 or res.get("g1"):
        L += ["## Checkpoint verdicts", "", "| checkpoint | run | verdict |", "|---|---|---|"]
        for variant, g in res.get("g1", {}).items():
            lab = "G1" if variant == "spec" else "G1 after fallback (bug audit; probe hypothesis set, no sim)"
            L.append(f"| {lab} | {variant} | {'PASS' if g['checks']['pass'] else 'FAIL'} ({g['checks']['n_pass']}/6) |")
        for k, v in ck0.items():
            L.append(f"| {res['runs'][k].get('role', '')} | {k} | {'PASS' if v['pass'] else 'FAIL'} |")
        L.append("")
    for variant, g in res.get("g1", {}).items():
        L += [f"## G1 [{variant}]: structure recovery (Stage 1 on all campaigns of each table, no LLM prior)", "",
              g.get("description", ""), "", "Config: " + ", ".join(f"{k}={v}" for k, v in g["config"].items()), "",
              "Posterior p(h_e | B_e) per term (uniform prior over H_e). `loco` = mean over the leave-one-out source "
              "sets used in G2 / G3. LLM column: posterior with the pooled votes of the three backbones (default "
              "trust rho = sigmoid(theta_0 + theta_1 (u - 2/3)), 0.5 if unanimous, 0.3 for 2-1).", ""]
        for tb, r in g["tables"].items():
            L += [f"### {SHORT[tb]} {tb} (C = {r['n_sources']}; dictionary {', '.join(r['dictionary'])}; "
                  f"A3 rank {r['rank']['rank']}/{r['rank']['n_kernels']}, LOCO min sv ratio "
                  f"{r['rank_loco']['min_sv_ratio']:.3f})", "",
                  "| term | d | energy | MAP | posterior (all campaigns) | loco MAP (p) | + LLM pooled: MAP (p) | chemist |",
                  "|---|---|---|---|---|---|---|---|"]
            for tn, x in r["terms"].items():
                p = x["post"]
                top = max(p, key=p.get)
                lo = x.get("post_loco_mean", {})
                ltop = max(lo, key=lo.get) if lo else "-"
                llm = x["llm"].get("pooled")
                lstr = "-"
                if llm:
                    lp = llm["post"]
                    lt = max(lp, key=lp.get)
                    lstr = f"{lt} ({lp[lt]:.2f})"
                chem = T.CHEM_ROLES[tb].get(tn, (None, "-"))[1] if " x " not in tn else "-"
                L.append(f"| {tn} | {x['d']} | {x['energy_share']:.2f} | {top} | " +
                         ", ".join(f"{h} {v:.2f}" for h, v in p.items()) +
                         f" | {ltop} ({lo.get(ltop, 0):.2f}) | {lstr} | {chem or 'none'} |")
            L.append("")
            two = {tn: x["logbf_vs_pool_incl_two_attribute"] for tn, x in r["terms"].items()
                   if "logbf_vs_pool_incl_two_attribute" in x}
            if two:
                L += ["Diagnostic (ablation hypotheses, not in the model): log Bayes factor vs pool, top 4 incl. "
                      "two-attribute supports: " + "; ".join(
                          f"{tn}: " + ", ".join(f"{h} {v:+.1f}" for h, v in sorted(b.items(), key=lambda kv: -kv[1])[:4])
                          for tn, b in two.items()), ""]
        L += ["### G1 checks", "", "| check | value | pass |", "|---|---|---|"]
        for c in g["checks"]["checks"]:
            L.append(f"| {c['check']} | {c['value']} | {'yes' if c['pass'] else 'NO'} |")
        L += ["", f"**G1: {g['checks']['n_pass']} of 6 -> {'PASS' if g['checks']['pass'] else 'FAIL'}** (go: >= 5 of 6).",
              "", "Theta (LLM trust) LOTO fit, diagnostic only: " +
              "; ".join(f"{SHORT[tb]} {v['theta'][0]:+.2f}/{v['theta'][1]:+.2f}{' (degenerate -> default)' if v['degenerate'] else ''}"
                        for tb, v in g["theta_loto"].items()) + ".", ""]
    for key in [k for k in res if k.endswith("recalibration")]:
        rr = res[key]
        L += [f"## {key}: one-time recalibration (spec G2 no-go action)", "",
              "Candidates fixed in advance (one change from the defaults, values from the §1.11 sweeps); criterion: "
              f"held-out posterior predictive log density of the LOCO targets' unobserved cells after n in {list(rr['n_obs'])} "
              f"random observations ({rr['draws']} draws), per-table mean, gain vs default averaged over tables. "
              "The steps metric is not used.", "",
              "| candidate | " + " | ".join(SHORT[tb] for tb in T.TABLES) + " | mean gain |", "|---|" + "---|" * 6]
        for nm, c in rr["candidates"].items():
            L.append(f"| {nm} | " + " | ".join(f"{c['gain_per_table'][tb]:+.3f}" for tb in T.TABLES) + f" | {c['gain']:+.4f} |")
        L += ["", f"Chosen: **{rr['chosen']}**.", ""]
    runs = res.get("runs", {})
    ck = res.get("checks", {})
    for name, r in runs.items():
        tbs = [tb for tb in T.TABLES if tb in r["tables"]]
        cfg = r["config"]
        L += [f"## Run `{name}` ({r.get('role') or 'unlabelled'})", "", f"{r.get('description', '')}", "",
              "Config: " + ", ".join(f"{k}={v}" for k, v in cfg.items()), "",
              "| arm | " + " | ".join(f"{SHORT[tb]} {tb} (n={r['tables'][tb]['n_campaigns']})" for tb in tbs) + " |",
              "|---|" + "---|" * len(tbs),
              f"| **ARC-GP ({name})** | " + " | ".join(fmt(r["tables"][tb]) for tb in tbs) + " |"]
        for a in REFS:
            L.append(f"| {a} | " + " | ".join(fmt(r["tables"][tb]["refs"][a]) for tb in tbs) + " |")
        L += ["", "Paired difference ARC-GP minus reference, mean [95% CI] (campaigns fewer / more / tied); "
              "'n.s.' = Holm-adjusted bootstrap p >= 0.05 (family: 6 references x 5 tables).", "",
              "| vs | " + " | ".join(SHORT[tb] for tb in tbs) + " |", "|---|" + "---|" * len(tbs)]
        for a in REFS:
            L.append(f"| {a} | " + " | ".join(fmt_d(r["tables"][tb]["paired"][a]) for tb in tbs) + " |")
        L += ["", "| diagnostics | " + " | ".join(SHORT[tb] for tb in tbs) + " |", "|---|" + "---|" * len(tbs),
              "| rel. yield of first pick | " + " | ".join(f"{r['tables'][tb]['first_rel']:.2f}" for tb in tbs) + " |",
              "| mean structures in the mixture | " + " | ".join(f"{r['tables'][tb]['mean_structures']:.0f}" for tb in tbs) + " |",
              "| CPU seconds (sum over campaigns) | " + " | ".join(f"{r['tables'][tb]['sec_total']:.0f}" for tb in tbs) + " |",
              ""]
        if name in ck:
            L += ["| check | value | pass |", "|---|---|---|"]
            for c in ck[name]["checks"]:
                L.append(f"| {c['check']} | {c['value']} | {'yes' if c['pass'] else 'NO'} |")
            L += ["", f"**{name}: {'PASS' if ck[name]['pass'] else 'FAIL'}**", ""]
    if "notes" in res:
        L += ["## Notes", ""] + [f"- {x}" for x in res["notes"]] + [""]
    L += ["## Configuration log", "", "Every invocation (including smoke tests) is in `config_log.jsonl`.", ""]
    OUT_MD.write_text("\n".join(L))


# ------------------------------------------------------------------------------------------------ main
def load_res() -> dict:
    return json.loads(OUT_JSON.read_text()) if OUT_JSON.exists() else {}


def save_res(res: dict):
    res["checks"] = checks(res)
    OUT_JSON.write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    write_md(res)


def parse_set(items) -> dict:
    out = {}
    for it in items or []:
        k, v = it.split("=", 1)
        f = A.ARCConfig.__dataclass_fields__[k]
        t = f.type if isinstance(f.type, str) else f.type.__name__
        out[k] = (int(v) if t == "int" else float(v) if t == "float" else
                  (v.lower() in ("1", "true")) if t == "bool" else v)
    return out


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g1 = sub.add_parser("g1")
    g1.add_argument("--set", nargs="*")
    g1.add_argument("--variant", default="spec", help="key under which the G1 result is stored")
    g1.add_argument("--description", default="")
    lo = sub.add_parser("loco")
    lo.add_argument("--name", required=True)
    lo.add_argument("--terms", default="full", choices=("main", "full"))
    lo.add_argument("--acq", default="nop", choices=("nop", "greedy", "ei", "ts"))
    lo.add_argument("--score", default="evidence", choices=("evidence", "loo"))
    lo.add_argument("--set", nargs="*", help="other ARCConfig fields, key=value")
    lo.add_argument("--tables", nargs="+", default=list(T.TABLES))
    lo.add_argument("--workers", type=int, default=8)
    lo.add_argument("--limit", type=int, default=None, help="smoke test: first n campaigns only (not saved)")
    lo.add_argument("--description", default="")
    lo.add_argument("--role", default="", help="G2 | G2 after fallback | G3 | G3 after fallback | comparator | diagnostic")
    lo.add_argument("--compare-main", default=None, help="G3: name of the main-only run to compare with")
    lo.add_argument("--compare-greedy", default=None, help="G3: name of the greedy run to compare with")
    lo.add_argument("--compare-nop", default=None, help="G3 (greedy primary): name of the NOP run to compare with")
    rc = sub.add_parser("recal")
    rc.add_argument("--terms", default="main", choices=("main", "full"))
    rc.add_argument("--key", default="g2_recalibration")
    rc.add_argument("--workers", type=int, default=8)
    rp = sub.add_parser("report")
    rp.add_argument("--set-role", nargs="*", help="run=role pairs (bookkeeping for runs made before --role existed)")
    rp.add_argument("--notes", default=None, help="JSON file with a list of notes to store in phase1.json")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    warnings.simplefilter("ignore", RuntimeWarning)
    entry = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "argv": sys.argv[1:]}
    if a.cmd == "g1":
        cfg = A.ARCConfig(**parse_set(a.set))
        t0 = time.time()
        g = run_g1(cfg)
        g["description"] = a.description
        res = load_res()
        res.setdefault("g1", {})[a.variant] = g
        save_res(res)
        entry.update({"config": cfg.as_dict(), "result": {"n_pass": g["checks"]["n_pass"], "pass": g["checks"]["pass"]},
                      "sec": round(time.time() - t0)})
        for c in g["checks"]["checks"]:
            print(c)
        print("G1", g["checks"]["n_pass"], "of 6")
    elif a.cmd == "loco":
        cfg = A.ARCConfig(terms=a.terms, acquisition=a.acq, score=a.score, **parse_set(a.set))
        r = run_loco(a.name, cfg, a.tables, a.workers, a.limit)
        r["description"] = a.description
        r["role"] = a.role
        r["compare_main"], r["compare_greedy"], r["compare_nop"] = a.compare_main, a.compare_greedy, a.compare_nop
        entry.update({"name": a.name, "config": cfg.as_dict(), "tables": a.tables, "limit": a.limit,
                      "result": {tb: round(v["mean"], 3) for tb, v in r["tables"].items()}})
        if a.limit is None:
            res = load_res()
            res.setdefault("runs", {})[a.name] = r
            save_res(res)
            if a.name in res["checks"]:
                for c in res["checks"][a.name]["checks"]:
                    print(c)
        else:
            entry["saved"] = False
    elif a.cmd == "recal":
        t0 = time.time()
        rr = run_recal(A.ARCConfig(terms=a.terms).as_dict(), a.workers)
        res = load_res()
        res[a.key] = rr
        save_res(res)
        entry.update({"key": a.key, "result": {k: round(v["gain"], 4) for k, v in rr["candidates"].items()},
                      "chosen": rr["chosen"], "sec": round(time.time() - t0)})
        print("chosen:", rr["chosen"], {k: round(v["gain"], 4) for k, v in rr["candidates"].items()})
    else:
        res = load_res()
        for it in a.set_role or []:
            k, v = it.split("=", 1)
            res["runs"][k]["role"] = v
        entry["set_role"] = a.set_role
        if a.notes:
            res["notes"] = json.loads(Path(a.notes).read_text())
            entry["notes"] = a.notes
        save_res(res)
    with LOG.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")


if __name__ == "__main__":
    main()

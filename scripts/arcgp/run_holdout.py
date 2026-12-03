"""ARC-GP v3 on untouched holdout tables, run once under a hashed, pre-registered protocol (DIAGNOSIS_v2 §6.4, §8.6).

Subcommands
  design   prints design-level metadata only (tasks, grid, crossing of attributes); no outcome statistic
  freeze   writes runs/results/arcgp/holdout_manifest.txt: sha256 of every code / data / result file the run depends on
           plus the PROTOCOL text below (with the development-chosen comparator corner). Must precede `run`.
  run      verifies the manifest, refuses if any hash changed or if holdout.json already exists (no re-runs; a documented
           bug fix needs --rerun-reason and a new manifest made with `freeze --reason`), runs every arm once, writes
           runs/results/arcgp/holdout.json and holdout.md.

Usage: .venv/bin/python -I scripts/arcgp/run_holdout.py design | freeze | run --workers 8
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import hashlib
import json
import multiprocessing as mp
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "mech_role"))
sys.path.insert(0, str(ROOT / "scripts" / "arcgp"))
import run_loco as R  # noqa: E402
import seq_eval as SE  # noqa: E402
import tables as T  # noqa: E402
import transfer_bo as TB  # noqa: E402

from chemharness import arcgp as A  # noqa: E402
from chemharness.harness import ChemHarness  # noqa: E402
from chemharness.mechrole import SimilarityStructure  # noqa: E402
from chemharness.structure import DataLearnedStructure, FlatAttributeStructure, UniformStructure  # noqa: E402

OUT = ROOT / "runs" / "results" / "arcgp"
MANIFEST = OUT / "holdout_manifest.txt"
OUT_JSON, OUT_MD = OUT / "holdout.json", OUT / "holdout.md"
DEV_JSON = OUT / "dev_v3.json"
RAW = ROOT / "data" / "raw"
H1_CSV = RAW / "hte3_bandit_opt" / "datasets_merck-cn.csv"
H2_CSV = (RAW / "hte3_bandit_opt" / "datasets_nib-etoh.csv", RAW / "hte3_bandit_opt" / "datasets_nib-meoh.csv")
H3_CSV = RAW / "hte_arylation" / "experiment_index.csv"

PROTOCOL = """\
ARC-GP holdout protocol (fixed before any holdout outcome was analysed)
Tables (loaders in this file; constant tasks are dropped from the table, i.e. never targets or sources, for every arm):
  H1  merck-cn: task = (electrophile, nucleophile); grid catalyst x base; outcome = relative_count (bounded ratio);
      attributes = electrophile, nucleophile identities; no similarity kernel; budget 10, seeds 5.
  H2  (= H2b) nib-etoh + nib-meoh: task = (substrate, solvent); grid = ligand; outcome = yield clipped at 0;
      attributes = substrate identity, solvent; budget 8, seeds 5. LOTO holds out single tasks (the sibling in the
      other solvent stays a source).
  H2a same data re-cut: task = substrate; grid ligand x solvent; no attributes; budget 10, seeds 5. Same dataset as H2:
      descriptive only, not in the test family.
  H3  (secondary) hte_arylation: task = (Concentration, Temp_C); grid base x ligand x solvent; outcome = yield clipped
      at 0; attributes = concentration, temperature (categorical); similarity = RBF on the standardised (concentration,
      temperature) values, bandwidth = median pairwise distance; budget 20, seeds 5.
Arms (every arm once; nothing tuned on holdouts):
  v3 (PRIMARY): preset('v3') -- lattice C1, size prior C2, decision-focused Gibbs structure weights with
      eta = sqrt(8 log K / n), wide beta grid C4, EI C5, cap 512, eps0 0.05; no LLM prior (no role votes exist).
  v2: preset('v2') (CSL gate, frozen primary of v2); v2_amls: preset('v2-amls').
  corners (ARC-GP presets of the heuristic arms, ridge Stage 2, relative observations, harness tie-break):
      uniform, flat, data in gated (transfer-form gate) and main-only forms; similarity (gated, main-only) on H3 only.
      route / structure gate / LLM variants are skipped (no role annotations or votes exist for the holdouts).
      The same heuristic arms are also run with the original harness code (agreement reported; not extra arms).
  RGPE and MTGP (scripts/mech_role/transfer_bo.py, unchanged settings); cold start; random.
Metric: steps to the first relative response >= 0.95 (budget + 1 if never), per-campaign mean over seeds. Secondary
  (pre-declared): mean simple regret over the budget; relative response of the first pick; zero-shot walk (ARC arms).
  Floors (mean number of near-optimal cells per task) reported per table.
Statistics: paired campaign-bootstrap 95% CIs (4000) and two-sided bootstrap p-values; Holm over the family
  {v3 - a : a every other arm run on the table} x {H1, H2, H3}.
Pass rule (v3; applied identically to v2 as a secondary report):
  R1 transfer-BO: v3 - RGPE < 0 with Holm-adjusted p < 0.05 on H1 or H2.
  R2 one model: on each of H1 and H2, v3 - C* <= +0.3 steps, where C* = the corner chosen on the development tables by
     run_dev.holdout_reference (written below). Also reported (not part of the pass): CI of v3 - C* excludes +0.5.
  PASS = R1 and R2. Anything else is reported as a null result. H3 is secondary (reported, enters only the Holm family).
No re-runs after results are seen; a bug fix requires a documented reason and a new manifest.
"""

TABLES = ("H1", "H2", "H2a", "H3")
BUDGET = {"H1": 10, "H2": 8, "H2a": 10, "H3": 20}
FAMILY = ("H1", "H2", "H3")
CODE = ["chemharness/arcgp.py", "chemharness/harness.py", "chemharness/structure.py", "chemharness/memory.py",
        "chemharness/mechrole.py", "chemharness/acquire.py", "chemharness/types.py", "scripts/arcgp/run_holdout.py",
        "scripts/arcgp/run_dev.py", "scripts/arcgp/run_loco.py", "scripts/mech_role/transfer_bo.py",
        "scripts/mech_role/seq_eval.py", "scripts/mech_role/tables.py", "scripts/mech_role/kernel.py",
        "tests/test_arcgp.py", "runs/results/arcgp/dev_v3.json"]
DATA = [str(p.relative_to(ROOT)) for p in (H1_CSV, *H2_CSV, H3_CSV)]


# ------------------------------------------------------------------------------------------------ loaders
def _camps(table, df, task_cols, factors, outcome, attrs_fn, clip=True):
    df = df.copy()
    df[outcome] = pd.to_numeric(df[outcome], errors="raise")
    if clip:
        df[outcome] = df[outcome].clip(lower=0.0)
    out = []
    for key, g in df.groupby(task_cols, sort=True):
        key = key if isinstance(key, tuple) else (key,)
        g = g.sort_values(factors).reset_index(drop=True)
        assert not g.duplicated(factors).any(), (table, key)
        cands = [T._cond(factors, tuple(str(v) for v in row)) for row in g[factors].itertuples(index=False)]
        out.append(T.TCampaign(table, "|".join(str(k) for k in key), attrs_fn(key), list(factors), cands,
                               g[outcome].to_numpy(float), {}))
    return out


def load(table: str) -> list:
    if table == "H1":
        df = pd.read_csv(H1_CSV)
        cs = _camps("H1", df, ["electrophile", "nucleophile"], ["catalyst", "base"], "relative_count",
                    lambda k: {"electrophile": str(k[0]), "nucleophile": str(k[1])}, clip=False)
    elif table in ("H2", "H2a"):
        parts = []
        for p, solv in zip(H2_CSV, ("EtOH", "MeOH")):
            d = pd.read_csv(p)
            d["solvent"] = solv
            parts.append(d)
        df = pd.concat(parts, ignore_index=True)
        if table == "H2":
            cs = _camps("H2", df, ["electrophile_id", "solvent"], ["ligand_name"], "yield",
                        lambda k: {"substrate": str(k[0]), "solvent": str(k[1])})
        else:
            cs = _camps("H2a", df, ["electrophile_id"], ["ligand_name", "solvent"], "yield", lambda k: {})
    elif table == "H3":
        df = pd.read_csv(H3_CSV)
        cs = _camps("H3", df, ["Concentration", "Temp_C"], ["Base_SMILES", "Ligand_SMILES", "Solvent_SMILES"], "yield",
                    lambda k: {"conc": str(k[0]), "temp": str(k[1])})
    else:
        raise KeyError(table)
    return [c for c in cs if c.y.std() > 1e-9]          # constant tasks are dropped (never target, never source)


def h3_similarity(cs) -> np.ndarray:
    X = np.array([[float(c.attrs["conc"]), float(c.attrs["temp"])] for c in cs])
    Z = (X - X.mean(0)) / X.std(0)
    D = np.sqrt(((Z[:, None] - Z[None]) ** 2).sum(-1))
    h = np.median(D[np.triu_indices(len(cs), 1)])
    return np.exp(-(D / h) ** 2)


def table_data(tb: str) -> dict:
    """run_loco.table_data format for a holdout table; registers it with tables / seq_eval / run_loco caches."""
    if tb in R._DATA:
        return R._DATA[tb]
    cs = load(tb)
    T._CACHE[tb] = cs
    SE.BUDGET[tb], SE.SEEDS[tb] = BUDGET[tb], 5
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
    attrs = {a: [c.attrs[a] for c in cs] for a in (cs[0].attrs or {})}
    sim = h3_similarity(cs) if tb == "H3" else None
    if attrs:
        D = A.build_dictionary(attrs, sim)
    else:
        n = len(cs)
        D = A.Dictionary(["0", "I"], np.stack([np.ones((n, n)), np.eye(n)]), {})
    const = np.array([c.y.std() < 1e-9 for c in cs])
    R._DATA[tb] = {"cs": cs, "factors": factors, "shape": shape, "basis": basis, "Y": Y, "idx": idx, "D": D,
                   "const": const, "names": [c.name for c in cs], "attrs": attrs, "sim": sim}
    return R._DATA[tb]


# ------------------------------------------------------------------------------------------------ arms
def regret(rel_picks, budget):
    best = np.maximum.accumulate(np.asarray(rel_picks, float))
    return float(np.mean(1.0 - best[:budget]))


def arc_job(args):
    tb, ti = args
    warnings.simplefilter("ignore", RuntimeWarning)
    t0 = time.time()
    d = table_data(tb)
    cs, basis = d["cs"], d["basis"]
    t = cs[ti]
    budget, seeds = BUDGET[tb], 5
    src = [i for i in range(len(cs)) if i != ti]
    Dt = d["D"].restrict(src, ti)
    Y = d["Y"][src]
    held = A.nested_loso(Y, basis, Dt, A.preset("v2"))
    avail = d["idx"][ti]
    y, rel = t.y, t.rel
    out = {"target": t.name, "res": {}}
    for arm, cfg in (("v3", A.preset("v3")), ("v2", A.preset("v2")), ("v2_amls", A.preset("v2-amls"))):
        arc = A.ARCGP(basis, cfg).fit(Y, Dt, walk_cap=budget + 1, held=held)
        tm = arc.target_model(avail)
        pm = tm.prior_mean()
        o0 = np.argsort(-pm, kind="stable")
        hit = np.where(rel[o0] >= 0.95)[0]
        walk = int(hit[0] + 1) if len(hit) and hit[0] < budget else budget + 1
        Na = len(y)
        cache, st, rg, fr = {}, [], [], []
        for s in range(seeds):
            order = np.random.default_rng(s).permutation(Na)
            meas = []
            for _ in range(min(budget, Na)):
                k = tuple(meas)
                if k not in cache:
                    cache[k] = A.acquire(tm, meas, y[meas], cfg.acquisition)
                meas.append(TB.pick(cache[k], meas, order))
            st.append(SE.steps(rel[meas], budget))
            rg.append(regret(rel[meas], budget))
            fr.append(float(rel[meas[0]]))
        r = {"steps": float(np.mean(st)), "per_seed": st, "regret": float(np.mean(rg)), "first_rel": float(np.mean(fr)),
             "walk": walk}
        if arc.decision is not None:
            dd = arc.decision
            r["decision"] = {k: dd[k] for k in ("eta", "K", "n", "map", "map_w", "map_loss", "min_mean_walk", "ess")}
        if arc.gate_weights:
            r["gate"] = arc.gate_weights
        out["res"][arm] = r
    out["sec"] = round(time.time() - t0, 1)
    return out


def corner_names(tb: str) -> list:
    d = table_data(tb)
    base = ["uniform"] + (["flat", "data"] if d["attrs"] else []) + (["similarity"] if d["sim"] is not None else [])
    if d["basis"].m == 1:
        return base
    return [x for b in base for x in (b, b + "|main")]


def corner_job(args):
    tb, ti, name = args
    warnings.simplefilter("ignore", RuntimeWarning)
    d = table_data(tb)
    cs, basis = d["cs"], d["basis"]
    t = cs[ti]
    budget = BUDGET[tb]
    base, form = (name[:-5], "main") if name.endswith("|main") else (name, "gate" if basis.m > 1 else "main")
    attrs = tuple(d["attrs"])
    spec = {"uniform": A.corner_spec("uniform", form), "flat": A.corner_spec("flat", form, attrs=attrs),
            "data": A.corner_spec("data", form, attrs=attrs), "similarity": A.corner_spec("similarity", form)}[base]
    co = A.Corner(spec, basis, d["Y"], d["attrs"], d["sim"], d["idx"])
    src = [i for i in range(len(cs)) if i != ti]
    prior, used, _ = co.target_prior(ti, src)
    rel = t.rel
    st, rg, fr = [], [], []
    for s in range(5):
        pk = co.campaign(ti, src, rel, budget, s, prior)
        st.append(SE.steps(rel[pk], budget))
        rg.append(regret(rel[pk], budget))
        fr.append(float(rel[pk[0]]))
    # the same arm with the original harness code
    orc = {"uniform": UniformStructure(), "flat": FlatAttributeStructure(list(attrs)),
           "data": DataLearnedStructure(list(attrs)),
           "similarity": SimilarityStructure(SE.sim_lookup(cs, d["sim"])) if d["sim"] is not None else None}[base]
    mo = SE.Memo(orc)
    S = [c.source() for c in cs if c.name != t.name]
    f_h = form
    if form == "gate":
        f_h, _ = ChemHarness(structure=mo).select_form(S, t.factors)
    sh = [SE.steps(ChemHarness(structure=mo).optimise(t.target(), t.cands, lambda j: float(rel[j]), S, t.factors,
                                                      budget=budget, seed=s, form=f_h).values, budget) for s in range(5)]
    return {"target": t.name, "arm": name, "steps": float(np.mean(st)), "per_seed": st, "regret": float(np.mean(rg)),
            "first_rel": float(np.mean(fr)), "form": used, "harness_steps": float(np.mean(sh)), "harness_form": f_h}


def context_job(args):
    """cold start and random, as in seq_eval.job."""
    tb, ti = args
    d = table_data(tb)
    t = d["cs"][ti]
    budget = BUDGET[tb]
    rel = t.rel
    out = {"target": t.name, "res": {}}
    st, rg, fr = [], [], []
    for s in range(5):
        order = np.random.default_rng(1000 + s).permutation(len(rel))[:budget]
        st.append(SE.steps(rel[order], budget))
        rg.append(regret(rel[order], budget))
        fr.append(float(rel[order[0]]))
    out["res"]["random"] = {"steps": float(np.mean(st)), "regret": float(np.mean(rg)), "first_rel": float(np.mean(fr))}
    st, rg, fr = [], [], []
    for s in range(5):
        tr = ChemHarness(structure=UniformStructure()).optimise(t.target(), t.cands, lambda j: float(rel[j]), [],
                                                                t.factors, budget=budget, seed=s)
        st.append(SE.steps(tr.values, budget))
        rg.append(regret(tr.values, budget))
        fr.append(float(tr.values[0]))
    out["res"]["cold"] = {"steps": float(np.mean(st)), "regret": float(np.mean(rg)), "first_rel": float(np.mean(fr))}
    return out


def tbo_job(args):
    """RGPE and MTGP exactly as transfer_bo.job (primary settings), keeping every pick for the secondary metrics."""
    tb, ti = args
    warnings.simplefilter("ignore", RuntimeWarning)
    TB.SRC_T = TB.SRC[tb]
    TB.K_MTGP, TB.RANK, TB.DILUTION = 5, 1, "v4"
    cs = T.load(tb)
    G = TB.GRIDS[tb]
    t = cs[ti]
    budget = BUDGET[tb]
    srcs = [c.name for c in cs if c.name != t.name]
    tidx = np.array([G["pos"][x] for x in t.cands])
    codes = G["codes"]
    rel = t.rel
    out = {"target": t.name, "res": {}}
    cache, st, rg, fr = {}, [], [], []
    for s in range(5):
        pk, _ = TB.run_rgpe(t, srcs, tidx, codes, budget, s, cache)
        st.append(SE.steps(rel[pk], budget))
        rg.append(regret(rel[pk], budget))
        fr.append(float(rel[pk[0]]))
    out["res"]["rgpe"] = {"steps": float(np.mean(st)), "per_seed": st, "regret": float(np.mean(rg)),
                          "first_rel": float(np.mean(fr))}
    ell = np.median(np.array([TB.SRC_T[s]["ell"] for s in srcs]), 0)
    Kx = np.exp(-np.tensordot(1 / ell, TB.hamming(codes, codes), 1))
    lx, Qx = np.linalg.eigh(Kx)
    lx = np.maximum(lx, 0.0)
    YS = np.array([TB.SRC_T[s]["ys"] for s in srcs]).T
    with np.errstate(invalid="ignore", divide="ignore"):
        Cm = np.corrcoef(YS.T)
    np.fill_diagonal(Cm, np.nan)
    cen = np.nanmean(np.where(np.isfinite(Cm), Cm, np.nan), 1)
    central = np.argsort(-np.where(np.isfinite(cen), cen, -np.inf), kind="stable").tolist()
    cache, st, rg, fr = {}, [], [], []
    for s in range(5):
        pk, _ = TB.run_mtgp(t, srcs, tidx, Qx, lx, YS, central, budget, s, cache)
        st.append(SE.steps(rel[pk], budget))
        rg.append(regret(rel[pk], budget))
        fr.append(float(rel[pk[0]]))
    out["res"]["mtgp"] = {"steps": float(np.mean(st)), "per_seed": st, "regret": float(np.mean(rg)),
                          "first_rel": float(np.mean(fr))}
    return out


# ------------------------------------------------------------------------------------------------ manifest
def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def manifest_text(chosen: str, reason: str | None) -> str:
    L = ["# ARC-GP holdout manifest (sha256). Written by scripts/arcgp/run_holdout.py freeze.",
         f"# created {time.strftime('%Y-%m-%d %H:%M:%S')}" + (f"; re-freeze reason: {reason}" if reason else ""), ""]
    for f in CODE + DATA:
        L.append(f"{sha(ROOT / f)}  {f}")
    L += ["", f"comparator_corner C* = {chosen}", "", PROTOCOL]
    return "\n".join(L) + "\n"


def check_manifest() -> str:
    txt = MANIFEST.read_text()
    bad = []
    for line in txt.splitlines():
        parts = line.split("  ", 1)
        if len(parts) == 2 and len(parts[0]) == 64 and (ROOT / parts[1]).exists():
            if sha(ROOT / parts[1]) != parts[0]:
                bad.append(parts[1])
    if bad:
        raise SystemExit(f"manifest mismatch, refusing to run: {bad}")
    if PROTOCOL not in txt:
        raise SystemExit("protocol text changed since freeze, refusing to run")
    return [ln.split("= ", 1)[1] for ln in txt.splitlines() if ln.startswith("comparator_corner")][0].strip()


# ------------------------------------------------------------------------------------------------ analysis
def analyse(res: dict, chosen: str) -> dict:
    prng = np.random.default_rng(1)
    rng = np.random.default_rng(0)
    fam = []
    for tb, s in res["tables"].items():
        rows = s["rows"]
        names = [r["target"] for r in rows]
        arms = list(rows[0]["res"])
        s["summary"] = {}
        for a in arms:
            v = np.array([r["res"][a]["steps"] for r in rows])
            s["summary"][a] = {"mean": float(v.mean()), "ci": SE.boot(v, rng),
                               "regret": float(np.mean([r["res"][a]["regret"] for r in rows])),
                               "first_rel": float(np.mean([r["res"][a]["first_rel"] for r in rows]))}
            if "walk" in rows[0]["res"][a]:
                s["summary"][a]["walk"] = float(np.mean([r["res"][a]["walk"] for r in rows]))
        for prim in ("v3", "v2"):
            pv = np.array([r["res"][prim]["steps"] for r in rows])
            s.setdefault("paired", {})[prim] = {}
            for a in arms:
                if a == prim:
                    continue
                dd = pv - np.array([r["res"][a]["steps"] for r in rows])
                e = {"d": float(dd.mean()), "ci": SE.boot(dd, rng), "p": R.boot_p(dd, prng),
                     "n_fewer": int((dd < 0).sum()), "n_more": int((dd > 0).sum()), "n_tie": int((dd == 0).sum())}
                s["paired"][prim][a] = e
                if tb in FAMILY:
                    fam.append((prim, tb, a))
        s["floor_near_optimal_cells"] = float(np.mean([int((c.rel >= 0.95).sum()) for c in table_data(tb)["cs"]]))
        s["n_cells"] = float(np.mean([len(c.y) for c in table_data(tb)["cs"]]))
    for prim in ("v3", "v2"):
        items = [(tb, a) for p, tb, a in fam if p == prim]
        ps = [res["tables"][tb]["paired"][prim][a]["p"] for tb, a in items]
        order = sorted(range(len(ps)), key=lambda i: ps[i])
        run, m = 0.0, len(ps)
        for k, i in enumerate(order):
            run = max(run, min(1.0, (m - k) * ps[i]))
            tb, a = items[i]
            res["tables"][tb]["paired"][prim][a]["p_holm"] = run
        res.setdefault("family_size", {})[prim] = m
    verdict = {}
    for prim in ("v3", "v2"):
        r1 = {tb: (res["tables"][tb]["paired"][prim]["rgpe"]["d"] < 0 and
                   res["tables"][tb]["paired"][prim]["rgpe"]["p_holm"] < 0.05) for tb in ("H1", "H2")}
        r2, r2b = {}, {}
        for tb in ("H1", "H2"):
            e = res["tables"][tb]["paired"][prim].get(chosen)
            r2[tb] = bool(e is not None and e["d"] <= 0.3 + 1e-9)
            r2b[tb] = bool(e is not None and e["ci"][1] < 0.5)
        verdict[prim] = {"R1_per_table": r1, "R1": any(r1.values()), "R2_per_table": r2, "R2": all(r2.values()),
                         "ci_excludes_plus_0.5": r2b, "PASS": bool(any(r1.values()) and all(r2.values()))}
    res["verdict"] = verdict
    res["comparator_corner"] = chosen
    return res


def fmt(e):
    return f"{e['mean']:.2f} [{e['ci'][0]:.2f}, {e['ci'][1]:.2f}]"


def write_md(res: dict):
    L = ["# ARC-GP v3 on untouched holdout tables (run once)", "",
         "Generated by `scripts/arcgp/run_holdout.py run` under `holdout_manifest.txt` (sha256 of code, data and the "
         "development result that fixed the comparator corner; protocol text in the manifest). Lower is better.", ""]
    for tb, s in res["tables"].items():
        L += [f"## {tb} (tasks = {len(s['rows'])}, cells/task = {s['n_cells']:.0f}, budget {BUDGET[tb]}, floor: "
              f"{s['floor_near_optimal_cells']:.1f} near-optimal cells per task){' -- descriptive only' if tb == 'H2a' else ''}",
              "", "| arm | steps [95% CI] | v3 - arm [95% CI] (Holm p) | regret | first rel | walk |",
              "|---|---|---|---|---|---|"]
        for a, e in s["summary"].items():
            p = s["paired"]["v3"].get(a)
            dp = "-" if p is None else f"{p['d']:+.2f} [{p['ci'][0]:+.2f}, {p['ci'][1]:+.2f}]" + \
                (f" ({p['p_holm']:.3f})" if "p_holm" in p else "")
            L.append(f"| {'**' + a + '**' if a == 'v3' else a} | {fmt(e)} | {dp} | {e['regret']:.3f} | "
                     f"{e['first_rel']:.2f} | {e.get('walk', float('nan')):.2f} |")
        if s.get("harness_agreement"):
            L += ["", "Corners vs original harness code (campaigns with identical steps): " +
                  ", ".join(f"{k} {v}" for k, v in s["harness_agreement"].items())]
        if s.get("v3_selected"):
            L += ["", "v3 MAP structures: " + "; ".join(f"`{k}` x{v}" for k, v in list(s["v3_selected"].items())[:3])]
        L.append("")
    L += ["## Pre-registered pass rule", "", f"Comparator corner C* (chosen on the development tables): "
          f"**{res['comparator_corner']}**. Holm family sizes: {res['family_size']}.", ""]
    for prim, v in res["verdict"].items():
        L.append(f"- **{prim}**: R1 (v - RGPE < 0, Holm p < 0.05 on H1 or H2): {v['R1_per_table']} -> {v['R1']}; "
                 f"R2 (v - C* <= +0.3 on H1 and H2): {v['R2_per_table']} -> {v['R2']}; CI excludes +0.5: "
                 f"{v['ci_excludes_plus_0.5']}; **{'PASS' if v['PASS'] else 'FAIL (null result)'}**")
    if res.get("deviations"):
        L += ["", "## Deviations / disclosures", ""] + [f"- {x}" for x in res["deviations"]]
    OUT_MD.write_text("\n".join(L) + "\n")


# ------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("design")
    fz = sub.add_parser("freeze")
    fz.add_argument("--reason", default=None)
    rn = sub.add_parser("run")
    rn.add_argument("--workers", type=int, default=8)
    rn.add_argument("--rerun-reason", default=None)
    a = ap.parse_args()
    warnings.simplefilter("ignore", RuntimeWarning)
    if a.cmd == "design":
        for tb in TABLES:
            d = table_data(tb)
            cs = d["cs"]
            print(tb, "tasks", len(cs), "grid", dict(zip(d["factors"], d["shape"])), "cells/task",
                  sorted({len(c.y) for c in cs}), "attributes", {k: len(set(v)) for k, v in d["attrs"].items()},
                  "dictionary", d["D"].names, "dropped", d["D"].dropped)
        return
    if a.cmd == "freeze":
        if MANIFEST.exists() and not a.reason:
            raise SystemExit("manifest exists; re-freezing needs --reason")
        chosen = json.loads(DEV_JSON.read_text())["holdout_reference"]["chosen"]
        MANIFEST.write_text(manifest_text(chosen, a.reason))
        print(MANIFEST.read_text()[:600])
        return
    chosen = check_manifest()
    if OUT_JSON.exists() and not a.rerun_reason:
        raise SystemExit("holdout.json exists: holdouts are run once (a documented bug fix needs --rerun-reason)")
    ctx = mp.get_context("fork")
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "manifest_sha256": sha(MANIFEST), "tables": {},
           "rerun_reason": a.rerun_reason, "deviations": [
               "Before the freeze, `head -2` of the H1, H2 (EtOH) and H3 files displayed one data row each (one "
               "outcome value per file); no other outcome value or statistic was seen before the run.",
               "v2's primary gate stays CSL (frozen recipe); the synthetic study meant to choose between CSL and AMLS "
               "(DIAGNOSIS_v2 §6.3) was not run; both gates are reported.",
               "The LLM-prior variant and the role-routing / structure-gate corners are omitted: no role votes or "
               "annotations exist for the holdouts (no LLM calls allowed)."]}
    for tb in TABLES:
        t0 = time.time()
        d = table_data(tb)
        cs = d["cs"]
        n = len(cs)
        TB.GRIDS[tb] = TB.build_grid(cs)
        with ctx.Pool(a.workers) as p:
            TB.SRC[tb] = dict(p.map(TB.fit_source, [(tb, i) for i in range(n)], chunksize=1))
        with ctx.Pool(a.workers) as p:
            arc = p.map(arc_job, [(tb, i) for i in range(n)], chunksize=1)
            tbo = p.map(tbo_job, [(tb, i) for i in range(n)], chunksize=1)
            con = p.map(context_job, [(tb, i) for i in range(n)], chunksize=1)
            cn = corner_names(tb)
            cor = p.map(corner_job, [(tb, i, nm) for nm in cn for i in range(n)], chunksize=1)
        rows = []
        agree = {nm: 0 for nm in cn}
        for i in range(n):
            r = {"target": cs[i].name, "res": {}}
            r["res"].update(arc[i]["res"])
            for x in cor:
                if x["target"] == cs[i].name:
                    r["res"][x["arm"]] = {k: x[k] for k in ("steps", "regret", "first_rel", "form", "harness_steps",
                                                            "harness_form")}
                    agree[x["arm"]] += int(x["steps"] == x["harness_steps"])
            r["res"].update(tbo[i]["res"])
            r["res"].update(con[i]["res"])
            rows.append(r)
        maps = {}
        for x in arc:
            k = "; ".join(f"{a2}={b}" for a2, b in x["res"]["v3"]["decision"]["map"].items())
            maps[k] = maps.get(k, 0) + 1
        res["tables"][tb] = {"rows": rows, "harness_agreement": {k: f"{v}/{n}" for k, v in agree.items()},
                             "v3_selected": dict(sorted(maps.items(), key=lambda kv: -kv[1])),
                             "sec": round(time.time() - t0)}
        print(f"[holdout] {tb}: " + ", ".join(f"{k} {np.mean([r['res'][k]['steps'] for r in rows]):.2f}"
                                             for k in rows[0]["res"]) + f"  {time.time() - t0:.0f}s", flush=True)
    res = analyse(res, chosen)
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    OUT_JSON.write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    write_md(res)
    print(json.dumps(res["verdict"], indent=1))
    print("STAGE holdout-done", flush=True)


if __name__ == "__main__":
    main()

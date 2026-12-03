"""Test B: prospective structure test on two new ORD tables (research/prereg/holdout_v2_prereg.md, binding order).

Tables  K  Koch indazole Suzuki / Buchwald-Hartwig  (ord_dataset-ac635aec48874e5baa28470ea59f0996)
        C  Chan-Lam sulfonamide N-arylation           (ord_dataset-5c9a10329a8a48968d18879a48bb8ab2)

Subcommands (in the pre-registered order)
  metadata  step 2: factors, levels, tasks, substrate structures, derived attributes, grid completeness, replicate
            structure; NO outcome value or statistic. Writes runs/results/holdout_v2/metadata.{md,json}.
  v1        step 4: V1 (scripts/arcgp/heterogeneity.py plug-in, full-covariance heterogeneity) per table on the
            completed task grids (the first step that reads outcomes; also applies the constant-outcome drop rule).
            Runs no optimisation and no arm. Writes runs/results/holdout_v2/v1.json.
  freeze    step 5: runs/results/holdout_v2/manifest.txt (sha256 of code, data, prereg, addendum, metadata, v1).
  run       step 6: verifies the manifest and runs every arm once (refuses if rows.json exists); writes rows.json,
            then the analysis (results.json, results.md).
  report    re-runs the analysis on the stored rows (no arm is re-run).

The arms are the frozen code at c717ba5, imported, not copied: scripts/arcgp/ablation_shared.py job (ARC-GP v3 and the
shared-support / evidence ablations), scripts/arcgp/contextual_gp.py job (contextual GP), scripts/arcgp/run_holdout.py
tbo_job (RGPE, MTGP), context_job (cold start, random) and corner_job ('uniform' corner). This file only builds the
two tables in run_holdout's table_data format and registers them with the frozen modules' caches.

Data files are untrusted: they are passed as arguments, read with pyarrow only, and Python runs with -I.
Usage: .venv/bin/python -I scripts/holdout_v2/run_v2.py metadata --k <K.parquet> --c <C.parquet>
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import hashlib
import itertools
import json
import multiprocessing as mp
import sys
import time
import warnings
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT, ROOT / "scripts" / "mech_role", ROOT / "scripts" / "arcgp", ROOT / "scripts" / "holdout_v2"):
    sys.path.insert(0, str(_p))
import ord_load as L  # noqa: E402

OUT = ROOT / "runs" / "results" / "holdout_v2"
PREREG = ROOT / "research" / "prereg" / "holdout_v2_prereg.md"
ADDENDUM = ROOT / "research" / "prereg" / "holdout_v2_addendum.md"
MANIFEST = OUT / "manifest.txt"
META_JSON, META_MD = OUT / "metadata.json", OUT / "metadata.md"
V1_JSON = OUT / "v1.json"
ROWS_JSON = OUT / "rows.json"
RES_JSON, RES_MD = OUT / "results.json", OUT / "results.md"
TABLES = ("K", "C")
SEEDS = 5
HZ_INDEX = {"K": 8, "C": 9}        # bootstrap stream of heterogeneity.boot_idx (continues heterogeneity.TABLES 0-7)
DEFAULT = {"K": ROOT / "data" / "raw" / "ord_v2" / f"{L.K_FILE_ID}.parquet",
           "C": ROOT / "data" / "raw" / "ord_v2" / f"{L.C_FILE_ID}.parquet"}


def budget_rule(N: int) -> int:
    """Pre-registered: B = 8 if N <= 24; 10 if 24 < N <= 64; 20 if N > 64."""
    return 8 if N <= 24 else (10 if N <= 64 else 20)


# ================================================================================================ design (no outcomes)
def design(tb: str, path) -> dict:
    """Outcome-blind design of one table: records with condition levels, tasks, names, attributes, grid, completeness
    (a cell counts as observed when an outcome value is recorded; the value itself is never read here)."""
    rows = L.read_rows(path)
    if tb == "K":
        rec = L.design_k(rows)
        present = [L.value_present_k(r) for _, r in rows]
        slots = L.k_catalyst_slots(rec)
        for x in rec:
            x["catalyst"] = slots[(x["rtype"], x["catalyst_name"])]
        factors = list(L.K_FACTORS)
        types = {}
        for x in rec:
            types.setdefault(x["task"], set()).add(x["rtype"])
        assert all(len(v) == 1 for v in types.values())
        order = sorted(types, key=lambda t: (next(iter(types[t])), t))
        cnt = Counter()
        names = {}
        for t in order:
            pre = "BH" if next(iter(types[t])).startswith("Buchwald") else "SM"
            cnt[pre] += 1
            names[t] = f"{pre}{cnt[pre]:02d}"
        attrs = {t: L.k_attributes(t) for t in order}
        extra = {t: {"reaction_type_record": next(iter(types[t])),
                     "electrophile": sorted({x["electrophile"] for x in rec if x["task"] == t}),
                     "aqueous_base": sorted({x["aqueous_base"] for x in rec if x["task"] == t}),
                     "subset": sorted({str(x["subset"]) for x in rec if x["task"] == t}),
                     "catalysts": sorted({x["catalyst_name"] for x in rec if x["task"] == t})} for t in order}
        substrates = {t: {"partner": (names[t], t)} for t in order}
        sim = L.tanimoto(order)
    else:
        rec = L.design_c(rows)
        present = [L.value_present_c(r) for _, r in rows]
        factors = list(L.C_FACTORS)
        sul = sorted({x["sulfonamide"] for x in rec})
        order = sorted({x["task"] for x in rec}, key=lambda t: (sul.index(t[0]), L.C_BA_NAMES.get(t[1], t[1])))
        names = {t: f"S{sul.index(t[0]) + 1:02d}/{L.C_BA_NAMES.get(t[1], t[1])}" for t in order}
        attrs = {t: L.c_attributes(*t) for t in order}
        extra = {t: {} for t in order}
        substrates = {t: {"sulfonamide": (names[t].split("/")[0], t[0]), "boronic_acid": (L.C_BA_NAMES.get(t[1]), t[1])}
                      for t in order}
        S1 = L.tanimoto(sul)
        bas = sorted({t[1] for t in order})
        S2 = L.tanimoto(bas)
        sim = np.array([[0.5 * (S1[sul.index(a[0]), sul.index(b[0])] + S2[bas.index(a[1]), bas.index(b[1])])
                         for b in order] for a in order])
    levels_all = {f: sorted({x[f] for x in rec}, key=str) for f in factors}
    task_cells, reps = {}, {}
    for x, ok in zip(rec, present):
        cell = tuple(x[f] for f in factors)
        if ok:
            task_cells.setdefault(x["task"], set()).add(cell)
        reps.setdefault(x["task"], Counter())[cell] += 1
    for t in order:
        task_cells.setdefault(t, set())
    if tb == "K":
        full = list(itertools.product(*[levels_all[f] for f in factors]))
        grid = {"rule": "catalyst x base x solvent, if complete", "factors": factors, "levels": levels_all,
                "n_cells": len(full)}
    else:
        g = L.largest_factorial(task_cells, levels_all)
        grid = {"rule": "largest fully crossed factorial (>= 2 factors, >= 20 cells) >= 90% complete for >= 90% of "
                        "tasks; largest = most factors, ties by more cells", **(g["chosen"] or {}),
                "max_cells_alternative": g["max_cells"],
                "by_n_factors": {str(k): {"factors": v["factors"], "n_cells": v["n_cells"],
                                          "levels": v["levels"], "held_fixed": v["held_fixed"]}
                                 for k, v in g["by_factors"].items()}}
        full = list(itertools.product(*[grid["levels"][f] for f in factors]))
    fullset = set(full)
    comp = {t: len(task_cells[t] & fullset) / len(full) for t in order}
    kept = [t for t in order if comp[t] >= 0.9 - 1e-12]
    rep_grid = {t: Counter(reps[t][c] for c in full) for t in order}
    rep_out = {t: sum(n for c, n in reps[t].items() if c not in fullset) for t in order}
    return {"table": tb, "path": str(path), "n_rows": len(rows), "n_present": int(sum(present)), "records": rec,
            "factors": factors, "levels_all": levels_all, "grid": grid, "cells": full, "order": order,
            "names": names, "attrs": attrs, "extra": extra, "substrates": substrates, "sim": sim,
            "task_cells": task_cells, "reps": reps, "completeness": comp, "kept_by_grid": kept,
            "rep_grid": rep_grid, "rows_outside_grid": rep_out, "N": len(full), "budget": budget_rule(len(full))}


def _attr_table(dz: dict) -> dict:
    keys = list(next(iter(dz["attrs"].values())))
    return {a: Counter(dz["attrs"][t][a] for t in dz["kept_by_grid"]) for a in keys}


def metadata_md(dz: dict) -> list:
    tb = dz["table"]
    L_ = [f"## {tb}: {'Koch indazole Suzuki / Buchwald-Hartwig' if tb == 'K' else 'Chan-Lam sulfonamide arylation'}",
          "", f"- File `{Path(dz['path']).name}`: {dz['n_rows']} reactions; an outcome value is recorded for "
          f"{dz['n_present']} of them (completeness only; no value was read).",
          f"- Factors and levels of the grid ({dz['grid']['rule']}):"]
    for f in dz["factors"]:
        lv = dz["grid"]["levels"][f]
        L_.append(f"  - **{f}** ({len(lv)}): " + ", ".join(f"`{x}`" for x in lv))
    L_.append(f"- Grid size N = {dz['N']} cells; budget by the pre-registered rule: B = {dz['budget']}.")
    if tb == "C":
        alt = dz["grid"]["max_cells_alternative"]
        L_.append(f"- All levels seen in the file: " + "; ".join(f"{f} {len(v)}" for f, v in dz["levels_all"].items()) +
                  f". Best factorial per number of factors: " + "; ".join(
                      f"{k} factors: {v['n_cells']} cells ({' x '.join(str(len(v['levels'][f])) for f in v['factors'])}"
                      f"{', held ' + str(v['held_fixed']) if v['held_fixed'] else ''})"
                      for k, v in sorted(dz["grid"]["by_n_factors"].items(), reverse=True)) +
                  f". Largest by cells alone: {alt['n_cells']} cells (same factorial)." if alt else "")
        L_.append(f"- Share of tasks >= 90% complete on the chosen factorial: "
                  f"{dz['grid'].get('share_tasks_complete', float('nan')):.3f}.")
    comps = Counter(round(c, 4) for c in dz["completeness"].values())
    L_.append(f"- Tasks: {len(dz['order'])}; grid completeness per task (share of the N cells with a recorded "
              f"outcome) -> number of tasks: {dict(sorted(comps.items()))}. Retained by the 90% grid rule: "
              f"{len(dz['kept_by_grid'])}; dropped: {len(dz['order']) - len(dz['kept_by_grid'])}. "
              "(The constant-outcome drop rule needs outcomes; it is applied at step 4.)")
    reps = Counter()
    for t in dz["order"]:
        reps.update(dz["rep_grid"][t])
    L_.append(f"- Replicate structure inside the grid (replicates per task x cell -> count): {dict(sorted(reps.items()))}"
              f". Reactions outside the grid (not used): {sum(dz['rows_outside_grid'].values())}.")
    if tb == "C":
        rt = Counter(tuple(sorted(dz["rep_grid"][t].items())) for t in dz["order"])
        L_.append("- Replicate pattern per task (replicates -> cells) -> number of tasks: " +
                  "; ".join(f"{dict(k)} -> {v}" for k, v in rt.items()))
    L_ += ["- Derived attributes (pre-registered RDKit rules; counts over retained tasks): " + "; ".join(
        f"{a}: " + ", ".join(f"{k} {v}" for k, v in c.items()) for a, c in _attr_table(dz).items()), ""]
    if tb == "K":
        L_ += ["| task | partner SMILES | reaction type (record) | (a) rtype | (b) carbon | (c) ring | (d) ortho | "
               "electrophile | product subset | completeness |", "|---|---|---|---|---|---|---|---|---|---|"]
        for t in dz["order"]:
            a, e = dz["attrs"][t], dz["extra"][t]
            L_.append(f"| {dz['names'][t]} | `{t}` | {e['reaction_type_record']} | {a['rtype']} | {a['carbon']} | "
                      f"{a['ring']} | {a['ortho']} | `{e['electrophile'][0]}` | {e['subset'][0]} | "
                      f"{dz['completeness'][t]:.2f} |")
        cats = sorted({(x["rtype"], x["catalyst_name"], x["catalyst"]) for x in dz["records"]})
        L_ += ["", "Catalyst factor (rule-application note in the addendum): reaction type / catalyst -> level", ""] + \
              [f"- {r} / {c} -> `{s}`" for r, c, s in cats]
    else:
        L_ += ["| task | sulfonamide SMILES | boronic acid | (a) boronic acid | (b) carbon | (c) heteroaromatic | "
               "(d) ortho | completeness |", "|---|---|---|---|---|---|---|---|"]
        for t in dz["order"]:
            a = dz["attrs"][t]
            L_.append(f"| {dz['names'][t]} | `{t[0]}` | `{t[1]}` | {a['boronic_acid']} | {a['carbon']} | "
                      f"{a['hetaryl']} | {a['ortho']} | {dz['completeness'][t]:.2f} |")
    S = dz["sim"]
    iu = np.triu_indices(len(S), 1)
    L_ += ["", f"Similarity kernel (Morgan r=2, 2048 bits, Tanimoto{'; pair = mean over the two components' if tb == 'C' else ''}"
           f"): off-diagonal median {np.median(S[iu]):.3f}, min {S[iu].min():.3f}, max {S[iu].max():.3f}; "
           f"min eigenvalue {np.linalg.eigvalsh(S).min():.2e}.", ""]
    return L_


def metadata(paths: dict):
    OUT.mkdir(parents=True, exist_ok=True)
    blocks, js = [], {}
    for tb in TABLES:
        dz = design(tb, paths[tb])
        blocks += metadata_md(dz)
        js[tb] = {"file": Path(dz["path"]).name, "n_rows": dz["n_rows"], "n_outcome_recorded": dz["n_present"],
                  "factors": dz["factors"], "grid": dz["grid"], "N": dz["N"], "budget": dz["budget"],
                  "tasks": [{"name": dz["names"][t], "task": t, "attrs": dz["attrs"][t], **dz["extra"][t],
                             "completeness": dz["completeness"][t],
                             "replicates": {str(k): v for k, v in dz["rep_grid"][t].items()}} for t in dz["order"]],
                  "kept_by_grid": [dz["names"][t] for t in dz["kept_by_grid"]],
                  "levels_all": dz["levels_all"]}
    head = ["# Test B: metadata of the two new tables (step 2, outcome-blind)", "",
            "Generated by `scripts/holdout_v2/run_v2.py metadata` (decoder `scripts/holdout_v2/protodec.py` on the "
            "official ORD schema `reaction.proto`). Lists factors, levels, tasks, substrate structures, derived "
            "attributes, completeness and replicate structure only. No outcome value or outcome statistic was read "
            "or printed: completeness counts whether an outcome value is recorded, nothing else.", ""]
    META_MD.write_text("\n".join(head + blocks) + "\n")
    META_JSON.write_text(json.dumps(js, indent=1, default=str))
    print(META_MD.read_text())


# ================================================================================================ tables (step >= 4)
def build(tb: str, path, synthetic: int | None = None) -> dict:
    """run_holdout.table_data-format dict of table tb (reads outcomes). Constant tasks are dropped (never targets or
    sources), then attributes constant over the retained tasks are dropped; replicates averaged.
    synthetic = seed: SMOKE TEST ONLY -- every outcome is replaced by a random additive + interaction surface (no
    recorded outcome is read); used to check the pipeline end to end before the freeze."""
    import tables as T
    from chemharness import arcgp as A
    dz = design(tb, path)
    vals = {}
    if synthetic is None:
        rows = L.read_rows(path)
        outc = L.outcome_k if tb == "K" else L.outcome_c
        for x, (_, r) in zip(dz["records"], rows):
            v = outc(r)
            if v is None:
                continue
            vals.setdefault((x["task"], tuple(x[f] for f in dz["factors"])), []).append(float(v))
    else:
        rng = np.random.default_rng(synthetic)
        eff = {f: {lv: rng.normal() for lv in dz["grid"]["levels"][f]} for f in dz["factors"]}
        for t in dz["order"]:
            tw = rng.normal(size=len(dz["factors"]))
            for c in dz["cells"]:
                vals[(t, c)] = [float(np.exp(sum(w * eff[f][lv] for w, f, lv in zip(tw, dz["factors"], c))) +
                                      0.1 * rng.random())]
    factors, cells = dz["factors"], dz["cells"]
    cs, dropped_const = [], []
    for t in dz["kept_by_grid"]:
        obs = [c for c in cells if (t, c) in vals]
        y = np.array([np.mean(vals[(t, c)]) for c in obs])
        cands = [T._cond(factors, tuple(str(v) for v in c)) for c in obs]
        tc = T.TCampaign(tb, dz["names"][t], dict(dz["attrs"][t]), list(factors), cands, y, dz["substrates"][t],
                         {"task": t})
        if y.std() < 1e-9:
            dropped_const.append(dz["names"][t])
            continue
        cs.append(tc)
    keep_idx = [dz["order"].index(c.meta["task"]) for c in cs]
    akeys = list(cs[0].attrs)
    const_attrs = [a for a in akeys if len({c.attrs[a] for c in cs}) == 1]
    for c in cs:
        for a in const_attrs:
            c.attrs.pop(a)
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
    attrs = {a: [c.attrs[a] for c in cs] for a in akeys if a not in const_attrs}
    sim = dz["sim"][np.ix_(keep_idx, keep_idx)]
    D = A.build_dictionary(attrs, sim)
    const = np.array([c.y.std() < 1e-9 for c in cs])
    return {"cs": cs, "factors": factors, "shape": shape, "basis": basis, "Y": Y, "idx": idx, "D": D,
            "const": const, "names": [c.name for c in cs], "attrs": attrs, "sim": sim,
            "_info": {"dropped_constant": dropped_const, "dropped_attributes_constant": const_attrs,
                      "dropped_by_grid": [dz["names"][t] for t in dz["order"] if t not in dz["kept_by_grid"]],
                      "budget": dz["budget"], "N": dz["N"], "n_tasks": len(cs), "dictionary": D.names,
                      "dictionary_dropped": D.dropped,
                      "missing_cells": int(np.isnan(Y).sum())}}


def register(tb: str, d: dict):
    """Registers table tb with the frozen modules' caches (run_loco._DATA, tables._CACHE, seq_eval / run_holdout
    budgets), so their jobs (which call run_holdout.table_data / tables.load) find it."""
    import run_holdout as H
    import run_loco as R
    import seq_eval as SE
    import tables as T
    B = d["_info"]["budget"]
    R._DATA[tb] = d
    T._CACHE[tb] = d["cs"]
    SE.BUDGET[tb], SE.SEEDS[tb] = B, SEEDS
    H.BUDGET[tb] = B


def load_tables(paths: dict, synthetic: int | None = None) -> dict:
    out = {}
    for tb in TABLES:
        d = build(tb, paths[tb], synthetic)
        register(tb, d)
        out[tb] = d
    return out


# ================================================================================================ arms (step 6)
ARC_ARMS = ("v3", "shared_support", "shared_tied", "v3_evidence", "shared_tied_evidence")
ARM_ORDER = ("v3", "contextual_gp", "shared_support", "shared_tied", "v3_evidence", "shared_tied_evidence", "rgpe",
             "mtgp", "uniform", "cold", "random")
PRIMARY = ("contextual_gp", "shared_support")
SECONDARY = ("rgpe", "mtgp")
DESCRIPTIVE = ("shared_tied", "v3_evidence", "shared_tied_evidence", "uniform", "cold", "random")


def run_table(tb: str, workers: int, limit: int | None = None) -> list:
    """Every arm once on every target of table tb (frozen jobs; fork pool)."""
    import ablation_shared as AB
    import contextual_gp as CG
    import run_holdout as H
    import run_loco as R
    import transfer_bo as TB
    d = R._DATA[tb]
    cs = d["cs"]
    n = len(cs) if limit is None else limit
    ctx = mp.get_context("fork")
    t0 = time.time()
    TB.GRIDS[tb] = TB.build_grid(cs)
    with ctx.Pool(workers) as p:
        TB.SRC[tb] = dict(p.map(TB.fit_source, [(tb, i) for i in range(len(cs))], chunksize=1))
    with ctx.Pool(workers) as p:
        abl = p.map(AB.job, [("holdout", tb, i, ARC_ARMS) for i in range(n)], chunksize=1)
        print(f"[run] {tb} ARC-GP arms {time.time() - t0:.0f}s", flush=True)
        cgp = p.map(CG.job, [(tb, i, "holdout") for i in range(n)], chunksize=1)
        tbo = p.map(H.tbo_job, [(tb, i) for i in range(n)], chunksize=1)
        con = p.map(H.context_job, [(tb, i) for i in range(n)], chunksize=1)
        cor = p.map(H.corner_job, [(tb, i, "uniform") for i in range(n)], chunksize=1)
    rows = []
    for i in range(n):
        nm = cs[i].name
        assert abl[i]["target"] == cgp[i]["target"] == tbo[i]["target"] == con[i]["target"] == cor[i]["target"] == nm
        r = {"target": nm, "n_sources": abl[i]["n_sources"], "res": {}}
        r["res"].update(abl[i]["res"])
        r["res"]["contextual_gp"] = {k: cgp[i][k] for k in ("steps", "per_seed", "regret", "first_rel", "walk", "hyper",
                                                             "kernels")}
        r["res"].update(tbo[i]["res"])
        r["res"]["uniform"] = {k: cor[i][k] for k in ("steps", "per_seed", "regret", "first_rel", "form",
                                                       "harness_steps", "harness_form")}
        r["res"].update(con[i]["res"])
        r["res"] = {a: r["res"][a] for a in ARM_ORDER}
        rows.append(r)
    print(f"[run] {tb}: {n} targets, " + ", ".join(f"{a} {np.mean([r['res'][a]['steps'] for r in rows]):.2f}"
                                                   for a in ARM_ORDER) + f"  {time.time() - t0:.0f}s", flush=True)
    return rows


# ================================================================================================ analysis
def pair(a, b) -> dict:
    """Paired campaign bootstrap of mean(a - b): 4000 resamples, fresh generators (seed 0 CI, seed 1 p), two-sided p."""
    import run_loco as R
    import seq_eval as SE
    dd = np.asarray(a, float) - np.asarray(b, float)
    return {"d": float(dd.mean()), "ci": SE.boot(dd, np.random.default_rng(0)),
            "p": R.boot_p(dd, np.random.default_rng(1)), "n_fewer": int((dd < 0).sum()), "n_more": int((dd > 0).sum()),
            "n_tie": int((dd == 0).sum()), "identical": bool(np.all(dd == 0))}


def holm(ps: list) -> list:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    run, out = 0.0, [1.0] * len(ps)
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        out[i] = run
    return out


def spearman_exact(x, y) -> dict:
    """Spearman rho with the exact two-sided permutation p over all orderings (vectorised)."""
    from scipy.stats import rankdata
    rx, ry = rankdata(x), rankdata(y)
    rx, ry = (rx - rx.mean()) / np.sqrt(((rx - rx.mean()) ** 2).sum()), (ry - ry.mean()) / np.sqrt(((ry - ry.mean()) ** 2).sum())
    obs = float(rx @ ry)
    it = itertools.permutations(range(len(rx)))
    hit = tot = 0
    while True:
        chunk = np.array(list(itertools.islice(it, 200000)), dtype=np.int64)
        if not len(chunk):
            break
        vals = rx[chunk] @ ry
        hit += int((np.abs(vals) >= abs(obs) - 1e-12).sum())
        tot += len(chunk)
    return {"spearman": obs, "perm_p": hit / tot, "n": len(rx)}


def map_supports(rows: list, arm: str, factors: list) -> dict:
    """MAP support per factor (main term) of an ARC arm's decision-focused structure, counted over targets, plus the
    mean posterior marginal of each support."""
    out = {"map_counts": {}, "marginal_mean": {}}
    for f in factors:
        out["map_counts"][f] = dict(Counter(r["res"][arm]["decision"]["map"][f] for r in rows).most_common())
        mm = {}
        for r in rows:
            for h, p in r["res"][arm]["decision"]["marginals"].get(f, {}).items():
                mm[h] = mm.get(h, 0.0) + p / len(rows)
        out["marginal_mean"][f] = dict(sorted(((h, round(v, 4)) for h, v in mm.items()), key=lambda kv: -kv[1]))
    pairs = {}
    for a_, b_ in itertools.combinations(factors, 2):
        pairs[f"{a_} vs {b_}"] = int(sum(r["res"][arm]["decision"]["map"][a_] != r["res"][arm]["decision"]["map"][b_]
                                         for r in rows))
    out["targets_with_different_map_support"] = pairs
    out["joint_map_counts"] = dict(Counter("; ".join(f"{f}={r['res'][arm]['decision']['map'][f]}" for f in factors)
                                           for r in rows).most_common(5))
    return out


def analyse(rows_by_tb: dict, data: dict, v1: dict) -> dict:
    import heterogeneity as HZ
    import seq_eval as SE
    res = {"tables": {}}
    for tb, rows in rows_by_tb.items():
        d = data[tb]
        cs = {c.name: c for c in d["cs"]}
        steps = {a: np.array([r["res"][a]["steps"] for r in rows]) for a in ARM_ORDER}
        s = {"n": len(rows), "budget": d["_info"]["budget"], "N": d["_info"]["N"], "means": {}, "paired": {}}
        for a in ARM_ORDER:
            e = {"mean": float(steps[a].mean()), "ci": SE.boot(steps[a], np.random.default_rng(0)),
                 "regret": float(np.mean([r["res"][a]["regret"] for r in rows])),
                 "first_rel": float(np.mean([r["res"][a]["first_rel"] for r in rows]))}
            if "walk" in rows[0]["res"][a]:
                e["walk"] = float(np.mean([r["res"][a]["walk"] for r in rows]))
            s["means"][a] = e
        for a in ARM_ORDER[1:]:
            s["paired"][a] = pair(steps["v3"], steps[a])
        v3, st, v3e, ste, cg = (steps[a] for a in ("v3", "shared_tied", "v3_evidence", "shared_tied_evidence",
                                                   "contextual_gp"))
        z = np.zeros(len(v3))
        s["shapley"] = {
            "S": {"label": "per-term main-term structure: 1/2[(v3 - shared_tied) + (v3_evidence - shared_tied_evidence)]",
                  **pair(0.5 * ((v3 - st) + (v3e - ste)), z)},
            "W": {"label": "decision vs evidence weights: 1/2[(v3 - v3_evidence) + (shared_tied - shared_tied_evidence)]",
                  **pair(0.5 * ((v3 - v3e) + (st - ste)), z)},
            "SxW": {"label": "interaction: (v3 - shared_tied) - (v3_evidence - shared_tied_evidence)",
                    **pair((v3 - st) - (v3e - ste), z)},
            "rest": {"label": "shared_tied_evidence - contextual GP", **pair(ste, cg)},
            "total": {"label": "v3 - contextual GP", **pair(v3, cg)}}
        assert np.isclose(s["shapley"]["S"]["d"] + s["shapley"]["W"]["d"] + s["shapley"]["rest"]["d"],
                          s["shapley"]["total"]["d"])
        s["map_v3"] = map_supports(rows, "v3", d["factors"])
        s["map_shared_support"] = map_supports(rows, "shared_support", d["factors"])
        s["diag_v3"] = {k: float(np.nanmean([r["res"]["v3"]["decision"][k] for r in rows]))
                        for k in ("eta", "K", "map_w", "ess", "common_mass", "common_np_mass", "prior_common_mass")}
        s["floor_near_optimal_cells"] = float(np.mean([int((cs[r["target"]].rel >= 0.95).sum()) for r in rows]))
        s["n_cells"] = float(np.mean([len(cs[r["target"]].y) for r in rows]))
        s["harness_agreement_uniform"] = f"{sum(r['res']['uniform']['steps'] == r['res']['uniform']['harness_steps'] for r in rows)}/{len(rows)}"
        th = {}
        for r in rows:
            for k, val in r["res"]["contextual_gp"]["hyper"]["theta"].items():
                th.setdefault(k, []).append(val)
        s["cgp_theta_median"] = {k: float(np.median(x)) for k, x in th.items()}
        res["tables"][tb] = s
    for fam, arms in (("primary", PRIMARY), ("secondary", SECONDARY)):
        items = [(tb, a) for tb in rows_by_tb for a in arms]
        for (tb, a), q in zip(items, holm([res["tables"][tb]["paired"][a]["p"] for tb, a in items])):
            res["tables"][tb]["paired"][a]["p_holm"] = q
            res["tables"][tb]["paired"][a]["family"] = fam
        res[f"{fam}_family"] = [f"v3 - {a} on {tb}" for tb, a in items]
    # §6: V1 prediction check
    pred = {}
    for tb in rows_by_tb:
        band = v1["tables"][tb]["band"]
        p = res["tables"][tb]["paired"]["contextual_gp"]
        held = (p["d"] <= -1.0 and p["ci"][1] < 0) if band == "high" else (abs(p["d"]) <= 0.5 if band == "low" else None)
        pred[tb] = {"v1": v1["tables"][tb]["v1"], "band": band, "prediction": PRED[band], "d": p["d"], "ci": p["ci"],
                    "held": held}
    res["v1_prediction"] = pred
    # §7: decision rule
    holds = {tb: {k: bool(res["tables"][tb]["paired"][a]["d"] < 0 and res["tables"][tb]["paired"][a]["p_holm"] < 0.05)
                  for k, a in (("P1", "contextual_gp"), ("P2", "shared_support"))} for tb in rows_by_tb}
    worse = {tb: bool(res["tables"][tb]["paired"]["contextual_gp"]["d"] > 0.5 and
                      res["tables"][tb]["paired"]["contextual_gp"]["ci"][0] > 0) for tb in rows_by_tb}
    if any(h["P1"] and h["P2"] for h in holds.values()) and not any(worse.values()):
        branch = "restore"
        txt = ("Restore per-term structure learning as the centre of the method (P1 and P2 hold on a new table and "
               "CGP is not clearly better on any).")
    elif any(h["P1"] for h in holds.values()):
        branch = "P1 only"
        txt = ("Claim that learned structure with decision-focused weights beats a shared-context GP; per-term "
               "structure stays a descriptive finding of the atlas.")
    else:
        branch = "A"
        txt = ("Keep the conservative framing (A): the contribution is decision-focused structure learning; 'local "
               "features beat global similarity' is supported jointly by ARC-GP and the contextual GP; 'different "
               "features per condition' is descriptive only.")
    res["decision"] = {"per_table": holds, "cgp_clearly_better": worse, "branch": branch, "text": txt}
    # exploratory: 10-table Spearman of V1 with v3 - CGP (8 of 10 tables seen before)
    stored = json.loads((ROOT / "runs" / "results" / "arcgp" / "heterogeneity.json").read_text())
    Hs, Ds, labs = [], [], []
    for k, (short, tbn, kind) in enumerate(HZ.TABLES):
        Hs.append(stored["exploratory"]["tables"][k]["v1"])
        Ds.append(float(np.mean(list(HZ.gains(tbn, kind)["cgp"].values()))))
        labs.append(short)
    for tb in rows_by_tb:
        Hs.append(v1["tables"][tb]["v1"])
        Ds.append(res["tables"][tb]["paired"]["contextual_gp"]["d"])
        labs.append(tb)
    multi = [i for i, l in enumerate(labs) if l not in ("T5", "H2")]
    res["exploratory_v1_gain"] = {"tables": labs, "V1": Hs, "v3_minus_cgp": Ds, "all": spearman_exact(Hs, Ds),
                                  "multi_factor": spearman_exact([Hs[i] for i in multi], [Ds[i] for i in multi]),
                                  "note": "exploratory: 8 of the tables were seen before the prediction"}
    return res


def _fmt(e):
    return f"{e['mean']:.2f} [{e['ci'][0]:.2f}, {e['ci'][1]:.2f}]"


def _d(p, holm_=False):
    s = f"{p['d']:+.2f} [{p['ci'][0]:+.2f}, {p['ci'][1]:+.2f}]"
    if p.get("identical"):
        return s + " (identical)"
    return s + f" (p {p['p']:.3f}" + (f"; Holm {p['p_holm']:.3f}" if holm_ and "p_holm" in p else "") + ")"


def write_md(res: dict, meta: dict):
    tbs = list(res["tables"])
    L_ = ["# Test B: ARC-GP v3 vs the contextual GP and the shared-support ablation on two new ORD tables (run once)",
          "", "Generated by `scripts/holdout_v2/run_v2.py run` under `runs/results/holdout_v2/manifest.txt` "
          "(pre-registration `research/prereg/holdout_v2_prereg.md`, addendum `holdout_v2_addendum.md`). Metric: "
          "experiments to the first relative response >= 0.95 (budget + 1 if never), mean over 5 seeds per task; lower "
          "is better. d = v3 - arm (negative = ARC-GP v3 faster). Paired campaign bootstrap (4,000), two-sided p. "
          "Counts = v3 faster / slower / tied (tasks). Leave-one-task-out targets share sources, so the bootstrap "
          "treats dependent tasks as independent.", ""]
    L_ += ["| table | tasks | grid N | budget | floor (cells >= 95% of max, mean per task) | V1 |", "|---|---|---|---|---|---|"]
    for tb in tbs:
        s = res["tables"][tb]
        L_.append(f"| {tb} | {s['n']} | {s['N']} | {s['budget']} | {s['floor_near_optimal_cells']:.2f} | "
                  f"{res['v1_prediction'][tb]['v1']:.4f} |")
    L_ += ["", "## Primary family (Holm over 4)", "", "| test | " + " | ".join(tbs) + " |", "|---|" + "---|" * len(tbs)]
    for a, lab in (("contextual_gp", "P1: v3 - contextual GP"), ("shared_support", "P2: v3 - shared_support")):
        L_.append(f"| {lab} | " + " | ".join(f"{_d(res['tables'][tb]['paired'][a], True)} "
                                            f"{res['tables'][tb]['paired'][a]['n_fewer']}/"
                                            f"{res['tables'][tb]['paired'][a]['n_more']}/"
                                            f"{res['tables'][tb]['paired'][a]['n_tie']}" for tb in tbs) + " |")
    L_ += ["", "## Secondary family (Holm over 4)", "", "| test | " + " | ".join(tbs) + " |", "|---|" + "---|" * len(tbs)]
    for a in SECONDARY:
        L_.append(f"| v3 - {a.upper()} | " + " | ".join(f"{_d(res['tables'][tb]['paired'][a], True)} "
                                                       f"{res['tables'][tb]['paired'][a]['n_fewer']}/"
                                                       f"{res['tables'][tb]['paired'][a]['n_more']}/"
                                                       f"{res['tables'][tb]['paired'][a]['n_tie']}" for tb in tbs) + " |")
    L_ += ["", "## Every arm (descriptive)", "", "| arm | " + " | ".join(f"{tb} steps [95% CI]" for tb in tbs) + " | " +
           " | ".join(f"{tb} v3 - arm (p) f/s/t" for tb in tbs) + " | " + " | ".join(f"{tb} regret / first rel / walk"
                                                                          for tb in tbs) + " |",
           "|---|" + "---|" * (3 * len(tbs))]
    for a in ARM_ORDER:
        cells = [_fmt(res["tables"][tb]["means"][a]) for tb in tbs]
        cells += ["-" if a == "v3" else f"{_d(res['tables'][tb]['paired'][a])} {res['tables'][tb]['paired'][a]['n_fewer']}/"
                  f"{res['tables'][tb]['paired'][a]['n_more']}/{res['tables'][tb]['paired'][a]['n_tie']}" for tb in tbs]
        cells += [f"{res['tables'][tb]['means'][a]['regret']:.3f} / {res['tables'][tb]['means'][a]['first_rel']:.2f} / "
                  f"{res['tables'][tb]['means'][a].get('walk', float('nan')):.2f}" for tb in tbs]
        L_.append(f"| {'**' + a + '**' if a == 'v3' else a} | " + " | ".join(cells) + " |")
    L_ += ["", "Uniform corner vs the original harness code (campaigns with identical steps): " +
           ", ".join(f"{tb} {res['tables'][tb]['harness_agreement_uniform']}" for tb in tbs), "",
           "## Shapley split of v3 - contextual GP (descriptive)", "",
           "S = per-term main-term structure, W = decision vs evidence structure weights; S + W + rest = total.", "",
           "| part | meaning | " + " | ".join(tbs) + " |", "|---|---|" + "---|" * len(tbs)]
    for k in ("S", "W", "SxW", "rest", "total"):
        L_.append(f"| {k} | {res['tables'][tbs[0]]['shapley'][k]['label']} | " +
                  " | ".join(_d(res["tables"][tb]["shapley"][k]) for tb in tbs) + " |")
    L_ += ["", "## MAP supports per factor (v3, decision-focused MAP structure; counts over targets)", ""]
    for tb in tbs:
        m = res["tables"][tb]["map_v3"]
        L_.append(f"**{tb}**")
        L_.append("")
        for f, c in m["map_counts"].items():
            L_.append(f"- {f}: " + "; ".join(f"`{h}` x{n}" for h, n in c.items()) + " | mean marginal: " +
                      "; ".join(f"`{h}` {p:.2f}" for h, p in list(m["marginal_mean"][f].items())[:4]))
        L_.append("- targets whose MAP supports differ: " + ", ".join(f"{k}: {v}/{res['tables'][tb]['n']}"
                                                                     for k, v in m["targets_with_different_map_support"].items()))
        L_.append("- most frequent joint MAP: " + "; ".join(f"`{k}` x{v}" for k, v in m["joint_map_counts"].items()))
        dg = res["tables"][tb]["diag_v3"]
        L_.append(f"- v3 structure weights: ESS {dg['ess']:.1f} of K = {dg['K']:.0f}; mass on common-support structures "
                  f"{dg['common_mass']:.3f} (prior {dg['prior_common_mass']:.3f}); eta {dg['eta']:.2f}")
        L_.append("- contextual GP context-kernel weights (median theta): " + ", ".join(
            f"{k} {v:.3g}" for k, v in res["tables"][tb]["cgp_theta_median"].items()))
        L_.append("")
    L_ += ["## §6 V1 prediction check", "", "| table | V1 | band | prediction | v3 - CGP [95% CI] | held |", "|---|---|---|---|---|---|"]
    for tb, p in res["v1_prediction"].items():
        L_.append(f"| {tb} | {p['v1']:.4f} | {p['band']} | {p['prediction']} | {p['d']:+.2f} [{p['ci'][0]:+.2f}, "
                  f"{p['ci'][1]:+.2f}] | {p['held']} |")
    ex = res["exploratory_v1_gain"]
    L_ += ["", f"Exploratory ({ex['note']}): Spearman of V1 with v3 - CGP over {ex['all']['n']} tables = "
           f"{ex['all']['spearman']:+.2f} (exact permutation p {ex['all']['perm_p']:.3f}); multi-factor tables only "
           f"({ex['multi_factor']['n']}): {ex['multi_factor']['spearman']:+.2f} (p {ex['multi_factor']['perm_p']:.3f}). "
           "Tables: " + ", ".join(f"{t} ({h:.4f}, {g:+.2f})" for t, h, g in zip(ex["tables"], ex["V1"], ex["v3_minus_cgp"])),
           "", "## §7 decision rule", ""]
    dc = res["decision"]
    L_ += [f"- per table: " + "; ".join(f"{tb}: P1 {h['P1']}, P2 {h['P2']}, CGP clearly better "
                                       f"{dc['cgp_clearly_better'][tb]}" for tb, h in dc["per_table"].items()),
           f"- **branch: {dc['branch']}** -- {dc['text']}", ""]
    if res.get("deviations"):
        L_ += ["## Deviations / disclosures", ""] + [f"- {x}" for x in res["deviations"]]
    RES_MD.write_text("\n".join(L_) + "\n")


# ================================================================================================ manifest (step 5)
DATA_FILES = [DEFAULT["K"], DEFAULT["C"]]
DOCS = [PREREG, ADDENDUM, META_MD, META_JSON, V1_JSON]
EXTRA_CODE = ["scripts/holdout_v2/reaction.proto", "tests/test_holdout_v2.py", "tests/test_arcgp.py",
              "tests/test_arcgp_shared.py"]
STORED = ["runs/results/arcgp/heterogeneity.json", "runs/results/arcgp/contextual.json",
          "runs/results/arcgp/holdout.json", "runs/results/arcgp/dev_v3.json",
          "runs/results/mech_role/transfer_bo.json"]


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def code_files() -> list:
    """Every repository module the run imports (frozen and new), found from sys.modules after importing them."""
    import ablation_shared  # noqa: F401
    import contextual_gp  # noqa: F401
    import heterogeneity  # noqa: F401
    import run_holdout  # noqa: F401
    import protodec  # noqa: F401
    mods = []
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        if f and Path(f).resolve().is_relative_to(ROOT) and ".venv" not in Path(f).parts:
            mods.append(str(Path(f).resolve().relative_to(ROOT)))
    mods.append(str(Path(__file__).resolve().relative_to(ROOT)))
    return sorted(set(mods) | set(EXTRA_CODE))


def freeze(paths: dict, reason: str | None):
    if MANIFEST.exists() and not reason:
        raise SystemExit("manifest exists; re-freezing needs --reason")
    Lm = ["# Test B manifest (sha256). Written by scripts/holdout_v2/run_v2.py freeze (step 5 of the pre-registration).",
          f"# created {time.strftime('%Y-%m-%d %H:%M:%S')}" + (f"; re-freeze reason: {reason}" if reason else ""),
          "# code (frozen at c717ba5 and new), data, pre-registration, addendum, step-2 / step-4 outputs, stored result",
          "# files read by the exploratory V1 correlation.", ""]
    for f in code_files():
        Lm.append(f"{sha(ROOT / f)}  {f}")
    for p in [paths["K"], paths["C"]]:
        Lm.append(f"{sha(p)}  {Path(p).resolve().relative_to(ROOT)}")
    for p in DOCS:
        Lm.append(f"{sha(p)}  {p.relative_to(ROOT)}")
    for f in STORED:
        Lm.append(f"{sha(ROOT / f)}  {f}")
    MANIFEST.write_text("\n".join(Lm) + "\n")
    print(MANIFEST.read_text())


def check_manifest():
    if not MANIFEST.exists():
        raise SystemExit("no manifest: run `freeze` first")
    bad = []
    for line in MANIFEST.read_text().splitlines():
        parts = line.split("  ", 1)
        if len(parts) == 2 and len(parts[0]) == 64:
            if not (ROOT / parts[1]).exists() or sha(ROOT / parts[1]) != parts[0]:
                bad.append(parts[1])
    if bad:
        raise SystemExit(f"manifest mismatch, refusing to run: {bad}")


# ================================================================================================ V1 (step 4)
def v1_of(d: dict, k: int) -> dict:
    """V1 (full-covariance heterogeneity plug-in) on all non-constant tasks of a table, with heterogeneity.py's
    functions exactly as heterogeneity.expl_table_job computes it; bootstrap CI from heterogeneity.boot_idx(k, C)."""
    import heterogeneity as HZ
    from chemharness import arcgp as A
    basis, names = d["basis"], d["names"]
    tasks = [i for i in range(len(names)) if not d["const"][i]]
    C = len(tasks)
    main = [e for e, t in enumerate(basis.terms) if t.kind == "main"]
    if len(main) == 1:
        return {"v1": 0.0, "ci": [0.0, 0.0], "n_tasks": C}
    Ys, _, _ = A.prepare_sources(d["Y"][tasks], basis)
    Dset = d["D"].restrict(tasks)
    Zs = [basis.project(Ys, basis.terms[e]) for e in main]
    Ws = [Z @ Z.T for Z in Zs]
    ds = np.array([basis.terms[e].d for e in main], float)
    eps = np.array([np.trace(W) / (C * basis.N) for W in Ws])
    LA, LJ = HZ.node_lml(Dset.G, Dset.names, Ws, list(ds.astype(int)))
    lq = HZ.node_logq(LA, LJ)
    v1 = float(HZ.plug_full(lq, eps, ds, np.ones((C, 1)) / C)[0])
    idx = HZ.boot_idx(k, C)
    boot = np.concatenate([HZ.plug_full(lq, eps, ds, np.stack([np.bincount(r, minlength=C) for r in idx[s:s + 250]],
                                                                1) / C) for s in range(0, HZ.NB, 250)])
    return {"v1": v1, "ci": HZ._ci(boot), "n_tasks": C, "kernels": Dset.names, "kernels_dropped": Dset.dropped}


PRED = {"high": "ARC-GP - CGP <= -1.0 experiments with the 95% CI excluding 0",
        "low": "ARC-GP - CGP within +/-0.5 (a tie)", "mid": "no directional prediction"}


def v1_band(v: float) -> str:
    """Pre-registered §6 bands: >= 0.015 high; <= 0.010 low; otherwise mid."""
    return "high" if v >= 0.015 else ("low" if v <= 0.010 else "mid")


def v1_step(paths: dict):
    import heterogeneity as HZ
    t0 = time.time()
    check = {}
    for short, tb, kind in (HZ.TABLES[0], HZ.TABLES[5]):          # T1 (SUZUKI, dev) and H1 (holdout)
        k = [x[0] for x in HZ.TABLES].index(short)
        check[short] = {"recomputed": v1_of(HZ.table_data(tb, kind), k)["v1"]}
    stored = {t["table"]: t["v1"] for t in json.loads((ROOT / "runs" / "results" / "arcgp" / "heterogeneity.json")
                                                      .read_text())["exploratory"]["tables"]}
    for short in check:
        check[short]["stored"] = stored[short]
        check[short]["equal"] = bool(abs(check[short]["stored"] - check[short]["recomputed"]) < 1e-12)
    data = load_tables(paths)
    out = {"computed": time.strftime("%Y-%m-%d %H:%M:%S"), "wrapper_check": check, "tables": {}}
    for tb in TABLES:
        d = data[tb]
        r = v1_of(d, HZ_INDEX[tb])
        r.update({"band": v1_band(r["v1"]), "prediction": PRED[v1_band(r["v1"])], **d["_info"]})
        out["tables"][tb] = r
    V1_JSON.write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1, default=str))
    print(f"[v1] {time.time() - t0:.0f}s")


# ================================================================================================ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["metadata", "v1", "freeze", "run", "report", "smoke"])
    ap.add_argument("--k", default=str(DEFAULT["K"]))
    ap.add_argument("--c", default=str(DEFAULT["C"]))
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("--reason", default=None, help="freeze: re-freeze reason")
    ap.add_argument("--rerun-reason", default=None)
    ap.add_argument("--limit", type=int, default=2, help="smoke: targets per table")
    ap.add_argument("--out", default=None, help="smoke: output file (outside the repo)")
    a = ap.parse_args()
    warnings.simplefilter("ignore", RuntimeWarning)
    paths = {"K": Path(a.k), "C": Path(a.c)}
    if a.cmd == "metadata":
        metadata(paths)
    elif a.cmd == "v1":
        v1_step(paths)
    elif a.cmd == "freeze":
        freeze(paths, a.reason)
    elif a.cmd == "smoke":
        # synthetic outcomes only (no recorded outcome is read); checks the pipeline end to end
        data = load_tables(paths, synthetic=12345)
        rows = {tb: run_table(tb, a.workers, a.limit) for tb in TABLES}
        v1 = {"tables": {tb: {"v1": 0.0, "band": "low"} for tb in TABLES}}
        res = analyse(rows, data, v1)
        txt = json.dumps({"rows": rows, "res": res}, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
        Path(a.out).write_text(txt)
        print("[smoke] ok:", {tb: {k: v["mean"] for k, v in res["tables"][tb]["means"].items()} for tb in TABLES})
    elif a.cmd == "run":
        check_manifest()
        if ROWS_JSON.exists() and not a.rerun_reason:
            raise SystemExit("rows.json exists: test B is run once (a documented crash fix needs --rerun-reason)")
        v1 = json.loads(V1_JSON.read_text())
        data = load_tables(paths)
        started = time.strftime("%Y-%m-%d %H:%M:%S")
        rows = {tb: run_table(tb, a.workers) for tb in TABLES}
        out = {"started": started, "finished": time.strftime("%Y-%m-%d %H:%M:%S"), "manifest_sha256": sha(MANIFEST),
               "rerun_reason": a.rerun_reason, "rows": rows}
        ROWS_JSON.write_text(json.dumps(out, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
        report(paths, data)
        print("STAGE testB-done", flush=True)
    elif a.cmd == "report":
        report(paths)


DEVIATIONS: list = []


def report(paths: dict, data: dict | None = None):
    st = json.loads(ROWS_JSON.read_text())
    v1 = json.loads(V1_JSON.read_text())
    data = data or load_tables(paths)
    res = analyse(st["rows"], data, v1)
    res.update({"started": st["started"], "finished": st["finished"], "manifest_sha256": st["manifest_sha256"],
                "rerun_reason": st["rerun_reason"], "deviations": DEVIATIONS})
    RES_JSON.write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    write_md(res, {})
    print(RES_MD.read_text())


if __name__ == "__main__":
    main()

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
def build(tb: str, path) -> dict:
    """run_holdout.table_data-format dict of table tb (reads outcomes). Constant tasks are dropped (never targets or
    sources), then attributes constant over the retained tasks are dropped; replicates averaged."""
    import tables as T
    from chemharness import arcgp as A
    dz = design(tb, path)
    rows = L.read_rows(path)
    outc = L.outcome_k if tb == "K" else L.outcome_c
    vals = {}
    for x, (_, r) in zip(dz["records"], rows):
        v = outc(r)
        if v is None:
            continue
        vals.setdefault((x["task"], tuple(x[f] for f in dz["factors"])), []).append(float(v))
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


def load_tables(paths: dict) -> dict:
    out = {}
    for tb in TABLES:
        d = build(tb, paths[tb])
        register(tb, d)
        out[tb] = d
    return out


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
    ap.add_argument("cmd", choices=["metadata", "v1"])
    ap.add_argument("--k", default=str(DEFAULT["K"]))
    ap.add_argument("--c", default=str(DEFAULT["C"]))
    a = ap.parse_args()
    warnings.simplefilter("ignore", RuntimeWarning)
    paths = {"K": Path(a.k), "C": Path(a.c)}
    if a.cmd == "metadata":
        metadata(paths)
    elif a.cmd == "v1":
        v1_step(paths)


if __name__ == "__main__":
    main()

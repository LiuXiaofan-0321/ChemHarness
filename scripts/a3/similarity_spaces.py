"""A3 (research/prereg/similarity_vs_structure_prereg.md, Amendment 1): description-space vs effect-space similarity of
tasks on the five held-out tables H1, H2 (= H2b cut), H3, K, C, with the tasks and grids of their sequential runs.

Effect-space similarity E(i, j): Pearson correlation of the two tasks' outcome profiles over the grid cells observed in
both (profile = outcome / task max, centred).

Description-space similarities
  (a) Morgan Tanimoto (r = 2, 2048 bits) of the varying substrate(s), where SMILES exist: K = coupling partner, C = mean
      of the sulfonamide and boronic-acid matrices (both = the sequential runs' kernel). H1 / H2 / H3: not available.
  (b) TF-IDF cosine (sklearn TfidfVectorizer defaults, fitted on the table's tasks) of the tasks' component-name strings.
  (c) Number of matching attribute values (the attributes of the sequential runs).
Learned similarity (secondary; leave-one-task-out: fitted on the sources of each target only)
  (d) ARC-GP v3 (preset 'v3', fitted exactly as run_holdout.arc_job / ablation_shared.job): the fitted per-term task
      kernel K^(e)(t, j) = sum_h w_e(h) sum_nodes omega_h(pi) sum_b pi_b G_b(t, j) over the main terms e, with w_e(h) the
      zero-shot structure-weight marginal of the Stage-2 plan (decision weights, cap, eps0 cold start) and omega_h the
      Stage-1 node posterior; correlation-normalised; aggregated over main terms by their source energy share.
  (e) Contextual GP (contextual_gp.fit_for_target): sum_b theta_b G_b(t, j) / sum_b theta_b.

Measures: Spearman over task pairs (upper triangle; (d) / (e) symmetrised) with a Mantel permutation of task labels;
per-target Spearman over sources averaged over targets (the primary form for (d) / (e); computed for (a)-(c) too, so
that A3-2 compares like with like), with the same label permutations. 4000 permutations, seed 20261204, one-sided
(upper) p with +1 correction, two-sided in the JSON. Equal-weight mean over tables (permutation-aligned).

Usage: .venv/bin/python -I scripts/a3/similarity_spaces.py --workers 8
Writes runs/results/a3/a3.json, a3.md (aggregates) and runs/raw/a3/matrices.npz (per-pair matrices; gitignored).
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
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT, ROOT / "scripts" / "mech_role", ROOT / "scripts" / "arcgp", ROOT / "scripts" / "holdout_v2"):
    sys.path.insert(0, str(_p))

OUT = ROOT / "runs" / "results" / "a3"
RAW = ROOT / "runs" / "raw" / "a3"
TABLES = ("H1", "H2", "H3", "K", "C")
SIMS = ("a", "b", "c", "d", "e")
LABEL = {"a": "(a) Morgan Tanimoto", "b": "(b) TF-IDF of names", "c": "(c) attribute matches",
         "d": "(d) ARC-GP learned", "e": "(e) contextual GP learned"}
SEED = 20261204
NPERM = 4000
DATA: dict = {}


# ================================================================================================ tables
def load_tables() -> dict:
    import run_holdout as H
    import run_v2 as V
    for tb in ("H1", "H2", "H3"):
        DATA[tb] = H.table_data(tb)
    for tb in ("K", "C"):
        d = V.build(tb, V.DEFAULT[tb])
        V.register(tb, d)
        DATA[tb] = d
    return DATA


def budget(tb: str) -> int:
    import run_holdout as H
    return int(H.BUDGET[tb])


# ================================================================================================ similarities
def effect_similarity(Y: np.ndarray) -> np.ndarray:
    """Pearson correlation of max-normalised, centred outcome profiles over the cells observed in both tasks."""
    n = len(Y)
    P = Y / np.nanmax(Y, 1, keepdims=True)
    P = P - np.nanmean(P, 1, keepdims=True)
    E = np.full((n, n), np.nan)
    for i in range(n):
        for j in range(i + 1, n):
            m = ~np.isnan(P[i]) & ~np.isnan(P[j])
            E[i, j] = E[j, i] = float(np.corrcoef(P[i, m], P[j, m])[0, 1])
    return E


def name_strings(tb: str, d: dict) -> list:
    """Component-name strings of the tasks, as recorded in the table data."""
    cs = d["cs"]
    if tb == "H1":                      # anonymised component ids (no names or SMILES in the CSV)
        return [f"{c.attrs['electrophile']} {c.attrs['nucleophile']}" for c in cs]
    if tb == "H2":
        return [f"{c.attrs['substrate']} {c.attrs['solvent']}" for c in cs]
    if tb == "H3":                      # tasks are (concentration, temperature); no varying component
        return [f"{c.attrs['conc']} {c.attrs['temp']}" for c in cs]
    if tb == "K":                       # ORD reactants carry SMILES identifiers only: partner + indazole electrophile
        el = k_electrophiles()
        return [f"{c.meta['task']} {el[c.meta['task']]}" for c in cs]
    return [f"{c.meta['task'][0]} {c.meta['task'][1]}" for c in cs]


_K_EL: dict = {}


def k_electrophiles() -> dict:
    """K: coupling partner SMILES -> the (single) indazole electrophile SMILES of its reactions."""
    if not _K_EL:
        import ord_load as L
        import run_v2 as V
        by = {}
        for x in L.design_k(L.read_rows(V.DEFAULT["K"])):
            by.setdefault(x["task"], set()).add(x["electrophile"])
        assert all(len(v) == 1 for v in by.values())
        _K_EL.update({t: next(iter(v)) for t, v in by.items()})
    return _K_EL


def tfidf_cosine(strings: list) -> np.ndarray:
    from sklearn.feature_extraction.text import TfidfVectorizer
    v = TfidfVectorizer()
    X = v.fit_transform(strings)
    assert (np.asarray(X.sum(1)).ravel() > 0).all(), "a name string has no token"
    return np.asarray((X @ X.T).todense()), len(v.vocabulary_)


def attribute_matches(attrs: dict) -> np.ndarray:
    keys = list(attrs)
    n = len(attrs[keys[0]])
    M = np.zeros((n, n))
    for a in keys:
        v = np.asarray([str(x) for x in attrs[a]])
        M += (v[:, None] == v[None, :])
    return M


def description_matrices(tb: str, d: dict) -> tuple:
    import ord_load as L
    out, info = {}, {}
    if tb in ("K", "C"):
        out["a"] = np.asarray(d["sim"], float)
        info["a"] = "sequential-run kernel: " + ("coupling-partner Tanimoto" if tb == "K" else
                                                 "mean of sulfonamide and boronic-acid Tanimoto")
    else:
        out["a"] = None
        info["a"] = ("not available: components are anonymised ids, no SMILES" if tb in ("H1", "H2") else
                     "not available: tasks are (concentration, temperature), no varying substrate")
    strs = name_strings(tb, d)
    out["b"], vocab = tfidf_cosine(strs)
    info["b"] = {"example": strs[0], "vocabulary_size": int(vocab)}
    out["c"] = attribute_matches(d["attrs"])
    info["c"] = list(d["attrs"])
    extra = {}
    if tb == "K":                       # sensitivity: mean of partner and electrophile Tanimoto
        el = k_electrophiles()
        els = [el[c.meta["task"]] for c in d["cs"]]
        uniq = sorted(set(els))
        Te = L.tanimoto(uniq)
        ix = [uniq.index(e) for e in els]
        extra["a_two_reactants"] = 0.5 * (out["a"] + Te[np.ix_(ix, ix)])
        rt = [c.attrs.get("rtype") for c in d["cs"]]
        info["k_electrophile_vs_rtype"] = {f"{r} -> electrophile {uniq.index(e) + 1}": int(sum(
            1 for r2, e2 in zip(rt, els) if r2 == r and e2 == e)) for r in sorted(set(rt)) for e in uniq}
    return out, extra, info


# ================================================================================================ learned (LOTO)
def learned_job(args):
    """ARC-GP v3 and the contextual GP fitted on the sources of target ti only; their target-source task correlations."""
    tb, ti = args
    warnings.simplefilter("ignore")
    import contextual_gp as CG
    import run_holdout as H
    from chemharness import arcgp as A
    t0 = time.time()
    d = H.table_data(tb)
    cs, basis = d["cs"], d["basis"]
    src = [i for i in range(len(cs)) if i != ti]
    C = len(src)
    Dt = d["D"].restrict(src, ti)
    Y = d["Y"][src]
    held = A.nested_loso(Y, basis, Dt, A.preset("v2"))
    arc = A.ARCGP(basis, A.preset("v3")).fit(Y, Dt, walk_cap=budget(tb) + 1, held=held)
    tm = arc.target_model(d["idx"][ti])
    rel = cs[ti].rel
    o0 = np.argsort(-tm.prior_mean(), kind="stable")
    hit = np.where(rel[o0] >= 0.95)[0]
    walk = int(hit[0] + 1) if len(hit) and hit[0] < budget(tb) else budget(tb) + 1
    wS = np.exp(tm.logp0_S)
    terms, energy, marg_out = {}, {}, {}
    for e, f in enumerate(arc.fits):
        if f.term.kind != "main":
            continue
        assert tm.opt_names[e] == [h.name for h in f.hyps]
        marg = np.zeros(len(f.hyps))
        np.add.at(marg, tm.S[:, e], wS)
        cov, var_t, var_s = np.zeros(C), 0.0, np.zeros(C)
        for k, h in enumerate(f.hyps):
            if marg[k] <= 0:
                continue
            sel = [Dt.names.index(b) for b in h.support]
            G = Dt.G[sel]
            om = f.node_post[k]
            pi = om @ h.nodes                                         # posterior-mean simplex weights of h
            cov += marg[k] * (pi @ G[:, :C, C])
            var_t += marg[k] * float(pi @ G[:, C, C])
            var_s += marg[k] * (pi @ np.stack([np.diagonal(g)[:C] for g in G]))
        terms[f.term.name] = cov / np.sqrt(var_t * var_s)
        energy[f.term.name] = float(f.energy)
        marg_out[f.term.name] = {h.name: round(float(p), 4) for h, p in zip(f.hyps, marg) if p >= 0.01}
    tot = sum(energy.values())
    arc_w = sum(energy[k] * v for k, v in terms.items()) / tot
    arc_eq = np.mean(list(terms.values()), 0)
    gp = CG.fit_for_target(basis, Y, Dt)
    kts = gp.theta @ Dt.G[:, :C, C]
    ktt = float(gp.theta @ Dt.G[:, C, C])
    kss = gp.theta @ np.stack([np.diagonal(g)[:C] for g in Dt.G])
    return {"tb": tb, "ti": ti, "target": cs[ti].name, "src": src, "arc": arc_w, "arc_eq": arc_eq,
            "arc_terms": terms, "energy": energy, "marginals": marg_out, "walk": walk,
            "map": arc.decision["map"], "cgp": kts / np.sqrt(ktt * kss), "theta": dict(zip(Dt.names, gp.theta.tolist())),
            "sec": round(time.time() - t0, 1)}


def learned_matrices(rows: list, n: int) -> dict:
    out = {k: np.full((n, n), np.nan) for k in ("d", "d_eq", "e")}
    for r in rows:
        out["d"][r["ti"], r["src"]] = r["arc"]
        out["d_eq"][r["ti"], r["src"]] = r["arc_eq"]
        out["e"][r["ti"], r["src"]] = r["cgp"]
    return out


def check_against_runs(tb: str, rows: list) -> dict:
    """The refits reproduce the sequential runs: v3 zero-shot walk and the contextual GP's theta (stored rounded)."""
    if tb in ("K", "C"):
        st = {r["target"]: r for r in json.loads((ROOT / "runs/results/holdout_v2/rows.json").read_text())["rows"][tb]}
        walk = {k: v["res"]["v3"]["walk"] for k, v in st.items()}
        theta = {k: v["res"]["contextual_gp"]["hyper"]["theta"] for k, v in st.items()}
    else:
        h = json.loads((ROOT / "runs/results/arcgp/holdout.json").read_text())["tables"][tb]["rows"]
        walk = {r["target"]: r["res"]["v3"]["walk"] for r in h}
        c = json.loads((ROOT / "runs/results/arcgp/contextual.json").read_text())["holdout"]["rows"][tb]
        theta = {r["target"]: r["hyper"]["theta"] for r in c}
    wk = sum(int(walk.get(r["target"]) == r["walk"]) for r in rows)
    th = sum(int(r["target"] in theta and all(abs(theta[r["target"]][k] - v) <= 5e-5 * max(1.0, abs(v))
                                              for k, v in r["theta"].items())) for r in rows)
    return {"v3_walk_equal": f"{wk}/{len(rows)}", "cgp_theta_equal": f"{th}/{len(rows)}"}


# ================================================================================================ statistics
def _pearson_rows(A_, B_):
    a = A_ - A_.mean(-1, keepdims=True)
    b = B_ - B_.mean(-1, keepdims=True)
    den = np.sqrt((a * a).sum(-1) * (b * b).sum(-1))
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0, (a * b).sum(-1) / np.where(den > 0, den, 1.0), np.nan)


def perms_for(n: int) -> np.ndarray:
    rng = np.random.default_rng(SEED)
    return np.stack([rng.permutation(n) for _ in range(NPERM)])


def pair_test(M: np.ndarray, E: np.ndarray, P: np.ndarray) -> dict:
    """Spearman over task pairs (upper triangle of symmetric M vs E) and its Mantel null under label permutations."""
    n = len(E)
    iu = np.triu_indices(n, 1)
    RM = np.zeros((n, n))
    RM[iu] = rankdata(M[iu])
    RM = RM + RM.T
    e = rankdata(E[iu])
    obs = float(_pearson_rows(RM[iu][None], e[None])[0])
    null = np.concatenate([_pearson_rows(RM[Pc[:, iu[0]], Pc[:, iu[1]]], e[None]) for Pc in np.array_split(P, 8)])
    return {"spearman": obs, "null": null, "n_pairs": len(e)}


def target_test(M: np.ndarray, E: np.ndarray, P: np.ndarray) -> dict:
    """Per-target Spearman between row t of M (target t vs the sources) and E(t, .), averaged over targets; null under
    the same label permutations (M[p][:, p])."""
    n = len(E)
    off = ~np.eye(n, dtype=bool)

    def rowrank(X):
        R = np.full((n, n), np.nan)
        for t in range(n):
            R[t, off[t]] = rankdata(X[t, off[t]])
        return R

    RM, RE = rowrank(M), rowrank(E)
    re = RE[off].reshape(n, n - 1)
    rho = _pearson_rows(RM[off].reshape(n, n - 1), re)
    null = []
    for Pc in np.array_split(P, 16):
        Mp = RM[Pc[:, :, None], Pc[:, None, :]][:, off].reshape(len(Pc), n, n - 1)
        null.append(np.nanmean(_pearson_rows(Mp, re[None]), 1))
    return {"spearman": float(np.nanmean(rho)), "per_target": rho, "null": np.concatenate(null),
            "n_targets": int(np.isfinite(rho).sum())}


def pvals(obs: float, null: np.ndarray) -> dict:
    return {"p_one_sided": float((1 + np.sum(null >= obs - 1e-12)) / (1 + len(null))),
            "p_two_sided": float((1 + np.sum(np.abs(null) >= abs(obs) - 1e-12)) / (1 + len(null)))}


def boot_diff(per: dict, x: str, y: str, tbs: list) -> dict:
    """Equal-weight mean over tables of mean_t[rho_x(t) - rho_y(t)], stratified target bootstrap (4000, seed)."""
    rng = np.random.default_rng(SEED)
    diffs = []
    for tb in tbs:
        dd = per[tb][x] - per[tb][y]
        diffs.append(dd[np.isfinite(dd)])
    obs = float(np.mean([v.mean() for v in diffs]))
    bs = np.mean([v[rng.integers(0, len(v), (NPERM, len(v)))].mean(1) for v in diffs], 0)
    return {"diff": obs, "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], "tables": tbs,
            "per_table": {tb: float(v.mean()) for tb, v in zip(tbs, diffs)}}


# ================================================================================================ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    warnings.simplefilter("ignore")
    t0 = time.time()
    load_tables()
    OUT.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(parents=True, exist_ok=True)
    ctx = mp.get_context("fork")
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "protocol": "research/prereg/similarity_vs_structure_prereg.md, "
           "Amendment 1 (A3)", "seed": SEED, "n_perm": NPERM, "tables": {}}
    mats, per, nulls = {}, {}, {}
    for tb in TABLES:
        d = DATA[tb]
        n = len(d["cs"])
        E = effect_similarity(d["Y"])
        assert np.isfinite(E[~np.eye(n, dtype=bool)]).all()
        desc, extra, info = description_matrices(tb, d)
        with ctx.Pool(a.workers) as p:
            rows = p.map(learned_job, [(tb, i) for i in range(n)], chunksize=1)
        L = learned_matrices(rows, n)
        P = perms_for(n)
        S = {**desc, "d": L["d"], "e": L["e"]}
        sens = {"d_equal_terms": L["d_eq"], **extra}
        s = {"n_tasks": n, "n_pairs": n * (n - 1) // 2, "info": info, "pairs": {}, "targets": {}, "sensitivity": {},
             "check_against_runs": check_against_runs(tb, rows),
             "effect_similarity": {"median": float(np.median(E[np.triu_indices(n, 1)])),
                                   "iqr": np.percentile(E[np.triu_indices(n, 1)], [25, 75]).tolist()},
             "missing_cells": int(np.isnan(d["Y"]).sum()), "grid_cells": int(d["Y"].shape[1]),
             "arc_main_terms": list(rows[0]["energy"]),
             "arc_energy_share_median": {k: float(np.median([r["energy"][k] / sum(r["energy"].values()) for r in rows]))
                                         for k in rows[0]["energy"]},
             "cgp_theta_median": {k: float(np.median([r["theta"].get(k, np.nan) for r in rows if k in r["theta"]]))
                                  for k in rows[0]["theta"]}}
        per[tb], nulls[tb] = {}, {"pairs": {}, "targets": {}}
        for k in SIMS:
            M = S[k]
            if M is None:
                s["pairs"][k] = s["targets"][k] = None
                continue
            Msym = 0.5 * (M + M.T) if k in ("d", "e") else M
            pt = pair_test(Msym, E, P)
            tt = target_test(M, E, P)
            s["pairs"][k] = {"spearman": pt["spearman"], **pvals(pt["spearman"], pt["null"]), "n_pairs": pt["n_pairs"]}
            s["targets"][k] = {"mean_spearman": tt["spearman"], **pvals(tt["spearman"], tt["null"]),
                               "n_targets": tt["n_targets"],
                               "median_spearman": float(np.nanmedian(tt["per_target"]))}
            per[tb][k] = tt["per_target"]
            nulls[tb]["pairs"][k], nulls[tb]["targets"][k] = pt["null"], tt["null"]
        for k, M in sens.items():
            Msym = 0.5 * (M + M.T) if k.startswith("d") else M
            pt = pair_test(Msym, E, P)
            tt = target_test(M, E, P)
            s["sensitivity"][k] = {"pairs_spearman": pt["spearman"], **{f"pairs_{q}": v for q, v in
                                                                         pvals(pt["spearman"], pt["null"]).items()},
                                   "targets_mean_spearman": tt["spearman"],
                                   **{f"targets_{q}": v for q, v in pvals(tt["spearman"], tt["null"]).items()}}
        maps = {}
        for r in rows:
            key = "; ".join(f"{t}={h}" for t, h in r["map"].items() if t in r["energy"])
            maps[key] = maps.get(key, 0) + 1
        s["arc_map_main"] = dict(sorted(maps.items(), key=lambda kv: -kv[1])[:3])
        s["sec"] = round(sum(r["sec"] for r in rows), 1)
        res["tables"][tb] = s
        mats[tb] = {"E": E, **{k: v for k, v in S.items() if v is not None}, **sens}
        print(f"[a3] {tb}: n={n} pairs " + ", ".join(
            f"{k} {s['pairs'][k]['spearman']:+.3f}" for k in SIMS if s["pairs"][k]) + " | targets " + ", ".join(
            f"{k} {s['targets'][k]['mean_spearman']:+.3f}" for k in SIMS if s["targets"][k]) +
            f" | {s['check_against_runs']}  {time.time() - t0:.0f}s", flush=True)
    # equal-weight means over tables (permutation-aligned nulls)
    res["mean"] = {"pairs": {}, "targets": {}}
    for form, key in (("pairs", "spearman"), ("targets", "mean_spearman")):
        for k in SIMS:
            tbs = [tb for tb in TABLES if res["tables"][tb][form][k] is not None]
            obs = float(np.mean([res["tables"][tb][form][k][key] for tb in tbs]))
            null = np.mean([nulls[tb][form][k] for tb in tbs], 0)
            res["mean"][form][k] = {"mean_spearman": obs, **pvals(obs, null), "tables": tbs}
    for form, key in (("pairs", "spearman"), ("targets", "mean_spearman")):
        tbs = [tb for tb in TABLES if res["tables"][tb][form]["b"] is not None and tb != "H3"]
        res["mean"][form]["b_without_H3"] = {"mean_spearman": float(np.mean([res["tables"][tb][form]["b"][key]
                                                                             for tb in tbs])), "tables": tbs}
    # A3-1: (a) and (b) predict effect similarity weakly: equal-weight mean pair Spearman < 0.3
    ma, mb = res["mean"]["pairs"]["a"]["mean_spearman"], res["mean"]["pairs"]["b"]["mean_spearman"]
    res["A3_1"] = {"mean_a": ma, "mean_b": mb, "tables_a": res["mean"]["pairs"]["a"]["tables"],
                   "holds_a": bool(ma < 0.3), "holds_b": bool(mb < 0.3), "holds": bool(ma < 0.3 and mb < 0.3),
                   "rule": "equal-weight mean over tables of the pair-level Spearman < 0.3, for (a) and (b) each"}
    # A3-2: (d) better than (a)-(c) on held-out (target, source) pairs: per-target mean Spearman
    comp, comp3 = {}, {}
    for x in ("a", "b", "c", "e"):
        tbs = [tb for tb in TABLES if x in per[tb]]
        comp[f"d - {x}"] = boot_diff(per, "d", x, tbs)
        comp3[f"d - {x}"] = boot_diff(per, "d", x, [tb for tb in tbs if tb != "H3"])
    res["A3_2"] = {"comparisons": comp, "comparisons_without_H3": comp3,
                   "per_table_d_best_of_abc": {tb: bool(all(res["tables"][tb]["targets"]["d"]["mean_spearman"] >
                                                            res["tables"][tb]["targets"][x]["mean_spearman"]
                                                            for x in ("a", "b", "c") if res["tables"][tb]["targets"][x]))
                                               for tb in TABLES},
                   "holds_point": bool(all(comp[f"d - {x}"]["diff"] > 0 for x in ("a", "b", "c"))),
                   "holds_ci": bool(all(comp[f"d - {x}"]["ci"][0] > 0 for x in ("a", "b", "c"))),
                   "holds_point_without_H3": bool(all(comp3[f"d - {x}"]["diff"] > 0 for x in ("a", "b", "c"))),
                   "holds_ci_without_H3": bool(all(comp3[f"d - {x}"]["ci"][0] > 0 for x in ("a", "b", "c"))),
                   "rule": "per-target Spearman (target vs its sources) averaged over targets, equal weight over the "
                           "tables where both are computable; d - x > 0 for x in (a), (b), (c)"}
    res["deviations"] = DEVIATIONS
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    np.savez_compressed(RAW / "matrices.npz", **{f"{tb}__{k}": v for tb, m in mats.items() for k, v in m.items()})
    (OUT / "a3.json").write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    write_md(res)
    print((OUT / "a3.md").read_text())


DEVIATIONS = [
    "(a) is not available for H1 and H2 (the CSVs give anonymised component ids such as e2 / n13 / s1, no SMILES or "
    "names) nor for H3 (tasks are (concentration, temperature); the substrate does not vary). Its mean is over K and C.",
    "(a) for K is the coupling-partner Tanimoto (the sequential runs' kernel). The indazole electrophile also varies "
    "between K tasks, one per reaction type; the mean of the partner and electrophile Tanimoto is reported as a "
    "sensitivity (a_two_reactants).",
    "(b) name strings: the ORD records of K and C identify the reactants by SMILES only (no NAME identifier), so the "
    "strings are the reactant SMILES (K: partner + electrophile; C: sulfonamide + boronic acid); H1: the electrophile and "
    "nucleophile ids; H2: substrate id + solvent; H3: the concentration and temperature values. With sklearn's default "
    "token pattern (two or more word characters), the concentration '0.1' of H3 yields no token, so in H3 (b) credits "
    "matches of concentration 0.057 and 0.153 and of temperature only.",
    "(d) is not exposed as a single quantity by chemharness/arcgp.py; implemented as the closest faithful version: the "
    "fitted per-term task kernel K^(e)(t, j) = sum_h w_e(h) sum_b pibar_{h,b} G_b(t, j) (correlation-normalised; every "
    "dictionary kernel has unit diagonal), with w_e(h) the zero-shot marginal of hypothesis h for main term e under the "
    "Stage-2 structure weights of v3 (decision-focused Gibbs weights, top-512 plan, eps0 cold-start structure included) "
    "and pibar_h the Stage-1 node-posterior mean of h's simplex weights. Main terms are combined by their share of the "
    "sources' standardised variance (term energy), i.e. the main-effect part of the implied grid covariance; the equal-"
    "weight combination is reported as a sensitivity (d_equal_terms). H2 has one main term.",
    "(d) and (e) are leave-one-task-out: row t holds target t vs its sources from the fit without t. Their primary "
    "measure is the per-target Spearman averaged over targets; the pair-level Spearman uses (M + M^T) / 2. For A3-2 "
    "the per-target measure is computed for (a)-(c) too.",
    "Permutation p-values: one-sided (upper, Mantel convention) with +1 correction; two-sided values are in the JSON. "
    "The same 4000 label permutations (seed 20261204, one generator per table) serve every similarity of a table; the "
    "mean over tables averages permutation-aligned statistics.",
    "The target bootstrap for A3-2 resamples targets within each table as if independent; leave-one-task-out targets "
    "share sources, so the CIs are optimistic.",
    "Effect similarity is computed over the cells observed in both tasks; no retained task of the five tables has a "
    "missing grid cell, so this is the full grid. "
    "Disclosure: every outcome of these tables was seen in the sequential runs; nothing is tuned here.",
]


def write_md(res: dict):
    T = res["tables"]

    def pf(x):
        return "<0.001" if x < 0.001 else f"{x:.3f}"

    def cell(e, key="spearman"):
        if e is None:
            return "n/a"
        return f"{e[key]:+.2f} ({pf(e['p_one_sided'])})"

    L = ["# A3: description-space vs effect-space similarity of tasks (held-out tables)", "",
         "Generated by `scripts/a3/similarity_spaces.py` (pre-registration `research/prereg/"
         "similarity_vs_structure_prereg.md`, Amendment 1; exploratory, no Holm). Effect similarity = Pearson correlation "
         "of max-normalised, centred outcome profiles over the grid. Cells: Spearman (one-sided Mantel permutation p, "
         f"{NPERM} label permutations, seed {SEED}). Mean = equal weight over the tables where the similarity exists.", "",
         "## Spearman over task pairs", "",
         "| table | tasks | pairs | " + " | ".join(LABEL[k] for k in SIMS) + " |", "|---|---|---|" + "---|" * len(SIMS)]
    for tb, s in T.items():
        L.append(f"| {tb} | {s['n_tasks']} | {s['n_pairs']} | " + " | ".join(cell(s["pairs"][k]) for k in SIMS) + " |")
    L.append("| **mean** | | | " + " | ".join(cell(res["mean"]["pairs"][k], "mean_spearman") for k in SIMS) + " |")
    L += ["", "(d) and (e) are leave-one-task-out (row = target); here symmetrised, (M + M^T) / 2. This pair-level form "
          "mixes rows fitted on different source sets, whose overall levels differ; the per-target form below compares "
          "each row only with itself.", "",
          "## Per-target Spearman (target vs its sources), averaged over targets", "",
          "The primary form for the learned similarities (d) and (e), whose rows are fitted without the target; computed "
          "for (a)-(c) as well so that A3-2 compares like with like.", "",
          "| table | targets | " + " | ".join(LABEL[k] for k in SIMS) + " |", "|---|---|" + "---|" * len(SIMS)]
    for tb, s in T.items():
        L.append(f"| {tb} | {s['n_tasks']} | " + " | ".join(cell(s["targets"][k], "mean_spearman") for k in SIMS) + " |")
    L.append("| **mean** | | " + " | ".join(cell(res["mean"]["targets"][k], "mean_spearman") for k in SIMS) + " |")
    a1, a2 = res["A3_1"], res["A3_2"]
    L += ["", "## Hypotheses", "",
          f"- **A3-1** ((a) and (b) predict effect similarity weakly, mean pair Spearman < 0.3): (a) {a1['mean_a']:+.2f} "
          f"over {', '.join(a1['tables_a'])} -> {'holds' if a1['holds_a'] else 'fails'}; (b) {a1['mean_b']:+.2f} over "
          f"all five -> {'holds' if a1['holds_b'] else 'fails'} (without H3: "
          f"{res['mean']['pairs']['b_without_H3']['mean_spearman']:+.2f}). **A3-1 "
          f"{'holds' if a1['holds'] else 'does not hold'}.**",
          "- **A3-2** ((d) predicts held-out pairs better than (a)-(c); per-target Spearman, d - x, equal-weight mean, "
          "95% stratified target-bootstrap CI): " + "; ".join(
              f"d - {x[-1]} = {v['diff']:+.2f} [{v['ci'][0]:+.2f}, {v['ci'][1]:+.2f}] ({', '.join(v['tables'])})"
              for x, v in a2["comparisons"].items()) +
          f". (d) above each of (a)-(c) per table: " + ", ".join(f"{tb} {'yes' if v else 'no'}"
                                                                  for tb, v in a2["per_table_d_best_of_abc"].items()) +
          f". **A3-2 {'holds' if a2['holds_point'] else 'does not hold'} on the point estimates"
          f"{' (every CI excludes 0)' if a2['holds_ci'] else '; not every CI excludes 0'}.**",
          "- Per table, d - x: " + "; ".join(f"d - {x[-1]}: " + ", ".join(f"{tb} {v:+.3f}" for tb, v in
                                                                         c["per_table"].items())
                                             for x, c in a2["comparisons"].items()) + ".",
          "- Without H3 (9 tasks, where (d) gains most): " + "; ".join(
              f"d - {x[-1]} = {v['diff']:+.2f} [{v['ci'][0]:+.2f}, {v['ci'][1]:+.2f}]"
              for x, v in a2["comparisons_without_H3"].items()) +
          f" -> {'holds' if a2['holds_point_without_H3'] else 'does not hold'} on the point estimates"
          f"{', every CI excludes 0' if a2['holds_ci_without_H3'] else ', not every CI excludes 0'}.",
          "- On H1 and H2 the dictionary has no similarity kernel, only the two attribute-match kernels, so within a "
          "target (d) can only reorder the two kinds of single-attribute match: by construction it stays within a few "
          "hundredths of (b) and (c) there.",
          "", "## Sensitivity and checks", ""]
    for tb, s in T.items():
        sv = "; ".join(f"{k}: pairs {v['pairs_spearman']:+.2f} ({v['pairs_p_one_sided']:.3f}), per-target "
                       f"{v['targets_mean_spearman']:+.2f} ({v['targets_p_one_sided']:.3f})" for k, v in s["sensitivity"].items())
        sv = sv.replace("(0.000)", "(<0.001)")
        L.append(f"- {tb}: {sv}. Refits reproduce the sequential runs: v3 zero-shot walk "
                 f"{s['check_against_runs']['v3_walk_equal']}, contextual-GP theta {s['check_against_runs']['cgp_theta_equal']}. "
                 f"Effect similarity median {s['effect_similarity']['median']:+.2f} (IQR {s['effect_similarity']['iqr'][0]:+.2f}"
                 f" to {s['effect_similarity']['iqr'][1]:+.2f}). ARC-GP main-term energy share (median): " +
                 ", ".join(f"{k} {v:.2f}" for k, v in s["arc_energy_share_median"].items()) + ".")
    L += ["", "## Deviations and disclosures", ""] + [f"- {x}" for x in res["deviations"]]
    (OUT / "a3.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()

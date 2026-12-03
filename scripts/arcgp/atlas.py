"""Separability atlas: how much of each factor's effect is a main effect, and how much of the main effect is universal,
context-dependent or task-specific -- measured with ARC-GP's own ANOVA projection and Stage-1 per-term evidence.

Part 1 -- multi-task tables T1-T5 (development) and H1-H3 (holdout); loaders of run_loco.py / run_holdout.py,
constant tasks dropped, every remaining task is a source (no target).
  (a) Term shares. Every task is standardised (prepare_sources: centred, unit variance; the few missing cells of T2 are
      filled with the additive fit). For each ANOVA term e (main, pair, three-way remainder) S_e = mean over tasks of
      ||P_e y||^2 / N; sum_e S_e = 1. Per factor f: first-order share S_f (its main term) and total share S_Tf (every
      ANOVA part containing f); main fraction phi_f = S_f / S_Tf (Sobol first-order / total index, ratio of task
      means). White-noise reference: E S_e = d_e / (N - 1) for an effect-free grid.
  (b) Variance shares of the task covariance. Stage 1 of ARC-GP (preset 'v2' Stage 1: support lattice C1, size prior
      C2, simplex grid step 0.1 with pi_I and every named element >= 0.1, Jeffreys scale) gives, per term, the
      posterior over (support h, simplex node pi) given all tasks: p(h, pi | B_e) = p(h | B_e) p(pi | h, B_e). The
      share of kernel b is E[pi_b | B_e]. Groups: universal pi_0, attribute-dependent sum_a pi_a (per attribute where
      the kernel is identifiable), similarity pi_s (fingerprint Tanimoto on T1-T5, RBF on the two condition values on
      H3, none on H1/H2), task-specific pi_I. Reported with the prior mean (same grid, no data), a 95% posterior
      credible interval, and KL(posterior || prior) on the (h, pi) grid in nats (KL < 1: the data hardly move the
      prior -> flagged 'not identified').
  (c) Uncertainty over tasks. (a): campaign bootstrap (resample tasks with replacement, 4000). (b) and every composite:
      a with-replacement bootstrap duplicates tasks, and duplicated tasks are perfectly correlated rows, which drives
      pi_I to its floor; instead the delete-half jackknife (Shao & Wu 1989): 1000 subsets of m = ceil(n/2) tasks
      without replacement, Stage 1 refitted on each (dictionary restricted to the subset), interval
      theta_hat + sqrt(m / (n - m)) * quantiles(theta_s - mean theta_s), clipped to [0, 1]. Its calibration is checked
      on the (a) shares against the bootstrap.
  Factor composition (fractions of S_Tf, stacked bars of atlas.png): main x {universal, attribute, similarity,
  task-specific} = phi_f x E[pi] of the main term; interactions x {shared (1 - E pi_I), task-specific (E pi_I)} of
  every interaction term containing f.
  Few attributes vs global similarity: per main term the log evidence (log Bayes factor vs pool) of the best single
  attribute, the best additive attribute set, similarity alone and attributes + similarity, and the posterior mass of
  each support class.
  Sensitivity (point estimates): uniform prior over the lattice; finer simplex grid (step 0.05, floors 0.05, supports
  of at most 3 named kernels).

Part 2 -- static setting: RxnOptBench v0.2.6 precedent subsets (single- and all-varying with precedents; 1,160
questions). Every question carries the source-row index of each option and of each precedent row, so the measured
rows of each source table are the union over its questions (option rows: question constants + fixed conditions +
option; precedent rows as given). Factors = union of the table's varying keys; levels identity-resolved as in
design.DesignCompiler; outcome = yield x selectivity factor (design.precedent_value) on the 0-100 scale; rows with
identical levels on every factor are averaged (their spread gives a pooled replicate-noise estimate).
  Per (table, factor f): the largest complete crossed sub-grid S x K (|S| >= 2 levels of f, each measured in every one
  of |K| >= 2 contexts, a context = the levels of all other factors). On it the ANOVA projection (AnovaBasis with
  factors [f, context]) gives SS_f, SS_context, SS_fxcontext; main fraction phi = SS_f / (SS_f + SS_fxcontext) (the
  same phi_f as Part 1, with the context as the other factor; white-noise reference 1 / |K|). Decision check:
  leave-one-context-out main effect (mean over the other contexts) -> its best level in the held-out context: top-1
  rate (ties shared) vs chance, and the relative outcome of that pick vs a random pick.
  Aggregation: table = mean over its crossed factors; reaction class = rxnopt.load_taxonomy() primary transformation;
  95% CIs by a paper-clustered bootstrap (4000). Per-item records (table ids) only under runs/atlas_static/ (git-
  ignored); runs/results/arcgp/atlas.{json,md} hold aggregates without ids or question text.

CPU only, no LLM calls, at most 8 processes.
Usage: .venv/bin/python -I scripts/arcgp/atlas.py run --workers 8      (everything; writes json, md, png)
       .venv/bin/python -I scripts/arcgp/atlas.py report               (md and png from atlas.json)
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import itertools  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import warnings  # noqa: E402
from collections import Counter, defaultdict  # noqa: E402
from multiprocessing import Pool  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
from scipy.special import logsumexp  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT, ROOT / "scripts" / "mech_role", ROOT / "scripts" / "arcgp"):
    sys.path.insert(0, str(_p))

from chemharness import arcgp as A  # noqa: E402

OUT = ROOT / "runs" / "results" / "arcgp"
OUT_JSON, OUT_MD = OUT / "atlas.json", OUT / "atlas.md"
OUT_PNG, OUT_PNG_S = OUT / "atlas.png", OUT / "atlas_static.png"
STATIC_DIR = ROOT / "runs" / "atlas_static"

TABLES = (("T1", "SUZUKI", "dev"), ("T2", "BH", "dev"), ("T3", "AMIDE", "dev"), ("T4", "DEOXYF", "dev"),
          ("T5", "ARYL", "dev"), ("H1", "H1", "holdout"), ("H2", "H2", "holdout"), ("H3", "H3", "holdout"))
GROUPS = ("universal", "attribute", "similarity", "task")
GROUP_LABEL = {"universal": "universal pi_0", "attribute": "attribute sum pi_a", "similarity": "similarity pi_s",
               "task": "task-specific pi_I"}
CLASSES = ("private", "pool", "one attribute", "several attributes", "similarity", "attributes + similarity")
COMP = ("main_universal", "main_attribute", "main_similarity", "main_task", "int_shared", "int_task")
COMP_LABEL = {"main_universal": "main: universal", "main_attribute": "main: attribute-dependent",
              "main_similarity": "main: similarity-dependent", "main_task": "main: task-specific",
              "int_shared": "interaction: shared across tasks", "int_task": "interaction: task-specific"}
NB = 4000                 # campaign / cluster bootstrap resamples
NHALF = 1000              # delete-half jackknife subsets per table
FEW_TASKS = 15            # n < 15 tasks: few sources
KL_MIN = 1.0              # KL(posterior || prior) < 1 nat: share not identified by the data


def cfg_of(name: str) -> A.ARCConfig:
    """Stage-1 configurations: 'v2' (primary), and the two sensitivity variants."""
    base = dict(gate="none")
    return {"v2": A.preset("v2", **base),
            "uniform_prior": A.preset("v2", prior="uniform", **base),
            "fine_grid": A.preset("v2", step=0.05, pi_min=0.05, max_support=3, **base)}[name]


# ================================================================================================ data (Part 1)
_TD: dict = {}


def table_data(tb: str, kind: str) -> dict:
    if (tb, kind) not in _TD:
        if kind == "dev":
            import run_loco as R
            _TD[(tb, kind)] = R.table_data(tb)
        else:
            import run_holdout as HO
            _TD[(tb, kind)] = HO.table_data(tb)
    return _TD[(tb, kind)]


def _kind(lab: str) -> tuple:
    return next((tb, kind) for l2, tb, kind in TABLES if l2 == lab)


def part_shares(Ys: np.ndarray, basis: A.AnovaBasis) -> tuple:
    """Per-task shares of every ANOVA part (factor subset), (C, P), for standardised tasks Ys (C, N); parts listed in
    term order (a merged remainder contributes one column per subset). Rows sum to 1."""
    C = len(Ys)
    Yt = Ys.reshape((C,) + basis.shape)
    parts, cols, term_of = [], [], []
    for e, t in enumerate(basis.terms):
        for p in t.parts:
            Pp = basis._project_part(Yt, p)
            cols.append((Pp.reshape(C, -1) ** 2).sum(1) / basis.N)
            parts.append(tuple(p))
            term_of.append(e)
    return parts, np.stack(cols, 1), term_of


def support_class(h: A.Hypothesis) -> str:
    if h.name in ("private", "pool"):
        return h.name
    na = sum(b.startswith("a:") for b in h.support)
    hs = "s" in h.support
    if hs:
        return "attributes + similarity" if na else "similarity"
    return "one attribute" if na == 1 else "several attributes"


def wquantile(x: np.ndarray, w: np.ndarray, q) -> np.ndarray:
    o = np.argsort(x, kind="stable")
    x, w = x[o], w[o]
    c = np.cumsum(w)
    c = c / c[-1]
    return np.interp(np.asarray(q), c - 0.5 * w / w.sum(), x)


def term_summary(f: A.TermFit, names: list, full: bool = True) -> dict:
    """Posterior (and prior) mean of every kernel's variance share for one term fit, grouped shares, credible
    intervals, KL(post || prior) on the (h, pi) grid, support-class masses and evidence contrasts."""
    post = np.exp(f.log_post - logsumexp(f.log_post))
    prior = np.exp(f.log_prior - logsumexp(f.log_prior))
    Ps, w, w0 = [], [], []
    for h, ph, p0, om in zip(f.hyps, post, prior, f.node_post):
        P = np.zeros((len(h.nodes), len(names)))
        P[:, [names.index(b) for b in h.support]] = h.nodes
        Ps.append(P)
        w.append(ph * np.asarray(om))
        w0.append(np.full(len(h.nodes), p0 / len(h.nodes)))
    P, w, w0 = np.concatenate(Ps), np.concatenate(w), np.concatenate(w0)
    gi = {"universal": [names.index("0")], "attribute": [i for i, n in enumerate(names) if n.startswith("a:")],
          "similarity": [i for i, n in enumerate(names) if n == "s"], "task": [names.index("I")]}
    G = np.stack([P[:, gi[g]].sum(1) for g in GROUPS], 1)
    out = {"kernel": {n: float(v) for n, v in zip(names, w @ P)},
           "group": {g: float(v) for g, v in zip(GROUPS, w @ G)}}
    cls = Counter()
    for h, ph in zip(f.hyps, post):
        cls[support_class(h)] += float(ph)
    out["classes"] = {c: cls.get(c, 0.0) for c in CLASSES}
    if not full:
        return out
    out["kernel_prior"] = {n: float(v) for n, v in zip(names, w0 @ P)}
    out["group_prior"] = {g: float(v) for g, v in zip(GROUPS, w0 @ G)}
    out["group_cri"] = {g: [float(v) for v in wquantile(G[:, k], w, [0.025, 0.975])] for k, g in enumerate(GROUPS)}
    m = w > 0
    out["kl"] = float(np.sum(w[m] * np.log(w[m] / w0[m])))
    cls0 = Counter()
    for h, p0 in zip(f.hyps, prior):
        cls0[support_class(h)] += float(p0)
    out["classes_prior"] = {c: cls0.get(c, 0.0) for c in CLASSES}
    le = {h.name: float(v) for h, v in zip(f.hyps, f.log_ev)}
    pool = le["pool"]

    def best(pred):
        c = [(v, h.name) for h, v in zip(f.hyps, f.log_ev) if pred(h)]
        return None if not c else {"name": max(c)[1], "logbf_vs_pool": float(max(c)[0] - pool)}
    na = lambda h: sum(b.startswith("a:") for b in h.support)  # noqa: E731
    out["evidence"] = {
        "private": float(le["private"] - pool),
        "single_attribute": best(lambda h: h.name.startswith("route:") and na(h) == 1 and "s" not in h.support),
        "attribute_pair": best(lambda h: na(h) == 2 and "s" not in h.support and h.name.startswith("route:")),
        "attribute_set": best(lambda h: h.name.startswith("route:") and na(h) >= 1 and "s" not in h.support),
        "similarity": ({"name": "sim", "logbf_vs_pool": float(le["sim"] - pool)} if "sim" in le else None),
        "attributes_similarity": best(lambda h: na(h) >= 1 and "s" in h.support),
    }
    return out


def fit_table(Y: np.ndarray, D: A.Dictionary, basis: A.AnovaBasis, cfg: A.ARCConfig, full: bool = True) -> dict:
    """Stage-1 fit on all given tasks; per term the share summary; per part the task-mean shares."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        arc = A.ARCGP(basis, cfg).fit(Y, D)
    terms = {f.term.name: term_summary(f, D.names, full) for f in arc.fits}
    parts, S, term_of = part_shares(arc.Ys, basis)
    return {"terms": terms, "parts": parts, "S_tasks": S, "term_of": term_of}


def composites(basis: A.AnovaBasis, terms: dict, parts: list, S: np.ndarray, term_of: list) -> dict:
    """Factor- and table-level quantities from term shares (S: task-mean part shares (P,)) and grouped pi means."""
    tn = [t.name for t in basis.terms]
    gs = {e: terms[tn[e]]["group"] for e in range(len(tn))}
    out = {"factor": {}, "table": {}}
    for i, fname in enumerate(basis.factor_names):
        main = [k for k, p in enumerate(parts) if p == (i,)][0]
        inter = [k for k, p in enumerate(parts) if i in p and len(p) >= 2]
        Sf, STf = float(S[main]), float(S[main] + S[inter].sum())
        g = gs[term_of[main]]
        r = {"S_main": Sf, "S_total": STf, "phi": Sf / STf if STf > 0 else float("nan")}
        if STf > 0:
            r["main_universal"] = Sf * g["universal"] / STf
            r["main_attribute"] = Sf * g["attribute"] / STf
            r["main_similarity"] = Sf * g["similarity"] / STf
            r["main_task"] = Sf * g["task"] / STf
            r["int_shared"] = float(sum(S[k] * (1 - gs[term_of[k]]["task"]) for k in inter)) / STf
            r["int_task"] = float(sum(S[k] * gs[term_of[k]]["task"] for k in inter)) / STf
            # main fraction of the cross-task-reproducible effect: measurement noise is independent across tasks,
            # so it can only sit in pi_I; the shared parts (1 - pi_I) of main and interactions exclude it
            ms = Sf * (1 - g["task"])
            is_ = float(sum(S[k] * (1 - gs[term_of[k]]["task"]) for k in inter))
            r["phi_shared"] = ms / (ms + is_) if ms + is_ > 0 else float("nan")
            # of the main effect: share that is shared across tasks but context-dependent (attribute + similarity)
            r["main_context_of_main"] = g["attribute"] + g["similarity"]
        out["factor"][fname] = r
    mains = [k for k, p in enumerate(parts) if len(p) == 1]
    ints = [k for k, p in enumerate(parts) if len(p) >= 2]
    t = {"main": float(S[mains].sum()), "interaction": float(S[ints].sum())}
    for g, key in zip(GROUPS, ("main_universal", "main_attribute", "main_similarity", "main_task")):
        t[key] = float(sum(S[k] * gs[term_of[k]][g] for k in mains))
    t["int_shared"] = float(sum(S[k] * (1 - gs[term_of[k]]["task"]) for k in ints))
    t["int_task"] = float(sum(S[k] * gs[term_of[k]]["task"] for k in ints))
    shared = t["main"] - t["main_task"] + t["int_shared"]
    t["main_of_shared"] = (t["main"] - t["main_task"]) / shared if shared > 0 else float("nan")
    out["table"] = t
    return out


def _flat(fit: dict, basis: A.AnovaBasis) -> dict:
    """Scalar quantities of one fit (for jackknife replicates): term group shares, per-kernel shares, class masses,
    part shares, factor and table composites."""
    S = fit["S_tasks"].mean(0)
    comp = composites(basis, fit["terms"], fit["parts"], S, fit["term_of"])
    out = {}
    for tname, r in fit["terms"].items():
        for g, v in r["group"].items():
            out[f"term|{tname}|{g}"] = v
        for k, v in r["kernel"].items():
            if k.startswith("a:"):
                out[f"kern|{tname}|{k}"] = v
        for c, v in r["classes"].items():
            out[f"class|{tname}|{c}"] = v
    for p, v in zip(fit["parts"], S):
        out[f"part|{p}"] = float(v)
    for fn, r in comp["factor"].items():
        for k, v in r.items():
            out[f"factor|{fn}|{k}"] = v
    for k, v in comp["table"].items():
        out[f"table|{k}"] = v
    return out


def job(args):
    """One Stage-1 fit: lab, config name, replicate (-1 = all tasks; r >= 0 = delete-half subset r)."""
    lab, cname, rep = args
    tb, kind = _kind(lab)
    d = table_data(tb, kind)
    src = np.flatnonzero(~d["const"])
    n = len(src)
    if rep >= 0:
        m = int(math.ceil(n / 2))
        sub = np.sort(np.random.default_rng([31, TABLES.index(next(t for t in TABLES if t[0] == lab)), rep])
                      .choice(n, m, replace=False))
        src = src[sub]
    D = d["D"].restrict(list(src))
    fit = fit_table(d["Y"][src], D, d["basis"], cfg_of(cname), full=rep < 0)
    if rep >= 0:
        return {"lab": lab, "cfg": cname, "rep": rep, "flat": _flat(fit, d["basis"])}
    return {"lab": lab, "cfg": cname, "rep": rep, "fit": fit, "names": D.names, "dropped": D.dropped,
            "rank": D.rank_report()}


# ================================================================================================ Part 1 analysis
def _ci(v, lo=2.5, hi=97.5):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    return [float(np.percentile(v, lo)), float(np.percentile(v, hi))] if len(v) else [float("nan")] * 2


def jack_ci(theta: float, reps: np.ndarray, n: int) -> list:
    """Delete-half jackknife interval: theta + sqrt(m/(n-m)) (theta_s - mean), m = ceil(n/2), clipped to [0, 1]."""
    m = int(math.ceil(n / 2))
    r = np.asarray(reps, float)
    r = r[np.isfinite(r)]
    if not len(r) or not np.isfinite(theta):
        return [float("nan")] * 2
    dev = math.sqrt(m / (n - m)) * (r - r.mean())
    lo, hi = theta + np.percentile(dev, [2.5, 97.5])
    return [float(min(max(lo, 0.0), 1.0)), float(min(max(hi, 0.0), 1.0))]


def jack_dev(reps: np.ndarray, n: int) -> np.ndarray:
    m = int(math.ceil(n / 2))
    r = np.asarray(reps, float)
    return math.sqrt(m / (n - m)) * (r - np.nanmean(r))


def boot_parts(S_tasks: np.ndarray, rng) -> np.ndarray:
    """Campaign bootstrap of the task-mean part shares: (NB, P)."""
    C = len(S_tasks)
    idx = rng.integers(0, C, (NB, C))
    return S_tasks[idx].mean(1)


def nesting(D: A.Dictionary) -> list:
    """Pairs of attribute kernels whose task partitions are nested (one refines the other) on the sources."""
    att = [n for n in D.names if n.startswith("a:")]
    out = []
    for a, b in itertools.combinations(att, 2):
        Ga, Gb = D[a], D[b]
        if np.all(Ga <= Gb) or np.all(Gb <= Ga):
            out.append([a[2:], b[2:]])
    return out


def analyse_table(lab: str, full: dict, reps: list, sens: dict) -> dict:
    tb, kind = _kind(lab)
    d = table_data(tb, kind)
    basis = d["basis"]
    src = np.flatnonzero(~d["const"])
    n = len(src)
    fit = full["fit"]
    D = d["D"].restrict(list(src))
    S_tasks = fit["S_tasks"]
    S = S_tasks.mean(0)
    rng = np.random.default_rng([7, TABLES.index(next(t for t in TABLES if t[0] == lab))])
    Sb = boot_parts(S_tasks, rng)
    flat0 = _flat(fit, basis)
    R = {k: np.array([r["flat"].get(k, np.nan) for r in reps]) for k in flat0}
    # attribute values per attribute (identifiability)
    attrs = {}
    for nm in D.names:
        if nm.startswith("a:"):
            vals = d["attrs"][nm[2:]] if "attrs" in d and d["attrs"] else None
            if vals is None:
                vals = [c.attrs[nm[2:]] for c in d["cs"]]
            v = [str(vals[i]) for i in src]
            attrs[nm[2:]] = {"n_values": len(set(v)), "share_pairs": float(np.mean(D[nm][np.triu_indices(n, 1)]))}
    out = {"label": lab, "name": tb, "split": kind, "n_tasks": int(n), "shape": list(basis.shape),
           "factors": list(basis.factor_names), "N": int(basis.N), "dictionary": D.names, "dropped": D.dropped,
           "rank": full["rank"], "nested_attributes": nesting(D), "attributes": attrs,
           "has_similarity": "s" in D.names, "terms": {}, "factors_detail": {}}
    parts, term_of = fit["parts"], fit["term_of"]
    for e, t in enumerate(basis.terms):
        ks = [k for k in range(len(parts)) if term_of[k] == e]
        r = fit["terms"][t.name]
        Se = float(S[ks].sum())
        se_boot = Sb[:, ks].sum(1)
        se_jack = np.nansum(np.stack([R[f"part|{parts[k]}"] for k in ks]), 0)
        flags = []
        if n < FEW_TASKS:
            flags.append("few tasks")
        if t.d <= 2:
            flags.append("few levels")
        if r["kl"] < KL_MIN:
            flags.append("posterior ~ prior")
        out["terms"][t.name] = {
            "kind": t.kind, "d": int(t.d), "white_noise_share": t.d / (basis.N - 1),
            "S": Se, "S_ci_boot": _ci(se_boot), "S_ci_jack": jack_ci(Se, se_jack, n),
            "group": r["group"], "group_prior": r["group_prior"], "group_cri": r["group_cri"],
            "group_ci": {g: jack_ci(r["group"][g], R[f"term|{t.name}|{g}"], n) for g in GROUPS},
            "kernel": r["kernel"], "kernel_prior": r["kernel_prior"],
            "kernel_ci": {k: jack_ci(v, R.get(f"kern|{t.name}|{k}", np.full(len(reps), np.nan)), n)
                          for k, v in r["kernel"].items() if k.startswith("a:")},
            "classes": r["classes"], "classes_prior": r["classes_prior"],
            "classes_ci": {c: jack_ci(r["classes"][c], R[f"class|{t.name}|{c}"], n) for c in CLASSES},
            "kl": r["kl"], "evidence": r["evidence"], "flags": flags}
        for sn, sf in sens.items():
            out["terms"][t.name].setdefault("sensitivity", {})[sn] = sf["fit"]["terms"][t.name]["group"]
    comp = composites(basis, fit["terms"], parts, S, term_of)
    for i, fn in enumerate(basis.factor_names):
        main = [k for k, p in enumerate(parts) if p == (i,)][0]
        inter = [k for k, p in enumerate(parts) if i in p and len(p) >= 2]
        sf_b, st_b = Sb[:, main], Sb[:, main] + Sb[:, inter].sum(1)
        r = dict(comp["factor"][fn])
        r["S_main_ci_boot"] = _ci(sf_b)
        r["S_total_ci_boot"] = _ci(st_b)
        r["phi_ci_boot"] = _ci(sf_b / np.where(st_b > 0, st_b, np.nan)) if inter else [1.0, 1.0]
        r["ci_jack"] = {k: jack_ci(v, R[f"factor|{fn}|{k}"], n) for k, v in r.items()
                        if isinstance(v, float) and f"factor|{fn}|{k}" in R}
        r["one_factor_table"] = basis.m == 1
        out["factors_detail"][fn] = r
    t = comp["table"]
    out["table"] = {k: v for k, v in t.items()}
    out["table_ci"] = {k: jack_ci(v, R[f"table|{k}"], n) for k, v in t.items()}
    out["table_ci"]["main_boot"] = _ci(Sb[:, [k for k, p in enumerate(parts) if len(p) == 1]].sum(1))
    # calibration of the delete-half jackknife on the (a) shares: width ratio jackknife / bootstrap
    ratios = []
    for e, tt in enumerate(basis.terms):
        a, b = out["terms"][tt.name]["S_ci_jack"], out["terms"][tt.name]["S_ci_boot"]
        if b[1] - b[0] > 1e-9:
            ratios.append((a[1] - a[0]) / (b[1] - b[0]))
    out["jack_vs_boot_width_ratio"] = float(np.median(ratios)) if ratios else float("nan")
    # jackknife deviations kept for pooling (factors and main-term groups)
    out["_dev"] = {k: jack_dev(R[k], n).tolist() for k in R if k.startswith(("factor|", "term|", "table|"))}
    out["_boot_main"] = {fn: (Sb[:, [k for k, p in enumerate(parts) if p == (i,)][0]]).tolist()
                         for i, fn in enumerate(basis.factor_names)}
    out["_boot_total"] = {fn: (Sb[:, [k for k, p in enumerate(parts) if p == (i,)][0]]
                               + Sb[:, [k for k, p in enumerate(parts) if i in p and len(p) >= 2]].sum(1)).tolist()
                          for i, fn in enumerate(basis.factor_names)}
    return out


def pooled(tabs: dict) -> dict:
    """Pooled summaries over factors (unweighted mean / median): main fraction over multi-factor tables; main-term
    variance shares over all factors; table compositions over the 8 tables. CIs: per-table jackknife deviations
    (replicate r of each table, independent across tables) averaged like the point estimate; bootstrap for phi."""
    out = {}
    fac = [(lab, fn, t["factors_detail"][fn], t) for lab, t in tabs.items() for fn in t["factors"]]
    multi = [x for x in fac if not x[2]["one_factor_table"]]
    nrep = len(next(iter(tabs.values()))["_dev"]["table|main"])

    def pool_mean(items, key, src):
        vals = np.array([x[2][key] if src == "factor" else x[3]["terms"][x[1]]["group"][key] for x in items])
        devs = np.array([x[3]["_dev"][f"factor|{x[1]}|{key}" if src == "factor" else f"term|{x[1]}|{key}"]
                         for x in items])
        est = float(np.mean(vals))
        ci = est + np.nanpercentile(np.nanmean(devs, 0), [2.5, 97.5])
        return {"mean": est, "median": float(np.median(vals)), "ci": [float(max(ci[0], 0)), float(min(ci[1], 1))],
                "n": len(items), "min": float(vals.min()), "max": float(vals.max())}
    # phi with the campaign bootstrap (stratified by table)
    bm = np.array([np.array(x[3]["_boot_main"][x[1]]) / np.array(x[3]["_boot_total"][x[1]]) for x in multi])
    phis = np.array([x[2]["phi"] for x in multi])
    out["phi"] = {"mean": float(phis.mean()), "median": float(np.median(phis)), "ci": _ci(bm.mean(0)),
                  "n": len(multi), "min": float(phis.min()), "max": float(phis.max())}
    out["phi_ratio_of_sums"] = float(sum(x[2]["S_main"] for x in multi) / sum(x[2]["S_total"] for x in multi))
    for k in COMP + ("phi_shared",):
        out[f"factor_{k}"] = pool_mean(multi, k, "factor")
    for g in GROUPS:
        out[f"main_{g}"] = pool_mean(fac, g, "term")
        out[f"main_{g}"]["prior_mean"] = float(np.mean([x[3]["terms"][x[1]]["group_prior"][g] for x in fac]))
    # size of a factor vs its separability (Spearman over the multi-factor factors); dominant factor per table
    from scipy.stats import spearmanr
    rho = spearmanr([x[2]["S_main"] for x in multi], [x[2]["phi"] for x in multi])
    out["spearman_Sf_phi"] = {"rho": float(rho.correlation), "p": float(rho.pvalue), "n": len(multi)}
    dom = {}
    for lab, t in tabs.items():
        if len(t["factors"]) > 1:
            fn = max(t["factors"], key=lambda f: t["factors_detail"][f]["S_main"])
            dom[lab] = {"factor": fn, "phi": t["factors_detail"][fn]["phi"],
                        "phi_shared": t["factors_detail"][fn]["phi_shared"]}
    out["dominant_factor"] = dom
    out["kl_below_min_main"] = [f"{lab}:{fn}" for lab, fn, _, t in fac if t["terms"][fn]["kl"] < KL_MIN]
    # tables: composition of total variance
    for k in ("main", "interaction", "main_universal", "main_attribute", "main_similarity", "main_task",
              "int_shared", "int_task", "main_of_shared"):
        vals = np.array([t["table"][k] for t in tabs.values()])
        devs = np.array([t["_dev"][f"table|{k}"] for t in tabs.values()])
        est = float(vals.mean())
        ci = est + np.nanpercentile(np.nanmean(devs, 0), [2.5, 97.5])
        out[f"table_{k}"] = {"mean": est, "median": float(np.median(vals)), "ci": [float(ci[0]), float(ci[1])]}
    mt = [t for t in tabs.values() if len(t["factors"]) > 1]
    for k in ("main", "main_of_shared"):
        vals = np.array([t["table"][k] for t in mt])
        devs = np.array([t["_dev"][f"table|{k}"] for t in mt])
        est = float(vals.mean())
        ci = est + np.nanpercentile(np.nanmean(devs, 0), [2.5, 97.5])
        out[f"table_{k}_multi"] = {"mean": est, "ci": [float(ci[0]), float(ci[1])], "n": len(mt)}
    # context-dependent part of the main effect: attribute vs similarity, per factor with a similarity kernel
    ctx = [x for x in fac if x[3]["has_similarity"]]
    out["ctx_attribute_vs_similarity"] = {
        "n_factors": len(ctx),
        "attribute_gt_similarity": int(sum(x[3]["terms"][x[1]]["group"]["attribute"]
                                           > x[3]["terms"][x[1]]["group"]["similarity"] for x in ctx)),
        "mean_attribute": float(np.mean([x[3]["terms"][x[1]]["group"]["attribute"] for x in ctx])) if ctx else None,
        "mean_similarity": float(np.mean([x[3]["terms"][x[1]]["group"]["similarity"] for x in ctx])) if ctx else None}
    out["n_rep"] = nrep
    return out


def evidence_rows(tabs: dict) -> list:
    """Per main term: which support class has the highest evidence; log BF of the best attribute-only support vs
    similarity alone (positive = few attributes win)."""
    rows = []
    for lab, t in tabs.items():
        for fn in t["factors"]:
            ev = t["terms"][fn]["evidence"]
            cand = {k: ev[k]["logbf_vs_pool"] for k in ("single_attribute", "attribute_set", "similarity",
                                                         "attributes_similarity") if ev.get(k)}
            cand["pool"] = 0.0
            cand["private"] = ev["private"]
            best = max(cand, key=cand.get)
            att = ev["attribute_set"]["logbf_vs_pool"] if ev.get("attribute_set") else None
            sim = ev["similarity"]["logbf_vs_pool"] if ev.get("similarity") else None
            rows.append({"table": lab, "factor": fn, "best_class": best,
                         "best_attribute_set": ev["attribute_set"]["name"] if ev.get("attribute_set") else None,
                         "single": ev["single_attribute"]["logbf_vs_pool"] if ev.get("single_attribute") else None,
                         "single_name": ev["single_attribute"]["name"] if ev.get("single_attribute") else None,
                         "pair": ev["attribute_pair"]["logbf_vs_pool"] if ev.get("attribute_pair") else None,
                         "attribute_set": att, "similarity": sim,
                         "attributes_similarity": (ev["attributes_similarity"]["logbf_vs_pool"]
                                                   if ev.get("attributes_similarity") else None),
                         "attr_minus_sim": (att - sim) if (att is not None and sim is not None) else None})
    return rows


# ================================================================================================ Part 2: static
def static_reconstruct() -> dict:
    """Source tables of the precedent subsets: table id -> {factors, cells {level tuple: [values]}, meta}."""
    from chemharness import rxnopt
    from chemharness.design import precedent_value, resolve_level
    tax = rxnopt.load_taxonomy()
    recs = []
    for s in ("single_ref", "all_ref"):
        for line in open(rxnopt.RAW / "data/jsonl" / f"{rxnopt.SUBSETS[s]}.jsonl"):
            r = json.loads(line)
            if "BIOCATALYSIS" in tax.get(r["meta"]["parent_table_id"], {}).get("catalyst", []):
                continue
            recs.append(r)
    facs, doi, tot_entries, nq = defaultdict(set), {}, {}, Counter()
    for r in recs:
        t = r["meta"]["parent_table_id"]
        facs[t] |= set(r.get("varying_keys") or [])
        doi[t] = r["meta"]["doi"]
        tot_entries[t] = int(r["meta"].get("total_entries_in_source_table") or 0)
        nq[t] += 1
    inst = defaultdict(lambda: defaultdict(list))
    for r in recs:
        m, inp = r["meta"], r["input"]
        t = m["parent_table_id"]
        F = sorted(facs[t])
        fixed = {**(inp.get("constant_conditions") or {}), **(inp.get("fixed_conditions") or {})}
        for j, o in enumerate(r["options"]):
            se = m["option_source_entries"][j]
            c = {**fixed, **o}
            lv = {f: (resolve_level(rxnopt._vals(c[f]), f) if f in c else None) for f in F}
            inst[t][(se.get("rxn_id"), se["row_index"])].append((lv, precedent_value({"outcome": m["scores"][j]})))
        for ref in inp.get("reference_conditions") or []:
            se, c = ref["source_entry"], ref.get("conditions", {})
            lv = {f: (resolve_level(rxnopt._vals(c[f]), f) if f in c else None) for f in F}
            inst[t][(se.get("rxn_id"), se["row_index"])].append((lv, precedent_value(ref)))
    tables, stats = {}, Counter()
    for t, rows in inst.items():
        F = sorted(facs[t])
        cells = defaultdict(list)
        for key, lst in rows.items():
            stats["rows"] += 1
            lv = {}
            for f in F:
                vs = {x[0][f] for x in lst if x[0][f] is not None}
                if len(vs) > 1:
                    stats["level_conflicts"] += 1
                lv[f] = sorted(vs, key=lambda s: tuple(sorted(s)))[0] if vs else None
            vals = {x[1] for x in lst if x[1] is not None}
            if len(vals) > 1:
                stats["value_conflicts"] += 1
            if not vals or any(lv[f] is None for f in F):
                stats["rows_dropped"] += 1
                continue
            cells[tuple(tuple(sorted(lv[f])) for f in F)].append(float(sorted(vals)[0]))
        tables[t] = {"factors": F, "cells": dict(cells), "doi": doi[t], "n_questions": nq[t],
                     "total_entries": tot_entries[t], "n_rows": len(rows),
                     "class": tax.get(t, {}).get("primary", "UNCERTAIN")}
    stats["questions"] = len(recs)
    stats["tables"] = len(tables)
    stats["papers"] = len(set(doi.values()))
    return {"tables": tables, "stats": dict(stats)}


def replicate_noise(tables: dict) -> dict:
    """Pooled within-cell variance of rows with identical levels on every factor (identity resolution may merge rows
    that differ in amounts, so this is an upper bound on replicate noise). 'sigma' (used for the noise-adjusted phi)
    is the robust version from the median absolute difference to the group's first row, median |d| / (sqrt 2 x
    0.6745); 'sigma_sd' is the pooled within-group sd."""
    ss, df, ng, dd = 0.0, 0, 0, []
    for t in tables.values():
        for v in t["cells"].values():
            if len(v) > 1:
                v = np.asarray(v)
                ss += float(((v - v.mean()) ** 2).sum())
                df += len(v) - 1
                ng += 1
                dd += list(np.abs(v[1:] - v[0]))
    return {"sigma": float(np.median(dd) / (math.sqrt(2) * 0.6745)) if dd else float("nan"),
            "sigma_sd": math.sqrt(ss / df) if df else float("nan"), "df": df, "groups": ng,
            "median_abs_diff": float(np.median(dd)) if dd else float("nan"),
            "frac_abs_diff_le_5": float(np.mean(np.array(dd) <= 5)) if dd else float("nan")}


def crossed_subgrid(cells: dict, factors: list, fi: int):
    """Largest complete crossed sub-grid (levels S of factor fi) x (contexts K): every level of S measured in every
    context of K, |S|, |K| >= 2. Returns (S, K, y (|S|, |K|)) or None. Ties: more cells, more contexts, more levels,
    then sorted order."""
    ctx = defaultdict(dict)
    for key, v in cells.items():
        ctx[key[:fi] + key[fi + 1:]][key[fi]] = float(np.mean(v))
    cs = sorted(c for c in ctx if len(ctx[c]) >= 2)
    cand = set()
    for a, b in itertools.combinations(cs, 2):
        com = sorted(set(ctx[a]) & set(ctx[b]))
        if len(com) >= 2:
            if len(com) <= 8:
                for k in range(2, len(com) + 1):
                    cand.update(frozenset(x) for x in itertools.combinations(com, k))
            else:
                cand.add(frozenset(com))
                cand.update(frozenset(x) for x in itertools.combinations(com, 2))
    if not cand:
        return None
    best, bkey = None, None
    for Sset in cand:
        K = [c for c in cs if Sset <= set(ctx[c])]
        if len(K) < 2:
            continue
        key = (len(Sset) * len(K), len(K), len(Sset), tuple(sorted(Sset)))
        if bkey is None or key > bkey:
            best, bkey = (sorted(Sset), K), key
    if best is None:
        return None
    S, K = best
    y = np.array([[ctx[c][s] for c in K] for s in S])
    return S, K, y


def subgrid_stats(y: np.ndarray, sigma: float | None = None) -> dict:
    """ANOVA projection of a (levels x contexts) grid and the leave-one-context-out main-effect pick."""
    L, Kc = y.shape
    B = A.AnovaBasis((L, Kc), ["f", "context"])
    v = y.ravel()
    ss = {t.kind if t.kind != "main" else t.name: float((B.project(v, t) ** 2).sum()) for t in B.terms}
    ssf, ssc, ssi = ss["f"], ss["context"], ss["remainder"]
    out = {"L": L, "K": Kc, "ss_f": ssf, "ss_context": ssc, "ss_int": ssi,
           "phi": ssf / (ssf + ssi) if ssf + ssi > 1e-12 else float("nan"), "null_phi": 1.0 / Kc}
    if sigma is not None and np.isfinite(sigma):
        fa = max(ssf - (L - 1) * sigma ** 2, 0.0)
        ia = max(ssi - (L - 1) * (Kc - 1) * sigma ** 2, 0.0)
        out["phi_noise_adj"] = fa / (fa + ia) if fa + ia > 1e-12 else float("nan")
    acc, chance, rel_pick, rel_rand = [], [], [], []
    for k in range(Kc):
        pred = y[:, [j for j in range(Kc) if j != k]].mean(1)
        tp = np.flatnonzero(pred >= pred.max() - 1e-9)
        col = y[:, k]
        tb = np.flatnonzero(col >= col.max() - 1e-9)
        acc.append(len(set(tp) & set(tb)) / len(tp))
        chance.append(len(tb) / L)
        if col.max() > 0:
            rel_pick.append(float(np.mean(col[tp] / col.max())))
            rel_rand.append(float(np.mean(col / col.max())))
    out.update({"top1": float(np.mean(acc)), "top1_chance": float(np.mean(chance)),
                "rel_pick": float(np.mean(rel_pick)) if rel_pick else float("nan"),
                "rel_random": float(np.mean(rel_rand)) if rel_rand else float("nan")})
    return out


def static_units(rec: dict, sigma: float) -> list:
    from chemharness import features as Fe
    units = []
    for t, tb in sorted(rec["tables"].items()):
        for fi, f in enumerate(tb["factors"]):
            g = crossed_subgrid(tb["cells"], tb["factors"], fi)
            if g is None:
                continue
            S, K, y = g
            st = subgrid_stats(y, sigma)
            if not np.isfinite(st["phi"]):
                st["degenerate"] = True
            units.append({"table": t, "doi": tb["doi"], "class": tb["class"], "factor": f,
                          "axis_type": Fe.axis_type(f), **st})
    return units


def cluster_boot(groups: dict, stat, rng, nb: int = NB) -> list:
    """Paper-clustered bootstrap: groups = paper -> list of table-level records; stat(list of records) -> float."""
    keys = sorted(groups)
    vals = []
    for _ in range(nb):
        pick = rng.integers(0, len(keys), len(keys))
        recs = [r for i in pick for r in groups[keys[i]]]
        v = stat(recs)
        if np.isfinite(v):
            vals.append(v)
    return _ci(vals)


def static_analysis() -> dict:
    t0 = time.time()
    rec = static_reconstruct()
    noise = replicate_noise(rec["tables"])
    units = static_units(rec, noise["sigma"])
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    (STATIC_DIR / ".gitignore").write_text("*\n")
    with open(STATIC_DIR / "units.jsonl", "w") as fh:
        for u in units:
            fh.write(json.dumps(u) + "\n")
    # table-level records (mean over the table's crossed factors with a defined phi)
    by_t = defaultdict(list)
    for u in units:
        if np.isfinite(u["phi"]):
            by_t[u["table"]].append(u)
    trec = []
    for t, us in sorted(by_t.items()):
        r = {"table": t, "doi": us[0]["doi"], "class": us[0]["class"], "n_units": len(us)}
        for k in ("phi", "null_phi", "phi_noise_adj", "top1", "top1_chance", "rel_pick", "rel_random"):
            v = np.array([u.get(k, np.nan) for u in us], float)
            r[k] = float(np.nanmean(v)) if np.isfinite(v).any() else float("nan")
        r["ss_f"] = float(sum(u["ss_f"] for u in us))
        r["ss_int"] = float(sum(u["ss_int"] for u in us))
        trec.append(r)
    with open(STATIC_DIR / "tables.jsonl", "w") as fh:
        for r in trec:
            fh.write(json.dumps(r) + "\n")
    rng = np.random.default_rng(2026)

    def summarise(rs: list) -> dict:
        if not rs:
            return {"n_tables": 0}
        groups = defaultdict(list)
        for r in rs:
            groups[r["doi"]].append(r)
        mean = lambda k: (lambda xs: float(np.nanmean([x[k] for x in xs])) if xs else float("nan"))  # noqa: E731
        ratio = lambda xs: (sum(x["ss_f"] for x in xs) / sum(x["ss_f"] + x["ss_int"] for x in xs)  # noqa: E731
                            if xs else float("nan"))
        out = {"n_tables": len(rs), "n_papers": len(groups), "n_units": int(sum(r["n_units"] for r in rs))}
        for k in ("phi", "null_phi", "phi_noise_adj", "top1", "top1_chance", "rel_pick", "rel_random"):
            out[k] = mean(k)(rs)
            out[k + "_ci"] = cluster_boot(groups, mean(k), rng, 2000 if len(groups) < 5 else NB)
        out["phi_median"] = float(np.median([r["phi"] for r in rs]))
        out["frac_phi_gt_half"] = float(np.mean([r["phi"] > 0.5 for r in rs]))
        out["phi_ss_pooled"] = ratio(rs)
        out["phi_ss_pooled_ci"] = cluster_boot(groups, ratio, rng)
        out["top1_minus_chance_ci"] = cluster_boot(
            groups, lambda xs: float(np.mean([x["top1"] - x["top1_chance"] for x in xs])), rng)
        out["phi_values"] = sorted(round(r["phi"], 4) for r in rs)
        return out
    classes = defaultdict(list)
    for r in trec:
        classes[r["class"]].append(r)
    # coverage per class (all tables, crossed or not)
    cov = Counter(tb["class"] for tb in rec["tables"].values())
    qcov = Counter()
    for tb in rec["tables"].values():
        qcov[tb["class"]] += tb["n_questions"]
    by_axis = defaultdict(list)
    for u in units:
        if np.isfinite(u["phi"]):
            by_axis[u["axis_type"]].append(u)
    axis = {}
    for a, us in sorted(by_axis.items()):
        axis[a] = {"n_units": len(us), "n_tables": len({u["table"] for u in us}),
                   "phi_mean": float(np.mean([u["phi"] for u in us])),
                   "top1": float(np.mean([u["top1"] for u in us])),
                   "top1_chance": float(np.mean([u["top1_chance"] for u in us]))}
    shapes = Counter((u["L"], u["K"]) for u in units)
    tabs = rec["tables"]
    out = {
        "stats": {**rec["stats"], "rows_recovered": int(sum(t["n_rows"] for t in tabs.values())),
                  "entries_in_source_tables": int(sum(t["total_entries"] for t in tabs.values())),
                  "factors_per_table_median": float(np.median([len(t["factors"]) for t in tabs.values()])),
                  "table_factors": int(sum(len(t["factors"]) for t in tabs.values())),
                  "units_crossed": len(units), "units_degenerate": int(sum(not np.isfinite(u["phi"]) for u in units)),
                  "tables_crossed": len(trec), "papers_crossed": len({r["doi"] for r in trec}),
                  "questions_in_crossed_tables": int(sum(tabs[r["table"]]["n_questions"] for r in trec)),
                  "subgrid_shapes": {f"{a}x{b}": n for (a, b), n in sorted(shapes.items())}},
        "noise": noise, "pooled": summarise(trec),
        "classes": {c: {**summarise(rs), "tables_total": cov[c], "questions_total": qcov[c]}
                    for c, rs in sorted(classes.items(), key=lambda kv: -len(kv[1]))},
        "classes_uncrossed": {c: {"tables_total": cov[c], "questions_total": qcov[c]} for c in cov if c not in classes},
        "axis_types": axis, "sec": round(time.time() - t0, 1)}
    return out


# ================================================================================================ driver
def run(workers: int) -> dict:
    t0 = time.time()
    labs = [t[0] for t in TABLES]
    jobs = [(lab, "v2", -1) for lab in labs] + [(lab, s, -1) for lab in labs for s in ("uniform_prior", "fine_grid")]
    jobs += [(lab, "v2", r) for lab in labs for r in range(NHALF)]
    res = defaultdict(list)
    with Pool(workers) as pool:
        for k, r in enumerate(pool.imap_unordered(job, jobs, chunksize=4)):
            res[(r["lab"], r["cfg"], r["rep"] >= 0)].append(r)
            if (k + 1) % 400 == 0:
                print(f"  {k + 1}/{len(jobs)} fits, {time.time() - t0:.0f}s", flush=True)
    tabs = {}
    for lab in labs:
        full = res[(lab, "v2", False)][0]
        reps = sorted(res[(lab, "v2", True)], key=lambda r: r["rep"])
        sens = {s: res[(lab, s, False)][0] for s in ("uniform_prior", "fine_grid")}
        tabs[lab] = analyse_table(lab, full, reps, sens)
    print(f"part 1 done {time.time() - t0:.0f}s", flush=True)
    st = static_analysis()
    print(f"part 2 done {time.time() - t0:.0f}s", flush=True)
    out = {"config": {"stage1": cfg_of("v2").as_dict(), "n_boot": NB, "n_half": NHALF, "few_tasks": FEW_TASKS,
                      "kl_min": KL_MIN},
           "tables": tabs, "pooled": pooled(tabs), "evidence": evidence_rows(tabs), "static": st,
           "sec": round(time.time() - t0, 1)}
    return out


def strip_private(res: dict) -> dict:
    out = json.loads(json.dumps(res, default=_jsonable))
    for t in out["tables"].values():
        t.pop("_dev", None)
        t.pop("_boot_main", None)
        t.pop("_boot_total", None)
    return out


def _jsonable(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, tuple):
        return list(o)
    raise TypeError(type(o))


# ================================================================================================ report
def f2(x, k=2):
    return "–" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{k}f}"


def fci(v, ci, k=2):
    return f"{f2(v, k)} [{f2(ci[0], k)}, {f2(ci[1], k)}]"


def plot(res: dict):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"main_universal": "#2a78d6", "main_attribute": "#eb6834", "main_similarity": "#1baf7a",
              "main_task": "#eda100", "int_shared": "#e87ba4", "int_task": "#008300"}
    surface, ink, ink2, grid = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
    tabs = res["tables"]
    xs, labels, groups, x = [], [], [], 0.0
    bars = []
    for lab, t in tabs.items():
        start = x
        for fn in t["factors"]:
            r = t["factors_detail"][fn]
            bars.append((x, lab, fn, r))
            labels.append(short_factor(fn))
            xs.append(x)
            x += 1.0
        groups.append((lab, start, x - 1.0))
        x += 0.8
    fig, ax = plt.subplots(figsize=(13.5, 5.6), dpi=150)
    fig.patch.set_facecolor(surface)
    ax.set_facecolor(surface)
    for xi, lab, fn, r in bars:
        bottom = 0.0
        for k in COMP:
            v = r.get(k, 0.0)
            ax.bar(xi, v, bottom=bottom, width=0.78, color=colors[k], edgecolor=surface, linewidth=1.2,
                   label=COMP_LABEL[k] if xi == bars[0][0] else None)
            bottom += v
        ax.text(xi, 1.015, f"{r['S_total']:.2f}", ha="center", va="bottom", fontsize=7, color=ink2)
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=55, ha="right", fontsize=8, color=ink)
    for lab, a, b in groups:
        t = tabs[lab]
        ax.annotate(f"{lab}\n{t['n_tasks']} tasks", xy=((a + b) / 2, -0.25), xycoords=("data", "axes fraction"),
                    ha="center", va="top", fontsize=8.5, color=ink, fontweight="bold")
    ax.set_ylim(0, 1.08)
    ax.set_xlim(-0.7, x - 0.8 + 0.2)
    ax.set_ylabel("fraction of the factor's total effect (Sobol total index)", fontsize=9, color=ink)
    ax.yaxis.grid(True, color=grid, linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(ink2)
    ax.tick_params(colors=ink2, labelsize=8)
    ax.set_title("Separability atlas: main effect (split by ARC-GP Stage-1 task-covariance shares) vs interactions, "
                 "per factor\nnumbers above bars = factor's total share of the task's effect variance; one-factor "
                 "tables (T5, H2) have no interactions by construction", fontsize=10, color=ink, loc="left")
    h, lb = ax.get_legend_handles_labels()
    ax.legend(h[::-1], lb[::-1], loc="upper left", bbox_to_anchor=(1.005, 1.0), fontsize=8, frameon=False,
              labelcolor=ink)
    fig.subplots_adjust(bottom=0.27, right=0.80, left=0.06, top=0.86)
    fig.savefig(OUT_PNG, facecolor=surface)
    plt.close(fig)


def pretty_class(c: str) -> str:
    if c.startswith("ALL"):
        return "all classes, pooled"
    return c.replace("C_H_", "C–H ").replace("_OR_", " / ").replace("_", " ").lower().replace("c–h", "C–H")


def short_factor(fn: str) -> str:
    return fn.replace("_SMILES", "").replace("_name", "")


def plot_static(res: dict):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    st = res["static"]
    surface, ink, ink2, grid = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
    c1, c2 = "#2a78d6", "#eb6834"
    cls = [(c, v) for c, v in st["classes"].items() if v.get("n_tables", 0) > 0]
    cls.sort(key=lambda kv: (kv[1]["n_tables"], kv[0]))
    rows = [("ALL CLASSES (pooled)", st["pooled"])] + cls[::-1]
    rows = rows[::-1]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 0.36 * len(rows) + 1.8), dpi=150, sharey=True,
                                 gridspec_kw={"width_ratios": [1.25, 1]})
    fig.patch.set_facecolor(surface)
    rng = np.random.default_rng(0)
    for i, (c, v) in enumerate(rows):
        vals = np.array(v["phi_values"])
        a1.scatter(vals, i + rng.uniform(-0.18, 0.18, len(vals)), s=10, color=c1, alpha=0.45, linewidths=0)
        a1.plot(v["phi_ci"], [i, i], color=ink, linewidth=1.6)
        a1.scatter([v["phi"]], [i], s=36, color=ink, zorder=3)
        a2.plot(v["top1_ci"], [i + 0.12, i + 0.12], color=c1, linewidth=1.6)
        a2.scatter([v["top1"]], [i + 0.12], s=30, color=c1, zorder=3, label="main-effect pick" if i == 0 else None)
        a2.scatter([v["top1_chance"]], [i - 0.12], s=30, color=c2, marker="D", zorder=3,
                   label="chance" if i == 0 else None)
    names = [f"{pretty_class(c)} ({v['n_tables']})" for c, v in rows]
    a1.set_yticks(range(len(rows)))
    a1.set_yticklabels(names, fontsize=8, color=ink)
    a1.axvline(0.5, color=ink2, linestyle=":", linewidth=1)
    a1.set_xlim(-0.03, 1.03)
    a1.set_xlabel("main fraction φ = SS_f / (SS_f + SS_f×context): tables (dots), mean, 95% CI\n"
                  "dotted line: white-noise value 0.5 (two contexts)", fontsize=8, color=ink)
    a2.set_xlim(-0.03, 1.03)
    a2.set_xlabel("top-1 rate of the leave-one-context-out\nmain-effect pick (95% CI) vs chance", fontsize=8,
                  color=ink)
    a2.legend(loc="lower right", fontsize=8, frameon=False)
    for a in (a1, a2):
        a.set_facecolor(surface)
        a.xaxis.grid(True, color=grid, linewidth=0.6)
        a.set_axisbelow(True)
        for s in ("top", "right"):
            a.spines[s].set_visible(False)
        a.tick_params(colors=ink2, labelsize=8)
    fig.suptitle(f"Static setting (RxnOptBench precedent subsets): separability of a factor across contexts, by "
                 f"reaction class (number of tables with a crossed sub-grid; {st['stats']['tables_crossed']} of "
                 f"{st['stats']['tables']} tables)", fontsize=10, color=ink, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(OUT_PNG_S, facecolor=surface)
    plt.close(fig)


def write_md(res: dict):
    tabs, P, st = res["tables"], res["pooled"], res["static"]
    L = []
    L.append("# Separability atlas: main effects vs interactions, and universal vs context-dependent vs "
             "task-specific main effects\n")
    L.append("Generated by `scripts/arcgp/atlas.py` (CPU only, no LLM calls). Method in the script docstring; short "
             "version below. Post hoc / descriptive: no index here was pre-registered, and T1-T5 motivated ARC-GP.\n")
    L += reading(res)
    L.append("\n## Method (short)\n")
    L.append("- **Term shares (a).** Each task's grid is standardised (unit variance). S_e = task mean of "
             "||P_e y||² / N for every ANOVA term e (orthogonal projection; Σ_e S_e = 1). Per factor: first-order "
             "share S_f, total share S_Tf (all parts containing f), main fraction φ_f = S_f / S_Tf. White-noise "
             "reference E S_e = d_e / (N − 1). Interaction shares include measurement noise (no replicates).")
    L.append("- **Task-covariance shares (b).** ARC-GP Stage 1 on all tasks of a table: for every term "
             "K_e = s_e²(π₀ 11ᵀ + Σ_b π_b G_b + π_I I), posterior over supports (lattice of additive kernel sets, "
             "size prior) and simplex nodes (step 0.1; π_I and each named element ≥ 0.1). Reported: posterior "
             "means E[π]. Groups: universal π₀; attribute-dependent Σπ_a; similarity π_s; task-specific π_I. "
             "Because of the grid floors, π_I ≥ 0.1 in every non-private support.")
    L.append(f"- **CIs (c).** (a): campaign bootstrap ({NB}). (b) and composites: delete-half jackknife ({NHALF} "
             "subsets of ⌈n/2⌉ tasks, Stage 1 refitted, deviations scaled by √(m/(n−m))). A with-replacement "
             "bootstrap would duplicate tasks, and duplicates are perfectly correlated, which pushes π_I to its "
             "floor. Calibration: median width ratio jackknife / bootstrap on the (a) shares = "
             + ", ".join(f"{lab} {f2(t['jack_vs_boot_width_ratio'])}" for lab, t in tabs.items()) + ".")
    L.append(f"- **Identifiability flags.** 'few tasks' (n < {FEW_TASKS}), 'few levels' (d_e ≤ 2), 'posterior ~ "
             f"prior' (KL(posterior ‖ prior) on the (support, π) grid < {KL_MIN} nat: the shares mostly restate the "
             "prior).\n")
    # pooled
    L.append("## Pooled summary (Part 1, 8 tables)\n")
    L.append("Mean over factors (median; range) with 95% CI. φ over the 16 factors of the six multi-factor tables "
             "(campaign bootstrap, stratified by table); everything else delete-half jackknife.\n")
    L.append("| quantity | mean [95% CI] | median | range |")
    L.append("|---|---|---|---|")
    L.append(f"| main fraction φ_f = S_f / S_Tf (16 factors) | {fci(P['phi']['mean'], P['phi']['ci'])} | "
             f"{f2(P['phi']['median'])} | {f2(P['phi']['min'])} – {f2(P['phi']['max'])} |")
    L.append(f"| φ as ratio of summed shares (variance-weighted) | {f2(P['phi_ratio_of_sums'])} | | |")
    v = P["factor_phi_shared"]
    L.append(f"| φ_shared: main fraction of the cross-task-reproducible effect (noise-free under the model; 16 "
             f"factors) | {fci(v['mean'], v['ci'])} | {f2(v['median'])} | {f2(v['min'])} – {f2(v['max'])} |")
    for k in COMP:
        v = P[f"factor_{k}"]
        L.append(f"| {COMP_LABEL[k]} (fraction of factor's total effect, 16 factors) | {fci(v['mean'], v['ci'])} | "
                 f"{f2(v['median'])} | {f2(v['min'])} – {f2(v['max'])} |")
    for g in GROUPS:
        v = P[f"main_{g}"]
        L.append(f"| main term {GROUP_LABEL[g]} (18 factors; prior mean {f2(v['prior_mean'])}) | "
                 f"{fci(v['mean'], v['ci'])} | {f2(v['median'])} | {f2(v['min'])} – {f2(v['max'])} |")
    sp = P["spearman_Sf_phi"]
    L.append(f"\nFactor size vs separability: Spearman(S_f, φ_f) = {f2(sp['rho'])} (p = {sp['p']:.3f}, n = "
             f"{sp['n']}). Dominant factor (largest S_f) of each multi-factor table: "
             + ", ".join(f"{lab} {short_factor(v['factor'])} φ {f2(v['phi'])} / φ_shared {f2(v['phi_shared'])}"
                         for lab, v in P["dominant_factor"].items())
             + f". Main terms with KL < {KL_MIN} nat (shares ≈ prior): {', '.join(P['kl_below_min_main']) or 'none'}.")
    c = P["ctx_attribute_vs_similarity"]
    L.append(f"\nMain terms with a similarity kernel ({c['n_factors']} factors: T1-T5, H3): Σπ_a > π_s in "
             f"{c['attribute_gt_similarity']} of {c['n_factors']}; mean Σπ_a = {f2(c['mean_attribute'])}, "
             f"mean π_s = {f2(c['mean_similarity'])}.\n")
    L.append("Table composition of the total effect variance (mean over 8 tables [jackknife CI]): "
             + "; ".join(f"{COMP_LABEL.get(k, k)} {fci(P['table_' + k]['mean'], P['table_' + k]['ci'])}"
                         for k in ("main", "main_universal", "main_attribute", "main_similarity", "main_task",
                                   "int_shared", "int_task")) + f". Six multi-factor tables: main "
             f"{fci(P['table_main_multi']['mean'], P['table_main_multi']['ci'])}; main fraction of the "
             f"cross-task-reproducible variance {fci(P['table_main_of_shared_multi']['mean'], P['table_main_of_shared_multi']['ci'])}"
             ". Per table: " + ", ".join(f"{lab} main {f2(t['table']['main'])} / reproducible "
                                        f"{f2(t['table']['main_of_shared'])}" for lab, t in tabs.items()) + ".\n")
    # per table: factor table
    L.append("## Per factor (Part 1)\n")
    L.append("S_f, S_Tf: shares of the task's total effect variance (bootstrap CI). φ = S_f / S_Tf (measurement "
             "noise counts as interaction). φ_shared = S_f(1 − π_I) / [S_f(1 − π_I) + Σ_e∋f S_e(1 − π_I,e)]: the "
             "same ratio for the part of each term that is reproducible across tasks (noise is independent across "
             "tasks, so under the model it sits in π_I; so does genuinely task-specific structure). Composition "
             "columns are fractions of the factor's total effect S_Tf (jackknife CI); they sum to 1.\n")
    L.append("| table | factor | levels | S_f | S_Tf | φ | φ_shared | main: universal | main: attribute | "
             "main: similarity | main: task-specific | interaction: shared | interaction: task-specific |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for lab, t in tabs.items():
        for i, fn in enumerate(t["factors"]):
            r = t["factors_detail"][fn]
            cj = r["ci_jack"]
            phi = (f"{f2(r['phi'])} (1 factor)" if r["one_factor_table"]
                   else fci(r["phi"], r["phi_ci_boot"]))
            phs = "–" if r["one_factor_table"] else fci(r["phi_shared"], cj.get("phi_shared", [np.nan] * 2))
            L.append(f"| {lab} | {short_factor(fn)} | {t['shape'][i]} | {fci(r['S_main'], r['S_main_ci_boot'])} | "
                     f"{fci(r['S_total'], r['S_total_ci_boot'])} | {phi} | {phs} | "
                     + " | ".join(fci(r[k], cj.get(k, [np.nan, np.nan])) for k in COMP) + " |")
    # per term
    L.append("\n## Per ANOVA term: share and task-covariance shares (Part 1)\n")
    L.append("S_e with bootstrap CI and the white-noise reference d_e/(N−1). Group shares: posterior mean "
             "[delete-half jackknife CI] (prior mean in parentheses). KL = KL(posterior ‖ prior) in nats.\n")
    for lab, t in tabs.items():
        L.append(f"### {lab} {t['name']} ({t['split']}): {t['n_tasks']} tasks, grid {' x '.join(map(str, t['shape']))}"
                 f", kernels {', '.join(t['dictionary'])}"
                 + (f"; dropped {t['dropped']}" if t["dropped"] else "")
                 + (f"; nested attribute partitions {t['nested_attributes']}" if t["nested_attributes"] else "")
                 + "\n")
        L.append("Attributes: " + ", ".join(f"{a} ({v['n_values']} values, {v['share_pairs']:.2f} of task pairs "
                                            f"share it)" for a, v in t["attributes"].items()) + ".\n")
        L.append("| term | d_e | S_e [CI] (noise ref) | universal π₀ | attribute Σπ_a | similarity π_s | "
                 "task-specific π_I | KL | flags |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for tn, r in t["terms"].items():
            g = r["group"]
            cells = []
            for k in GROUPS:
                if k == "similarity" and not t["has_similarity"]:
                    cells.append("–")
                elif k == "attribute" and not any(n.startswith("a:") for n in t["dictionary"]):
                    cells.append("–")
                elif k == "attribute" and r["kind"] == "remainder":
                    cells.append("– (not in lattice)")
                else:
                    cells.append(f"{fci(g[k], r['group_ci'][k])} ({f2(r['group_prior'][k])})")
            L.append(f"| {short_factor(tn)} | {r['d']} | {fci(r['S'], r['S_ci_boot'])} ({f2(r['white_noise_share'])})"
                     f" | " + " | ".join(cells) + f" | {f2(r['kl'], 1)} | {', '.join(r['flags']) or '–'} |")
        # per attribute split of main terms
        att = [n for n in t["dictionary"] if n.startswith("a:")]
        if len(att) > 1:
            L.append("\nPer-attribute split of Σπ_a (main terms; posterior mean [jackknife CI]):\n")
            for fn in t["factors"]:
                r = t["terms"][fn]
                L.append(f"- {short_factor(fn)}: " + "; ".join(
                    f"{a[2:]} {fci(r['kernel'][a], r['kernel_ci'].get(a, [np.nan, np.nan]))}" for a in att))
        L.append("")
    # evidence
    L.append("## Few attributes or global similarity? Per-term evidence (main terms)\n")
    L.append("log Bayes factor vs pool (support {0, I}) of: the best single attribute, the best additive attribute "
             "pair, the best attribute-only support (any size), similarity alone, the best attributes + similarity "
             "support; 'attr − sim' = best attribute-only minus similarity alone (> 0: a few attributes explain the "
             "context-dependent part better than global similarity). Posterior mass by support class (size prior).\n")
    L.append("| table | factor | best single attribute | best pair | best attribute set | similarity | "
             "attributes + similarity | attr − sim | highest evidence | posterior: attributes only / similarity "
             "only / both / pool / private |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for e in res["evidence"]:
        t = tabs[e["table"]]
        cl = t["terms"][e["factor"]]["classes"]
        att_only = cl["one attribute"] + cl["several attributes"]
        sn = f" ({e['single_name'].replace('route:', '')})" if e["single_name"] else ""
        bn = f" ({e['best_attribute_set'].replace('route:', '')})" if e["best_attribute_set"] else ""
        L.append(f"| {e['table']} | {short_factor(e['factor'])} | {f2(e['single'], 1)}{sn} | {f2(e['pair'], 1)} | "
                 f"{f2(e['attribute_set'], 1)}{bn} | {f2(e['similarity'], 1)} | {f2(e['attributes_similarity'], 1)} | "
                 f"{f2(e['attr_minus_sim'], 1)} | {e['best_class'].replace('_', ' ')} | {att_only:.2f} / "
                 f"{cl['similarity']:.2f} / {cl['attributes + similarity']:.2f} / {cl['pool']:.2f} / "
                 f"{cl['private']:.2f} |")
    # sensitivity
    L.append("\n## Sensitivity of the main-term shares (point estimates)\n")
    L.append("| table | factor | v2 (π₀ / Σπ_a / π_s / π_I) | uniform lattice prior | finer grid (step 0.05, floors "
             "0.05, ≤ 3 kernels) |")
    L.append("|---|---|---|---|---|")
    for lab, t in tabs.items():
        for fn in t["factors"]:
            r = t["terms"][fn]
            q = lambda g: " / ".join(f2(g[k]) for k in GROUPS)  # noqa: E731
            L.append(f"| {lab} | {short_factor(fn)} | {q(r['group'])} | {q(r['sensitivity']['uniform_prior'])} | "
                     f"{q(r['sensitivity']['fine_grid'])} |")
    # static
    s = st["stats"]
    L.append("\n## Part 2: static setting (RxnOptBench precedent subsets)\n")
    L.append(f"**Reconstruction.** {s['questions']} questions from {s['tables']} source tables ({s['papers']} papers). "
             "Every option and every precedent row carries its source-row index, so each table's measured rows are "
             f"the union over its questions: {s['rows_recovered']} rows recovered (the tables list "
             f"{s['entries_in_source_tables']} entries in total). Over the varying factors, {s.get('level_conflicts', 0)}"
             f" level conflicts and {s.get('value_conflicts', 0)} outcome conflicts between copies of a row; "
             f"{s.get('rows_dropped', 0)} rows lack a level and are dropped. So yes: the cells can be reconstructed.\n")
    L.append(f"**But the designs are one-factor-at-a-time.** Of {s['table_factors']} (table, factor) pairs, only "
             f"{s['units_crossed']} have a complete crossed sub-grid (≥ 2 levels of the factor each measured in ≥ 2 "
             f"contexts), in {s['tables_crossed']} tables from {s['papers_crossed']} papers "
             f"({s['questions_in_crossed_tables']} of the {s['questions']} questions); sub-grid shapes (levels x "
             f"contexts): {s['subgrid_shapes']}. {s['units_degenerate']} sub-grids are constant (φ undefined). In the "
             "other tables, interactions are not identifiable from the data at all.\n")
    nz = st["noise"]
    L.append(f"Replicate noise (rows with identical levels on every factor; {nz['groups']} groups, {nz['df']} df): "
             f"median |difference| {f2(nz['median_abs_diff'], 1)} points ({nz['frac_abs_diff_le_5'] * 100:.0f}% within "
             f"5 points), robust σ ≈ {f2(nz['sigma'], 1)} (pooled sd {f2(nz['sigma_sd'], 1)}). These are upper bounds "
             "(identity resolution ignores amounts, so some 'duplicates' are different conditions); the "
             "noise-adjusted φ below subtracts the robust σ² per degree of freedom and therefore overstates "
             "separability. The raw φ is the conservative number.\n")
    pp = st["pooled"]
    L.append("**Pooled over crossed tables** (table = mean over its crossed factors; paper-clustered bootstrap CI): "
             f"φ = {fci(pp['phi'], pp['phi_ci'])} (median {f2(pp['phi_median'])}; white-noise reference "
             f"{f2(pp['null_phi'])}); φ > 0.5 in {pp['frac_phi_gt_half'] * 100:.0f}% of tables; SS-pooled φ = "
             f"{fci(pp['phi_ss_pooled'], pp['phi_ss_pooled_ci'])}; noise-adjusted φ = "
             f"{fci(pp['phi_noise_adj'], pp['phi_noise_adj_ci'])}. Leave-one-context-out main-effect pick: top-1 "
             f"{fci(pp['top1'], pp['top1_ci'])} vs chance {f2(pp['top1_chance'])} (difference CI "
             f"[{f2(pp['top1_minus_chance_ci'][0])}, {f2(pp['top1_minus_chance_ci'][1])}]); relative outcome of the "
             f"pick {f2(pp['rel_pick'])} vs {f2(pp['rel_random'])} for a random level.\n")
    L.append("| reaction class | tables crossed / all | questions (all) | φ mean [95% CI] | φ median | φ > 0.5 | "
             "SS-pooled φ | top-1 [95% CI] | chance | rel. outcome pick / random |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for c, v in st["classes"].items():
        L.append(f"| {c} | {v['n_tables']} / {v['tables_total']} | {v['questions_total']} | "
                 f"{fci(v['phi'], v['phi_ci'])} | {f2(v['phi_median'])} | {v['frac_phi_gt_half'] * 100:.0f}% | "
                 f"{f2(v['phi_ss_pooled'])} | {fci(v['top1'], v['top1_ci'])} | {f2(v['top1_chance'])} | "
                 f"{f2(v['rel_pick'])} / {f2(v['rel_random'])} |")
    unc = st["classes_uncrossed"]
    if unc:
        L.append("\nClasses without any crossed sub-grid: " + ", ".join(
            f"{c} (0 / {v['tables_total']})" for c, v in sorted(unc.items())) + ".\n")
    L.append("\nBy factor type (all crossed units; axis families of `features.axis_type`):\n")
    L.append("| factor type | units | tables | φ mean | top-1 | chance |")
    L.append("|---|---|---|---|---|---|")
    for a, v in sorted(st["axis_types"].items(), key=lambda kv: -kv[1]["n_units"]):
        L.append(f"| {a} | {v['n_units']} | {v['n_tables']} | {f2(v['phi_mean'])} | {f2(v['top1'])} | "
                 f"{f2(v['top1_chance'])} |")
    L.append("\nPer-item records (table ids, factor names) are only in `runs/atlas_static/` (git-ignored); this "
             "file and atlas.json hold aggregates only.\n")
    L.append("Figures: `atlas.png` (Part 1 stacked bars), `atlas_static.png` (Part 2 by reaction class).\n")
    OUT_MD.write_text("\n".join(L) + "\n")


def reading(res: dict) -> list:
    """Plain answers. Numbers are read from the result; the wording was fixed after the results were seen (post hoc,
    descriptive)."""
    tabs, P, st = res["tables"], res["pooled"], res["static"]
    fd = {(lab, fn): t["factors_detail"][fn] for lab, t in tabs.items() for fn in t["factors"]}
    multi = {k: v for k, v in fd.items() if not v["one_factor_table"]}
    low = sorted(multi.items(), key=lambda kv: kv[1]["phi"])[:5]
    pp, ss = st["pooled"], st["stats"]
    ev = res["evidence"]
    ev_sim = [e for e in ev if e["attr_minus_sim"] is not None]
    sim_wins = [e for e in ev_sim if e["attr_minus_sim"] < 0]
    att_wins = [e for e in ev_sim if e["attr_minus_sim"] > 0]
    both_best = [e for e in ev_sim if e["best_class"] == "attributes_similarity"]
    add_sim = [e["attributes_similarity"] - e["attribute_set"] for e in ev_sim
               if e["attributes_similarity"] is not None and e["attribute_set"] is not None]
    g = {k: P[f"main_{k}"] for k in GROUPS}
    ctx = g["attribute"]["mean"] + g["similarity"]["mean"]
    cls = {c: v for c, v in st["classes"].items() if v.get("n_tables", 0) >= 3}
    weak = [c for c, v in cls.items() if v["top1_ci"][0] <= v["top1_chance"]]
    strong = [c for c, v in cls.items() if v["top1_ci"][0] > v["top1_chance"]]
    tm = {lab: t["table"] for lab, t in tabs.items() if len(t["factors"]) > 1}
    L = ["## Answer (plain)\n"]
    L.append("**1. Main effect vs interactions.**")
    L.append(f"- Table level: on the six multi-factor tables, main effects carry {f2(P['table_main_multi']['mean'])} "
             f"of the effect variance (" + ", ".join(f"{k} {f2(v['main'])}" for k, v in tm.items()) + "). "
             f"Restricted to the part that is reproducible across tasks (noise excluded), "
             f"{f2(P['table_main_of_shared_multi']['mean'])} (" + ", ".join(f"{k} {f2(v['main_of_shared'])}"
                                                                         for k, v in tm.items()) + ").")
    L.append(f"- Factor level it is not 'mostly main' for every factor. The main fraction φ_f = S_f / S_Tf has mean "
             f"{f2(P['phi']['mean'])} (median {f2(P['phi']['median'])}, range {f2(P['phi']['min'])}–"
             f"{f2(P['phi']['max'])}; 16 factors), and {f2(P['factor_phi_shared']['mean'])} for the reproducible part "
             f"(median {f2(P['factor_phi_shared']['median'])}). Separability tracks the factor's size: "
             f"Spearman(S_f, φ_f) = {f2(P['spearman_Sf_phi']['rho'])} (this is partly built into the ratio). The "
             f"dominant factor of each table is mostly a main effect in its reproducible part, except on T3 ("
             + ", ".join(f"{lab} {short_factor(v['factor'])} {f2(v['phi_shared'])}"
                         for lab, v in P["dominant_factor"].items()) + "). Minor factors act mostly through "
             "interactions: " + ", ".join(f"{lab} {short_factor(fn)} φ {f2(v['phi'])}" for (lab, fn), v in low) + ".")
    L.append(f"- Interactions are not just noise: of a factor's total effect, {f2(P['factor_int_shared']['mean'])} on "
             f"average is interaction that is shared across tasks (noise cannot be shared), against "
             f"{f2(P['factor_int_task']['mean'])} task-specific interaction (task-specific structure plus noise).")
    L.append("")
    L.append("**2. Universal vs context-dependent vs task-specific (main terms, posterior mean over 18 factors; prior "
             "mean in brackets).**")
    L.append(f"- Universal π₀ {f2(g['universal']['mean'])} [{f2(g['universal']['prior_mean'])}], attribute-dependent "
             f"Σπ_a {f2(g['attribute']['mean'])} [{f2(g['attribute']['prior_mean'])}], similarity π_s "
             f"{f2(g['similarity']['mean'])} [{f2(g['similarity']['prior_mean'])}], task-specific π_I "
             f"{f2(g['task']['mean'])} [{f2(g['task']['prior_mean'])}]; π_I has a grid floor of 0.1 and sits at "
             f"0.10–0.20 on {sum(1 for (lab, fn) in fd if tabs[lab]['terms'][fn]['group']['task'] <= 0.2)} of 18 "
             "main terms.")
    big = defaultdict(list)
    for (lab, fn) in fd:
        gg = tabs[lab]["terms"][fn]["group"]
        three = {"context-dependent": gg["attribute"] + gg["similarity"], "universal": gg["universal"],
                 "task-specific": gg["task"]}
        big[max(three, key=three.get)].append(f"{lab} {short_factor(fn)}")
    L.append(f"- So about {f2(ctx)} of a main effect's variance is context-dependent, about "
             f"{f2(g['universal']['mean'])} universal and about {f2(g['task']['mean'])} task-specific. The "
             "context-dependent part is not a small correction. Largest of the three: "
             + "; ".join(f"{k} on {', '.join(v)}" for k, v in sorted(big.items(), key=lambda kv: -len(kv[1])))
             + ".")
    L.append(f"- Weakly identified: {', '.join(P['kl_below_min_main']) or 'none'} (KL < {KL_MIN} nat: shares ≈ "
             "prior); T1, T3 and H3 have only 9–12 tasks; T5 and H2 are one-factor grids (no interaction to "
             "measure).")
    L.append("")
    L.append("**3. A few attributes or global similarity?**")
    L.append(f"- Among {len(ev_sim)} main terms with a similarity kernel, the best attribute-only support beats "
             f"similarity alone in {len(att_wins)} (by up to "
             f"{f2(max(e['attr_minus_sim'] for e in att_wins), 1)} nats) and loses in {len(sim_wins)} ("
             + ", ".join(f"{e['table']} {short_factor(e['factor'])} {f2(e['attr_minus_sim'], 1)}" for e in sim_wins)
             + f" nats). The best attribute set has 1–3 attributes, usually an additive pair. Σπ_a > π_s in "
             f"{P['ctx_attribute_vs_similarity']['attribute_gt_similarity']} of "
             f"{P['ctx_attribute_vs_similarity']['n_factors']}.")
    L.append(f"- The highest-evidence support is attributes + similarity in {len(both_best)} of {len(ev_sim)}; adding "
             f"similarity to the best attribute set changes the log evidence by {f2(min(add_sim), 1)} to "
             f"+{f2(max(add_sim), 1)} nats (median {f2(float(np.median(add_sim)), 1)}). A few attributes carry most of the "
             "context-dependent part, and graded similarity explains a smaller remainder.")
    L.append("- Where similarity wins: T5 ligand (global fingerprint similarity alone beats the best attribute set, "
             "and attributes get only Σπ_a 0.10); H3 ligand and solvent, where the 'similarity' kernel is an RBF on the "
             "same two condition attributes (graded vs exact match on the same two features, not a global "
             "descriptor); T3 activator and solvent, where every support is within about 2.5 nats of pool (not "
             "identified).")
    L.append("")
    L.append("**4. Static setting (RxnOptBench).**")
    L.append(f"- Reconstruction works ({ss['rows_recovered']} rows of {ss['tables']} tables, no conflicts), but only "
             f"{ss['tables_crossed']} tables ({ss['papers_crossed']} papers, {ss['questions_in_crossed_tables']} of "
             f"{ss['questions']} questions) contain a crossed sub-grid. The other {ss['tables'] - ss['tables_crossed']}"
             " are one-factor-at-a-time designs, where interactions cannot be identified.")
    L.append(f"- Where crossing exists: φ = {fci(pp['phi'], pp['phi_ci'])} against the white-noise "
             f"{f2(pp['null_phi'])}; {pp['frac_phi_gt_half'] * 100:.0f}% of tables have φ > 0.5. The "
             f"leave-one-context-out main-effect pick is best {f2(pp['top1'])} of the time vs "
             f"{f2(pp['top1_chance'])} chance; its relative outcome is {f2(pp['rel_pick'])} vs {f2(pp['rel_random'])} "
             f"for a random level. Classes with ≥ 3 crossed tables whose top-1 CI clears chance: "
             f"{', '.join(pretty_class(c) for c in strong) or 'none'}; CI includes chance: "
             f"{', '.join(pretty_class(c) for c in weak) or 'none'}.")
    L.append("")
    rule = {"holds": [], "partial": [], "fails": []}
    for lab, t in tm.items():
        v = t["main_of_shared"]
        rule["holds" if v >= 0.8 else "partial" if v >= 0.6 else "fails"].append(f"{lab} {f2(v)}")
    t3 = tabs.get("T3")
    L.append("**Verdict.** (Rule, set after seeing the numbers: main fraction of the reproducible variance ≥ 0.8 "
             "holds, 0.6–0.8 partial, < 0.6 fails.)")
    L.append(f"- 'Mostly separable main effects, with a context-dependent part tied to few features' holds on "
             f"{', '.join(rule['holds']) or 'none'}; partially on {', '.join(rule['partial']) or 'none'}, where the "
             f"minor factors act mostly through interactions that are shared across tasks; it fails on "
             f"{', '.join(rule['fails']) or 'none'}"
             + (f" (main effects {f2(t3['table']['main'])} of the variance; φ ≤ "
                f"{f2(max(t3['factors_detail'][f]['phi'] for f in t3['factors']))} for every factor)" if t3 else "")
             + ". It also holds for the dominant factor of most tables but not for the minor factors. H1 qualifies "
             "only after excluding its task-specific interaction (about half of each factor's effect), which may be "
             "noise or genuine task-specific structure; without replicates the data cannot tell them apart.")
    frac_unc = 1 - ss["tables_crossed"] / ss["tables"]
    L.append(f"- In the static benchmark it holds only weakly: main effects are the larger part (φ ≈ {f2(pp['phi'])}) "
             f"but far from all of it. Generality across reaction classes cannot be established, because "
             f"{frac_unc * 100:.0f}% of the source tables have no crossed cells; the evidence comes from "
             f"{ss['tables_crossed']} author-chosen sub-grids, mostly 2 × 2.")
    L.append("- The context-dependent part is tied to a few attributes (1–3, additive) more often than to global "
             "similarity. The best model usually adds a small similarity term. Among identified terms with a "
             "global-descriptor kernel, similarity alone wins only on T5. The context-dependent part is large (about "
             "half of the main-effect variance), so it is not a small correction.")
    return L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("run", "report"))
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    if a.cmd == "run":
        res = run(min(a.workers, 8))
        res = strip_private(res)
        OUT_JSON.write_text(json.dumps(res, indent=1, default=_jsonable))
    res = json.loads(OUT_JSON.read_text())
    write_md(res)
    plot(res)
    plot_static(res)
    print(f"wrote {OUT_JSON.name}, {OUT_MD.name}, {OUT_PNG.name}, {OUT_PNG_S.name}")


if __name__ == "__main__":
    main()

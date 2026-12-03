"""ARC-GP v2 diagnostic lab (scratch, numpy/scipy only, <= 8 processes).

Builds per-target source fits under interchangeable choices and runs them through chemharness.arcgp.TargetModel
(or a re-implementation of the harness ridge corrector), on the LOCO protocol of scripts/arcgp/run_loco.py.

Source-fit choices (per term):
  spec      ARC-GP Stage 1 (Jeffreys/simplex evidence, BMA over hypotheses and nodes), hypothesis set `hset`
  cone      brainstorm-B pilot: one MAP point in the cone of a kernel list (pilot_fwc.fit), single structure
Hypothesis sets: 'spec' {priv, pool, route(a), sim}; 'nosim'; 'add2' (+ all two-element named supports);
  'subsets' (all attribute subsets, additive supports, optional +sim), 'simcomp' (per-component Tanimoto).
Target side: observation scale raw|rel, beta grid, intercept nu2, floors, eta, acquisition, tie order.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import itertools
import sys
import warnings
from dataclasses import replace

import numpy as np
from scipy.special import logsumexp

SP = "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad"
ROOT = "/home/dev/workspace/ChemHarness"
for p in (SP, ROOT + "/scripts/mech_role", ROOT, ROOT + "/scripts/arcgp"):
    if p not in sys.path:
        sys.path.insert(0, p)
import run_loco as R  # noqa: E402
import seq_eval as SE  # noqa: E402
import tables as T  # noqa: E402
import transfer_bo as TB  # noqa: E402
import kernel as KK  # noqa: E402
from chemharness import arcgp as A  # noqa: E402

warnings.simplefilter("ignore", RuntimeWarning)
SHORT = {"SUZUKI": "T1", "BH": "T2", "AMIDE": "T3", "DEOXYF": "T4", "ARYL": "T5"}

# ------------------------------------------------------------------------------------------- data + kernels
_EXT: dict = {}


def ext_data(tb):
    """run_loco.table_data plus an extended kernel dictionary over all campaigns."""
    if tb in _EXT:
        return _EXT[tb]
    d = R.table_data(tb)
    cs = d["cs"]
    C = len(cs)
    names, mats = list(d["D"].names), list(d["D"].G)
    sim, per = KK.tanimoto_matrices(cs)
    if len(per) > 1:
        for comp, M in per.items():
            names.insert(-1, f"s:{comp}")
            mats.insert(-1, np.asarray(M, float))
    names.insert(-1, "text")
    mats.insert(-1, np.asarray(KK.text_matrix(cs), float))
    # substrate-identity kernels (pilot's same_*)
    for comp in cs[0].substrates:
        v = [c.substrates[comp][1] for c in cs]
        if 1 < len(set(v)) < len(v):
            names.insert(-1, f"id:{comp}")
            mats.insert(-1, A.attribute_kernel(v))
    ext = dict(d)
    ext["DX"] = A.Dictionary(names, np.stack(mats), {})
    # grid-order rel tensor per campaign and level codes of every cell (C order)
    shape = d["shape"]
    codes = np.array(list(itertools.product(*[range(L) for L in shape])))
    ext["codes"] = codes
    _EXT[tb] = ext
    return ext


def sub_dict(DX, keep_names):
    idx = [DX.names.index(n) for n in keep_names if n in DX.names]
    return A.Dictionary([DX.names[i] for i in idx], DX.G[idx], {})


# ------------------------------------------------------------------------------------------- hypotheses
def _compositions(total, parts):
    if parts == 1:
        yield (total,)
        return
    for i in range(total + 1):
        for rest in _compositions(total - i, parts - 1):
            yield (i,) + rest


_SIMPLEX_CACHE = {}


def simplex(k_named, step=0.1, pi_min=0.1, with0=True):
    """nodes over (pi_0?, named_1..k, pi_I): named and I >= pi_min, pi_0 >= 0; sums to 1."""
    key = (k_named, step, pi_min, with0)
    if key in _SIMPLEX_CACHE:
        return _SIMPLEX_CACHE[key]
    n = int(round(1 / step))
    m = int(round(pi_min / step))
    n_min = k_named + 1                      # named + I carry the floor
    free = n - m * n_min
    parts = (1 if with0 else 0) + k_named + 1
    if free < 0:
        out = np.zeros((0, parts))
    else:
        rows = []
        for c in _compositions(free, parts):
            c = list(c)
            off = 1 if with0 else 0
            for i in range(off, parts):
                c[i] += m
            rows.append(c)
        out = np.array(rows, float) / n
    _SIMPLEX_CACHE[key] = out
    return out


NO_PI0 = {"on": False}


def _nopi0(H):
    if not NO_PI0["on"]:
        return H
    out = []
    for h in H:
        if h.private or "0" not in h.support:
            out.append(h)
            continue
        if h.name == "pool":
            out.append(h)
            continue
        keep = h.nodes[:, 0] == 0
        out.append(A.Hypothesis(h.name, h.support, h.nodes[keep]))
    return out


def make_hyps(term, D, hset="spec", step=0.1, pi_min=0.1, max_k=None):
    return _nopi0(_make_hyps(term, D, hset, step, pi_min, max_k))


def _make_hyps(term, D, hset="spec", step=0.1, pi_min=0.1, max_k=None):
    """Hypothesis list for one term over dictionary D (names '0', 'a:*', 's', 's:*', 'text', 'id:*', 'I')."""
    H = [A.Hypothesis("private", ("I",), np.array([[1.0]])),
         A.Hypothesis("pool", ("0", "I"), A.simplex_nodes("pool", step, pi_min))]
    attrs = [n for n in D.names if n.startswith("a:")]
    sims = ["s"] if "s" in D.names else []
    comps = [n for n in D.names if n.startswith("s:")]
    rem = term.kind == "remainder"
    if hset in ("spec", "nosim"):
        if not rem:
            H += [A.Hypothesis("route:" + a[2:], ("0", a, "I"), simplex(1, step, pi_min)) for a in attrs]
        if hset == "spec" and sims:
            H.append(A.Hypothesis("sim", ("0", "s", "I"), simplex(1, step, pi_min)))
        return H
    if hset in ("add2", "add2nosim"):
        named = ([] if rem else attrs) + ([] if hset == "add2nosim" else sims)
        H += [A.Hypothesis(("route:" + a[2:]) if a.startswith("a:") else "sim", ("0", a, "I"), simplex(1, step, pi_min))
              for a in named]
        for a, b in itertools.combinations(named, 2):
            nm = "+".join(kname(x) for x in (a, b))
            H.append(A.Hypothesis("route:" + nm, ("0", a, b, "I"), simplex(2, step, pi_min)))
        return H
    if hset in ("subsets", "subsets+sim", "simcomp"):
        base = [] if rem else attrs
        if hset == "subsets+sim":
            base = base + sims
        if hset == "simcomp":
            base = base + comps + sims
        kmax = len(base) if max_k is None else max_k
        for k in range(1, kmax + 1):
            for S in itertools.combinations(base, k):
                nm = "+".join(kname(x) for x in S)
                H.append(A.Hypothesis(("route:" + nm) if nm != "sim" else "sim", ("0",) + S + ("I",), simplex(k, step, pi_min)))
        return H
    if isinstance(hset, dict):                      # fixed supports per term name: {term: [kernel names]}
        sup = hset.get(term.name)
        if sup is None:
            return H
        nm = "route:" + "+".join(kname(x) for x in sup)
        return [H[0], A.Hypothesis(nm, ("0",) + tuple(sup) + ("I",), simplex(len(sup), step, pi_min))]
    raise ValueError(hset)


def kname(x):
    if x.startswith("a:"):
        return x[2:]
    if x == "s":
        return "sim"
    if x.startswith("s:"):
        return "sim[" + x[2:] + "]"
    if x.startswith("id:"):
        return "id[" + x[3:] + "]"
    return x


def size_of(h):
    return 0 if h.name in ("private", "pool") else len(h.support) - 2


# ------------------------------------------------------------------------------------------- source fits
def fit_terms(basis, Ys, Dt, C, method="spec", hset="spec", prior="uniform", step=0.1, pi_min=0.1,
              score="evidence", cone_names=None, map_hyp=False, terms="main", inter_private="spec"):
    """Returns (fits, PY): TermFit list for TargetModel. Ys standardised sources (C, N); Dt dictionary on
    sources + target row (last)."""
    fits, PYs = [], []
    for term in basis.terms:
        PY = basis.project(Ys, term)
        W = PY @ PY.T
        PYs.append(PY)
        fixed_priv = terms == "main" and term.kind != "main"
        if method == "cone" and not (fixed_priv and inter_private == "spec"):
            names = [n for n in cone_names if n in Dt.names]
            Gs = [Dt[n] for n in names]
            import pilot_fwc as P
            p, _ = P.fit([G[:C, :C] for G in Gs], W, term.d)
            w, v, v0 = P.krige(Gs, p, list(range(C)), C)
            if fixed_priv:                              # pilot B: interaction mean 0, variance = MAP prior var
                w, v = np.zeros(C), v0
            hyps = [A.Hypothesis("private", ("I",), np.array([[1.0]])), A.Hypothesis("cone", tuple(names), np.ones((1, len(names))))]
            trW = float(np.trace(W))
            fits.append(A.TermFit(term, hyps, np.zeros(2), np.zeros(2), np.array([-np.inf, 0.0]),
                                  np.stack([np.zeros(C), w]), np.array([trW / max(C * term.d - 2, 1), max(v, 1e-9)]),
                                  np.zeros(2), [np.ones(1), np.ones(1)], trW / C))
            if fixed_priv:
                fits[-1].log_post = np.array([0.0, -np.inf])
                fits[-1].v_bar[0] = max(v0, 1e-9)
            continue
        hyps = make_hyps(term, Dt, hset, step, pi_min)
        if isinstance(hset, dict) and term.name in hset:
            lp = np.array([-np.inf] + [0.0] * (len(hyps) - 1))
        elif prior == "uniform":
            lp = np.full(len(hyps), -np.log(len(hyps)))
        elif prior == "size":       # multiplicity-corrected: mass split equally over support sizes, uniform within
            sz = np.array([size_of(h) for h in hyps])
            lp = np.zeros(len(hyps))
            for s in np.unique(sz):
                lp[sz == s] = -np.log((sz == s).sum())
            lp -= np.log(len(np.unique(sz)))
        else:
            raise ValueError(prior)
        f = A.term_fit(term, hyps, W, Dt, C, lp, score)
        if map_hyp:
            l = np.full(len(hyps), -np.inf)
            l[int(np.argmax(f.log_post))] = 0.0
            f.log_post = l
        fits.append(f)
    return fits, PYs


def make_arc(basis, cfg, fits, PYs, sigma):
    arc = A.ARCGP(basis, cfg)
    arc.fits, arc.PY, arc.sigma, arc.C, arc.has_target = fits, PYs, np.asarray(sigma), len(sigma), True
    return arc


# ------------------------------------------------------------------------------------------- heuristic pieces
def heuristic_prior(d, src, ti, rel_src, route):
    """chem-role main-effects prior on the grid (relative units): sum_f mean_{c in S_f} P_f rel_c."""
    basis = d["basis"]
    cs = d["cs"]
    out = np.zeros(basis.N)
    for term in basis.terms:
        if term.kind != "main":
            continue
        f = term.name
        a = route.get(f)
        if a is None:
            S = list(range(len(src)))
        else:
            S = [j for j, c in enumerate(src) if cs[c].attrs[a] == cs[ti].attrs[a]] or list(range(len(src)))
        out += basis.project(rel_src[S], term).mean(0)
    return out


def ridge_scores(Phi, prior, O, yO, alpha=10.0, start_after=2):
    if len(O) < start_after:
        return prior.copy()
    X = np.hstack([Phi, prior[:, None], np.ones((len(prior), 1))])
    Xo = X[O]
    eo = np.asarray(yO) - prior[O]
    Xc, ec = Xo - Xo.mean(0), eo - eo.mean()
    a = np.linalg.solve(Xc @ Xc.T + alpha * np.eye(len(O)), ec)
    return prior + X @ (Xc.T @ a)


def onehot(codes, shape):
    cols = []
    for f, L in enumerate(shape):
        M = np.zeros((len(codes), L))
        M[np.arange(len(codes)), codes[:, f]] = 1
        cols.append(M)
    return np.hstack(cols)


# ------------------------------------------------------------------------------------------- one LOCO target
DEFAULT = dict(method="spec", hset="spec", prior="uniform", score="evidence", step=0.1, pi_min=0.1, map_hyp=False,
               terms="main", inter_private="spec", obs="raw", acq="nop", ties="random", seeds=None,
               cone_names=None, cfg={}, mean_override=None, updater="gp", heur_route=None, dict_names=None,
               prior_walk=False)


def run_target(tb, ti, opt):
    o = dict(DEFAULT)
    o.update(opt)
    d = ext_data(tb)
    cs, basis = d["cs"], d["basis"]
    C = len(cs)
    t = cs[ti]
    budget = SE.BUDGET[tb]
    seeds = o["seeds"] or SE.SEEDS[tb]
    src = [i for i in range(C) if i != ti and not d["const"][i]]
    DX = d["DX"] if o["dict_names"] is None else sub_dict(d["DX"], o["dict_names"])
    Dt = DX.restrict(src, ti)
    Y = d["Y"][src]
    if o["obs"] == "rel":
        Y = Y / np.nanmax(Y, axis=1, keepdims=True)
    if o.get("impute") == "mean":
        Y = np.where(np.isnan(Y), np.nanmean(Y, axis=1, keepdims=True), Y)
    cfg = A.ARCConfig(terms=o["terms"], acquisition=o["acq"], score=o["score"], step=o["step"], pi_min=o["pi_min"],
                      **o["cfg"])
    Ys, sigma, keep = A.prepare_sources(Y, basis, how=cfg.standardise)
    if o.get("srcscale") == "max":                 # max-normalised, centred, NOT divided by sd
        Yi = np.stack([A.impute_additive(r, basis) for r in Y])
        mx = Yi.max(1, keepdims=True)
        Ys = Yi / mx - (Yi / mx).mean(1, keepdims=True)
        sigma = np.ones(len(Yi)) if o["obs"] == "rel" else mx[:, 0]
    if o.get("no_pi0"):                            # drop the universal kernel from every named support
        o["_no_pi0"] = True
    if o.get("nu2_std") is not None:
        cfg = replace(cfg, nu2=float(o["nu2_std"]) * float(np.mean(sigma)) ** 2)
    NO_PI0["on"] = bool(o.get("no_pi0"))
    fits, PYs = fit_terms(basis, Ys, Dt, len(src), o["method"], o["hset"], o["prior"], o["step"], o["pi_min"],
                          o["score"], o["cone_names"], o["map_hyp"], o["terms"], o["inter_private"])
    arc = make_arc(basis, cfg, fits, PYs, sigma)
    avail = d["idx"][ti]
    tm = arc.target_model(avail)
    y = t.rel if o["obs"] == "rel" else t.y
    rel = t.rel
    Na = len(avail)
    # optional prior-mean override (standardised units), e.g. the heuristic prior
    if o["mean_override"] is not None or o["updater"] == "ridge":
        rel_src = d["Y"][src] / np.nanmax(d["Y"][src], axis=1, keepdims=True)
        rel_src = np.stack([A.impute_additive(r, basis) for r in rel_src])
        if o["mean_override"] == "heuristic":
            hp = heuristic_prior(d, src, ti, rel_src, o["heur_route"] or T.chem_route(tb))[avail]
            scale = np.mean([r.std() for r in rel_src])
            tm.M[:] = (hp / scale)[None]
    prior_mean = tm.prior_mean()
    res = {"target": t.name, "n_struct": tm.n_structures}
    # zero-shot diagnostics
    order0 = np.argsort(-prior_mean, kind="stable")
    hit = np.where(rel[order0] >= 0.95)[0]
    res["prior_walk"] = int(hit[0] + 1) if len(hit) and hit[0] < budget else budget + 1
    res["first_rel"] = float(rel[order0[0]])
    res["top5"] = float(np.mean(rel[order0[:5]]))
    st = []
    Phi = onehot(d["codes"][avail], d["shape"]) if o["updater"] == "ridge" else None
    if o["updater"] == "ridge":
        scale = np.mean([r.std() for r in rel_src])
        prior_rel = prior_mean * scale if o["mean_override"] != "heuristic" else hp
    cache = {}
    for s in range(seeds):
        order = np.random.default_rng(s).permutation(Na) if o["ties"] == "random" else np.arange(Na)
        measured = []
        for _ in range(min(budget, Na)):
            if o["updater"] == "ridge":
                score = np.round(ridge_scores(Phi, prior_rel, measured, rel[measured]), 12)
            else:
                key = tuple(measured)
                if key not in cache:
                    cache[key] = A.acquire(tm, measured, y[measured], cfg.acquisition)
                score = cache[key]
            measured.append(TB.pick(score, measured, order))
        st.append(SE.steps(rel[measured], budget))
    res["steps"] = float(np.mean(st))
    res["per_seed"] = st
    if o["method"] == "spec":
        res["stage1_top"] = {f.term.name: f.hyps[int(np.argmax(f.log_post))].name for f in arc.fits if f.term.kind == "main"}
    return res


def _job(a):
    tb, ti, opt = a
    return run_target(tb, ti, opt)


def run(tb, opt, workers=8):
    import multiprocessing as mp
    d = ext_data(tb)
    with mp.get_context("fork").Pool(workers) as p:
        rows = p.map(_job, [(tb, i, opt) for i in range(len(d["cs"]))], chunksize=1)
    return rows


def summ(rows):
    v = np.array([r["steps"] for r in rows])
    return {"mean": float(v.mean()), "per": v.tolist(), "walk": float(np.mean([r["prior_walk"] for r in rows])),
            "first": float(np.mean([r["first_rel"] for r in rows])), "top5": float(np.mean([r["top5"] for r in rows]))}

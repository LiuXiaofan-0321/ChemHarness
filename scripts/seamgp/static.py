"""SEAM-GP with C = 0 sources on the static benchmark (RxnOptBench v0.2.6 precedent subsets): the zero-source model of
spec §4.2 with the effect-heredity share prior, paper-level meta-split 60 / 20 / 20 (spec §8.3).

Split. Papers ordered by publication date (data/derived/paper_dates.json, as scripts/arcgp/static.py); earliest 60 %
train, next 20 % validation, last 20 % test. Tables of one paper never straddle splits.

Model (per question; chemharness/seamgp.py heredity_mean / share_grid). Grid of the question's compiled design (scope as
selected for ARC-GP-static); terms = main effects and pairs (higher orders in the noise, as ARC-GP-static);
f ~ N(m, s^2 sum_e rho_e k_e) with k_e the unit-diagonal ANOVA-term kernels (arcgp_static.term_kernel), a flat intercept,
noise sigma; rho over a share grid, s over {5, 10, 20, 40}; the components are re-weighted by the exact Gaussian
evidence of the measured rows (prequential), the decision is argmax_j P(candidate j is the best) under the mixture
(common random numbers, 2,000 draws; expected accuracy over exact ties). The prior mean m (design-centre score, LLM
prior when used) and sigma are the ones ARC-GP-static selects for the same variant (its grid search, rerun on the
train + validation papers), so SEAM-GP and ARC-GP-static differ only in the covariance prior.
Share priors:
  evidence prior  rho ~ Dir(conc E[rho | tau]) with the heredity law, tau ~ Dir(1) marginalised (48 draws per design
                  shape); the 7 hyperparameters by maximum likelihood on the training split: the exact ANOVA shares
                  of the fully measured development tasks (T1-T4) plus the marginal likelihood of the measured cells of
                  the training papers' reconstructed source tables (scripts/arcgp/atlas.static_reconstruct; tau and rho
                  marginalised by importance sampling with fixed proposal draws; replicate noise sigma 10.5 points).
  decision prior  Gibbs weights over a share grid (interaction fraction phi in {0, 0.1, 0.25, 0.5}, equal main and
                  equal pair shares) with loss = 1 - expected accuracy on the training questions, eta = c sqrt(8 log K
                  / n), c in {0.5, 1, 2} (spec §8.5).
  hand rule       the corner phi = 0 with equal main shares (additive level means).
Validation chooses evidence vs decision prior (and c); the test split is run once. Reported separately for questions
of crossed source tables (runs/atlas_static/tables.jsonl) and one-factor-at-a-time tables. Metrics: top-1 (expected)
accuracy, paired sign-flip (McNemar-type) test against the hand rule, normalised regret 1 - rel(chosen), log score of
P(best). Comparators: DSD, the model-free hand rule, ARC-GP-static (same variant). Cached LLM outputs only.
Per-question records only under runs/seam_static/ (git-ignored); aggregates in runs/results/seamgp/static.{json,md}.

Usage: .venv/bin/python -I scripts/seamgp/static.py --workers 7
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
from collections import defaultdict  # noqa: E402
from multiprocessing import Pool  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
from scipy.optimize import minimize  # noqa: E402
from scipy.special import gammaln, logsumexp  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import seamcommon as CM  # noqa: E402

for p in (CM.ROOT / "scripts", CM.ROOT / "scripts" / "brainstorm_A"):
    sys.path.insert(0, str(p))
sys.path.insert(0, str(CM.ROOT / "scripts" / "arcgp"))

from chemharness import arcgp as A  # noqa: E402
from chemharness import arcgp_static as S  # noqa: E402
from chemharness import seamgp as SG  # noqa: E402

RECS = CM.ROOT / "runs" / "seam_static"
OUT_JSON, OUT_MD = CM.OUT / "static.json", CM.OUT / "static.md"
FRACS = (0.6, 0.8)
S_GRID = (5.0, 10.0, 20.0, 40.0)
PHI = (0.0, 0.1, 0.25, 0.5)
ETA_C = (0.5, 1.0, 2.0)
N_SHARE = 48
N_DRAWS = 2000
SIGMA_REP = 10.5
VARIANTS = ("nollm", "prior")
PRIMARY = ("deepseek-flash", "nollm")       # G6: the LLM-free zero-source model on the most complete question set


# ================================================================================================ split
def split_of() -> dict:
    from chemharness import rxnopt, stream
    items = rxnopt.load(("single_ref", "all_ref"))
    papers = stream.order_papers(sorted({it.doi for it in items}), stream.paper_dates(), "date")
    n = len(papers)
    a, b = int(round(FRACS[0] * n)), int(round(FRACS[1] * n))
    return {p: ("train" if i < a else "val" if i < b else "test") for i, p in enumerate(papers)}


def crossed_tables() -> set:
    f = CM.ROOT / "runs" / "atlas_static" / "tables.jsonl"
    return {json.loads(line)["table"] for line in f.read_text().splitlines()}


# ================================================================================================ heredity fit
def design_terms(m: int) -> list:
    return [(f,) for f in range(m)] + list(itertools.combinations(range(m), 2))


def dev_shares() -> list:
    """(rho over all terms incl. remainder, tau normalised, term tuples, d) of every fully measured T1-T4 task."""
    import run_loco as R
    out = []
    for tb in ("SUZUKI", "BH", "AMIDE", "DEOXYF"):
        d = R.table_data(tb)
        B = d["basis"]
        src = [i for i in range(len(d["cs"])) if not d["const"][i]]
        Ys, _, _ = A.prepare_sources(d["Y"][src], B)
        terms = [t.parts[0] if len(t.parts[0]) <= 2 else tuple(range(B.m)) for t in B.terms]
        dd = {tt: t.d for tt, t in zip(terms, B.terms)}
        for y in Ys:
            S_e = np.array([float((B.project(y, t) ** 2).sum()) for t in B.terms])
            rho = np.maximum(S_e / S_e.sum(), 1e-6)
            rho = rho / rho.sum()
            tau = np.array([sum(rho[k] for k, tt in enumerate(terms) if f in tt) for f in range(B.m)])
            out.append((rho, tau / tau.sum(), terms, dd))
    return out


def static_tables(split: dict, which=("train",)) -> list:
    """Reconstructed source tables of the given splits with >= 2 varying factors: (codes, L, y)."""
    import atlas as AT
    rec = AT.static_reconstruct()
    out = []
    for t, tb in rec["tables"].items():
        if split.get(tb["doi"]) not in which:
            continue
        keys = list(tb["cells"])
        F = tb["factors"]
        cols, L = [], []
        for fi in range(len(F)):
            lv = {}
            col = [lv.setdefault(k[fi], len(lv)) for k in keys]
            if len(lv) >= 2:
                cols.append(col)
                L.append(len(lv))
        if len(cols) < 2:
            continue
        codes = np.array(cols).T
        rows, ys = [], []
        for k, (key, vals) in enumerate(tb["cells"].items()):
            for v in vals:
                rows.append(codes[k])
                ys.append(v)
        out.append((np.array(rows), np.array(L, float), np.array(ys, float)))
    return out


def _flat_intercept_loglik(K: np.ndarray, y: np.ndarray, sigma: float) -> float:
    M = K + sigma ** 2 * np.eye(len(y))
    L = np.linalg.cholesky(M)
    one = np.ones(len(y))
    a1 = np.linalg.solve(L, one)
    ay = np.linalg.solve(L, y - y.mean())
    s11 = float(a1 @ a1)
    q = float(ay @ ay) - float(a1 @ ay) ** 2 / s11
    return -0.5 * (2 * float(np.log(np.diag(L)).sum()) + math.log(s11) + q + (len(y) - 1) * SG.LOG2PI)


def precompute_static(tabs: list, M: int = 64, Kt: int = 32, seed: int = 11) -> list:
    """Per static table: proposal shares rho_m ~ Dir(1) and log p(y | rho_m) (scale averaged over S_GRID), fixed
    tau draws for the importance weights (independent of the hyperparameters)."""
    out = []
    for k, (codes, L, y) in enumerate(tabs):
        m = codes.shape[1]
        terms = design_terms(m)
        Ks = np.stack([S.term_kernel(codes, codes, L, t) for t in terms])
        rng = np.random.default_rng([seed, k])
        rho = rng.dirichlet(np.ones(len(terms)), M)
        taus = rng.dirichlet(np.ones(m), Kt)
        ll = np.array([logsumexp([_flat_intercept_loglik(s ** 2 * np.einsum("e,eij->ij", r, Ks), y, SIGMA_REP)
                                  for s in S_GRID]) - math.log(len(S_GRID)) for r in rho])
        d = {t: float(np.prod([L[f] - 1 for f in t])) for t in terms}
        out.append({"terms": terms, "rho": rho, "logrho": np.log(np.maximum(rho, 1e-300)), "taus": taus, "ll": ll,
                    "d": d, "m": m})
    return out


def _ldir(x: np.ndarray, a: np.ndarray) -> float:
    return float(gammaln(a.sum()) - gammaln(a).sum() + ((a - 1) * np.log(np.maximum(x, 1e-300))).sum())


HKEYS = ("a0", "a1", "kh", "kd", "b_pair", "b_rem", "conc")


def heredity_mean_batch(terms: list, taus: np.ndarray, hyp: dict, d: dict) -> np.ndarray:
    """Vectorised SG.heredity_mean over tau draws (K, m) -> (K, E); identical values (test in __main__ smoke)."""
    taus = np.maximum(np.asarray(taus, float), 1e-6)
    m = taus.shape[1]
    cols = []
    for t in terms:
        if len(t) == 1:
            x = taus[:, t[0]]
            cols.append(x / (1.0 + np.exp(-(hyp["a0"] + hyp["a1"] * np.log(x)))))
        elif len(t) == 2:
            cols.append((taus[:, t[0]] * taus[:, t[1]]) ** hyp["kh"] * d.get(t, 1.0) ** hyp["kd"] * math.exp(hyp["b_pair"]))
        else:
            cols.append(np.prod(taus, 1) ** (hyp["kh"] / max(m - 1, 1)) * d.get(t, 1.0) ** hyp["kd"] *
                        math.exp(hyp["b_rem"]))
    v = np.maximum(np.stack(cols, 1), 1e-12)
    return v / v.sum(1, keepdims=True)


def _ldir_batch(logx: np.ndarray, a: np.ndarray) -> np.ndarray:
    """log Dir(x_m; a_k) for x (M, E) given as logs and a (K, E) -> (M, K)."""
    return (gammaln(a.sum(1)) - gammaln(a).sum(1))[None] + logx @ (a - 1).T


def heredity_objective(x, dev: list, stat: list) -> float:
    hyp = dict(zip(HKEYS, x[:-1].tolist() + [float(math.exp(x[-1]))]))
    tot = 0.0
    for rho, tau, terms, dd in dev:
        mu = heredity_mean_batch(terms, tau[None], hyp, dd)
        tot += float(_ldir_batch(np.log(np.maximum(rho, 1e-300))[None], np.maximum(hyp["conc"] * mu, 1e-3))[0, 0])
    for st in stat:
        mu = heredity_mean_batch(st["terms"], st["taus"], hyp, st["d"])
        lp = logsumexp(_ldir_batch(st["logrho"], np.maximum(hyp["conc"] * mu, 1e-3)), 1) - math.log(len(st["taus"]))
        lq = gammaln(len(st["terms"]))
        tot += float(logsumexp(st["ll"] + lp - lq) - math.log(len(st["rho"])))
    x0 = np.array([SG.HEREDITY_DEFAULT[k] for k in HKEYS[:-1]] + [math.log(SG.HEREDITY_DEFAULT["conc"])])
    return -(tot - 0.5 * float(((x - x0) ** 2).sum()))


def fit_heredity(split: dict) -> dict:
    dev = dev_shares()
    stat = precompute_static(static_tables(split, ("train",)))
    x0 = np.array([SG.HEREDITY_DEFAULT[k] for k in HKEYS[:-1]] + [math.log(SG.HEREDITY_DEFAULT["conc"])])
    r = minimize(heredity_objective, x0, args=(dev, stat), method="Nelder-Mead",
                 options={"maxiter": 600, "xatol": 1e-3, "fatol": 1e-3})
    hyp = dict(zip(HKEYS, r.x[:-1].tolist() + [float(math.exp(r.x[-1]))]))
    return {"hyper": hyp, "n_dev_tasks": len(dev), "n_static_tables": len(stat), "objective": float(-r.fun),
            "objective_default": float(-heredity_objective(x0, dev, stat)), "nit": int(r.nit)}


# ================================================================================================ scoring
def posterior_general(K: np.ndarray, n: int, sigma: float):
    """Universal kriging with a flat intercept (arcgp_static.posterior for a general prior covariance K)."""
    r = K.shape[0] - n
    Kcc = K[:n, :n]
    if r == 0:
        return np.zeros((n, 0)), Kcc.copy()
    Am = K[n:, n:] + sigma ** 2 * np.eye(r)
    Kco = K[:n, n:]
    Ai = np.linalg.inv(Am)
    Ai = 0.5 * (Ai + Ai.T)
    Ai1 = Ai.sum(1)
    den = float(Ai1.sum())
    u = 1.0 - Kco @ Ai1
    H = Kco @ Ai + np.outer(u, Ai1) / den
    Sig = Kcc - Kco @ Ai @ Kco.T + np.outer(u, u) / den
    return H, 0.5 * (Sig + Sig.T)


def share_points(m: int, kind: str, hyp: dict | None, seed: int = 0) -> tuple:
    """(points (G, E), log prior weights (G,)) for a design with m factors. kind: 'evidence' (heredity draws),
    'phi' (decision grid, uniform weights here; Gibbs weights applied by the caller), 'hand' (phi = 0)."""
    terms = design_terms(m)
    E = len(terms)
    npair = E - m
    if m <= 1:
        return np.ones((1, 1)), np.zeros(1)
    if kind == "evidence":
        g = SG.share_grid(terms, m, hyp, n=N_SHARE, seed=1000 + m)
        return g, np.full(len(g), -math.log(len(g)))
    pts = []
    for phi in (PHI if kind == "phi" else (0.0,)):
        v = np.r_[np.full(m, (1 - phi) / m), np.full(npair, phi / max(npair, 1))]
        pts.append(v)
    pts = np.array(pts)
    return pts, np.full(len(pts), -math.log(len(pts)))


def question_scores(sq: S.StaticQuestion, cfg: S.StaticConfig, pts: np.ndarray, lw0: np.ndarray, seed: int,
                    point_detail: bool = False) -> dict:
    """Mixture P(best) over (share point, scale) components re-weighted by the measured rows' evidence."""
    n, r = sq.n, sq.r
    m = sq.codes.shape[1]
    terms = design_terms(m) if m else []
    Ks = np.stack([S.term_kernel(sq.codes, sq.codes, sq.L, t) for t in terms]) if terms else \
        np.ones((1,) + (len(sq.codes),) * 2)
    if len(pts[0]) != len(Ks):
        pts = np.ones((1, len(Ks))) / len(Ks)
        lw0 = np.zeros(1)
    w = cfg.feature_weights()
    mean = sum((wk * sq.feats[k] for k, wk in w.items()), np.zeros(len(sq.codes)))
    eps = np.random.default_rng(seed).standard_normal((N_DRAWS, n))
    comps, lws, pb_point = [], [], []
    for g, rho in enumerate(pts):
        Kg = np.einsum("e,eij->ij", rho, Ks)
        lg, pg = [], []
        for s in S_GRID:
            K = s ** 2 * Kg
            ev = _flat_intercept_loglik(K[n:, n:], sq.y, cfg.sigma) if r >= 1 else 0.0
            H, Sig = posterior_general(K, n, cfg.sigma)
            mu = (H @ (sq.y - mean[n:]) if r else 0.0) + mean[:n]
            comps.append((mu, Sig))
            lws.append(lw0[g] - math.log(len(S_GRID)) + ev)
            lg.append(ev)
            pg.append(len(comps) - 1)
        pb_point.append((pg, np.array(lg)))
    lws = np.array(lws)
    wts = np.exp(lws - logsumexp(lws))
    P = np.zeros(n)
    Pc = {}
    for k, (mu, Sig) in enumerate(comps):
        if wts[k] < 1e-6 * wts.max() and not point_detail:
            continue
        Pc[k] = S.p_best(mu[None], Sig, eps)[0]
        P = P + wts[k] * Pc.get(k, 0.0)
    out = {"pbest": P / max(wts[list(Pc)].sum(), 1e-300) if Pc else np.full(n, 1.0 / n), "log_w": lws}
    if point_detail:
        out["point_pbest"], out["point_ev"] = [], []
        for pg, lg in pb_point:
            ww = np.exp(lg - logsumexp(lg))
            out["point_pbest"].append(sum(ww[i] * Pc[k] for i, k in enumerate(pg)))
            out["point_ev"].append(float(logsumexp(lg) - math.log(len(lg))))
    return out


def expected_acc(score: np.ndarray, ans: np.ndarray, rel: np.ndarray) -> tuple:
    T = S.tied_sets(score, 1e-12)[0]
    acc = float((T & ans).sum() / T.sum())
    reg = float(np.mean(1.0 - rel[T]))
    return acc, reg


# ================================================================================================ per backbone
def run_backbone(args):
    """Prepare questions (scripts/arcgp/static.prepare), re-select ARC-GP-static on train + validation, score SEAM-GP
    priors; returns records (no question text)."""
    model, subset, split, crossed, hyp = args
    warnings.simplefilter("ignore", RuntimeWarning)
    import static as AS                                     # scripts/arcgp/static.py
    from chemharness import rxnopt
    t0 = time.time()
    items = {it.id: it for it in rxnopt.load(("single_ref", "all_ref"))}
    Q = AS.prepare(model, subset)
    for q in Q:
        it = items[q["rec"]["id"]]
        q["rec"]["split"] = split[q["rec"]["paper"]]
        q["rec"]["crossed"] = bool(it.table_id in crossed)
        q["rel"] = np.asarray(it.rel, float)
    dev = [q for q in Q if q["rec"]["split"] in ("train", "val")]
    G = [{k: v.astype(np.float32) for k, v in AS.grid_eval(q, AS.N_DEV_DRAWS).items()} for q in dev]   # memory
    sel = {}
    for var in VARIANTS:
        cfg, acc, nt = AS.select(G, "pbest", AS.VARIANTS[var])
        sel[var] = cfg
    recs = []
    for q in Q:
        rec = {k: v for k, v in q["rec"].items() if k != "_j"}
        rec["model"] = model
        rel, ans = q["rel"], q["ans"]
        j = q["rec"]["_j"]
        rec["regret_DSD"] = float(1 - rel[j["dsd"]])
        for var, cfg in sel.items():
            sq = q["qs"][cfg.scope]
            sc = S.ARCGPStatic(cfg).scores(sq, seed=q["seed"])
            a, rg = expected_acc(sc["pbest"], ans, rel)
            rec[f"acc_arc:{var}"], rec[f"regret_arc:{var}"] = a, rg
            rec[f"logscore_arc:{var}"] = float(np.log(max(sc["pbest"][ans].sum(), 1e-12)))
            m = sq.codes.shape[1]
            for kind in ("evidence", "phi", "hand"):
                pts, lw0 = share_points(m, kind, hyp)
                out = question_scores(sq, cfg, pts, lw0, q["seed"], point_detail=(kind == "phi"))
                a, rg = expected_acc(out["pbest"], ans, rel)
                rec[f"acc_seam_{kind}:{var}"], rec[f"regret_seam_{kind}:{var}"] = a, rg
                rec[f"logscore_seam_{kind}:{var}"] = float(np.log(max(out["pbest"][ans].sum(), 1e-12)))
                if kind == "phi":
                    full = len(pts) == len(PHI)
                    rec[f"phi_acc:{var}"] = [expected_acc(p, ans, rel)[0] for p in out["point_pbest"]] \
                        if full else [a] * len(PHI)
                    rec[f"phi_pb:{var}"] = [np.asarray(p).tolist() for p in out["point_pbest"]] if full else None
                    rec[f"phi_ev:{var}"] = out["point_ev"] if full else None
            rec[f"m:{var}"] = sq.codes.shape[1]
        rec["_ans"], rec["_rel"] = ans.tolist(), rel.tolist()
        recs.append(rec)
    sel_out = {v: {f: getattr(c, f) for f in ("scope", "centre", "s", "sigma", "gate", "alpha", "alpha_refs", "beta")}
               for v, c in sel.items()}
    print(f"[{model} {subset}] {len(recs)} questions {time.time() - t0:.0f}s", flush=True)
    return model, subset, recs, sel_out


# ================================================================================================ decision prior
def decision_prior_acc(rec: dict, var: str, wphi: np.ndarray) -> float:
    """Expected accuracy of the decision-trained prior on one question: the mixture over the phi points with prior
    weights wphi re-weighted by the question's evidence; argmax of the mixture P(best)."""
    pb = rec[f"phi_pb:{var}"]
    if pb is None:
        return float(rec[f"phi_acc:{var}"][0])
    lp = np.log(np.maximum(wphi, 1e-300)) + np.array(rec[f"phi_ev:{var}"])
    post = np.exp(lp - logsumexp(lp))
    P = post @ np.array(pb)
    return expected_acc(P, np.array(rec["_ans"], bool), np.array(rec["_rel"]))[0]


def gibbs_phi(train: list, var: str, c: float) -> np.ndarray:
    loss = np.array([np.mean([1 - r[f"phi_acc:{var}"][g] for r in train]) for g in range(len(PHI))])
    eta = c * A.eta_rule(len(PHI), len(train))
    lw = -eta * len(train) * loss
    return np.exp(lw - logsumexp(lw))


# ================================================================================================ report
def signflip_p(d: np.ndarray, rng, nb: int = 20000) -> float:
    """One-sided paired sign-flip test of mean(d) > 0 (McNemar's exact test when d in {-1, 0, 1})."""
    d = np.asarray(d, float)
    if not np.any(d):
        return 1.0
    obs = d.mean()
    s = rng.choice([-1.0, 1.0], (nb, len(d)))
    return float(((s * d[None]).mean(1) >= obs - 1e-12).mean())


def paper_boot(recs: list, a: str, b: str, rng, nb: int = 2000) -> list:
    by = defaultdict(list)
    for r in recs:
        by[r["paper"]].append(r[a] - r[b])
    keys = sorted(by)
    vals = []
    for _ in range(nb):
        pick = rng.integers(0, len(keys), len(keys))
        vals.append(np.mean([x for i in pick for x in by[keys[i]]]))
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def summarise(recs: list, var: str, rng) -> dict:
    arms = {"model_free (hand rule)": "acc_model_free", "DSD": "acc_DSD", f"ARC-GP-static": f"acc_arc:{var}",
            "SEAM evidence prior": f"acc_seam_evidence:{var}", "SEAM decision prior": f"acc_seam_decision:{var}",
            "SEAM chosen": f"acc_seam_chosen:{var}", "SEAM hand corner": f"acc_seam_hand:{var}"}
    out = {"n": len(recs), "papers": len({r["paper"] for r in recs}), "acc": {}, "diff": {}}
    for lab, k in arms.items():
        out["acc"][lab] = float(np.mean([r[k] for r in recs])) if recs else float("nan")
    for k in ("regret_DSD", f"regret_arc:{var}", f"regret_seam_evidence:{var}"):
        out[k] = float(np.mean([r[k] for r in recs])) if recs else float("nan")
    for k in (f"logscore_arc:{var}", f"logscore_seam_evidence:{var}"):
        out[k] = float(np.mean([r[k] for r in recs])) if recs else float("nan")
    for b in ("acc_model_free", "acc_DSD", f"acc_arc:{var}", f"acc_seam_evidence:{var}"):
        a = f"acc_seam_chosen:{var}"
        if recs:
            d = np.array([r[a] - r[b] for r in recs])
            out["diff"][f"SEAM chosen - {b}"] = {"mean": float(d.mean()), "ci": paper_boot(recs, a, b, rng),
                                                 "p_one_sided": signflip_p(d, rng)}
    if recs:
        d = np.array([r[f"acc_seam_decision:{var}"] - r[f"acc_seam_evidence:{var}"] for r in recs])
        out["diff"]["decision - evidence prior"] = {"mean": float(d.mean()),
                                                    "ci": paper_boot(recs, f"acc_seam_decision:{var}",
                                                                     f"acc_seam_evidence:{var}", rng)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("--models", nargs="+", default=None)
    a = ap.parse_args()
    import static as AS
    t0 = time.time()
    RECS.mkdir(parents=True, exist_ok=True)
    (RECS / ".gitignore").write_text("*\n")
    split = split_of()
    crossed = crossed_tables()
    her = fit_heredity(split)
    print(f"heredity fit {time.time() - t0:.0f}s: {her}", flush=True)
    CM.log_config({"script": "static.py", "event": "heredity fit (train papers)", **her})
    models = a.models or list(AS.BACKBONES)
    tasks = [(m, s, split, crossed, her["hyper"]) for m in models for s in AS.SUBSETS]
    tasks.sort(key=lambda t: t[1] != "all_ref")
    with Pool(min(a.workers, 8, len(tasks))) as pool:
        res = pool.map(run_backbone, tasks, chunksize=1)
    rng = np.random.default_rng(7)
    results, choice, sels = defaultdict(dict), {}, defaultdict(dict)
    for model, subset, recs, sel in res:
        sels[model][subset] = sel
        for var in VARIANTS:
            train = [r for r in recs if r["split"] == "train"]
            val = [r for r in recs if r["split"] == "val"]
            # decision prior: Gibbs weights on train for each eta constant; choose prior and constant on validation
            opts = {}
            for c in ETA_C:
                w = gibbs_phi(train, var, c)
                opts[("decision", c)] = (w, float(np.mean([decision_prior_acc(r, var, w) for r in val])))
            opts[("evidence", None)] = (None, float(np.mean([r[f"acc_seam_evidence:{var}"] for r in val])))
            best_c = max(ETA_C, key=lambda c: (opts[("decision", c)][1], -abs(c - 1)))
            wdec = opts[("decision", best_c)][0]
            pick = "decision" if opts[("decision", best_c)][1] > opts[("evidence", None)][1] else "evidence"
            choice[(model, subset, var)] = {"eta_c": best_c, "w_phi": wdec.tolist(), "chosen": pick,
                                            "val_acc": {"decision": opts[("decision", best_c)][1],
                                                        "evidence": opts[("evidence", None)][1]}}
            for r in recs:
                r[f"acc_seam_decision:{var}"] = decision_prior_acc(r, var, wdec)
                r[f"acc_seam_chosen:{var}"] = r[f"acc_seam_{pick}:{var}"]
        for r in recs:
            for k in [k for k in r if k.startswith("phi_") or k in ("_ans", "_rel")]:
                r.pop(k)
        with open(RECS / f"records__{model}__{subset}.jsonl", "w") as f:
            for r in recs:
                f.write(json.dumps(r) + "\n")
        for var in VARIANTS:
            tst = [r for r in recs if r["split"] == "test"]
            results[model][f"{subset}|{var}"] = {
                "test": summarise(tst, var, rng), "test_crossed": summarise([r for r in tst if r["crossed"]], var, rng),
                "test_ofat": summarise([r for r in tst if not r["crossed"]], var, rng),
                "val": summarise([r for r in recs if r["split"] == "val"], var, rng)}
    # G6 on the primary (LLM-free model, deepseek-flash question set), both subsets pooled, crossed test questions
    pm, pv = PRIMARY
    allrecs = []
    for s in AS.SUBSETS:
        allrecs += [json.loads(line) for line in (RECS / f"records__{pm}__{s}.jsonl").read_text().splitlines()]
    tc = [r for r in allrecs if r["split"] == "test" and r["crossed"]]
    d = np.array([r[f"acc_seam_chosen:{pv}"] - r["acc_model_free"] for r in tc])
    dd = np.array([r[f"acc_seam_decision:{pv}"] - r[f"acc_seam_evidence:{pv}"] for r in tc])
    p = signflip_p(d, rng)
    gate = {"comparison": "SEAM-GP (C = 0, no LLM, chosen prior) - hand rule, crossed test questions (both subsets)",
            "n": len(tc), "delta_points": float(100 * d.mean()), "p_one_sided": p,
            "decision_minus_evidence_points": float(100 * dd.mean()),
            "pass": bool(100 * d.mean() >= 3.0 and p < 0.05 and dd.mean() >= 0)}
    out = {"split": {"fracs": FRACS, "order": "publication date"}, "heredity": her,
           "choice": {f"{k[0]}|{k[1]}|{k[2]}": v for k, v in choice.items()}, "selected_arc": sels,
           "results": results, "gate": gate, "sec": round(time.time() - t0, 1)}
    OUT_JSON.write_text(json.dumps(out, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    write_md(out)
    CM.log_config({"script": "static.py", "event": "done", "gate": gate, "choice": out["choice"]})
    print(OUT_MD.read_text()[:4000])


def write_md(out: dict):
    L = ["# SEAM-GP with zero sources on the static benchmark (paper-level 60 / 20 / 20 split)", "",
         "Generated by `scripts/seamgp/static.py` (method in its docstring). Train / validation / test = earliest 60 % / "
         "next 20 % / last 20 % of papers by publication date. Expected top-1 accuracy in % (ties shared); differences "
         "in points with paper-clustered bootstrap 95 % CIs (2,000) and one-sided paired sign-flip p (McNemar-type). "
         "SEAM-GP and ARC-GP-static share the prior mean and noise selected by ARC-GP-static's own grid on train + "
         "validation; they differ only in the covariance prior. Cached LLM outputs only; per-question records in "
         "`runs/seam_static/` (git-ignored).", "",
         f"Heredity prior (evidence, train papers): {json.dumps({k: round(v, 3) for k, v in out['heredity']['hyper'].items()})}; "
         f"log-likelihood {out['heredity']['objective']:.1f} vs {out['heredity']['objective_default']:.1f} at the "
         f"starting values; {out['heredity']['n_dev_tasks']} development tasks, {out['heredity']['n_static_tables']} "
         "training-paper source tables with >= 2 varying factors.", ""]
    for split in ("test", "test_crossed", "test_ofat"):
        L += [f"## {split.replace('_', ', ')}", "",
              "| backbone | subset / variant | n | hand rule | DSD | ARC-GP-static | SEAM evidence | SEAM decision | SEAM chosen | "
              "chosen − hand [CI] (p) | chosen − ARC-GP-static [CI] |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for model, rr in out["results"].items():
            for key, r in rr.items():
                x = r[split]
                if not x["n"]:
                    continue
                acc = x["acc"]
                var = key.split("|")[1]
                dh = x["diff"]["SEAM chosen - acc_model_free"]
                da = x["diff"][f"SEAM chosen - acc_arc:{var}"]
                L.append(f"| {model} | {key} | {x['n']} | {100 * acc['model_free (hand rule)']:.1f} | "
                         f"{100 * acc['DSD']:.1f} | {100 * acc['ARC-GP-static']:.1f} | "
                         f"{100 * acc['SEAM evidence prior']:.1f} | {100 * acc['SEAM decision prior']:.1f} | "
                         f"{100 * acc['SEAM chosen']:.1f} | {100 * dh['mean']:+.1f} [{100 * dh['ci'][0]:+.1f}, "
                         f"{100 * dh['ci'][1]:+.1f}] ({dh['p_one_sided']:.3f}) | {100 * da['mean']:+.1f} "
                         f"[{100 * da['ci'][0]:+.1f}, {100 * da['ci'][1]:+.1f}] |")
        L.append("")
    L += ["## Validation choice (decision vs evidence prior, eta constant)", ""]
    for k, v in out["choice"].items():
        L.append(f"- {k}: chosen {v['chosen']} (validation acc decision {100 * v['val_acc']['decision']:.1f}, evidence "
                 f"{100 * v['val_acc']['evidence']:.1f}); eta constant {v['eta_c']}; phi weights "
                 f"{[round(x, 3) for x in v['w_phi']]}")
    L += ["", "## G6", "", json.dumps(out["gate"])]
    OUT_MD.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()

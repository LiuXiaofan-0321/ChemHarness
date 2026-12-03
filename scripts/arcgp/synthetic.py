"""Synthetic planted-structure study for ARC-GP (SYNTHESIS §2 Theorem 1 / Corollary 1, §4.5; DIAGNOSIS_v2 §6.3).

The frozen model (chemharness/arcgp.py, presets 'v2' and 'v3') is used unchanged. Everything below is a generator, an
evaluation harness, or an ablation assembled from the model's public objects (StructurePlan, term fits).

Generator (one world = C source tasks + 1 target task on an L x L factorial grid, factors f0, f1; terms f0, f1, f0 x f1)
  contexts   attributes a, b ~ U{0, 1, 2} independently per task (crossed in expectation); fingerprint phi ~ N(0, I_3),
             similarity s = exp(-|phi - phi'|^2 / 6). Dictionary = ARC-GP's {0, a:a, a:b, s, I}.
  per term   columns of B_e ~ N(0, s_e^2 K*_e) over all C + 1 tasks, K*_e = sum_b pi*_b G_b with a planted support
             (SUPPORTS; pi* on ARC's simplex grid), s_e^2 = share_e N / d_e (per-cell variance shares 0.4 / 0.3 / 0.3);
             latent f_c = sum_e Phi_e B_e[c].
  response   y_c = mu_c + beta_c (f_c + noise * eps), mu_c ~ U(8, 12), beta_c = 2 exp(0.25 z); clipped at 0. The metric is
             the harness's: steps to the first relative response y / max y >= 0.95 (budget + 1 if never).
  worlds     planted (f0, f1, f0 x f1) supports, chosen so that the two main effects never share a support:
               single       route:a    route:b   private
               additive     route:a+b  route:b   private
               similarity   sim        route:a   private
               private      private    route:b   private
               interaction  route:a    route:b   pool       (interaction transfer)
             The 'focus' term (f0; f0 x f1 for 'interaction') is the one whose planted support varies.
  bulk / tail worlds (part d): L = 16, mains f0 = {0 .5, a .3, I .2}, f1 = {0 .5, b .3, I .2}, interaction share 0.5,
             regime
               I0 private      interaction task-specific
               I1 shared       interaction {0 .8, I .2} (fully shared)
               I2 bulk-shared / tail-private: I1 plus a task-specific spike (+2 sd at the task's own best main-effect
                  cell): the evidence says transfer, but transferred interactions move the top
               I3 bulk-private / tail-shared: I0 plus a shared spike (+2 sd at one cell x*, the same for every task,
                  drawn among ranks 2-4 of the universal main-effect component): the evidence says private, but the
                  transferred interaction points at the optimum
             (spike parameters fixed by a zero-shot calibration, see GATE)

Parts
  a  stage1   Stage-1 evidence posterior (preset('v2', gate='none'), the object of Theorem 1) on the planted support of
              every term: P(MAP != truth), mean log posterior mass off the truth, and the KL margin Delta_min (min over
              wrong supports of the best-node profiled KL minus the true support's best-node KL, Theorem 1(ii)) computed
              from the planted covariance. Grid: 5 worlds x C {3, 6, 12, 24, 48} x L {2, 4, 8, 16} x noise {0.1, 0.5, 1.0}
              x 200 replicates.
  b  (same jobs) zero-shot prediction loss 1 - cos^2(term projection of the zero-shot mean, target's true term) per
              main term for: ARC (per-term evidence BMA weights), shared (tied: ONE support and simplex node for every
              term, i.e. the context-ICM / Krause-Ong family of Corollary 1, fitted by the same closed-form evidence
              summed over terms), uniform pooling (RGPE's and the ICM's zero-shot), and the oracle (true per-term BLUP
              weights). Excess = loss - oracle loss.
  c  campaign steps to 95 % for v3, v2, oracle-structure corner (each h_e fixed to the planted support; weights still
              inferred), shared (tied plan, same Stage 2), contextual GP (contextual_gp.py), RGPE and MTGP
              (transfer_bo.py, unchanged). Full grid: 5 worlds x C {3, 6, 12, 24} x L {2, 4, 8, 16} x noise {0.1, 0.5}
              x 50 replicates (one target per world, tie-break seed 0); budgets 3 / 8 / 12 / 20 for N = 4 / 16 / 64 /
              256.
  d  gates    regimes I0-I3, L = 16 (budget 20), C {6, 12}, noise 0.1, 100 replicates: v3, v2 (CSL gate), v2-amls (AMLS gate),
              v2 without gate (evidence BMA), v2-main (interaction private) and forced transfer (interaction posterior
              restricted to its non-private supports). Diagnostics per world: evidence posterior of the interaction term,
              the gate weights, v3's P(transfer).

Usage: .venv/bin/python -I scripts/arcgp/synthetic.py stage1|campaign|gates --workers 8 [--reps N]
       .venv/bin/python -I scripts/arcgp/synthetic.py report
Writes runs/results/arcgp/synthetic.json, synthetic.md, synthetic_main.png (raw rows: synthetic_raw_<part>.json.gz).
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import copy
import gzip
import itertools
import json
import multiprocessing as mp
import sys
import time
import warnings
from pathlib import Path

import numpy as np
from scipy.special import logsumexp

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "mech_role"))
sys.path.insert(0, str(ROOT / "scripts" / "arcgp"))
import contextual_gp as KO  # noqa: E402

from chemharness import arcgp as A  # noqa: E402

OUT = ROOT / "runs" / "results" / "arcgp"
OUT_JSON, OUT_MD, OUT_PNG = OUT / "synthetic.json", OUT / "synthetic.md", OUT / "synthetic_main.png"

SUPPORTS = {
    "private": {"I": 1.0},
    "pool": {"0": 0.6, "I": 0.4},
    "route:a": {"0": 0.2, "a:a": 0.6, "I": 0.2},
    "route:b": {"0": 0.2, "a:b": 0.6, "I": 0.2},
    "route:a+b": {"0": 0.1, "a:a": 0.4, "a:b": 0.3, "I": 0.2},
    "sim": {"0": 0.1, "s": 0.7, "I": 0.2},
    # part d
    "mix:a": {"0": 0.5, "a:a": 0.3, "I": 0.2},
    "mix:b": {"0": 0.5, "a:b": 0.3, "I": 0.2},
    "shared": {"0": 0.8, "I": 0.2},
}
LATTICE_NAME = {"mix:a": "route:a", "mix:b": "route:b", "shared": "pool"}
WORLDS = {"single": ("route:a", "route:b", "private"), "additive": ("route:a+b", "route:b", "private"),
          "similarity": ("sim", "route:a", "private"), "private": ("private", "route:b", "private"),
          "interaction": ("route:a", "route:b", "pool")}
FOCUS = {"single": "f0", "additive": "f0", "similarity": "f0", "private": "f0", "interaction": "f0 x f1"}
TERMS = ("f0", "f1", "f0 x f1")
SHARE = {"f0": 0.4, "f1": 0.3, "f0 x f1": 0.3}
REGIMES = ("I0", "I1", "I2", "I3")
# part d generator (fixed by a calibration on 24 worlds per setting using zero-shot diagnostics only -- evidence P(private)
# of the interaction, whether the spike cell is near-optimal, zero-shot walk of forced transfer vs main-only -- so that
# the planted bulk / tail disagreement is realised; no campaign result was used): spike height, interaction share and
# the rank window of the spike cell (I2: the task's own top main-effect cell; I3: ranks 2-4 of the universal component)
GATE = {"delta": 2.0, "share": 0.5, "ranks": {"I2": (0, 1), "I3": (1, 4)}}
G_L = 16
BUDGET = {4: 3, 16: 8, 64: 12, 256: 20}

S1_C, S1_L, S1_NOISE = (3, 6, 12, 24, 48), (2, 4, 8, 16), (0.1, 0.5, 1.0)
C_GRID, L_GRID = (3, 6, 12, 24), (2, 4, 8, 16)
C_NOISE = (0.1, 0.5)
G_C = (6, 12)

_BASIS: dict = {}


def basis_for(L: int) -> A.AnovaBasis:
    if L not in _BASIS:
        B = A.AnovaBasis((L, L), ["f0", "f1"])
        B._phi = {t.name: B.phi(t) for t in B.terms}
        _BASIS[L] = B
    return _BASIS[L]


def _psd_sqrt(K: np.ndarray) -> np.ndarray:
    lam, U = np.linalg.eigh(0.5 * (K + K.T))
    return U * np.sqrt(np.maximum(lam, 0.0))


# ================================================================================================ generator
def make_world(kind: str, C: int, L: int, noise: float, seed: int, regime: str | None = None) -> dict:
    """One planted world; task C (the last) is the target. kind in WORLDS, or 'gate' with regime in REGIMES."""
    rng = np.random.default_rng(seed)
    n = C + 1
    B = basis_for(L)
    N = B.N
    a, b = rng.integers(0, 3, n), rng.integers(0, 3, n)
    phi = rng.normal(size=(n, 3))
    S = np.exp(-((phi[:, None] - phi[None]) ** 2).sum(-1) / 6.0)
    G = {"0": np.ones((n, n)), "a:a": A.attribute_kernel(a), "a:b": A.attribute_kernel(b), "s": S, "I": np.eye(n)}
    if kind == "gate":
        plant = {"f0": "mix:a", "f1": "mix:b", "f0 x f1": "shared" if regime in ("I1", "I2") else "private"}
    else:
        plant = dict(zip(TERMS, WORLDS[kind]))
    F = np.zeros((n, N))
    U = np.zeros(N)                                         # universal (shared by every task) main-effect component
    K = {}
    for t in B.terms:
        pi = SUPPORTS[plant[t.name]]
        share = GATE["share"] if (kind == "gate" and t.kind != "main") else SHARE[t.name]
        s2 = share * N / t.d
        Bc = np.zeros((n, t.d))
        for k_, p in pi.items():                            # sum of independent components, cov = sum_b pi_b G_b
            Z = rng.standard_normal((n, t.d))
            comp = np.sqrt(s2 * p) * (_psd_sqrt(G[k_]) @ Z)
            Bc += comp
            if k_ == "0" and t.kind == "main":
                U += comp[0] @ B._phi[t.name].T
        F += Bc @ B._phi[t.name].T
        K[t.name] = sum(p * G[k_] for k_, p in pi.items())
    spike = None
    if kind == "gate" and regime in ("I2", "I3"):
        if regime == "I3":
            x = int(rng.choice(np.argsort(-U)[slice(*GATE["ranks"]["I3"])]))
            F[:, x] += GATE["delta"]
            spike = [x] * n
        else:
            main_sum = sum(B.project(F, t) for t in B.terms if t.kind == "main")
            spike = [int(rng.choice(np.argsort(-main_sum[c])[slice(*GATE["ranks"]["I2"])])) for c in range(n)]
            F[np.arange(n), spike] += GATE["delta"]
    mu = rng.uniform(8, 12, n)
    beta = 2.0 * np.exp(0.25 * rng.standard_normal(n))
    Y = np.clip(mu[:, None] + beta[:, None] * (F + noise * rng.standard_normal((n, N))), 0.0, None)
    names = ["0", "a:a", "a:b", "s", "I"]
    D = A.Dictionary(names, np.stack([G[k_] for k_ in names]), {})
    return {"kind": kind, "regime": regime, "C": C, "L": L, "noise": noise, "seed": seed, "basis": B, "F": F, "Y": Y,
            "D": D, "plant": plant, "K": K, "spike": spike,
            "r": {t.name: noise ** 2 / (SHARE[t.name] * N / t.d) for t in B.terms}}


def truth_name(plant_name: str) -> str:
    return LATTICE_NAME.get(plant_name, plant_name)


# ================================================================================================ ablation plans
class _H:
    def __init__(self, name):
        self.name = name


def _index(hyps, name) -> tuple:
    """Index of a support in a fitted hypothesis list; (index, present). Absent supports (a kernel not identifiable on
    the sources) map to the largest identifiable sub-support (arcgp._align), else pool."""
    names = [h.name for h in hyps]
    if name in names:
        return names.index(name), True
    return int(A._align([_H(name)], names)[0]), False


def oracle_plan(arc: A.ARCGP, truth: dict) -> A.StructurePlan:
    """Oracle-structure corner: every term's support fixed to the planted one (weights / variances still the Stage-1
    evidence averages over the simplex); the cold-start structure keeps eps0 (added by TargetModel)."""
    names, ws, vs, priv, row = [], [], [], [], []
    for f in arc.fits:
        i, _ = _index(f.hyps, truth[f.term.name])
        ip = next(j for j, h in enumerate(f.hyps) if h.private)
        opts = [i] if i == ip else [i, ip]
        names.append([f.hyps[j].name for j in opts])
        ws.append(f.w_bar[opts])
        vs.append(f.v_bar[opts])
        priv.append(len(opts) - 1)
        row.append(0)
    return A.StructurePlan(names, ws, vs, priv, np.array([row], int), np.array([0.0]))


def tied_fit(arc: A.ARCGP) -> dict:
    """Shared-coregionalisation ablation (Corollary 1; 'context-ICM', SYNTHESIS §4.4a): one support h and one simplex
    node pi for EVERY term, per-term scale integrated (Jeffreys) as in term_fit; evidence = sum of the per-term
    evidences at each common node, averaged over the simplex; size prior over the main-term lattice."""
    cfg, Dt, C = arc.cfg, arc.dictionary, arc.C
    main = next(f.term for f in arc.fits if f.term.kind == "main")
    H = A.support_lattice(main, Dt, cfg.step, cfg.pi_min, cfg.use_sim, cfg.max_support)
    lp = A.lattice_log_prior(H, None, 0.0, cfg.prior)
    G_SS, G_St = Dt.G[:, :C, :C], Dt.G[:, :C, C]
    Ws = [PY @ PY.T for PY in arc.PY]
    ds = [f.term.d for f in arc.fits]
    E = len(Ws)
    log_ev, wb, vb = [], [], []
    for h in H:
        T, k = A._hyp_nodes(h, Dt.names, G_SS, G_St)
        logdet = np.linalg.slogdet(T)[1]
        w = np.linalg.solve(T, k[:, :, None])[:, :, 0]
        kw = np.einsum("nc,nc->n", k, w)
        ell = np.zeros(len(T))
        s2s = []
        for W, d in zip(Ws, ds):
            Q = np.maximum(np.trace(np.linalg.solve(T, np.broadcast_to(W, T.shape)), axis1=1, axis2=2), 1e-300)
            ell += -(d / 2) * logdet - (C * d / 2) * np.log(Q)
            s2s.append(Q / max(C * d - 2, 1))
        log_ev.append(float(logsumexp(ell) - np.log(len(ell))))
        om = np.exp(ell - logsumexp(ell))
        wbar = om @ w
        wb.append(wbar)
        dw = w - wbar
        vb.append([float(om @ np.maximum(s2s[e] * (1 - kw), 0.0) + om @ (np.einsum("nc,cd,nd->n", dw, Ws[e], dw) / ds[e]))
                   for e in range(E)])
    lpost = lp + np.array(log_ev)
    lpost -= logsumexp(lpost)
    return {"hyps": H, "log_post": lpost, "w": np.array(wb), "v": np.array(vb)}


def tied_plan(arc: A.ARCGP, tf: dict) -> A.StructurePlan:
    H = tf["hyps"]
    E = len(arc.fits)
    ip = next(i for i, h in enumerate(H) if h.private)
    grid = np.array([[i] * E for i in range(len(H))], int)
    return A.StructurePlan([[h.name for h in H]] * E, [tf["w"]] * E, [tf["v"][:, e] for e in range(E)], [ip] * E,
                           grid, tf["log_post"])


def oracle_weights(w: dict, src, t, term: str) -> np.ndarray:
    """True per-term BLUP weights of the target's latent term from the (noisy) sources: (K_SS + r I)^-1 K_St."""
    K, r = w["K"][term], w["r"][term]
    src = list(src)
    return np.linalg.solve(K[np.ix_(src, src)] + r * np.eye(len(src)), K[src, t])


def kl_margins(arc: A.ARCGP, w: dict, src) -> dict:
    """Per term: Delta(h) = min_pi KL_prof(Sigma* || T_pi) - min_pi KL_prof(Sigma* || T_pi*) for every fitted support,
    with Sigma* = K*_e[S, S] + r_e I (the planted per-column covariance shape; profiled KL is scale-free)."""
    out = {}
    D = arc.dictionary
    C = arc.C
    G_SS = D.G[:, :C, :C]
    for f in arc.fits:
        Sig = w["K"][f.term.name][np.ix_(src, src)] + w["r"][f.term.name] * np.eye(C)
        ld_S = np.linalg.slogdet(Sig)[1]
        kl = []
        for h in f.hyps:
            T, _ = A._hyp_nodes(h, D.names, G_SS, None)
            tr = np.trace(np.linalg.solve(T, np.broadcast_to(Sig, T.shape)), axis1=1, axis2=2)
            ld_T = np.linalg.slogdet(T)[1]
            kl.append(float(np.min(0.5 * (C * np.log(tr / C) - (ld_S - ld_T)))))
        kl = np.array(kl)
        it, present = _index(f.hyps, truth_name(w["plant"][f.term.name]))
        dl = kl - kl[it]
        wrong = np.delete(dl, it)
        out[f.term.name] = {"delta_min": float(wrong.min()) if len(wrong) else float("nan"),
                            "kl_true": float(kl[it]), "present": present,
                            "argmin": f.hyps[int(np.argmin(kl))].name}
    return out


# ================================================================================================ part a + b
def stage1_job(args):
    kind, C, L, noise, rep = args
    warnings.simplefilter("ignore")
    seed = [11, list(WORLDS).index(kind), C, L, int(noise * 100), rep]
    w = make_world(kind, C, L, noise, int(np.random.SeedSequence(seed).generate_state(1)[0]))
    B = w["basis"]
    src, t = list(range(C)), C
    Dt = w["D"].restrict(src, t)
    arc = A.ARCGP(B, A.preset("v2", gate="none")).fit(w["Y"][src], Dt)
    km = kl_margins(arc, w, src)
    rec = {"kind": kind, "C": C, "L": L, "noise": noise, "rep": rep, "terms": {}}
    for f in arc.fits:
        tn = f.term.name
        it, present = _index(f.hyps, truth_name(w["plant"][tn]))
        lp = f.log_post
        wrong = np.delete(lp, it)
        rec["terms"][tn] = {"d": f.term.d, "present": present,
                            "p_true": float(np.exp(lp[it])) if present else 0.0,
                            "map_ok": bool(present and int(np.argmax(lp)) == it),
                            "log_wrong": float(logsumexp(wrong)) if present else 0.0,
                            "log_odds_best_wrong": float(lp[it] - wrong.max()) if present else float("-inf"),
                            "delta_min": km[tn]["delta_min"], "kl_argmin_is_true": km[tn]["argmin"] == f.hyps[it].name}
    # part b: zero-shot loss per main term
    tf = tied_fit(arc)
    pt = np.exp(tf["log_post"])
    w_tied = pt @ tf["w"]
    zs = {}
    for e, f in enumerate(arc.fits):
        if f.term.kind != "main":
            continue
        tn = f.term.name
        PY = arc.PY[e]
        truth = B.project(w["F"][t], f.term)
        preds = {"arc": f.post @ f.w_bar, "shared": w_tied, "uniform": np.ones(C) / C,
                 "oracle": oracle_weights(w, src, t, tn)}
        for m, wt in preds.items():
            pr = wt @ PY
            den = float((pr @ pr) * (truth @ truth))
            zs.setdefault(m, {})[tn] = 1.0 - (float((pr @ truth) ** 2 / den) if den > 0 else 0.0)
    rec["zero_shot_loss"] = zs
    rec["tied_map"] = tf["hyps"][int(np.argmax(tf["log_post"]))].name
    return rec


# ================================================================================================ part c
def tbo_sources(codes: np.ndarray, Ysrc: np.ndarray) -> dict:
    import transfer_bo as TB
    out = {}
    for i, y in enumerate(Ysrc):
        gp = TB.HammingGP(codes, y).fit()
        mu, var = gp.predict(codes)
        out[f"s{i}"] = {"mu": mu, "var": var, "ys": gp.y.copy(), "ell": gp.ell}
    return out


class _Target:
    def __init__(self, rel):
        self.rel = rel


def tbo_steps(src: dict, codes: np.ndarray, rel: np.ndarray, budget: int, seed: int = 0) -> dict:
    """RGPE and MTGP (transfer_bo.py, primary settings, unchanged) on a target with all grid cells available."""
    import seq_eval as SE
    import transfer_bo as TB
    TB.SRC_T = src
    TB.K_MTGP, TB.RANK, TB.DILUTION = 5, 1, "v4"
    srcs = list(src)
    tidx = np.arange(len(codes))
    tg = _Target(rel)
    out = {}
    pk, _ = TB.run_rgpe(tg, srcs, tidx, codes, budget, seed, {})
    out["rgpe"] = SE.steps(rel[pk], budget)
    ell = np.median(np.array([src[s]["ell"] for s in srcs]), 0)
    Kx = np.exp(-np.tensordot(1 / ell, TB.hamming(codes, codes), 1))
    lx, Qx = np.linalg.eigh(Kx)
    lx = np.maximum(lx, 0.0)
    YS = np.array([src[s]["ys"] for s in srcs]).T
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
    pk, _ = TB.run_mtgp(tg, srcs, tidx, Qx, lx, YS, central, budget, seed, {})
    out["mtgp"] = SE.steps(rel[pk], budget)
    return out


def arc_steps(tm: A.TargetModel, acq: str, y: np.ndarray, rel: np.ndarray, budget: int, seed: int = 0) -> int:
    import seq_eval as SE
    import transfer_bo as TB
    Na = len(y)
    order = np.random.default_rng(seed).permutation(Na)
    meas = []
    for _ in range(min(budget, Na)):
        meas.append(TB.pick(A.acquire(tm, meas, y[meas], acq), meas, order))
    return SE.steps(rel[meas], budget)


def main_marginal_ok(marg: dict, truth: dict) -> dict:
    out = {}
    for tn in ("f0", "f1"):
        m = marg[tn]
        out[tn] = float(m.get(truth[tn], 0.0))
    return out


def campaign_job(args):
    kind, C, L, noise, rep = args
    warnings.simplefilter("ignore")
    import seq_eval as SE
    t0 = time.time()
    seed = [22, list(WORLDS).index(kind), C, L, int(noise * 100), rep]
    w = make_world(kind, C, L, noise, int(np.random.SeedSequence(seed).generate_state(1)[0]))
    B = w["basis"]
    N = B.N
    budget = BUDGET[N]
    src, t = list(range(C)), C
    Dt = w["D"].restrict(src, t)
    Ysrc, y = w["Y"][src], w["Y"][t]
    rel = y / y.max()
    truth = {tn: truth_name(p) for tn, p in w["plant"].items()}
    avail = np.arange(N)
    rec = {"kind": kind, "C": C, "L": L, "noise": noise, "rep": rep, "steps": {}, "n_near": int((rel >= 0.95).sum())}
    held = A.nested_loso(Ysrc, B, Dt, A.preset("v2")) if C >= 2 else None
    for arm in ("v3", "v2"):
        cfg = A.preset(arm)
        arc = A.ARCGP(B, cfg).fit(Ysrc, Dt, walk_cap=budget + 1, held=held)
        rec["steps"][arm] = arc_steps(arc.target_model(avail), cfg.acquisition, y, rel, budget)
        if arm == "v3":
            rec["v3_mass_true"] = main_marginal_ok(arc.decision["marginals"], truth)
            ip = arc.decision["marginals"]["f0 x f1"]
            rec["v3_p_transfer"] = float(ip.get("transfer", 0.0))
        else:
            rec["v2_post_true"] = {f.term.name: float(f.posterior_dict().get(truth[f.term.name], 0.0)) for f in arc.fits}
    ev = A.ARCGP(B, A.preset("v2", gate="none")).fit(Ysrc, Dt)
    cfg = A.preset("v2")
    ev.plan = oracle_plan(ev, truth)
    rec["steps"]["oracle"] = arc_steps(ev.target_model(avail), cfg.acquisition, y, rel, budget)
    tf = tied_fit(ev)
    ev.plan = tied_plan(ev, tf)
    rec["steps"]["shared"] = arc_steps(ev.target_model(avail), cfg.acquisition, y, rel, budget)
    rec["shared_map"] = tf["hyps"][int(np.argmax(tf["log_post"]))].name
    gp = KO.fit_for_target(B, Ysrc, Dt)
    m, S = gp.zero_shot()
    pk = KO.run_campaign(m, S, gp.s2, y, budget, 0, {})
    rec["steps"]["contextual_gp"] = SE.steps(rel[pk], budget)
    rec["cgp_zero_shot_loss"] = {k: 1.0 - v for k, v in KO.term_cos2(B, m, w["F"][t]).items()}
    rec["cgp_theta"] = gp.hyper()["theta"]
    rec["steps"].update(tbo_steps(tbo_sources(B.codes, Ysrc), B.codes, rel, budget))
    rec["sec"] = round(time.time() - t0, 2)
    return rec


# ================================================================================================ part d
def gate_job(args):
    regime, C, L, noise, rep = args
    warnings.simplefilter("ignore")
    seed = [33, REGIMES.index(regime), C, L, int(noise * 100), rep]
    w = make_world("gate", C, L, noise, int(np.random.SeedSequence(seed).generate_state(1)[0]), regime)
    B = w["basis"]
    N = B.N
    budget = BUDGET[N]
    src, t = list(range(C)), C
    Dt = w["D"].restrict(src, t)
    Ysrc, y = w["Y"][src], w["Y"][t]
    rel = y / y.max()
    avail = np.arange(N)
    rec = {"regime": regime, "C": C, "L": L, "noise": noise, "rep": rep, "steps": {}, "n_near": int((rel >= 0.95).sum())}
    if w["spike"] is not None:
        rec["spike_near"] = bool(rel[w["spike"][t]] >= 0.95)
    held = A.nested_loso(Ysrc, B, Dt, A.preset("v2"))
    ie = [i for i, tt in enumerate(B.terms) if tt.kind != "main"][0]
    for arm, cfg in (("v3", A.preset("v3")), ("v2_csl", A.preset("v2")), ("v2_amls", A.preset("v2-amls")),
                     ("v2_nogate", A.preset("v2", gate="none")), ("v2_main", A.preset("v2-main"))):
        arc = A.ARCGP(B, cfg).fit(Ysrc, Dt, walk_cap=budget + 1, held=held)
        rec["steps"][arm] = arc_steps(arc.target_model(avail), cfg.acquisition, y, rel, budget)
        if arm == "v3":
            rec["v3_p_transfer"] = float(arc.decision["marginals"]["f0 x f1"].get("transfer", 0.0))
        if arm in ("v2_csl", "v2_amls"):
            rec[f"gate_{arm[3:]}"] = float(arc.gate_weights.get("f0 x f1", float("nan")))
        if arm == "v2_nogate":
            f = arc.fits[ie]
            rec["evidence_p_private"] = float(f.posterior_dict()["private"])
            # forced transfer: the interaction posterior restricted to its non-private supports
            fz = copy.copy(arc)
            fz.fits = list(arc.fits)
            g = copy.copy(f)
            pv = np.array([h.private for h in f.hyps])
            p = np.where(pv, 0.0, np.exp(f.log_post))
            p = p / p.sum() if p.sum() > 0 else np.where(pv, 0.0, 1.0) / (~pv).sum()
            with np.errstate(divide="ignore"):
                g.log_post = np.log(p)
            fz.fits[ie] = g
            rec["steps"]["forced_transfer"] = arc_steps(fz.target_model(avail), cfg.acquisition, y, rel, budget)
    return rec


# ================================================================================================ aggregation
def boot_ci(v, rng, nb=4000):
    v = np.asarray(v, float)
    if len(v) == 0:
        return [float("nan")] * 2
    idx = rng.integers(0, len(v), (nb, len(v)))
    m = v[idx].mean(1)
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def wilson(k, n, z=1.96):
    if n == 0:
        return [float("nan")] * 2
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [float(max(0.0, c - h)), float(min(1.0, c + h))]


def summarise_stage1(rows: list) -> dict:
    rng = np.random.default_rng(0)
    out = {"cells": [], "fits": {}, "corollary": {}}
    by = {}
    for r in rows:
        by.setdefault((r["kind"], r["C"], r["L"], r["noise"]), []).append(r)
    for (kind, C, L, noise), rs in sorted(by.items()):
        tn = FOCUS[kind]
        T = [r["terms"][tn] for r in rs]
        k = sum(not x["map_ok"] for x in T)
        lw = np.array([x["log_wrong"] for x in T])
        lo = np.array([x["log_odds_best_wrong"] for x in T])
        lo = lo[np.isfinite(lo)]
        dm = np.array([x["delta_min"] for x in T])
        cell = {"kind": kind, "C": C, "L": L, "noise": noise, "term": tn, "d": T[0]["d"], "n": len(T),
                "p_err": k / len(T), "p_err_ci": wilson(k, len(T)),
                "p_true_mean": float(np.mean([x["p_true"] for x in T])),
                "log_wrong_mean": float(lw.mean()), "log_wrong_ci": boot_ci(lw, rng, 1000),
                "log_odds_mean": float(lo.mean()) if len(lo) else float("nan"),
                "present": float(np.mean([x["present"] for x in T])),
                "delta_min_mean": float(np.nanmean(dm)) if np.isfinite(dm).any() else float("nan"),
                "kl_argmin_true": float(np.mean([x["kl_argmin_is_true"] for x in T]))}
        # zero-shot (part b): mean over the main terms with a transferable planted support (for a planted-private term
        # the oracle predicts 0 and 1 - cos^2 is degenerate; for L = 2, d = 1 and cos^2 = 1 identically)
        pl = dict(zip(TERMS, WORLDS[kind]))
        tt = [tn2 for tn2 in ("f0", "f1") if pl[tn2] != "private"]
        zs = {}
        for m in ("arc", "shared", "uniform", "oracle"):
            v = np.array([np.mean([r["zero_shot_loss"][m][tn2] for tn2 in tt]) for r in rs])
            zs[m] = v
        cell["zs"] = {m: {"mean": float(v.mean()), "ci": boot_ci(v, rng, 1000)} for m, v in zs.items()}
        cell["zs_excess"] = {m: {"mean": float((zs[m] - zs["oracle"]).mean()),
                                 "ci": boot_ci(zs[m] - zs["oracle"], rng, 1000)} for m in ("arc", "shared", "uniform")}
        cell["zs_term"] = {m: {tn2: float(np.mean([r["zero_shot_loss"][m][tn2] - r["zero_shot_loss"]["oracle"][tn2]
                                                   for r in rs])) for tn2 in ("f0", "f1")}
                           for m in ("arc", "shared", "uniform")}
        out["cells"].append(cell)
    # Theorem 1 rate: per (kind, noise), regressions over (C, L) cells
    for kind in WORLDS:
        for noise in S1_NOISE:
            cs = [c for c in out["cells"] if c["kind"] == kind and c["noise"] == noise and c["present"] > 0.99]
            if len(cs) < 4:
                continue
            x = np.array([c["d"] * c["C"] for c in cs], float)
            y = np.array([c["log_wrong_mean"] for c in cs])
            xd = np.array([c["d"] * c["delta_min_mean"] for c in cs])
            yo = np.array([c["log_odds_mean"] for c in cs])
            pe = np.array([c["p_err"] for c in cs])
            ok = (pe > 0) & (pe < 1)
            fit = {"n_cells": len(cs)}
            if len(x) >= 3:
                b1, b0 = np.polyfit(x, y, 1)
                fit["log_wrong_vs_dC"] = {"slope": float(b1), "intercept": float(b0),
                                          "r2": float(np.corrcoef(x, y)[0, 1] ** 2)}
                fin = np.isfinite(xd) & np.isfinite(yo)
                if fin.sum() >= 3:
                    b1, b0 = np.polyfit(xd[fin], yo[fin], 1)
                    fit["log_odds_vs_d_delta"] = {"slope": float(b1), "intercept": float(b0),
                                                  "r2": float(np.corrcoef(xd[fin], yo[fin])[0, 1] ** 2)}
            if ok.sum() >= 3:
                b1, b0 = np.polyfit(x[ok], np.log(pe[ok]), 1)
                fit["log_p_err_vs_dC"] = {"slope": float(b1), "intercept": float(b0),
                                          "r2": float(np.corrcoef(x[ok], np.log(pe[ok]))[0, 1] ** 2),
                                          "n": int(ok.sum())}
            out["fits"][f"{kind}|{noise}"] = fit
    return out


def summarise_campaign(rows: list) -> dict:
    rng = np.random.default_rng(0)
    arms = list(rows[0]["steps"])
    out = {"arms": arms, "cells": [], "pooled": {}}
    by = {}
    for r in rows:
        by.setdefault((r["kind"], r["C"], r["L"], r["noise"]), []).append(r)
    for (kind, C, L, noise), rs in sorted(by.items()):
        cell = {"kind": kind, "C": C, "L": L, "noise": noise, "n": len(rs), "budget": BUDGET[L * L],
                "n_near": float(np.mean([r["n_near"] for r in rs])), "steps": {}, "paired_v3": {}}
        v3 = np.array([r["steps"]["v3"] for r in rs], float)
        for a in arms:
            v = np.array([r["steps"][a] for r in rs], float)
            cell["steps"][a] = {"mean": float(v.mean()), "ci": boot_ci(v, rng)}
            if a != "v3":
                dd = v3 - v
                cell["paired_v3"][a] = {"d": float(dd.mean()), "ci": boot_ci(dd, rng)}
        cell["v3_mass_true"] = {tn: float(np.mean([r["v3_mass_true"][tn] for r in rs])) for tn in ("f0", "f1")}
        cell["v2_post_true"] = {tn: float(np.mean([r["v2_post_true"][tn] for r in rs])) for tn in TERMS}
        cell["v3_p_transfer"] = float(np.mean([r["v3_p_transfer"] for r in rs]))
        cell["cgp_zero_shot_excess_vs_none"] = {tn: float(np.mean([r["cgp_zero_shot_loss"][tn] for r in rs]))
                                                for tn in ("f0", "f1")}
        out["cells"].append(cell)
    # pooled over worlds per (C, L, noise) and per kind
    for key, sel in (("by_C_L", lambda r: True),):
        g = {}
        for r in rows:
            if sel(r):
                g.setdefault((r["C"], r["L"]), []).append(r)
        res = {}
        for (C, L), rs in sorted(g.items()):
            v3 = np.array([r["steps"]["v3"] for r in rs], float)
            res[f"C{C}_L{L}"] = {a: {"mean": float(np.mean([r["steps"][a] for r in rs])),
                                     "ci": boot_ci([r["steps"][a] for r in rs], rng),
                                     "d_v3": float(np.mean(v3 - np.array([r["steps"][a] for r in rs], float))),
                                     "d_v3_ci": boot_ci(v3 - np.array([r["steps"][a] for r in rs], float), rng)}
                                 for a in arms}
            res[f"C{C}_L{L}"]["n"] = len(rs)
        out["pooled"][key] = res
    return out


def summarise_gates(rows: list) -> dict:
    rng = np.random.default_rng(0)
    arms = list(rows[0]["steps"])
    out = {"arms": arms, "cells": [], "criteria": {}}
    by = {}
    for r in rows:
        by.setdefault((r["regime"], r["C"]), []).append(r)
    for (reg, C), rs in sorted(by.items()):
        cell = {"regime": reg, "C": C, "n": len(rs), "steps": {}, "paired": {},
                "evidence_p_private": float(np.mean([r["evidence_p_private"] for r in rs])),
                "gate_csl": float(np.nanmean([r["gate_csl"] for r in rs])),
                "gate_amls": float(np.nanmean([r["gate_amls"] for r in rs])),
                "v3_p_transfer": float(np.mean([r["v3_p_transfer"] for r in rs])),
                "n_near": float(np.mean([r["n_near"] for r in rs]))}
        if "spike_near" in rs[0]:
            cell["spike_near"] = float(np.mean([r["spike_near"] for r in rs]))
        S = {a: np.array([r["steps"][a] for r in rs], float) for a in arms}
        for a in arms:
            cell["steps"][a] = {"mean": float(S[a].mean()), "ci": boot_ci(S[a], rng)}
        for a, b in (("v3", "v2_csl"), ("v3", "v2_amls"), ("v3", "v2_nogate"), ("v2_csl", "v2_nogate"),
                     ("v2_amls", "v2_nogate"), ("v2_csl", "v2_amls"), ("forced_transfer", "v2_main"),
                     ("v3", "forced_transfer"), ("v3", "v2_main")):
            dd = S[a] - S[b]
            cell["paired"][f"{a} - {b}"] = {"d": float(dd.mean()), "ci": boot_ci(dd, rng)}
        out["cells"].append(cell)
    # DIAGNOSIS_v2 §6.3 (ii) pre-stated criteria for the gate: v2 - v2(no C3) <= 0 on bulk-shared/tail-private (I2),
    # <= +0.3 on fully-shared (I1); reported per gate and per C. Extra (brief): on I3 the gate should not block.
    for gate in ("v2_csl", "v2_amls"):
        crit = {}
        for c in out["cells"]:
            p = c["paired"][f"{gate} - v2_nogate"]
            if c["regime"] == "I2":
                crit[f"I2 C={c['C']}: d <= 0"] = {"d": p["d"], "ci": p["ci"], "pass": bool(p["d"] <= 0)}
            if c["regime"] == "I1":
                crit[f"I1 C={c['C']}: d <= +0.3"] = {"d": p["d"], "ci": p["ci"], "pass": bool(p["d"] <= 0.3)}
        out["criteria"][gate] = crit
    return out


# ================================================================================================ report
def _f(e, k=2):
    return f"{e['mean']:.{k}f} [{e['ci'][0]:.{k}f}, {e['ci'][1]:.{k}f}]"


def _d(e, k=2):
    return f"{e['d']:+.{k}f} [{e['ci'][0]:+.{k}f}, {e['ci'][1]:+.{k}f}]"


def write_md(res: dict):
    L = ["# Synthetic planted-structure study (ARC-GP v2 / v3, frozen)", "",
         "Generated by `scripts/arcgp/synthetic.py` (generator and protocol in its docstring). The model code "
         "(`chemharness/arcgp.py`) is unchanged; the oracle, shared (tied) and forced-transfer arms are assembled "
         "from its public objects. Steps: lower is better; 95% CIs by bootstrap over replicate worlds (4000); "
         "proportions with Wilson intervals.", ""]
    if "stage1" in res:
        s = res["stage1"]
        L += ["## (a) Theorem 1: concentration of the Stage-1 structure posterior on the planted support", "",
              "Focus term = f0 (f0 x f1 for the interaction world); d = its contrast dimension. P(err) = P(MAP support "
              "!= planted support); log-wrong = mean log posterior mass off the planted support; Delta_min = mean "
              "smallest KL margin (nats per contrast column) of a wrong support (Theorem 1(ii)).", ""]
        for kind in WORLDS:
            L += [f"### {kind} (planted {WORLDS[kind]}; focus {FOCUS[kind]})", "",
                  "| noise | C \\ L | " + " | ".join(f"L={l}" for l in S1_L) + " |", "|---|---|" + "---|" * len(S1_L)]
            for noise in S1_NOISE:
                for C in S1_C:
                    cells = {c["L"]: c for c in s["cells"] if c["kind"] == kind and c["noise"] == noise and c["C"] == C}
                    if not cells:
                        continue
                    L.append(f"| {noise} | C={C} | " + " | ".join(
                        f"{cells[l]['p_err']:.2f} / {cells[l]['log_wrong_mean']:.1f}" +
                        (f" (A3 {cells[l]['present']:.2f})" if cells[l]["present"] < 0.995 else "")
                        if l in cells else "-" for l in S1_L) + " |")
            L += ["", "Entries: P(err) / mean log wrong mass. 'A3 x' = share of worlds in which the planted kernel is "
                  "identifiable on the sources (otherwise the planted support is not in the class and counts as an "
                  "error).", ""]
        L += ["### Rate fits (cells with the planted support identifiable in every replicate)", "",
              "| world | noise | log-wrong ~ d*C: slope, R2 | log P(err) ~ d*C: slope, R2 (n) | log-odds ~ d*Delta_min: "
              "slope, R2 |", "|---|---|---|---|---|"]
        for key, f in s["fits"].items():
            kind, noise = key.split("|")
            a = f.get("log_wrong_vs_dC", {})
            b = f.get("log_p_err_vs_dC", {})
            c = f.get("log_odds_vs_d_delta", {})
            L.append(f"| {kind} | {noise} | {a.get('slope', float('nan')):+.4f}, {a.get('r2', float('nan')):.2f} | "
                     + (f"{b['slope']:+.4f}, {b['r2']:.2f} ({b['n']})" if b else "-") + " | "
                     + (f"{c['slope']:+.2f}, {c['r2']:.2f}" if c else "-") + " |")
        L.append("")
        L += ["## (b) Corollary 1: shared coregionalisation vs per-term structure (zero-shot)", "",
              "Excess zero-shot loss = (1 - cos^2 between the term projection of the zero-shot mean and the target's "
              "true term) minus the oracle's (true per-term BLUP weights), averaged over the main terms whose planted "
              "support is not private (for a private term the oracle predicts 0 and the loss is degenerate); noise 0.1; "
              "L = 2 is uninformative (d = 1, cos^2 = 1). arc = per-term evidence BMA (v2 class); shared = one support and one simplex node for every "
              "term (context-ICM, the Krause-Ong family); uniform = equal weights (RGPE / ICM zero-shot).", ""]
        for kind in WORLDS:
            L += [f"### {kind}", "", "| cell | arc | shared | uniform | oracle loss |", "|---|---|---|---|---|"]
            for c in s["cells"]:
                if c["kind"] != kind or c["noise"] != 0.1 or c["L"] == 2 or not (c["L"] in (8, 16) or c["C"] == 12):
                    continue
                L.append(f"| C={c['C']}, L={c['L']} | {_f(c['zs_excess']['arc'], 3)} | {_f(c['zs_excess']['shared'], 3)} | "
                         f"{_f(c['zs_excess']['uniform'], 3)} | {c['zs']['oracle']['mean']:.3f} |")
            L.append("")
    if "campaign" in res:
        s = res["campaign"]
        arms = s["arms"]
        L += ["## (c) Steps to 95% (one target per world, 50 worlds per cell)", "",
              "Pooled over the five worlds and both noise levels; mean [95% CI]; second line per cell: v3 - arm "
              "(paired by world). Budgets 3 / 8 / 12 / 20 for N = 4 / 16 / 64 / 256.", "",
              "| cell | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
        for key in ("by_C_L",):
            for cell, e in s["pooled"][key].items():
                L.append(f"| {cell} (n={e['n']}) | " + " | ".join(_f(e[a]) for a in arms) + " |")
                L.append(f"| v3 - arm | " + " | ".join("-" if a == "v3" else
                                                       f"{e[a]['d_v3']:+.2f} [{e[a]['d_v3_ci'][0]:+.2f}, {e[a]['d_v3_ci'][1]:+.2f}]"
                                                       for a in arms) + " |")
        L += ["", "### Per world (noise 0.1 and 0.5 listed separately)", "",
              "| world | noise | C | L | budget | near-opt cells | " + " | ".join(arms) + " | v3 mass on true (f0, f1) |",
              "|---|---|---|---|---|---|" + "---|" * len(arms) + "---|"]
        for c in s["cells"]:
            L.append(f"| {c['kind']} | {c['noise']} | {c['C']} | {c['L']} | {c['budget']} | {c['n_near']:.1f} | " +
                     " | ".join(f"{c['steps'][a]['mean']:.2f}" for a in arms) +
                     f" | {c['v3_mass_true']['f0']:.2f}, {c['v3_mass_true']['f1']:.2f} |")
        L.append("")
    if "gates" in res:
        s = res["gates"]
        arms = s["arms"]
        L += ["## (d) Decision-focused (v3) vs likelihood (v2) structure weights when bulk and tail disagree; CSL vs "
              "AMLS gate", "",
              "L = 16 (N = 256, budget 20), interaction share 0.5, noise 0.1, 100 worlds per cell. Regimes: I0 interaction private; I1 fully "
              "shared; I2 bulk-shared / tail-private (task-specific spike at one of the task's top main-effect cells); "
              "I3 bulk-private / tail-shared (one shared spike). Diagnostics: evidence P(private) of the interaction "
              "term (v2, no gate), mean gate weights, v3 P(transfer), share of targets whose spike cell is near-optimal.",
              "", "| regime | C | evid. P(priv) | w CSL | w AMLS | v3 P(transfer) | spike near-opt | " +
              " | ".join(arms) + " |", "|---|---|---|---|---|---|---|" + "---|" * len(arms)]
        for c in s["cells"]:
            L.append(f"| {c['regime']} | {c['C']} | {c['evidence_p_private']:.2f} | {c['gate_csl']:.2f} | "
                     f"{c['gate_amls']:.2f} | {c['v3_p_transfer']:.2f} | {c.get('spike_near', float('nan')):.2f} | " +
                     " | ".join(_f(c["steps"][a]) for a in arms) + " |")
        L += ["", "| regime | C | " + " | ".join(s["cells"][0]["paired"]) + " |",
              "|---|---|" + "---|" * len(s["cells"][0]["paired"])]
        for c in s["cells"]:
            L.append(f"| {c['regime']} | {c['C']} | " + " | ".join(_d(p) for p in c["paired"].values()) + " |")
        L += ["", "### Pre-stated gate criteria (DIAGNOSIS_v2 §6.3 (ii)): v2 - v2 without C3", ""]
        for g, crit in s["criteria"].items():
            L.append(f"- **{g}**: " + "; ".join(f"{k}: {v['d']:+.2f} [{v['ci'][0]:+.2f}, {v['ci'][1]:+.2f}] "
                                               f"{'pass' if v['pass'] else 'FAIL'}" for k, v in crit.items()))
        L.append("")
    if res.get("reading"):
        L += ["## Reading", ""] + [f"- {x}" for x in res["reading"]]
    OUT_MD.write_text("\n".join(L) + "\n")


def plot(res: dict):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    # validated reference categorical palette (dataviz skill), fixed slot per entity; tables in synthetic.md = table view
    pal = {"v3": "#2a78d6", "v2": "#eb6834", "oracle": "#1baf7a", "shared": "#eda100", "contextual_gp": "#e87ba4",
           "rgpe": "#008300", "mtgp": "#6250d6", "arc": "#2a78d6", "uniform": "#e34948"}
    ink, muted = "#0b0b0b", "#52514e"
    plt.rcParams.update({"axes.edgecolor": muted, "axes.labelcolor": ink, "xtick.color": muted, "ytick.color": muted,
                         "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})
    fig, axs = plt.subplots(2, 3, figsize=(16, 9))
    ax = {"a": axs[0, 0], "bL": axs[0, 1], "bC": axs[0, 2], "cC": axs[1, 0], "cL": axs[1, 1], "d": axs[1, 2]}
    lab = {"arc": "ARC (per-term supports)", "shared": "shared task kernel (tied)", "uniform": "uniform pooling"}
    if "stage1" in res:
        s = res["stage1"]
        a = ax["a"]
        mk = {"single": "o", "additive": "s", "similarity": "^", "private": "D", "interaction": "v"}
        for kind in WORLDS:
            cs = [c for c in s["cells"] if c["kind"] == kind and c["noise"] == 0.1 and c["present"] > 0.99]
            a.scatter([c["d"] * c["C"] for c in cs], [max(-c["log_wrong_mean"], 1e-2) for c in cs], marker=mk[kind],
                      s=24, label=kind, facecolors="none", edgecolors=muted, linewidths=1.0)
        xg = np.array([10.0, 2e4])
        a.plot(xg, 0.02 * xg, ls="--", color=ink, lw=0.8, label="slope 1 (linear decay)")
        a.set_xscale("log")
        a.set_yscale("log")
        a.set_ylim(1e-2, 300)
        a.set_xlabel("d_e x C (contrast dimensions x source tasks)")
        a.set_ylabel("- mean log posterior mass off the planted support")
        a.set_title("(a) Stage-1 posterior concentration (noise 0.1)")
        a.legend(fontsize=8, frameon=False, title="planted world", title_fontsize=8)
        a.grid(alpha=0.25)
        for key, xs, fix, xl in (("bL", (4, 8, 16), ("C", 12), "levels per factor L (C = 12)"),
                                 ("bC", (3, 6, 12, 24, 48), ("L", 16), "source tasks C (L = 16)")):
            b = ax[key]
            for m in ("arc", "shared", "uniform"):
                mean, lo, hi = [], [], []
                for x in xs:
                    cs = [c for c in s["cells"] if c["noise"] == 0.1 and c[fix[0]] == fix[1] and
                          c["L" if key == "bL" else "C"] == x and c["kind"] != "private"]
                    mean.append(np.mean([c["zs_excess"][m]["mean"] for c in cs]))
                    lo.append(np.mean([c["zs_excess"][m]["ci"][0] for c in cs]))
                    hi.append(np.mean([c["zs_excess"][m]["ci"][1] for c in cs]))
                b.plot(xs, mean, marker="o", ms=4, color=pal[m], label=lab[m], lw=2.2 if m == "arc" else 1.4)
                b.fill_between(xs, lo, hi, color=pal[m], alpha=0.12)
            b.set_xscale("log", base=2)
            b.set_xticks(xs)
            b.set_xticklabels([str(x) for x in xs])
            b.set_xlabel(xl)
            b.set_ylabel("excess zero-shot loss vs oracle (1 - cos^2)")
            b.set_title("(b) Corollary 1: " + ("bias grows with d at fixed C" if key == "bL" else
                                                "bias vs C (finite contexts replicate)"))
            b.axhline(0, color=muted, lw=0.6)
            b.legend(fontsize=8, frameon=False)
            b.grid(alpha=0.25)
    if "campaign" in res:
        s = res["campaign"]
        P = s["pooled"]["by_C_L"]
        for key, xs, fixed, xl in (("cC", (3, 6, 12, 24), 16, "source tasks C (L = 16, N = 256, budget 20)"),
                                   ("cL", (2, 4, 8, 16), 12, "levels per factor L (C = 12; budgets 3/8/12/20)")):
            c_ = ax[key]
            for arm in s["arms"]:
                cells = [f"C{x}_L{fixed}" if key == "cC" else f"C{fixed}_L{x}" for x in xs]
                m = [P[c][arm]["mean"] for c in cells]
                c_.plot(xs, m, marker="o", ms=4, color=pal.get(arm, "k"), label=arm, lw=2.4 if arm == "v3" else 1.4)
                if arm in ("v3", "shared"):
                    c_.fill_between(xs, [P[c][arm]["ci"][0] for c in cells], [P[c][arm]["ci"][1] for c in cells],
                                    color=pal[arm], alpha=0.12)
            c_.set_xscale("log", base=2)
            c_.set_xticks(xs)
            c_.set_xticklabels([str(x) for x in xs])
            c_.set_xlabel(xl)
            c_.set_ylabel("steps to 95% (pooled over 5 worlds, 2 noise levels)")
            c_.set_title("(c) steps to 95% vs " + ("C" if key == "cC" else "levels"))
            c_.legend(fontsize=7, frameon=False, ncol=2)
            c_.grid(alpha=0.25)
    if "gates" in res:
        s = res["gates"]
        d_ = ax["d"]
        arms = ["v3", "v2_csl", "v2_amls", "v2_nogate", "v2_main", "forced_transfer"]
        cols = ["#2a78d6", "#eb6834", "#6250d6", "#e34948", "#eda100", "#1baf7a"]   # validated adjacent order
        cells = [c for c in s["cells"] if c["C"] == 12]
        x = np.arange(len(cells))
        wdt = 0.13
        for i, (arm, col) in enumerate(zip(arms, cols)):
            m = [c["steps"][arm]["mean"] for c in cells]
            e = np.array([[c["steps"][arm]["mean"] - c["steps"][arm]["ci"][0],
                           c["steps"][arm]["ci"][1] - c["steps"][arm]["mean"]] for c in cells]).T
            d_.bar(x + (i - 2.5) * wdt, m, wdt, yerr=e, color=col, label=arm, capsize=2, edgecolor="white", linewidth=1,
                   error_kw={"ecolor": muted, "lw": 0.8})
        d_.set_xticks(x)
        d_.set_xticklabels([{"I0": "I0 private", "I1": "I1 shared", "I2": "I2 bulk-shared\ntail-private",
                             "I3": "I3 bulk-private\ntail-shared"}[c["regime"]] for c in cells], fontsize=8)
        d_.set_ylabel("steps to 95% (C = 12, L = 16, budget 20)")
        d_.set_ylim(0, 13)
        d_.set_title("(d) interaction transfer: decision vs likelihood weights")
        d_.legend(fontsize=7, frameon=False, ncol=3)
        d_.grid(alpha=0.25, axis="y")
    fig.tight_layout()
    fig.savefig(OUT_PNG, dpi=150)
    plt.close(fig)


# ================================================================================================ main
def _dump_raw(part: str, rows: list):
    (OUT / f"synthetic_raw_{part}.json.gz").write_bytes(gzip.compress(json.dumps(rows).encode()))


def load_res() -> dict:
    return json.loads(OUT_JSON.read_text()) if OUT_JSON.exists() else {}


def save(res: dict):
    OUT_JSON.write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    write_md(res)
    plot(res)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("part", choices=("stage1", "campaign", "gates", "report", "smoke"))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--reps", type=int, default=None)
    a = ap.parse_args()
    warnings.simplefilter("ignore")
    ctx = mp.get_context("fork")
    res = load_res()
    t0 = time.time()
    if a.part == "smoke":
        print(stage1_job(("additive", 6, 4, 0.1, 0)))
        print(campaign_job(("single", 6, 4, 0.1, 0)))
        print(gate_job(("I3", 6, 8, 0.1, 0)))
        return
    if a.part == "stage1":
        reps = a.reps or 200
        jobs = [(k, C, L, nz, r) for k in WORLDS for C in S1_C for L in S1_L for nz in S1_NOISE for r in range(reps)]
        with ctx.Pool(a.workers) as p:
            rows = p.map(stage1_job, jobs, chunksize=16)
        _dump_raw("stage1", rows)
        res["stage1"] = summarise_stage1(rows)
        res["stage1"]["reps"] = reps
    elif a.part == "campaign":
        reps = a.reps or 50
        jobs = [(k, C, L, nz, r) for k in WORLDS for C in C_GRID for L in L_GRID for nz in C_NOISE for r in range(reps)]
        jobs.sort(key=lambda j: -j[2] * j[2] * j[1])           # big jobs first
        with ctx.Pool(a.workers) as p:
            rows = p.map(campaign_job, jobs, chunksize=1)
        _dump_raw("campaign", rows)
        res["campaign"] = summarise_campaign(rows)
        res["campaign"]["reps"] = reps
    elif a.part == "gates":
        reps = a.reps or 100
        jobs = [(rg, C, G_L, 0.1, r) for rg in REGIMES for C in G_C for r in range(reps)]
        with ctx.Pool(a.workers) as p:
            rows = p.map(gate_job, jobs, chunksize=1)
        _dump_raw("gates", rows)
        res["gates"] = summarise_gates(rows)
        res["gates"]["reps"] = reps
    elif a.part == "report":
        for part, fn in (("stage1", summarise_stage1), ("campaign", summarise_campaign), ("gates", summarise_gates)):
            p = OUT / f"synthetic_raw_{part}.json.gz"
            if p.exists():
                keep = res.get(part, {}).get("reps")
                res[part] = fn(json.loads(gzip.decompress(p.read_bytes())))
                res[part]["reps"] = keep
    save(res)
    print(f"STAGE synthetic-{a.part}-done {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()

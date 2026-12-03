"""SEAM-GP: Separable-Effect, Adaptive-Metric GP with decision-focused structure learning.

Specification: research/algo_brainstorm/LEARNING_SPEC.md (model §2, learning §3, corners §2.6, protocol §8). This module
reuses ARC-GP (chemharness/arcgp.py) for the ANOVA basis, the source preparation, the walk loss, the eta rule, the
v3 lattice / LOSO machinery, StructurePlan and the Stage-2 TargetModel; only the source-side learning is new.

Model (§2)
----------
Per ANOVA term e the task covariance is

    T_e = pi_0 11^T + sum_{q <= r} pi_q exp(-sum_g w_{q,g} d_g) + sum_f pi_f F_f + pi_I I,   pi_I >= pi_min,

over a dictionary of conditionally negative definite task distances d_g (Hamming per attribute; Tanimoto distance and
the squared differences of fingerprint principal coordinates; squared differences of descriptor principal
coordinates; continuous groups rescaled to mean 1 over source pairs). F_f are optional frozen unit-diagonal kernels
(corners only: S_tan reproduces ARC-GP's 'sim' support, dictionary kernels reproduce the contextual GP). The columns of
B_e are i.i.d. N(0, s_e^2 T_e); s_e^2 is integrated under Jeffreys, so the per-term evidence is term_fit's node formula
at continuous theta_e = (a, U): pi = (1 - pi_min) softmax(a, 0) + pi_min e_I (additive log-ratio), w = exp(U).

Learning (§3)
-------------
Stage A (bulk). Per term and r in {0, 1, 2}: penalised evidence J = l + log Dir(s; alpha_k) (aggregated
(universal, context, task-specific) shares; split among context components Dir(1); ALR Jacobian) + log N(U_q; m, w^2 I),
maximised by L-BFGS from corner starts and random prior starts; converged points clustered by ||T - T'||_F < 1e-3;
Laplace evidence with a finite-difference Hessian of the analytic gradient; S Laplace draws per mode. Options of a term:
private (closed form), pool (r = 0), the K_e <= 6 r >= 1 modes with the largest Laplace weight p(r) Z.
Stage A3 (hierarchy). m_table, omega per table by type-II: m_table = precision-weighted mean of the modes' U (with the
class-level hyperprior N(m_class, s_0^2)); omega = argmax on {0.25, 0.5, 1, 2, 4} of sum_e log Z_e(omega) re-evaluated at
the current modes; Stage A is then refitted (rounds = 2).
Stage B (tail, the core). Members S = (option of every main term) x (private / transfer of every interaction term) x
(Laplace draw index d, shared across terms: one joint draw from the product of the per-term Laplace posteriors). The
Gibbs posterior is

    log rho(S) = log pi_s(S) + lambda log Z(S) - eta sum_j l_j(S) + const,      eta = sqrt(8 log K / n)

with pi_s the structural prior (equal mass on {private/pool, r = 1, r = 2}, uniform within; 1/2 per interaction; draws
uniform) and Z the Laplace evidence; this is the spec's p_A^lambda with the structural prior left untempered, so that
lambda = 0 is v3 (structural prior only) and (lambda, eta) = (1, 0) is pure evidence weighting (p_A). l_j(S) is the
normalised walk loss of S's zero-shot mean for held-out source j, the kriging weights recomputed on the other sources at
the member's fixed theta (Schur downdate of T^-1; the refit variant is a robustness check). lambda in {0, 1/4, 1/2, 1} by
nested LOSO: for every outer source j the posterior is recomputed from inner replays on the C - 2 other sources (inner
kriging by a second downdate, evidence at fixed theta without j) and scored by the walk of its mixture mean on j; the
default (0 for decision weights, 1 for evidence weights) is kept unless another value is better by >= lam_tol steps.
rho is kept as a mixture; the Stage-2 StructurePlan is its top `cap` members.

Lattice member set ('members' = 'lattice'): v3's support lattice with simplex-node averaging and v3's refit LOSO means
(arcgp.nested_loso), so (decision, lattice, flat, lambda = 0) is ARC-GP v3 bit for bit and (evidence, lattice, flat,
lambda = 1) is v3_evidence; with the hierarchy the simplex nodes carry the Dirichlet(alpha_k) prior. Inner replays for
the nested lambda selection use the outer fit's node posterior at fixed nodes.

Corners (§2.6) are presets (PRESETS) or explicit constructors: v3, v3_evidence, shared_support (lattice corners);
seam_shared (omega -> 0: one relevance vector for every term); contextual_corner (tied task kernel with a per-term
nugget, reproduces the contextual GP's zero-shot mean exactly); rgpe_members (one tied term, nugget limit: one member
per source, eta -> inf); private / pool / route / sim / additive supports as parameter limits (tests).

Zero sources (§4.2). zero_source_plan: a StructurePlan with w = 0 and per-term variances v_e = rho_e N / d_e from a share
grid; the heredity prior (heredity_mean, share_grid) gives the shares. StaticSeam scores static questions with it.

Only numpy / scipy; deterministic given seeds.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field, replace
from types import SimpleNamespace

import numpy as np
from scipy.optimize import minimize
from scipy.special import gammaln, logsumexp

from . import arcgp as A

LOG2PI = float(np.log(2 * np.pi))
U_BOUNDS = (-10.0, 8.0)
A_BOUNDS = (-12.0, 12.0)

__all__ = ["Distances", "build_distances", "TermPrior", "MetaPrior", "TermModel", "Mode", "TermOptions", "fit_term",
           "stage_a", "SeamConfig", "PRESETS", "preset", "shapley_config", "MemberSet", "continuous_members",
           "lattice_members", "rgpe_members", "member_losses", "gibbs", "select_lambda", "weights_for", "plan_from",
           "StageTwoSource", "learnability", "lattice_fit", "nested_loso_np", "contextual_corner", "heredity_mean", "share_grid", "zero_source_plan",
           "fit_shared"]


# ================================================================================================ distances
@dataclass
class Distances:
    """Task-distance dictionary over an ordered list of tasks. D: (G, n, n); cls[g] in {'attr', 'fp', 'desc'}
    ('pc:*' fingerprint coordinates belong to class 'fp'); frozen: (F, n, n) unit-diagonal PSD kernels (corners)."""
    names: list
    cls: list
    D: np.ndarray
    frozen_names: list = field(default_factory=list)
    frozen: np.ndarray | None = None
    dropped: dict = field(default_factory=dict)
    scale: dict = field(default_factory=dict)

    @property
    def G(self) -> int:
        return len(self.names)

    @property
    def n(self) -> int:
        if self.D.size:
            return self.D.shape[1]
        return 0 if self.frozen is None else self.frozen.shape[1]

    def select(self, classes=("attr", "fp", "desc"), frozen: bool = True) -> "Distances":
        keep = [i for i, c in enumerate(self.cls) if c in classes]
        D = self.D[keep] if keep else np.zeros((0, self.n, self.n))
        return Distances([self.names[i] for i in keep], [self.cls[i] for i in keep], D,
                         list(self.frozen_names) if frozen else [], self.frozen if frozen else None,
                         dict(self.dropped), dict(self.scale))

    def restrict(self, src, tgt=None, tol: float = 1e-10, rescale: bool = True) -> "Distances":
        """Distances on tasks src (+ tgt as the last row). Groups that are zero on the sources, an all-different
        attribute (aliased with universal + identity), or duplicates of an earlier group on the sources are dropped;
        continuous groups are rescaled to mean 1 over source pairs."""
        idx = list(src) + ([tgt] if tgt is not None else [])
        C = len(src)
        iu = np.triu_indices(C, 1)
        names, cls, mats, dropped, scale = [], [], [], dict(self.dropped), {}
        for nm, c, Dg in zip(self.names, self.cls, self.D):
            M = Dg[np.ix_(idx, idx)]
            blk = M[:C, :C]
            if C < 2 or float(np.abs(blk).max()) < tol:
                dropped[nm] = "zero on sources"
                continue
            if c == "attr" and np.allclose(blk, 1.0 - np.eye(C), atol=tol):
                dropped[nm] = "all different on sources"
                continue
            if c != "attr" and rescale:
                sc = float(blk[iu].mean())
                M = M / sc
                scale[nm] = sc
            dup = [n2 for n2, M2 in zip(names, mats) if np.allclose(M2[:C, :C], M[:C, :C], atol=1e-9)]
            if dup:
                dropped[nm] = f"duplicate of {dup[0]} on sources"
                continue
            names.append(nm)
            cls.append(c)
            mats.append(M)
        fn, fm = [], []
        if self.frozen is not None:
            for nm, Fk in zip(self.frozen_names, self.frozen):
                M = Fk[np.ix_(idx, idx)]
                blk = M[:C, :C]
                if np.allclose(blk, 1.0, atol=tol) or np.allclose(blk, np.eye(C), atol=tol):
                    dropped["frozen:" + nm] = "equals 0 or I on sources"
                    continue
                fn.append(nm)
                fm.append(M)
        n = len(idx)
        return Distances(names, cls, np.stack(mats) if mats else np.zeros((0, n, n)), fn,
                         np.stack(fm) if fm else None, dropped, scale)


def _sqdiff(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, float)
    return (x[:, None] - x[None, :]) ** 2


def build_distances(attrs: dict | None = None, sim: np.ndarray | None = None, pcs: np.ndarray | None = None,
                    desc: np.ndarray | None = None, frozen: dict | None = None, tol: float = 1e-10) -> Distances:
    """Dictionary of task distances over all tasks of a table (§2.2).
    attrs: attribute -> values (Hamming; partitions identical over all tasks are de-duplicated as in
    arcgp.build_dictionary); sim: Tanimoto similarity (distance 1 - S, class 'fp'); pcs: (n, D_f) fingerprint principal
    coordinates (class 'fp'); desc: (n, D_r) descriptor coordinates, standardised here (class 'desc');
    frozen: name -> unit-diagonal PSD kernel (corners)."""
    attrs = attrs or {}
    n = (len(next(iter(attrs.values()))) if attrs else sim.shape[0] if sim is not None else
         len(pcs) if pcs is not None else len(desc))
    names, cls, mats, dropped = [], [], [], {}
    for a, vals in attrs.items():
        Dg = 1.0 - A.attribute_kernel(vals)
        nm = f"a:{a}"
        if np.abs(Dg).max() < tol:
            dropped[nm] = "constant"
            continue
        dup = [n2 for n2, M2 in zip(names, mats) if np.allclose(M2, Dg, atol=tol)]
        if dup:
            dropped[nm] = f"duplicate of {dup[0]}"
            continue
        names.append(nm)
        cls.append("attr")
        mats.append(Dg)
    if sim is not None:
        S = 0.5 * (np.asarray(sim, float) + np.asarray(sim, float).T)
        names.append("fp")
        cls.append("fp")
        mats.append(np.clip(1.0 - S, 0.0, None))
    if pcs is not None:
        for k in range(pcs.shape[1]):
            names.append(f"pc:{k}")
            cls.append("fp")
            mats.append(_sqdiff(pcs[:, k]))
    if desc is not None:
        Z = np.asarray(desc, float)
        Z = (Z - Z.mean(0)) / np.where(Z.std(0) > 0, Z.std(0), 1.0)
        for k in range(Z.shape[1]):
            names.append(f"desc:{k}")
            cls.append("desc")
            mats.append(_sqdiff(Z[:, k]))
    fn = list(frozen) if frozen else []
    fm = np.stack([np.asarray(frozen[k], float) for k in fn]) if fn else None
    return Distances(names, cls, np.stack(mats) if mats else np.zeros((0, n, n)), fn, fm, dropped)


# ================================================================================================ priors
@dataclass(frozen=True)
class TermPrior:
    """Prior of one term: Dirichlet alpha = (universal, context, task-specific) on the unfloored shares s, the context
    split Dir(1); relevance rows U_q ~ N(m, omega^2 I)."""
    alpha: tuple = (1.0, 1.0, 1.0)
    m: np.ndarray | None = None
    omega: float = 1.0
    pi_min: float = 0.1


KINDS = ("main", "pair", "remainder")
CLASSES = ("attr", "fp", "desc")


@dataclass
class MetaPrior:
    """Hyperpriors shared across tables (Stage D): alpha per term kind, class-level relevance centre m_class and its
    spread s0 (prior of m_table), the starting omega; flat = hierarchy off (alpha = 1, m = 0, fixed omega, no A3)."""
    alpha: dict = field(default_factory=lambda: {"main": (1.1, 2.0, 1.0), "pair": (1.0, 1.0, 2.0),
                                                 "remainder": (1.0, 1.0, 3.0)})
    m_class: dict = field(default_factory=lambda: {"attr": 0.7, "fp": -0.7, "desc": -1.4})
    s0: float = 1.0
    omega0: float = 1.0
    flat: bool = False
    flat_omega: float = 2.0

    @classmethod
    def flat_prior(cls) -> "MetaPrior":
        return cls(alpha={k: (1.0, 1.0, 1.0) for k in KINDS}, m_class={c: 0.0 for c in CLASSES}, s0=1.0,
                   omega0=2.0, flat=True)

    def as_dict(self) -> dict:
        return {"alpha": {k: list(map(float, v)) for k, v in self.alpha.items()},
                "m_class": {k: float(v) for k, v in self.m_class.items()}, "s0": float(self.s0),
                "omega0": float(self.omega0), "flat": self.flat, "flat_omega": self.flat_omega}

    @classmethod
    def from_dict(cls, d: dict) -> "MetaPrior":
        return cls(alpha={k: tuple(v) for k, v in d["alpha"].items()}, m_class=dict(d["m_class"]), s0=d["s0"],
                   omega0=d.get("omega0", 1.0), flat=d.get("flat", False), flat_omega=d.get("flat_omega", 2.0))

    def centre(self, cls_list: list) -> np.ndarray:
        """Prior centre of every group's log relevance: m_g = m_class[c] - log n_c, so that m_class is the log of the
        class's total relevance (e.g. m_class['fp'] = log 0.5: the fingerprint distance and its coordinates share a
        total weight 0.5 at the centre). A per-group centre of 0 would put weight 1 on each of ~20 groups, an exponent
        of ~20 and a context kernel equal to the identity."""
        cls_list = list(cls_list)
        return np.array([self.m_class.get(c, 0.0) - math.log(cls_list.count(c)) for c in cls_list], float)


def _softmax0(a: np.ndarray) -> np.ndarray:
    z = np.r_[a, 0.0]
    z = z - z.max()
    e = np.exp(z)
    return e / e.sum()


def log_prior_a(a: np.ndarray, k_ctx: int, alpha) -> tuple:
    """log density of the ALR coordinates a (length k_ctx + 1) and its gradient. Components s = (0, ctx_1..ctx_k, I).
    k_ctx = 0: Beta(alpha_U, alpha_I) on s_0; k_ctx >= 1: Dir(s_0, s_X, s_I; alpha) x (k-1)! / s_X^(k-1) (uniform split
    of the context share), times the ALR Jacobian prod_i s_i."""
    aU, aX, aI = (float(x) for x in alpha)
    s = _softmax0(a)
    ls = np.log(np.maximum(s, 1e-300))
    if k_ctx == 0:
        c = np.array([aU, aI])
        lp = float(c @ ls) - float(gammaln(aU) + gammaln(aI) - gammaln(aU + aI))
        g = c[:-1] - c.sum() * s[:-1]
        return lp, g
    c = np.ones(k_ctx + 2)
    c[0], c[-1] = aU, aI
    gam = aX - k_ctx
    sX = float(s[1:-1].sum())
    lp = float(c @ ls) + gam * math.log(max(sX, 1e-300)) + float(gammaln(aU + aX + aI) - gammaln(aU) - gammaln(aX)
                                                                 - gammaln(aI)) + float(gammaln(k_ctx))
    g = c[:-1] - c.sum() * s[:-1]
    inX = np.zeros(k_ctx + 1)
    inX[1:] = 1.0
    g = g + gam * (inX * s[:-1] / max(sX, 1e-300) - s[:-1])
    return lp, g


def log_prior_u(U: np.ndarray, m: np.ndarray, omega: float) -> tuple:
    """sum_q log N(U_q; m, omega^2 I) and gradient."""
    if U.size == 0:
        return 0.0, U.copy()
    dU = U - m[None]
    lp = float(-0.5 * (dU ** 2).sum() / omega ** 2 - 0.5 * U.size * (LOG2PI + 2 * math.log(omega)))
    return lp, -dU / omega ** 2


# ================================================================================================ kernel
class TermModel:
    """Evidence of one term's source Gram W under T(theta) for a fixed component layout: r learned components over
    the distance groups D (G, n, n), F frozen kernels, universal and identity. Rows 0..C-1 are the sources; a row C, if
    present, is the target (kriging only)."""

    def __init__(self, D: np.ndarray, d: int, W: np.ndarray, r: int, frozen: np.ndarray | None = None,
                 pi_min: float = 0.1, n_src: int | None = None):
        self.Dall = np.asarray(D, float)
        self.G = self.Dall.shape[0]
        self.C = int(n_src if n_src is not None else W.shape[0])
        self.Ds = self.Dall[:, :self.C, :self.C]
        self.d, self.W, self.r = int(d), np.asarray(W, float), int(r)
        self.Fall = None if frozen is None or len(frozen) == 0 else np.asarray(frozen, float)
        self.F = 0 if self.Fall is None else len(self.Fall)
        self.Fs = None if self.Fall is None else self.Fall[:, :self.C, :self.C]
        self.k = self.r + self.F
        self.na = self.k + 1
        self.p = self.na + self.r * self.G
        self.pi_min = pi_min
        self.dof = max(self.C * self.d - 2, 1)
        self.trW = float(np.trace(self.W))

    def split(self, th):
        th = np.asarray(th, float)
        return th[:self.na], th[self.na:].reshape(self.r, self.G)

    def pis(self, a):
        s = _softmax0(a)
        pi = (1 - self.pi_min) * s
        pi[-1] += self.pi_min
        return s, pi

    def comps(self, U, Dm):
        if self.r == 0:
            return np.zeros((0,) + Dm.shape[1:])
        w = np.exp(U)
        return np.exp(-np.tensordot(w, Dm, axes=(1, 0)))

    def T(self, th, full: bool = False):
        a, U = self.split(th)
        _, pi = self.pis(a)
        Dm = self.Dall if full else self.Ds
        Fm = self.Fall if full else self.Fs
        n = Dm.shape[1] if Dm.size else (Fm.shape[1] if Fm is not None else self.C)
        T = pi[0] * np.ones((n, n)) + pi[-1] * np.eye(n)
        K = self.comps(U, Dm)
        for q in range(self.r):
            T = T + pi[1 + q] * K[q]
        for f in range(self.F):
            T = T + pi[1 + self.r + f] * Fm[f]
        return T

    def lik(self, th, W=None) -> float:
        W = self.W if W is None else W
        T = self.T(th)
        try:
            L = np.linalg.cholesky(T)
        except np.linalg.LinAlgError:
            return -np.inf
        logdet = 2 * float(np.log(np.diag(L)).sum())
        X = np.linalg.solve(T, W)
        Q = max(float(np.trace(X)), 1e-300)
        C = W.shape[0]
        return -(self.d / 2) * logdet - (C * self.d / 2) * math.log(Q)

    def lik_grad(self, th):
        a, U = self.split(th)
        s, pi = self.pis(a)
        C, d = self.C, self.d
        K = self.comps(U, self.Ds)
        T = pi[0] * np.ones((C, C)) + pi[-1] * np.eye(C)
        for q in range(self.r):
            T = T + pi[1 + q] * K[q]
        for f in range(self.F):
            T = T + pi[1 + self.r + f] * self.Fs[f]
        try:
            L = np.linalg.cholesky(T)
        except np.linalg.LinAlgError:
            return -np.inf, np.zeros(self.p)
        Li = np.linalg.inv(L)
        Ainv = Li.T @ Li
        logdet = 2 * float(np.log(np.diag(L)).sum())
        AW = Ainv @ self.W
        Q = max(float(np.trace(AW)), 1e-300)
        ell = -(d / 2) * logdet - (C * d / 2) * math.log(Q)
        GT = -(d / 2) * Ainv + (C * d / (2 * Q)) * (AW @ Ainv)
        GT = 0.5 * (GT + GT.T)
        gpi = np.empty(self.k + 2)
        gpi[0] = GT.sum()
        for q in range(self.r):
            gpi[1 + q] = float((GT * K[q]).sum())
        for f in range(self.F):
            gpi[1 + self.r + f] = float((GT * self.Fs[f]).sum())
        gpi[-1] = float(np.trace(GT))
        ga = (1 - self.pi_min) * s[:-1] * (gpi[:-1] - float(s @ gpi))
        gU = np.zeros((self.r, self.G))
        w = np.exp(U)
        for q in range(self.r):
            gU[q] = -pi[1 + q] * w[q] * np.tensordot(self.Ds, GT * K[q], axes=((1, 2), (0, 1)))
        return ell, np.r_[ga, gU.ravel()]

    def krige(self, th):
        """Target kriging weights w = T_ss^-1 k, residual variance v = s2_hat (1 - k^T w), Q, and T_ss^-1."""
        T = self.T(th, full=True)
        C = self.C
        Ts, k = T[:C, :C], T[:C, C]
        Ainv = np.linalg.inv(Ts)
        Ainv = 0.5 * (Ainv + Ainv.T)
        w = Ainv @ k
        Q = max(float(np.trace(Ainv @ self.W)), 1e-300)
        v = Q / self.dof * (1.0 - float(k @ w))
        return w, max(v, 0.0), Q, Ainv

    def source_inverse(self, th):
        Ts = self.T(th)
        Ainv = np.linalg.inv(Ts)
        return 0.5 * (Ainv + Ainv.T)


# ================================================================================================ stage A
@dataclass
class Mode:
    """One option of a term: 'private' (closed form), 'pool' (r = 0) or a context mode (r >= 1) with S Laplace draws.
    theta: mode; draws: (S, p); logZ: Laplace log evidence (including the normalised prior); lik: l(theta_hat);
    Hlik: negative Hessian of the likelihood part (for fixed-mode type-II); w/v: target kriging per draw (S, C)/(S,);
    Ainv: (S, C, C) source precision per draw (LOSO); w_bar/v_bar: draw average incl. the spread term."""
    kind: str
    r: int
    name: str
    theta: np.ndarray
    J: float
    lik: float
    logZ: float
    H: np.ndarray | None = None
    Hlik: np.ndarray | None = None
    draws: np.ndarray | None = None
    w: np.ndarray | None = None
    v: np.ndarray | None = None
    Ainv: np.ndarray | None = None
    w_bar: np.ndarray | None = None
    v_bar: float = 0.0
    lam: float = float("nan")         # learnability index of the mode (Theorem 4c, all parameters)
    lam_active: float = float("nan")  # learnability index over the active parameters


@dataclass
class TermOptions:
    term: A.Term
    modes: list
    log_pi: np.ndarray                # structural prior over the options
    logZ: np.ndarray                  # Laplace log evidence per option
    W: np.ndarray
    PY: np.ndarray                    # (C, N) term projection of the standardised sources
    prior: TermPrior
    groups: list
    S: int

    @property
    def names(self):
        return [m.name for m in self.modes]

    @property
    def priv(self) -> int:
        return next(i for i, m in enumerate(self.modes) if m.kind == "private")

    def log_post(self) -> np.ndarray:
        lp = self.log_pi + self.logZ
        return lp - logsumexp(lp)


def _J(tm: TermModel, prior: TermPrior, th):
    a, U = tm.split(th)
    ell, g = tm.lik_grad(th)
    if not np.isfinite(ell):
        return -np.inf, np.zeros_like(th), ell
    la, ga = log_prior_a(a, tm.k, prior.alpha)
    lu, gu = log_prior_u(U, prior.m, prior.omega)
    return ell + la + lu, g + np.r_[ga, gu.ravel()], ell


def _bounds(tm: TermModel):
    return [A_BOUNDS] * tm.na + [U_BOUNDS] * (tm.r * tm.G)


def _optimise(tm: TermModel, prior: TermPrior, th0, maxiter: int):
    def f(th):
        J, g, _ = _J(tm, prior, th)
        if not np.isfinite(J):
            return 1e12, np.zeros_like(th)
        return -J, -g
    th0 = np.clip(np.asarray(th0, float), [b[0] for b in _bounds(tm)], [b[1] for b in _bounds(tm)])
    r = minimize(f, th0, jac=True, method="L-BFGS-B", bounds=_bounds(tm), options={"maxiter": maxiter})
    return r.x, -float(r.fun)


def _hessian(fun_grad, th, h: float = 1e-4) -> np.ndarray:
    p = len(th)
    H = np.zeros((p, p))
    for k in range(p):
        e = np.zeros(p)
        e[k] = h * max(1.0, abs(th[k]))
        gp, gm = fun_grad(th + e), fun_grad(th - e)
        H[k] = -(gp - gm) / (2 * e[k])
    return 0.5 * (H + H.T)


def _laplace(tm: TermModel, prior: TermPrior, th, eig_floor: float = 1e-6):
    """Laplace log evidence and the negative Hessians (total, likelihood part)."""
    Hlik = _hessian(lambda x: tm.lik_grad(x)[1], th)
    Hpri = _hessian(lambda x: _prior_grad(tm, prior, x), th)
    H = Hlik + Hpri
    J, _, ell = _J(tm, prior, th)
    lam = np.linalg.eigvalsh(H)
    lam = np.maximum(lam, eig_floor)
    logZ = J + 0.5 * tm.p * LOG2PI - 0.5 * float(np.log(lam).sum())
    return logZ, H, Hlik, J, ell


def _prior_grad(tm: TermModel, prior: TermPrior, th):
    a, U = tm.split(th)
    _, ga = log_prior_a(a, tm.k, prior.alpha)
    _, gu = log_prior_u(U, prior.m, prior.omega)
    return np.r_[ga, gu.ravel()]


def _prior_value(tm: TermModel, prior: TermPrior, th):
    a, U = tm.split(th)
    return log_prior_a(a, tm.k, prior.alpha)[0] + log_prior_u(U, prior.m, prior.omega)[0]


def laplace_at(tm: TermModel, prior: TermPrior, mode: Mode, eig_floor: float = 1e-6) -> float:
    """Laplace log evidence of a mode under another prior at the fixed mode location (fixed-mode type-II)."""
    th = mode.theta
    Hpri = _hessian(lambda x: _prior_grad(tm, prior, x), th)
    H = mode.Hlik + Hpri
    lam = np.maximum(np.linalg.eigvalsh(H), eig_floor)
    return mode.lik + _prior_value(tm, prior, th) + 0.5 * tm.p * LOG2PI - 0.5 * float(np.log(lam).sum())


def _draws(H, th, S: int, rng, tm: TermModel) -> np.ndarray:
    lam, V = np.linalg.eigh(H)
    lam = np.maximum(lam, 1e-6)
    Z = rng.standard_normal((S, len(th)))
    X = th[None] + (Z / np.sqrt(lam)[None]) @ V.T
    lo = np.array([b[0] for b in _bounds(tm)])
    hi = np.array([b[1] for b in _bounds(tm)])
    return np.clip(X, lo, hi)


def _starts(r: int, G: int, groups_cls: list, groups: list, prior: TermPrior, rng, n_random: int,
            extra=()) -> list:
    """Corner starts (pool; each attribute alone; the fingerprint distance; the fingerprint / descriptor coordinate
    blocks; attribute pairs for r = 2; extra starts, e.g. the lattice MAP) plus n_random draws from the prior."""
    out = []
    lo = U_BOUNDS[0]
    if r == 0:
        return [np.array([x]) for x in (-1.5, 0.0, 1.5)]
    na = r + 1
    a0 = np.zeros(na)
    singles = []
    for g, c in enumerate(groups_cls):
        if c == "attr" or groups[g] == "fp":
            u = np.full(G, lo)
            u[g] = math.log(4.0)
            singles.append(u)
    for cl in ("fp", "desc"):
        idx = [g for g, c in enumerate(groups_cls) if c == cl and groups[g] != "fp"]
        if idx:
            u = np.full(G, lo)
            u[idx] = math.log(1.0 / len(idx))
            singles.append(u)
    if r == 1:
        for u in singles:
            out.append(np.r_[a0, u])
    else:
        for u1, u2 in itertools.combinations(singles, 2):
            out.append(np.r_[a0, u1, u2])
    for th in extra:
        if len(th) == na + r * G:
            out.append(np.asarray(th, float))
    for _ in range(n_random):
        s = rng.dirichlet(np.full(na + 1, 1.0))
        a = np.log(np.maximum(s[:-1], 1e-6) / max(s[-1], 1e-6))
        U = prior.m[None] + prior.omega * rng.standard_normal((r, G))
        out.append(np.r_[a, U.ravel()])
    return out


def fit_term(term: A.Term, W: np.ndarray, PY: np.ndarray, dist: Distances, n_src: int, prior: TermPrior,
             S: int = 16, K_modes: int = 6, n_random: int = 8, maxiter: int = 150, r_set=(0, 1, 2),
             seed=0, warm: list | None = None, has_target: bool = True, tol: float = 1e-3,
             keep_all: bool = False) -> TermOptions:
    """Stage A for one term (§3.2): multi-start penalised-evidence L-BFGS for every r, mode clustering, Laplace evidence
    and draws, options = private + pool + the K_modes r >= 1 modes with the largest Laplace weight; target kriging and
    source precisions per draw. warm: previous modes (thetas) used as additional starts."""
    rng = np.random.default_rng(seed)
    C, d = n_src, term.d
    Dm = dist.D
    G = dist.G
    if prior.m is None:
        prior = replace(prior, m=np.zeros(G))
    modes = []
    dof = max(C * d - 2, 1)
    trW = float(np.trace(W))
    # private: T = I (closed form)
    lik_priv = -(C * d / 2) * math.log(max(trW, 1e-300))
    modes.append(Mode("private", -1, "private", np.zeros(0), lik_priv, lik_priv, lik_priv,
                      w=np.zeros((1, C)), v=np.array([trW / dof]), Ainv=np.eye(C)[None],
                      w_bar=np.zeros(C), v_bar=trW / dof, draws=np.zeros((1, 0))))
    warm = warm or []
    cand = []
    for r in r_set:
        tm = TermModel(Dm, d, W, r, None, prior.pi_min, n_src=C)
        if r > 0 and G == 0:
            continue
        starts = _starts(r, G, dist.cls, dist.names, prior, rng, n_random if r > 0 else 0,
                         [w_ for w_ in warm if len(w_) == tm.p])
        sols = []
        for th0 in starts:
            th, J = _optimise(tm, prior, th0, maxiter)
            if np.isfinite(J):
                sols.append((J, th))
        sols.sort(key=lambda x: -x[0])
        kept = []
        for J, th in sols:
            T = tm.T(th)
            if all(np.linalg.norm(T - T2) >= tol for _, _, T2 in kept):
                kept.append((J, th, T))
        for J, th, _ in kept[:max(K_modes, 1) if r > 0 else 1]:
            logZ, H, Hlik, J2, ell = _laplace(tm, prior, th)
            cand.append((r, th, J2, ell, logZ, H, Hlik, tm))
    # options: pool (best r = 0) + top K_modes context modes by p(r) Z (p(r) uniform -> by Z)
    pool = [c for c in cand if c[0] == 0]
    ctx = sorted([c for c in cand if c[0] > 0], key=lambda c: -c[4])
    if not keep_all:
        ctx = ctx[:K_modes]
    chosen = pool[:1] + ctx
    cnt = {}
    for k, (r, th, J, ell, logZ, H, Hlik, tm) in enumerate(chosen):
        cnt[r] = cnt.get(r, 0) + 1
        name = "pool" if r == 0 else f"r{r}.{cnt[r]}"
        drs = _draws(H, th, S, np.random.default_rng([int(x) for x in np.atleast_1d(seed)] + [7, k]), tm)
        drs[0] = th                                            # the mode itself is the first draw
        md = Mode("pool" if r == 0 else "ctx", r, name, th, J, ell, logZ, H, Hlik, drs)
        _krige_mode(md, tm, W, has_target, d, PY)
        md.lam, md.lam_active = learnability(tm, th)
        modes.append(md)
    # structural prior: equal mass on the classes present {private/pool, r = 1, r = 2}, uniform within a class
    cls = ["0" if m.kind in ("private", "pool") else f"r{m.r}" for m in modes]
    present = sorted(set(cls))
    log_pi = np.array([-math.log(len(present)) - math.log(cls.count(c)) for c in cls])
    logZ = np.array([m.logZ for m in modes])
    return TermOptions(term, modes, log_pi, logZ, W, PY, prior, list(dist.names), S)


def _krige_mode(md: Mode, tm: TermModel, W, has_target: bool, d: int, PY):
    S = len(md.draws)
    C = tm.C
    ws, vs, Ai = np.zeros((S, C)), np.zeros(S), np.zeros((S, C, C))
    for s, th in enumerate(md.draws):
        if has_target:
            w, v, Q, Ainv = tm.krige(th)
            ws[s], vs[s] = w, v
        else:
            Ainv = tm.source_inverse(th)
        Ai[s] = Ainv
    md.w, md.v, md.Ainv = ws, vs, Ai
    if has_target:
        wb = ws.mean(0)
        dw = ws - wb
        spread = np.einsum("sc,cd,sd->s", dw, W, dw) / d
        md.w_bar, md.v_bar = wb, float(vs.mean() + spread.mean())


# ================================================================================================ learnability
def learnability(tm: TermModel, th, thr: float = 0.01) -> tuple:
    """Learnability index (Theorem 4c). Lambda_e = d_e C nu_hat / p, nu_hat = lambda_min(J~^T J~) / C, J~ the whitened
    Jacobian of theta -> T at theta, J~^T J~_kl = tr(T^-1 dT_k T^-1 dT_l). Returns (Lambda over all p parameters (the
    spec's definition; 0 whenever a relevance weight sits at 0, because its direction is then unidentified),
    Lambda over the active parameters: the shares and the relevance entries with share w_g dbar_g / sum >= thr)."""
    if tm.p == 0:
        return float("nan"), float("nan")
    a, U = tm.split(th)
    s, pi = tm.pis(a)
    C = tm.C
    K = tm.comps(U, tm.Ds)
    dpi = [np.ones((C, C))] + [K[q] for q in range(tm.r)] + \
          ([tm.Fs[f] for f in range(tm.F)] if tm.F else []) + [np.eye(C)]
    dT = []
    for kk in range(tm.na):                                   # d pi_i / d a_kk = (1 - pmin) s_i (delta - s_kk)
        M = sum((1 - tm.pi_min) * s[i] * ((i == kk) - s[kk]) * dpi[i] for i in range(len(dpi)))
        dT.append(M)
    w = np.exp(U)
    active = [True] * tm.na
    iu = np.triu_indices(C, 1)
    dbar = np.array([tm.Ds[g][iu].mean() for g in range(tm.G)]) if tm.G else np.zeros(0)
    for q in range(tm.r):
        share = w[q] * dbar / max(float((w[q] * dbar).sum()), 1e-300)
        for g in range(tm.G):
            dT.append(-pi[1 + q] * w[q, g] * K[q] * tm.Ds[g])
            active.append(bool(share[g] >= thr))
    T = tm.T(th)
    Ainv = np.linalg.inv(T)
    X = [Ainv @ M for M in dT]
    I = np.array([[float(np.einsum("ij,ji->", X[k], X[l])) for l in range(len(X))] for k in range(len(X))])
    I = 0.5 * (I + I.T)
    lam_all = max(float(np.linalg.eigvalsh(I)[0]), 0.0)
    act = np.array(active)
    Ia = I[np.ix_(act, act)]
    lam_act = max(float(np.linalg.eigvalsh(Ia)[0]), 0.0)
    return tm.d * lam_all / tm.p, tm.d * lam_act / int(act.sum())


# ================================================================================================ stage A3
def _term_prior(meta: MetaPrior, kind: str, m: np.ndarray, omega: float, pi_min: float = 0.1) -> TermPrior:
    return TermPrior(tuple(meta.alpha[kind]), m, float(omega), pi_min)


def stage_a(basis: A.AnovaBasis, Ys: np.ndarray, dist: Distances, meta: MetaPrior, n_src: int, cfg=None,
            seed=0, has_target: bool = True, terms_only: str = "full", r_set=(0, 1, 2), rounds: int | None = None,
            omega_grid=None) -> dict:
    """Stage A (+ A3 hierarchy unless meta.flat) on the standardised sources Ys (C, N) with the distance dictionary
    restricted to the sources (+ target). Returns {'opts': [TermOptions], 'm_table', 'omega', 'omega_scores'}."""
    cfg = cfg or SeamConfig()
    rounds = cfg.a3_rounds if rounds is None else rounds
    omega_grid = cfg.omega_grid if omega_grid is None else omega_grid
    cls = dist.cls
    m0 = meta.centre(cls)
    if meta.flat:
        m_table, omega, rounds = m0.copy(), meta.flat_omega, 1
    else:
        m_table, omega = m0.copy(), meta.omega0
    PYs = [basis.project(Ys, t) for t in basis.terms]
    Ws = [P @ P.T for P in PYs]
    warm = [None] * len(basis.terms)
    hist = []
    for rd in range(rounds):
        opts = []
        for e, t in enumerate(basis.terms):
            pr = _term_prior(meta, t.kind, m_table, omega)
            opts.append(fit_term(t, Ws[e], PYs[e], dist, n_src, pr, S=cfg.draws, K_modes=cfg.K_modes,
                                 n_random=cfg.n_random if rd == 0 else max(2, cfg.n_random // 2),
                                 maxiter=cfg.maxiter, r_set=r_set, seed=[int(seed), e, rd], warm=warm[e],
                                 has_target=has_target))
            warm[e] = [m.theta for m in opts[-1].modes if m.kind == "ctx"]
        if rd == rounds - 1:
            break
        # m_table: precision-weighted mean of the context modes' relevance rows (weights p_A), hyperprior N(m0, s0^2)
        num, den = m0 / meta.s0 ** 2, np.full(dist.G, 1.0 / meta.s0 ** 2)
        for o in opts:
            p = np.exp(o.log_post())
            for mi, md in enumerate(o.modes):
                if md.kind != "ctx":
                    continue
                U = md.theta[md.r + 1:].reshape(md.r, dist.G)
                for q in range(md.r):
                    num = num + p[mi] * U[q] / omega ** 2
                    den = den + p[mi] / omega ** 2
        m_new = num / den
        # omega: type-II on the grid at the current modes (fixed-mode Laplace re-evaluation)
        sc = []
        for om in omega_grid:
            tot = 0.0
            for e, o in enumerate(opts):
                pr = _term_prior(meta, o.term.kind, m_new, om)
                lz = []
                for md in o.modes:
                    if md.kind == "ctx":
                        tm = TermModel(dist.D, o.term.d, Ws[e], md.r, None, pr.pi_min, n_src=n_src)
                        lz.append(laplace_at(tm, pr, md))
                    elif md.kind == "pool":
                        tm = TermModel(dist.D, o.term.d, Ws[e], 0, None, pr.pi_min, n_src=n_src)
                        lz.append(laplace_at(tm, pr, md))
                    else:
                        lz.append(md.logZ)
                tot += float(logsumexp(o.log_pi + np.array(lz)))
            sc.append(tot)
        hist.append({"round": rd, "omega_scores": dict(zip(map(float, omega_grid), sc))})
        m_table, omega = m_new, float(omega_grid[int(np.argmax(sc))])
    return {"opts": opts, "m_table": m_table, "omega": omega, "history": hist, "PY": PYs, "W": Ws}


# ================================================================================================ seam_shared
def fit_shared(basis: A.AnovaBasis, Ys: np.ndarray, dist: Distances, meta: MetaPrior, n_src: int, cfg=None,
               seed=0, has_target: bool = True) -> dict:
    """omega -> 0 corner (seam_shared): one relevance vector U shared by every term's single context component
    (r = 1), per-term shares a_e; joint penalised evidence sum_e J_e by L-BFGS (multi-start), joint Laplace draws (the
    draw index is shared across terms). Options per term: private, pool (as Stage A) and the shared mode. Per-term
    log Z of the shared mode = the term's own Laplace evidence over a_e at the joint mode plus an equal share of the
    U-block's Laplace term (approximation; used only for lambda > 0)."""
    cfg = cfg or SeamConfig()
    rng = np.random.default_rng([int(seed), 99])
    G, E = dist.G, len(basis.terms)
    m0 = meta.centre(dist.cls)
    PYs = [basis.project(Ys, t) for t in basis.terms]
    Ws = [P @ P.T for P in PYs]
    base = [fit_term(t, Ws[e], PYs[e], dist, n_src, _term_prior(meta, t.kind, m0, meta.omega0), S=cfg.draws,
                     K_modes=0, n_random=0, maxiter=cfg.maxiter, r_set=(0,), seed=[int(seed), e, 5],
                     has_target=has_target) for e, t in enumerate(basis.terms)]
    if G == 0:
        return {"opts": base, "PY": PYs, "W": Ws}
    tms = [TermModel(dist.D, t.d, Ws[e], 1, None, 0.1, n_src=n_src) for e, t in enumerate(basis.terms)]
    pri = [_term_prior(meta, t.kind, m0, meta.s0 if not meta.flat else meta.flat_omega) for t in basis.terms]
    p = G + 2 * E

    def unpack(x):
        U = x[:G]
        return [np.r_[x[G + 2 * e:G + 2 * e + 2], U] for e in range(E)]

    def fg(x):
        U = x[:G]
        tot, g = 0.0, np.zeros(p)
        for e in range(E):
            th = np.r_[x[G + 2 * e:G + 2 * e + 2], U]
            ell, gr = tms[e].lik_grad(th)
            if not np.isfinite(ell):
                return -np.inf, g
            la, ga = log_prior_a(th[:2], 1, pri[e].alpha)
            tot += ell + la
            g[G + 2 * e:G + 2 * e + 2] += gr[:2] + ga
            g[:G] += gr[2:]
        lu, gu = log_prior_u(U[None], m0, pri[0].omega)
        return tot + lu, g + np.r_[gu.ravel(), np.zeros(2 * E)]

    def f(x):
        J, g = fg(x)
        return (1e12, np.zeros(p)) if not np.isfinite(J) else (-J, -g)
    bnds = [U_BOUNDS] * G + [A_BOUNDS] * (2 * E)
    starts = []
    for st in _starts(1, G, dist.cls, dist.names, pri[0], rng, max(2, cfg.n_random // 2)):
        starts.append(np.r_[st[2:], np.tile(st[:2], E)])
    best = None
    for x0 in starts:
        r = minimize(f, np.clip(x0, [b[0] for b in bnds], [b[1] for b in bnds]), jac=True, method="L-BFGS-B",
                     bounds=bnds, options={"maxiter": cfg.maxiter})
        if best is None or r.fun < best.fun:
            best = r
    x = best.x
    H = _hessian(lambda z: fg(z)[1], x)
    lam, V = np.linalg.eigh(H)
    lam = np.maximum(lam, 1e-6)
    Z = rng.standard_normal((cfg.draws, p))
    X = np.clip(x[None] + (Z / np.sqrt(lam)[None]) @ V.T, [b[0] for b in bnds], [b[1] for b in bnds])
    X[0] = x
    HU = H[:G, :G]
    lamU = np.maximum(np.linalg.eigvalsh(HU), 1e-6)
    lu = log_prior_u(x[:G][None], m0, pri[0].omega)[0]
    zU = (lu + 0.5 * G * LOG2PI - 0.5 * float(np.log(lamU).sum())) / E
    opts = []
    for e, t in enumerate(basis.terms):
        o = base[e]
        th = unpack(x)[e]
        ell = tms[e].lik(th)
        la = log_prior_a(th[:2], 1, pri[e].alpha)[0]
        Ha = H[G + 2 * e:G + 2 * e + 2, G + 2 * e:G + 2 * e + 2]
        logZ = ell + la + LOG2PI - 0.5 * float(np.log(np.maximum(np.linalg.eigvalsh(Ha), 1e-6)).sum()) + zU
        drs = np.stack([unpack(xx)[e] for xx in X])
        md = Mode("ctx", 1, "shared", th, ell + la, ell, logZ, None, None, drs)
        _krige_mode(md, tms[e], Ws[e], has_target, t.d, PYs[e])
        md.lam, md.lam_active = learnability(tms[e], th)
        modes = list(o.modes) + [md]
        cls = ["0" if m.kind in ("private", "pool") else "r1" for m in modes]
        present = sorted(set(cls))
        log_pi = np.array([-math.log(len(present)) - math.log(cls.count(c)) for c in cls])
        opts.append(TermOptions(t, modes, log_pi, np.array([m.logZ for m in modes]), Ws[e], PYs[e], o.prior,
                                list(dist.names), cfg.draws))
    return {"opts": opts, "PY": PYs, "W": Ws, "U_shared": x[:G]}


# ================================================================================================ configuration
@dataclass(frozen=True)
class SeamConfig:
    """SEAM-GP configuration (spec §8.4 presets). Stage 2 uses ARC-GP v3's settings (preset('v3'))."""
    weights: str = "decision"           # 'decision' (eta rule) | 'evidence' (eta = 0)
    members: str = "continuous"         # 'continuous' (Stage-A modes x Laplace draws) | 'lattice' (v3 member set)
    hierarchy: bool = True              # learned hierarchy (alpha_k, m_class / m_table, omega) vs flat
    lam: str = "learned"                # 'learned' (nested LOSO over lam_grid) | 'fixed'
    lam_fixed: float = -1.0             # < 0: 0 under decision weights (v3), 1 under evidence weights (Bayes)
    lam_grid: tuple = (0.0, 0.25, 0.5, 1.0)
    lam_tol: float = 0.1                # default lambda kept unless another value is better by >= lam_tol steps
    eta_scale: float = 1.0
    select: str = "mixture"             # 'mixture' | 'map' (seam_map: argmax member)
    shared: bool = False                # seam_shared (omega -> 0)
    r_set: tuple = (0, 1, 2)
    groups: tuple = ("attr", "fp", "desc")
    draws: int = 16
    K_modes: int = 6
    n_random: int = 8
    maxiter: int = 150
    D_f: int = 8
    D_r: int = 8
    omega_grid: tuple = (0.25, 0.5, 1.0, 2.0, 4.0)
    a3_rounds: int = 2
    main_share: str = "none"            # lattice corner only: 'support' = ARC-GP shared_support
    cap: int = 512                      # Stage-2 plan size (= v3)

    def default_lambda(self) -> float:
        if self.lam_fixed >= 0:
            return float(self.lam_fixed)
        return 0.0 if self.weights == "decision" else 1.0

    def as_dict(self) -> dict:
        return dict(self.__dict__)


PRESETS = {
    "seam": {},
    "seam_evidence": dict(weights="evidence", lam="fixed", lam_fixed=1.0),
    "seam_map": dict(select="map"),
    "seam_lattice": dict(members="lattice"),
    "seam_shared": dict(shared=True),
    "seam_flat": dict(hierarchy=False),
    "seam_lambda0": dict(lam="fixed", lam_fixed=0.0),
    "seam_r0": dict(r_set=(0,)),
    "seam_r1": dict(r_set=(0, 1)),
    "seam_r2": dict(r_set=(0, 2)),
    "seam_nofp": dict(groups=("attr", "desc")),
    "seam_noattr": dict(groups=("fp", "desc")),
    # corners (§2.6): ARC-GP v3 and its evidence / shared-support ablations as SEAM-GP parameter settings
    "v3": dict(members="lattice", hierarchy=False, lam="fixed", lam_fixed=0.0),
    "v3_evidence": dict(members="lattice", hierarchy=False, weights="evidence", lam="fixed", lam_fixed=1.0),
    "shared_support": dict(members="lattice", hierarchy=False, lam="fixed", lam_fixed=0.0, main_share="support"),
}


def preset(name: str, **kw) -> SeamConfig:
    return SeamConfig(**{**PRESETS[name], **kw})


SHAPLEY_FACTORS = ("W", "A", "H", "L")     # decision weights, continuous members, hierarchy, lambda learned


def shapley_config(on: tuple) -> SeamConfig:
    """Configuration of the pre-registered 2^4 design: on = (W, A, H, L) booleans; all on = SEAM-GP, all off =
    v3_evidence (evidence weights, lattice, flat, lambda fixed at its corner value 1). Lambda fixed means its corner
    value: 0 under decision weights (v3), 1 under evidence weights."""
    W, Am, H, L = on
    return SeamConfig(weights="decision" if W else "evidence", members="continuous" if Am else "lattice",
                      hierarchy=bool(H), lam="learned" if L else "fixed")


def cube_name(on: tuple) -> str:
    return "".join(f if b else f.lower() for f, b in zip(SHAPLEY_FACTORS, on))


# ================================================================================================ members
@dataclass
class MemberSet:
    """Members of Stage B. Main terms: options k_e with S draws each; held[e]: (k_e, S, n, N) held-out zero-shot means
    of the term for every held-out source; interaction terms: private / transfer. near / obs: (n, N) of the held-out
    sources. rows (R, m) / lp_rows: main-term option structures and their structural log prior; taus (nt, n_inter).
    inner(j) -> (dict e -> (k_e, S, n-1, N), list of (n-1, N) transfer means) for the nested lambda selection.
    lz_rows / lz_tau: log evidence; lz_loo_rows(j) / lz_loo_tau(j): without source j."""
    E: int
    main: list
    inter: list
    S: int
    held: dict
    MT: list
    near: np.ndarray
    obs: np.ndarray
    rows: np.ndarray
    lp_rows: np.ndarray
    taus: np.ndarray
    lz_main: dict
    lz_tr: list
    lz_pv: list
    lz_main_loo: dict | None
    lz_tr_loo: list | None
    lz_pv_loo: list | None
    inner: object | None
    names: list
    ws: list
    vs: list
    priv: list
    draw_names: bool = False
    info: dict = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.near)

    @property
    def K(self) -> int:
        return len(self.rows) * len(self.taus) * self.S

    def lprior(self) -> np.ndarray:
        """(K,) structural log prior in member order (r, t, s)."""
        nt = len(self.taus)
        lp = np.repeat(self.lp_rows, nt) + len(self.inter) * np.log(0.5)
        return np.repeat(lp, self.S) - np.log(self.S) if self.S > 1 else lp

    def _lz(self, lz_main, lz_tr, lz_pv) -> np.ndarray:
        lm = sum(lz_main[e][self.rows[:, i]] for i, e in enumerate(self.main)) if self.main else np.zeros(len(self.rows))
        lt = np.zeros(len(self.taus))
        for k in range(len(self.inter)):
            lt = lt + np.where(self.taus[:, k] == 1, lz_tr[k], lz_pv[k])
        out = (lm[:, None] + lt[None, :]).reshape(-1)
        return np.repeat(out, self.S) if self.S > 1 else out

    def logZ(self) -> np.ndarray:
        return self._lz(self.lz_main, self.lz_tr, self.lz_pv)

    def logZ_loo(self, j: int) -> np.ndarray:
        return self._lz({e: v[:, j] for e, v in self.lz_main_loo.items()}, [x[j] for x in self.lz_tr_loo],
                        [x[j] for x in self.lz_pv_loo])

    def Mtau(self, MT=None, n=None) -> np.ndarray:
        MT = self.MT if MT is None else MT
        n = self.n if n is None else n
        if self.inter:
            return np.einsum("ti,ink->tnk", self.taus, np.stack(MT))
        return np.zeros((1, n, self.near.shape[1]))


def member_losses(held: dict, main: list, rows: np.ndarray, Mtau: np.ndarray, near, obs, cap: float, S: int,
                  chunk: float = 2e7) -> np.ndarray:
    """Summed normalised walk loss over the held-out sources for every member (R, nt, S) -> flattened (K,) in member
    order; for S = 1 the arithmetic is v3's decision_weights loop."""
    R, nt = len(rows), len(Mtau)
    loss = np.empty((R, nt, S))
    per = max(1, int(chunk // max(1, nt * near.size)))
    for s in range(S):
        for i0 in range(0, R, per):
            rr = rows[i0:i0 + per]
            base = np.zeros((len(rr),) + near.shape)
            for i, e in enumerate(main):
                base = base + held[e][rr[:, i], s]
            wk = A.walk_steps(base[:, None] + Mtau[None], near, obs, cap)
            loss[i0:i0 + per, :, s] = ((wk - 1.0) / (cap - 1.0)).sum(-1)
    return loss.reshape(-1)


def gibbs(lprior: np.ndarray, logZ: np.ndarray, loss: np.ndarray, lam: float, eta: float) -> np.ndarray:
    """log rho = log pi_s + lam log Z - eta L (normalised). lam = 0 is gibbs_weights(lprior, loss, eta) exactly;
    eta = 0, lam = 1 is the evidence posterior."""
    if lam == 0.0:
        return A.gibbs_weights(lprior, loss, eta)
    if eta == 0.0:
        return A.gibbs_weights(lprior, -(lam * logZ), 1.0) if lam != 1.0 else A.gibbs_weights(lprior, -logZ, 1.0)
    lw = lprior + lam * logZ - eta * loss
    return lw - logsumexp(lw)


def _marginals(ms: MemberSet, lw: np.ndarray):
    """Per main term (k_e, S) and per interaction P(transfer) marginals of the member weights."""
    R, nt, S = len(ms.rows), len(ms.taus), ms.S
    P = np.exp(lw - lw.max()).reshape(R, nt, S)
    P = P / P.sum()
    pm = P.sum(1)                                              # (R, S)
    out = {}
    for i, e in enumerate(ms.main):
        k = ms.held[e].shape[0]
        acc = np.zeros((k, S))
        np.add.at(acc, ms.rows[:, i], pm)
        out[e] = acc
    pt = P.sum((0, 2))                                         # (nt,)
    ptr = [float(pt @ ms.taus[:, k]) for k in range(len(ms.inter))]
    return out, ptr


def mixture_mean_heldout(ms: MemberSet, lw: np.ndarray, j: int) -> np.ndarray:
    """Mixture zero-shot mean of the member posterior for held-out source j (outer LOSO means)."""
    marg, ptr = _marginals(ms, lw)
    m = np.zeros(ms.near.shape[1])
    for e in ms.main:
        m = m + np.einsum("ks,ksn->n", marg[e], ms.held[e][:, :, j])
    for k in range(len(ms.inter)):
        m = m + ptr[k] * ms.MT[k][j]
    return m


def weights_for(ms: MemberSet, loss: np.ndarray, cfg: SeamConfig, lam: float) -> tuple:
    eta = (A.eta_rule(ms.K, ms.n) * cfg.eta_scale) if cfg.weights == "decision" else 0.0
    lw = gibbs(ms.lprior(), ms.logZ() if lam != 0.0 else None, loss, lam, eta)
    if cfg.select == "map":
        i = int(np.argmax(lw))
        lw = np.full_like(lw, -np.inf)
        lw[i] = 0.0
    return lw, eta


def select_lambda(ms: MemberSet, cfgs: dict, cap: float) -> dict:
    """Nested leave-one-source-out choice of lambda (§3.3, B2) for one or several configurations sharing the member
    set (the inner replays are computed once). For every outer source j: inner losses from replays on the C - 2 other
    sources (ms.inner), inner evidence without j, the Gibbs posterior for every lambda in the configuration's grid, its
    mixture mean for j (outer LOSO means) and the walk on j. The default (cfg.default_lambda()) is kept unless another
    value is better by >= cfg.lam_tol steps (spec risk 4). cfgs: name -> SeamConfig; returns name -> report."""
    n = ms.n
    lpr = ms.lprior()
    K = ms.K
    walks = {k: np.zeros((len(c.lam_grid), n)) for k, c in cfgs.items()}
    for j in range(n):
        inner_held, inner_MT = ms.inner(j)
        keep = [i for i in range(n) if i != j]
        Mt = ms.Mtau(inner_MT, n - 1)
        L = member_losses(inner_held, ms.main, ms.rows, Mt, ms.near[keep], ms.obs[keep], cap, ms.S)
        lz = ms.logZ_loo(j)
        for name, c in cfgs.items():
            eta = (A.eta_rule(K, n - 1) * c.eta_scale) if c.weights == "decision" else 0.0
            for gi, lam in enumerate(c.lam_grid):
                lw = gibbs(lpr, lz, L, lam, eta)
                m = mixture_mean_heldout(ms, lw, j)
                walks[name][gi, j] = float(A.walk_steps(m, ms.near[j], ms.obs[j], cap))
    out = {}
    for name, c in cfgs.items():
        grid = tuple(c.lam_grid)
        score = walks[name].mean(1)
        d0 = c.default_lambda()
        i0 = grid.index(d0) if d0 in grid else 0
        ib = int(np.argmin(score))
        chosen = grid[ib] if score[ib] <= score[i0] - c.lam_tol else grid[i0]
        out[name] = {"lambda": float(chosen), "scores": dict(zip(map(float, grid), map(float, score))),
                     "default": float(d0)}
    return out


def plan_from(ms: MemberSet, lw: np.ndarray, cap: int) -> A.StructurePlan:
    """Stage-2 StructurePlan from the top `cap` members. S = 1: every option of a main term (v3's plan, exactly);
    S > 1: the (option, draw) pairs used by the kept members."""
    R, nt, S = len(ms.rows), len(ms.taus), ms.S
    order = np.argsort(-lw, kind="stable")[:cap]
    r_idx, rem = np.divmod(order, nt * S)
    t_idx, s_idx = np.divmod(rem, S)
    E = ms.E
    grid = np.zeros((len(order), E), int)
    names, ws, vs, priv = list(ms.names), list(ms.ws), list(ms.vs), list(ms.priv)
    for i, e in enumerate(ms.main):
        if S == 1:
            grid[:, e] = ms.rows[r_idx, i]
            continue
        pairs = list(dict.fromkeys(zip(ms.rows[r_idx, i].tolist(), s_idx.tolist())))
        pv = ms.priv[e]
        if (pv, 0) not in pairs:
            pairs.append((pv, 0))
        pos = {p: k for k, p in enumerate(pairs)}
        Wd, Vd = ms.ws[e], ms.vs[e]                              # (k, S, C), (k, S)
        names[e] = [f"{ms.names[e][o]}|{s}" for o, s in pairs]
        ws[e] = np.stack([Wd[o, min(s, Wd.shape[1] - 1)] for o, s in pairs])
        vs[e] = np.array([Vd[o, min(s, Vd.shape[1] - 1)] for o, s in pairs])
        priv[e] = pos[(pv, 0)]
        grid[:, e] = [pos[(o, s)] for o, s in zip(ms.rows[r_idx, i].tolist(), s_idx.tolist())]
    for k, e in enumerate(ms.inter):
        grid[:, e] = ms.taus[t_idx, k]
    return A.StructurePlan(names, ws, vs, priv, grid, lw[order] - logsumexp(lw[order]))


# ------------------------------------------------------------------------------------------------ continuous members
def _loo_means(Ainv: np.ndarray, PY: np.ndarray) -> np.ndarray:
    """Held-out conditional means of every source from the others: PY - (A PY) / diag(A), A = T^-1 (S, C, C)."""
    AP = Ainv @ PY
    dg = np.diagonal(Ainv, axis1=1, axis2=2)
    return PY[None] - AP / dg[:, :, None]


def _downdate(Ainv: np.ndarray, j: int) -> np.ndarray:
    """(T_{-j,-j})^-1 from T^-1 (S, C, C) by the Schur complement."""
    keep = [i for i in range(Ainv.shape[1]) if i != j]
    Akk = Ainv[:, keep][:, :, keep]
    a = Ainv[:, keep, j]
    return Akk - a[:, :, None] * a[:, None, :] / Ainv[:, j, j][:, None, None]


def _lik_loo(md: Mode, W: np.ndarray, d: int, j: int, Ts_logdet: float | None = None) -> float:
    """l(theta_hat) on the sources without j (fixed theta)."""
    C = W.shape[0]
    keep = [i for i in range(C) if i != j]
    Wk = W[np.ix_(keep, keep)]
    if md.kind == "private":
        return -((C - 1) * d / 2) * math.log(max(float(np.trace(Wk)), 1e-300))
    A0 = md.Ainv[0]
    Ak = _downdate(A0[None], j)[0]
    sign, ld = np.linalg.slogdet(Ak)
    Q = max(float(np.trace(Ak @ Wk)), 1e-300)
    return -(d / 2) * (-ld) - ((C - 1) * d / 2) * math.log(Q)


def continuous_members(basis: A.AnovaBasis, opts: list, Y_src: np.ndarray, cfg: SeamConfig, standardise: str = "sd",
                       main_private: bool = True) -> MemberSet:
    """Members from Stage-A options (fixed-theta LOSO)."""
    Ys_all, _, _ = A.prepare_sources(Y_src, basis, how=standardise)
    C = len(Ys_all)
    near = np.zeros((C, basis.N), bool)
    obs = np.zeros((C, basis.N), bool)
    for j in range(C):
        y = np.asarray(Y_src[j], float)
        o = ~np.isnan(y)
        mx = np.nanmax(y)
        obs[j] = o
        near[j] = o & (np.where(o, y, -np.inf) >= 0.95 * mx)
    E = len(opts)
    main = [e for e in range(E) if opts[e].term.kind == "main"]
    inter = [e for e in range(E) if opts[e].term.kind != "main"]
    S = cfg.draws
    held, lz_main, lz_loo, lp_main = {}, {}, {}, []
    names, ws, vs, priv = [None] * E, [None] * E, [None] * E, [None] * E
    Ainvs = {}
    for e in main:
        o = opts[e]
        PY = o.PY
        k = len(o.modes)
        H = np.zeros((k, S, C, basis.N))
        Ai = np.zeros((k, S, C, C))
        Wd = np.zeros((k, S, C))
        Vd = np.zeros((k, S))
        for mi, md in enumerate(o.modes):
            nd = len(md.Ainv)
            sel = np.minimum(np.arange(S), nd - 1)
            Ai[mi] = md.Ainv[sel]
            H[mi] = _loo_means(md.Ainv, PY)[sel]
            if md.w is not None:
                Wd[mi] = md.w[np.minimum(np.arange(S), len(md.w) - 1)]
                Vd[mi] = md.v[np.minimum(np.arange(S), len(md.v) - 1)]
        held[e], Ainvs[e] = H, Ai
        lz_main[e] = o.logZ.copy()
        lz_loo[e] = np.array([[o.logZ[mi] - md.lik + _lik_loo(md, o.W, o.term.d, j) for j in range(C)]
                              for mi, md in enumerate(o.modes)])
        names[e], ws[e], vs[e], priv[e] = o.names, Wd, Vd, o.priv
        lp_main.append(o.log_pi)
    # interactions: transfer = p_A-weighted (non-private) average of the draws' kriging
    MT, lz_tr, lz_pv, lz_tr_loo, lz_pv_loo, tr_parts = [], [], [], [], [], []
    for e in inter:
        o = opts[e]
        lpost = o.log_post()
        pv = np.array([m.kind == "private" for m in o.modes])
        p = np.where(pv, 0.0, np.exp(lpost))
        p = p / p.sum() if p.sum() > 0 else np.where(pv, 0.0, 1.0) / max((~pv).sum(), 1)
        mt = np.zeros((C, basis.N))
        parts = []
        for mi, md in enumerate(o.modes):
            if pv[mi] or p[mi] <= 0:
                continue
            nd = len(md.Ainv)
            mt = mt + p[mi] * _loo_means(md.Ainv, o.PY).mean(0)
            parts.append((p[mi] / nd, md.Ainv, o.PY))
        tr_parts.append(parts)
        MT.append(mt)
        lpn = np.where(pv, -np.inf, o.log_pi)
        lz_tr.append(float(logsumexp(lpn + o.logZ) - logsumexp(lpn)))
        lz_pv.append(float(o.logZ[pv][0]))
        lzl = np.array([[o.logZ[mi] - md.lik + _lik_loo(md, o.W, o.term.d, j) for j in range(C)]
                        for mi, md in enumerate(o.modes)])
        lz_tr_loo.append(np.array([float(logsumexp(lpn + lzl[:, j]) - logsumexp(lpn)) for j in range(C)]))
        lz_pv_loo.append(lzl[pv][0])
        ip = int(np.where(pv)[0][0])
        wt = sum(p[mi] * md.w_bar for mi, md in enumerate(o.modes) if not pv[mi])
        vt = float(sum(p[mi] * md.v_bar for mi, md in enumerate(o.modes) if not pv[mi]) +
                   sum(p[mi] * float((((md.w_bar - wt) @ o.PY) ** 2).sum()) / o.term.d
                       for mi, md in enumerate(o.modes) if not pv[mi]))
        names[e], ws[e], vs[e], priv[e] = ["private", "transfer"], np.stack([np.zeros_like(wt), wt]), \
            np.array([o.modes[ip].v_bar, vt]), 0
    cfgA = A.ARCConfig(main_share="none", main_private=main_private)
    fake = [[SimpleNamespace(private=(m.kind == "private"), name=m.name) for m in opts[e].modes] for e in main]
    rows, lp_rows = A.main_structures(cfgA, fake, lp_main) if main else (np.zeros((1, 0), int), np.zeros(1))
    taus = np.array(list(itertools.product([0, 1], repeat=len(inter))), int).reshape(2 ** len(inter), len(inter))

    def inner(j):
        keep = [i for i in range(C) if i != j]
        ih = {}
        for e in main:
            Ai = Ainvs[e]                                         # (k, S, C, C)
            k = Ai.shape[0]
            PY = opts[e].PY[keep]
            out = np.zeros((k, S, C - 1, basis.N))
            for mi in range(k):
                nd = len(opts[e].modes[mi].Ainv)
                Ad = _downdate(opts[e].modes[mi].Ainv, j)
                lm = _loo_means(Ad, PY)
                out[mi] = lm[np.minimum(np.arange(S), nd - 1)]
            ih[e] = out
        imt = []
        for k_, e in enumerate(inter):
            PY = opts[e].PY[keep]
            mt = np.zeros((C - 1, basis.N))
            for wgt, Ai, _ in tr_parts[k_]:
                mt = mt + wgt * _loo_means(_downdate(Ai, j), PY).sum(0)
            imt.append(mt)
        return ih, imt
    ms = MemberSet(E, main, inter, S, held, MT, near, obs, rows, lp_rows, taus, lz_main, lz_tr, lz_pv, lz_loo,
                   lz_tr_loo, lz_pv_loo, inner, names, ws, vs, priv, True)
    return ms


# ------------------------------------------------------------------------------------------------ lattice members
def _node_term_fit(term: A.Term, hyps: list, W: np.ndarray, D: A.Dictionary, C: int, log_prior: np.ndarray,
                   alpha=None, pi_min: float = 0.1):
    """arcgp.term_fit with a Dirichlet(alpha) node prior (hierarchy on the lattice); alpha None = uniform nodes, which
    is term_fit itself. Returns the TermFit and, per hypothesis, the node log weights and source precisions."""
    if alpha is None:
        f = A.term_fit(term, hyps, W, D, C, log_prior)
        return f, None
    d = term.d
    has_t = D.n > C
    G_SS = D.G[:, :C, :C]
    G_St = D.G[:, :C, C] if has_t else None
    dof = max(C * d - 2, 1)
    trW = float(np.trace(W))
    log_ev, s2h, node_post, wbar, vbar = [], [], [], [], []
    for h in hyps:
        T, k = A._hyp_nodes(h, D.names, G_SS, G_St)
        lpn = _node_logprior(h, alpha, pi_min)
        L = np.linalg.cholesky(T)
        logdet = 2 * np.log(np.diagonal(L, axis1=1, axis2=2)).sum(1)
        rhs = W[None].repeat(len(T), 0) if k is None else np.concatenate([np.broadcast_to(W, (len(T), C, C)),
                                                                          k[:, :, None]], 2)
        X = np.linalg.solve(T, rhs)
        Q = np.maximum(np.trace(X[:, :, :C], axis1=1, axis2=2), 1e-300)
        s2 = Q / dof
        ell = -(d / 2) * logdet - (C * d / 2) * np.log(Q)
        lev = float(logsumexp(ell + lpn))
        om = np.exp(ell + lpn - logsumexp(ell + lpn))
        log_ev.append(lev)
        node_post.append(om)
        s2h.append(float(om @ s2))
        if has_t:
            w = X[:, :, C]
            v = s2 * (1 - np.einsum("nc,nc->n", k, w))
            wb = om @ w
            dw = w - wb
            spread = np.einsum("nc,cd,nd->n", dw, W, dw) / d
            wbar.append(wb)
            vbar.append(float(om @ np.maximum(v, 0.0) + om @ spread))
    if has_t:
        for i, h in enumerate(hyps):
            if h.private:
                wbar[i] = np.zeros(C)
                vbar[i] = trW / dof
    log_ev = np.array(log_ev)
    lp = log_prior + log_ev
    log_post = lp - logsumexp(lp)
    return A.TermFit(term, hyps, log_ev, np.asarray(log_prior, float), log_post,
                     np.array(wbar) if has_t else None, np.array(vbar) if has_t else None, np.array(s2h), node_post,
                     trW / C), True


def _node_logprior(h: A.Hypothesis, alpha, pi_min: float = 0.1, step: float = 0.1) -> np.ndarray:
    """Normalised log prior over a hypothesis' simplex nodes under the hierarchy: Dirichlet(alpha) density of the
    aggregated shares (pi_0, sum of the named kernels, pi_I), each with a half-step continuity correction (a node
    stands for a grid cell of width `step`), uniform split among the named kernels; private: one node."""
    nodes = h.nodes
    if len(nodes) == 1:
        return np.zeros(1)
    aU, aX, aI = alpha
    p0, pI = nodes[:, 0], nodes[:, -1]
    eps = step / 2
    if nodes.shape[1] == 2:
        lp = (aU - 1) * np.log(p0 + eps) + (aI - 1) * np.log(pI + eps)
    else:
        pX = nodes[:, 1:-1].sum(1)
        lp = (aU - 1) * np.log(p0 + eps) + (aX - 1) * np.log(pX + eps) + (aI - 1) * np.log(pI + eps)
    return lp - logsumexp(lp)


def lattice_fit(basis: A.AnovaBasis, Y_src: np.ndarray, dictionary: A.Dictionary, alpha_of=None,
                arc_cfg: A.ARCConfig | None = None) -> SimpleNamespace:
    """Stage 1 of ARC-GP v3 on the support lattice (ARCGP.fit without votes), optionally with Dirichlet node priors
    (alpha_of(kind)); alpha_of None reproduces ARCGP.fit's fits exactly."""
    cfg = arc_cfg or A.preset("v3")
    Ys, sigma, keep = A.prepare_sources(Y_src, basis, how=cfg.standardise)
    C = len(Ys)
    fits, PY = [], []
    for term in basis.terms:
        P = basis.project(Ys, term)
        W = P @ P.T
        hyps = A.support_lattice(term, dictionary, cfg.step, cfg.pi_min, cfg.use_sim, cfg.max_support)
        lp = A.lattice_log_prior(hyps, None, 0.0, cfg.prior)
        al = alpha_of(term.kind) if alpha_of else None
        fits.append(_node_term_fit(term, hyps, W, dictionary, C, lp, al)[0])
        PY.append(P)
    return SimpleNamespace(cfg=cfg, fits=fits, PY=PY, sigma=sigma, C=C, dictionary=dictionary, Ys=Ys)


def nested_loso_np(Y_src: np.ndarray, basis: A.AnovaBasis, dictionary: A.Dictionary, arc_cfg: A.ARCConfig,
                   alpha_of=None) -> list:
    """arcgp.nested_loso with optional Dirichlet node priors (alpha_of(kind) -> alpha or None) that also keeps the
    node posteriors and per-hypothesis log evidence for the nested lambda selection."""
    Ys_all, _, _ = A.prepare_sources(Y_src, basis, how=arc_cfg.standardise)
    C = len(Ys_all)
    out = []
    for j in range(C):
        inner = [i for i in range(C) if i != j]
        Ys = np.delete(Ys_all, j, 0)
        Dt = dictionary.restrict(inner, j)
        y = np.asarray(Y_src[j], float)
        obs = ~np.isnan(y)
        mx = np.nanmax(y)
        near = obs & (np.where(obs, y, -np.inf) >= 0.95 * mx)
        rec = {"j": j, "z": Ys_all[j], "obs": obs, "near": near, "terms": [], "D": Dt}
        for term in basis.terms:
            PYs = basis.project(Ys, term)
            W = PYs @ PYs.T
            H, lp = A._hyps_and_prior(term, Dt, arc_cfg)
            al = alpha_of(term.kind) if alpha_of else None
            f = _node_term_fit(term, H, W, Dt, C - 1, lp, al)[0]
            rec["terms"].append({"name": term.name, "kind": term.kind, "d": term.d, "hyps": H,
                                 "names": [h.name for h in H], "post": np.exp(f.log_post), "w": f.w_bar, "PY": PYs,
                                 "v": f.v_bar, "vp": float(np.trace(W)) / max((C - 1) * term.d - 2, 1),
                                 "log_ev": f.log_ev, "log_prior": f.log_prior, "node_post": f.node_post, "W": W,
                                 "al": al})
        out.append(rec)
    return out


def lattice_members(arc: A.ARCGP, held: list, walk_cap: float, alpha_of=None) -> MemberSet:
    """v3's member set (arcgp.decision_weights' enumeration and LOSO means) as a MemberSet, S = 1, plus the fixed-node
    inner replays and leave-one-out evidence for the nested lambda selection. `arc` is fitted with preset('v3')
    (optionally main_share = 'support'); held from nested_loso_np (same values as arcgp.nested_loso when alpha_of is
    None)."""
    cfg, fits = arc.cfg, arc.fits
    E = len(fits)
    main = [e for e in range(E) if fits[e].term.kind == "main"]
    inter = [e for e in range(E) if fits[e].term.kind != "main" and cfg.terms != "main"]
    n = len(held)
    near = np.stack([r["near"] for r in held])
    obs = np.stack([r["obs"] for r in held])
    idxs = {}
    MU = {}
    for e in main:
        cols, ii = [], []
        for r in held:
            t = r["terms"][e]
            idx = A._align(fits[e].hyps, t["names"])
            ii.append(idx)
            cols.append((t["w"] @ t["PY"])[idx])
        MU[e] = np.stack(cols, 1)[:, None]                          # (H, 1, n, N)
        idxs[e] = ii
    MT = [np.stack([A._bma(r["terms"][e], nonprivate=True)[0] for r in held]) for e in inter]
    taus = np.array(list(itertools.product([0, 1], repeat=len(inter))), int).reshape(2 ** len(inter), len(inter))
    rows, lp_rows = A.main_structures(cfg, [fits[e].hyps for e in main], [fits[e].log_prior for e in main])
    lz_main = {e: fits[e].log_ev.copy() for e in main}
    lz_tr, lz_pv = [], []
    for e in inter:
        f = fits[e]
        pv = np.array([h.private for h in f.hyps])
        lpn = np.where(pv, -np.inf, f.log_prior)
        lz_tr.append(float(logsumexp(lpn + f.log_ev) - logsumexp(lpn)))
        lz_pv.append(float(f.log_ev[pv][0]))
    # leave-one-out evidence: the held-out refits' evidence (aligned)
    lz_main_loo = {e: np.stack([held[j]["terms"][e]["log_ev"][idxs[e][j]] for j in range(n)], 1) for e in main}
    lz_tr_loo, lz_pv_loo = [], []
    for e in inter:
        a1, a0 = [], []
        for j in range(n):
            t = held[j]["terms"][e]
            pv = np.array([nm == "private" for nm in t["names"]])
            lpn = np.where(pv, -np.inf, t["log_prior"])
            a1.append(float(logsumexp(lpn + t["log_ev"]) - logsumexp(lpn)))
            a0.append(float(t["log_ev"][pv][0]))
        lz_tr_loo.append(np.array(a1))
        lz_pv_loo.append(np.array(a0))
    # Stage-2 options (as decision_weights)
    names, ws, vs, priv = [None] * E, [None] * E, [None] * E, [None] * E
    for e in main:
        f = fits[e]
        names[e] = [h.name for h in f.hyps]
        ws[e], vs[e] = f.w_bar, f.v_bar
        priv[e] = next(j for j, h in enumerate(f.hyps) if h.private)
    for e in range(E):
        if e in main:
            continue
        f = fits[e]
        pv = np.array([h.private for h in f.hyps])
        ip = int(np.where(pv)[0][0])
        p = np.where(pv, 0.0, np.exp(f.log_post))
        p = p / p.sum() if p.sum() > 0 else np.where(pv, 0.0, 1.0) / (~pv).sum()
        wt = p @ f.w_bar
        PY = arc.PY[e]
        vt = float(p @ f.v_bar + p @ (((f.w_bar - wt) @ PY) ** 2).sum(1) / f.term.d)
        names[e], ws[e], vs[e], priv[e] = ["private", "transfer"], np.stack([np.zeros_like(wt), wt]), \
            np.array([f.v_bar[ip], vt]), 0

    def inner(j):
        """Fixed-node inner replays: the outer fit for held-out j (sources -j) with its node posterior; inner
        held-out means for every other source i by the Schur downdate of each node's precision."""
        rec = held[j]
        ih = {}
        Dt = rec["D"]
        Cm = n - 1
        for e in main:
            t = rec["terms"][e]
            idx = idxs[e][j]
            PY = t["PY"]                                                 # (n-1, N)
            G_SS = Dt.G[:, :Cm, :Cm]
            outs = []
            for h, om in zip(t["hyps"], t["node_post"]):
                if h.private:
                    outs.append(np.zeros((Cm, PY.shape[1])))
                    continue
                T, _ = A._hyp_nodes(h, Dt.names, G_SS, None)
                Ai = np.linalg.inv(T)
                outs.append(np.einsum("n,nck->ck", om, _loo_means(Ai, PY)))
            ih[e] = np.stack(outs)[idx][:, None]                         # (H, 1, n-1, N)
        imt = []
        for e in inter:
            t = rec["terms"][e]
            PY = t["PY"]
            G_SS = Dt.G[:, :Cm, :Cm]
            p = t["post"].copy()
            p = np.where([nm == "private" for nm in t["names"]], 0.0, p)
            if p.sum() <= 0:
                p = np.where([nm == "private" for nm in t["names"]], 0.0, 1.0)
            p = p / p.sum()
            mt = np.zeros((Cm, PY.shape[1]))
            for h, om, ph in zip(t["hyps"], t["node_post"], p):
                if ph <= 0 or h.private:
                    continue
                T, _ = A._hyp_nodes(h, Dt.names, G_SS, None)
                mt = mt + ph * np.einsum("n,nck->ck", om, _loo_means(np.linalg.inv(T), PY))
            imt.append(mt)
        return ih, imt
    return MemberSet(E, main, inter, 1, MU, MT, near, obs, rows, lp_rows, taus, lz_main, lz_tr, lz_pv, lz_main_loo,
                     lz_tr_loo, lz_pv_loo, inner, names, ws, vs, priv, False)


# ------------------------------------------------------------------------------------------------ RGPE corner
def rgpe_members(basis: A.AnovaBasis, Y_src: np.ndarray, standardise: str = "sd") -> dict:
    """RGPE-style corner (§2.6): one tied term, nugget limit -- member c predicts every term of a new task by source c
    alone (kriging weights e_c) -- and hard (eta -> inf) Gibbs weights on the LOSO walk loss over the other sources.
    Returns the members' held-out walk losses and the chosen source (ties: lowest index)."""
    Ys, _, _ = A.prepare_sources(Y_src, basis, how=standardise)
    C = len(Ys)
    loss = np.zeros(C)
    for c in range(C):
        for j in range(C):
            if j == c:
                continue
            y = np.asarray(Y_src[j], float)
            o = ~np.isnan(y)
            near = o & (np.where(o, y, -np.inf) >= 0.95 * np.nanmax(y))
            loss[c] += float(A.walk_steps(Ys[c], near, o))
        loss[c] /= max(C - 1, 1)
    lw = A.gibbs_weights(np.zeros(C), loss, float("inf"))
    return {"loss": loss, "log_w": lw, "chosen": int(np.argmax(lw))}


# ================================================================================================ stage 2 adapter
class StageTwoSource:
    """The minimal source object TargetModel needs (terms, projections, scale, config)."""

    def __init__(self, basis: A.AnovaBasis, cfg: A.ARCConfig, PY: list, sigma: np.ndarray):
        self.basis, self.cfg, self.PY, self.sigma = basis, cfg, PY, np.asarray(sigma, float)
        self.fits = [SimpleNamespace(term=t) for t in basis.terms]
        self.C = PY[0].shape[0] if PY else 0
        self.has_target = True

    def beta_bar(self) -> float:
        return float(np.mean(self.sigma)) if self.sigma.size else 1.0


# ================================================================================================ contextual GP corner
def kx_term_eigen(basis: A.AnovaBasis, ell) -> np.ndarray:
    """Eigenvalue of the exponentiated-Hamming kernel exp(-sum_f [x_f != x'_f] / ell_f) on each ANOVA term (m <= 3)."""
    ell = np.asarray(ell, float)
    out = []
    for t in basis.terms:
        assert len(t.parts) == 1, "contextual corner implemented for m <= 3"
        lam = 1.0
        for f, L in enumerate(basis.shape):
            c = math.exp(-1.0 / ell[f])
            lam *= (1 - c) if f in t.parts[0] else (1 - c + L * c)
        out.append(lam)
    return np.array(out)


def contextual_corner(basis: A.AnovaBasis, G: np.ndarray, theta, ell, sigma2: float, Ys: np.ndarray) -> np.ndarray:
    """The contextual GP (k_z (x) k_x + sigma^2 I, k_z = sum_b theta_b G_b) as a SEAM-GP corner: every term has the
    same context kernel (omega -> 0, tied shares) with frozen components G_b and a per-term nugget sigma^2 / lambda_e,
    T_e = (lambda_e K_z + sigma^2 I) / (lambda_e diag + sigma^2). Returns the zero-shot mean of the target (row C of G)
    on the grid by SEAM-GP's per-term kriging; equal to ContextualGP.zero_shot()[0] (tests)."""
    C = Ys.shape[0]
    th = np.asarray(theta, float)
    Kz = np.einsum("b,bij->ij", th, G)
    lam = kx_term_eigen(basis, ell)
    m = np.zeros(basis.N)
    for e, t in enumerate(basis.terms):
        dg = lam[e] * Kz[0, 0] + sigma2
        T = (lam[e] * Kz + sigma2 * np.eye(len(Kz))) / dg
        k = lam[e] * Kz[:C, C] / dg
        w = np.linalg.solve(T[:C, :C], k)
        m = m + w @ basis.project(Ys, t)
    return m


# ================================================================================================ zero sources
def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


HEREDITY_DEFAULT = {"a0": 0.0, "a1": 0.5, "kh": 1.0, "kd": 0.5, "b_pair": -1.0, "b_rem": -1.5, "conc": 4.0}


def heredity_mean(terms: list, tau: np.ndarray, hyp: dict, d: dict | None = None) -> np.ndarray:
    """E[rho] under the effect-heredity law (§2.5). terms: list of factor-index tuples (main (f,), pair (f, g),
    remainder (0..m-1) marked by len > 2 or the key 'rem'); tau: (m,) factor sizes; d: term -> degrees of freedom."""
    tau = np.maximum(np.asarray(tau, float), 1e-6)
    m = len(tau)
    out = []
    for t in terms:
        if len(t) == 1:
            f = t[0]
            out.append(tau[f] * _sigmoid(hyp["a0"] + hyp["a1"] * math.log(tau[f])))
        elif len(t) == 2:
            dd = (d or {}).get(t, 1.0)
            out.append((tau[t[0]] * tau[t[1]]) ** hyp["kh"] * dd ** hyp["kd"] * math.exp(hyp["b_pair"]))
        else:
            dd = (d or {}).get(t, 1.0)
            out.append(float(np.prod(tau)) ** (hyp["kh"] / max(m - 1, 1)) * dd ** hyp["kd"] * math.exp(hyp["b_rem"]))
    v = np.maximum(np.array(out), 1e-12)
    return v / v.sum()


def share_grid(terms: list, m: int, hyp: dict, n: int = 48, seed: int = 0, d: dict | None = None,
               tau_conc: float = 1.0) -> np.ndarray:
    """n share vectors rho ~ Dir(conc E[rho | tau]) with tau ~ Dir(tau_conc 1_m) marginalised (common random numbers
    by seed)."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        tau = rng.dirichlet(np.full(m, tau_conc)) if m > 1 else np.ones(1)
        mu = heredity_mean(terms, tau, hyp, d)
        out.append(rng.dirichlet(np.maximum(hyp["conc"] * mu, 1e-3)))
    return np.array(out)


def zero_source_plan(basis: A.AnovaBasis, grid: np.ndarray, logp: np.ndarray | None = None) -> A.StructurePlan:
    """C = 0 StructurePlan (§3.7 seam_zero_source): structure s uses share point s in every term; w = 0 (no sources),
    v_e = rho_e N / d_e (standardised units: the grid's total effect variance is 1 per cell)."""
    E = len(basis.terms)
    G = len(grid)
    names = [[f"rho{s}" for s in range(G)] for _ in range(E)]
    ws = [np.zeros((G, 0)) for _ in range(E)]
    vs = [np.maximum(grid[:, e] * basis.N / basis.terms[e].d, 1e-12) for e in range(E)]
    lp = np.full(G, -math.log(G)) if logp is None else np.asarray(logp, float)
    priv = [0] * E
    return A.StructurePlan(names, ws, vs, priv, np.repeat(np.arange(G)[:, None], E, 1), lp - logsumexp(lp))

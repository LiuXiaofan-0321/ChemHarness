"""ARC-GP: ANOVA-term, Attribute-Routed Coregionalisation.

Specification: research/algo_brainstorm/SYNTHESIS.md, Section 1 (model, inference, acquisition, defaults).

Model
-----
Campaigns c (sources: fully measured) and a target t share a categorical full-factorial grid X (N cells, m factors).
The response is a multi-task GP whose latent processes are the orthogonal ANOVA terms e of the grid:

    k((c, x), (c', x')) = sum_e K^(e)(c, c') P_e(x, x'),
    K^(e) = s_e^2 sum_{b in supp(h_e)} pi_{e,b} G_b(z_c, z_c'),

with P_e the orthogonal projector onto term e, {G_b} a fixed dictionary of unit-diagonal PSD context kernels
(universal '0' = 11^T, one attribute-match kernel 'a:<name>' per context attribute, fingerprint similarity 's',
identity 'I'), and h_e in H_e = {private, pool, route(a), sim} the latent support of term e:

    private  supp = {I}            pool  supp = {0, I}
    route(a) supp = {0, a, I}      sim   supp = {0, s, I}       (remainder term: private / pool / sim only)

pi_e lives on a fixed simplex grid (step 1/10; pi_I >= pi_min and the named element >= pi_min) with a uniform prior,
s_e^2 has a Jeffreys prior, and h_e has a prior that a language model may tilt (vote shares q_e, trust rho_e).

Inference
---------
Stage 1 (sources, closed form, factorised over terms; no MAP anywhere). With B_e the C x d_e coordinates of the
standardised sources in an orthonormal basis of term e and W_e = B_e B_e^T, for every grid node pi of hypothesis h:

    l(e,h,pi)  = -(d_e/2) log det T_pi - (C d_e/2) log tr(T_pi^-1 W_e)     (T_pi = sum_b pi_b G_b[S,S]; scale integrated)
    log p(B_e | h) = log mean_pi exp l(e,h,pi);   p(h | B_e) ∝ p(h) p(B_e | h)

and the kriging weights / residual variance of the target row, w_pi = T_pi^-1 k_pi, v_pi = s_hat^2 (1 - k_pi^T w_pi),
averaged over nodes (mixture mean and variance). Floors: p0(h_e) = (1 - eps1) p(h_e | B_e) + eps1 [h_e = private];
p0(S) = (1 - eps0) prod_e p0(h_e) + eps0 [S = all private].

Stage 2 (target, online). For every structure S in the pruned product set the target prior on the grid is
f ~ N(m_S, K_S), m_S = sum_e P_e Y^T w_bar_{h_e}, K_S = sum_e v_bar_{h_e} P_e (standardised units); observations are raw
yields y = mu_t + beta f + eps, eps ~ N(0, beta^2 s_t^2), mu_t ~ N(0, nu^2), beta on a 9-point log grid with a
log-normal prior. Posterior weights p(S, beta | y_O) are exact Gaussian evidences (intercept marginalised in closed
form); the posterior of g = mu_t + beta f at every cell is exact Gaussian conditioning.

Acquisition: NOP (near-optimum probability, default) = sum_{S,beta} p(S,beta|y) Phi((mu - q)/sd), q = 0.95 max mu_mix;
greedy (argmax mixture mean), EI-BMA (mixture expected improvement over the best observation), TS (sample S, beta,
then a joint posterior draw). First pick (no data): argmax of the prior mixture mean.

Only numpy / scipy. Everything is deterministic given the observations; ties are left to the caller.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field, replace

import numpy as np
from scipy.special import log_ndtr, logsumexp, ndtri
from scipy.stats import rankdata

LOG2PI = float(np.log(2 * np.pi))

__all__ = [
    "helmert", "Term", "AnovaBasis", "impute_additive", "prepare_sources", "attribute_kernel", "Dictionary",
    "build_dictionary", "Hypothesis", "simplex_nodes", "hypotheses_for", "two_attribute_hypotheses", "vote_shares", "default_trust",
    "hypothesis_log_prior", "TermFit", "term_fit", "ARCConfig", "ARCGP", "TargetModel", "Mixture",
    "acquire", "predictive_logpdf", "nop_scores", "greedy_scores", "ei_scores", "ts_scores", "fit_trust",
]


# ================================================================================================ ANOVA basis
def helmert(L: int) -> np.ndarray:
    """L x (L - 1) orthonormal Helmert contrasts (columns orthonormal and orthogonal to the ones vector)."""
    H = np.zeros((L, L - 1))
    for k in range(1, L):
        H[:k, k - 1] = 1.0
        H[k, k - 1] = -float(k)
        H[:, k - 1] /= np.sqrt(k * (k + 1.0))
    return H


@dataclass(frozen=True)
class Term:
    """One ANOVA term. parts: factor-index subsets whose projectors are summed (one subset, except that for m >= 4
    all subsets of size >= 3 are merged into a single 'remainder' term). kind: 'main' | 'pair' | 'remainder'."""
    parts: tuple
    kind: str
    name: str
    d: int


class AnovaBasis:
    """Orthogonal ANOVA decomposition of a full factorial with level counts `shape` (grid flattened in C order).

    Terms: main effects (|e| = 1), pairs (|e| = 2) and the remainder (e = [m]; for m = 2 the pair is the remainder,
    for m = 1 there is only the main effect). P_e y is computed by axis means; explicit projectors (Kronecker
    products) and orthonormal bases Phi_e (Helmert contrasts) are available for small grids and tests."""

    def __init__(self, shape, factor_names=None):
        self.shape = tuple(int(L) for L in shape)
        assert all(L >= 2 for L in self.shape), "every factor needs >= 2 levels"
        self.m = len(self.shape)
        self.N = int(np.prod(self.shape))
        self.factor_names = list(factor_names) if factor_names is not None else [f"f{i}" for i in range(self.m)]
        self.terms = self._make_terms()

    def _d(self, part) -> int:
        return int(np.prod([self.shape[f] - 1 for f in part]))

    def _make_terms(self):
        m, nm = self.m, self.factor_names
        terms = [Term(((f,),), "main", nm[f], self._d((f,))) for f in range(m)]
        if m == 2:
            terms.append(Term(((0, 1),), "remainder", f"{nm[0]} x {nm[1]}", self._d((0, 1))))
        elif m >= 3:
            for u in itertools.combinations(range(m), 2):
                terms.append(Term((u,), "pair", " x ".join(nm[f] for f in u), self._d(u)))
            rest = tuple(u for r in range(3, m + 1) for u in itertools.combinations(range(m), r))
            terms.append(Term(rest, "remainder", "remainder" if m > 3 else " x ".join(nm), sum(self._d(u) for u in rest)))
        return terms

    # ----------------------------------------------------------------------------------- projections
    def _project_part(self, Yt: np.ndarray, part) -> np.ndarray:
        out = Yt
        nb = Yt.ndim - self.m
        for f in range(self.m):
            mean_f = out.mean(axis=nb + f, keepdims=True)
            out = (out - mean_f) if f in part else np.broadcast_to(mean_f, out.shape)
        return np.array(out)

    def project(self, Y: np.ndarray, term: Term) -> np.ndarray:
        """P_e Y for Y of shape (..., N) (flat) or (..., *shape); returns the same shape."""
        Y = np.asarray(Y, float)
        flat = Y.shape[-1] == self.N and (self.m == 1 or Y.shape[-self.m:] != self.shape)
        Yt = Y.reshape(Y.shape[:-1] + self.shape) if flat else Y
        out = sum(self._project_part(Yt, p) for p in term.parts)
        return out.reshape(Y.shape)

    def projector(self, term: Term) -> np.ndarray:
        """Explicit N x N projector (Kronecker product of centring / averaging matrices)."""
        P = np.zeros((self.N, self.N))
        for part in term.parts:
            K = np.ones((1, 1))
            for f, L in enumerate(self.shape):
                J = np.full((L, L), 1.0 / L)
                K = np.kron(K, (np.eye(L) - J) if f in part else J)
            P += K
        return P

    def phi(self, term: Term) -> np.ndarray:
        """N x d_e orthonormal basis of term e (Helmert contrasts on the factors of e, normalised ones elsewhere)."""
        cols = []
        for part in term.parts:
            K = np.ones((1, 1))
            for f, L in enumerate(self.shape):
                K = np.kron(K, helmert(L) if f in part else np.full((L, 1), 1.0 / np.sqrt(L)))
            cols.append(K)
        return np.concatenate(cols, axis=1)


# ================================================================================================ preprocessing
def impute_additive(y: np.ndarray, basis: AnovaBasis, rounds: int = 10) -> np.ndarray:
    """Fill NaN cells of one campaign (flat, length N) with its additive (main-effects) fit, iterated `rounds` times
    starting from the campaign mean."""
    y = np.asarray(y, float).copy()
    miss = np.isnan(y)
    if not miss.any():
        return y
    y[miss] = np.nanmean(y)
    mains = [t for t in basis.terms if t.kind == "main"]
    for _ in range(rounds):
        fit = y.mean() + sum(basis.project(y, t) for t in mains)
        y[miss] = fit[miss]
    return y


def prepare_sources(Y: np.ndarray, basis: AnovaBasis, tol: float = 1e-9, how: str = "sd"):
    """Impute missing cells (additive fit), standardise each campaign; returns (Ys (C,N), sigma (C,), keep mask).
    how = 'sd': (y - mean) / sd (spec default); 'rank': Gaussian copula, Phi^-1((rank - 1/2) / N) with average ranks
    for ties, then centred and scaled to unit variance (spec ablation). sigma is always the raw-yield sd (it sets the
    target scale prior). Constant campaigns (sd < tol) are flagged keep = False and should be dropped as sources."""
    Y = np.atleast_2d(np.asarray(Y, float))
    Yi = np.stack([impute_additive(r, basis) for r in Y])
    sd = Yi.std(1)
    keep = sd > tol
    if how == "rank":
        Z = ndtri((np.stack([rankdata(r) for r in Yi]) - 0.5) / Yi.shape[1])
    elif how == "sd":
        Z = Yi
    else:
        raise ValueError(how)
    zc = Z - Z.mean(1, keepdims=True)
    zs = zc.std(1)
    Ys = np.where(keep[:, None], zc / np.where(keep & (zs > 0), zs, 1.0)[:, None], 0.0)
    return Ys, sd, keep


# ================================================================================================ dictionary
def attribute_kernel(values) -> np.ndarray:
    v = np.asarray([str(x) for x in values])
    return (v[:, None] == v[None, :]).astype(float)


@dataclass
class Dictionary:
    """Context kernels over an ordered list of campaigns. names: '0' (universal), 'a:<attr>', 's' (similarity), 'I'.
    G: (B, n, n). dropped: name -> reason (duplicate / equals 0 / equals I / unidentifiable on the sources)."""
    names: list
    G: np.ndarray
    dropped: dict = field(default_factory=dict)

    def __getitem__(self, name) -> np.ndarray:
        return self.G[self.names.index(name)]

    @property
    def n(self) -> int:
        return self.G.shape[1]

    def restrict(self, src, tgt=None, tol: float = 1e-10) -> "Dictionary":
        """Dictionary on campaigns src (+ tgt as the last row, if given). Attribute / similarity kernels whose source
        block equals 11^T, I or an earlier kernel's source block are dropped (not identifiable from the sources)."""
        idx = list(src) + ([tgt] if tgt is not None else [])
        C = len(src)
        names, mats, dropped = [], [], dict(self.dropped)
        for nm, G in zip(self.names, self.G):
            Gs = G[np.ix_(idx, idx)]
            if nm not in ("0", "I"):
                blk = Gs[:C, :C]
                if np.allclose(blk, 1.0, atol=tol):
                    dropped[nm] = "equals 0 on sources"
                    continue
                if np.allclose(blk, np.eye(C), atol=tol):
                    dropped[nm] = "equals I on sources"
                    continue
                dup = [n2 for n2, M2 in zip(names, mats) if np.allclose(M2[:C, :C], blk, atol=tol)]
                if dup:
                    dropped[nm] = f"duplicate of {dup[0]} on sources"
                    continue
            names.append(nm)
            mats.append(Gs)
        return Dictionary(names, np.stack(mats), dropped)

    def rank_report(self, n_src: int | None = None) -> dict:
        """Linear independence (A3) of the kernels' source blocks: rank and sigma_min / sigma_max."""
        C = self.n if n_src is None else n_src
        M = np.stack([G[:C, :C].ravel() for G in self.G], 1)
        sv = np.linalg.svd(M, compute_uv=False)
        return {"n_kernels": len(self.names), "rank": int(np.linalg.matrix_rank(M)),
                "sv_ratio": float(sv[-1] / sv[0]) if sv[0] > 0 else 0.0}


def build_dictionary(attr_values: dict, sim: np.ndarray | None = None, tol: float = 1e-10) -> Dictionary:
    """Default dictionary {G_0, G_a (de-duplicated), G_s, G_I} over all campaigns of a table.
    attr_values: attribute name -> list of values (one per campaign, in campaign order)."""
    n = len(next(iter(attr_values.values()))) if attr_values else (sim.shape[0] if sim is not None else 0)
    names, mats, dropped = ["0"], [np.ones((n, n))], {}
    for a, vals in attr_values.items():
        G = attribute_kernel(vals)
        nm = f"a:{a}"
        if np.allclose(G, 1.0, atol=tol):
            dropped[nm] = "equals 0"
            continue
        if np.allclose(G, np.eye(n), atol=tol):
            dropped[nm] = "equals I"
            continue
        dup = [n2 for n2, M2 in zip(names, mats) if np.allclose(M2, G, atol=tol)]
        if dup:
            dropped[nm] = f"duplicate of {dup[0]}"
            continue
        names.append(nm)
        mats.append(G)
    if sim is not None:
        S = np.asarray(sim, float)
        S = 0.5 * (S + S.T)
        assert np.allclose(np.diag(S), 1.0), "similarity kernel must have unit diagonal"
        names.append("s")
        mats.append(S)
    names.append("I")
    mats.append(np.eye(n))
    return Dictionary(names, np.stack(mats), dropped)


# ================================================================================================ hypotheses
@dataclass(frozen=True)
class Hypothesis:
    """Support pattern of one term's task covariance. nodes: (n_nodes, len(support)) simplex grid of pi."""
    name: str
    support: tuple
    nodes: np.ndarray = field(compare=False, repr=False)

    @property
    def private(self) -> bool:
        return self.name == "private"


def simplex_nodes(kind: str, step: float = 0.1, pi_min: float = 0.1) -> np.ndarray:
    """Uniform simplex grid of pi for a hypothesis kind ('private' | 'pool' | 'named' | 'named2').
    pool: (pi_0, pi_I), both >= pi_min.  named (route / sim): (pi_0, pi_named, pi_I), named and I >= pi_min, pi_0 >= 0."""
    n = int(round(1.0 / step))
    k = int(round(pi_min / step))
    assert abs(n * step - 1) < 1e-9 and abs(k * step - pi_min) < 1e-9, "pi_min and 1 must be multiples of step"
    if kind == "private":
        return np.array([[1.0]])
    if kind == "pool":
        return np.array([[i * step, (n - i) * step] for i in range(k, n - k + 1)])
    if kind == "named2":                       # (pi_0, pi_a, pi_b, pi_I): two named elements and I >= pi_min
        return np.array([(i * step, j * step, l * step, (n - i - j - l) * step) for i in range(n + 1)
                         for j in range(k, n + 1) for l in range(k, n + 1) if n - i - j - l >= k])
    rows = [(i * step, j * step, (n - i - j) * step) for i in range(0, n + 1) for j in range(k, n + 1) if n - i - j >= k]
    return np.array(rows)


def hypotheses_for(term: Term, dictionary: Dictionary, step: float = 0.1, pi_min: float = 0.1,
                   use_sim: bool = True) -> list:
    """H_e = {private, pool, route(a) for each attribute kernel, sim}; remainder: {private, pool, sim}."""
    H = [Hypothesis("private", ("I",), simplex_nodes("private", step, pi_min)),
         Hypothesis("pool", ("0", "I"), simplex_nodes("pool", step, pi_min))]
    named = simplex_nodes("named", step, pi_min)
    if term.kind != "remainder":
        for nm in dictionary.names:
            if nm.startswith("a:"):
                H.append(Hypothesis("route:" + nm[2:], ("0", nm, "I"), named))
    if use_sim and "s" in dictionary.names:
        H.append(Hypothesis("sim", ("0", "s", "I"), named))
    return H


def two_attribute_hypotheses(dictionary: Dictionary, step: float = 0.1, pi_min: float = 0.1) -> list:
    """Ablation hypotheses (spec §4.4 j): route(a+b) = supp {0, a, b, I} for attribute pairs, route(a)+sim =
    supp {0, a, s, I}. Not part of the default hypothesis set."""
    nodes = simplex_nodes("named2", step, pi_min)
    attrs = [n for n in dictionary.names if n.startswith("a:")]
    H = [Hypothesis(f"route:{a[2:]}+{b[2:]}", ("0", a, b, "I"), nodes) for a, b in itertools.combinations(attrs, 2)]
    if "s" in dictionary.names:
        H += [Hypothesis(f"route:{a[2:]}+sim", ("0", a, "s", "I"), nodes) for a in attrs]
    return H


# ================================================================================================ structure prior
def vote_shares(votes: dict, hyps: list, alias: dict | None = None) -> np.ndarray | None:
    """LLM vote shares q over hyps: 'none' -> pool, attribute a -> route:a (alias maps de-duplicated attributes);
    votes for hypotheses not in hyps are ignored. Returns None if no valid vote remains."""
    alias = alias or {}
    names = [h.name for h in hyps]
    q = np.zeros(len(hyps))
    for a, n in votes.items():
        a = alias.get(a, a)
        nm = "pool" if a in ("none", None) else f"route:{a}"
        if nm in names:
            q[names.index(nm)] += n
    return q / q.sum() if q.sum() > 0 else None


THETA_DEFAULT = (float(np.log(0.3 / 0.7)), float(3 * np.log(0.7 / 0.3)))   # rho = 0.3 at u = 2/3, 0.5 at u = 1


def default_trust(q: np.ndarray | None, theta=THETA_DEFAULT) -> float:
    """rho_e = sigmoid(theta_0 + theta_1 (u_e - 2/3)), u_e = max_h q_e(h) (unanimity). Default theta gives the spec's
    fallback rho = 0.5 for unanimous and 0.3 for 2-1 votes."""
    if q is None:
        return 0.0
    u = float(np.max(q))
    return float(1.0 / (1.0 + np.exp(-(theta[0] + theta[1] * (u - 2.0 / 3.0)))))


def hypothesis_log_prior(hyps: list, q: np.ndarray | None = None, rho: float = 0.0) -> np.ndarray:
    """log p(h). Private keeps the uniform share 1/|H_e| (the language model never touches it); the remaining mass is
    (1 - rho) uniform + rho q over the non-private hypotheses. With rho = 0 (or q = None) the prior is uniform."""
    Hn = len(hyps)
    priv = np.array([h.private for h in hyps])
    p = np.full(Hn, 1.0 / Hn)
    if q is not None and rho > 0 and (~priv).any() and np.where(priv, 0.0, q).sum() > 0:
        qn = np.where(priv, 0.0, q)
        qn = qn / qn.sum()
        u = np.where(priv, 0.0, 1.0 / (~priv).sum())
        p = np.where(priv, 1.0 / Hn, (1 - 1.0 / Hn) * ((1 - rho) * u + rho * qn))
    with np.errstate(divide="ignore"):
        return np.log(p)


def fit_trust(records: list, theta0_grid=None, theta1_grid=None):
    """Empirical-Bayes fit of theta = (theta_0, theta_1) by grid search: maximise sum over records of
    log sum_h p_theta(h) p(B_e | h). records: list of (hyps, log_ev, q) with q the vote shares (None -> no LLM).
    Returns (theta, degenerate) where degenerate = optimum on the grid boundary (then use THETA_DEFAULT)."""
    t0 = np.linspace(-4, 4, 33) if theta0_grid is None else theta0_grid
    t1 = np.linspace(-12, 12, 49) if theta1_grid is None else theta1_grid
    best, arg = -np.inf, None
    for a in t0:
        for b in t1:
            tot = 0.0
            for hyps, log_ev, q in records:
                rho = default_trust(q, (a, b))
                tot += logsumexp(hypothesis_log_prior(hyps, q, rho) + log_ev)
            if tot > best:
                best, arg = tot, (float(a), float(b))
    i0, i1 = list(t0).index(arg[0]), list(t1).index(arg[1])
    degenerate = i0 in (0, len(t0) - 1) or i1 in (0, len(t1) - 1)
    return arg, degenerate


# ================================================================================================ stage 1: sources
@dataclass
class TermFit:
    """Source-side fit of one term: per hypothesis the log evidence, prior, posterior, and the target's kriging
    summary (mixture over grid nodes): weights on the sources w_bar (H, C) and residual variance v_bar (H,)."""
    term: Term
    hyps: list
    log_ev: np.ndarray
    log_prior: np.ndarray
    log_post: np.ndarray
    w_bar: np.ndarray | None
    v_bar: np.ndarray | None
    s2_hat: np.ndarray
    node_post: list
    energy: float

    @property
    def post(self) -> np.ndarray:
        return np.exp(self.log_post)

    def posterior_dict(self) -> dict:
        return {h.name: float(p) for h, p in zip(self.hyps, self.post)}


def _hyp_nodes(h: Hypothesis, d_names: list, G_SS: np.ndarray, G_St: np.ndarray | None):
    sel = [d_names.index(b) for b in h.support]
    T = np.einsum("nb,bij->nij", h.nodes, G_SS[sel])
    k = None if G_St is None else h.nodes @ G_St[sel]
    return T, k


def term_fit(term: Term, hyps: list, W: np.ndarray, dictionary: Dictionary, n_src: int, log_prior: np.ndarray,
             score: str = "evidence") -> TermFit:
    """Closed-form Stage-1 fit of one term from the sources' Gram matrix W = B_e B_e^T (C x C).
    dictionary: kernels on the C sources (+ the target as row C, if present). score: 'evidence' (default; Jeffreys-
    integrated marginal likelihood averaged over the simplex grid) or 'loo' (leave-one-source-out predictive log
    density with the plug-in scale; the spec's fallback 1)."""
    C, d = n_src, term.d
    has_t = dictionary.n > C
    G_SS = dictionary.G[:, :C, :C]
    G_St = dictionary.G[:, :C, C] if has_t else None
    dof = max(C * d - 2, 1)
    trW = float(np.trace(W))
    log_ev, s2h, node_post, wbar, vbar = [], [], [], [], []
    for h in hyps:
        T, k = _hyp_nodes(h, dictionary.names, G_SS, G_St)
        L = np.linalg.cholesky(T)
        logdet = 2 * np.log(np.diagonal(L, axis1=1, axis2=2)).sum(1)
        rhs = W[None].repeat(len(T), 0) if k is None else np.concatenate([np.broadcast_to(W, (len(T), C, C)),
                                                                          k[:, :, None]], 2)
        X = np.linalg.solve(T, rhs)
        Q = np.maximum(np.trace(X[:, :, :C], axis1=1, axis2=2), 1e-300)
        s2 = Q / dof
        if score == "evidence":
            ell = -(d / 2) * logdet - (C * d / 2) * np.log(Q)
        elif score == "loo":
            Ti = np.linalg.inv(T)
            dg = np.diagonal(Ti, axis1=1, axis2=2)                       # (n, C)
            TWT = np.diagonal(Ti @ W @ Ti, axis1=1, axis2=2)             # ||(T^-1 B)_c||^2
            ell = (-(d / 2) * (LOG2PI + np.log(s2[:, None]) - np.log(dg)) - TWT / (2 * s2[:, None] * dg)).sum(1)
        else:
            raise ValueError(score)
        lev = float(logsumexp(ell) - np.log(len(ell)))
        om = np.exp(ell - logsumexp(ell))
        log_ev.append(lev)
        node_post.append(om)
        s2h.append(float(om @ s2))
        if has_t:
            w = X[:, :, C]                                                # (n, C) kriging weights
            v = s2 * (1 - np.einsum("nc,nc->n", k, w))
            wb = om @ w
            dw = w - wb
            spread = np.einsum("nc,cd,nd->n", dw, W, dw) / d
            wbar.append(wb)
            vbar.append(float(om @ np.maximum(v, 0.0) + om @ spread))
    if has_t:
        for i, h in enumerate(hyps):                                      # private: closed form (w = 0)
            if h.private:
                wbar[i] = np.zeros(C)
                vbar[i] = trW / dof
    log_ev = np.array(log_ev)
    lp = log_prior + log_ev
    log_post = lp - logsumexp(lp)
    return TermFit(term, hyps, log_ev, np.asarray(log_prior, float), log_post,
                   np.array(wbar) if has_t else None, np.array(vbar) if has_t else None, np.array(s2h), node_post,
                   trW / (C * 1.0))


# ================================================================================================ configuration
@dataclass(frozen=True)
class ARCConfig:
    """Defaults = SYNTHESIS.md §1.11."""
    terms: str = "full"            # 'full' | 'main' (pairs and remainder fixed to private)
    step: float = 0.1              # simplex grid step
    pi_min: float = 0.1            # floor on pi_I and on the named element
    eps1: float = 0.01             # per-term floor on private
    eps0: float = 0.05             # mass of the all-private (cold-start) structure
    eta: float = 1.0               # tempering of the target likelihood
    prune: float = 1e-3            # keep hypotheses with p0(h_e) >= prune per term
    cap: int = 4096                # max structures
    nu2: float = 1e4               # intercept prior variance (yield units)
    sigma_beta: float = 0.5        # log-sd of the target scale prior
    n_beta: int = 9                # beta grid size
    beta_halfwidth: float = 1.2    # beta grid: log beta_bar +- halfwidth
    s_t2: float = 0.05             # target noise variance (standardised units)
    acquisition: str = "nop"       # 'nop' | 'greedy' | 'ei' | 'ts'
    score: str = "evidence"        # 'evidence' | 'loo'
    use_sim: bool = True
    standardise: str = "sd"        # 'sd' (spec default) | 'rank' (Gaussian copula ablation)
    hit: float = 0.95              # NOP threshold: hit * max mixture mean
    comp_tol: float = 1e-12        # stage-2 components with weight < comp_tol * max are skipped

    def as_dict(self) -> dict:
        return dict(self.__dict__)


# ================================================================================================ model
class ARCGP:
    """ARC-GP for one target (or, with no target row in the dictionary, Stage 1 only)."""

    def __init__(self, basis: AnovaBasis, config: ARCConfig = ARCConfig()):
        self.basis = basis
        self.cfg = config

    def fit(self, Y_src: np.ndarray, dictionary: Dictionary, votes: dict | None = None, rho=None,
            alias: dict | None = None):
        """Stage 1. Y_src: (C, N) raw source responses (NaN = missing), all non-constant. dictionary: kernels over the
        C sources (+ target as the last row). votes: term name -> vote counts (LLM prior; None = no LLM). rho: None =
        default trust from unanimity, a float = fixed trust for every voted term."""
        cfg, basis = self.cfg, self.basis
        Ys, sigma, keep = prepare_sources(Y_src, basis, how=cfg.standardise)
        assert keep.all(), "drop constant source campaigns before fitting"
        self.Ys, self.sigma, self.C = Ys, sigma, len(Ys)
        self.dictionary = dictionary
        self.has_target = dictionary.n > self.C
        self.fits, self.PY, self.q, self.rho = [], [], {}, {}
        for term in basis.terms:
            PY = basis.project(Ys, term)
            W = PY @ PY.T
            hyps = hypotheses_for(term, dictionary, cfg.step, cfg.pi_min, cfg.use_sim)
            q = vote_shares(votes[term.name], hyps, alias) if votes and term.name in votes else None
            r = (default_trust(q) if rho is None else float(rho)) if q is not None else 0.0
            self.q[term.name], self.rho[term.name] = q, r
            lp = hypothesis_log_prior(hyps, q, r)
            self.fits.append(term_fit(term, hyps, W, dictionary, self.C, lp, cfg.score))
            self.PY.append(PY)
        self.energy_total = float(sum(f.energy for f in self.fits))
        return self

    # ---------------------------------------------------------------------------------------------- floors
    def p0_terms(self) -> list:
        """Per-term structure prior for the target phase, p0(h_e) = (1 - eps1) p(h_e | B_e) + eps1 [private];
        terms fixed to private by the configuration ('main') get p0(private) = 1."""
        out = []
        for f in self.fits:
            priv = np.array([h.private for h in f.hyps], float)
            if self.cfg.terms == "main" and f.term.kind != "main":
                p = priv
            else:
                p = (1 - self.cfg.eps1) * f.post + self.cfg.eps1 * priv
            out.append(p)
        return out

    def structure_posterior(self, floors: bool = False) -> dict:
        P = self.p0_terms() if floors else [f.post for f in self.fits]
        return {f.term.name: {h.name: float(x) for h, x in zip(f.hyps, p)} for f, p in zip(self.fits, P)}

    def beta_bar(self) -> float:
        return float(np.mean(self.sigma))

    def target_model(self, avail) -> "TargetModel":
        assert self.has_target, "the dictionary has no target row"
        return TargetModel(self, np.asarray(avail, int))


@dataclass
class Mixture:
    """Stage-2 posterior over (structure, beta) components on the available cells (yield units).
    logw: (K,) normalised log weights; mu, var: (K, Na) latent posterior mean / variance of g = mu_t + beta f.
    comp: (K, 2) (structure index, beta index). log_post_S: (n_S,) log p(S | y_O)."""
    logw: np.ndarray
    mu: np.ndarray
    var: np.ndarray
    comp: np.ndarray
    log_post_S: np.ndarray
    n_obs: int

    def mean(self) -> np.ndarray:
        return np.exp(self.logw) @ self.mu


class TargetModel:
    """Stage 2: pruned structure set, beta grid, exact Gaussian conditioning on the target's observations."""

    def __init__(self, arc: ARCGP, avail: np.ndarray, chunk: int = 256):
        cfg, basis = arc.cfg, arc.basis
        self.arc, self.cfg, self.avail, self.chunk = arc, cfg, avail, chunk
        self.Na = len(avail)
        self.P = np.stack([basis.projector(f.term)[np.ix_(avail, avail)] for f in arc.fits])   # (E, Na, Na)
        self.kdiag = np.array([f.term.d / basis.N for f in arc.fits])                          # (P_e)_xx
        # per-term options kept after pruning (private always kept)
        p0 = arc.p0_terms()
        self.opts, self.opt_logp, self.opt_m, self.opt_v = [], [], [], []
        for e, (f, p) in enumerate(zip(arc.fits, p0)):
            keep = [i for i, h in enumerate(f.hyps) if p[i] >= cfg.prune or h.private]
            self.opts.append(keep)
            with np.errstate(divide="ignore"):
                self.opt_logp.append(np.log(p[keep]))
            PYa = arc.PY[e][:, avail]                                                          # (C, Na)
            self.opt_m.append(f.w_bar[keep] @ PYa)                                              # (k, Na)
            self.opt_v.append(np.maximum(f.v_bar[keep], 1e-12))
        self._structures()
        # beta grid and prior (yield units)
        bb = arc.beta_bar()
        lb = np.log(bb) + np.linspace(-cfg.beta_halfwidth, cfg.beta_halfwidth, cfg.n_beta)
        self.beta = np.exp(lb)
        lpb = -0.5 * ((lb - np.log(bb)) / cfg.sigma_beta) ** 2
        self.logp_beta = lpb - logsumexp(lpb)

    def _structures(self):
        cfg = self.cfg
        sizes = [len(o) for o in self.opts]
        priv_pos = [next(j for j, i in enumerate(o) if self.arc.fits[e].hyps[i].private) for e, o in enumerate(self.opts)]
        grids = np.array(list(itertools.product(*[range(s) for s in sizes])), int).reshape(-1, len(sizes))
        lp = sum(self.opt_logp[e][grids[:, e]] for e in range(len(sizes)))
        if len(grids) > cfg.cap:
            top = np.argpartition(-lp, cfg.cap - 1)[:cfg.cap]
            grids, lp = grids[top], lp[top]
        bot = np.array(priv_pos, int)
        is_bot = (grids == bot[None]).all(1)
        if not is_bot.any():
            grids = np.vstack([grids, bot[None]])
            lp = np.r_[lp, -np.inf]
            is_bot = np.r_[is_bot, True]
        p = np.exp(lp - logsumexp(lp[np.isfinite(lp)])) if np.isfinite(lp).any() else np.zeros(len(lp))
        p = (1 - cfg.eps0) * p + cfg.eps0 * is_bot
        with np.errstate(divide="ignore"):
            self.logp0_S = np.log(p)
        self.S = grids                                                     # (n_S, E) option indices
        self.bottom = int(np.where(is_bot)[0][0])
        E = len(sizes)
        self.V = np.stack([self.opt_v[e][grids[:, e]] for e in range(E)], 1)           # (n_S, E)
        self.M = sum(self.opt_m[e][grids[:, e]] for e in range(E))                    # (n_S, Na) standardised
        self.kxx = self.V @ self.kdiag                                                   # (n_S,)

    @property
    def n_structures(self) -> int:
        return len(self.S)

    def structure_names(self, s: int) -> dict:
        return {f.term.name: f.hyps[self.opts[e][self.S[s, e]]].name for e, f in enumerate(self.arc.fits)}

    def prior_mean(self) -> np.ndarray:
        """Prior mixture mean on the available cells (standardised units; argmax-equivalent in yield units)."""
        return np.exp(self.logp0_S) @ self.M

    def term_marginals(self, log_post_S: np.ndarray) -> dict:
        w = np.exp(log_post_S)
        out = {}
        for e, f in enumerate(self.arc.fits):
            acc = np.zeros(len(self.opts[e]))
            np.add.at(acc, self.S[:, e], w)
            out[f.term.name] = {f.hyps[i].name: float(a) for i, a in zip(self.opts[e], acc)}
        return out

    # ---------------------------------------------------------------------------------------------- conditioning
    def _obs_stats(self, O: np.ndarray, y: np.ndarray, sel: np.ndarray):
        """Per-structure sufficient statistics of the observations (M_S = K_S[O,O] + s_t^2 I)."""
        n = len(O)
        POO = self.P[:, O][:, :, O]                                                       # (E, n, n)
        Mm = np.einsum("se,eij->sij", self.V[sel], POO) + self.cfg.s_t2 * np.eye(n)
        L = np.linalg.cholesky(Mm)
        logdet = 2 * np.log(np.diagonal(L, axis1=1, axis2=2)).sum(1)
        mO = self.M[sel][:, O]
        rhs = np.stack([np.broadcast_to(y, mO.shape), mO, np.ones_like(mO)], 2)            # (s, n, 3)
        X = np.linalg.solve(Mm, rhs)
        My, Mmv, a = X[..., 0], X[..., 1], X[..., 2]
        st = {"logdet": logdet, "yMy": np.einsum("sn,n->s", My, y), "mMy": np.einsum("sn,sn->s", mO, My),
              "mMm": np.einsum("sn,sn->s", mO, Mmv), "ay": a @ y, "am": np.einsum("sn,sn->s", a, mO),
              "s1": a.sum(1), "My": My, "Mm": Mmv, "a": a, "Mmat": Mm}
        return st

    def _loglik(self, st: dict, n: int) -> np.ndarray:
        """log N(y; beta m_O, beta^2 M + nu^2 11^T) for every (S, beta): (s, n_beta)."""
        b = self.beta[None, :]
        c = b ** 2 / self.cfg.nu2
        s1 = st["s1"][:, None]
        aTr = st["ay"][:, None] - b * st["am"][:, None]
        rMr = st["yMy"][:, None] - 2 * b * st["mMy"][:, None] + b ** 2 * st["mMm"][:, None]
        quad = (rMr - aTr ** 2 / (c + s1)) / b ** 2
        logdetA = n * np.log(b ** 2) + st["logdet"][:, None] + np.log1p(s1 / c)
        return -0.5 * (quad + logdetA + n * LOG2PI)

    def condition(self, O, y) -> Mixture:
        """Posterior mixture given observations y (raw yields) at available-cell indices O (n >= 1)."""
        O = np.asarray(O, int)
        y = np.asarray(y, float)
        n, cfg = len(O), self.cfg
        allS = np.arange(self.n_structures)
        ll = np.concatenate([self._loglik(self._obs_stats(O, y, allS[i:i + 1024]), n)
                             for i in range(0, self.n_structures, 1024)])                       # (n_S, n_beta)
        lpy_S = logsumexp(ll + self.logp_beta[None], 1)
        lpS = self.logp0_S + cfg.eta * lpy_S
        log_post_S = lpS - logsumexp(lpS)
        lpb_S = ll + self.logp_beta[None] - lpy_S[:, None]
        logw = log_post_S[:, None] + lpb_S                                                     # (n_S, n_beta)
        keep = logw >= logw.max() + np.log(cfg.comp_tol)
        Sk = np.where(keep.any(1))[0]
        mus, vars_, comps, lws = [], [], [], []
        for i in range(0, len(Sk), self.chunk):
            sel = Sk[i:i + self.chunk]
            st = self._obs_stats(O, y, sel)
            KxO = np.einsum("se,exo->sxo", self.V[sel], self.P[:, :, O])                        # (s, Na, n)
            Z = np.linalg.solve(st["Mmat"], np.transpose(KxO, (0, 2, 1)))                      # (s, n, Na)
            q = np.einsum("sxo,sox->sx", KxO, Z)
            Ky = np.einsum("sxo,so->sx", KxO, st["My"])
            Km = np.einsum("sxo,so->sx", KxO, st["Mm"])
            Ka = np.einsum("sxo,so->sx", KxO, st["a"])
            m = self.M[sel]
            for j, s in enumerate(sel):
                bi = np.where(keep[s])[0]
                b = self.beta[bi][:, None]
                c = b ** 2 / cfg.nu2
                den = c + st["s1"][j]
                aTr = st["ay"][j] - b * st["am"][j]
                one_m = 1.0 - Ka[j][None]
                mus.append(b * m[j][None] + Ky[j][None] - b * Km[j][None] + one_m * aTr / den)
                vars_.append(np.maximum(b ** 2 * (self.kxx[s] - q[j][None] + one_m ** 2 / den), 1e-12 * b ** 2))
                comps.append(np.stack([np.full(len(bi), s), bi], 1))
                lws.append(logw[s, bi])
        lw = np.concatenate(lws)
        return Mixture(lw - logsumexp(lw), np.concatenate(mus), np.concatenate(vars_), np.concatenate(comps),
                       log_post_S, n)

    def joint_cov(self, s: int, bi: int, O, y=None) -> np.ndarray:
        """Joint posterior covariance of g on the available cells for structure s and beta index bi."""
        O = np.asarray(O, int)
        b = self.beta[bi]
        KS = np.einsum("e,exz->xz", self.V[s], self.P)
        if len(O) == 0:
            return b ** 2 * KS + self.cfg.nu2
        Mm = KS[np.ix_(O, O)] + self.cfg.s_t2 * np.eye(len(O))
        KxO = KS[:, O]
        X = np.linalg.solve(Mm, np.c_[KxO.T, np.ones(len(O))])
        a = X[:, -1]
        s1 = a.sum()
        c = b ** 2 / self.cfg.nu2
        Ka = KxO @ a
        return b ** 2 * (KS - KxO @ X[:, :-1] + np.outer(1 - Ka, 1 - Ka) / (c + s1))


def predictive_logpdf(model: "TargetModel", mix: Mixture, y: np.ndarray) -> np.ndarray:
    """Mixture posterior predictive log density of observations y (yield units) at every available cell (noise
    beta^2 s_t^2 included). Used for calibration diagnostics only."""
    b2 = model.beta[mix.comp[:, 1]][:, None] ** 2
    v = mix.var + b2 * model.cfg.s_t2
    lp = -0.5 * (LOG2PI + np.log(v) + (y[None] - mix.mu) ** 2 / v)
    return logsumexp(mix.logw[:, None] + lp, axis=0)


# ================================================================================================ acquisition
def _masked(score: np.ndarray, measured) -> np.ndarray:
    s = np.array(score, float)
    if len(measured):
        s[list(measured)] = -np.inf
    return s


def greedy_scores(mix: Mixture, measured=()) -> np.ndarray:
    return _masked(mix.mean(), measured)


def nop_scores(mix: Mixture, measured=(), hit: float = 0.95) -> np.ndarray:
    """log sum_k w_k Phi((mu_k - q) / sd_k), q = hit * max_x mu_mix(x) (near-optimum probability, marginal form)."""
    qh = hit * float(mix.mean().max())
    z = (mix.mu - qh) / np.sqrt(mix.var)
    return _masked(logsumexp(mix.logw[:, None] + log_ndtr(z), axis=0), measured)


def _log_ei(mu, sd, best):
    sd = np.maximum(sd, 1e-300)
    z = (mu - best) / sd
    out = np.empty_like(z)
    hi = z > -6
    zh = z[hi]
    out[hi] = np.log(np.maximum(zh * np.exp(log_ndtr(zh)) + np.exp(-0.5 * zh ** 2) / np.sqrt(2 * np.pi), 1e-300))
    zl = z[~hi]
    out[~hi] = -0.5 * zl ** 2 - 0.5 * LOG2PI - 2 * np.log(-zl) + np.log1p(-3 / zl ** 2 + 15 / zl ** 4)
    return out + np.log(sd)


def ei_scores(mix: Mixture, best: float, measured=()) -> np.ndarray:
    """log of the mixture expected improvement over the best observation (EI-BMA)."""
    return _masked(logsumexp(mix.logw[:, None] + _log_ei(mix.mu, np.sqrt(mix.var), best), axis=0), measured)


def ts_scores(mix: Mixture, model: TargetModel, O, rng: np.random.Generator, measured=()) -> np.ndarray:
    """Thompson sampling: draw a component (S, beta) by weight, then a joint posterior draw of g on the cells."""
    k = int(rng.choice(len(mix.logw), p=np.exp(mix.logw - logsumexp(mix.logw))))
    s, bi = mix.comp[k]
    Sig = model.joint_cov(int(s), int(bi), O)
    lam, U = np.linalg.eigh(0.5 * (Sig + Sig.T))
    draw = mix.mu[k] + U @ (np.sqrt(np.maximum(lam, 0.0)) * rng.standard_normal(len(lam)))
    return _masked(draw, measured)


def acquire(model: TargetModel, O, y, rule: str = "nop", rng: np.random.Generator | None = None,
            mix: Mixture | None = None) -> np.ndarray:
    """Acquisition scores on the available cells (higher = better; measured cells = -inf). With no observations every
    rule uses the prior mixture mean (the spec's first pick)."""
    O = list(O)
    if not O:
        return model.prior_mean()
    mix = mix or model.condition(O, y)
    if rule == "nop":
        return nop_scores(mix, O, model.cfg.hit)
    if rule == "greedy":
        return greedy_scores(mix, O)
    if rule == "ei":
        return ei_scores(mix, float(np.max(y)), O)
    if rule == "ts":
        return ts_scores(mix, model, O, rng if rng is not None else np.random.default_rng(0), O)
    raise ValueError(rule)


def with_config(cfg: ARCConfig, **kw) -> ARCConfig:
    return replace(cfg, **kw)

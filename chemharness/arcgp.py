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

v2 (research/algo_brainstorm/DIAGNOSIS_v2.md §5, §8.5; preset('v2'))
---------------------------------------------------------------------
C1 hypothesis class = lattice of additive supports S over the named kernels (attributes and similarity), each support
   {0} + S + {I} with its own simplex grid (support_lattice); C2 size prior over supports (uniform over support size,
   uniform within a size; lattice_log_prior), optionally tilted by LLM role votes (inclusion tilt, trust rho);
C3 per-interaction-term gate w_e from a leave-one-source-out proper score on the sources only: the censored-likelihood
   score of the upper tail (r = 1.645, csl_gate) or the argmax log score (amls_gate); C4 wide beta grid (21 points,
   +-2.5, sigma_beta = 1); C5 expected improvement.

v3 (preset('v3')): decision-focused (generalised-Bayes) structure weights
-------------------------------------------------------------------------
A structure S assigns every main term a support of the lattice and every interaction term a transfer form
(private, or transferred with its evidence-averaged support). Its weight before any target data is the Gibbs posterior

    w(S) ∝ pi(S) exp(-eta L_dec(S)),   L_dec(S) = sum_{s in sources} (walk_s(S) - 1) / B

where walk_s(S) is the (expected, random ties) position of the first cell with >= 95 % of source s's maximum when s's
cells are visited in decreasing order of S's zero-shot predictive mean fitted on the other sources (leave-one-source-
out, decision_weights), capped at B + 1 (B = budget). eta is fixed by a stated rule, the exponential-weights /
PAC-Bayes learning rate for losses in [0, 1]: eta = sqrt(8 log K / n) (K structures, n held-out sources; eta_rule).
Within a structure the kriging weights and variances are the Stage-1 evidence averages over the simplex. The target
then re-weights the structures by its own observations exactly as in Stage 2 (prequential Bayes). Hard selection
(eta -> inf) over a restricted structure set with the heuristic's own LOO score is the transfer-form gate and the
structure gate (gibbs_weights).

Structure-space ablations of v3 (presets 'shared_support', 'shared_no_private', 'shared_tied'; ARCConfig.main_share,
main_private, struct_loss): the same code path with the main terms constrained to ONE common support (each main term
either that support or, with main_private, private), or additionally to one common simplex posterior (tied_fit: every
main term gets the same kriging weights); struct_loss='evidence' replaces the LOSO walk loss by -log Stage-1 evidence
with eta = 1 (Bayes weights on the same structure space). Interaction terms keep their transfer forms.

Corners (§8.1): every heuristic arm of the harness is ARC-GP restricted to a corner -- source scaling 'max', kriging
weights in a BLUP limit of one support (route: pi_0, pi_I -> 0; uniform: pool, pi_I -> 0; flat / similarity: nugget
limit pi_I -> 1), a transfer form for the interaction terms, and Stage 2 = the GP posterior mean of the ridge corrector
(RidgeStage2). See CORNERS, CornerSpec, Corner.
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
    # v2 / v3
    "simplex_nodes_k", "support_lattice", "support_size", "lattice_log_prior", "load_role_votes", "fit_rho",
    "nested_loso", "csl_gate", "amls_gate", "walk_steps", "eta_rule", "gibbs_weights", "decision_weights",
    "StructurePlan", "preset", "PRESETS", "tied_fit", "main_structures",
    # corners
    "CORNERS", "SourceEffects", "source_effects", "CornerSpec", "Corner", "RidgeStage2", "blup_weights", "corner_spec",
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

    @property
    def codes(self) -> np.ndarray:
        """(N, m) level codes of every cell (C order)."""
        return np.array(np.unravel_index(np.arange(self.N), self.shape)).T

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


# ================================================================================================ v2: support lattice
def _compositions(total: int, parts: int):
    if parts == 1:
        yield (total,)
        return
    for i in range(total + 1):
        for rest in _compositions(total - i, parts - 1):
            yield (i,) + rest


_SIMPLEX_K: dict = {}


def simplex_nodes_k(k: int, step: float = 0.1, pi_min: float = 0.1) -> np.ndarray:
    """Uniform simplex grid over (pi_0, pi_1 .. pi_k, pi_I) for a support with k named kernels: every named element and
    pi_I >= pi_min, pi_0 >= 0, rows sum to 1 (k = 1 equals simplex_nodes('named'), k = 2 simplex_nodes('named2'))."""
    key = (k, step, pi_min)
    if key not in _SIMPLEX_K:
        n, m = int(round(1.0 / step)), int(round(pi_min / step))
        free, parts = n - m * (k + 1), k + 2
        if free < 0:
            out = np.zeros((0, parts))
        else:
            rows = [[c[0]] + [x + m for x in c[1:]] for c in _compositions(free, parts)]
            out = np.array(rows, float) / n
        _SIMPLEX_K[key] = out
    return _SIMPLEX_K[key]


def _kname(x: str) -> str:
    return x[2:] if x.startswith("a:") else ("sim" if x == "s" else x)


def support_lattice(term: Term, dictionary: Dictionary, step: float = 0.1, pi_min: float = 0.1,
                    include_sim: bool = True, max_size: int = 0) -> list:
    """C1: H_e = {private, pool} + every non-empty additive support S of the named kernels (attribute kernels, except
    for the remainder term, and the similarity kernel), hypothesis supp = {0} + S + {I}. Names: 'route:a+b(+sim)',
    'sim' for the similarity kernel alone."""
    H = [Hypothesis("private", ("I",), simplex_nodes("private", step, pi_min)),
         Hypothesis("pool", ("0", "I"), simplex_nodes("pool", step, pi_min))]
    named = ([] if term.kind == "remainder" else [n for n in dictionary.names if n.startswith("a:")]) + \
            (["s"] if include_sim and "s" in dictionary.names else [])
    kmax = len(named) if not max_size else min(max_size, len(named))
    for k in range(1, kmax + 1):
        for S in itertools.combinations(named, k):
            nm = "+".join(_kname(x) for x in S)
            H.append(Hypothesis("sim" if nm == "sim" else "route:" + nm, ("0",) + S + ("I",),
                                simplex_nodes_k(k, step, pi_min)))
    return H


def support_size(h: Hypothesis) -> int:
    """Number of named kernels in the support (private and pool: 0)."""
    return 0 if h.name in ("private", "pool") else len(h.support) - 2


def lattice_log_prior(hyps: list, votes: dict | None = None, rho: float = 0.0, prior: str = "size") -> np.ndarray:
    """C2 (multiplicity-corrected size prior): mass split equally over support sizes, uniform within a size (private and
    pool share size 0). prior='uniform': uniform over hypotheses. LLM role votes (attribute -> count, 'none' -> count)
    enter as an inclusion tilt p(S) <- p(S) [(1 - rho) + rho q(S) / E_p q], q(S) = vote share of the attributes in S
    (+ the 'none' share for pool), so a vote for a supports every support containing a (DIAGNOSIS_v2 §8.2)."""
    if prior == "uniform":
        lp = np.full(len(hyps), -np.log(len(hyps)))
    else:
        sz = np.array([support_size(h) for h in hyps])
        lp = np.zeros(len(hyps))
        for s in np.unique(sz):
            lp[sz == s] = -np.log((sz == s).sum())
        lp -= np.log(len(np.unique(sz)))
    if not votes or rho <= 0:
        return lp
    tot = float(sum(votes.values()))
    q = []
    for h in hyps:
        sup = [x[2:] for x in h.support if x.startswith("a:")]
        s = sum(n for a, n in votes.items() if a != "none" and a in sup) + (votes.get("none", 0) if h.name == "pool" else 0)
        q.append(s / tot if tot > 0 else 0.0)
    q = np.array(q)
    ps = np.exp(lp)
    mq = float(ps @ q)
    if mq <= 0:
        return lp
    p = ps * ((1 - rho) + rho * q / mq)
    with np.errstate(divide="ignore"):
        return np.log(p / p.sum())


def load_role_votes(table: str, directory) -> dict:
    """Pooled LLM role votes for one table from <directory>/*__<table>.json (majority block of each file):
    factor -> {attribute | 'none': count}. Empty dict if no file exists."""
    import json
    from pathlib import Path
    pooled: dict = {}
    for p in sorted(Path(directory).glob(f"*__{table}.json")):
        d = json.loads(p.read_text())
        for f, v in (d.get("majority") or {}).items():
            for a, n in dict(v.get("votes", {})).items():
                pooled.setdefault(f, {}).setdefault(a, 0)
                pooled[f][a] += int(n)
    return pooled


def fit_rho(records: list, grid=None, default: float = 0.25):
    """Empirical-Bayes trust: maximise sum over records of log sum_h p_rho(h) p(B_e | h) over a grid of rho.
    records: (hyps, log_ev, votes). Returns (rho, degenerate); degenerate = optimum on the grid boundary, in which
    case the default rho is returned (spec's theta rule)."""
    grid = np.linspace(0.0, 0.95, 20) if grid is None else np.asarray(grid)
    tot = np.array([sum(float(logsumexp(lattice_log_prior(h, v, r) + le)) for h, le, v in records) for r in grid])
    i = int(np.argmax(tot))
    deg = i in (0, len(grid) - 1)
    return (default if deg else float(grid[i])), deg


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
    # ---- v2 / v3 (defaults keep the phase-1 spec; use preset('v2') / preset('v3'))
    hset: str = "spec"             # 'spec' {priv, pool, route(a), sim} | 'lattice' (C1 additive supports)
    prior: str = "uniform"         # lattice prior: 'size' (C2) | 'uniform'
    max_support: int = 0           # lattice: largest support size (0 = no limit)
    rho: float = 0.0               # LLM inclusion-tilt trust (lattice; used only when votes are given)
    gate: str = "none"             # C3 interaction gate (evidence structure only): 'none' | 'csl' | 'amls'
    gate_r: float = 1.645          # CSL threshold on the standardised response (Phi^-1(0.95))
    gate_draws: int = 4000         # AMLS joint draws per held-out source
    structure: str = "evidence"    # 'evidence' (spec / v2: Stage-1 BMA) | 'decision' (v3: Gibbs weights on LOSO walk)
    eta_dec: float = -1.0          # v3 learning rate on the normalised cumulative walk loss; < 0 = eta_rule(K, n)
    eta_scale: float = 1.0         # multiplier on eta_rule (ablation only; primary 1)
    # ---- v3 structure-space ablations (defaults = v3; see decision_weights, presets 'shared_*')
    main_share: str = "none"       # main terms: 'none' (own support per term, v3) | 'support' (one common support for
                                   # every main term; kriging weights still per term) | 'tied' (one common support AND one
                                   # simplex posterior: identical source weights for every main term)
    main_private: bool = True      # per-term private option of the main terms (False: no per-term opt-out; a common
                                   # support may still be 'private' for every main term at once)
    struct_loss: str = "walk"      # v3 structure loss: 'walk' (LOSO decision loss, eta rule) | 'evidence' (-log Stage-1
                                   # evidence with eta = 1: Bayes weights on the same structure space)

    def as_dict(self) -> dict:
        return dict(self.__dict__)


# ================================================================================================ model
class ARCGP:
    """ARC-GP for one target (or, with no target row in the dictionary, Stage 1 only)."""

    def __init__(self, basis: AnovaBasis, config: ARCConfig = ARCConfig()):
        self.basis = basis
        self.cfg = config

    def fit(self, Y_src: np.ndarray, dictionary: Dictionary, votes: dict | None = None, rho=None,
            alias: dict | None = None, walk_cap: float | None = None, held: list | None = None):
        """Stage 1. Y_src: (C, N) raw source responses (NaN = missing), all non-constant. dictionary: kernels over the
        C sources (+ target as the last row). votes: term name -> vote counts (LLM prior; None = no LLM). rho: None =
        default trust (spec: from unanimity; lattice: cfg.rho), a float = fixed trust for every voted term.
        walk_cap: budget + 1 (v3 decision loss). held: precomputed nested_loso output (else computed when needed)."""
        cfg, basis = self.cfg, self.basis
        Ys, sigma, keep = prepare_sources(Y_src, basis, how=cfg.standardise)
        assert keep.all(), "drop constant source campaigns before fitting"
        self.Ys, self.sigma, self.C = Ys, sigma, len(Ys)
        self.dictionary = dictionary
        self.has_target = dictionary.n > self.C
        self.fits, self.PY, self.q, self.rho = [], [], {}, {}
        lattice = cfg.hset == "lattice"
        for term in basis.terms:
            PY = basis.project(Ys, term)
            W = PY @ PY.T
            if lattice:
                hyps = support_lattice(term, dictionary, cfg.step, cfg.pi_min, cfg.use_sim, cfg.max_support)
                v = votes.get(term.name) if votes else None
                r = (cfg.rho if rho is None else float(rho)) if v else 0.0
                self.q[term.name], self.rho[term.name] = v, r
                lp = lattice_log_prior(hyps, v, r, cfg.prior)
            else:
                hyps = hypotheses_for(term, dictionary, cfg.step, cfg.pi_min, cfg.use_sim)
                q = vote_shares(votes[term.name], hyps, alias) if votes and term.name in votes else None
                r = (default_trust(q) if rho is None else float(rho)) if q is not None else 0.0
                self.q[term.name], self.rho[term.name] = q, r
                lp = hypothesis_log_prior(hyps, q, r)
            self.fits.append(term_fit(term, hyps, W, dictionary, self.C, lp, cfg.score))
            self.PY.append(PY)
        self.energy_total = float(sum(f.energy for f in self.fits))
        inter = [f for f in self.fits if f.term.kind != "main"] if cfg.terms != "main" else []
        self.held, self.gate_weights, self.plan, self.decision = held, {}, None, None
        need = (cfg.structure == "decision") or (cfg.gate != "none" and inter)
        if need and self.held is None:
            self.held = nested_loso(Y_src, basis, dictionary, cfg)
        if cfg.structure == "evidence" and cfg.gate != "none" and inter:
            g = csl_gate(self.held, basis, cfg.gate_r) if cfg.gate == "csl" else \
                amls_gate(self.held, basis, cfg.s_t2, cfg.gate_draws)
            self.gate_weights = g
            for f in inter:
                w = g.get(f.term.name, 0.0)
                priv = np.array([h.private for h in f.hyps], float)
                with np.errstate(divide="ignore"):
                    f.log_post = np.log(w * np.exp(f.log_post) + (1 - w) * priv)
        if cfg.structure == "decision":
            assert walk_cap is not None, "v3 needs walk_cap = budget + 1"
            assert self.has_target, "v3 needs the target row in the dictionary"
            self.decision = decision_weights(self, walk_cap)
            self.plan = self.decision["plan"]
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
        return TargetModel(self, np.asarray(avail, int), plan=self.plan)


@dataclass
class StructurePlan:
    """Explicit Stage-2 structure set (v3): per term the options' source weights w (k_e, C), residual variances v (k_e,)
    and names, the index of the private option, and the structures as option indices (n_S, E) with log weights."""
    names: list
    w: list
    v: list
    priv: list
    grid: np.ndarray
    logp: np.ndarray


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

    def __init__(self, arc: ARCGP, avail: np.ndarray, chunk: int = 256, plan: StructurePlan | None = None):
        cfg, basis = arc.cfg, arc.basis
        self.arc, self.cfg, self.avail, self.chunk = arc, cfg, avail, chunk
        self.Na = len(avail)
        self.P = np.stack([basis.projector(f.term)[np.ix_(avail, avail)] for f in arc.fits])   # (E, Na, Na)
        self.kdiag = np.array([f.term.d / basis.N for f in arc.fits])                          # (P_e)_xx
        self.opts, self.opt_logp, self.opt_m, self.opt_v, self.opt_names, self.priv_pos = [], [], [], [], [], []
        if plan is None:
            # per-term options kept after pruning (private always kept); structures = pruned product
            p0 = arc.p0_terms()
            for e, (f, p) in enumerate(zip(arc.fits, p0)):
                keep = [i for i, h in enumerate(f.hyps) if p[i] >= cfg.prune or h.private]
                self.opts.append(keep)
                self.opt_names.append([f.hyps[i].name for i in keep])
                self.priv_pos.append(next(j for j, i in enumerate(keep) if f.hyps[i].private))
                with np.errstate(divide="ignore"):
                    self.opt_logp.append(np.log(p[keep]))
                PYa = arc.PY[e][:, avail]                                                      # (C, Na)
                self.opt_m.append(f.w_bar[keep] @ PYa)                                          # (k, Na)
                self.opt_v.append(np.maximum(f.v_bar[keep], 1e-12))
            self._structures()
        else:
            for e in range(len(arc.fits)):
                k = len(plan.names[e])
                self.opts.append(list(range(k)))
                self.opt_names.append(list(plan.names[e]))
                self.priv_pos.append(int(plan.priv[e]))
                self.opt_m.append(plan.w[e] @ arc.PY[e][:, avail])
                self.opt_v.append(np.maximum(np.asarray(plan.v[e], float), 1e-12))
            self._set_structures(np.asarray(plan.grid, int), np.asarray(plan.logp, float))
        # beta grid and prior (yield units)
        bb = arc.beta_bar()
        lb = np.log(bb) + np.linspace(-cfg.beta_halfwidth, cfg.beta_halfwidth, cfg.n_beta)
        self.beta = np.exp(lb)
        lpb = -0.5 * ((lb - np.log(bb)) / cfg.sigma_beta) ** 2
        self.logp_beta = lpb - logsumexp(lpb)

    def _structures(self):
        cfg = self.cfg
        sizes = [len(o) for o in self.opts]
        grids = np.array(list(itertools.product(*[range(s) for s in sizes])), int).reshape(-1, len(sizes))
        lp = sum(self.opt_logp[e][grids[:, e]] for e in range(len(sizes)))
        if len(grids) > cfg.cap:
            top = np.argpartition(-lp, cfg.cap - 1)[:cfg.cap]
            grids, lp = grids[top], lp[top]
        self._set_structures(grids, lp)

    def _set_structures(self, grids: np.ndarray, lp: np.ndarray):
        """Structure set + the cold-start structure S_bot with mass eps0 (Theorem 3b)."""
        cfg = self.cfg
        sizes = [len(o) for o in self.opts]
        bot = np.array(self.priv_pos, int)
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
        return {f.term.name: self.opt_names[e][self.S[s, e]] for e, f in enumerate(self.arc.fits)}

    def prior_mean(self) -> np.ndarray:
        """Prior mixture mean on the available cells (standardised units; argmax-equivalent in yield units)."""
        return np.exp(self.logp0_S) @ self.M

    def term_marginals(self, log_post_S: np.ndarray) -> dict:
        w = np.exp(log_post_S)
        out = {}
        for e, f in enumerate(self.arc.fits):
            acc = np.zeros(len(self.opts[e]))
            np.add.at(acc, self.S[:, e], w)
            out[f.term.name] = {nm: float(a) for nm, a in zip(self.opt_names[e], acc)}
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


# ================================================================================================ v2 C3: nested LOSO
def _hyps_and_prior(term: Term, D: Dictionary, cfg: ARCConfig, votes=None, rho: float = 0.0):
    if cfg.hset == "lattice":
        H = support_lattice(term, D, cfg.step, cfg.pi_min, cfg.use_sim, cfg.max_support)
        return H, lattice_log_prior(H, votes, rho, cfg.prior)
    H = hypotheses_for(term, D, cfg.step, cfg.pi_min, cfg.use_sim)
    return H, hypothesis_log_prior(H)


def nested_loso(Y_src: np.ndarray, basis: AnovaBasis, dictionary: Dictionary, cfg: ARCConfig) -> list:
    """Leave-one-source-out Stage-1 fits on the sources only (no target data): for every source j, every term is fitted
    on the other sources with j as the prediction row (dictionary.restrict(others, j)). Per held-out source: its
    standardised responses z, observed mask, near-optimal mask (raw y >= 0.95 max), and per term the hypotheses, the
    posterior, kriging weights w (H, C-1), the inner projections PY (C-1, N), v_bar (H,) and the private variance vp."""
    Ys_all, _, _ = prepare_sources(Y_src, basis, how=cfg.standardise)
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
        rec = {"j": j, "z": Ys_all[j], "obs": obs, "near": near, "terms": []}
        for term in basis.terms:
            PYs = basis.project(Ys, term)
            W = PYs @ PYs.T
            H, lp = _hyps_and_prior(term, Dt, cfg)
            f = term_fit(term, H, W, Dt, C - 1, lp, cfg.score)
            rec["terms"].append({"name": term.name, "kind": term.kind, "d": term.d, "hyps": H,
                                 "names": [h.name for h in H], "post": np.exp(f.log_post), "w": f.w_bar, "PY": PYs,
                                 "v": f.v_bar, "vp": float(np.trace(W)) / max((C - 1) * term.d - 2, 1)})
        out.append(rec)
    return out


def _bma(t: dict, nonprivate: bool = False):
    """Mixture mean (N,) and per-contrast variance of one held-out term record (optionally over non-private only)."""
    p = t["post"].copy()
    if nonprivate:
        p = np.where([n == "private" for n in t["names"]], 0.0, p)
        if p.sum() <= 0:
            p = np.where([n == "private" for n in t["names"]], 0.0, 1.0)
        p = p / p.sum()
    wb = p @ t["w"]
    v = p @ t["v"] + p @ (((t["w"] - wb) @ t["PY"]) ** 2).sum(1) / t["d"]
    return wb @ t["PY"], float(v)


def csl_gate(held: list, basis: AnovaBasis, r: float = 1.645, st2: float = 0.05) -> dict:
    """C3 (frozen v2): w_e = sigmoid(sum_j [CSL_r(transfer e) - CSL_r(e private)]), the censored-likelihood score
    (Diks, Panchenko & van Dijk 2011) of the region {z > r} of the held-out source's standardised responses under the
    zero-shot marginal Gaussian predictive (main terms transferred, other interactions private)."""
    acc = {}
    N = basis.N
    for rec in held:
        comp = []
        for t in rec["terms"]:
            mu, v = _bma(t)
            comp.append((t["name"], t["kind"], mu, v * t["d"] / N, t["vp"] * t["d"] / N))
        z, obs = rec["z"], rec["obs"]
        ab, be = (z > r) & obs, (~(z > r)) & obs

        def score(tr):
            m = np.zeros(N)
            s2 = np.full(N, st2)
            for name, kind, mu, var, varp in comp:
                if kind == "main" or name in tr:
                    m = m + mu
                    s2 = s2 + var
                else:
                    s2 = s2 + varp
            sd = np.sqrt(s2)
            lp = -0.5 * (np.log(2 * np.pi) + np.log(s2) + ((z - m) / sd) ** 2)
            return lp[ab].sum() + log_ndtr((r - m[be]) / sd[be]).sum()

        b0 = score(set())
        for name, kind, *_ in comp:
            if kind != "main":
                acc[name] = acc.get(name, 0.0) + score({name}) - b0
    return {k: float(1.0 / (1.0 + np.exp(-s))) for k, s in acc.items()}


def amls_gate(held: list, basis: AnovaBasis, st2: float = 0.05, ns: int = 4000, seed: int = 11) -> dict:
    """C3 alternative: w_e = sigmoid(sum_j [log P(argmax_x f_j(x) in A_j | transfer e) - log P(... | e private)]), the
    argmax log score (proper log score of the decision variable; A_j = near-optimal cells of held-out j) under ns joint
    zero-shot draws (common random numbers across the compared models)."""
    acc = {}
    N = basis.N
    for k, rec in enumerate(held):
        rng = np.random.default_rng([seed, k])
        eps = rng.standard_normal((ns, N))
        eps2 = rng.standard_normal((ns, N))
        comp = []
        for t, term in zip(rec["terms"], basis.terms):
            mu, v = _bma(t)
            comp.append((t["name"], t["kind"], mu, v, t["vp"], basis.project(eps, term)))
        obs, near = rec["obs"], rec["near"]

        def score(tr):
            m = np.zeros(N)
            S = np.sqrt(st2) * eps2
            for name, kind, mu, v, vp, Pe in comp:
                if kind == "main" or name in tr:
                    m = m + mu
                    S = S + np.sqrt(v) * Pe
                else:
                    S = S + np.sqrt(vp) * Pe
            F = m[None] + S
            F[:, ~obs] = -np.inf
            am = F.argmax(1)
            return float(np.log((near[am].sum() + 0.5) / (ns + 1)))

        b0 = score(set())
        for name, kind, *_ in comp:
            if kind != "main":
                acc[name] = acc.get(name, 0.0) + score({name}) - b0
    return {k: float(1.0 / (1.0 + np.exp(-s))) for k, s in acc.items()}


# ================================================================================================ v3: decision weights
def walk_steps(M: np.ndarray, near: np.ndarray, obs: np.ndarray, cap: float = np.inf, tol: float = 1e-12):
    """Expected position of the first near-optimal cell when the observed cells are visited in decreasing order of M
    (last axis), ties in random order: 1 + #{non-near cells above} + #{non-near ties} / (#{near ties} + 1); capped."""
    a = np.where(near, M, -np.inf).max(-1, keepdims=True)
    thr = tol * (1.0 + np.abs(a))
    other = obs & ~near
    tie = np.abs(M - a) <= thr
    above = ((M > a + thr) & other).sum(-1)
    tieN = (tie & other).sum(-1)
    tieA = (tie & near).sum(-1)
    return np.minimum(1.0 + above + tieN / (tieA + 1.0), cap)


def eta_rule(K: int, n: int) -> float:
    """Stated rule: exponential-weights / PAC-Bayes learning rate for n losses in [0, 1] and K hypotheses,
    eta = sqrt(8 log K / n) (regret of the Gibbs mixture <= sqrt(log K / (2 n)) per held-out task)."""
    return float(np.sqrt(8.0 * np.log(max(K, 2)) / max(n, 1)))


def gibbs_weights(log_prior: np.ndarray, loss: np.ndarray, eta: float) -> np.ndarray:
    """Generalised-Bayes (Gibbs) log weights log w ∝ log pi - eta L. eta = inf: the hard argmin (0/1 limit; ties keep
    their prior proportions) -- the form of the harness's transfer-form gate and structure gate."""
    log_prior = np.asarray(log_prior, float)
    loss = np.asarray(loss, float)
    if np.isinf(eta):
        lw = np.where(loss <= loss[np.isfinite(log_prior)].min() + 1e-12, log_prior, -np.inf)
    else:
        lw = log_prior - eta * loss
    return lw - logsumexp(lw)


def _align(outer: list, inner_names: list) -> np.ndarray:
    """Index of each outer hypothesis in the inner (held-out) hypothesis list; a support whose kernel is not
    identifiable on the inner sources maps to the support without it (empty -> pool)."""
    pos = {n: i for i, n in enumerate(inner_names)}
    out = []
    for h in outer:
        if h.name in pos:
            out.append(pos[h.name])
            continue
        parts = h.name.split(":", 1)[1].split("+") if h.name.startswith("route:") else [h.name]
        for k in range(len(parts) - 1, 0, -1):
            for sub in itertools.combinations(parts, k):
                nm = "+".join(sub)
                nm = "sim" if nm == "sim" else "route:" + nm
                if nm in pos:
                    out.append(pos[nm])
                    break
            else:
                continue
            break
        else:
            out.append(pos["pool"])
    return np.array(out, int)


def tied_fit(terms: list, hyps: list, Ws: list, dictionary: Dictionary, n_src: int) -> dict:
    """Common support AND common simplex posterior for several (main) terms: the shared-coregionalisation / context-ICM
    restriction of ARC-GP to the main effects. For a support h the log evidence at a node pi is the sum over terms of
    term_fit's Jeffreys-integrated node log evidence (one scale per term); log p(B | h) = log mean_pi exp(sum_e l_e);
    the node posterior is shared, so every term gets the same kriging weights w_bar(h) (C,), while the residual
    variances v_bar(h, e) keep each term's own scale. With one term the arithmetic is term_fit's.
    Returns log_ev (H,), w (H, C) and v (H, E) (None without a target row)."""
    C = n_src
    has_t = dictionary.n > C
    G_SS = dictionary.G[:, :C, :C]
    G_St = dictionary.G[:, :C, C] if has_t else None
    log_ev, wbar, vbar = [], [], []
    for h in hyps:
        T, k = _hyp_nodes(h, dictionary.names, G_SS, G_St)
        L = np.linalg.cholesky(T)
        logdet = 2 * np.log(np.diagonal(L, axis1=1, axis2=2)).sum(1)
        ell, s2s, X0 = 0.0, [], None
        for term, W in zip(terms, Ws):
            d = term.d
            rhs = W[None].repeat(len(T), 0) if k is None else np.concatenate([np.broadcast_to(W, (len(T), C, C)),
                                                                              k[:, :, None]], 2)
            X = np.linalg.solve(T, rhs)
            Q = np.maximum(np.trace(X[:, :, :C], axis1=1, axis2=2), 1e-300)
            s2s.append(Q / max(C * d - 2, 1))
            ell = ell + (-(d / 2) * logdet - (C * d / 2) * np.log(Q))
            X0 = X if X0 is None else X0
        log_ev.append(float(logsumexp(ell) - np.log(len(ell))))
        if not has_t:
            continue
        om = np.exp(ell - logsumexp(ell))
        w = X0[:, :, C]
        wb = om @ w
        dw = w - wb
        kw = np.einsum("nc,nc->n", k, w)
        vv = [float(om @ np.maximum(s2 * (1 - kw), 0.0) + om @ (np.einsum("nc,cd,nd->n", dw, W, dw) / term.d))
              for term, W, s2 in zip(terms, Ws, s2s)]
        if h.private:                                                    # closed form (w = 0), as in term_fit
            wb = np.zeros(C)
            vv = [float(np.trace(W)) / max(C * term.d - 2, 1) for term, W in zip(terms, Ws)]
        wbar.append(wb)
        vbar.append(vv)
    return {"log_ev": np.array(log_ev), "w": np.array(wbar) if has_t else None,
            "v": np.array(vbar) if has_t else None}


def main_structures(cfg: ARCConfig, hyps: list, log_priors: list) -> tuple:
    """Main-term part of the v3 structure set: rows (R, m) of option indices into each main term's hypothesis list and
    their log prior (R,), in the lexicographic order of the per-term product.
      main_share 'none'               the product of the per-term lattices (v3); prior = product of the lattice priors.
                                      main_private=False drops 'private' from every term (priors renormalised).
      'support' / 'tied', private     one common non-private support S, each main term S or private (not all private),
                                      plus the all-private row; prior p(S | non-private) x prod_e q(private_e) with
                                      q(private) = the lattice prior of 'private' (for m = 1 this is the lattice).
      'support' / 'tied', no private  one common support S (any lattice element, 'private' = all private); prior = the
                                      lattice prior.
    A common support needs identical main-term lattices and priors (no per-term LLM tilt)."""
    m = len(hyps)
    lpm = [np.asarray(lp, float) for lp in log_priors]
    priv = [next(i for i, h in enumerate(H) if h.private) for H in hyps]
    if cfg.main_share == "none":
        opts = [list(range(len(H))) if cfg.main_private else [k for k in range(len(H)) if k != p]
                for H, p in zip(hyps, priv)]
        rows = np.array(list(itertools.product(*opts)), int).reshape(-1, m)
        lq = lpm if cfg.main_private else [lp - np.log1p(-np.exp(lp[p])) for lp, p in zip(lpm, priv)]
        return rows, sum(lq[i][rows[:, i]] for i in range(m))
    if cfg.main_share not in ("support", "tied"):
        raise ValueError(cfg.main_share)
    names = [h.name for h in hyps[0]]
    for H, lp in zip(hyps[1:], lpm[1:]):
        if [h.name for h in H] != names or not np.allclose(lp, lpm[0]):
            raise ValueError("a common support needs identical main-term lattices and priors")
    l0, p = lpm[0], priv[0]
    rows, lp = [], []
    if not cfg.main_private:
        for k in range(len(names)):
            rows.append([k] * m)
            lp.append(float(l0[k]))
    else:
        lq1, lq0 = float(l0[p]), float(np.log1p(-np.exp(l0[p])))
        rows.append([p] * m)
        lp.append(m * lq1)
        for k in range(len(names)):
            if k == p:
                continue
            for mask in itertools.product([0, 1], repeat=m):
                if all(mask):
                    continue
                first = mask.index(0)
                rows.append([p if b else k for b in mask])
                lp.append(float(l0[k]) + sum((lq1 if b else lq0) for i, b in enumerate(mask) if i != first))
    rows, lp = np.array(rows, int).reshape(-1, m), np.array(lp)
    order = np.lexsort(rows.T[::-1])
    return rows[order], lp[order]


def decision_weights(arc: "ARCGP", walk_cap: float) -> dict:
    """v3 Stage-1 structure weights. Structures S = (support of every main term) x (transfer form of every interaction
    term: private / transferred with its evidence-averaged non-private support). L_dec(S) = sum over held-out sources
    of the normalised walk loss of S's zero-shot mean (nested_loso); w(S) ∝ pi(S) exp(-eta L_dec(S)) with
    pi(S) = prod_main lattice prior x prod_inter 1/2 and eta = eta_rule(K, n) (or cfg.eta_dec). Returns the full
    weight table (loss, log prior, log w over all K structures), the plan for Stage 2 (top cfg.cap structures) and
    diagnostics.

    Ablations (same path): cfg.main_share / main_private restrict the main-term part of S (main_structures); 'tied'
    also replaces every main term's kriging weights by the common-simplex ones (tied_fit, outer fit and every held-out
    fit). cfg.struct_loss = 'evidence' weights S by its Stage-1 evidence instead (eta = 1; interaction 'transfer' =
    the non-private BMA evidence under the renormalised lattice prior); the walk loss is still reported."""
    cfg, fits, held = arc.cfg, arc.fits, arc.held
    E = len(fits)
    main = [e for e in range(E) if fits[e].term.kind == "main"]
    inter = [e for e in range(E) if fits[e].term.kind != "main" and cfg.terms != "main"]
    n = len(held)
    near = np.stack([r["near"] for r in held])
    obs = np.stack([r["obs"] for r in held])
    tied = cfg.main_share == "tied" and len(main) > 1                    # one main term: tied = per-term (exactly)
    if cfg.main_share == "tied" and cfg.main_private:
        raise ValueError("main_share='tied' is defined without the per-term private option (main_private=False)")
    if cfg.struct_loss not in ("walk", "evidence"):
        raise ValueError(cfg.struct_loss)
    # held-out zero-shot means per main option (H_e, n, N) and per transferred interaction (n, N)
    MU = {}
    for e in main:
        cols = []
        for r in held:
            t = r["terms"][e]
            idx = _align(fits[e].hyps, t["names"])
            if tied:
                inner = [i for i in range(arc.C) if i != r["j"]]
                Dj = arc.dictionary.restrict(inner, r["j"])
                tj = [r["terms"][q] for q in main]
                assert all(x["names"] == t["names"] for x in tj)
                tf = tied_fit([fits[q].term for q in main], t["hyps"], [x["PY"] @ x["PY"].T for x in tj], Dj,
                              arc.C - 1)
                cols.append((tf["w"] @ t["PY"])[idx])
            else:
                cols.append((t["w"] @ t["PY"])[idx])
        MU[e] = np.stack(cols, 1)
    MT = [np.stack([_bma(r["terms"][e], nonprivate=True)[0] for r in held]) for e in inter]
    taus = np.array(list(itertools.product([0, 1], repeat=len(inter))), int).reshape(2 ** len(inter), len(inter))
    Mtau = np.einsum("ti,ink->tnk", taus, np.stack(MT)) if inter else np.zeros((1, n, near.shape[1]))
    rows, lp_rows = main_structures(cfg, [fits[e].hyps for e in main], [fits[e].log_prior for e in main])
    R, nt = len(rows), len(taus)
    cap = float(walk_cap)
    loss = np.empty((R, nt))
    per = max(1, int(2e7 // max(1, nt * near.size)))
    for i0 in range(0, R, per):
        rr = rows[i0:i0 + per]
        base = np.zeros((len(rr),) + near.shape)
        for i, e in enumerate(main):
            base = base + MU[e][rr[:, i]]
        wk = walk_steps(base[:, None] + Mtau[None], near, obs, cap)
        loss[i0:i0 + per] = ((wk - 1.0) / (cap - 1.0)).sum(-1)
    loss = loss.reshape(-1)
    grids = np.concatenate([np.repeat(rows, nt, 0), np.tile(np.arange(nt), R)[:, None]], 1)
    lprior = np.repeat(lp_rows, nt) + len(inter) * np.log(0.5)
    K = len(loss)
    tf_out = None
    if tied:
        tf_out = tied_fit([fits[e].term for e in main], fits[main[0]].hyps, [arc.PY[e] @ arc.PY[e].T for e in main],
                          arc.dictionary, arc.C)
    if cfg.struct_loss == "evidence":
        if tied:
            le_main = tf_out["log_ev"][rows[:, 0]]
        else:
            le_main = sum(fits[e].log_ev[rows[:, i]] for i, e in enumerate(main))
        le_int = np.zeros(nt)
        for j, e in enumerate(inter):
            f = fits[e]
            pv = np.array([h.private for h in f.hyps])
            lpn = np.where(pv, -np.inf, f.log_prior)
            le_tr = float(logsumexp(lpn + f.log_ev) - logsumexp(lpn))
            le_int = le_int + np.where(taus[:, j] == 1, le_tr, float(f.log_ev[pv][0]))
        eta = 1.0
        lw = gibbs_weights(lprior, -(le_main[:, None] + le_int[None, :]).reshape(-1), eta)
    else:
        eta = (cfg.eta_dec if cfg.eta_dec >= 0 else eta_rule(K, n) * cfg.eta_scale)
        lw = gibbs_weights(lprior, loss, eta)
    # Stage-2 options: main = every lattice hypothesis; interaction = private / transferred (non-private BMA)
    names, ws, vs, priv = [None] * E, [None] * E, [None] * E, [None] * E
    for i, e in enumerate(main):
        f = fits[e]
        names[e] = [h.name for h in f.hyps]
        ws[e], vs[e] = (tf_out["w"], tf_out["v"][:, i]) if tied else (f.w_bar, f.v_bar)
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
    full = np.zeros((K, E), int)
    for i, e in enumerate(main):
        full[:, e] = grids[:, i]
    for j, e in enumerate(inter):
        full[:, e] = taus[grids[:, -1], j]
    order = np.argsort(-lw, kind="stable")[:cfg.cap]
    plan = StructurePlan(names, ws, vs, priv, full[order], lw[order] - logsumexp(lw[order]))
    pw = np.exp(lw)
    marg = {}
    for e in range(E):
        acc = np.zeros(len(names[e]))
        np.add.at(acc, full[:, e], pw)
        marg[fits[e].term.name] = {nm: float(a) for nm, a in zip(names[e], acc)}
    s_map = int(order[0])
    # how much weight sits on structures without per-term routing: every main term on one support ('common'), or every
    # non-private main term on one support ('common_np' = the shared_support space); prior masses for reference
    fm = full[:, main]
    pm = np.array([priv[e] for e in main])
    same_lat = all(names[e] == names[main[0]] for e in main)
    common = (fm == fm[:, :1]).all(1)
    npm = fm != pm[None]
    first = fm[np.arange(K), npm.argmax(1)]
    common_np = (~npm | (fm == first[:, None])).all(1)
    p0 = np.exp(lprior - logsumexp(lprior))
    nan = float("nan")
    return {"plan": plan, "loss": loss, "log_prior": lprior, "log_w": lw, "eta": float(eta), "K": int(K), "n": int(n),
            "map": {fits[e].term.name: names[e][full[s_map, e]] for e in range(E)}, "map_w": float(pw[s_map]),
            "map_loss": float(loss[s_map] / n * (cap - 1) + 1), "min_mean_walk": float(loss.min() / n * (cap - 1) + 1),
            "ess": float(1.0 / np.sum(pw ** 2)), "marginals": marg, "kept_mass": float(np.exp(logsumexp(lw[order]))),
            "common_mass": float(pw[common].sum()) if same_lat else nan,
            "common_np_mass": float(pw[common_np].sum()) if same_lat else nan,
            "prior_common_mass": float(p0[common].sum()) if same_lat else nan,
            "prior_common_np_mass": float(p0[common_np].sum()) if same_lat else nan,
            "mean_walk_w": float(pw @ loss / n * (cap - 1) + 1)}


# ================================================================================================ presets
_V2 = dict(hset="lattice", prior="size", terms="full", gate="csl", n_beta=21, beta_halfwidth=2.5, sigma_beta=1.0,
           acquisition="ei", cap=512, prune=1e-2)
PRESETS = {
    "spec": {},                                                   # phase-1 specification (SYNTHESIS §1.11)
    "v2": dict(_V2),                                              # frozen v2 recipe (DIAGNOSIS_v2 §5, C1-C5)
    "v2-amls": {**_V2, "gate": "amls"},                           # v2 with the argmax-log-score gate (§8.3)
    "v2-main": {**_V2, "terms": "main", "gate": "none"},          # v2, interactions private
    "v3": {**_V2, "gate": "none", "structure": "decision"},       # v3: decision-focused Gibbs structure weights
    # v3 structure-space ablations (same code path; scripts/arcgp/ablation_shared.py)
    "shared_support": {**_V2, "gate": "none", "structure": "decision", "main_share": "support"},
    "shared_no_private": {**_V2, "gate": "none", "structure": "decision", "main_share": "support",
                          "main_private": False},
    "shared_tied": {**_V2, "gate": "none", "structure": "decision", "main_share": "tied", "main_private": False},
}


def preset(name: str, **overrides) -> ARCConfig:
    """ARCConfig of a named model version; corner presets of the heuristic arms are CornerSpec (see CORNERS)."""
    return ARCConfig(**{**PRESETS[name], **overrides})


# ================================================================================================ corners (§8.1)
CORNERS = {
    "uniform": "pool support with pi_I -> 0: T = 11^T + delta I, kriging weights -> 1/C (UniformStructure)",
    "route": "support {r(f)} per main term with pi_0, pi_I -> 0: weights -> 1/n_a on the n_a sources sharing the "
             "target's attribute value; no such source -> pool (AttributeRouting; chem_role / llm_role arms)",
    "flat": "support = all attributes, equal pi, nugget limit pi_I -> 1: T^-1 k -> k / pi_I, weights proportional to "
            "the share of matching attributes, clipped below at eps (FlatAttributeStructure)",
    "similarity": "support {s^gamma} (Schur power, PSD), nugget limit: weights proportional to max(s, eps)^gamma; gamma "
                  "by hard argmax of the LOO main-effect profile correlation (SimilarityStructure)",
    "data": "hard MAP over {pool} + {route(a)} by the same-minus-different profile-correlation statistic (method-of-"
            "moments estimate of the same covariance model; DataLearnedStructure)",
    "gate": "structure gate: per factor S in {proposal, fallback}, eta -> inf Gibbs selection with loss = -LOO "
            "agreement (GatedStructure)",
    "forms": "transfer form of the interaction terms: main (all private), hybrid (factor-averaged source weights), "
             "full (one shared weight vector for every term); 'gate' = eta -> inf Gibbs selection with loss = -LOO "
             "top-5 relative outcome (ChemHarness.select_form)",
    "ridge": "Stage 2 = GP posterior mean, kernel alpha^-1 (Phi Phi^T + m m^T), unit noise, flat intercept, after 2 "
             "observations; equal to OnlineCorrector up to an additive constant (RidgeStage2)",
    "spec": "phase-1 ARC-GP (preset('spec'))",
}


@dataclass
class SourceEffects:
    """Source statistics on the relative scale used by the corners (scaling 'max': y / max_c, centred on the observed
    mean). Level effects = observed-cell level means minus the mean (= P_f y_rel on complete grids)."""
    rel: np.ndarray
    mu: np.ndarray
    level: list
    has: list
    main: list
    resid: np.ndarray
    full: np.ndarray


def source_effects(Y: np.ndarray, basis: AnovaBasis) -> SourceEffects:
    Y = np.atleast_2d(np.asarray(Y, float))
    C = len(Y)
    codes = basis.codes
    rel = np.empty_like(Y)
    for c in range(C):
        o = ~np.isnan(Y[c])
        mx = Y[c][o].max() if o.any() else 0.0
        rel[c] = Y[c] / mx if mx > 0 else Y[c]
    obs = ~np.isnan(rel)
    mu = np.array([rel[c][obs[c]].mean() for c in range(C)])
    level, has, main = [], [], []
    for f, L in enumerate(basis.shape):
        lev, hs = np.zeros((C, L)), np.zeros((C, L), bool)
        for l in range(L):
            m = codes[:, f] == l
            for c in range(C):
                v = rel[c, m & obs[c]]
                if len(v):
                    lev[c, l], hs[c, l] = v.mean() - mu[c], True
        level.append(lev)
        has.append(hs)
        main.append(lev[:, codes[:, f]])
    full = np.where(obs, rel - mu[:, None], 0.0)
    resid = np.where(obs, rel - mu[:, None] - sum(main), 0.0)
    return SourceEffects(rel, mu, level, has, main, resid, full)


@dataclass
class CornerSpec:
    """A heuristic arm as a corner of ARC-GP (CORNERS). kind: source-weight corner; form: interaction transfer form
    ('main' | 'hybrid' | 'full' | 'gate' = transfer-form gate); Stage 2 = RidgeStage2(alpha, start_after)."""
    kind: str = "uniform"
    route: dict = field(default_factory=dict)
    attrs: tuple = ()
    gammas: tuple = (0.0, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0)
    eps: float = 0.02
    min_sources: int = 3
    proposal: "CornerSpec | None" = None
    fallback: "CornerSpec | None" = None
    tolerance: float = 0.0
    form: str = "main"
    top: int = 5
    alpha: float = 10.0
    start_after: int = 2


def blup_weights(kernels: list, pi, src, t) -> np.ndarray:
    """Kriging weights T^-1 k of the target row t, T = sum_b pi_b G_b[src, src], k = sum_b pi_b G_b[src, t]."""
    src = list(src)
    T = sum(p * G[np.ix_(src, src)] for p, G in zip(pi, kernels))
    k = sum(p * G[src, t] for p, G in zip(pi, kernels))
    return np.linalg.solve(T, k)


def _corr(x, y) -> float:
    with np.errstate(invalid="ignore", divide="ignore"):
        return float(np.corrcoef(x, y)[0, 1])


class Corner:
    """Heuristic arms as ARC-GP corners on one table. Y: (C_all, N) raw responses (NaN = missing) of all campaigns;
    attrs: attribute -> values per campaign; sim: (C_all, C_all) similarity; cells: per campaign the grid indices of
    its candidates in the campaign's own order (the harness's candidate order)."""
    FORMS = ("main", "full", "hybrid")

    def __init__(self, spec: CornerSpec, basis: AnovaBasis, Y: np.ndarray, attrs: dict | None = None, sim=None,
                 cells=None):
        self.spec, self.basis = spec, basis
        self.Y = np.atleast_2d(np.asarray(Y, float))
        self.eff = source_effects(self.Y, basis)
        self.attrs = {a: np.array([str(x) for x in v]) for a, v in (attrs or {}).items()}
        self.sim = None if sim is None else np.asarray(sim, float)
        self.cells = cells if cells is not None else [np.where(~np.isnan(r))[0] for r in self.Y]
        self.last_gamma = None
        self._pair: dict = {}

    # ------------------------------------------------------------------------------------- source weights (BLUP limits)
    def _route(self, attr, ti, src, eps=0.0):
        if attr is None:
            return np.ones(len(src))
        v = self.attrs[attr]
        w = np.where(v[src] == v[ti], 1.0, eps)
        return np.ones(len(src)) if np.all(w <= eps) else w

    def calibrate_gamma(self, src, spec: CornerSpec) -> float:
        if len(src) < 3:
            return 1.0
        e = self.eff
        best, best_g = -np.inf, spec.gammas[0]
        for g in spec.gammas:
            tot, n = 0.0, 0
            for i, t in enumerate(src):
                rest = [s for j, s in enumerate(src) if j != i]
                w = np.array([max(spec.eps, min(1.0, float(self.sim[t, s]))) for s in rest]) ** g
                for f in range(self.basis.m):
                    lv = e.has[f][t]
                    if lv.sum() < 3:
                        continue
                    pred = (w @ e.level[f][rest][:, lv]) / w.sum()
                    true = e.level[f][t, lv]
                    if pred.std() > 0 and true.std() > 0:
                        tot += _corr(pred, true)
                        n += 1
            m = tot / n if n else -np.inf
            if m > best + 1e-12:
                best, best_g = m, g
        return best_g

    def _pair_r(self, f, i, j) -> float:
        key = (f, min(i, j), max(i, j))
        if key not in self._pair:
            e = self.eff
            lv = e.has[f][i] & e.has[f][j]
            self._pair[key] = _corr(e.level[f][i, lv], e.level[f][j, lv]) if lv.sum() >= 3 else np.nan
        return self._pair[key]

    def data_route(self, src, spec: CornerSpec) -> list:
        """Per factor: argmax over attributes of mean(same-attribute r) - mean(different-attribute r) if > 0, else None."""
        out = []
        for f in range(self.basis.m):
            gain = {}
            for a in spec.attrs:
                v = self.attrs[a]
                same, diff = [], []
                for ii, s1 in enumerate(src):
                    for s2 in src[ii + 1:]:
                        r = self._pair_r(f, s1, s2)
                        if np.isfinite(r):
                            (same if v[s1] == v[s2] else diff).append(r)
                if same and diff:
                    gain[a] = float(np.mean(same) - np.mean(diff))
            best = max(gain, key=gain.get) if gain else None
            out.append(best if best is not None and gain[best] > 0 else None)
        return out

    def loo_agreement(self, spec: CornerSpec, src, f: int) -> float:
        e = self.eff
        rs = []
        for i, t in enumerate(src):
            rest = [s for j, s in enumerate(src) if j != i]
            if not rest:
                continue
            w = self.factor_weights(t, rest, spec)[f]
            tot = w.sum()
            if tot <= 0:
                continue
            lv = e.has[f][t]
            if lv.sum() < 3:
                continue
            pred = (w @ e.level[f][rest][:, lv]) / tot
            y = e.level[f][t, lv]
            if pred.std() > 0 and y.std() > 0:
                rs.append(_corr(pred, y))
        return float(np.mean(rs)) if rs else float("nan")

    def factor_weights(self, ti: int, src, spec: CornerSpec | None = None) -> list:
        """Raw (unnormalised) source weights per main factor for target ti -- the corner's kriging weights."""
        spec = spec or self.spec
        src = list(src)
        m = self.basis.m
        k = spec.kind
        if k == "uniform":
            return [np.ones(len(src)) for _ in range(m)]
        if k == "route":
            return [self._route(spec.route.get(f), ti, src) for f in self.basis.factor_names]
        if k == "flat":
            share = np.mean([self.attrs[a][src] == self.attrs[a][ti] for a in spec.attrs], 0)
            w = np.maximum(spec.eps, share)
            return [w.copy() for _ in range(m)]
        if k == "similarity":
            g = self.calibrate_gamma(src, spec)
            self.last_gamma = g
            w = np.array([max(spec.eps, min(1.0, float(self.sim[ti, s]))) for s in src]) ** g
            return [w.copy() for _ in range(m)]
        if k == "data":
            if len(src) < spec.min_sources:
                return [np.ones(len(src)) for _ in range(m)]
            return [self._route(a, ti, src) for a in self.data_route(src, spec)]
        if k == "gate":
            wp = self.factor_weights(ti, src, spec.proposal)
            if len(src) < spec.min_sources:
                return wp
            wf = self.factor_weights(ti, src, spec.fallback)
            out = []
            for f in range(m):
                ap, af = self.loo_agreement(spec.proposal, src, f), self.loo_agreement(spec.fallback, src, f)
                # eta -> inf Gibbs selection between {proposal, fallback} with loss = -agreement (ties -> proposal)
                accept = not np.isfinite(af) or (np.isfinite(ap) and ap >= af - spec.tolerance)
                out.append(wp[f] if accept else wf[f])
            return out
        raise ValueError(k)

    # ------------------------------------------------------------------------------------- transferred mean
    def prior(self, ti: int, src, form: str, cells=None, W=None) -> np.ndarray:
        """Zero-shot mean on the target's cells: sum_f P_f Y_rel^T w_f (+ interaction terms with the factor-averaged
        weights: 'hybrid' adds the residual terms, 'full' transfers every term with that one weight vector)."""
        src = np.asarray(list(src), int)
        cells = self.cells[ti] if cells is None else cells
        W = self.factor_weights(ti, list(src)) if W is None else W
        e = self.eff
        out = np.zeros(len(cells))
        if form in ("main", "hybrid"):
            for f, w in enumerate(W):
                tot = np.maximum(w, 0.0).sum()
                if tot <= 0:
                    continue
                pos = w > 0
                out = out + (w[pos] / tot) @ e.main[f][src[pos]][:, cells]
            if form == "main":
                return out
        ps = np.mean(W, 0)
        pos = ps > 0
        tot = ps[pos].sum()
        if tot <= 0:
            return out
        M = e.full if form == "full" else e.resid
        return out + (ps[pos] / tot) @ M[src[pos]][:, cells]

    def select_form(self, src) -> tuple:
        """Transfer-form gate: loss(form) = -mean over held-out sources of the top-`top` relative outcome of the form's
        LOO prior; hard argmin (eta -> inf, first in FORMS order on ties)."""
        src = list(src)
        if len(src) < 3:
            return "main", {}
        Wt = {}
        for i, t in enumerate(src):
            rest = [s for j, s in enumerate(src) if j != i]
            Wt[t] = (rest, self.factor_weights(t, rest))
        score = {}
        for form in self.FORMS:
            rs = []
            for t in src:
                rest, W = Wt[t]
                p = self.prior(t, rest, form, W=W)
                y = self.Y[t, self.cells[t]]
                if y.max() > 0:
                    rs.append(float(np.mean(y[np.argsort(-p)[:self.spec.top]]) / y.max()))
            score[form] = float(np.mean(rs)) if rs else float("-inf")
        loss = np.array([-score[f] for f in self.FORMS])
        return self.FORMS[int(np.argmin(loss))], score

    def target_prior(self, ti: int, src) -> tuple:
        """(prior on the target's cells, transfer form used, gate scores)."""
        form, sc = self.spec.form, {}
        if form == "gate":
            form, sc = self.select_form(src) if self.basis.m > 1 else ("main", {})
        return self.prior(ti, src, form), form, sc

    def campaign(self, ti: int, src, y_obs: np.ndarray, budget: int, seed: int, prior=None) -> list:
        """Sequential campaign with RidgeStage2 and the harness's tie-break (acquire.SequentialPlanner: scores rounded to
        12 decimals plus a 1e-9 jitter drawn from default_rng(seed)). y_obs: observed values on the target's cells."""
        prior = self.target_prior(ti, src)[0] if prior is None else prior
        codes = self.basis.codes[self.cells[ti]]
        st2 = RidgeStage2(codes, self.basis.shape, self.spec.alpha, self.spec.start_after)
        jit = np.random.default_rng(seed).random(len(prior)) * 1e-9
        O = []
        for _ in range(min(budget, len(prior))):
            s = np.round(st2.scores(prior, O, y_obs[O]), 12) + jit
            s[O] = -np.inf
            O.append(int(np.argmax(s)))
        return O


class RidgeStage2:
    """Ridge corner of Stage 2: posterior mean of the GP with kernel alpha^-1 X X^T, X = [one-hot levels, prior], unit
    noise and a flat-prior intercept, on residuals from the prior; no update before `start_after` observations. scores()
    is the harness's centred kernel ridge (memory.OnlineCorrector), which equals gp_mean() minus a constant."""

    def __init__(self, codes: np.ndarray, shape, alpha: float = 10.0, start_after: int = 2):
        codes = np.asarray(codes, int)
        self.Phi = np.hstack([(codes[:, [f]] == np.arange(L)[None]).astype(float) for f, L in enumerate(shape)])
        self.alpha, self.start_after = alpha, start_after

    def scores(self, prior: np.ndarray, O, yO) -> np.ndarray:
        O = list(O)
        if len(O) < self.start_after:
            return np.array(prior, float).copy()
        X = np.hstack([self.Phi, prior[:, None], np.ones((len(prior), 1))])
        Xo = X[O]
        eo = np.asarray(yO, float) - prior[O]
        Xc, ec = Xo - Xo.mean(0), eo - eo.mean()
        a = np.linalg.solve(Xc @ Xc.T + self.alpha * np.eye(len(O)), ec)
        return prior + X @ (Xc.T @ a)

    def gp_mean(self, prior: np.ndarray, O, yO) -> np.ndarray:
        """Explicit GP form: e = c 1 + f + noise, f ~ GP(0, alpha^-1 X X^T), c flat (GLS), noise variance 1."""
        O = list(O)
        if len(O) < self.start_after:
            return np.array(prior, float).copy()
        X = np.hstack([self.Phi, prior[:, None]])
        K = X @ X.T / self.alpha
        e = np.asarray(yO, float) - prior[O]
        S = K[np.ix_(O, O)] + np.eye(len(O))
        one = np.ones(len(O))
        Si1, Sie = np.linalg.solve(S, one), np.linalg.solve(S, e)
        c = (one @ Sie) / (one @ Si1)
        return prior + c + K[:, O] @ np.linalg.solve(S, e - c)


def corner_spec(kind: str, form: str = "main", **kw) -> CornerSpec:
    """Corner presets: 'uniform', 'route' (route=...), 'flat' (attrs=...), 'similarity', 'data' (attrs=...),
    'gate' (proposal=..., fallback=...); form 'main' | 'hybrid' | 'full' | 'gate' (= the 'forms' corner)."""
    return CornerSpec(kind=kind, form=form, **kw)

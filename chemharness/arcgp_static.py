"""ARC-GP-static: ARC-GP in the zero-source limit, for one static screening question.

Setting (RxnOptBench precedent subsets). A question shows n candidate condition sets x_1..x_n from one published
screening table and r measured precedent rows (o_k, y_k) from the same table; the task is to pick the best candidate.

Model
-----
    y(x) = mu + m(x) + f(x) + eps,      eps ~ N(0, sigma^2) on measured rows,   mu ~ flat (improper)
    f    = sum_{e main} f_e + sum_{e pair} f_e,    f_e ~ GP(0, s^2 k_e) (main),  GP(0, g s^2 k_e) (pair)
    k_e(x, x') = (N / d_e) P_e(x, x') = prod_{f in e} (L_f [x_f = x'_f] - 1) / (L_f - 1)
    m(x) = alpha z_llm(x) + beta c(x)   (+ alpha_r z_refs(x), optional)

k_e is ARC-GP's ANOVA-term covariance: the orthogonal projector P_e of `arcgp.AnovaBasis` on the grid spanned by the
levels that occur in the question (L_f identity-resolved levels of factor f, from `design.DesignCompiler`), scaled to
unit variance per cell (tests check the closed form against `AnovaBasis.projector`). With C = 0 sources every term is
private (there is nothing to transfer), Stage 1 is empty, and ARC-GP's Stage 2 is the GP above with the intercept
integrated out. ARC-GP's interaction gate (`csl_gate`) is a sum over held-out sources; at C = 0 the sum is empty and,
since "transfer" and "private" coincide, the gate reduces to the prior variance g s^2 of the private pair terms, a
hyperparameter fitted on development papers (g = 0: main effects only). Terms of order >= 3 are left in the noise.

Prior mean (all features standardised over the candidates; zero sd -> 0):
  z_llm   the LLM's yield estimates for the candidates without precedents (control twin); an observed row identical to
          a candidate takes that candidate's value, any other observed row 0 (the candidate average);
  z_refs  optional: the LLM's estimates with the precedents in the prompt (what DSD falls back to);
  c       design-centre (overlap) score, a structural prior for "the authors' standard conditions are best" (paper,
          Proposition A.2: in a one-factor-at-a-time table the point sharing most levels with the others is the
          standard condition set). Two definitions (StaticConfig.centre):
            'cand'  mean number of factor levels a point shares with the (other) candidates -- DSD's design centre;
            'table' the same over the whole compiled table design, candidates and measured rows: precedent rows of a
                    screening table sit at the standard levels of the factors they do not vary, so a candidate at the
                    level shared by the precedent rows is central. Added after the first evaluation (see
                    runs/results/arcgp/static.md): on single-varying questions the candidate-only score is constant.

Conditioning is exact universal kriging (flat intercept). Decision: the candidate with the highest posterior
probability of being the best among the candidates, P_j = P(g(x_j) = max_k g(x_k) | y), g = mu + m + f (Monte Carlo
with common random numbers; candidates with equal posterior mean and variance are exchangeable and share their
probability). Ablation: argmax of the posterior mean.

Corners (`corner_config`; tests/test_arcgp_static.py; paper appendix "Corner equivalences")
---------------------------------------------------------------------------------------------
  level    single-varying question, posterior mean, vague prior sigma^2 / s^2 -> 0, then the table-centre prior and
           the LLM as lexicographic tie-breakers (beta_table, alpha -> 0+). The posterior mean of a candidate is the
           mean outcome of its level if that level was measured, otherwise the mean of the measured level means (the
           GLS intercept). With several measured levels the argmax is the set of candidates at the best measured level
           whenever that level is a candidate's level (DSD's level rule, 'defined' case); when a single level was
           measured it ties with the unmeasured levels and the table-centre prior selects it (the level shared by the
           precedent rows); the LLM ranks within the set; when no candidate level was measured every candidate ties and
           the LLM decides (DSD's fallback). The two differ only when the best measured row is not at a candidate level
           but another candidate level was measured (the GP uses that measurement, DSD ignores it), when rows of the
           best level disagree while other levels were measured too (GP: level mean, DSD: best row), and when the best
           value is tied across levels (DSD: row order).
  centre   beta -> inf with uninformative observations (sigma -> inf), alpha -> 0+: argmax c = the design centre,
           ties broken by the LLM prior (= design.design_centre(design, tiebreak=prior)).
  llm      alpha dominant: argmax of the LLM prior (DSD's fallback; alpha_r dominant = the with-precedents output).
  dsd_all  DSD's all-varying override (centre unless the relative prior prefers another option by more than tau)
           is exact with the indicator feature c = 1[x = centre], the relative prior p = y / max y as the LLM feature,
           beta / alpha = tau, uninformative observations and ties resolved towards the centre.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field, replace

import numpy as np

from . import rxnopt
from .design import DesignCompiler, precedent_value
from .types import Condition, Decision, Design, Observation, Provenance, Source

__all__ = ["StaticConfig", "StaticQuestion", "compile_question", "term_kernel", "overlap_raw", "point_feature",
           "posterior", "p_best", "tied_sets", "ARCGPStatic", "corner_config", "lexargmax", "TIE_TOL"]

TIE_TOL = 1e-6


# ================================================================================================ design
def compile_question(it: rxnopt.Item, scope: str = "question", compiler: DesignCompiler | None = None) -> Design:
    """Identity-resolved design of one question.

    scope 'question': the factors that vary among the candidates (DesignCompiler.compile, as DSD).
    scope 'table'   : every factor that varies in the source table (it.varying_keys); candidates sit at the question's
                      fixed levels of the factors they do not vary, precedent rows at their own levels. Precedent rows
                      often differ from the candidates in those factors; the 'question' scope treats them as
                      replicates of the candidates' level, the 'table' scope models the difference."""
    comp = compiler or DesignCompiler()
    if scope == "question":
        return comp.compile(it)
    if scope != "table":
        raise ValueError(scope)
    qf = comp.varying_factors(it)
    factors = tuple(qf) + tuple(k for k in dict.fromkeys(it.varying_keys) if k not in qf)
    cands = []
    for o in it.options:
        cells = {f: (o.get(f, []) if f in qf else it.fixed.get(f, it.constant.get(f, []))) for f in factors}
        cands.append(comp.condition(cells, factors))
    obs = []
    for ref in it.refs:
        v = precedent_value(ref)
        if v is None:
            continue
        conds = ref.get("conditions", {})
        cells = {f: rxnopt._vals(conds.get(f)) for f in factors}
        obs.append(Observation(comp.condition(cells, factors), v, campaign=it.doi))
    kind = "single" if it.subset.startswith("single") else "all"
    return Design(factors, cands, obs, campaign=it.doi, kind=kind)


def term_kernel(codes_a: np.ndarray, codes_b: np.ndarray, L, part) -> np.ndarray:
    """(N / d_e) P_e between cells with level codes codes_a (p, m) and codes_b (q, m): the ANOVA-term covariance with
    unit per-cell variance, prod_{f in part} (L_f [a_f = b_f] - 1) / (L_f - 1)."""
    K = np.ones((len(codes_a), len(codes_b)))
    for f in part:
        eq = (codes_a[:, f][:, None] == codes_b[:, f][None, :]).astype(float)
        K = K * (L[f] * eq - 1.0) / (L[f] - 1.0)
    return K


def overlap_raw(codes: np.ndarray, n: int, table: bool = False) -> np.ndarray:
    """Mean number of factor levels each point shares with the candidates (rows 0..n-1 of `codes`), leaving out the
    point itself for a candidate and one identical candidate for an observed row. table=True: with every other point
    of the design (candidates and measured rows)."""
    P, m = codes.shape
    if table:
        return _overlap_table(codes, n)
    shared = (codes[:, None, :] == codes[None, :n, :]).sum(-1).astype(float)      # (P, n)
    out = np.empty(P)
    for p in range(P):
        if p < n:
            out[p] = (shared[p].sum() - m) / max(n - 1, 1)
        elif (shared[p] == m).any():
            out[p] = (shared[p].sum() - m) / max(n - 1, 1)
        else:
            out[p] = shared[p].mean()
    return out


def _overlap_table(codes: np.ndarray, n: int) -> np.ndarray:
    """Centrality in the whole compiled table: mean number of levels shared with the other design points, counting each
    distinct candidate condition once (two option strings that resolve to the same condition are one design point) and
    every measured row (real experiments: their multiplicity marks the table's standard levels). A measured row identical
    to a candidate takes that candidate's value."""
    P, m = codes.shape
    _, first = np.unique(codes[:n], axis=0, return_index=True)
    D = codes[:n][np.sort(first)]
    rows = codes[n:]
    out = np.empty(P)
    for p in range(P):
        if p < n:
            sd = (D == codes[p]).sum(1)
            so = (rows == codes[p]).sum(1)
            out[p] = (sd.sum() - m + so.sum()) / max(len(D) - 1 + len(rows), 1)
    for p in range(n, P):
        same = np.flatnonzero((codes[:n] == codes[p]).all(1))
        if len(same):
            out[p] = out[same[0]]
        else:
            sd = (D == codes[p]).sum(1)
            so = (rows == codes[p]).sum(1)
            out[p] = (sd.sum() + so.sum() - m) / max(len(D) + len(rows) - 1, 1)
    return out


def _standardise(v: np.ndarray, n: int) -> np.ndarray:
    sd = v[:n].std()
    if not np.isfinite(sd) or sd < 1e-12:
        return np.zeros_like(v, dtype=float)
    return (v - v[:n].mean()) / sd


def point_feature(scores, codes: np.ndarray, n: int) -> np.ndarray:
    """Candidate scores (length n, or None) -> standardised feature on all points: an observed row identical to one or
    more candidates takes their mean value, any other row 0 (the candidate average)."""
    P = len(codes)
    if scores is None:
        return np.zeros(P)
    v = np.asarray(scores, float)
    sd = v.std()
    if not np.isfinite(sd) or sd < 1e-12:
        return np.zeros(P)
    z = (v - v.mean()) / sd
    out = np.zeros(P)
    out[:n] = z
    for p in range(n, P):
        same = np.flatnonzero((codes[:n] == codes[p]).all(1))
        if len(same):
            out[p] = z[same].mean()
    return out


@dataclass
class StaticQuestion:
    """Numeric view of one compiled question: candidates are rows 0..n-1, observed rows n..n+r-1."""
    factors: tuple                  # non-constant factors (L_f >= 2)
    codes: np.ndarray               # (n + r, m) level codes
    L: np.ndarray                   # (m,) levels per factor
    n: int
    y: np.ndarray                   # (r,) observed outcomes (0-100 scale)
    K_main: np.ndarray              # (n + r, n + r) sum of main-term kernels
    K_pair: np.ndarray              # (n + r, n + r) sum of pair-term kernels
    feats: dict = field(default_factory=dict)   # name -> (n + r,) standardised mean features

    @property
    def r(self) -> int:
        return len(self.y)

    @classmethod
    def from_design(cls, design: Design, llm=None, refs=None, extra: dict | None = None) -> "StaticQuestion":
        pts = list(design.candidates) + [o.condition for o in design.observed]
        n, P = design.n, len(pts)
        cols, keep, L = [], [], []
        for f in design.factors:
            lv = {}
            col = np.array([lv.setdefault(c[f], len(lv)) for c in pts])
            if len(lv) >= 2:
                cols.append(col)
                keep.append(f)
                L.append(len(lv))
        codes = np.stack(cols, 1) if cols else np.zeros((P, 0), int)
        L = np.asarray(L, float)
        m = len(keep)
        Km = sum((term_kernel(codes, codes, L, (f,)) for f in range(m)), np.zeros((P, P)))
        Kp = sum((term_kernel(codes, codes, L, u) for u in itertools.combinations(range(m), 2)), np.zeros((P, P)))
        feats = {"llm": point_feature(llm, codes, n), "refs": point_feature(refs, codes, n),
                 "centre": _standardise(overlap_raw(codes, n), n) if m else np.zeros(P),
                 "centre_table": _standardise(overlap_raw(codes, n, table=True), n) if m else np.zeros(P)}
        for k, v in (extra or {}).items():                      # custom features: candidate values, observed rows 0
            v = np.asarray(v, float)
            feats[k] = np.concatenate([v[:n], np.zeros(P - n)]) if len(v) == n else v
        y = np.array([o.value for o in design.observed], float)
        return cls(tuple(keep), codes, L, n, y, Km, Kp, feats)


# ================================================================================================ inference
def posterior(q: StaticQuestion, s: float, sigma: float, gate: float):
    """Exact GP posterior over the candidates with the intercept integrated out (flat prior; universal kriging).

    Returns (H, Sigma): posterior mean = H y + sum_k w_k (phi_k[C] - H phi_k[O]) for mean features phi_k with weights
    w_k, posterior covariance Sigma (n x n). Without observations H is empty and Sigma = the prior covariance of the
    candidates (the common intercept does not change any ranking)."""
    n, r = q.n, q.r
    K = s ** 2 * (q.K_main + gate * q.K_pair)
    Kcc = K[:n, :n]
    if r == 0:
        return np.zeros((n, 0)), Kcc.copy()
    A = K[n:, n:] + sigma ** 2 * np.eye(r)
    Kco = K[:n, n:]
    Ai = np.linalg.inv(A)
    Ai = 0.5 * (Ai + Ai.T)
    Ai1 = Ai.sum(1)
    den = float(Ai1.sum())
    u = 1.0 - Kco @ Ai1
    H = Kco @ Ai + np.outer(u, Ai1) / den
    Sig = Kcc - Kco @ Ai @ Kco.T + np.outer(u, u) / den
    return H, 0.5 * (Sig + Sig.T)


def mean_parts(q: StaticQuestion, H: np.ndarray, names) -> tuple[np.ndarray, np.ndarray]:
    """(H y, G) with G[k] = phi_k[C] - H phi_k[O], so the posterior mean for weights w is H y + w @ G."""
    n = q.n
    base = H @ q.y if q.r else np.zeros(n)
    G = np.stack([q.feats[k][:n] - (H @ q.feats[k][n:] if q.r else 0.0) for k in names]) if names else np.zeros((0, n))
    return base, G


def sqrt_psd(S: np.ndarray) -> np.ndarray:
    w, V = np.linalg.eigh(S)
    return V * np.sqrt(np.clip(w, 0.0, None))


def p_best(mu: np.ndarray, Sigma: np.ndarray, eps: np.ndarray, tol: float = 1e-9) -> np.ndarray:
    """P(candidate j is the best) for posterior means mu (Q, n) sharing covariance Sigma, by Monte Carlo with the
    standard normal draws eps (S, n) (common random numbers). Exact ties in a draw split the credit; candidates with
    equal posterior mean and variance are exchangeable and share their probability (removes Monte Carlo noise)."""
    mu = np.atleast_2d(mu)
    E = eps @ sqrt_psd(Sigma).T                                   # (S, n)
    X = mu[:, None, :] + E[None]
    mx = X.max(-1, keepdims=True)
    hit = X >= mx - tol * (1.0 + np.abs(mx))
    P = (hit / hit.sum(-1, keepdims=True)).mean(1)               # (Q, n)
    var = np.diag(Sigma)
    sv = np.abs(var[:, None] - var[None, :]) <= TIE_TOL * (1.0 + np.abs(var[:, None]))
    sm = np.abs(mu[:, :, None] - mu[:, None, :]) <= TIE_TOL * (1.0 + np.abs(mu[:, :, None]))
    same = sm & sv[None]
    return np.einsum("qjk,qk->qj", same, P) / same.sum(-1)


def tied_sets(score: np.ndarray, tol: float = TIE_TOL) -> np.ndarray:
    """Boolean (Q, n) mask of the candidates tied at the maximum of each row of `score`."""
    score = np.atleast_2d(score)
    mx = score.max(-1, keepdims=True)
    return score >= mx - tol * (1.0 + np.abs(mx))


def lexargmax(keys, tol: float = TIE_TOL) -> int:
    """argmax of keys[0]; ties (within tol) broken by keys[1], keys[2], ..., then by the lowest index."""
    cand = np.arange(len(keys[0]))
    for k in keys:
        k = np.asarray(k, float)[cand]
        cand = cand[k >= k.max() - tol * (1.0 + abs(k.max()))]
        if len(cand) == 1:
            break
    return int(cand[0])


# ================================================================================================ model
@dataclass(frozen=True)
class StaticConfig:
    """ARC-GP-static hyperparameters (yield points; feature weights per standard deviation of the feature)."""
    scope: str = "question"         # 'question' | 'table' (compile_question)
    s: float = 10.0                 # prior sd of every main term (per cell)
    sigma: float = 5.0              # noise sd of an observed row
    gate: float = 0.0               # pair-term variance as a fraction of s^2 (zero-source interaction gate)
    alpha: float = 0.0              # weight of z_llm (LLM prior without precedents)
    alpha_refs: float = 0.0         # weight of z_refs (LLM output with precedents in the prompt)
    beta: float = 0.0               # weight of the design-centre score c
    centre: str = "cand"            # 'cand' (overlap with the candidates) | 'table' (with candidates and measured rows)
    decision: str = "pbest"         # 'pbest' (P(best), default) | 'mean' (posterior mean, ablation)
    n_samples: int = 4000
    tiebreak: tuple = ()            # feature names used to break exact ties of the decision score (corners)
    weights: tuple = ()             # extra (feature, weight) pairs, e.g. corner features

    @property
    def centre_feature(self) -> str:
        return {"cand": "centre", "table": "centre_table"}[self.centre]

    def feature_weights(self) -> dict:
        w = {"llm": self.alpha, "refs": self.alpha_refs, self.centre_feature: self.beta}
        w.update(dict(self.weights))
        return {k: v for k, v in w.items() if v != 0.0}


class ARCGPStatic:
    """ARC-GP-static decision for one question (see module docstring)."""

    def __init__(self, config: StaticConfig | None = None):
        self.cfg = config or StaticConfig()

    def scores(self, q: StaticQuestion, seed: int = 0) -> dict:
        cfg = self.cfg
        H, Sig = posterior(q, cfg.s, cfg.sigma, cfg.gate)
        w = cfg.feature_weights()
        base, G = mean_parts(q, H, list(w))
        mu = base + np.asarray(list(w.values())) @ G if w else base
        out = {"mean": mu, "sd": np.sqrt(np.clip(np.diag(Sig), 0, None))}
        if cfg.decision == "pbest":
            eps = np.random.default_rng(seed).standard_normal((cfg.n_samples, q.n))
            out["pbest"] = p_best(mu[None], Sig, eps)[0]
        return out

    def decide(self, q: StaticQuestion, seed: int = 0) -> Decision:
        sc = self.scores(q, seed)
        primary = sc["pbest"] if self.cfg.decision == "pbest" else sc["mean"]
        keys = [primary] + ([sc["mean"]] if self.cfg.decision == "pbest" else []) + \
               [q.feats[k][:q.n] for k in self.cfg.tiebreak]
        j = lexargmax(keys)
        src = Source.DATA if q.r else Source.DESIGN
        return Decision(j, Provenance(src, f"arcgp_static_{self.cfg.decision}",
                                      confidence=float(sc["pbest"][j]) if "pbest" in sc else None,
                                      notes={"n_obs": q.r, "factors": len(q.factors)}),
                        scores=[float(x) for x in primary])


def corner_config(name: str, **kw) -> StaticConfig:
    """DSD's components as limits of ARC-GP-static (module docstring, 'Corners')."""
    if name == "level":          # vague main-effect GP, posterior mean; table centre, then LLM prior as tie-breakers
        c = StaticConfig(s=100.0, sigma=1e-2, decision="mean", tiebreak=("centre_table", "llm"))
    elif name == "centre":       # beta dominant, observations uninformative, LLM tie-break
        c = StaticConfig(s=1.0, sigma=1e4, beta=1.0, decision="mean", tiebreak=("llm",))
    elif name == "llm":          # alpha dominant
        c = StaticConfig(s=1.0, sigma=1e4, alpha=1.0, decision="mean")
    elif name == "refs":         # alpha_refs dominant, prior as tie-break (DSD's argmax_tb(with_refs, prior))
        c = StaticConfig(s=1.0, sigma=1e4, alpha_refs=1.0, decision="mean", tiebreak=("llm",))
    elif name == "dsd_all":      # needs extra features 'prior_rel' (p = y / max y) and 'centre_ind' (1[x = centre])
        tau = kw.pop("tau", 0.2)
        c = StaticConfig(s=1.0, sigma=1e4, decision="mean", weights=(("prior_rel", 1.0), ("centre_ind", tau)),
                         tiebreak=("centre_ind",))
    else:
        raise ValueError(name)
    return replace(c, **kw)

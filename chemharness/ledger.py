"""Δ-Ledger: residual memory over chemical features with hierarchical pooling.

Notation (one question = one item with options j = 1..n):
  p_j   prior relative score of option j: model yield estimate / max over options (best predicted = 1)
  y_j   observed relative utility of option j (best observed = 1)
  e_j = y_j - p_j  residual ("how far the model was off")
  phi_j sparse chemical features of option j

Model: e_j = (b-1)·p_j + sum_s sum_f theta_{f,s} · phi_{j,f}·[scope s matches] + noise,
where scopes form a hierarchy (global -> family -> primary transformation). Each scope
block gets its own ridge penalty, which is exactly a Gaussian random-effects model with
the block's variance set by the penalty: the parent-level effect is shared, the child
level only learns deviations. Penalties are chosen by grouped (by paper) cross-validation.

Read-out: corrected score  c_j = p_j + kappa · ê_j , choose argmax c_j.
kappa = 0 is the stateless prior. kappa is picked online by a no-harm gate
(Hedge over {0, 0.5, 1} under full feedback; EXP3 under bandit feedback), so in the long
run the ledger is never worse than the prior by more than the gate's regret.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
from scipy import sparse
from sklearn.linear_model import Ridge

FeatureFn = Callable[[object, int], dict]
ContextFn = Callable[[object], dict]

DEFAULT_SCOPES = ("global", "family", "primary")


def prior_relative(yields: list[float] | None, n: int) -> np.ndarray:
    """Model yield estimates -> relative scores in [0, 1] with best predicted = 1."""
    if not yields or len(yields) != n:
        return np.full(n, 0.5)
    y = np.asarray(yields, dtype=float)
    m = y.max()
    return y / m if m > 0 else np.full(n, 0.5)


@dataclass
class Obs:
    feats: dict
    ctx: dict
    p: float
    e: float
    group: str          # paper (for grouped CV)
    qid: str = ""       # question (for within-question centring)


@dataclass
class Ledger:
    feature_fn: FeatureFn
    context_fn: ContextFn
    scopes: tuple = DEFAULT_SCOPES
    lambdas: dict | None = None          # ridge penalty per scope; None -> defaults / CV
    use_prior_slope: bool = True          # learn b (prior reliability) per scope
    min_obs: int = 30
    center: bool = True                   # fit on within-question differences (full feedback only)
    alphas: tuple = (0.3, 1.0, 3.0, 10.0, 30.0, 100.0)
    alpha_: float | None = None
    obs: list = field(default_factory=list)
    _vocab: dict = field(default_factory=dict)
    _model: Ridge | None = None
    _scale: np.ndarray | None = None

    # ----- data -----
    def add(self, item, js: list[int], y: list[float], p: np.ndarray, group: str):
        ctx = self.context_fn(item)
        qid = getattr(item, "id", str(id(item)))
        for j in js:
            self.obs.append(Obs(self.feature_fn(item, j), ctx, float(p[j]), float(y[j] - p[j]), group, qid))

    def _expand(self, feats: dict, ctx: dict, p: float) -> dict:
        out = {}
        for s in self.scopes:
            lab = "*" if s == "global" else ctx.get(s, "NA")
            pre = f"{s}={lab}::"
            for k, v in feats.items():
                out[pre + k] = v
            if self.use_prior_slope:
                out[pre + "__prior__"] = p
            out[pre + "__bias__"] = 1.0
        return out

    def _matrix(self, rows: list[dict], grow: bool):
        indptr, indices, data = [0], [], []
        for r in rows:
            for k, v in r.items():
                idx = self._vocab.get(k)
                if idx is None:
                    if not grow:
                        continue
                    idx = self._vocab[k] = len(self._vocab)
                indices.append(idx)
                data.append(v)
            indptr.append(len(indices))
        return sparse.csr_matrix((data, indices, indptr), shape=(len(rows), max(len(self._vocab), 1)))

    def _col_scale(self) -> np.ndarray:
        lam = self.lambdas or {"global": 1.0, "family": 4.0, "primary": 8.0}
        sc = np.ones(len(self._vocab))
        for k, i in self._vocab.items():
            s = k.split("=", 1)[0]
            sc[i] = 1.0 / math.sqrt(lam.get(s, 1.0))
        return sc

    # ----- fit / predict -----
    def _design(self):
        self._vocab = {}
        rows = [self._expand(o.feats, o.ctx, o.p) for o in self.obs]
        X = self._matrix(rows, grow=True)
        self._scale = self._col_scale()
        X = (X @ sparse.diags(self._scale)).tocsr()
        y = np.array([o.e for o in self.obs])
        groups = np.array([o.group for o in self.obs])
        if self.center:
            qids = [o.qid for o in self.obs]
            uq, inv = np.unique(qids, return_inverse=True)
            G = sparse.csr_matrix((np.ones(len(qids)), (np.arange(len(qids)), inv)), shape=(len(qids), len(uq)))
            cnt = np.asarray(G.sum(axis=0)).ravel()
            Ginv = G @ sparse.diags(1.0 / cnt)
            X = (X - Ginv @ (G.T @ X)).tocsr()
            y = y - Ginv @ (G.T @ y)
        return X, y, groups

    def fit(self, base_alpha: float | None = None, cv: bool = True, n_inner: int = 4):
        """Fit; when cv and base_alpha is None, choose the ridge strength by grouped (paper) CV."""
        if len(self.obs) < self.min_obs:
            self._model = None
            return self
        X, y, groups = self._design()
        alpha = base_alpha
        if alpha is None and cv and len(set(groups)) >= n_inner:
            ug = np.unique(groups)
            rng = np.random.default_rng(0)
            fold_of = dict(zip(ug, rng.integers(0, n_inner, len(ug))))
            fid = np.array([fold_of[g] for g in groups])
            best, alpha = -np.inf, self.alphas[-1]
            for a in self.alphas:
                sse = 0.0
                for f in range(n_inner):
                    tr, te = fid != f, fid == f
                    if te.sum() == 0 or tr.sum() == 0:
                        continue
                    m = Ridge(alpha=a, fit_intercept=False).fit(X[tr], y[tr])
                    sse += float(np.sum((y[te] - X[te] @ m.coef_) ** 2))
                score = -sse
                if score > best:
                    best, alpha = score, a
        alpha = alpha if alpha is not None else 1.0
        self.alpha_ = alpha
        self._model = Ridge(alpha=alpha, fit_intercept=False).fit(X, y)
        return self

    def predict_residual(self, item, n: int, p: np.ndarray) -> np.ndarray:
        if self._model is None:
            return np.zeros(n)
        ctx = self.context_fn(item)
        rows = [self._expand(self.feature_fn(item, j), ctx, float(p[j])) for j in range(n)]
        X = self._matrix(rows, grow=False)
        if X.shape[1] < len(self._scale):
            X = sparse.hstack([X, sparse.csr_matrix((n, len(self._scale) - X.shape[1]))]).tocsr()
        return (X @ sparse.diags(self._scale)) @ self._model.coef_

    def top_effects(self, k: int = 30) -> list[tuple[str, float]]:
        if self._model is None:
            return []
        inv = {i: n for n, i in self._vocab.items()}
        w = self._model.coef_ * self._scale
        order = np.argsort(-np.abs(w))[:k]
        return [(inv[i], float(w[i])) for i in order]


class Hedge:
    """Full-information exponential weights over kappa arms (no-harm gate)."""

    def __init__(self, arms=(0.0, 0.5, 1.0), lr: float = 2.0):
        self.arms = list(arms)
        self.logw = np.zeros(len(arms))
        self.lr = lr

    def weights(self) -> np.ndarray:
        w = np.exp(self.logw - self.logw.max())
        return w / w.sum()

    def pick(self) -> float:
        return self.arms[int(np.argmax(self.logw))]

    def update(self, rewards: list[float]):
        self.logw += self.lr * np.asarray(rewards)


class Exp3:
    """Bandit-feedback gate: only the reward of the arm actually used is observed."""

    def __init__(self, arms=(0.0, 0.5, 1.0), gamma: float = 0.1, seed: int = 0):
        self.arms = list(arms)
        self.w = np.ones(len(arms))
        self.gamma = gamma
        self.rng = np.random.default_rng(seed)
        self._last = 0

    def probs(self) -> np.ndarray:
        k = len(self.arms)
        return (1 - self.gamma) * self.w / self.w.sum() + self.gamma / k

    def pick(self) -> float:
        self._last = int(self.rng.choice(len(self.arms), p=self.probs()))
        return self.arms[self._last]

    def update(self, reward: float):
        p = self.probs()[self._last]
        k = len(self.arms)
        self.w[self._last] *= math.exp(self.gamma * reward / (p * k))
        self.w /= self.w.max()

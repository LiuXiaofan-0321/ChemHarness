"""Stand-in policies used for plumbing tests and as baselines.

greedy_prior       stateless baseline: argmax of the prior score.
RandomPolicy       uniform random choice (seeded).
ToyResidualLedger  a deliberately small stand-in for chemharness/ledger.py:
                   residuals are pooled along the hierarchical keys with
                   empirical-Bayes shrinkage toward the parent key, and the
                   prior is corrected in closed form, q ~ p0 * exp(eta * r_hat),
                   with a fixed eta. No no-harm gate, no variance estimation.
                   It exists only so that the drivers can be tested end to end
                   before the real ledger is ready. Do not report it as the method.
"""
from __future__ import annotations

import math
import random
from collections import defaultdict


def greedy_prior(feats: list[dict], priors: list[float], history: dict) -> int:
    best, bi = -math.inf, 0
    for i, p in enumerate(priors):
        p = -math.inf if p is None else p
        if p > best:
            best, bi = p, i
    return bi


class RandomPolicy:
    uses_memory = False

    def __init__(self, seed: int = 0):
        self.rng = random.Random(seed)

    def __call__(self, feats, priors, history) -> int:
        return self.rng.randrange(len(feats))


class ToyResidualLedger:
    uses_memory = True

    def __init__(self, eta: float = 1.0, kappa: float = 5.0, use_episode: bool = True, seed: int = 0):
        self.eta = float(eta)
        self.kappa = float(kappa)
        self.use_episode = use_episode

    @staticmethod
    def _stats(records):
        s, n = defaultdict(float), defaultdict(int)
        for r in records:
            res = r.get("residual")
            if res is None:
                continue
            for k in r["features"].get("keys", []):
                s[k] += res
                n[k] += 1
        return s, n

    def residual_hat(self, keys: list[str], s, n) -> float:
        est = 0.0  # root prior: no correction
        for k in keys:
            nk = n.get(k, 0)
            if nk == 0:
                continue
            est = (s[k] + self.kappa * est) / (nk + self.kappa)
        return est

    def __call__(self, feats, priors, history) -> int:
        recs = list(history.get("memory", []))
        if self.use_episode:
            recs += list(history.get("episode", []))
        s, n = self._stats(recs)
        space = history.get("meta", {}).get("space", "prob")
        best, bi = -math.inf, 0
        for i, (f, p) in enumerate(zip(feats, priors)):
            r = self.residual_hat(f.get("keys", []), s, n)
            if space == "prob":
                logp0 = math.log(max(p, 1e-6))
            else:  # logit space: p0 = softmax(prior)
                logp0 = p
            score = logp0 + self.eta * r
            if score > best:
                best, bi = score, i
        return bi

    def state_dict(self) -> dict:
        return {"eta": self.eta, "kappa": self.kappa, "use_episode": self.use_episode}

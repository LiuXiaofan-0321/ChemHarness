"""Layer 3b — Sequential acquisition inside a campaign (experiment budget).

Prior (from memory + structure) -> pick the best unmeasured candidate -> run the experiment ->
write the measurement to memory -> correct the prior with the campaign's own data -> repeat.
All arms in an evaluation share this planner and differ only in the prior, so differences in
"experiments needed to reach 95% of the best yield" are attributable to the prior alone.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from .memory import OnlineCorrector
from .types import Condition


@dataclass
class Trace:
    picks: list[int] = field(default_factory=list)
    values: list[float] = field(default_factory=list)

    def steps_to(self, target: float, censor: int) -> int:
        for i, v in enumerate(self.values):
            if v >= target:
                return i + 1
        return censor

    def best_at(self, k: int) -> float:
        return max(self.values[:k]) if self.values else float("nan")


class SequentialPlanner:
    def __init__(self, candidates: list[Condition], alpha: float = 10.0, start_after: int = 2, seed: int = 0,
                 jitter: float = 1e-9):
        self.cands = candidates
        self.corr = OnlineCorrector(candidates, alpha=alpha, start_after=start_after)
        self.rng = np.random.default_rng(seed)
        self.jitter = jitter

    def run(self, prior: np.ndarray, run_experiment: Callable[[int], float], budget: int = 20) -> Trace:
        prior = np.asarray(prior, float)
        measured: dict[int, float] = {}
        tr = Trace()
        jit = self.rng.random(len(self.cands)) * self.jitter      # fixed per-run tie-breaking
        for _ in range(min(budget, len(self.cands))):
            score = np.round(self.corr.correct(prior, measured), 12) + jit
            score[list(measured)] = -np.inf
            j = int(np.argmax(score))
            y = run_experiment(j)
            measured[j] = y
            tr.picks.append(j)
            tr.values.append(y)
        return tr

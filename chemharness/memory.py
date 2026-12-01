"""Layer 2 — Experimental memory.

Design principle: **memory stores measurements, never model output.** The ICLR'25 ChemAgent
memory and the ICLR'27 dual-stream memory store solutions the model wrote and then validated by
itself; on SciBench-chem 83% of what the dual-stream gate admits is something the stateless model
already gets right and ~17% is wrong (runs/results/e6/REPORT.md). An observation of an experiment
is information the model cannot have, so it is the only thing this memory admits.

Three pieces:
  ExperimentLedger      append-only store of Observations with provenance; refuses anything that
                        is not a measurement.
  main_effects          per-factor level effects of one campaign (a main-effects / OFAT reading of
                        the data: how much better a level is than the campaign average).
  FactorRoutedTransfer  cross-campaign prior: for every factor, a weighted average of the source
                        campaigns' main effects, with *separate* source weights per factor (which
                        past campaigns are informative for the ligand need not be the ones that are
                        informative for the base). The weights come from a StructureOracle.
  OnlineCorrector       ridge correction of the prior from the campaign's own measurements.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Iterable

import numpy as np

from .types import Condition, Level, Observation


class AdmissionError(ValueError):
    pass


@dataclass
class ExperimentLedger:
    """Append-only experimental memory. Only measured outcomes are admitted."""

    records: list[Observation] = field(default_factory=list)
    admitted_kinds: tuple[str, ...] = ("measured", "precedent")

    def admit(self, obs: Observation, kind: str = "measured") -> None:
        if kind not in self.admitted_kinds:
            raise AdmissionError(f"refusing to store '{kind}': memory stores measurements only")
        if obs.value is None or not np.isfinite(obs.value):
            raise AdmissionError("observation has no measured value")
        obs.meta.setdefault("kind", kind)
        self.records.append(obs)

    def campaign(self, name: str) -> list[Observation]:
        return [o for o in self.records if o.campaign == name]

    def campaigns(self) -> list[str]:
        return sorted({o.campaign for o in self.records})

    def __len__(self) -> int:
        return len(self.records)


def main_effects(obs: Iterable[Observation], factors: Iterable[str], relative: bool = True) -> dict[str, dict[Level, float]]:
    """beta[factor][level] = mean outcome at that level minus the campaign mean (relative scale)."""
    obs = list(obs)
    if not obs:
        return {f: {} for f in factors}
    y = np.array([o.value for o in obs], float)
    if relative and y.max() > 0:
        y = y / y.max()
    mu = y.mean()
    out: dict[str, dict[Level, float]] = {}
    for f in factors:
        acc: dict[Level, list[float]] = defaultdict(list)
        for o, v in zip(obs, y):
            acc[o.condition[f]].append(v)
        out[f] = {lv: float(np.mean(vs) - mu) for lv, vs in acc.items()}
    return out


@dataclass
class FactorRoutedTransfer:
    """Prior over a target campaign's candidates from per-factor-weighted source main effects."""

    effects: dict[str, dict[str, dict[Level, float]]]   # source -> factor -> level -> effect

    @classmethod
    def from_ledger(cls, ledger: ExperimentLedger, sources: Iterable[str], factors: Iterable[str]) -> "FactorRoutedTransfer":
        factors = list(factors)
        return cls({s: main_effects(ledger.campaign(s), factors) for s in sources})

    def prior(self, candidates: list[Condition], weights: dict[str, dict[str, float]]) -> np.ndarray:
        """weights[factor][source] >= 0 (normalised per factor here)."""
        score = np.zeros(len(candidates))
        for f, wf in weights.items():
            tot = sum(max(w, 0.0) for s, w in wf.items() if s in self.effects)
            if tot <= 0:
                continue
            for s, w in wf.items():
                if s not in self.effects or w <= 0:
                    continue
                eff = self.effects[s].get(f, {})
                score += (w / tot) * np.array([eff.get(c[f], 0.0) for c in candidates])
        return score


class OnlineCorrector:
    """Ridge regression of (outcome - prior) on one-hot factor levels, refit after each measurement."""

    def __init__(self, candidates: list[Condition], alpha: float = 10.0, start_after: int = 3):
        self.cands = candidates
        self.alpha = alpha
        self.start_after = start_after
        cols: dict[tuple[str, Level], int] = {}
        for c in candidates:
            for f, lv in c.levels:
                cols.setdefault((f, lv), len(cols))
        self.X = np.zeros((len(candidates), len(cols) + 1))
        for i, c in enumerate(candidates):
            for f, lv in c.levels:
                self.X[i, cols[(f, lv)]] = 1.0
        self.X[:, -1] = 1.0

    def correct(self, prior: np.ndarray, measured: dict[int, float]) -> np.ndarray:
        if len(measured) < self.start_after:
            return prior.copy()
        idx = np.array(list(measured))
        r = np.array([measured[i] for i in idx]) - prior[idx]
        Xs = np.column_stack([self.X[idx], prior[idx]])
        A = Xs.T @ Xs + self.alpha * np.eye(Xs.shape[1])
        theta = np.linalg.solve(A, Xs.T @ r)
        return prior + np.column_stack([self.X, prior]) @ theta

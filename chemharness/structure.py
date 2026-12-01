"""Layer 2b — Structure oracles: *which* past data are relevant to *which* factor.

The harness never asks a language model for numbers. It asks for structure: for a new campaign
and a factor (ligand, base, solvent, additive, ...), which completed campaigns' effects should
transfer? A StructureOracle answers with per-factor source weights; the values themselves always
come from measurements (memory.FactorRoutedTransfer).

Implementations
  UniformStructure     every source equally relevant for every factor (unstructured transfer)
  AttributeRouting     a factor transfers between campaigns that share a given attribute
                       (e.g. ligand <- same leaving group, base/solvent <- same nucleophile);
                       a chemist's rule is one instance, an LLM's declared routing another
  ElicitedStructure    pairwise relevance scores (target, source, factor) in [0, 1], e.g. elicited
                       from an LLM, sharpened by a power gamma calibrated by leave-one-source-out
  DataLearnedStructure learns from completed campaigns how strongly per-factor effects agree
                       between campaigns that share / do not share each attribute
On Suzuki HTE (12 campaigns, leave-one-campaign-out; runs/results/brainstorm_B/REPORT.md) steps to
95% of the best yield: uniform 10.5, LLM-elicited 4.4-5.8, data-learned 4.3, chemist rule 3.5.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Protocol

import numpy as np

from .memory import main_effects
from .types import Observation


@dataclass
class Campaign:
    name: str
    attributes: dict[str, str]                 # e.g. {"leaving_group": "Br", "nucleophile": "Bpin"}
    observations: list[Observation] = field(default_factory=list)


class StructureOracle(Protocol):
    def weights(self, target: Campaign, sources: list[Campaign], factors: list[str]) -> dict[str, dict[str, float]]:
        ...


class UniformStructure:
    def weights(self, target, sources, factors):
        return {f: {s.name: 1.0 for s in sources} for f in factors}


@dataclass
class AttributeRouting:
    """factor -> attribute that must match for that factor's effects to transfer."""

    route: dict[str, str]
    eps: float = 0.02                            # weight of a non-matching source

    def weights(self, target, sources, factors):
        out = {}
        for f in factors:
            attr = self.route.get(f)
            ws = {}
            for s in sources:
                if attr is None:
                    ws[s.name] = 1.0
                else:
                    ws[s.name] = 1.0 if s.attributes.get(attr) == target.attributes.get(attr) else self.eps
            if attr is not None and all(w == self.eps for w in ws.values()):
                ws = {k: 1.0 for k in ws}            # no source shares the attribute: fall back to uniform
            out[f] = ws
        return out


def power_weights(score: np.ndarray, gamma: float, eps: float = 0.02) -> np.ndarray:
    return np.clip(score, eps, 1.0) ** gamma


@dataclass
class ElicitedStructure:
    """score_fn(target, source, factor) -> relevance in [0, 1] (e.g. from an LLM); gamma sharpens."""

    score_fn: Callable[[Campaign, Campaign, str], float]
    gammas: tuple[float, ...] = (0.5, 1, 2, 4, 8, 16)
    gamma: float | None = None

    def calibrate(self, sources: list[Campaign], factors: list[str]) -> float:
        """Pick gamma by leave-one-source-out agreement of predicted and observed main effects."""
        best, best_g = -np.inf, self.gammas[0]
        for g in self.gammas:
            tot = 0.0
            for t in sources:
                rest = [s for s in sources if s.name != t.name]
                if not rest:
                    continue
                eff_t = main_effects(t.observations, factors)
                for f in factors:
                    w = power_weights(np.array([self.score_fn(t, s, f) for s in rest]), g)
                    effs = [main_effects(s.observations, [f])[f] for s in rest]
                    levels = list(eff_t[f])
                    if len(levels) < 2:
                        continue
                    pred = np.array([sum(wi * e.get(lv, 0.0) for wi, e in zip(w, effs)) / w.sum() for lv in levels])
                    true = np.array([eff_t[f][lv] for lv in levels])
                    if pred.std() > 0 and true.std() > 0:
                        tot += np.corrcoef(pred, true)[0, 1]
            if tot > best:
                best, best_g = tot, g
        self.gamma = best_g
        return best_g

    def weights(self, target, sources, factors):
        g = self.gamma if self.gamma is not None else self.calibrate(sources, factors)
        return {f: {s.name: float(power_weights(np.array([self.score_fn(target, s, f)]), g)[0]) for s in sources}
                for f in factors}


@dataclass
class DataLearnedStructure:
    """Learn per-factor routing from completed campaigns: for each factor and attribute, how much
    better do effects agree between source pairs that share the attribute than between pairs that
    do not? Uses no language model. Falls back to uniform with fewer than `min_sources` sources."""

    attributes: list[str]
    min_sources: int = 3

    def weights(self, target, sources, factors):
        if len(sources) < self.min_sources:
            return UniformStructure().weights(target, sources, factors)
        effs = {s.name: main_effects(s.observations, factors) for s in sources}
        out = {}
        for f in factors:
            gain = {}
            for a in self.attributes:
                same, diff = [], []
                for i, s1 in enumerate(sources):
                    for s2 in sources[i + 1:]:
                        e1, e2 = effs[s1.name][f], effs[s2.name][f]
                        lv = [x for x in e1 if x in e2]
                        if len(lv) < 3:
                            continue
                        r = np.corrcoef([e1[x] for x in lv], [e2[x] for x in lv])[0, 1]
                        if np.isfinite(r):
                            (same if s1.attributes.get(a) == s2.attributes.get(a) else diff).append(r)
                gain[a] = (np.mean(same) if same else 0.0) - (np.mean(diff) if diff else 0.0)
            best_attr = max(gain, key=gain.get) if gain else None
            route = {f: best_attr} if best_attr is not None and gain[best_attr] > 0 else {}
            out[f] = AttributeRouting(route).weights(target, sources, [f])[f]
        return out

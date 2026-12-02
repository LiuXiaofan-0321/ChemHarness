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
95% of the best yield: uniform 10.5, LLM-elicited 4.4-5.8, data-learned 4.3, textbook-role rule 3.5 (written by an LLM assistant from textbook mechanisms).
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
    eps: float = 0.0                             # weight of a non-matching source (0 = mask, as in brainstorm B)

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
            if attr is not None and all(w <= self.eps for w in ws.values()):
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
                if same and diff:                    # an attribute that never differs carries no evidence
                    gain[a] = float(np.mean(same) - np.mean(diff))
            best_attr = max(gain, key=gain.get) if gain else None
            route = {f: best_attr} if best_attr is not None and gain[best_attr] > 0 else {}
            out[f] = AttributeRouting(route).weights(target, sources, [f])[f]
        return out


@dataclass
class FlatAttributeStructure:
    """No-LLM baseline: every attribute counts equally for every factor; a source's weight is the
    share of attributes it has in common with the target. On Suzuki with 3-4 source campaigns this
    trivial prior recovers most of the gain of LLM-declared structure (REPORT_addendum_v6.md)."""

    attributes: list[str]
    eps: float = 0.02

    def weights(self, target, sources, factors):
        w = {s.name: max(self.eps, float(np.mean([s.attributes.get(a) == target.attributes.get(a)
                                                     for a in self.attributes]))) for s in sources}
        return {f: dict(w) for f in factors}


def _loo_agreement(oracle, sources: list[Campaign], factor: str) -> float:
    """Leave-one-source-out: how well does `oracle`'s routing predict each completed campaign's
    main effects for `factor` from the other completed campaigns? Mean Pearson r."""
    rs = []
    for t in sources:
        rest = [s for s in sources if s.name != t.name]
        if len(rest) < 1:
            continue
        w = oracle.weights(t, rest, [factor])[factor]
        tot = sum(w.values())
        if tot <= 0:
            continue
        true = main_effects(t.observations, [factor])[factor]
        effs = {s.name: main_effects(s.observations, [factor])[factor] for s in rest}
        levels = list(true)
        if len(levels) < 3:
            continue
        pred = np.array([sum(w[s] * effs[s].get(lv, 0.0) for s in w) / tot for lv in levels])
        y = np.array([true[lv] for lv in levels])
        if pred.std() > 0 and y.std() > 0:
            rs.append(float(np.corrcoef(pred, y)[0, 1]))
    return float(np.mean(rs)) if rs else float("nan")


@dataclass
class GatedStructure:
    """Structure gate: accept a proposed routing (e.g. LLM-declared) for a factor only if, on the
    completed campaigns, it predicts held-out main effects at least as well as the fallback routing
    (leave-one-source-out). With fewer than `min_sources` completed campaigns there is no evidence
    either way and the proposal is used as a prior. Records verdicts per target and factor for audit."""

    proposal: StructureOracle
    fallback: StructureOracle
    min_sources: int = 3
    tolerance: float = 0.0
    verdicts: dict = field(default_factory=dict)

    def weights(self, target, sources, factors):
        out = {}
        wp = self.proposal.weights(target, sources, factors)
        wf = self.fallback.weights(target, sources, factors)
        for f in factors:
            if len(sources) < self.min_sources:
                out[f] = wp[f]
                self.verdicts.setdefault(target.name, {})[f] = ("prior: too few sources", None, None)
                continue
            ap, af = _loo_agreement(self.proposal, sources, f), _loo_agreement(self.fallback, sources, f)
            accept = not np.isfinite(af) or (np.isfinite(ap) and ap >= af - self.tolerance)
            out[f] = wp[f] if accept else wf[f]
            self.verdicts.setdefault(target.name, {})[f] = ("accept" if accept else "reject", ap, af)
        return out

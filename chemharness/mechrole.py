"""Mechanistic roles as transfer structure, and whole-substrate similarity as the competing structure.

Hypothesis tested in runs/results/mech_role/: whether a reaction-condition factor's effects (ligand, base, solvent,
additive, activator, ...) transfer between substrates is decided by the factor's mechanistic role -- the elementary
step it acts on, and hence the substrate feature that step depends on -- rather than by overall substrate or text
similarity. A role annotation (from a chemist or an LLM) compiles to an AttributeRouting; overall similarity compiles
to one weight per source campaign shared by all factors.

  MechanisticRole       factor -> (elementary step, substrate attribute the step depends on | None), with provenance
  role_routing          a list of roles -> AttributeRouting (factors whose step depends on no varying attribute
                        transfer from every source)
  SimilarityStructure   one weight per source from a campaign-campaign similarity (Tanimoto, DFT descriptors, text),
                        w = max(sim, eps) ** gamma; gamma (0 = uniform) chosen by leave-one-source-out prediction of
                        the completed campaigns' main effects
  profile_agreement     Pearson agreement of two campaigns' main-effect profiles for one factor
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from .memory import main_effects
from .structure import AttributeRouting, Campaign


@dataclass(frozen=True)
class MechanisticRole:
    factor: str
    step: str
    attribute: str | None          # substrate attribute the step depends on; None = constant across campaigns
    source: str = "chemist"        # "chemist", "llm:<model>", ...


def role_routing(roles: list[MechanisticRole]) -> AttributeRouting:
    return AttributeRouting({r.factor: r.attribute for r in roles if r.attribute is not None})


def profile_agreement(a: list, b: list, factor: str) -> float:
    """Pearson r of the main-effect profiles of `factor` in two lists of Observations (common levels only)."""
    ea, eb = main_effects(a, [factor])[factor], main_effects(b, [factor])[factor]
    lv = [x for x in ea if x in eb]
    if len(lv) < 3:
        return float("nan")
    x, y = np.array([ea[k] for k in lv]), np.array([eb[k] for k in lv])
    if x.std() == 0 or y.std() == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


@dataclass
class SimilarityStructure:
    """Whole-substrate (or text) similarity: one weight per source, identical for every factor.

    sim(target_name, source_name) -> similarity in [0, 1]. gamma is calibrated on the completed campaigns only."""

    sim: Callable[[str, str], float]
    gammas: tuple[float, ...] = (0.0, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0)
    eps: float = 0.02
    last_gamma: float | None = None
    _eff: dict = field(default_factory=dict, repr=False)

    def _effects(self, c: Campaign, factors: list[str]) -> dict:
        key = (c.name, len(c.observations), tuple(factors))
        if key not in self._eff:
            self._eff[key] = main_effects(c.observations, factors)
        return self._eff[key]

    def _w(self, t: str, sources: list[Campaign], g: float) -> np.ndarray:
        s = np.array([max(self.eps, min(1.0, float(self.sim(t, x.name)))) for x in sources])
        return s ** g

    def calibrate(self, sources: list[Campaign], factors: list[str]) -> float:
        if len(sources) < 3:
            return 1.0
        effs = [self._effects(s, factors) for s in sources]
        best, best_g = -np.inf, self.gammas[0]
        for g in self.gammas:
            tot, n = 0.0, 0
            for i, t in enumerate(sources):
                rest = [s for j, s in enumerate(sources) if j != i]
                er = [e for j, e in enumerate(effs) if j != i]
                w = self._w(t.name, rest, g)
                for f in factors:
                    lv = list(effs[i][f])
                    if len(lv) < 3:
                        continue
                    pred = np.array([sum(wi * e[f].get(x, 0.0) for wi, e in zip(w, er)) / w.sum() for x in lv])
                    true = np.array([effs[i][f][x] for x in lv])
                    if pred.std() > 0 and true.std() > 0:
                        tot += float(np.corrcoef(pred, true)[0, 1])
                        n += 1
            m = tot / n if n else -np.inf
            if m > best + 1e-12:
                best, best_g = m, g
        return best_g

    def weights(self, target, sources, factors):
        g = self.calibrate(sources, factors)
        self.last_gamma = g
        w = self._w(target.name, sources, g)
        ws = {s.name: float(v) for s, v in zip(sources, w)}
        return {f: dict(ws) for f in factors}

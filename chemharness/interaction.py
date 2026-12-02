"""Layer 2c — Interaction structure: which factor *pairs* interact, and which past campaigns are informative
for each pair's interaction pattern.

The main-effects transfer of memory.FactorRoutedTransfer cannot carry an interaction such as activator x base in
an amide coupling (the best base depends on the activator). ConditionTransfer ("full" / "hybrid") carries every
interaction at once, including higher-order terms and the sources' measurement noise. This module sits between
the two: a source's two-factor interaction table for a pair (f, g) is the mean residual of its measured outcomes
after the main effects are removed, per (level_f, level_g) cell; the prior adds, for each *selected* pair, a
weighted mean of the sources' tables, with source weights of its own per pair.

Which pairs to transfer is a structural question. It can be answered by
  NoPairs            main effects only
  AllPairs           every pair, source weights from a StructureOracle (closest to "hybrid")
  DeclaredPairs      pairs declared by a user (e.g. from textbook mechanisms) or a language model, optionally routed by a substrate attribute
  DataSelectedPairs  pairs whose transferred interaction predicts held-out completed campaigns (needs >= 2 sources)
  GatedPairs         a proposal (e.g. DeclaredPairs) per pair, kept only if it predicts held-out completed
                     campaigns at least as well as the fallback

Values still come only from measurements: every number in the prior is a measured outcome of a completed campaign.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Iterable, Protocol

import numpy as np

from .harness import ChemHarness
from .memory import FactorRoutedTransfer, main_effects
from .structure import Campaign
from .types import Condition, Observation

Pair = tuple[str, str]


def all_pairs(factors: Iterable[str]) -> list[Pair]:
    return list(itertools.combinations(list(factors), 2))


def pair_key(p) -> Pair:
    a, b = p
    return (a, b)


def pair_interactions(obs: Iterable[Observation], factors: list[str], pairs: Iterable[Pair]) -> dict[Pair, dict]:
    """Two-factor interaction tables of one campaign on the relative scale used by memory.main_effects:
    tab[(f, g)][(level_f, level_g)] = mean over measured rows in that cell of (y - mean - sum of main effects)."""
    obs = list(obs)
    if not obs:
        return {pair_key(p): {} for p in pairs}
    y = np.array([o.value for o in obs], float)
    if y.max() > 0:
        y = y / y.max()
    mu = y.mean()
    eff = main_effects(obs, factors)
    r = y - mu - np.array([sum(eff[f].get(o.condition[f], 0.0) for f in factors) for o in obs])
    out = {}
    for p in pairs:
        f, g = pair_key(p)
        acc: dict = {}
        for o, v in zip(obs, r):
            acc.setdefault((o.condition[f], o.condition[g]), []).append(v)
        out[(f, g)] = {k: float(np.mean(v)) for k, v in acc.items()}
    return out


@dataclass
class PairRoutedTransfer:
    """Interaction part of a cross-campaign prior: sum over selected pairs of per-pair weighted source tables."""

    tables: dict[str, dict[Pair, dict]]            # source -> pair -> (level_f, level_g) -> interaction

    @classmethod
    def from_campaigns(cls, sources, factors: list[str], pairs: Iterable[Pair] | None = None) -> "PairRoutedTransfer":
        pairs = all_pairs(factors) if pairs is None else [pair_key(p) for p in pairs]
        return cls({s.name: pair_interactions(s.observations, factors, pairs) for s in sources})

    def prior(self, candidates: list[Condition], pair_weights: dict[Pair, dict[str, float]],
              shrink: dict[Pair, float] | None = None) -> np.ndarray:
        """pair_weights[(f, g)][source] >= 0 (normalised per pair); a pair that is absent contributes nothing.
        shrink[(f, g)] in [0, 1] scales a pair's contribution (default 1)."""
        out = np.zeros(len(candidates))
        for p, ws in pair_weights.items():
            f, g = pair_key(p)
            tot = sum(w for s, w in ws.items() if s in self.tables and w > 0)
            if tot <= 0:
                continue
            lam = 1.0 if shrink is None else float(shrink.get((f, g), 1.0))
            if lam <= 0:
                continue
            for s, w in ws.items():
                if s not in self.tables or w <= 0:
                    continue
                tab = self.tables[s].get((f, g), {})
                out += lam * (w / tot) * np.array([tab.get((c[f], c[g]), 0.0) for c in candidates])
        return out


class InteractionOracle(Protocol):
    def pair_weights(self, target, sources, factors) -> dict[Pair, dict[str, float]]:
        ...


class NoPairs:
    def pair_weights(self, target, sources, factors):
        return {}


@dataclass
class AllPairs:
    """Every factor pair, with per-source weights = mean over factors of a StructureOracle's weights."""

    structure: object = None

    def pair_weights(self, target, sources, factors):
        if self.structure is None:
            w = {s.name: 1.0 for s in sources}
        else:
            W = self.structure.weights(target, sources, factors)
            w = {s.name: float(np.mean([W[f].get(s.name, 0.0) for f in factors])) for s in sources}
        return {p: dict(w) for p in all_pairs(factors)}


@dataclass
class DeclaredPairs:
    """Pairs declared to interact (by a user or a language model). declared[(f, g)] = substrate attribute that
    must match for the pair's interaction pattern to transfer, or None (transfers across all substrates).
    Non-matching sources get weight `eps`; if no source matches, the pair falls back to all sources."""

    declared: dict[Pair, str | None]
    eps: float = 0.0
    base: object = None                            # optional StructureOracle for source weights of unrouted pairs

    def pair_weights(self, target, sources, factors):
        out = {}
        base = None
        if self.base is not None:
            W = self.base.weights(target, sources, factors)
            base = {s.name: float(np.mean([W[f].get(s.name, 0.0) for f in factors])) for s in sources}
        for p, attr in self.declared.items():
            f, g = pair_key(p)
            if f not in factors or g not in factors:
                continue
            if attr is None:
                ws = dict(base) if base is not None else {s.name: 1.0 for s in sources}
            else:
                ws = {s.name: 1.0 if s.attributes.get(attr) == target.attributes.get(attr) else self.eps for s in sources}
                if all(w <= self.eps for w in ws.values()):
                    ws = dict(base) if base is not None else {s.name: 1.0 for s in sources}
            out[(f, g)] = ws
        return out


def _tables(sources, factors, pairs, cache: dict | None) -> dict:
    """source name -> pair -> table; memoised in `cache` (keyed by source name and pair) when given."""
    out = {}
    for s in sources:
        if cache is None:
            out[s.name] = pair_interactions(s.observations, factors, pairs)
            continue
        miss = [p for p in pairs if (s.name, p) not in cache]
        if miss:
            for p, tab in pair_interactions(s.observations, factors, miss).items():
                cache[(s.name, p)] = tab
        out[s.name] = {p: cache[(s.name, p)] for p in pairs}
    return out


def pair_loo_gain(oracle: InteractionOracle, sources, factors, pair: Pair, tables=None) -> float:
    """Leave-one-source-out: mean reduction in squared error of the held-out source's interaction table for `pair`
    when the oracle's transferred table is used instead of zero, divided by the held-out table's energy.
    Positive = the transferred interaction predicts completed campaigns better than ignoring the pair."""
    f, g = pair_key(pair)
    if tables is None:
        tables = {s.name: pair_interactions(s.observations, factors, [(f, g)]) for s in sources}
    gains = []
    for t in sources:
        rest = [s for s in sources if s.name != t.name]
        if not rest:
            continue
        ws = oracle.pair_weights(t, rest, factors).get((f, g))
        true = tables[t.name][(f, g)]
        if not true:
            continue
        cells = list(true)
        y = np.array([true[c] for c in cells])
        energy = float((y ** 2).sum())
        if energy <= 0:
            continue
        if not ws or sum(w for w in ws.values() if w > 0) <= 0:
            gains.append(0.0)
            continue
        tot = sum(w for w in ws.values() if w > 0)
        pred = np.array([sum(w * tables[s][(f, g)].get(c, 0.0) for s, w in ws.items() if w > 0) / tot for c in cells])
        gains.append(float((energy - ((y - pred) ** 2).sum()) / energy))
    return float(np.mean(gains)) if gains else float("nan")


@dataclass
class DataSelectedPairs:
    """Select pairs from completed campaigns only (no language model): a pair is transferred when its
    leave-one-source-out gain (pair_loo_gain) under `candidate` routing is positive. With fewer than
    `min_sources` completed campaigns there is no evidence and no pair is transferred."""

    candidate: InteractionOracle = field(default_factory=AllPairs)
    min_sources: int = 2
    margin: float = 0.0
    choice: dict = field(default_factory=dict)
    cache: dict | None = None                     # optional memo of per-source interaction tables

    def pair_weights(self, target, sources, factors):
        if len(sources) < self.min_sources:
            self.choice = {}
            return {}
        cand = self.candidate.pair_weights(target, sources, factors)
        tables = _tables(sources, factors, list(cand), self.cache)
        out = {}
        self.choice = {}
        for p, ws in cand.items():
            gain = pair_loo_gain(self.candidate, sources, factors, p, tables)
            self.choice[p] = gain
            if np.isfinite(gain) and gain > self.margin:
                out[p] = ws
        return out


@dataclass
class GatedPairs:
    """Per pair: keep the proposal's decision (include / route) if on completed campaigns its LOO gain is at least
    the fallback's (absent pair = gain 0); otherwise use the fallback's decision. Too few sources -> proposal."""

    proposal: InteractionOracle
    fallback: InteractionOracle = field(default_factory=NoPairs)
    min_sources: int = 2
    verdicts: dict = field(default_factory=dict)
    cache: dict | None = None

    def pair_weights(self, target, sources, factors):
        wp = self.proposal.pair_weights(target, sources, factors)
        wf = self.fallback.pair_weights(target, sources, factors)
        if len(sources) < self.min_sources:
            self.verdicts[target.name] = {p: "prior: too few sources" for p in wp}
            return wp
        tables = _tables(sources, factors, all_pairs(factors), self.cache)
        out, v = {}, {}
        for p in all_pairs(factors):
            gp = pair_loo_gain(self.proposal, sources, factors, p, tables) if p in wp else 0.0
            gf = pair_loo_gain(self.fallback, sources, factors, p, tables) if p in wf else 0.0
            gp = gp if np.isfinite(gp) else 0.0
            gf = gf if np.isfinite(gf) else 0.0
            use_p = gp >= gf
            v[p] = ("accept" if use_p else "reject", gp, gf)
            src = wp if use_p else wf
            if p in src:
                out[p] = src[p]
        self.verdicts[target.name] = v
        return out


@dataclass
class InteractionHarness(ChemHarness):
    """ChemHarness with a fourth transfer form, "pairs" = factor-routed main effects + the pair oracle's selected
    two-factor interactions, and a transfer-form gate over `forms`. With fewer than `min_gate` completed campaigns the
    gate has no evidence and returns `default_form` (the packaged gate returns "main"); a structure sheet from a
    language model can set it (e.g. "pairs" with declared pairs, or "hybrid" for a combination-dominated landscape).
    The behaviour of ChemHarness itself is unchanged."""

    pair_oracle: object = field(default_factory=NoPairs)
    default_form: str = "main"
    forms: tuple = ("main", "full", "hybrid", "pairs")
    min_gate: int = 3

    def transfer_prior(self, target, candidates, sources, factors, form):
        if form != "pairs":
            return super().transfer_prior(target, candidates, sources, factors, form)
        weights = self.structure.weights(target, sources, factors)
        p = FactorRoutedTransfer({s.name: main_effects(s.observations, factors) for s in sources}).prior(candidates, weights)
        pw = self.pair_oracle.pair_weights(target, sources, factors)
        if not pw:
            return p
        shrink = getattr(self.pair_oracle, "last_shrink", None) or None     # set by trust.TrustWeightedPairs
        return p + PairRoutedTransfer.from_campaigns(sources, factors, list(pw)).prior(candidates, pw, shrink)

    def select_form(self, sources, factors, top: int = 5):
        if len(sources) < self.min_gate:
            return self.default_form, {}
        score = {}
        for form in self.forms:
            rs = []
            for t in sources:
                rest = [s for s in sources if s.name != t.name]
                cands = [o.condition for o in t.observations]
                y = np.array([o.value for o in t.observations], float)
                p = self.transfer_prior(Campaign(t.name, t.attributes), cands, rest, factors, form)
                if y.max() > 0:
                    rs.append(float(np.mean(y[np.argsort(-p)[:top]]) / y.max()))
            score[form] = float(np.mean(rs)) if rs else float("-inf")
        return max(score, key=score.get), score

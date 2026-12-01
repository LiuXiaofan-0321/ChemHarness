"""Layer 4b — Trust in structural claims, learned from measurements across a stream of campaigns.

A structure sheet from a language model makes typed claims: for each factor, "its option ranking transfers between
substrates that share attribute a" (or across all substrates); for each factor pair, "these two factors interact and
the interaction pattern transfers (between substrates sharing attribute a)" or "no transferable interaction". The data
make competing claims of the same types (DataLearnedStructure, DataSelectedPairs), which are void while few campaigns
are complete.

ClaimTrust keeps, per claim, exponential weights over two experts {LLM, data}. When a campaign completes, each
expert's version of the claim is scored by how well it would have predicted that campaign's measured effects from the
campaigns completed before it (prequential, so the score never uses the campaign it is applied to):
  factor claim  Pearson r between transferred and measured main effects of the factor
  pair claim    fraction of the measured two-factor interaction energy explained by the transferred table
                (0 when the expert transfers nothing for that pair; clipped to [-1, 1])
The weights move only on these measured scores; no model output is ever used as evidence. Trust tau = weight share
of the LLM expert. TrustWeightedStructure / TrustWeightedPairs blend the two experts' source weights per claim with
tau, so the harness follows the LLM while the data are silent and moves to whichever expert completed campaigns
confirm (Hedge regret: O(sqrt(T log 2)) per claim relative to the better expert in hindsight).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .interaction import pair_interactions, pair_key
from .memory import main_effects


@dataclass
class ClaimTrust:
    lr: float = 2.0                       # same default as ledger.Hedge
    prior_llm: float = 0.5
    logw: dict = field(default_factory=dict)          # claim -> [log w_llm, log w_data]
    history: list = field(default_factory=list)

    def _init(self, claim):
        if claim not in self.logw:
            p = min(max(self.prior_llm, 1e-6), 1 - 1e-6)
            self.logw[claim] = np.log(np.array([p, 1 - p]))

    def trust(self, claim) -> float:
        self._init(claim)
        w = np.exp(self.logw[claim] - self.logw[claim].max())
        return float(w[0] / w.sum())

    def update(self, claim, reward_llm: float, reward_data: float, meta: dict | None = None) -> None:
        if not (np.isfinite(reward_llm) and np.isfinite(reward_data)):
            return
        self._init(claim)
        self.logw[claim] = self.logw[claim] + self.lr * np.array([reward_llm, reward_data])
        self.history.append({"claim": claim, "r_llm": float(reward_llm), "r_data": float(reward_data),
                             "trust_after": self.trust(claim), **(meta or {})})


def factor_agreement(weights_f: dict, source_effects: dict, true_effects: dict) -> float:
    """Pearson r between the weighted mean of sources' effects for one factor and the measured effects."""
    tot = sum(w for w in weights_f.values() if w > 0)
    levels = list(true_effects)
    if tot <= 0 or len(levels) < 3:
        return float("nan")
    pred = np.array([sum(w * source_effects[s].get(lv, 0.0) for s, w in weights_f.items() if w > 0) / tot for lv in levels])
    y = np.array([true_effects[lv] for lv in levels])
    if pred.std() <= 0 or y.std() <= 0:
        return float("nan")
    return float(np.corrcoef(pred, y)[0, 1])


def pair_agreement(weights_p: dict | None, source_tables: dict, true_table: dict) -> float:
    """Explained fraction of the measured interaction energy of one pair (0 if nothing is transferred)."""
    cells = list(true_table)
    y = np.array([true_table[c] for c in cells])
    energy = float((y ** 2).sum())
    if energy <= 0:
        return float("nan")
    if not weights_p:
        return 0.0
    tot = sum(w for w in weights_p.values() if w > 0)
    if tot <= 0:
        return 0.0
    pred = np.array([sum(w * source_tables[s].get(c, 0.0) for s, w in weights_p.items() if w > 0) / tot for c in cells])
    return float(np.clip((energy - ((y - pred) ** 2).sum()) / energy, -1.0, 1.0))


def _normalised(ws: dict | None, names) -> dict:
    if not ws:
        return {n: 0.0 for n in names}
    tot = sum(w for w in ws.values() if w > 0)
    if tot <= 0:
        return {n: 0.0 for n in names}
    return {n: max(ws.get(n, 0.0), 0.0) / tot for n in names}


@dataclass
class TrustWeightedStructure:
    """StructureOracle: per factor, tau * (LLM source weights) + (1 - tau) * (data source weights), each normalised."""

    llm: object
    data: object
    trust: ClaimTrust

    def weights(self, target, sources, factors):
        names = [s.name for s in sources]
        wl = self.llm.weights(target, sources, factors)
        wd = self.data.weights(target, sources, factors)
        out = {}
        for f in factors:
            tau = self.trust.trust(("factor", f))
            a, b = _normalised(wl.get(f), names), _normalised(wd.get(f), names)
            out[f] = {n: tau * a[n] + (1 - tau) * b[n] for n in names}
        return out


@dataclass
class TrustWeightedPairs:
    """InteractionOracle: per pair, tau * (LLM transferred table) + (1 - tau) * (data transferred table); an expert
    that does not transfer the pair contributes zero. Returned weights are normalised per pair; the overall scale
    tau*[LLM transfers] + (1-tau)*[data transfers] is exposed as `last_shrink` (used by PairRoutedTransfer.prior)."""

    llm: object
    data: object
    trust: ClaimTrust
    last_shrink: dict = field(default_factory=dict)

    def pair_weights(self, target, sources, factors):
        names = [s.name for s in sources]
        pl = self.llm.pair_weights(target, sources, factors)
        pd = self.data.pair_weights(target, sources, factors)
        out, self.last_shrink = {}, {}
        for p in set(pl) | set(pd):
            tau = self.trust.trust(("pair", pair_key(p)))
            a, b = _normalised(pl.get(p), names), _normalised(pd.get(p), names)
            w = {n: tau * a[n] + (1 - tau) * b[n] for n in names}
            scale = sum(w.values())
            if scale <= 0:
                continue
            out[p] = {n: v / scale for n, v in w.items()}
            self.last_shrink[p] = scale
        return out


def update_from_completed(trust: ClaimTrust, completed, sources, factors, pairs, llm_w, data_w, llm_pw, data_pw,
                          meta: dict | None = None) -> dict:
    """Score both experts' claims on a campaign that has just completed (its measurements only) and update trust.
    llm_w / data_w: structure weights used for it (factor -> source -> w); llm_pw / data_pw: pair weights."""
    true_me = main_effects(completed.observations, factors)
    src_me = {s.name: main_effects(s.observations, factors) for s in sources}
    out = {}
    for f in factors:
        rl = factor_agreement(llm_w.get(f, {}), {n: e[f] for n, e in src_me.items()}, true_me[f])
        rd = factor_agreement(data_w.get(f, {}), {n: e[f] for n, e in src_me.items()}, true_me[f])
        trust.update(("factor", f), rl, rd, meta)
        out[("factor", f)] = (rl, rd)
    true_pt = pair_interactions(completed.observations, factors, pairs)
    src_pt = {s.name: pair_interactions(s.observations, factors, pairs) for s in sources}
    for p in pairs:
        p = pair_key(p)
        tabs = {n: t[p] for n, t in src_pt.items()}
        rl = pair_agreement(llm_pw.get(p), tabs, true_pt[p])
        rd = pair_agreement(data_pw.get(p), tabs, true_pt[p])
        trust.update(("pair", p), rl, rd, meta)
        out[("pair", p)] = (rl, rd)
    return out

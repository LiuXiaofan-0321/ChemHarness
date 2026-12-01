"""Layer 3a — Design-structured decoding for static screening questions.

Given a compiled Design, the LLM's stateless scores and (optionally) the LLM's scores when the
precedent rows are pasted into its prompt, choose one candidate:

  single-varying questions (one factor changes across candidates)
      main-effect transfer: take the candidates at the level of the best measured precedent row;
      among them, defer to the LLM prior. Used only when the rule is informative
      (0 < |matches| < n) and the best measured level beats the runner-up by >= `margin` points;
      otherwise fall back to the LLM.
  all-varying questions (several factors change)
      design centre: take the medoid of the one-factor-at-a-time design unless the LLM prefers
      another candidate by more than `tau` (relative score).

Every decision records its provenance (design / data / LLM) and an agreement-based confidence:
when the rule and the LLM-with-precedents agree, the choice is far more reliable (RxnOptBench,
DeepSeek-V4.1-Flash: 84% agreement, accuracy 0.648 vs 0.294 for the LLM alone on disagreement).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .design import design_centre, matches
from .types import Decision, Design, Provenance, Source


def argmax_tb(v, tiebreak=None) -> int:
    """argmax with ties broken by `tiebreak`, else by the lowest index."""
    v = np.asarray(v, float)
    tied = np.flatnonzero(v >= v.max() - 1e-9)
    if len(tied) > 1 and tiebreak is not None:
        return int(tied[np.argmax(np.asarray(tiebreak, float)[tied])])
    return int(tied[0])


@dataclass
class DSDConfig:
    margin: float = 5.0          # yield points the best measured level must lead by (0 = no gate)
    tau: float = 0.2             # how strongly the LLM must prefer a non-centre option (relative scale)
    rule_only: bool = False      # ablation: never fall back to the LLM-with-precedents


class DesignStructuredDecoder:
    def __init__(self, config: DSDConfig | None = None):
        self.cfg = config or DSDConfig()

    # -- helpers -------------------------------------------------------------------------------
    @staticmethod
    def _level_values(design: Design) -> dict[int, float]:
        """Best measured value at each candidate's level (only candidates that were measured)."""
        out = {}
        for j, c in enumerate(design.candidates):
            same = [o.value for o in design.observed if c.distance(o.condition) == 0]
            if same:
                out[j] = max(same)
        return out

    # -- main entry ----------------------------------------------------------------------------
    def decide(self, design: Design, prior: np.ndarray, llm_with_refs: np.ndarray | None = None) -> Decision:
        prior = np.asarray(prior, float)
        jp = argmax_tb(prior)
        jr = argmax_tb(llm_with_refs, prior) if llm_with_refs is not None else jp
        fallback = jp if self.cfg.rule_only else jr
        if design.kind == "single":
            return self._single(design, prior, jp, jr, fallback)
        return self._all(design, prior, jp, jr)

    def _single(self, design, prior, jp, jr, fallback) -> Decision:
        obs = design.observed
        if not obs:
            return Decision(fallback, Provenance(Source.LLM_PRIOR, "llm_fallback", notes={"reason": "no precedents"}))
        best = obs[int(np.argmax([o.value for o in obs]))]
        S = matches(design, best)
        defined = 0 < len(S) < design.n
        lv = sorted(self._level_values(design).values(), reverse=True)
        margin = (lv[0] - lv[1]) if len(lv) >= 2 else float("inf")
        if defined and margin >= self.cfg.margin:
            j = S[int(np.argmax(prior[S]))]
            return Decision(j, Provenance(Source.DATA, "level_transfer", confidence=float(j == jr),
                                          notes={"n_match": len(S), "margin": margin}))
        reason = "rule undefined" if not defined else f"margin {margin:.1f} < {self.cfg.margin}"
        return Decision(fallback, Provenance(Source.LLM_PRIOR, "llm_fallback", notes={"reason": reason}))

    def _all(self, design, prior, jp, jr) -> Decision:
        m, unique = design_centre(design, tiebreak=prior)
        if not self.cfg.rule_only and prior[jp] - prior[m] > self.cfg.tau:
            return Decision(jp, Provenance(Source.LLM_PRIOR, "llm_overrides_centre", confidence=float(jp == jr),
                                           notes={"centre": m, "centre_unique": unique}))
        return Decision(m, Provenance(Source.DESIGN, "design_centre", confidence=float(m == jr),
                                      notes={"centre_unique": unique}))

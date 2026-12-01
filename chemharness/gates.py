"""Layer 4 — No-harm gates and selective prediction.

* Hedge / Exp3 choose how strongly to trust memory over the stateless LLM (kappa in {0, .5, 1});
  their regret bounds mean the harness is, in the long run, never worse than the base model by
  more than O(sqrt(T log K)) (full feedback) or O(sqrt(T K log K)) (bandit feedback).
* AgreementGate turns rule-vs-LLM agreement into a confidence and an abstention signal.
"""
from __future__ import annotations

from dataclasses import dataclass

from .ledger import Exp3, Hedge  # noqa: F401  (re-exported)
from .types import Decision


@dataclass
class AgreementGate:
    """Abstain (or escalate to a costlier step) when the structured rule and the LLM disagree."""

    abstain_on_disagreement: bool = False

    def __call__(self, decision: Decision, llm_choice: int) -> tuple[Decision, bool]:
        agree = decision.choice == llm_choice
        decision.provenance.confidence = 1.0 if agree else 0.0
        return decision, (not agree and self.abstain_on_disagreement)

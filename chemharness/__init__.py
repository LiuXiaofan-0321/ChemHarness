"""ChemHarness: an experiment-grounded harness for chemistry agents.

Layers (see docs/ARCHITECTURE.md):
  types      typed conditions, observations, designs, decisions with provenance
  design     L1  design compiler: identity resolution, design graph, design centre
  memory     L2  experimental memory: measurement-only ledger, main effects, factor-routed transfer
  structure  L2b structure oracles: which past data are relevant to which factor (LLM / data / rule)
  decode     L3a design-structured decoding for static screening questions
  acquire    L3b sequential acquisition under an experiment budget
  gates      L4  no-harm gates (Hedge / Exp3) and agreement-based selective prediction
  spectra    L5  exact spectral-constraint verifier (formula, symmetry, integration)
  harness    orchestrator with provenance accounting
Infrastructure: llm (cached DeepSeek / GLM client), rxnopt (benchmark loader), features (chemical
parsing and labels), ledger (Δ-Ledger residual memory, kept as an ablation), stream (task streams).
"""
from .types import Condition, Decision, Design, Observation, Provenance, Source  # noqa: F401

__version__ = "0.2.0"

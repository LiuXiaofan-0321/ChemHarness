"""ChemHarness — an experiment-grounded harness around a language model.

    perceive ──► compile ──► recall ──► decide ──► act ──► write ──► audit
    (task)      (design)    (memory +   (DSD /     (run    (ledger: (provenance:
                             structure)  planner)   expt)   measured  design / data /
                                                            only)     structure / LLM)

Division of labour (the paper's principle): the language model supplies *structure* — what a
condition is (identity resolution), which past data are relevant to which factor (routing), and a
fallback judgement when no structure applies. *Values* come only from measurements. Memory admits
only measurements, so everything it stores is information the model could not have produced.

Static questions (RxnOptBench):      ChemHarness.answer(item, prior_yields, refs_yields)
Sequential campaigns (HTE):          ChemHarness.optimise(target, candidates, run_experiment, sources, factors)
Structure verification (NMR tasks):  ChemHarness.verify_structure(smiles, formula, c13, h1)
Structure elucidation (NMR tasks):   ChemHarness.elucidate(item, model)
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from .acquire import SequentialPlanner, Trace
from .decode import DesignStructuredDecoder, DSDConfig, argmax_tb
from .design import DesignCompiler
from .ledger import prior_relative
from .memory import ExperimentLedger, FactorRoutedTransfer, main_effects
from .structure import Campaign, StructureOracle, UniformStructure
from .types import Condition, Decision, Observation


@dataclass
class ChemHarness:
    compiler: DesignCompiler = field(default_factory=DesignCompiler)
    decoder: DesignStructuredDecoder = field(default_factory=DesignStructuredDecoder)
    structure: StructureOracle = field(default_factory=UniformStructure)
    ledger: ExperimentLedger = field(default_factory=ExperimentLedger)
    alpha: float = 10.0
    log: list[dict] = field(default_factory=list)

    # ------------------------------------------------------------------ static screening questions
    def answer(self, item, prior_yields, refs_yields=None) -> Decision:
        design = self.compiler.compile(item, with_precedents=True)
        for o in design.observed:                         # precedent rows are measurements: admit them
            self.ledger.admit(o, kind="precedent")
        prior = prior_relative(prior_yields, item.n)
        refs = np.asarray(refs_yields, float) if refs_yields is not None and len(refs_yields) == item.n else None
        d = self.decoder.decide(design, prior, refs)
        llm_choice = argmax_tb(refs, prior) if refs is not None else argmax_tb(prior)
        self.log.append({"task": item.id, "kind": design.kind, "choice": d.choice, "llm_choice": llm_choice,
                         "source": d.provenance.source.value, "rule": d.provenance.rule,
                         "agree": d.choice == llm_choice})
        return d

    # ------------------------------------------------------------------ sequential campaigns
    def optimise(self, target: Campaign, candidates: list[Condition], run_experiment: Callable[[int], float],
                 sources: list[Campaign], factors: list[str], budget: int = 20, seed: int = 0) -> Trace:
        weights = self.structure.weights(target, sources, factors)
        transfer = FactorRoutedTransfer({s.name: main_effects(s.observations, factors) for s in sources})
        prior = transfer.prior(candidates, weights)

        def act(j: int) -> float:
            y = run_experiment(j)
            self.ledger.admit(Observation(candidates[j], y, campaign=target.name), kind="measured")
            return y

        tr = SequentialPlanner(candidates, alpha=self.alpha, seed=seed).run(prior, act, budget=budget)
        self.log.append({"task": target.name, "kind": "campaign", "n_sources": len(sources),
                         "source": "structure+data", "picks": tr.picks})
        return tr

    # ------------------------------------------------------------------ verification tool
    @staticmethod
    def verify_structure(smiles: str, formula: str, c13: str | None, h1: str | None, **kw):
        from .spectra import verify
        return verify(smiles, formula, c13, h1, **kw)

    def elucidate(self, item: dict, model: str, n_samples: int = 4) -> dict:
        """Propose -> exact verify -> refine -> rank (spectral structure elucidation)."""
        from .elucidate import VerifiedElucidator
        out = VerifiedElucidator(model, n_samples=n_samples).solve(item)
        self.log.append({"task": item.get("id", ""), "kind": "elucidation", "source": out["provenance"].source.value,
                         "rule": out["provenance"].rule})
        return out

    # ------------------------------------------------------------------ audit
    def provenance(self) -> dict:
        """How much of the harness's behaviour came from design / data / structure / the LLM."""
        static = [r for r in self.log if r["kind"] in ("single", "all")]
        out = {"n_static": len(static), "n_campaigns": sum(r["kind"] == "campaign" for r in self.log),
               "memory_size": len(self.ledger)}
        if static:
            c = Counter(r["source"] for r in static)
            out["static_by_source"] = {k: v / len(static) for k, v in c.items()}
            out["static_rule_llm_agreement"] = float(np.mean([r["agree"] for r in static]))
        return out

# ChemHarness

Research code for **Δ-Ledger**: experience memory for frozen-LLM chemistry agents that stores only the residual between verified experimental outcomes and the model's prior, pooled along a chemical ontology.

Core question: which part of an LLM agent's decision error on chemistry tasks survives model scaling (shared across model generations and vendors), and can an agent learn that part from the outcomes it pays for?

* `chemharness/` – library code (LLM clients with caching and cost logging, dataset loaders, chemical features, ledger, analysis)
* `scripts/` – experiment entry points (E1–E7, see `research/EXPERIMENT_PLAN.md`)
* `runs/results/` – aggregate results only (no benchmark records)
* `research/` – literature survey, design documents and plans

Data are **not** included. RxnOptBench is gated under a noncommercial research license; obtain it from the official Hugging Face page. API keys are read from `~/.config/chemharness/secrets.env` and never stored in the repository.

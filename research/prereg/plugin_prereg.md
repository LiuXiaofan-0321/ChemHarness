# Pre-registration: an effect-space plug-in for frozen LLMs (Qwen3-8B, Llama-3.1-8B)

*Written 2026-12-05, before any Qwen3-8B or Llama-3.1-8B output exists. Pushed before the GPU run. The authors can amend the decision thresholds (§7) only before the GPU outputs exist; each amendment is committed with its date.*

## 1. Question

ARC-GP learns, from measurements, which substrate features each condition's effect depends on. Here it is used as a plug-in for a frozen LLM, and the only trained part is a small gate fitted with ARC-GP's own decision loss.

We ask two questions:
1. Does the plug-in improve a frozen LLM over what current systems give it, namely the most similar cases or the measured rows?
2. Does the LLM add to the plug-in? Its chemical knowledge could help on familiar questions, where the plug-in alone is weaker.

## 2. What is frozen

| Item | Detail |
|---|---|
| Plug-in on RxnOptBench | ARC-GP-static without an LLM (`chemharness/arcgp_static.py`, sha256 `eba06f74…`), with the `nollm` hyperparameters selected earlier on the development papers (`runs/results/arcgp/static.md`). Its expected accuracy reproduces 0.610 (single-factor) and 0.423 (all-factor). |
| Plug-in on the held-out tables | ARC-GP on all sources: the frozen per-option scores of tests L and L2 (`runs/test_L/models.json` `500d7c64…`, `runs/test_L2/models.json` `ca4aa3d9…`) |
| Plug-in scores file | `runs/plugin/plugin_scores.jsonl` `21a1fe6d…` |
| Prompts | `runs/plugin/prompts.jsonl` `8a9c9ec8…`: 11,766 prompts per model |
| Code | `scripts/plugin/{common,build,analyze}.py`, `gpu_tasks/plugin/*`, as committed with this file |

## 3. Data

**RxnOptBench v0.2.6.** 850 single-factor and 310 all-factor questions.
- *Primary population:* the 817 questions from the test-split papers, i.e. the latest 70% of papers. The earliest 30% chose the plug-in's hyperparameters.
- *Secondary:* all 1,160 questions; each subset separately; familiarity strata.
- *Familiarity:* a question is familiar if at least 4 of the 5 API LLMs run earlier (GLM-4.5-Air, GLM-4.7, GPT-6-Luna, GPT-6.2-Sol, DeepSeek-V4.1-Flash) answer it correctly without the rows, and unfamiliar if none does.

**Nine held-out tables.** H1, H2, H3, K, C (test L) and S, R, B, A (test L2), with questions as built for those tests.
- Setting Z (no target rows): 420 questions, primary.
- Setting R (4 target rows): 381 questions, secondary.
- Correct means a relative response of at least 0.95. A question is in the "similarity misleads" stratum if the most similar source's best option is wrong for the target.

## 4. Backbones and scoring

**Primary backbones.** Qwen3-8B (thinking disabled) and Llama-3.1-8B-Instruct, in bf16 on one A100. Hugging Face revisions are recorded in each output's `meta.json`.

**Scoring.**
- Each prompt shows the options as letters A, B, C, … and asks for one letter.
- Each letter's probability is its next-token probability, as the log-sum-exp over the variants "A" and " A".
- Every prompt is scored in the original and in the reversed option order. An arm's log-probabilities are the mean over the two orders, renormalised over the options.
- Two questions have more than 26 options; they continue with lower-case letters.

**Secondary backbones.** GLM-4.7 and GPT-6-Luna through their APIs. They run A1 and A2 by generation, with the letter parsed from the reply; accuracy is averaged over the two orders. They cannot run A3, because the APIs return no log-probabilities.

## 5. Arms

| Arm | What the LLM sees | Decision |
|---|---|---|
| A0 | RxnOptBench: the question without the measured rows. Held-out: the test-L "knowledge" prompt. | argmax of the LLM's option probabilities |
| A1 | RxnOptBench: the question with the measured rows (the benchmark's prompt). Held-out: the "retrieval" prompt, with the outcomes of the 3 most similar sources on every option. | argmax |
| A2 | A1's prompt on RxnOptBench, or A0's prompt on held-out, plus an evidence card: the plug-in's standardised score per option and its ranking, or a statement that the data do not distinguish the options | argmax |
| P | nothing (plug-in alone) | RxnOptBench: expected accuracy over exact ties of P(best). Held-out: ARC-GP's pick, as in tests L and L2. |
| **A3** | A0 fused with P | fused score, below |
| A3r, A3c | A1, respectively A2, fused with P | secondary |

**Fusion.** The fused score of option o is

score(o) = log p_LLM(o) + w · z(o), with w = exp(t0 + t1·gap + t2·cert),

where:
- z is the plug-in score standardised within the question;
- gap is the difference between the top two z values;
- cert = 1 − H(p_LLM) / log n.

Two corners are added: "LLM only" (w = 0) and "plug-in only" (rank by z, with LLM ties broken by log-probability).

**Gate.** The gate is chosen by ARC-GP's decision loss, the normalised walk loss:
- options are ranked by the fused score;
- the loss is the position of the first near-optimal option (expected over ties), minus 1, divided by n − 1;
- it is minimised over a fixed grid: t0 from −6 to 4 in steps of 0.5; t1 ∈ {−2, −1, 0, 1, 2}; t2 ∈ {−4, −2, 0, 2, 4}; plus the two corners;
- ties go to the smaller |t|, then to grid order.

This is the η → ∞ limit of ARC-GP's generalised-Bayes weights, as in ARC-GP's own structure gates.

**Cross-fitting.**
- RxnOptBench: 5 folds by paper (seed 20261207).
- Held-out tables: leave one table out, training on both settings of the other eight tables.

## 6. Hypotheses and statistics

**Primary hypotheses.** Each holds separately.
- **H1.** RxnOptBench, test-split papers: accuracy of A3 − A1 > 0.
- **H2.** Nine held-out tables, setting Z: accuracy of A3 − A1 > 0, equal weight per table.
- **H3.** RxnOptBench, test-split papers: accuracy of A3 − P > 0. The LLM adds to the plug-in.

**Statistics.**
- RxnOptBench: paired, paper-clustered bootstrap.
- Held-out tables: equal table weight, with a target bootstrap stratified by table.
- 4,000 resamples, seed 20261207. Two-sided p = min(1, 2·min(P*(m ≤ 0), P*(m ≥ 0))).
- Holm correction over the two backbones within each hypothesis.

## 7. Decision rule (pre-declared; the authors confirm it before the run)

A hypothesis **holds** if its difference is positive on both primary backbones with Holm-adjusted p < 0.05.

If it holds on one backbone only, it is reported as "holds on Qwen3-8B (or Llama) only", with no stronger claim.

**What the paper says.**
- If H1 and H2 hold, the paper states that the plug-in improves frozen LLMs over similar-case retrieval, on the benchmark and on held-out tables.
- If H3 holds, the paper states that the LLM and the plug-in are complementary.
- A hypothesis that fails is reported as not established.

The analysis is run once. Changing the grid, the folds, the populations or the arms afterwards gives an exploratory result, labelled as such. Any further confirmatory test needs a new pre-registration.

## 8. Secondary analyses (reported in full, no decision attached)

- A2 − A1, on all four backbones (the prompt-level plug-in).
- A3 − A0.
- A3r and A3c.
- A3 − P on the held-out tables.
- Setting R.
- The single-factor and all-factor subsets.
- All 1,160 RxnOptBench questions.
- Familiar and unfamiliar strata.
- Misleads and suffices strata.
- The gates chosen per fold.
- Letter probability mass and agreement between the two option orders.

## 9. Order of operations

1. This file, the code and the hashes are pushed.
2. The authors confirm §7.
3. The GPU run: `gpu_tasks/plugin/selftest.sh`, then `run.sh`. The outputs come back privately, since they contain benchmark question ids.
4. `scripts/plugin/analyze.py` is run once.
5. Every number is reported in `runs/results/plugin/results.md`.

## 10. Disclosures

- **Authorship of the design.** The design was written by the assistant (Claude) after the earlier results had been seen: A1/A2, tests L, L2 and L3, and the paper. The plug-in's components and hyperparameters predate this design.
- **Simulated outputs.** The analysis pipeline was tested end to end on simulated letter probabilities, i.e. random numbers with a planted bias, to check the code. No real LLM output was used, and the gate grid and loss were fixed after that test. While building the test, the first draft's loss, expected regret, was replaced by ARC-GP's walk loss, the loss that ARC-GP itself uses. Expected regret rewards "close to the best" options, while the accuracy metric needs near-optimal ones.
- **Prior knowledge of the plug-in alone.** The plug-in alone (P) was already known: 61.0% and 42.3% on RxnOptBench; 39.2% on the held-out tables in setting Z, and 29.6% where similarity misleads.

## Amendment log

- **2026-12-06.** The authors started the run without amending §7, so §7 stands exactly as written above. The GPU run is on two DGX Spark machines (NVIDIA GB10), not an A100. Qwen3-8B runs on one machine and Llama-3.1-8B-Instruct on the other, both in bf16. The container is the machines' existing `vllm/vllm-openai:v0.31.0` image; only its PyTorch and transformers are used, and vLLM itself is not used. Scoring code, prompts and analysis are unchanged (sha256 as in §2). No GPU output exists at the time of this entry.
- **2026-12-06, execution note (recorded after the Qwen3-8B run started; no output has been analysed).**
  - transformers 5.17 in the container renames `torch_dtype` to `dtype`, so `score_options.py` now tries `dtype` first. The computation is unchanged.
  - The self-test showed that batched scoring with left padding and explicit position ids deviates from a plain single-prompt forward pass, by up to 0.5 nats. Single-prompt scoring matched it exactly (difference 0.0).
  - Every prompt is therefore scored one at a time (`--max-batch-size 1`), with no padding.
- **2026-12-06, Llama weights.** The authors' Hugging Face token has no access to the gated `meta-llama/Llama-3.1-8B-Instruct` (HTTP 403).
  - By the authors' choice, the second backbone is loaded from the ungated mirror `unsloth/Llama-3.1-8B-Instruct`, with the mirror's tokenizer and chat template. Its four safetensors files have the same byte sizes as the official release; the official hashes are hidden from unauthorised accounts, so identity cannot be verified.
  - The paper will state the weight source. The Llama 3.1 Community License applies.
  - No Llama output exists at the time of this entry.

# Information, Not Reasoning: What a Self-Improving Chemistry Harness Should Remember

*Draft v1.2 — 2026-12-01. Code: `chemharness/`; results: `runs/results/`.*

## Abstract

Self-improving chemistry agents grow a memory from their own verified solutions and retrieve it on new problems. We argue that whether such memory can help depends on what a task is bound by.

- **Reasoning-bound tasks**, such as textbook calculations, need only what the model already knows.
- **Information-bound tasks**, such as choosing conditions for a reaction published last month, need outcomes that are in no model's weights.

We formalise the distinction. A memory whose contents are functions of the model's own samples carries no information about outcomes (Prop. 1), so it can only amortise computation.

We test both sides.

**Reasoning-bound side.** On SciBench-chem, the benchmark used by ChemAgent and a concurrent ICLR 2027 submission, every self-improving mechanism we reproduce lands within compute of direct chain-of-thought, including a typed, unit-checked harness of our own. The dual-stream agreement gate admits items that the stateless model already solves 83% of the time, and 17% of the admitted items are wrong.

**Information-bound side.** On RxnOptBench, eleven distinct LLMs from three vendors select the best reaction conditions at 0.39–0.47 accuracy (random 0.30). They also fail together: 22.6% of questions defeat all eleven (0.3% if errors were independent). Their successes come mostly from *reading the table*: accuracy tracks recovery of the design centre of the authors' one-factor-at-a-time screen.

**Our harness.** We propose ChemHarness, a harness whose memory admits only measurements and is organised by the experimental design (factors × levels, routed per factor). The LLM supplies identity and structure, and both are tested against data. Results:
- On the precedent subsets, it beats the benchmark's precedents-in-prompt setting by +5.6 to +19.4 points across four LLMs. The margin shrinks to +2.5 / +5.3 points on a frontier model.
- It also beats ChemAgent-style, dual-stream and even gold-verified solution memories, by 9.5–13 points.
- On three public high-throughput datasets, it halves the experiments needed to reach 95% of the best yield.

**The LLM's role, measured.** We also report where the LLM's structural judgements help and where they do not. It is indispensable as a reasoner on reasoning-bound tasks. On information-bound tasks its structural claims agree with rules where rules apply and add nothing where they do not, which a structure gate detects from completed campaigns.

## 1. Introduction

**Self-improving agents and their memories.** Recent chemistry agents improve themselves by writing experience to memory. ChemAgent (ICLR 2025) stores self-judged solutions. A concurrent ICLR 2027 submission stores solutions on which a natural-language stream and a program stream agree. Both inherit an assumption from mathematics and coding: correctness can be verified by the model, so memory can be grown from the model's own outputs. Both are evaluated on SciBench-chem, a set of textbook calculations.

**Two kinds of chemistry problems.** A textbook calculation is *reasoning-bound*: everything needed is in the problem and in the model. Choosing conditions for a newly published reaction is *information-bound*: whether it gives 80% or 8% is decided by the flask. We make the consequence precise (Prop. 1). A memory whose contents are functions of the model's own samples carries zero mutual information about outcomes, given the questions. Self-verified memory can therefore only amortise computation, and its gain must be compared with more sampling at equal compute. Measurements are different: they carry information whenever outcomes are correlated with ones the model will face.

**Contributions.**
1. *Measurement of the information bottleneck* (§3). Eleven distinct LLMs from three vendors give nearly flat accuracy and shared failures. A dissection shows that LLM accuracy on condition selection is explained by recovery of the design centre, not by chemistry.
2. *A harness built on the distinction* (§4). Six principles, each backed by an experiment:
   - values from experiments, structure from models;
   - memory admits measurements only;
   - keys are factors × levels, not text;
   - routing per factor;
   - a structure gate;
   - a no-harm gate with provenance for every decision.
3. *Head-to-head on both kinds of task* (§5).
   - On information-bound tasks, +5.6 to +19.4 points across four LLMs, shrinking to +2.5 / +5.3 on a frontier model.
   - It beats ChemAgent-style, dual-stream and gold-verified solution memories by 9.5–13 points at a half to a third of their tokens.
   - On three HTE datasets it halves the experiments needed.
   - On the competitors' own reasoning-bound benchmark, every mechanism — theirs and ours — is within compute of direct CoT.
4. *What the LLM contributes* (§6). It is indispensable as a reasoner: removing it leaves 1.7% on SciBench. On information-bound tasks we tested four structural roles on the static benchmark and three on HTE campaigns:
   - its claims match parsers and rules where those apply, and match chance where they do not;
   - position bias comes from the act of choosing from a list, whether the question asks for a value or for structure;
   - gating structural claims on completed campaigns makes them harmless.

## 2. Related work

- **Self-improving agents and memory.** ReasoningBank, ACE, AWM, Evo-Memory; in chemistry, ChemAgent, the ICLR'27 dual-stream submission, InternAgent-1.5, MolMem, CASCADE.
- **Reaction-condition prediction and optimisation.** RxnOptBench, EDBO, multi-task and transfer BO (Swersky 2013; RGPE, Feurer 2018), LLM-as-optimiser (LLAMBO), Iron Mind.
- **Design of experiments.** One-factor-at-a-time designs, main-effects models.
- **Verified test-time search.** Math and code verifiers; NMR elucidation agents.

We differ in *what* memory stores (measurements only), *how* it is keyed (experimental design, routed per factor), and in treating the LLM as a source of structure that is itself tested against data.

## 3. The information bottleneck

### 3.1 Accuracy does not move with model generation

RxnOptBench v0.2.6 (NeurIPS 2026): 1,587 multiple-choice questions from 235 papers published 2025-01 to 2026-03; choose the highest-yield condition set. Accuracy on a fixed subset of 499 questions is shown in Fig. 1 (`runs/results/gen/fig_gen_axis.png`):
- GLM-4.5-Air 0.385, GLM-4.5 0.409, GLM-4.7 0.405, DeepSeek-V4-Pro 0.399, GLM-5.3 (thinking) 0.401, GLM-5.3-Flash (thinking) 0.433, DeepSeek-V4.1-Flash 0.417; random 0.303.
- Four GPT models: GPT-5.6-Luna 0.437, GPT-6-Luna 0.431, GPT-6.1-Sol 0.470, GPT-6.2-Sol 0.442. They are 3–5 points above the others, but the newest is not better than its predecessor.
- Release dates span 2025-07 to 2026-10.
- Across eleven distinct models from three vendors, 22.6% of questions are wrong for all of them (0.3% expected under independence).
- When two models are both wrong, they choose the same wrong option 63% of the time (chance 41%).

*Note on model identity.* Several GLM model names on our provider (4.6, 5, 5.1, 5.2, 5-Turbo) return byte-identical text to GLM-4.5 for fixed prompts. We therefore report only models verified to be distinct — a check we recommend for any "generation" study run through an API.

### 3.2 What the models get right: reading the table

Screening tables in methodology papers are one-factor-at-a-time designs around the authors' optimised conditions. The *design centre* — the candidate sharing the most factor levels with the others — is therefore usually the optimum (Prop. 4).

On the 549 all-varying questions:
- a model-free design-centre rule scores 0.357 versus 0.362 for the best LLM (random 0.177);
- LLM accuracy is 0.50–0.59 when the model picks the centre and 0.15–0.27 otherwise;
- across four LLMs, the accuracy ranking equals the centre-recovery ranking (Fig. 1, right).

Presentation order is the largest shared non-chemical error. Shuffling options changes DeepSeek-V4.1-Flash's choice on 37% of questions. In pairwise elicitation, swapping the order of A and B preserves the judgement only 25–31% of the time.

## 4. ChemHarness

### 4.1 Principles

| # | Principle | Evidence |
|---|---|---|
| P1 | Values come from experiments, not from the model | Asking the LLM for per-condition scores needs 17.5–20.5 experiments to reach 95% of the best yield in Suzuki campaigns — worse than random (15.3) |
| P2 | Memory admits measurements only | Prop. 1; self-verified admission stores 83% known and about 17% wrong items (§6.3) |
| P3 | Key memory by experimental design | Design-structured decoding +5.6 to +19.4 points; text-similarity or nearest-precedent keys give 0.216 |
| P4 | Route transfer per factor | Suzuki: unrouted 10.5 → routed 3.5 experiments; the same DFT similarity goes 10.2 → 4.0 when routed (Prop. 3) |
| P5 | Never worse than the base model; every decision has provenance | Hedge/EXP3 regret bounds (Prop. 2). When rule and LLM agree (84% of questions), accuracy is 0.648; when they disagree, the rule gets 0.596 versus 0.294 for the LLM |
| P6 | Gate model-supplied structure on data | LLM value-similarity helps only where it correlates with data (r = 0.70: −4.0 to −4.5 experiments); elsewhere it is uncorrelated or inverted |

### 4.2 Layers

The harness is a pipeline of layers (`docs/ARCHITECTURE.md`); Fig. 2 (`paper/fig_architecture.pdf`) shows the flow.

- **L1 Design compiler.** Identity resolution maps names and SMILES to InChIKey blocks, parses temperature, time, wavelength and pressure, and marks absences. The resulting design graph uses Hamming distance over factors and defines the design centre.
- **L2 Experimental memory.** An append-only ledger refuses non-measurements. Within a campaign it stores main effects. Across campaigns it performs factor-routed transfer, with per-factor source weights supplied by a structure oracle. Six oracles share one interface: uniform, flat-attribute, attribute routing (chemist- or LLM-declared), elicited pairwise relevance, data-learned routing, and the structure gate.
- **L3 Decision.** For static questions, design-structured decoding (DSD): main-effect transfer from the best measured level (with a 5-point margin) or the design centre, falling back to the LLM. For campaigns, sequential acquisition: the prior plus an online ridge correction, shared by every compared method.
- **L4 Gates.** Hedge/EXP3 over the correction strength, and agreement-based selective prediction.
- **L5 Verification.** Exact spectral constraints — formula, symmetry-based bounds on the number of distinct carbon environments, and ¹H integration packing — inside a propose–verify–refine–rank loop.
- **Audit.** Every decision is attributed to design, data, structure or the LLM.

## 5. Experiments

### 5.1 Static: RxnOptBench precedent subsets

There are 850 single-varying and 310 all-varying questions; each shows 2–5 measured same-table rows. Every arm makes one LLM call per question. CIs are paired and paper-clustered (95%).

| Backbone | No precedents | Precedents in prompt | Design rule | **DSD** | DSD − in-prompt |
|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | 0.455 / 0.403 | 0.592 / 0.371 | 0.631 / 0.423 | **0.649 / 0.426** | +5.8 [3.2, 8.2] / +5.5 [0.3, 10.4] |
| GLM-4.7 | 0.434 / 0.323 | 0.573 / 0.316 | 0.613 / 0.416 | **0.629 / 0.397** | +5.6 [2.8, 8.6] / +8.1 [1.8, 14.5] |
| GLM-4.5-Air | 0.446 / 0.310 | 0.439 / 0.248 | 0.625 / 0.394 | **0.633 / 0.394** | +19.4 [14.6, 24.6] / +14.5 [8.1, 21.3] |
| GPT-6-Luna | 0.480 / 0.396 | 0.538 / 0.307 | 0.627 / 0.399 | **0.647 / 0.413** | +11.0 [7.2, 14.6] / +10.6 [4.5, 16.7] |
| GPT-6.2-Sol (frontier) | 0.521 / 0.403 | 0.643 / 0.386 | 0.635 / 0.422 | **0.668 / 0.439** | +2.5 [−0.2, 5.2] / +5.3 [0.0, 10.1] |

Cells give single-varying / all-varying accuracy. Random: 0.366 / 0.172.

**Three observations.**
- The rule lands at the same level for every backbone because it does not use the model where it applies.
- Precedents in the prompt help only the stronger models, and they *hurt* GLM-4.5-Air. LLMs anchor on the option nearest the best precedent, a heuristic with 0.216 accuracy.
- The frontier model uses precedents about as well as the rule on single-varying questions (0.643 vs 0.635). DSD's margin shrinks there to +2.5 points (n.s.), while it remains +5.3 on all-varying questions. DSD never falls below the prompt setting on any of the five backbones. Its gain is largest where the backbone is weakest, which is what a measurement-grounded component should do.

**Leakage control.** 112 questions contain a precedent row identical to a candidate. Excluding them leaves every gain unchanged: Flash +4.7 / +7.3, GLM-4.5-Air +19.6 / +16.1.

**Ablations.**
- Raw strings instead of identity resolution: the centre rule drops from 0.357 to 0.337.
- Additive residual correction on precedents: neutral.
- Text-similarity keys: 0.216.

### 5.2 Sequential: high-throughput campaigns

Each campaign is one substrate (pair) screened on a shared condition grid:
- Suzuki: 12 campaigns × 308 conditions;
- Buchwald–Hartwig: 15 × 264;
- amide coupling (Wang et al., Nature 2024): 10 × 96.

The budget is 20 experiments; the metric is the number of steps to reach 95% of the campaign maximum. Evaluation is leave-one-campaign-out with campaign-clustered CIs; every method shares one acquisition loop.

Tables: Suzuki (12 campaigns), Buchwald–Hartwig (15), amide coupling (Wang et al., Nature 2024; 10 anilines × 96 conditions). Leave-one-campaign-out, 10 seeds, steps to 95% of the campaign maximum (packaged harness, `runs/results/hte3/forms.md`).

| Arm | Suzuki | Buchwald–Hartwig | Amide |
|---|---|---|---|
| random | 15.3 | 16.4 | 16.7 |
| naive transfer (main effects, uniform) | 10.5 | 6.7 | 14.4 |
| **flat attributes + hybrid transfer (no LLM, no chemist)** | **5.9** (−4.6 [−8.3, −1.6]) | **4.8** (−1.9 [−3.7, −0.3]) | **9.1** (−5.3 [−12.3, +2.2]) |
| data-learned routing + transfer-form gate | 3.4 | 7.3 | 8.4 |
| chemist routing (main effects) | 3.5 | 4.9 | 14.7 (pre-registered) |

On Suzuki (brainstorm B protocol):

| Suzuki arm | Steps to 95% |
|---|---|
| single-task GP-BO (DFT descriptors) | 13.3 |
| DFT similarity (one weight per source) | 10.2 |
| the same similarity routed per factor | 4.0 |
| LLM-declared routing (DeepSeek-V4-Pro / Flash / GLM-4.7) | 4.4 / 4.8 / 5.8 |
| LLM per-condition scores (values) | 17.5–20.5 |

On the amide table the transferable information sits in activator × base interactions, which a main-effects prior cannot carry. There, the pre-registered chemist rule and the GLM-declared routings fail, and the structure gate rejects them (activator routing rejected for 10/10 targets).

On Buchwald–Hartwig, transfer of main effects reaches 95% in 6–8 experiments versus 16.6 for random. The LLM's own priors are near random (Spearman −0.15 to 0.23), and structure adds at most 0.8 experiments.

**Few sources and unseen attribute values (P6).**
- With 3–4 source campaigns, LLM-declared structure beats data-learned routing by 1.0–1.7 experiments. However, a flat-attribute prior that uses no LLM recovers 0.9–1.1 of that. Only DeepSeek-V4-Pro is significantly better than the flat prior, and its structure matches the chemist rule.
- For unseen attribute values, LLM value-similarity helps in one of four holdouts (unseen boron reagents, −4.0 to −4.5 experiments). That is exactly where its similarity correlates with the data (r = 0.70); elsewhere r is between −0.27 and +0.27.
- The structure gate turns this into a rule: accept model structure for a factor only if it predicts held-out completed campaigns at least as well as the fallback. On real data the gate behaves as a safety device rather than a source of gain:
- it rejects the wrong activator routing on amide coupling for 10/10 targets;
- it brings a wrong GLM-4.7 routing on Suzuki back to the flat-attribute level (8.3 vs 10.0 experiments);
- when the proposed routing is already right, it costs about one experiment (6.25 → 7.33).

### 5.3 Competing memories on our tasks

Papers are streamed in publication order; memory is written after each question and retrieved by TF-IDF top-3 over question text (`runs/results/baselines/REPORT.md`). GLM-4.5-Air, accuracy on the 850 single / 310 all-varying precedent questions:

| Arm | Single | All | Calls / q |
|---|---|---|---|
| precedents in prompt | 0.434 | 0.255 | 1 |
| self-consistency @3 | 0.444 | 0.252 | 3 |
| one CoT stream, no memory | 0.516 | 0.274 | 1 |
| ChemAgent-style memory (self-judged admission) | 0.514 | 0.271 | 2 |
| same pipeline, admit everything | 0.514 | 0.261 | 2 |
| dual-stream agreement memory | 0.509 | 0.242 | 3 |
| oracle solution memory (admits only correct answers) | 0.532 | 0.316 | 1.5 |
| **DSD (ours)** | **0.633** | **0.394** | 2 |

**DSD versus memory.** Pooled over both subsets, DSD beats ChemAgent-style memory by +12.0 [+7.1, +17.0] points, dual-stream memory by +13.1 [+8.5, +17.6] and oracle memory by +9.5 [+4.9, +14.0], using half to a third of their tokens.

**Where the memory gains come from.** The memory arms gain 5–6 points over the prompt baseline, but none of that comes from what they store:
- self-judged admission equals admitting everything (+0.3 [−1.7, +2.3]);
- a single CoT call without memory reproduces the gain (ChemAgent − CoT: −0.3 [−4.2, +3.7]);
- even gold-verified admission adds only +2.8 [+0.3, +5.2] over admitting everything;
- the learning curve is flat while the memory triples in size.

**Admission quality.** More than half of the admitted solutions are wrong (precision 0.48–0.49). The dual-stream gate, by construction, admits only answers the stateless model already gave.

**Equal-call comparison.** At equal call counts, memory beats self-consistency by about +5 points; we report this.

**Other backbones.** On the first 464 questions by date we repeated the comparison on two more models.
- *GPT-6-Luna (second vendor).* DSD 0.616 vs ChemAgent-style 0.476, dual-stream 0.517 and oracle memory 0.481. That is +10 to +14 points, and all CIs exclude 0. Here the solution memories are *worse* than one CoT call without memory (ChemAgent − CoT: −6.0 [−10.6, −1.3]), and oracle admission equals self-judged admission (+0.4 [−2.7, +3.3]).
- *GLM-4.7.* DSD leads by 2.6–5.2 points, which is not significant on this prefix.

Across the three backbones, the gain of solution memory ranges from +6 to −3 points and never exceeds a single CoT call.

### 5.4 ChemAgent's benchmark: a reasoning-bound control

SciBench-chem has 229 items (paper version; the 223-item release is also scored). We use GLM-4.7 with thinking off and 3 runs, and report paired item-level CIs against direct CoT. Full report: `runs/results/scibench_harness/REPORT.md`.

The harness applies our principle here as follows: the LLM writes a typed solution structure (quantities with units, equations, sign convention) after a short derivation; CODATA constants, IUPAC masses, unit conversion and sandboxed arithmetic supply the values; exact checks verify dimensions, sign convention and order of magnitude.

| Method | GLM-4.7 (229, 3 runs) | GPT-6-Luna (229, 1 run) | Calls / item |
|---|---|---|---|
| direct CoT | 75.0 | 77.3 | 1 |
| program-of-thought | 70.0 (−4.9 [−8.9, −1.2]) | 77.3 (+0.0) | 1 |
| self-consistency @2 | — | 78.2 (+0.9 [−2.2, +3.9]) | 2 |
| self-consistency @3 | 76.4 (+1.5 [−2.0, +5.0]) | 79.5 (+2.2 [−0.4, +5.2]) | 3 |
| dual-stream memory (ICLR'27 re-implementation) | 76.4 vs 76.6 direct (174 items) | 79.9 (+2.6 [−0.4, +6.1]) | 2 |
| ChemAgent-style memory (ICLR'25 re-implementation) | — | 79.5 (+2.2 [−0.9, +5.2]) | 3 |
| harness: structure + checks + repair | 69.7 (−5.2 [−9.5, −1.0]) | 76.9 (−0.4 [−4.4, +3.5]) | 1.1 |
| harness + CoT cross-check + fallback | 76.6 (+1.6 [−1.5, +4.7]) | 79.5 (+2.2 [−0.9, +5.2]) | 1.2 |

Paired item-level CIs are against direct CoT.

**The LLM is indispensable here.** Removing its structure leaves 1.7%, and deriving before writing the structure is worth +6.5 points.

**Trusted values add nothing.** Constants taken from the model instead of CODATA give 69.4 vs 69.7. The errors are wrong physics (36 per run) and recalled table data (12 per run), which no exact check can repair.

On both vendors every method, including both competitors' memories, lands within the confidence interval of direct CoT and within compute of self-consistency. Our harness reaches the accuracy of ChemAgent-style memory and SC@3 at 1.2 instead of 3 calls per item, but this is an efficiency gain, not an accuracy gain. This is what Prop. 1 predicts for a reasoning-bound benchmark: there is little outcome information to store, so the self-improving memories that ChemAgent and the concurrent submission evaluate here mostly amortise compute. We therefore treat this benchmark as a boundary result.

### 5.5 Structure elucidation

On MolQuest (70 real-data items, DeepSeek-V4.1-Flash), exact verification is sound on 95.7% of real gold structures. Of wrong answers, 62% violate an exact constraint (100% for GLM-4.5-Air). An LLM asked to check the same constraints rejects the true structure 44% of the time.

Filtering 8 samples with the verifier lifts accuracy from 24.3% to 38.6%. LLM self-ranking of the same 8 samples also reaches 38.6%, and a formula check alone captures the gain. The bottleneck is proposal recall: the right structure appears among 8 samples only 51% of the time. We therefore use the verifier as a sound admission and diagnosis tool rather than claim it as a gain.

## 6. What the LLM contributes

### 6.1 Reasoning-bound: indispensable

On SciBench-chem, removing the LLM's structure leaves 1.7%. Letting it derive before writing the structure is worth +6.5 points. Trusted constants and units add nothing (69.4 vs 69.7), because its errors are wrong physics, not wrong numbers (§5.4).

### 6.2 Information-bound: structure that rules and data already supply

We tested every structural role we could think of in which the LLM never states a yield. Paired paper- or campaign-clustered CIs; reports are in `runs/results/rx_structure/REPORT.md` and `runs/results/ht_structure/REPORT.md`.

| Role | Setting | Finding |
|---|---|---|
| similarity between measured and candidate levels | 262 single-varying questions where the level rule is silent | LLM similarity correlates with fingerprints (Spearman 0.80 / 0.63). Transferring measured yields along either one *hurts* (−8.0 points vs DSD on these questions); without the LLM it is no worse |
| which row is the standard condition / controls | 310 all-varying precedent questions | It agrees with the design centre on 75% of unique-centre questions. Inside ties it is no better than the value prior (0.25–0.28 vs an oracle 0.67) |
| identity merging (abbreviations, synonyms) | all subsets | It proposes merges on 54% of questions. Merges that change a decision are mostly wrong (same reagent, different loading — the optimised axis) |
| interacting factor pairs | 3 HTE tables, 1–4 source campaigns | −0.75 [−1.2, −0.3] experiments on Suzuki, but it misjudges the interaction order on amide coupling. Pooled: 0 |
| most important factor for a first batch | cold start | Wrong on Buchwald–Hartwig (ligand vs additive). No better than a D-optimal batch |
| per-factor routing | 3 HTE tables, few sources | Only DeepSeek-V4-Pro beats a flat-attribute prior, and its routing equals the chemist rule |

**Position bias.** Asking for structure instead of values does not remove position bias. The base-row answer agrees across two option orders only 61% of the time, like value answers (63%). The bias comes from choosing an item from a list.

**What does help is the gate.** Per-claim trust and the leave-one-campaign-out structure gate discard wrong claims (trust 0.04–0.13 for the wrong ones) and keep the harness within about one experiment of the better of LLM and data structure. The audit trail records which claims were accepted.

### 6.3 Negative results that shaped the design

1. **Cross-paper residual memory.** Δacc between −1.3 and +1.4 points across 48 configurations, and every CI includes 0.
2. **Alternative elicitation.**
   - Pairwise HodgeRank / Bradley–Terry: no gain at 7–10× the tokens.
   - Reference-anchored contrasts: −10.1 points.
   - Reasoning mode: no gain.
3. **Exact-verifier filtering in structure elucidation.** It lifts 24.3% to 38.6%, but LLM self-ranking gives the same, and recall bounds both.

## 7. Limitations

- The design centre is a property of how screening tables are published. The static gains that count as method are the main-effect transfer part.
- The HTE evidence covers 12–15 campaigns per table.
- The frontier model was reached through a third-party relay; GPT release dates are not verified, so GPT models are left off the date axis.
- RxnOptBench's licence allows releasing code only.

## Appendix pointers

- Theory: Props. 1–4 in `research/THEORY.md`.
- Architecture: `docs/ARCHITECTURE.md`.
- Brainstorm and experiment reports: `runs/results/*/REPORT.md`.

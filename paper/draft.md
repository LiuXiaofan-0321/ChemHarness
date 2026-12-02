# Does Reaction-Condition Knowledge Transfer Along Mechanistic Roles or Along Similarity? A Measurement-Grounded Memory for Chemistry Agents

*Draft v3 — 2026-12-02. Code: `chemharness/`; results: `runs/results/`.*

## Abstract

Chemists reuse a ligand screen on a new substrate not because the two reactions look alike but because the ligand acts on the same elementary step, whereas agent memories retrieve past experience by reaction or text similarity. We ask whether the transferability of a reaction-condition factor is determined by its mechanistic role rather than by overall reaction or text similarity, and test this on five public high-throughput datasets, two of them pre-registered. In cross-couplings it is: ligand and base effects follow the substrate feature of their role, similarity adds nothing once the role is known, and routing transfer by role reaches 95% of the best yield in 2.9 experiments versus 9.2 for similarity; outside textbook chemistry, however, roles assigned by chemists and frontier LLMs are often wrong. Because a model's self-verified solutions carry no outcome information, we build ChemHarness on measurements: its memory stores outcomes, indexes them by design factor and mechanistic role, and accepts LLM-proposed roles only after completed campaigns confirm them. On reaction-condition selection it beats ChemAgent-style and dual-stream solution memories by 9.1–14 points across two LLM vendors.

## 1. Introduction

**The question.** A chemist does not reuse a ligand screen because two reactions *look* alike, but because the ligand acts on the same step — oxidative addition, say — for the same kind of substrate. If condition knowledge transfers along mechanistic roles, then every agent memory we know is keyed the wrong way: they retrieve past experience by reaction or text similarity [@ouyang2026reasoningbank; @zhang2026ace; @wang2025awm; @wei2025evomemory; @tang2025chemagent]. We test this directly.

> *Is the transferability of a reaction-condition factor determined by its mechanistic role — the elementary step it acts on, and hence the substrate feature it depends on — rather than by overall reaction or text similarity?*

**Why it matters for agents.** Recent chemistry agents improve themselves by writing their own solutions to memory:
- ChemAgent [@tang2025chemagent] stores self-judged solutions;
- a concurrent ICLR 2027 submission [@anonymous2026chemharness] stores solutions on which a natural-language stream and a program stream agree.

Both are evaluated on SciBench-chem [@wang2024scibench], a set of textbook calculations, and both assume that correctness can be verified by the model [@cobbe2021verifiers; @lightman2024verify; @chen2023codet].

For choosing conditions for a new reaction, the relevant knowledge is the outcome of experiments, which no model can verify. A memory built from the model's own samples carries no information about such outcomes (Prop. 1). Memory must therefore store measurements — and then the question above decides how those measurements should be indexed.

**Contributions.**
1. *A test of mechanistic-role transfer* (§3).
   - Method: a transfer-kernel analysis on five public HTE tables, chemist and LLM role annotations compared against data, and pre-registered out-of-sample tests.
   - Where it holds: transfer follows the role feature when that feature is discrete and correctly identified (cross-couplings).
   - Where it fails: elsewhere, roles are often mis-assigned. Roles are therefore hypotheses to gate, not facts.
2. *Why memory must store measurements* (§4). Eleven distinct LLMs from three vendors give nearly flat accuracy (0.39–0.47) and shared failures on condition selection. Their successes come mostly from recovering the design centre of the authors' screening table.
3. *ChemHarness* (§5). A harness built on these findings:
   - memory admits measurements only;
   - memory is keyed by design factors and routed per factor by mechanistic role;
   - LLM-proposed roles pass a leave-one-campaign-out gate;
   - every decision carries a no-harm gate and a provenance record.
4. *Results* (§6).
   - Static condition selection: +5.6 to +19.4 points across four LLMs, shrinking to +2.5 / +5.3 on a frontier model.
   - Competing memories: DSD beats ChemAgent-style, dual-stream and gold-verified solution memories by 9.1–13 points on two vendors.
   - Sequential optimisation: role routing needs a third as many experiments as similarity routing on Suzuki.
   - SciBench-chem (the competitors' reasoning-bound benchmark): executing the model's structure as a second view beats a ChemAgent-style memory by +3.5 [+0.2, +6.8] points with fewer calls. The margin is narrow.
5. *What the LLM contributes* (§7). It is indispensable as a reasoner on reasoning-bound tasks and a proposer of testable structural hypotheses (roles, identities, interactions) on information-bound ones.

## 2. Related work

- **Self-improving agents and memory.** ReasoningBank [@ouyang2026reasoningbank], ACE [@zhang2026ace], AWM [@wang2025awm], Evo-Memory [@wei2025evomemory]; in chemistry, ChemAgent [@tang2025chemagent], the ICLR'27 dual-stream submission [@anonymous2026chemharness], InternAgent-1.5 [@feng2026internagent], MolMem [@wang2026molmem], CASCADE [@huang2025cascade]. MemEvolve [@zhang2026memevolve] evolves memory architectures and Dynamic Cheatsheet [@suzgun2026cheatsheet] curates strategies without labels. A minimal similarity-keyed memory often matches both [@liu2026trenchcoat], which makes it the baseline a factor- and role-indexed memory must beat. MEMIG [@jang2026memig] stores oracle-measured effects under domain identifiers; we index by mechanistic role and gate LLM-proposed roles on data.
- **Reaction-condition prediction and optimisation.** RxnOptBench [@ge2026rxnoptbench], EDBO [@shields2021edbo], multi-task and transfer BO [@swersky2013multitask; @feurer2018rgpe; @taylor2023mtbo], LLM-as-optimiser [@liu2024llambo], Iron Mind [@macknight2025ironmind]. GOLLuM [@rankovic2026gollum] optimises within a campaign with LLM embeddings, ChemBOMAS [@han2025chembomas] uses LLM knowledge to partition the space and seed BO, and SciSelect-Gym [@tang2026sciselect] reuses completed campaigns to choose BO configurations. We instead transfer measured condition effects across campaigns, routed by mechanistic role.
- **Design of experiments.** One-factor-at-a-time designs and main-effects models [@montgomery2020design; @czitrom1999ofat].
- **Verified test-time search.** Math and code verifiers [@cobbe2021verifiers; @lightman2024verify; @chen2023codet]; NMR elucidation agents [@morales2026nmr].

We differ in *what* memory stores (measurements only), *how* it is keyed (experimental design, routed per factor), and in treating the LLM as a source of structure that is itself tested against data.

## 3. Does condition knowledge transfer along mechanistic roles?

**Hypothesis.** For a condition factor f (ligand, base, solvent, additive, activator), the agreement between two substrates' effect profiles of f is predicted by whether they share the substrate feature tied to f's mechanistic role, and not by their overall structural or text similarity. Where factors interact strongly, the unit of transfer is the factor combination.

**Data.** We use five public HTE tables in which several substrates are screened on one condition grid:
- Suzuki–Miyaura [@perera2018platform; @shields2021edbo]: 12 substrate pairs × 308 conditions;
- Buchwald–Hartwig [@ahneman2018predicting]: 15 aryl halides × 264;
- amide coupling [@wang2024bandit]: 10 anilines × 96;
- deoxyfluorination [@nielsen2018deoxyfluorination]: 37 alcohols × 20;
- imidazole C–H arylation [@wang2024bandit]: 64 substrate pairs × 24 ligands.

The last two were analysed only after their chemist and LLM role predictions and the analysis code were frozen (pre-registration with sha256 hashes; [@nosek2018preregistration]).

**Transfer kernel.** For every factor and pair of campaigns, the outcome is the Pearson agreement of the factor's main-effect profiles. We regress it on three similarities:
- (a) sharing the role feature;
- (b) Tanimoto similarity of Morgan fingerprints [@rogers2010ecfp; @landrum2026rdkit] of the varying substrates;
- (c) text similarity of their descriptions.

CIs come from a campaign bootstrap [@efron1979bootstrap], together with a role-label permutation test (`runs/results/mech_role/`). Results:
- **Suzuki.** Ligand agreement rises with a shared leaving group: +0.68 [0.18, 1.19], permutation p = 0.001. Base agreement rises with a shared boron species: +0.73 [0.20, 1.16]. Tanimoto similarity has no positive partial association. Text similarity partly mimics the role, because names encode the boron species.
- **Buchwald–Hartwig.** Ligand follows the halogen (+0.21 [−0.01, 0.46], p = 0.005). The base, whose role feature (the amine) is constant in the table, transfers across all substrates (r = 0.74).
- **Amide coupling.** No similarity predicts single-factor transfer. Interactions carry 28–39% of the variance.
- **Pre-registered tables.**
  - The chemist roles largely fail: 0 of 5 hypotheses pass on C–H arylation, and only one sub-test on deoxyfluorination.
  - On C–H arylation the ligand transfers along the aryl bromide (oxidative addition, +0.19 [0.13, 0.25]), not along the imidazole that the chemist pre-registered. This is the role GPT-6.2-Sol pre-registered.

**Who assigns roles correctly?** Of 12 annotated role features, the data support 10 for the chemist, 8 for GPT-6.2-Sol and 7 for GPT-6-Luna. All three fail on the Buchwald–Hartwig additive, which follows the halogen rather than the heteroarene.

**Consequence for optimisation.** We run the same sequential planner with different routings; the metric is the number of experiments needed to reach 95% of the best yield.
- *Suzuki:* role routing needs 2.9 experiments, against 9.2 for Tanimoto routing and 9.3 for text routing (role − Tanimoto: −6.25 [−10.0, −2.9]).
- *Buchwald–Hartwig:* role, Tanimoto and DFT routing tie (4.5–4.9), all faster than uniform (7.0).
- *Amide coupling:* only whole-condition transfer helps (9.4 vs 14.4 experiments for main-effect transfer).
- *Small pre-registered tables:* all transfer arms reach the floor (2.5–3.4 vs about 6 for random).

**Conclusion.** Mechanistic roles provide testable transfer hypotheses. When the role feature is discrete and correctly identified, transfer follows it rather than global similarity. Role assignments by chemists and LLMs are often wrong outside textbook couplings, however. A harness should therefore propose roles (an LLM can) and accept them only when completed campaigns confirm them.

## 4. Why memory must store measurements: the information bottleneck

### 4.1 Accuracy does not move with model generation

RxnOptBench v0.2.6 [@ge2026rxnoptbench]: 1,587 multiple-choice questions (after removing biocatalysis tables) from 235 source papers in the distributed version (the benchmark paper reports 232), published 2025-01 to 2026-03; choose the highest-yield condition set. Accuracy on a fixed subset of 499 questions is shown in Fig. 2:
- GLM-4.5-Air 0.385, GLM-4.5 0.409 [@glm2025glm45], GLM-4.7 0.405, DeepSeek-V4-Pro 0.399 [@deepseek2026v4], GLM-5.3 (thinking) 0.401, GLM-5.3-Flash (thinking) 0.433 [@zhipu2026glmdocs], DeepSeek-V4.1-Flash 0.417 [@deepseek2026apidocs]; random 0.303.
- Four GPT models [@openai2026gptrelay]: GPT-5.6-Luna 0.437, GPT-6-Luna 0.431, GPT-6.1-Sol 0.470, GPT-6.2-Sol 0.442. They are 3–5 points above the others, but the newest is not better than its predecessor.
- Release dates span 2025-07 to 2026-10.
- Across eleven distinct models from three vendors, 22.6% of questions are wrong for all of them (0.3% expected under independence).
- When two models are both wrong, they choose the same wrong option 63% of the time (chance 41%).

*Model identity.* Several GLM names on our provider (4.6, 5, 5.1, 5.2, 5-Turbo) return byte-identical text to GLM-4.5, so we report only models verified to be distinct.

### 4.2 What the models get right: reading the table

Screening tables in methodology papers are one-factor-at-a-time designs around the authors' optimised conditions [@czitrom1999ofat]. The *design centre* — the candidate sharing the most factor levels with the others — is therefore usually the optimum (Prop. 4).

On the 549 all-varying questions:
- a model-free design-centre rule scores 0.357 versus 0.362 for the best LLM (random 0.177);
- LLM accuracy is 0.50–0.59 when the model picks the centre and 0.15–0.27 otherwise;
- across four LLMs, the accuracy ranking equals the centre-recovery ranking (Fig. 2, right).

Presentation order is the largest shared non-chemical error, as reported for multiple-choice LLM evaluation generally [@zheng2024robust; @pezeshkpour2023order]. Shuffling options changes DeepSeek-V4.1-Flash's choice on 37% of questions. In pairwise elicitation, swapping the order of A and B preserves the judgement only 25–31% of the time.

## 5. ChemHarness

### 5.1 Principles

Table: Design principles of ChemHarness and the evidence behind each.

| # | Principle | Evidence |
|---|---|---|
| P1 | Values come from experiments, not from the model | LLM per-condition scores need 17.5–20.5 Suzuki experiments to reach 95%; random needs 15.3 |
| P2 | Memory admits measurements only | Prop. 1; self-verified admission stores 83% known and 17% wrong items |
| P3 | Key memory by experimental design | DSD +5.6 to +19.4 points; text-similarity keys give 0.216 |
| P4 | Route transfer per factor | Suzuki: 10.5 → 3.5 experiments; DFT similarity 10.2 → 4.0 when routed (Prop. 3) |
| P5 | Never worse than the base model; provenance for every decision | Hedge/EXP3 bound (Prop. 2); on disagreement the rule gets 0.596, the LLM 0.294 |
| P6 | Gate model-supplied structure on data | LLM similarity helps only where it correlates with data (r = 0.70) |

### 5.2 Layers

The harness is a pipeline of layers (`docs/ARCHITECTURE.md`); Fig. 3 shows the flow.

- **L1 Design compiler.** Identity resolution maps names and SMILES to InChIKey blocks, parses temperature, time, wavelength and pressure, and marks absences. The resulting design graph uses Hamming distance over factors and defines the design centre.
- **L2 Experimental memory.** An append-only ledger refuses non-measurements. Within a campaign it stores main effects. Across campaigns it performs factor-routed transfer, with per-factor source weights supplied by a structure oracle. Six oracles share one interface: uniform, flat-attribute, attribute routing (chemist- or LLM-declared), elicited pairwise relevance, data-learned routing, and the structure gate.
- **L3 Decision.** For static questions, design-structured decoding (DSD): main-effect transfer from the best measured level (with a 5-point margin) or the design centre, falling back to the LLM. For campaigns, sequential acquisition: the prior plus an online ridge correction, shared by every compared method.
- **L4 Gates.** Hedge [@freund1997hedge] / EXP3 [@auer2002exp3] over the correction strength, and agreement-based selective prediction [@geifman2017selective].
- **L5 Verification.** Exact spectral constraints — formula, symmetry-based bounds on the number of distinct carbon environments, and ¹H integration packing — inside a propose–verify–refine–rank loop.
- **Audit.** Every decision is attributed to design, data, structure or the LLM.

## 6. Experiments

### 6.1 Static: RxnOptBench precedent subsets

There are 850 single-varying and 310 all-varying questions; each shows 2–5 measured same-table rows. Every arm makes one LLM call per question. CIs are paired and paper-clustered (95%).

Table: RxnOptBench precedent subsets: accuracy on single-varying / all-varying questions; last column, DSD minus precedents-in-prompt with paired, paper-clustered 95% CIs.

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

### 6.2 Sequential: high-throughput campaigns

Each campaign is one substrate (pair) screened on a shared grid: Suzuki 12 campaigns × 308 conditions, Buchwald–Hartwig 15 × 264, amide coupling [@wang2024bandit] 10 × 96. Metric: experiments to reach 95% of the campaign maximum (budget 20), leave-one-campaign-out, 10 seeds, campaign-clustered CIs; every method shares one acquisition loop. Additional Suzuki baselines (single-task GP-BO, DFT similarity, LLM values) are in Appendix C.

Table: Experiments to reach 95% of the campaign maximum (leave-one-campaign-out, 10 seeds; lower is better). Parentheses: difference to naive transfer with a campaign-clustered 95% CI.

| Arm | Suzuki | Buchwald–Hartwig | Amide |
|---|---|---|---|
| random | 15.3 | 16.4 | 16.7 |
| naive transfer (main effects, uniform) | 10.5 | 6.7 | 14.4 |
| **flat attributes + hybrid transfer (no LLM, no chemist)** | **5.9** (−4.6 [−8.3, −1.6]) | **4.8** (−1.9 [−3.7, −0.3]) | **9.1** (−5.3 [−12.3, +2.2]) |
| data-learned routing + transfer-form gate | 3.4 | 7.3 | 8.4 |
| chemist routing (main effects) | 3.5 | 4.9 | 14.7 (pre-registered) |

On the amide table the transferable information sits in activator × base interactions, which a main-effects prior cannot carry. There, the pre-registered chemist rule and the GLM-declared routings fail, and the structure gate rejects them (activator routing rejected for 10/10 targets).

On Buchwald–Hartwig, transfer of main effects reaches 95% in 6–8 experiments versus 16.6 for random. The LLM's own priors are near random (Spearman −0.15 to 0.23), and structure adds at most 0.8 experiments.

**Few sources and unseen attribute values (P6).**
- With 3–4 source campaigns, LLM-declared structure beats data-learned routing by 1.0–1.7 experiments. However, a flat-attribute prior that uses no LLM recovers 0.9–1.1 of that. Only DeepSeek-V4-Pro is significantly better than the flat prior, and its structure matches the chemist rule.
- For unseen attribute values, LLM value-similarity helps in one of four holdouts (unseen boron reagents, −4.0 to −4.5 experiments). That is exactly where its similarity correlates with the data (r = 0.70); elsewhere r is between −0.27 and +0.27.
- The structure gate turns this into a rule: accept model structure for a factor only if it predicts held-out completed campaigns at least as well as the fallback. On real data the gate behaves as a safety device rather than a source of gain:
- it rejects the wrong activator routing on amide coupling for 10/10 targets;
- it brings a wrong GLM-4.7 routing on Suzuki back to the flat-attribute level (8.3 vs 10.0 experiments);
- when the proposed routing is already right, it costs about one experiment (6.25 → 7.33).

### 6.3 Competing memories on our tasks

Papers are streamed in publication order; memory is written after each question and retrieved by TF-IDF top-3 over question text (`runs/results/baselines/REPORT.md`). GLM-4.5-Air, accuracy on the 850 single / 310 all-varying precedent questions (Table 4).

Table: Competing memories on the precedent stream (GLM-4.5-Air): accuracy on single- and all-varying questions and LLM calls per question.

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

**Second vendor, full stream.** On GPT-6-Luna over all 1,160 questions:
- DSD reaches 0.584. The solution memories reach 0.471–0.493, a single CoT call without memory 0.510, and precedents in the prompt 0.482.
- DSD leads every memory by 9.1–11.3 points, and the CIs exclude 0 on both subsets.
- The memories raise utility by 2.4–3.7 points (they pick higher-yield wrong options) but not accuracy.

**Stronger backbone.** On GLM-4.7 (first 464 questions by date), DSD leads by 2.6–5.2 points, which is not significant.


### 6.4 ChemAgent's benchmark: verified structure as a second view

SciBench-chem [@wang2024scibench] has 229 test items in the paper version; the 223-item release is also scored. All design choices were frozen on the 43 disjoint development items with worked solutions, and the test items were run once. Every LLM call counts towards the calls per item, cache hits included. Full report: `runs/results/scibench_harness/REPORT_H3.md`.

**H3.** The LLM writes a typed, unit-annotated solution structure. Values come from trusted sources: CODATA constants [@mohr2025codata], IUPAC atomic weights [@prohaska2022atomic], pint units [@grecco2026pint], and typed numerical operators (integration, root finding, eigenvalues) evaluated with SciPy [@virtanen2020scipy] in a sandbox. Exact checks verify dimensions, a pV-work sign convention and the order of magnitude. A direct CoT [@wei2022cot] answer is the second view. If the executed structure and the CoT answer agree within 5%, that value is returned (2 calls). Otherwise a second structure and then a second CoT sample are drawn and a majority vote decides.

Table: SciBench-chem accuracy (%) on the 229-item version, mean of 2 runs unless noted, and LLM calls per item.

| Method | GPT-6-Luna | GPT-6-Sol | Calls / item |
|---|---|---|---|
| direct CoT | 77.5 | 80.8 | 1 |
| self-consistency @3 | 79.0 | 80.3 | 3 |
| dual-stream memory (1 run) | 79.9 | — | 2 |
| ChemAgent-style memory | 77.9 | 80.3 | 3 |
| ChemAgent, dev-seeded library (1 run) | 79.5 | — | 3 |
| **H3 (ours)** | **81.4** | **82.8** | **2.3 / 2.2** |

**Paired item-level CIs for H3 on GPT-6-Luna.**
- vs direct: +3.9 [+1.1, +7.0].
- vs ChemAgent-style memory: +3.5 [+0.2, +6.8].
- vs SC@3: +2.4 [−0.2, +5.2].
- vs the dev-seeded ChemAgent: +2.0 [−1.3, +5.2].

**On GPT-6-Sol.**
- vs SC@3: +2.4 [+0.2, +4.8].
- vs ChemAgent: +2.4 [−0.4, +5.5].
- vs direct: +2.0 [+0.0, +4.1].
- On a one-in-four subset of frontier GPT-6.2-Sol: no gain (83.9 vs 83.9, n = 56).

**H3 therefore matches or exceeds the 3-call competitors with fewer calls, but the margin is narrow.** Where the gain comes from:
- A second view that executes the model's own structure, combined with adaptive escalation on disagreement: sign errors fall from 5 to 1 per run.
- Not memory: a dev-verified equation-template memory adds nothing (80.8), and ChemAgent's memory adds +0.4 over direct.
- Not trusted values: values taken from the model give 78.2 vs 77.9.

**Why the margin cannot grow much.** About 12% of items are answered wrongly by both views in the same way: textbook conventions and gold-label noise. No method that only re-uses the model's own knowledge can fix these. This is Prop. 1 on a reasoning-bound benchmark.

## 7. What the LLM contributes

### 7.1 Reasoning-bound: indispensable

On SciBench-chem, removing the LLM's structure leaves 1.7%. Letting it derive before writing the structure is worth +6.5 points. Trusted constants and units add nothing, because its errors are wrong physics, not wrong numbers (§6.4).

### 7.2 Information-bound: structure that rules and data already supply

We tested every structural role in which the LLM never states a yield (Appendix D; paired, clustered CIs). The LLM's similarity judgements correlate with fingerprints (Spearman 0.80 / 0.63), and transferring yields along them hurts (−8.0 points where the level rule is silent). Its standard-row choices agree with the design centre on 75% of unique-centre questions but are no better than the value prior inside ties. Its identity merges are mostly wrong when they matter; its interaction and cold-start claims help on Suzuki only.

**What does help is the gate.** Per-claim trust and the leave-one-campaign-out structure gate discard wrong claims (trust 0.04–0.13) and keep the harness within about one experiment of the better of LLM and data structure.

## 8. Limitations

Static gains partly reflect how screening tables are published (the design centre); the method's share is the main-effect transfer. HTE evidence covers 10–64 campaigns per table. GPT models were reached through a third-party relay with unverified release dates.

## AI Use Statement

The LLMs studied in this paper (GLM, DeepSeek and GPT models) are the experimental subjects and were called through provider APIs as described in §4 and §6. In addition, Claude models (Anthropic) were used as coding and research assistants under the authors' direction: they wrote and ran experiment code, drafted and edited text, and checked bibliography entries against primary records. The authors are responsible for all content.

## Impact Statement

This work studies how chemistry agents should store and transfer experimental knowledge. All experiments use public high-throughput datasets of common synthetic reactions (cross-couplings, amide couplings, deoxyfluorination, C–H arylation) and a public textbook benchmark; no new hazardous capability is introduced. Because the harness admits only measurements and records the provenance of every decision, it makes an agent's recommendations easier to audit. As with any reaction-optimisation tool, the methods could be applied to undesirable targets; we release code only, under the data licences of the benchmarks used.

## Appendix

## Structure elucidation with exact verification

On MolQuest [@han2026molquest] (70 real-data items, DeepSeek-V4.1-Flash), exact verification is sound on 95.7% of real gold structures. Of wrong answers, 62% violate an exact constraint (100% for GLM-4.5-Air). An LLM asked to check the same constraints rejects the true structure 44% of the time.

Filtering 8 samples with the verifier lifts accuracy from 24.3% to 38.6%. LLM self-ranking of the same 8 samples also reaches 38.6%, and a formula check alone captures the gain. The bottleneck is proposal recall: the right structure appears among 8 samples only 51% of the time. We therefore use the verifier as a sound admission and diagnosis tool rather than claim it as a gain.


## Negative results that shaped the design

1. **Cross-paper residual memory.** Δacc between −1.3 and +1.4 points across 48 configurations, and every CI includes 0.
2. **Alternative elicitation.**
   - Pairwise HodgeRank [@jiang2011hodgerank] / Bradley–Terry [@bradley1952rank]: no gain at 7–10× the tokens.
   - Reference-anchored contrasts: −10.1 points.
   - Reasoning mode: no gain.
3. **Exact-verifier filtering in structure elucidation.** It lifts 24.3% to 38.6%, but LLM self-ranking gives the same, and recall bounds both.


## Additional Suzuki baselines

Table: Additional Suzuki baselines (leave-one-campaign-out, brainstorm-B protocol; experiments to reach 95%).

| Suzuki arm | Steps to 95% |
|---|---|
| single-task GP-BO with DFT descriptors [@shields2021edbo] | 13.3 |
| DFT similarity (one weight per source) | 10.2 |
| the same similarity routed per factor | 4.0 |
| LLM-declared routing (DeepSeek-V4-Pro / Flash / GLM-4.7) | 4.4 / 4.8 / 5.8 |
| LLM per-condition scores (values) | 17.5–20.5 |

## LLM structural roles tested on information-bound tasks

Table: Structural roles in which the LLM never states a yield, the setting, and the finding.

| Role | Setting | Finding |
|---|---|---|
| similarity between measured and candidate levels | 262 single-varying questions where the level rule is silent | LLM similarity correlates with fingerprints (Spearman 0.80 / 0.63). Transferring measured yields along either one *hurts* (−8.0 points vs DSD on these questions); without the LLM it is no worse |
| which row is the standard condition / controls | 310 all-varying precedent questions | It agrees with the design centre on 75% of unique-centre questions. Inside ties it is no better than the value prior (0.25–0.28 vs an oracle 0.67) |
| identity merging (abbreviations, synonyms) | all subsets | It proposes merges on 54% of questions. Merges that change a decision are mostly wrong (same reagent, different loading — the optimised axis) |
| interacting factor pairs | 3 HTE tables, 1–4 source campaigns | −0.75 [−1.2, −0.3] experiments on Suzuki, but it misjudges the interaction order on amide coupling. Pooled: 0 |
| most important factor for a first batch | cold start | Wrong on Buchwald–Hartwig (ligand vs additive). No better than a D-optimal batch |
| per-factor routing | 3 HTE tables, few sources | Only DeepSeek-V4-Pro beats a flat-attribute prior, and its routing equals the chemist rule |

## Code and reports

The theory (Props. 1–4) is in `research/THEORY.md`, the architecture in `docs/ARCHITECTURE.md`, and every experiment report in `runs/results/*/REPORT.md` of the code release.

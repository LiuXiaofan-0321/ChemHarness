# Remember Measurements, Index by Mechanism: What a Self-Improving Chemistry Agent Should Store

*Draft v2 — 2026-12-02. Code: `chemharness/`; results: `runs/results/`.*

## Abstract

Self-improving chemistry agents grow a memory from their own solutions and retrieve it by similarity. We ask two questions about this design, both answered with experiments on public data.

**What should be stored?** A memory whose contents are functions of the model's own samples carries no information about experimental outcomes (Prop. 1).
- On a reasoning-bound benchmark (SciBench-chem [@wang2024scibench], used by ChemAgent [@tang2025chemagent] and a concurrent ICLR 2027 submission [@anonymous2026chemharness]), such memories land within the compute budget of direct chain-of-thought.
- On an information-bound task (choosing conditions for newly published reactions), eleven distinct LLMs from three vendors stall at 0.39–0.47 accuracy (random 0.30). 22.6% of questions defeat all of them.
- Here a memory of *measurements*, organised by the experimental design, beats ChemAgent-style, dual-stream and even gold-verified solution memories by 9.5–14 points.

**How should it be indexed?** We test whether condition knowledge transfers between substrates along a factor's *mechanistic role* — the elementary step it acts on, and hence the substrate feature it depends on — rather than along overall structural or text similarity. Five public high-throughput tables, two of them pre-registered, show both sides:
- **Where it holds.** In cross-couplings, ligand effects follow the electrophile (oxidative addition) and base effects follow the boron species (transmetalation), while Tanimoto and text similarity carry no signal. Routing transfer by role needs 2.9 experiments to reach 95% of the best yield, against 9.2 for Tanimoto and 9.3 for text routing.
- **Where it fails.** In non-textbook reactions, roles assigned by a chemist or by frontier LLMs are often wrong, and most pre-registered role predictions fail.

**ChemHarness** therefore stores only measurements, indexes them by design factor and mechanistic role, and treats roles as hypotheses that an LLM may propose but completed campaigns must confirm.

## 1. Introduction

**Self-improving agents and their memories.** Recent chemistry agents improve themselves by writing experience to memory:
- ChemAgent [@tang2025chemagent] stores self-judged solutions;
- a concurrent ICLR 2027 submission [@anonymous2026chemharness] stores solutions on which a natural-language stream and a program stream agree.

Both retrieve past solutions by text similarity, both are evaluated on SciBench-chem [@wang2024scibench] (a set of textbook calculations), and both inherit an assumption from mathematics and coding: correctness can be verified by the model [@cobbe2021verifiers; @lightman2024verify; @chen2023codet], so memory can be grown from the model's own outputs.

**Two questions a chemist would ask.**
1. *What is worth remembering?* A textbook calculation is reasoning-bound: everything needed is in the problem and in the model. Choosing conditions for a newly published reaction is information-bound: whether it gives 80% or 8% is decided by the flask. A memory built from the model's own samples carries no information about such outcomes (Prop. 1), so for information-bound tasks memory must store measurements.
2. *What makes past experience relevant?* A chemist does not reuse a ligand screen because two reactions *look* alike, but because the ligand acts on the same step for the same kind of substrate. If condition knowledge transfers along mechanistic roles, memory keyed by reaction or text similarity — the default in every agent memory we know [@ouyang2026reasoningbank; @zhang2026ace; @wang2025awm; @wei2025evomemory] — retrieves the wrong experience.

**Contributions.**
1. *Measurement of the information bottleneck* (§3). Eleven distinct LLMs from three vendors give nearly flat accuracy and shared failures on condition selection. Their successes come mostly from recovering the design centre of the authors' screening table.
2. *A test of mechanistic-role transfer* (§4). We run a transfer-kernel analysis on five public HTE tables, compare chemist- and LLM-assigned roles against the data, and run pre-registered out-of-sample tests.
   - The hypothesis holds where the role feature is discrete and correctly identified (cross-couplings).
   - It fails, or the roles are mis-assigned, elsewhere.
   - Roles are therefore hypotheses to gate, not facts.
3. *ChemHarness* (§5). A harness built on these findings, with six principles each backed by an experiment.
   - Memory admits measurements only.
   - Memory is keyed by design factors and routed per factor by role.
   - Role claims from an LLM pass a leave-one-campaign-out gate.
   - Every decision carries a no-harm gate and a provenance record.
4. *Head-to-head results* (§6).
   - Static condition selection: +5.6 to +19.4 points across four LLMs, shrinking to +2.5 / +5.3 on a frontier model.
   - Competitor memories: we beat ChemAgent-style, dual-stream and gold-verified solution memories by 9.5–14 points.
   - Sequential optimisation: on five HTE tables, transfer needs about half as many experiments as naive transfer, and role routing needs a third as many as similarity routing on Suzuki.
   - On the competitors' own reasoning-bound benchmark, our verified-structure harness is compared against both competitors at matched compute.
5. *What the LLM contributes* (§7). It is indispensable as a reasoner on reasoning-bound tasks. On information-bound tasks it is a proposer of structural hypotheses — roles, identities, interactions — whose value depends on gating.

## 2. Related work

- **Self-improving agents and memory.** ReasoningBank [@ouyang2026reasoningbank], ACE [@zhang2026ace], AWM [@wang2025awm], Evo-Memory [@wei2025evomemory]; in chemistry, ChemAgent [@tang2025chemagent], the ICLR'27 dual-stream submission [@anonymous2026chemharness], InternAgent-1.5 [@feng2026internagent], MolMem [@wang2026molmem], CASCADE [@huang2025cascade].
- **Reaction-condition prediction and optimisation.** RxnOptBench [@ge2026rxnoptbench], EDBO [@shields2021edbo], multi-task and transfer BO [@swersky2013multitask; @feurer2018rgpe; @taylor2023mtbo], LLM-as-optimiser [@liu2024llambo], Iron Mind [@macknight2025ironmind].
- **Design of experiments.** One-factor-at-a-time designs and main-effects models [@montgomery2020design; @czitrom1999ofat].
- **Verified test-time search.** Math and code verifiers [@cobbe2021verifiers; @lightman2024verify; @chen2023codet]; NMR elucidation agents [@morales2026nmr].

We differ in *what* memory stores (measurements only), *how* it is keyed (experimental design, routed per factor), and in treating the LLM as a source of structure that is itself tested against data.

## 3. The information bottleneck

### 3.1 Accuracy does not move with model generation

RxnOptBench v0.2.6 [@ge2026rxnoptbench]: 1,587 multiple-choice questions (after removing biocatalysis tables) from 235 source papers in the distributed version (the benchmark paper reports 232), published 2025-01 to 2026-03; choose the highest-yield condition set. Accuracy on a fixed subset of 499 questions is shown in Fig. 1 (`runs/results/gen/fig_gen_axis.png`):
- GLM-4.5-Air 0.385, GLM-4.5 0.409 [@glm2025glm45], GLM-4.7 0.405, DeepSeek-V4-Pro 0.399 [@deepseek2026v4], GLM-5.3 (thinking) 0.401, GLM-5.3-Flash (thinking) 0.433, DeepSeek-V4.1-Flash 0.417; random 0.303.
- Four GPT models: GPT-5.6-Luna 0.437, GPT-6-Luna 0.431, GPT-6.1-Sol 0.470, GPT-6.2-Sol 0.442. They are 3–5 points above the others, but the newest is not better than its predecessor.
- Release dates span 2025-07 to 2026-10.
- Across eleven distinct models from three vendors, 22.6% of questions are wrong for all of them (0.3% expected under independence).
- When two models are both wrong, they choose the same wrong option 63% of the time (chance 41%).

*Note on model identity.* Several GLM model names on our provider (4.6, 5, 5.1, 5.2, 5-Turbo) return byte-identical text to GLM-4.5 for fixed prompts. We therefore report only models verified to be distinct — a check we recommend for any "generation" study run through an API.

### 3.2 What the models get right: reading the table

Screening tables in methodology papers are one-factor-at-a-time designs around the authors' optimised conditions [@czitrom1999ofat]. The *design centre* — the candidate sharing the most factor levels with the others — is therefore usually the optimum (Prop. 4).

On the 549 all-varying questions:
- a model-free design-centre rule scores 0.357 versus 0.362 for the best LLM (random 0.177);
- LLM accuracy is 0.50–0.59 when the model picks the centre and 0.15–0.27 otherwise;
- across four LLMs, the accuracy ranking equals the centre-recovery ranking (Fig. 1, right).

Presentation order is the largest shared non-chemical error, as reported for multiple-choice LLM evaluation generally [@zheng2024robust; @pezeshkpour2023order]. Shuffling options changes DeepSeek-V4.1-Flash's choice on 37% of questions. In pairwise elicitation, swapping the order of A and B preserves the judgement only 25–31% of the time.

## 4. Does condition knowledge transfer along mechanistic roles?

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

**Who assigns roles correctly?** Counting annotated role features that the data support (12 factor annotations):

| Annotator | Supported by data |
|---|---|
| chemist | 10 / 12 |
| GPT-6.2-Sol | 8 / 12 |
| GPT-6-Luna | 7 / 12 |

All three fail on the Buchwald–Hartwig additive, which follows the halogen rather than the heteroarene.

**Consequence for optimisation.** We run the same sequential planner with different routings; the metric is the number of experiments needed to reach 95% of the best yield.
- *Suzuki:* role routing needs 2.9 experiments, against 9.2 for Tanimoto routing and 9.3 for text routing (role − Tanimoto: −6.25 [−10.0, −2.9]).
- *Buchwald–Hartwig:* role, Tanimoto and DFT routing tie (4.5–4.9), all faster than uniform (7.0).
- *Amide coupling:* only whole-condition transfer helps (9.4 vs 14.4 experiments for main-effect transfer).
- *Small pre-registered tables:* all transfer arms reach the floor (2.5–3.4 vs about 6 for random).

**Conclusion.** Mechanistic roles provide testable transfer hypotheses. When the role feature is discrete and correctly identified, transfer follows it rather than global similarity. Role assignments by chemists and LLMs are often wrong outside textbook couplings, however. A harness should therefore propose roles (an LLM can) and accept them only when completed campaigns confirm them.

## 5. ChemHarness

### 5.1 Principles

| # | Principle | Evidence |
|---|---|---|
| P1 | Values come from experiments, not from the model | Asking the LLM for per-condition scores needs 17.5–20.5 experiments to reach 95% of the best yield in Suzuki campaigns — worse than random (15.3) |
| P2 | Memory admits measurements only | Prop. 1; self-verified admission stores 83% known and about 17% wrong items (§7.3) |
| P3 | Key memory by experimental design | Design-structured decoding +5.6 to +19.4 points; text-similarity or nearest-precedent keys give 0.216 |
| P4 | Route transfer per factor | Suzuki: unrouted 10.5 → routed 3.5 experiments; the same DFT similarity goes 10.2 → 4.0 when routed (Prop. 3) |
| P5 | Never worse than the base model; every decision has provenance | Hedge/EXP3 regret bounds (Prop. 2). When rule and LLM agree (84% of questions), accuracy is 0.648; when they disagree, the rule gets 0.596 versus 0.294 for the LLM |
| P6 | Gate model-supplied structure on data | LLM value-similarity helps only where it correlates with data (r = 0.70: −4.0 to −4.5 experiments); elsewhere it is uncorrelated or inverted |

### 5.2 Layers

The harness is a pipeline of layers (`docs/ARCHITECTURE.md`); Fig. 2 (`paper/fig_architecture.pdf`) shows the flow.

- **L1 Design compiler.** Identity resolution maps names and SMILES to InChIKey blocks, parses temperature, time, wavelength and pressure, and marks absences. The resulting design graph uses Hamming distance over factors and defines the design centre.
- **L2 Experimental memory.** An append-only ledger refuses non-measurements. Within a campaign it stores main effects. Across campaigns it performs factor-routed transfer, with per-factor source weights supplied by a structure oracle. Six oracles share one interface: uniform, flat-attribute, attribute routing (chemist- or LLM-declared), elicited pairwise relevance, data-learned routing, and the structure gate.
- **L3 Decision.** For static questions, design-structured decoding (DSD): main-effect transfer from the best measured level (with a 5-point margin) or the design centre, falling back to the LLM. For campaigns, sequential acquisition: the prior plus an online ridge correction, shared by every compared method.
- **L4 Gates.** Hedge [@freund1997hedge] / EXP3 [@auer2002exp3] over the correction strength, and agreement-based selective prediction [@geifman2017selective].
- **L5 Verification.** Exact spectral constraints — formula, symmetry-based bounds on the number of distinct carbon environments, and ¹H integration packing — inside a propose–verify–refine–rank loop.
- **Audit.** Every decision is attributed to design, data, structure or the LLM.

## 6. Experiments

### 6.1 Static: RxnOptBench precedent subsets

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

### 6.2 Sequential: high-throughput campaigns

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
| single-task GP-BO with DFT descriptors [@shields2021edbo] | 13.3 |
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

### 6.3 Competing memories on our tasks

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

### 6.4 ChemAgent's benchmark: a reasoning-bound control

SciBench-chem has 229 items (paper version; the 223-item release is also scored). We use GLM-4.7 with thinking off and 3 runs, and report paired item-level CIs against direct CoT. Full report: `runs/results/scibench_harness/REPORT.md`.

The harness applies our principle here as follows: the LLM writes a typed solution structure (quantities with units, equations, sign convention) after a short derivation; CODATA constants [@mohr2025codata], IUPAC atomic weights [@prohaska2022atomic], unit conversion with pint [@grecco2026pint] and sandboxed arithmetic with SciPy [@virtanen2020scipy] supply the values; exact checks verify dimensions, sign convention and order of magnitude.

| Method | GLM-4.7 (229, 3 runs) | GPT-6-Luna (229, 1 run) | Calls / item |
|---|---|---|---|
| direct CoT [@wei2022cot] | 75.0 | 77.3 | 1 |
| program-of-thought [@chen2023pot] | 70.0 (−4.9 [−8.9, −1.2]) | 77.3 (+0.0) | 1 |
| self-consistency @2 | — | 78.2 (+0.9 [−2.2, +3.9]) | 2 |
| self-consistency @3 [@wang2023selfconsistency] | 76.4 (+1.5 [−2.0, +5.0]) | 79.5 (+2.2 [−0.4, +5.2]) | 3 |
| dual-stream memory (ICLR'27 re-implementation) | 76.4 vs 76.6 direct (174 items) | 79.9 (+2.6 [−0.4, +6.1]) | 2 |
| ChemAgent-style memory (ICLR'25 re-implementation) | — | 79.5 (+2.2 [−0.9, +5.2]) | 3 |
| harness: structure + checks + repair | 69.7 (−5.2 [−9.5, −1.0]) | 76.9 (−0.4 [−4.4, +3.5]) | 1.1 |
| harness + CoT cross-check + fallback | 76.6 (+1.6 [−1.5, +4.7]) | 79.5 (+2.2 [−0.9, +5.2]) | 1.2 |

Paired item-level CIs are against direct CoT.

**The LLM is indispensable here.** Removing its structure leaves 1.7%, and deriving before writing the structure is worth +6.5 points.

**Trusted values add nothing.** Constants taken from the model instead of CODATA [@mohr2025codata] give 69.4 vs 69.7. The errors are wrong physics (36 per run) and recalled table data (12 per run), which no exact check can repair.

On both vendors every method, including both competitors' memories, lands within the confidence interval of direct CoT and within compute of self-consistency. Our harness reaches the accuracy of ChemAgent-style memory and SC@3 at 1.2 instead of 3 calls per item, but this is an efficiency gain, not an accuracy gain. This is what Prop. 1 predicts for a reasoning-bound benchmark: there is little outcome information to store, so the self-improving memories that ChemAgent and the concurrent submission evaluate here mostly amortise compute. We therefore treat this benchmark as a boundary result.

### 6.5 Structure elucidation

On MolQuest [@han2026molquest] (70 real-data items, DeepSeek-V4.1-Flash), exact verification is sound on 95.7% of real gold structures. Of wrong answers, 62% violate an exact constraint (100% for GLM-4.5-Air). An LLM asked to check the same constraints rejects the true structure 44% of the time.

Filtering 8 samples with the verifier lifts accuracy from 24.3% to 38.6%. LLM self-ranking of the same 8 samples also reaches 38.6%, and a formula check alone captures the gain. The bottleneck is proposal recall: the right structure appears among 8 samples only 51% of the time. We therefore use the verifier as a sound admission and diagnosis tool rather than claim it as a gain.

## 7. What the LLM contributes

### 7.1 Reasoning-bound: indispensable

On SciBench-chem, removing the LLM's structure leaves 1.7%. Letting it derive before writing the structure is worth +6.5 points. Trusted constants and units add nothing (69.4 vs 69.7), because its errors are wrong physics, not wrong numbers (§6.4).

### 7.2 Information-bound: structure that rules and data already supply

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

### 7.3 Negative results that shaped the design

1. **Cross-paper residual memory.** Δacc between −1.3 and +1.4 points across 48 configurations, and every CI includes 0.
2. **Alternative elicitation.**
   - Pairwise HodgeRank [@jiang2011hodgerank] / Bradley–Terry [@bradley1952rank]: no gain at 7–10× the tokens.
   - Reference-anchored contrasts: −10.1 points.
   - Reasoning mode: no gain.
3. **Exact-verifier filtering in structure elucidation.** It lifts 24.3% to 38.6%, but LLM self-ranking gives the same, and recall bounds both.

## 8. Limitations

- The design centre is a property of how screening tables are published. The static gains that count as method are the main-effect transfer part.
- The HTE evidence covers 12–15 campaigns per table.
- The frontier model was reached through a third-party relay; GPT release dates are not verified, so GPT models are left off the date axis.
- RxnOptBench's licence allows releasing code only.

## Appendix pointers

- Theory: Props. 1–4 in `research/THEORY.md`.
- Architecture: `docs/ARCHITECTURE.md`.
- Brainstorm and experiment reports: `runs/results/*/REPORT.md`.

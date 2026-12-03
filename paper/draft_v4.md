# Does Reaction-Condition Knowledge Transfer Along Mechanistic Roles or Along Similarity? A Measurement-Grounded Memory for Chemistry Agents

*Draft v4 — 2026-12-02. Code: `chemharness/`; results: `runs/results/`.*

## Abstract

Chemists reuse a ligand screen on a new substrate not because the two reactions look alike but because the ligand acts on the same elementary step, whereas agent memories retrieve past experience by reaction or text similarity. We ask whether the transferability of a reaction-condition factor is determined by its mechanistic role rather than by overall reaction or text similarity, using five public high-throughput datasets, two of them analysed under pre-registration. Only on the Suzuki coupling does a role clearly beat similarity, where ligand effects follow the leaving group and role routing reaches 95% of the best yield in 2.9 experiments versus 9.2 for fingerprint similarity; roles tie with similarity on Buchwald–Hartwig, and textbook and LLM-proposed roles fail on amide coupling and on both pre-registered tables. Because role hypotheses are often wrong and a model's self-verified solutions carry no outcome information, we build ChemHarness on measurements: memory stores outcomes keyed by design factor, and proposed roles are used only when completed campaigns confirm them. On reaction-condition selection it beats ChemAgent-style and dual-stream solution memories by 9–13 points on two of three backbones and ties with them on the third, with most of its gain coming from a model-free design rule that the LLM improves by 2.5–5.9 points.

## 1. Introduction

**The question.** A chemist does not reuse a ligand screen because two reactions *look* alike, but because the ligand acts on the same step — oxidative addition, say — for the same kind of substrate. If condition knowledge transfers along mechanistic roles, then every agent memory we know is keyed the wrong way: they retrieve past experience by reaction or text similarity [@ouyang2026reasoningbank; @zhang2026ace; @wang2025awm; @wei2025evomemory; @tang2025chemagent]. We test this directly.

> *Is the transferability of a reaction-condition factor determined by its mechanistic role — the elementary step it acts on, and hence the substrate feature it depends on — rather than by overall reaction or text similarity?*

**Why it matters for agents.** Recent chemistry agents improve themselves by writing their own solutions to memory:
- ChemAgent [@tang2025chemagent] stores self-judged solutions;
- a concurrent ICLR 2027 submission [@anonymous2026chemharness], unrelated work that shares our system's name by coincidence and which we call *dual-stream memory*, stores solutions on which a natural-language stream and a program stream agree.

Both are evaluated on SciBench-chem [@wang2024scibench], a set of textbook calculations, and both assume that correctness can be verified by the model [@cobbe2021verifiers; @lightman2024verify; @chen2023codet].

For choosing conditions for a new reaction, the relevant knowledge is the outcome of experiments, which no model can verify. A memory built from the model's own samples carries no information about such outcomes (Prop. 1, Appendix A). Memory must therefore store measurements — and then the question above decides how those measurements should be indexed.

**Contributions.**
1. *A test of mechanistic-role transfer* (§3): a transfer-kernel analysis and a sequential test on five public HTE tables, with textbook and LLM role annotations and two pre-registered tables. Role beats similarity on the Suzuki coupling only; it ties on Buchwald–Hartwig and fails on amide coupling and both pre-registered tables, where the textbook roles miss the feature the data favour. Roles are hypotheses to gate, not facts.
2. *Why memory must store measurements* (§4). Eleven distinct LLMs from three vendors give nearly flat accuracy (0.37–0.47) and shared failures on condition selection; their successes come mostly from recovering the design centre of the authors' screening table.
3. *ChemHarness* (§5): memory admits measurements only and is keyed by design factors; transfer is routed per factor; LLM-proposed roles pass a leave-one-campaign-out gate; every decision carries a no-harm gate and a provenance record.
4. *Results* (§6).
   - Static condition selection: +5.6 to +19.4 points over precedents in the prompt on four LLMs (+2.5 / +5.3 on a frontier model); most of this is a model-free design rule, which the LLM improves by 2.5–5.9 points on single-varying questions.
   - DSD beats ChemAgent-style, dual-stream and gold-verified solution memories by 9–13 points on GLM-4.5-Air and GPT-6-Luna and ties with them on GLM-4.7, where re-using past reasoning helps but admission quality still does not matter.
   - On SciBench-chem with GPT-6-Luna, executing the model's structure as a second view beats every ChemAgent variant and self-consistency by 2.6–4.4 points (CIs exclude 0) with fewer calls; the margin over dual-stream memory, on GPT-6-Sol and on a frontier model is smaller or absent.
5. *What the LLM contributes* (§7): a reasoner on reasoning-bound tasks and a proposer of testable structural hypotheses on information-bound ones.

## 2. Related work

- **Self-improving agents and memory.** ReasoningBank [@ouyang2026reasoningbank], ACE [@zhang2026ace], AWM [@wang2025awm], Evo-Memory [@wei2025evomemory]; in chemistry, ChemAgent [@tang2025chemagent], the ICLR'27 dual-stream submission [@anonymous2026chemharness], InternAgent-1.5 [@feng2026internagent], MolMem [@wang2026molmem], CASCADE [@huang2025cascade]. MemEvolve [@zhang2026memevolve] evolves memory architectures and Dynamic Cheatsheet [@suzgun2026cheatsheet] curates strategies without labels. A minimal similarity-keyed memory often matches both [@liu2026trenchcoat], which makes it the baseline a factor- and role-indexed memory must beat. MEMIG [@jang2026memig] stores oracle-measured effects under domain identifiers; we index by design factor and test role routing against data.
- **Reaction-condition prediction and optimisation.** RxnOptBench [@ge2026rxnoptbench], EDBO [@shields2021edbo], multi-task and transfer BO [@swersky2013multitask; @feurer2018rgpe; @taylor2023mtbo], LLM-as-optimiser [@liu2024llambo], Iron Mind [@macknight2025ironmind]. GOLLuM [@rankovic2026gollum] optimises within a campaign with LLM embeddings, ChemBOMAS [@han2025chembomas] uses LLM knowledge to partition the space and seed BO, and SciSelect-Gym [@tang2026sciselect] reuses completed campaigns to choose BO configurations. We instead transfer measured condition effects across campaigns, routed per factor.
- **Design of experiments.** One-factor-at-a-time designs and main-effects models [@czitrom1999ofat; @montgomery2020design].
- **Verified test-time search.** Math and code verifiers [@cobbe2021verifiers; @lightman2024verify; @chen2023codet]; NMR elucidation agents [@morales2026nmr].

We differ in *what* memory stores (measurements only), *how* it is keyed (experimental design, routed per factor), and in treating the LLM as a source of structure that is itself tested against data.

## 3. Does condition knowledge transfer along mechanistic roles?

**Hypothesis.** For a condition factor f (ligand, base, solvent, additive, activator), the agreement between two substrates' effect profiles of f is predicted by whether they share the substrate feature tied to f's mechanistic role, and not by their overall structural or text similarity.

**Data.** Five public HTE tables in which several substrates are screened on one condition grid:
- Suzuki–Miyaura [@perera2018platform; @shields2021edbo]: 12 substrate pairs × 308 conditions;
- Buchwald–Hartwig [@ahneman2018predicting]: 15 aryl halides × 264;
- amide coupling [@wang2024bandit]: 10 anilines × 96;
- deoxyfluorination [@nielsen2018deoxyfluorination]: 37 alcohols × 20;
- imidazole C–H arylation [@wang2024bandit]: 64 substrate pairs × 24 ligands.

**Role annotations.** A *textbook role* assigns each factor the elementary step it mainly acts on and the substrate feature that step depends on (ligand → oxidative addition → leaving group). These annotations were written by the authors' LLM assistant from textbook mechanisms, not by a bench chemist. For the first three tables they were written after those tables had been analysed (post hoc). For the last two, the role predictions and the analysis code were hashed (sha256) and time-stamped before any outcome statistic was computed; this pre-registration is internal, not an external registry. *LLM roles* were elicited (majority of 3 samples) from the reaction class, factor names, substrates and a list of candidate attributes, never outcomes: from GPT-6.2-Sol and GPT-6-Luna before the pre-registered analysis, and from GLM-4.7 after it.

**Transfer kernel.** For every factor and pair of campaigns, the outcome is the Pearson agreement of the factor's main-effect profiles. We regress it on (a) sharing the role feature, (b) Tanimoto similarity of Morgan fingerprints [@rogers2010ecfp; @landrum2026rdkit] of the varying substrates and (c) text similarity of their descriptions, with a campaign bootstrap [@efron1979bootstrap] and a role-label permutation test (Fig. 1). Of the nine role-feature tests, three survive a Holm correction: the Suzuki ligand, the Buchwald–Hartwig ligand and the deoxyfluorination base (whose bootstrap CI nevertheless reaches 0).
- **Suzuki.** The 12 campaigns cross four electrophiles (leaving groups) with three boron reagents, so the ligand's role feature is simply the electrophile a campaign uses. Ligand agreement rises with a shared leaving group: +0.68 [0.18, 1.19], permutation p = 0.001, with no positive partial association for Tanimoto similarity. For the base, the marginal same-nucleophile effect (+0.73 [0.20, 1.16]) shrinks to +0.38 [−0.47, 1.12] once similarities are controlled, because text similarity encodes the boron species (correlation 0.69); base transfer cannot be attributed to the role.
- **Buchwald–Hartwig.** Ligand follows the halogen (+0.21 [−0.01, 0.46], p = 0.005). The base, whose role feature (the amine) is constant in the table, transfers across all substrates (r = 0.74).
- **Amide coupling.** No similarity predicts single-factor transfer; interactions carry 28–39% of the variance.
- **Pre-registered tables.** The textbook roles fail: 0 of 5 hypotheses pass on C–H arylation and one sub-test on deoxyfluorination. On C–H arylation the ligand transfers along the aryl bromide (oxidative addition, +0.19 [0.13, 0.25]), not along the pre-registered imidazole; GPT-6.2-Sol had pre-registered the aryl-bromide class.

**Who assigns roles correctly?** We count annotated features whose attribute shows a significant marginal agreement gap (attribute permutation, p < 0.05; a test added after the pre-registration). On the nine post-hoc features, textbook roles are supported for 7, GPT-6.2-Sol for 6, GPT-6-Luna for 6 and GLM-4.7 for 6; the LLMs largely restate the textbook roles. On the three pre-registered features the counts are 3, 2, 1 and 1, but no annotator names the attribute with the largest gap. All fail on the Buchwald–Hartwig additive, which follows the halogen rather than the heteroarene.

**Consequence for optimisation.** One sequential planner, varying only the routing of source campaigns (Table 1):

Table: Experiments to reach 95% of the campaign maximum, leave-one-campaign-out (budget 20; 8 for the pre-registered tables marked *; lower is better; bold: significantly fewer than Tanimoto routing). Only the routing of source campaigns differs: none (uniform), flat attributes, data-learned, textbook roles, roles proposed by GPT-6.2-Sol / GPT-6-Luna / GLM-4.7, or substrate similarity.

| Table | Random | Uniform | Flat | Data | Textbook | LLM (Sol / Luna / GLM) | Tanimoto | DFT | Text |
|---|---|---|---|---|---|---|---|---|---|
| Suzuki | 15.2 | 10.1 | 8.2 | 3.4 | **2.9** | **2.9 / 2.9 / 2.9** | 9.2 | 10.8 | 9.3 |
| Buchwald–Hartwig | 16.2 | 7.0 | 5.1 | 7.3 | 4.9 | 4.9 / 4.9 / 4.9 | 4.9 | 4.5 | 5.3 |
| Amide coupling | 16.7 | 9.4 | 11.1 | 8.4 | 10.2 | 9.4 / 9.4 / 9.4 | 8.1 | — | 10.8 |
| Deoxyfluorination* | 6.1 | 2.7 | 2.6 | 2.8 | 2.5 | 2.8 / 2.8 / 2.6 | 2.8 | — | 2.7 |
| C–H arylation* | 5.8 | 3.3 | 3.3 | 3.1 | 3.0 | 3.3 / 3.4 / 3.4 | 3.1 | — | 3.3 |

On Suzuki, role routing beats Tanimoto by −6.25 [−10.0, −2.9] experiments and text by −6.4 [−10.3, −2.8], but not data-learned routing (−0.50 [−1.6, +0.4]); DFT similarity routed per factor also reaches 4.0 (Appendix C). The win is over *global* similarity, not over per-factor routing as such. On Buchwald–Hartwig it ties with Tanimoto (0.0 [−1.8, +1.5]) and beats uniform transfer (−2.1 [−4.3, −0.4]). On amide coupling and the two pre-registered tables no routing differs from uniform or from Tanimoto (all CIs include 0); the small tables are at the floor.

**Conclusion.** Transfer follows a mechanistic role rather than global similarity when the role feature is discrete and correctly identified — in our data, the Suzuki ligand. Elsewhere roles tie with similarity or fail, and textbook as well as LLM role assignments are often wrong. Roles are therefore hypotheses: a harness may let an LLM propose them but should use them only when completed campaigns confirm them.

## 4. Why memory must store measurements: the information bottleneck

### 4.1 Accuracy does not move with model generation

RxnOptBench v0.2.6 [@ge2026rxnoptbench]: 1,587 multiple-choice questions (after removing biocatalysis tables) from 235 source papers published 2025-01 to 2026-03; choose the highest-yield condition set. On a fixed subset of 503 questions (455 answered by every model; Fig. 2):
- seven models whose identity we verified: GLM-4.5-Air 0.374, GLM-4.5 0.409 [@glm2025glm45], GLM-4.7 0.400, DeepSeek-V4-Pro 0.400 [@deepseek2026v4], GLM-5.3 (thinking) 0.398, GLM-5.3-Flash (thinking) 0.429 [@zhipu2026glmdocs], DeepSeek-V4.1-Flash 0.411 [@deepseek2026apidocs]; random 0.303. They span 5.5 points over 15 months of releases; with per-model 95% CIs of about ±4.5 points, generation effects smaller than about 5 points would go undetected.
- four GPT models reached through a third-party OpenAI-compatible relay, whose served identity we cannot verify [@openai2026gptrelay]: GPT-5.6-Luna 0.437, GPT-6-Luna 0.431, GPT-6.1-Sol 0.470, GPT-6.2-Sol 0.442; the newest is not the best.
- Across all eleven, 22.6% of questions are wrong for every model (0.3% expected under independence), and two models that are both wrong choose the same wrong option 63% of the time (chance 41%).

*Model identity.* Several GLM names on our provider (4.6, 5, 5.1, 5.2, 5-Turbo) return byte-identical text to GLM-4.5, so we report only models verified to be distinct.

### 4.2 What the models get right: reading the table

Screening tables in methodology papers are one-factor-at-a-time designs around the authors' optimised conditions [@czitrom1999ofat]. The *design centre* — the candidate sharing the most factor levels with the others — is then the unique standard condition (Prop. 4). On the 549 all-varying questions:
- a model-free design-centre rule scores 0.337 with random tie-breaks (0.357 if ties go to the first option, which exploits option order) versus 0.362 for the best LLM (random 0.177);
- LLM accuracy is 0.50–0.59 when the model picks the centre and 0.15–0.27 otherwise;
- across four LLMs, the accuracy ranking equals the centre-recovery ranking (Fig. 2c).

Presentation order is the largest shared non-chemical error [@zheng2024robust; @pezeshkpour2023order]: shuffling options changes DeepSeek-V4.1-Flash's choice on 37% of questions.

## 5. ChemHarness

### 5.1 Principles

Six principles follow from §3–4 (Table 2).

Table: Design principles of ChemHarness and the evidence behind each.

| # | Principle | Evidence |
|---|---|---|
| P1 | Values come from experiments, not from the model | LLM per-condition scores need 17.5–20.5 Suzuki experiments to reach 95%; random needs 15.3 |
| P2 | Memory admits measurements only | Prop. 1; self-judged admitted solutions are wrong about half the time (§6.3) |
| P3 | Key memory by experimental design | DSD +5.6 to +19.4 points over precedents in the prompt; text-similarity keys give 0.216 |
| P4 | Route transfer per factor | Suzuki: 10.1 → 2.9 experiments (Table 1); see Prop. 3 |
| P5 | Never worse than the base model; provenance for every decision | Hedge/EXP3 bound (Prop. 2); on disagreement the rule gets 0.596, the LLM 0.294 |
| P6 | Gate model-supplied structure on data | Roles fail on 3 of 5 tables (§3); LLM similarity helps only where it correlates with data (r = 0.70) |

### 5.2 Layers

The harness is a pipeline of layers (Fig. 3).
- **L1 Design compiler.** Identity resolution (names and SMILES to InChIKey blocks, parsed physical conditions, explicit absences) yields a design graph with Hamming distance over factors and its design centre.
- **L2 Experimental memory.** An append-only ledger refuses non-measurements. Within a campaign it stores main effects; across campaigns it performs factor-routed transfer with per-factor source weights from a structure oracle (uniform, flat attributes, textbook or LLM-declared roles, elicited relevance, data-learned routing, or the structure gate).
- **L3 Decision.** For static questions, design-structured decoding (DSD): main-effect transfer from the best measured level (with a 5-point margin) or the design centre, falling back to the LLM. For campaigns, sequential acquisition: the routed prior, in the transfer form (main effects, whole conditions or a hybrid) chosen by a leave-one-source-out gate, plus an online ridge correction.
- **L4 Gates and audit.** Hedge [@freund1997hedge] / EXP3 [@auer2002exp3] over the correction strength, agreement-based selective prediction [@geifman2017selective], and a record attributing every decision to design, data, structure or the LLM. An exact-verification layer for structure elucidation is described in Appendix B.

## 6. Experiments

### 6.1 Static: RxnOptBench precedent subsets

There are 850 single-varying and 310 all-varying questions; each shows 2–5 measured same-table rows. Every arm makes one LLM call per question. CIs are paired and paper-clustered (95%). Table 3 and Fig. 4 give the results.

Table: RxnOptBench precedent subsets: accuracy on single-varying / all-varying questions (random 0.366 / 0.172; GPT rows use the 831 / 303 questions with parsed outputs), and DSD's gain over precedents in the prompt and over the model-free rule (points, paired paper-clustered 95% CIs). The model-free rule applies the level rule or the design centre with random tie-breaks and guesses uniformly where the rule is undefined (expected accuracy).

| Backbone | No precedents | In prompt | Model-free rule | **DSD** | DSD − in prompt | DSD − model-free rule |
|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | 0.455 / 0.403 | 0.592 / 0.371 | 0.604 / 0.387 | **0.649 / 0.426** | +5.8 [3.2, 8.2] / +5.5 [0.3, 10.4] | +4.5 [2.4, 6.9] / +3.8 [−0.2, 8.0] |
| GLM-4.7 | 0.434 / 0.323 | 0.573 / 0.316 | 0.604 / 0.387 | **0.629 / 0.397** | +5.6 [2.8, 8.6] / +8.1 [1.8, 14.5] | +2.5 [0.6, 4.7] / +0.9 [−3.7, 5.6] |
| GLM-4.5-Air | 0.446 / 0.310 | 0.439 / 0.248 | 0.604 / 0.387 | **0.633 / 0.394** | +19.4 [14.6, 24.6] / +14.5 [8.1, 21.3] | +2.9 [1.0, 4.7] / +0.6 [−3.7, 4.9] |
| GPT-6-Luna | 0.480 / 0.396 | 0.538 / 0.307 | 0.604 / 0.386 | **0.647 / 0.413** | +11.0 [7.2, 14.6] / +10.6 [4.5, 16.7] | +4.4 [2.7, 6.1] / +2.6 [−2.5, 7.7] |
| GPT-6.2-Sol (frontier) | 0.521 / 0.403 | 0.643 / 0.386 | 0.609 / 0.384 | **0.668 / 0.439** | +2.5 [−0.2, 5.2] / +5.3 [0.0, 10.1] | +5.9 [3.8, 8.1] / +5.5 [0.8, 10.3] |

**Observations.**
- Most of DSD's gain over the prompt setting is the model-free rule's (0.604 / 0.387). The LLM's prior, which breaks the rule's ties and answers where it is undefined, adds 2.5–5.9 points on single-varying questions (significant on every backbone) and 0.6–5.5 on all-varying ones (significant only for GPT-6.2-Sol); its contribution grows with backbone strength.
- Precedents in the prompt help only the stronger models and *hurt* GLM-4.5-Air, which anchors on the option nearest the best precedent (a 0.216-accuracy heuristic). On the frontier model DSD's margin over the prompt shrinks to +2.5 points (n.s.); it never falls below the prompt setting.

**Leakage control.** 112 questions contain a precedent row identical to a candidate. Excluding them leaves every gain unchanged: Flash +4.7 / +7.3, GLM-4.5-Air +19.6 / +16.1. **Ablations.** Raw strings instead of identity resolution lower the centre rule (first-option tie-breaks) from 0.357 to 0.337; an additive residual correction on precedents is neutral.

### 6.2 Sequential: high-throughput campaigns

Table 1 (§3) compares routings under one planner. ChemHarness's sequential configuration lets an LLM propose roles, accepts a routing per factor only if it predicts held-out completed campaigns at least as well as flat attributes (the structure gate), and chooses the transfer form with the transfer-form gate. Table 1's LLM-role column is this configuration without the structure gate.

**Transfer form.** On amide coupling the transferable information sits in activator × base interactions, which a main-effects prior cannot carry: whole-condition transfer needs 9.4 experiments versus 14.4 for main effects alone (−5.0 [−11.7, +0.9], not significant), and the gate selects it. A flat-attribute prior with hybrid transfer, using no LLM and no roles, improves on naive transfer on all three large tables (Appendix C).

**Few sources and unseen attribute values (P6).** With 3–4 source campaigns, LLM-declared structure beats data-learned routing by 1.0–1.7 experiments, but a flat-attribute prior without an LLM recovers 0.9–1.1 of that; only DeepSeek-V4-Pro is significantly better, and its routing equals the textbook routing. For unseen attribute values, LLM value-similarity helps in one of four holdouts (unseen boron reagents, −4.0 to −4.5 experiments), exactly where it correlates with the data (r = 0.70 vs −0.27 to +0.27 elsewhere). The structure gate acts as a safety device rather than a source of gain: it rejects the wrong activator routing on amide coupling for 10/10 targets, returns a wrong GLM-4.7 routing on Suzuki to the flat-attribute level (8.3 vs 10.0), and costs about one experiment when the proposed routing is already right (6.25 → 7.33).

### 6.3 Measurements in the prompt versus solution memories

We compare DSD, a rule over the measured rows each question shows, with memories of the model's own past solutions as in ChemAgent and the dual-stream submission; a cross-question memory of *measurements* does not help here because papers rarely share conditions (Appendix B). Papers are streamed in publication order; solution memory is written after each question and retrieved by TF-IDF top-3 (re-implementations: Appendix E). Table 4 gives GLM-4.5-Air on the 850 single / 310 all-varying precedent questions.

Table: Solution memories versus DSD on the precedent stream (GLM-4.5-Air): accuracy on single- and all-varying questions and LLM calls per question.

| Arm | Single | All | Calls / q |
|---|---|---|---|
| precedents in prompt | 0.434 | 0.255 | 1 |
| self-consistency @3 | 0.444 | 0.252 | 3 |
| one CoT stream, no memory | 0.516 | 0.274 | 1 |
| ChemAgent-style memory (self-judged admission) | 0.514 | 0.271 | 2 |
| same pipeline, admit everything | 0.514 | 0.261 | 2 |
| dual-stream agreement memory (symmetric) | 0.509 | 0.242 | 3 |
| dual-stream memory, asymmetric (as in the original) | 0.532 | 0.303 | 2 |
| oracle solution memory (admits only correct answers) | 0.532 | 0.316 | 1.5 |
| **DSD (ours)** | **0.633** | **0.394** | 2 |

**DSD versus memory.** Pooled over both subsets, DSD beats ChemAgent-style memory by +12.0 [+7.1, +17.0] points, the asymmetric dual-stream memory by +9.8 [+5.2, +14.3] and oracle memory by +9.5 [+4.9, +14.0], using half to a third of their tokens.

**Where the memory gains come from.** On GLM-4.5-Air the memory arms gain 5–6 points over the prompt baseline, but not from what they store: self-judged admission equals admitting everything (+0.3 [−1.7, +2.3]) although more than half of the admitted solutions are wrong; one CoT call without memory reproduces the gain (ChemAgent − CoT: −0.3 [−4.2, +3.7]); gold-verified admission adds only +2.8 [+0.3, +5.2]; and the learning curve is flat while the memory triples in size.

**Second vendor, full stream.** On GPT-6-Luna over all 1,160 questions, DSD reaches 0.584; the five solution memories reach 0.471–0.493, one CoT call 0.510 and precedents in the prompt 0.482. DSD leads every memory by 9.1–11.3 points (asymmetric dual-stream: +9.7 [+6.0, +13.6]), with CIs excluding 0 on both subsets. The memories raise utility by 2.4–3.7 points (higher-yield wrong options) but not accuracy.

**Stronger GLM backbone, full stream.** On GLM-4.7 the picture changes. Solution memory beats one CoT call (ChemAgent − CoT: +5.0 [+1.5, +8.5]), DSD's accuracy lead over the five memories shrinks to 0.8–3.3 points with every CI including 0, and the memories have higher utility (+2.4 to +2.7). Admission still does not matter (ChemAgent − admit everything: +0.7 [−1.0, +2.4]; oracle − ChemAgent: +0.7 [−1.7, +3.2]): the gain comes from re-using the model's reasoning, as Prop. 1 predicts, not from verified content. DSD still beats precedents in the prompt (+6.3 [+3.4, +9.2]) and CoT (+6.5 [+3.3, +9.7]).

### 6.4 ChemAgent's benchmark: verified structure as a second view

SciBench-chem [@wang2024scibench] has 229 test items (Table 5); all design choices were frozen on 43 disjoint development items, and every LLM call counts, cache hits included.

**H3.** The LLM writes a typed, unit-annotated solution structure, executed in a sandbox with CODATA constants [@mohr2025codata], IUPAC atomic weights [@prohaska2022atomic], pint units [@grecco2026pint] and SciPy operators [@virtanen2020scipy], with exact checks of dimensions, a pV-work sign convention and magnitude. A direct CoT [@wei2022cot] answer is the second view: if the two agree within 5% the value is returned (2 calls); otherwise a second structure and a second CoT sample are drawn and a majority vote decides.

Table: SciBench-chem accuracy (%) on the 229-item version and LLM calls per item; mean of 3 runs on GPT-6-Luna (dual-stream: 2) and 2 runs on GPT-6-Sol.

| Method | GPT-6-Luna | GPT-6-Sol | Calls / item |
|---|---|---|---|
| direct CoT | 77.4 | 80.8 | 1 |
| self-consistency @3 | 79.0 | 80.3 | 3 |
| dual-stream memory | 79.9 | — | 2 |
| ChemAgent-style memory | 77.9 | 80.3 | 3 |
| ChemAgent, dev-seeded library | 77.3 | — | 3 |
| **H3 (ours)** | **81.7** | **82.8** | **2.3 / 2.2** |

**Paired item-level CIs** (run-averaged per-item correctness). On GPT-6-Luna, H3 beats direct CoT by +4.2 [+1.5, +7.1], SC@3 by +2.6 [+0.3, +5.2], ChemAgent-style memory by +3.8 [+0.9, +7.0] and the dev-seeded ChemAgent by +4.4 [+1.9, +7.0], and it is ahead in all 9 run pairs against each; against dual-stream memory, which uses 2 calls, the gain is +1.7 [−1.3, +4.7] (6/6 run pairs positive). On GPT-6-Sol it beats SC@3 by +2.4 [+0.2, +4.8], ChemAgent by +2.4 [−0.4, +5.5] and direct by +2.0 [+0.0, +4.1]. On a one-in-four subset of frontier GPT-6.2-Sol there is no gain (83.9 vs 83.9, n = 56). H3 thus has the highest accuracy of all arms with fewer calls than every 3-call arm, but the margin is modest. The gain comes from a second view that executes the model's own structure, with escalation on disagreement (sign errors fall from 5 to 1 per run), not from memory (a dev-verified equation-template memory adds nothing; ChemAgent's memory adds +0.4 over direct) and not from trusted values (values taken from the model give the same 78.3).

**Why the margin cannot grow much.** About 12% of items are answered wrongly by both views in the same way: textbook conventions and gold-label noise. No method that only re-uses the model's own knowledge can fix these (Prop. 1).

## 7. What the LLM contributes

### 7.1 Reasoning-bound: indispensable

On SciBench-chem, removing the LLM's structure leaves 1.7% accuracy and letting it derive first adds +6.5 points; trusted values add nothing, because its errors are wrong physics, not wrong numbers (§6.4).

### 7.2 Information-bound: hypotheses that must be tested

On condition selection the LLM's most useful output is structure, not values. Its role proposals match the data where textbook mechanisms apply (Suzuki, Table 1), and GPT-6.2-Sol found the aryl-bromide role that the textbook annotation missed on C–H arylation; elsewhere its roles are wrong as often as the textbook's (§3). Its value prior adds 2.5–5.9 points to the model-free rule on single-varying questions, more on stronger backbones (Table 3). Its other structural outputs (similarity, identity merges, interactions, cold-start factors) rarely help (Appendix D); the structure gate keeps the harness within about one experiment of the better of LLM and data structure.

## 8. Limitations

The textbook roles were written by an LLM assistant, not a bench chemist, and for three tables after those tables had been analysed; the pre-registration of the other two is internal (time-stamped hashes), not an external registry. The positive role result rests on one 12-campaign table (Suzuki). Static gains come mostly from the design centre of published tables; DSD only ties solution memories on GLM-4.7; GPT model identities are unverified (third-party relay).

## AI Use Statement

The LLMs studied in this paper (GLM, DeepSeek and GPT models) are the experimental subjects and were called through provider APIs as described in §3, §4 and §6. In addition, Claude models (Anthropic) were used as coding and research assistants under the authors' direction: they wrote and ran experiment code, wrote the textbook role annotations of §3, drafted and edited text, and checked bibliography entries against primary records. The authors are responsible for all content.

## Impact Statement

This work studies how chemistry agents should store and transfer experimental knowledge. All experiments use public high-throughput datasets of common synthetic reactions (cross-couplings, amide couplings, deoxyfluorination, C–H arylation) and a public textbook benchmark; no new hazardous capability is introduced. Because the harness admits only measurements and records the provenance of every decision, it makes an agent's recommendations easier to audit. As with any reaction-optimisation tool, the methods could be applied to undesirable targets; we release code only, under the data licences of the benchmarks used.

## Appendix

## Propositions

Notation: a question $X$, its unknown outcome $Y$ (the best condition or a yield), and the model's sampling randomness $\xi$, independent of every $Y$. Every model output is a function of $(X, \xi)$.

**Proposition 1 (self-verified memory carries no outcome information).** A memory $M_t$ admits past questions $X_1, \ldots, X_t$ with model outputs $S_i = f(X_i, \xi_i)$ whenever an admission signal $G_i = g(S_i)$ fires (self-judgement, or agreement of two streams). Then for any new question $X'$, $I(Y'; M_t \mid X', X_1, \ldots, X_t) = 0$, so no predictor that reads $M_t$ has lower Bayes risk for $Y'$ than the best predictor that reads $(X', X_1, \ldots, X_t)$. *Proof.* $M_t$ is a deterministic function of $(X_{1:t}, \xi_{1:t})$, and $\xi$ is independent of all outcomes given the questions; by the data-processing inequality $M_t$ is conditionally independent of $(Y_{1:t}, Y')$. $\square$ The proposition concerns information, not computation: under a finite budget a solution memory can still help by caching reasoning, so its gains should be compared with spending the same compute on fresh samples (Table 4 and Table 5 do so). A measured outcome $Y_i$, by contrast, carries information about $Y'$ whenever the two remain dependent given the questions (same table, same reaction).

**Proposition 2 (no-harm gate).** Treat the correction strengths $\kappa \in \{0, 0.5, 1\}$ as $K = 3$ experts, with $\kappa = 0$ the base model and per-task utility $r \in [0, 1]$. With full feedback, Hedge with $\eta = \sqrt{8 \ln K / T}$ guarantees $\sum_t r_t(\text{chosen}) \geq \max_\kappa \sum_t r_t(\kappa) - \sqrt{T \ln K / 2}$, so on average it is at most $\sqrt{\ln K / (2T)}$ worse than the base model [@freund1997hedge]; with bandit feedback EXP3 has regret $O(\sqrt{T K \ln K})$ [@auer2002exp3].

**Proposition 3 (when transfer must be routed per factor).** Let campaign $c$ have additive main effects $y_c(x) = \sum_a \beta_{c,a}(x^a) + \varepsilon$ with noise variance $\sigma^2$. Each factor $a$ has a role attribute $r(a)$: campaigns that share $r(a)$ share $\beta_{\cdot,a}$; otherwise the effects are independent with mean 0 and variance $\tau^2$. Routed transfer averages, for factor $a$, only the $n_a$ sources sharing $r(a)$; it is unbiased and its error vanishes as $n_a$ grows. Transfer with one weight vector $w$ for all factors puts a share $q_a(w)$ of its weight on sources with a different $r(a)$, giving a bias of order $q_a(w)^2 \tau^2$; when different factors have different role attributes no $w$ makes every $q_a(w) = 0$, so the error is bounded below by $\min_w \sum_a q_a(w)^2 \tau^2 > 0$ however many sources are added. On Suzuki (the planner run of Table 6), adding sources (1 → 11) lowers unrouted transfer only from 12.5 to 10.5 experiments; routing lowers it to 3.5.

**Proposition 4 (the design centre of a one-factor-at-a-time table).** Let the candidates be a centre $c$ and one-factor deviations, $d_a$ on factor $a$, $D = \sum_a d_a$ in total, over $m$ factors. The centre shares $m - 1$ levels with every deviation, $D(m - 1)$ in total; a deviation on factor $a$ shares $D(m - 1) - (D - d_a)$. Whenever some other factor is varied ($D > d_a$), the centre is the unique maximiser, so a model-free rule recovers the standard condition. If the authors report that condition as the optimum, the rule answers correctly.

## Negative results and structure elucidation

1. **Cross-paper residual memory of measurements.** Δacc between −1.3 and +1.4 points across 48 configurations, and every CI includes 0.
2. **Alternative elicitation.** Pairwise HodgeRank [@jiang2011hodgerank] / Bradley–Terry [@bradley1952rank]: no gain at 7–10× the tokens; reference-anchored contrasts: −10.1 points; reasoning mode: no gain.
3. **Exact verification for structure elucidation.** On MolQuest [@han2026molquest] (70 real-data items, DeepSeek-V4.1-Flash), exact spectral constraints (formula, symmetry bounds on distinct carbon environments, ¹H integration packing) are sound on 95.7% of gold structures, and 62% of wrong answers violate one. Filtering 8 samples lifts accuracy from 24.3% to 38.6%, but LLM self-ranking of the same samples gives the same, and recall (the right structure appears among 8 samples only 51% of the time) bounds both. We use the verifier for admission and diagnosis only.

## Additional sequential results

Table: Transfer forms on the three large HTE tables (an earlier run of the planner; 10 seeds; experiments to reach 95%). Parentheses: difference to naive transfer with a campaign-clustered 95% CI; B–H, Buchwald–Hartwig.

| Arm | Suzuki | B–H | Amide |
|---|---|---|---|
| random | 15.3 | 16.4 | 16.7 |
| naive transfer (main effects, uniform) | 10.5 | 6.7 | 14.4 |
| flat attributes + hybrid transfer (no LLM, no roles) | 5.9 (−4.6 [−8.3, −1.6]) | 4.8 (−1.9 [−3.7, −0.3]) | 9.1 (−5.3 [−12.3, +2.2]) |
| data-learned routing + transfer-form gate | 3.4 | 7.3 | 8.4 |
| textbook routing (main effects only) | 3.5 | 4.9 | 14.7 |

Table: Additional Suzuki baselines (leave-one-campaign-out; experiments to reach 95%).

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
| per-factor routing | 3 HTE tables, few sources | Only DeepSeek-V4-Pro beats a flat-attribute prior, and its routing equals the textbook routing |

## Baseline implementations

*ChemAgent-style memory* keeps the original's admission rule (the same model judges its own answer; only answers judged correct are stored) and stores the question, the chosen option and a one-line rationale; it retrieves by online TF-IDF top-3 instead of Llama-3 embeddings, omits the planning and knowledge memories and the evaluate-and-refine loop, and writes memory online in date order instead of from a development set. *Dual-stream memory, asymmetric* keeps the original's asymmetry: the memory-reading answer stream is verified by a memory-free CoT stream, and an item is stored only if both choose the same option (the original uses a 5% numerical tolerance); it has no program-execution stream (the task has no computable quantity), judge, stopping signal or within-question episodic memory. On SciBench-chem both are run as in §6.4.

## Code and reports

Code, the per-experiment reports, the role annotations and the pre-registration files with their hashes are provided as supplementary material.

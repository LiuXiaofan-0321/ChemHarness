# Pre-registration: do LLMs answer condition questions by similarity, and does a structural model fix it?

*Written 2026-12-03, before any number below is computed. Pushed to the public repository before analysis A runs and before any LLM call of test L. Code under test: ARC-GP and baselines frozen at commit ca51a2c.*

## 0. Claim under test

LLMs answer reaction-condition questions mainly by similarity to cases they have seen, whether in pre-training or in retrieved memory:
- When the similar case's answer carries over to the question, they are right.
- When the answer must be composed from the question's own data, they fail.

A model that learns how condition effects decompose (ARC-GP) should depend much less on whether a similar case carries over.

Every analysis here is diagnostic. Analyses A1 and A2 use RxnOptBench records that already exist; none of their stratified numbers has been computed. Test L is new.

## A. RxnOptBench v0.2.6, existing per-question records (no new LLM call)

**Backbones.** Those of Table 1 of the paper: GLM-4.5-Air, GLM-4.7 and GPT-6-Luna.

**Statistics.** Paper-clustered paired bootstrap (4,000 resamples, seed 20261204), two-sided. Holm correction over the three backbones within each primary test.

### A1. Neighbour copying (solution-memory arms)

**Records.** `runs/baselines/mem_{oracle,chemagent}__<backbone>.jsonl` (stream of 1,160 questions; top-3 TF-IDF retrieval).

**Stratifying the questions.**
1. Take each question with at least one retrieved entry, and the top-1 retrieved entry's stored best option, with its "Option k:" prefix stripped.
2. The question's options whose description is identical to it are the *neighbour-matching* options.
3. Assign each question to a stratum:
   - **transfers:** some matching option is correct;
   - **misleads:** matching options exist and none is correct;
   - **n/a:** no option matches.

**Measures in each stratum.**
- Accuracy of the memory arm.
- Accuracy of the same backbone with no memory (`refs_prompt`, from `stateless__<backbone>.jsonl`).
- Accuracy of the separable reading (Table 1 definition, from `runs/seam_static/records__<backbone>__<subset>.jsonl`).
- Copy rate: the share of answers that are a matching option, against the copy rate expected by chance (number of matching options / n).

**Primary test A1-P.** In the misleads stratum, memory-arm accuracy minus `refs_prompt` accuracy is below 0, meaning retrieval of a similar case hurts when its answer does not carry over. Tested on the oracle arm, for each backbone.

**Secondary.**
- The same test on the chemagent arm.
- In the transfers stratum, the difference is above 0.
- In the misleads stratum, the separable reading minus the memory arm is above 0.

### A2. Familiarity (no memory)

**Records.** `runs/seam_static/records__<b>__{single_ref,all_ref}.jsonl` for the five backbones with records: DeepSeek-Flash, GLM-4.5-Air, GLM-4.7, GPT-6.2-Sol and GPT-6-Luna.

**Stratifying the questions.** For an evaluated backbone b, look at the four other backbones' no-data answers (`acc_prior`):
- **familiar:** at least 3 of 4 are correct;
- **unfamiliar:** none is correct;
- **mixed:** anything else (reported, not tested).

The strata never use b's own answers.

**Measures in each stratum.**
- b with the measured rows (`acc_refs_prompt`).
- b without them (`acc_prior`).
- The separable reading with no LLM involved (`acc_arc:nollm`).
- Chance (`random`).

**Primary test A2-P.** The familiarity gap is the accuracy on familiar questions minus the accuracy on unfamiliar ones. The test is whether b's gap with rows is larger than the separable reading's gap, that is, whether the difference of the two gaps is above 0. Tested for each backbone, on single_ref and all_ref pooled.

**Secondary.**
- The same test on each subset separately.
- On unfamiliar questions, b's gain from seeing the rows (`acc_refs_prompt − acc_prior`) compared with the separable reading's accuracy minus `acc_prior`.

## L. Test L: LLMs vs ARC-GP on our own tables (new LLM calls)

**Tables.** The five held-out tables of the paper: H1 (merck-cn), H2, H3, K (Koch) and C (Chan–Lam). We use the same tasks, grids, attributes and similarity as their sequential runs.

**Disclosure.** Their outcomes were seen in the sequential runs; no method is tuned here.

**Questions.** One question per target task, leave-one-task-out. All other retained tasks of the table are the *sources*.

**Options.** The target's grid cells.
- If N ≤ 24, every cell is an option.
- Otherwise, 24 cells:
  1. every near-optimal cell (relative response ≥ 0.95), up to 6 drawn at random if there are more;
  2. the remaining slots filled uniformly from the other cells.
- Seed 20261204; the option order is shuffled.

**Correct answer.** Any option with relative response ≥ 0.95 on the target. Chance is the share of correct options.

**Two settings.**
- **Z (no target rows).** The question gives only the sources.
- **R (4 target rows).** Four target cells are drawn uniformly at random (seeded) and shown with their outcomes. They are removed from the option set. If no near-optimal option remains, the question is dropped from R, and the count of dropped questions is reported.

**Similarity ranking of sources.** The same similarity the sequential runs use:
- K and C: Morgan Tanimoto (C: the mean over its two components).
- H1 and H2: the number of shared task components, ties broken by Morgan Tanimoto of the varying substrate when SMILES exist, and otherwise by a fixed order.
- H3: the RBF distance on the standardised (concentration, temperature).

An addendum, written before any LLM call, gives the exact implementation for each table.

**Arms.**

| Arm | Information |
|---|---|
| LLM-knowledge | reaction, target substrate, options (and in R, the target rows); no source data |
| LLM-retrieval | as LLM-knowledge, plus the outcomes of the 3 most similar sources on every option cell (retrieval-augmented generation) |
| NN-copy | the option that was best on the single most similar source |
| kNN-mean | the option with the best mean relative response over the 3 most similar sources |
| ARC-GP (all sources) | v3 holdout preset, fit on all sources (and in R, the target rows); answer = argmax posterior mean over options; no LLM |
| ARC-GP (3 sources) | the same, fit only on the 3 retrieved sources (same information as LLM-retrieval) |
| Contextual GP (all sources) | ablation: one shared context kernel |
| ARC-GP + LLM tie-break | descriptive: ties broken by the LLM-retrieval yields |

**Prompts.**
- The RxnOptBench elicitation is used unchanged (`rxnopt.PRIOR_INSTR`: a yield for every option, then the best option).
- The question is rendered in the RxnOptBench style: reactants, product, fixed conditions and options.
- Source rows are listed as "substrate (SMILES): option k → outcome" for every option cell, in order of similarity.
- Outcomes are given as recorded, with their name and unit.

**Backbones.** GLM-4.5-Air, GLM-4.7 and GPT-6-Luna. DeepSeek-Flash is descriptive. Thinking is off, temperature 0, and a parse failure falls back to the stated best option.

**Strata (no LLM involved).**
- **Similarity suffices:** the NN-copy option is correct on the target.
- **Similarity misleads:** otherwise.

**Statistics.** Equal weight per table, stratified target bootstrap (4,000, seed 20261204), two-sided. Holm over the three backbones within each primary test.

**Primary hypotheses (setting Z, pooled over the five tables).**
- **L-P1.** Accuracy of ARC-GP (all sources) minus LLM-retrieval is above 0.
- **L-P2.** The similarity gap is the accuracy where similarity suffices minus the accuracy where it misleads. The test is whether LLM-retrieval's gap is larger than ARC-GP (all sources)'s gap, that is, whether the difference is above 0.

**Secondary.**
- L-P1 and L-P2 in setting R.
- ARC-GP (3 sources) minus LLM-retrieval.
- Copy rate: the share of answers equal to NN-copy, for LLM-retrieval versus ARC-GP.
- The relative response of the chosen option.
- Each table separately.

**Order of operations.**
1. This file is pushed.
2. The question builder is written, and its outcome-blind summary goes in the addendum: counts of tasks, options, dropped questions, and the similarity rule per table.
3. A sha256 manifest is made of the code, the question files and this file, then pushed.
4. Every arm is run once; an API failure is retried, and no prompt is changed.
5. A report gives every number.

## Decision for the paper (pre-declared)

**If A1-P or A2-P holds on at least two of three backbones, and L-P1 holds:**
- the paper's diagnosis is "LLMs answer by similarity";
- the remedy is "learn the structure of condition effects";
- test L is the out-of-benchmark validation.

**If only L-P1 holds:**
- the diagnosis stays "LLMs underuse within-table structure", as in v7;
- the similarity analyses are reported as descriptive.

**If L-P1 fails:** the paper reports that the remedy does not transfer to new tables in the static setting.

All results are reported whichever branch applies. Per-question records stay in gitignored directories; committed files contain aggregates only.

## Amendment 1 (2026-12-03, before any analysis in this file is computed): A3, description-space vs effect-space similarity

**Motivation.** Semantic similarity, the kind LLMs and retrieval use, reflects how humans name and describe molecules. Whether two reactions are scientifically related is a different question: do they respond to conditions in the same way? A3 asks how well the first predicts the second.

**Tables.** The five held-out tables (H1, H2, H3, K, C), with the same tasks and grids as test L.

**Effect-space similarity.** For tasks i and j, the Pearson correlation of their outcome profiles over the grid. Each profile is outcome divided by the task's maximum, then centred.

**Description-space similarities.**
- (a) Morgan Tanimoto of the varying substrate(s), where SMILES exist.
- (b) TF-IDF cosine of the tasks' component names: the text an LLM or a retriever would see.
- (c) Count of matching attribute values, using the attributes of the sequential runs.

**Learned similarity (secondary).**
- (d) Where the code exposes it, the main-term task correlation ARC-GP learns for the target, fitted on the sources only.
- (e) As a reference, the same quantity from the contextual GP.

**Measure.** Spearman correlation, over task pairs, between each similarity and effect-space similarity. A Mantel-style permutation of task labels gives p-values (4,000 permutations, seed 20261204). Results are reported per table and as an equal-weight mean.

**Hypotheses (exploratory, no Holm).**
- **A3-1.** The description-space similarities (a)–(b) predict effect-space similarity weakly: mean Spearman < 0.3.
- **A3-2.** Where it is computable, the learned similarity (d) predicts effect-space similarity of held-out pairs better than (a)–(c).

A3 changes no branch of the decision rule above. It is reported as the analysis behind the paper's "description similarity vs effect similarity" framing.

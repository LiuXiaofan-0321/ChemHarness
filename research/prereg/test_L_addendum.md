# Addendum to the pre-registration, section L: the exact rules of test L

*Written 2026-12-03, after the question builder ran and before any LLM call of test L and before any arm was run on the full question set. It fixes how section L of `similarity_vs_structure_prereg.md` is implemented. Code: `scripts/test_L/build.py` (questions and prompts), `scripts/test_L/run.py` (arms), `scripts/test_L/analyze.py` (analysis), all written before this commit and hashed in `runs/results/test_L/manifest.txt`. Where the protocol could not be implemented literally, the closest faithful option was taken; each such case is listed in section 8.*

## 1. Tables and questions

The tables are loaded with the frozen loaders of the sequential runs. Tasks, grids, attributes and similarity kernels are therefore exactly theirs.

| table | loader | task | grid (cells) | tasks retained | budget (ARC-GP walk cap - 1) |
|---|---|---|---|---|---|
| H1 merck-cn | `run_holdout.table_data('H1')` | (electrophile, nucleophile) | catalyst 6 × base 8 (48) | 31 (1 constant task dropped by the loader) | 10 |
| H2 (= H2b cut) | `run_holdout.table_data('H2')` | (substrate, solvent) | ligand (23) | 66 | 8 |
| H3 arylation | `run_holdout.table_data('H3')` | (concentration, temperature) | base 4 × ligand 12 × solvent 4 (192) | 9 | 20 |
| K Koch | `run_v2.load_tables` | coupling partner | catalyst position 6 × base 2 × solvent 2 (24) | 40 (1 constant task dropped) | 8 |
| C Chan–Lam | `run_v2.load_tables` | (sulfonamide, boronic acid) | copper 4 × base 6 × solvent 4 (96) | 32 | 20 |

One question per retained task (leave-one-task-out); every other retained task of the table is a source. Every grid is complete, so every source has an outcome on every option cell. Outcomes are the loaders' values: H2 and H3 yields clipped at 0; K and C replicate means.

**Counts** (from `runs/results/test_L/build_summary.json`):

| table | questions Z | options Z | questions R | options R (count of questions) | dropped from R |
|---|---|---|---|---|---|
| H1 | 31 | 24 | 30 | 21 (14), 22 (12), 23 (3), 24 (1) | 1 |
| H2 | 66 | 23 | 62 | 19 (62) | 4 |
| H3 | 9 | 24 | 9 | 22 (1), 23 (5), 24 (3) | 0 |
| K | 40 | 24 | 33 | 20 (33) | 7 |
| C | 32 | 24 | 32 | 21 (2), 22 (4), 23 (17), 24 (9) | 0 |
| total | 178 | | 166 | | 12 |

No question had more than 6 near-optimal cells among a > 24-cell grid, so the cap of 6 was never applied.

## 2. Options and target rows

- **Generator.** One generator per question, `numpy.random.default_rng(SeedSequence([20261204, table index, task index]))`, with table index 0–4 in the order H1, H2, H3, K, C and task index the loader's order.
- **Options.**
  - If N ≤ 24 (H2, K): every cell.
  - Otherwise (H1, H3, C): every near-optimal cell (relative response ≥ 0.95, relative to the target's own maximum, `TCampaign.rel`), at most 6 drawn without replacement if more. The remaining slots, up to 24, are drawn uniformly without replacement from the other cells.
  - The option order is a random permutation from the same generator.
- **Setting R.** A second generator, `SeedSequence([20261204, table index, task index, 1])`, draws 4 cells uniformly without replacement from *all* the target's cells (not only from the options). They are shown with their outcomes and removed from the option set; the remaining options keep their Z order. If no near-optimal option remains, the question is dropped from R (counts above).
- **Correct answer:** any option with relative response ≥ 0.95. Chance = share of correct options.

## 3. Similarity and retrieval, per table

Sources are sorted by the keys below, descending. Remaining ties are broken by the loader's task order (a fixed order). The top 3 are retrieved; the top 1 defines NN-copy.

- **K:** Morgan Tanimoto (radius 2, 2,048 bits) of the coupling partners, i.e. the `sim` matrix of `run_v2.build`.
  - Ties broken by loader order: top 1 in 1 question; the 3rd/4th boundary in 3.
  - In 11 of 40 questions the top 3 include a partner of the other reaction type. See the catalyst note in section 5.
- **C:** the mean over the two components (sulfonamide, boronic acid) of their Morgan Tanimoto similarities (`run_v2.build`). Ties: 3rd/4th boundary in 2 questions.
- **H3:** the RBF similarity on the standardised (concentration, temperature) values, bandwidth = median pairwise distance (`run_holdout.h3_similarity`). Ties: top 1 in 1 question.
- **H1:** the number of shared task components (electrophile, nucleophile): 1 or 0. The data file has no structures (codes only), so the Morgan Tanimoto tie-break is unavailable. Both components vary, so neither can be preferred, and ties fall to loader order (tasks sorted by electrophile code, then nucleophile code). This decides the top 1 in 30 of 31 questions and the 3rd/4th boundary in all 31.
- **H2:** the number of shared task components (substrate, solvent), then the Morgan Tanimoto of the varying substrate. Structures are not in the data file (codes only), but one case of that tie-break is determined without them: the same substrate has Tanimoto 1. So the same substrate in the other solvent ranks first, and every other tie falls to loader order. The sibling is the top 1 in all 66 questions; the 3rd/4th boundary falls to loader order in all 66.

## 4. Arms

All non-LLM arms run in `run.py models` (fork pool). Every arm answers on the option set of the setting.

- **NN-copy:** the option with the highest outcome on the top-1 source. Exact ties go to the lowest option number. Since the option order is random, this is a random tie-break.
- **kNN-mean:** the option with the highest mean relative response (source outcome / that source's maximum over its grid) over the top-3 sources. Ties as for NN-copy.
- **ARC-GP (all sources).** The code path of `ablation_shared.job` / `run_holdout.arc_job`:
  1. `held = nested_loso(Y_src, basis, D.restrict(src, t), preset('v2'))`;
  2. `ARCGP(basis, preset('v3')).fit(Y_src, D.restrict(src, t), walk_cap = budget + 1, held = held)`, with the table budgets of section 1;
  3. `tm = target_model(target cells)`;
  4. scores: Z = `tm.prior_mean()` (the sequential runs' first-pick score); R = `tm.condition(O, y_O).mean()`, the posterior mixture mean after the 4 target rows (raw outcomes).

  The answer is the argmax over the options. Options within 1e-6·(1 + |max|) of the maximum count as tied, and the tie goes to the lowest option number. `chemharness/arcgp.py` is unchanged and nothing is tuned.
- **ARC-GP (3 sources):** the same, with the sources restricted to the 3 retrieved ones (`D.restrict(top3, t)`, nested LOSO on those 3).
- **Contextual GP (all sources):** `contextual_gp.fit_for_target` on all sources.
  - Z: the zero-shot mean on the target's cells.
  - R: the posterior mean of `contextual_gp.target_scores`' model (standardised target observations, vague intercept ν² = 10, noise σ²), i.e. its mean instead of its log-EI.
  - Argmax as for ARC-GP.
- **Failure rule:** if a fit raises, that arm answers option 1 for the question (a random option, given the shuffled order), and the count is reported. No failure occurred in the pipeline check (section 8).
- **ARC-GP + LLM tie-break** (descriptive, per backbone): ARC-GP (all sources)'s tied set, broken by the highest LLM-retrieval yield. If the yields did not parse, it is broken by the LLM's choice if that is in the set, otherwise by the lowest number. Without a tie it equals ARC-GP.
- **LLM-knowledge / LLM-retrieval** (section 5), backbones GLM-4.5-Air, GLM-4.7, GPT-6-Luna (primary) and DeepSeek-Flash (descriptive). Generation and parsing:
  - Thinking off (names without `:think`; Zhipu / DeepSeek get `thinking: disabled`).
  - Temperature 0 and cache seed 0. `max_tokens` from `baselines/common.gen_params(model, 'answer')`: 1,500 for GLM and DeepSeek, 8,000 for GPT.
  - Calls go through `chemharness/llm.py` (SQLite cache) via `common.chat_retry`. API errors are retried and never scored.
  - Parsed with `common.parse_yields`, and the answer chosen with `common.choose`: argmax of the yields, ties to the stated best. With no parsable yields, the stated best; with neither, option 1. Parse failures are reported.

## 5. Prompts

The system message is "You are an expert synthetic organic chemist." The user message is laid out in the RxnOptBench style (`rxnopt.render_question` was the model), followed by `rxnopt.PRIOR_INSTR % n_options` unchanged:

```
Reaction from a condition-screening table in a recent organic-chemistry paper.
Reaction type: <type>.
Reactants: <...>
Product: <...>
Conditions held fixed:
- <fixed condition lines>
- outcome: <name and unit>
[R only] Previously run entries for this reaction from the same screening table (conditions and observed outcome; these conditions are not among the options):
  R1: <factor>=<level>; ... -> <outcome name>=<value>
  ... (4 rows)
The candidate condition sets differ in: <factors>.
Option 1: <factor> = <level>; ...
...
[retrieval only] Measured outcomes of the option conditions for <other entries> from the same screening table (most similar first):
<source description>: Option k -> <outcome name>=<value>      (every option, for each of the 3 sources in similarity order)
```

Values are printed with 4 significant digits (`format(v, '.4g')`); yields carry "%".

**Per-table text** (identical for every arm and setting; no structure is invented when the data file has none):

| table | reaction type | reactants / product | fixed conditions | outcome line | option levels | source description |
|---|---|---|---|---|---|---|
| H1 | Pd-catalysed C-N cross-coupling | "electrophile e5 (structure not given in the data file)", "nucleophile n12 (…)"; product "C-N coupling product of e5 and n12" | nanomole-scale high-throughput plate; other conditions "as in the source table (not given in the data file)" | relative_count = product MS ion count divided by a per-substrate-pair normaliser (unitless) | as recorded (e.g. "XPhos Pd G3 36", "BTMG 26") | "electrophile e2 + nucleophile n16" |
| H2 | Ni-catalysed borylation | "substrate s5 (aryl electrophile; structure not given …)"; product "borylation product of s5" | solvent (EtOH / MeOH); Ni source, boron reagent, temperature, time "as in the source table (not given …)" | yield (%) | ligand name as recorded | "substrate s1 in MeOH" |
| H3 | Pd-catalysed direct C-H arylation | "the same substrates throughout the table (structures not given …)" | concentration (M), temperature (°C); Pd source, substrates, time "not given" | yield (%) | base and solvent: name [SMILES] (CsOPiv, KOPiv, CsOAc, KOAc; DMAc, p-xylene, butyronitrile, butyl acetate); ligand: SMILES as recorded | "concentration 0.1 M, temperature 90 °C" |
| K | from the ORD record (Buchwald-Hartwig / Suzuki-Miyaura coupling) | aryl bromide SMILES (limiting); partner SMILES; desired product SMILES from the ORD outcome identifiers | 90 °C; 16 h; nitrogen (sealed); amounts (10 / 20 / 1 / 20 µmol, 200 µL); "water: 50 µL added with the base" (Suzuki); "work-up: TFA treatment (2 h) before analysis" where the record has it | LC-MS peak area of the product normalised against an internal standard (relative, not an absolute yield; unitless) | real catalyst name for the target's reaction type; base and solvent names as recorded | "coupling partner <SMILES> (<reaction type>[ with aryl bromide <SMILES> if different])" |
| C | Chan-Lam N-arylation of a primary sulfonamide with an arylboronic acid (copper-mediated) | sulfonamide SMILES; boronic acid SMILES; desired product SMILES | 60 °C; 18 h; air; amounts (10 / 15 / 2 / 20 µmol, 200 µL) | UPLC-MS assay yield of the mono-N-arylated sulfonamide (%) | names of `ord_load` (copper, base incl. "none", solvent) | "sulfonamide <SMILES> + boronic acid <SMILES>" |

**K, catalyst positions.** The grid aligns the type-specific catalysts by position, so the same cell is a different catalyst in the other reaction type:
- BrettPhos ↔ APhos;
- rac-BINAP ↔ dppf;
- RuPhos ↔ PEPPSI-IPr.

A retrieved source of the other reaction type therefore ran a different catalyst on such a cell. The row then says so: "Option k (catalyst in this run: APhos Pd G3) -> …". The information is the same as ARC-GP's cell alignment, without misleading the LLM.

**K, two partners (4-aminobenzyl alcohol, 4-aminocyclohexanol).** Their records name no product structure ("unidentified product (putative 28/31)"). The product line reads "coupling product not identified in the source record (recorded as 'unidentified product (putative 28/31)')".

## 6. Analysis (fixed in `analyze.py`)

- **Accuracy** per table = mean over its questions. Pooled = equal-weight mean over the tables.
- **Strata** (no LLM involved), per setting on that setting's options:
  - *similarity suffices:* the NN-copy option is correct;
  - *similarity misleads:* otherwise.
- **Bootstrap.**
  - 4,000 resamples from `numpy.random.default_rng(20261204)`, with the draws made in a fixed order: setting Z by table, Z by table × stratum, then R likewise.
  - Percentile 95% CIs; two-sided p = min(1, 2·min(P*(m ≤ 0), P*(m ≥ 0))).
  - Every difference is paired (per-question differences).
- **L-P1:** pooled accuracy of ARC-GP (all sources) minus LLM-retrieval, from the table-stratified bootstrap.
- **L-P2:**
  - Per table: [acc_LLM(suffices) − acc_LLM(misleads)] − [acc_ARC(suffices) − acc_ARC(misleads)].
  - Pooled: the equal-weight mean over the tables that have both strata.
  - Bootstrap resampled within table × stratum cells, so the stratum sizes are fixed (they are set by the data, not by any arm).
- **Holm** over the three primary backbones within each of L-P1 (Z), L-P2 (Z) and, as secondaries, L-P1 (R), L-P2 (R), and ARC-GP (3 sources) − LLM-retrieval (Z, R).
- **"Holds"** = estimate > 0 and Holm p < 0.05.
- **Copy rate** = share of answers equal to the NN-copy option. Its chance level is 1 / number of options. Both are reported pooled, by table and by stratum.
- Also reported: the relative response of the chosen option; every arm per table; DeepSeek-Flash without Holm; parse failures and token counts.

## 7. Storage

The question file (`runs/test_L/questions.json`), the model-arm records and the LLM records are per-question and stay in the git-ignored `runs/test_L/`, as section "Decision for the paper" of the pre-registration requires ("Per-question records stay in gitignored directories; committed files contain aggregates only"). Their sha256 is in the manifest. Committed: the scripts, this addendum, `build_summary.json` (counts), the manifest, and the aggregate `results.json` / `results.md`.

## 8. Deviations, clarifications and disclosures (before any LLM call)

1. **H1 / H2 similarity tie-break.** The data files carry compound codes, not structures. H1 ties therefore fall to the fixed loader order. In H2 only the identical-substrate case of the Tanimoto tie-break applies. See section 3.
2. **H3's "substrate".** H3 has no varying substrate: its tasks are (concentration, temperature) settings. The "substrate (SMILES)" of the source rows is therefore the setting's description.
3. **R rows** are drawn from all of the target's cells. The protocol says "four target cells"; drawing from the options only would have shrunk the option sets more on the 24-cell tables.
4. **K catalyst note** for cross-type sources (section 5).
5. **Fixed conditions for H1–H3.** Only what the data files and their README establish is stated. The rest is labelled "as in the source table (not given in the data file)", and no structure or reagent was invented.
6. **Pipeline check.** Before this addendum, `run.py smoke` ran the non-LLM arms on the first 2 questions of each table (10 questions). The output went to a scratch directory outside the repository and was inspected only for errors, shapes and timing: no fit error, about 1–55 s per question. The analysis script was checked on those 10 questions with random fake LLM answers; only the report layout was inspected, with numbers masked.

   Two things were seen in that check:
   - the stratum counts of those 10 questions;
   - while spot-checking the prompt format, one C source value.

   No accuracy of any arm was seen. All test-L results were computed after the manifest.
7. **Outcome disclosure** (as in the pre-registration). The tables' outcomes were seen in the sequential runs. The question builder necessarily reads outcomes: it picks the near-optimal options and decides which R questions to drop. It prints only the counts above.

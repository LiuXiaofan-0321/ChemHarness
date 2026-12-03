# Addendum to the pre-registration of test L2: the exact rules

*Written 2026-12-03, after step 2 (the metadata-only loader) and before any outcome value of the four tables was read, before the question builder ran on recorded outcomes, and before any arm or LLM call. It fixes how `test_L2_prereg.md` is implemented. Code, all written before this commit:*
- *`scripts/test_L2/load.py`: data reading, grid rule, completeness, attributes, similarity (step 2; outcome-blind);*
- *`scripts/test_L2/build_l2.py`: tables and questions (step 3); it runs test L's frozen builder;*
- *`scripts/test_L2/run_l2.py`: the arms (step 4); it runs test L's frozen LLM runner;*
- *`scripts/test_L2/analyze_l2.py`: the analysis (step 5); it runs test L's frozen analysis.*

*The outcome-blind summary is `runs/results/test_L2/metadata.{md,json}`. Where the protocol could not be applied literally, the closest faithful option was taken; each case is listed in section 9.*

## 1. Data (step 1)

The four files were downloaded once (2026-12-03), into `data/raw/l2/<source>/` (git-ignored). Their sha256 values, URLs and sizes are in `runs/results/test_L2/data_sha256.txt`.
- The ORD files came from the ord-data repository through `media.githubusercontent.com` (the raw URLs serve Git-LFS pointers).
- The Nippa file came from `ETHmodlab/lsfml`, branch `master`, path `lsfml/data/experimental_rxndata.csv`.

No download failed; no table is dropped at step 2.

## 2. Tables, tasks and grids (section 4 rules)

| table | task | records used | candidate condition factors (levels) | grid | N | tasks: all / qualifying (≥ 90%) / used | ARC-GP budget |
|---|---|---|---|---|---|---|---|
| **S** Cernak Suzuki informer | (aryl halide, boron reagent) | all 1,440 | precatalyst (5) × base (4) × base stock solvent (3) | 12 distinct cells, not a complete factorial (60) → one factor `condition`, 12 levels | 12 | 120 / 104 / 104 minus constant | 8 |
| **R** Cernak reductive amination | carbonyl compound | 768 (experiment set "optimisation"; the 384 "library synthesis" records are not used) | solvent (2) × Ti(OiPr)4 (4) × acetic acid (3) × staurosporine stock volume (2) | complete factorial, 4 factors | 48 | 16 / 16 / 16 minus constant | 10 |
| **B** Nippa late-stage borylation | substrate | all 956 | ligand (6) × solvent (4) | complete factorial, 2 factors | 24 | 40 / 39 / 39 minus constant | 8 |
| **A** AIChemEco amide coupling | (amine, carboxylic acid) | all 47,015 | activation agent incl. amount (42) × additive incl. amount or none (13) × base incl. amount or none (8) | 94 distinct cells, not a complete factorial (4,368) → one factor `condition`, 94 levels | 94 | 632 / 253 / 120 (cap) | 20 |

**Grid and factors.**
- *Candidate factors* are the condition components that vary over the table: their identity, and for A also their recorded amount.
- *S.* The 12 conditions are 5 precatalysts paired with 6 base / base-solvent combinations; they do not cross. 16 tasks (halides X09–X12 with some boron reagents) have only 9 distinct cells, and their 3 remaining runs repeat other cells. Their completeness is 0.75, so they do not qualify.
- *R.* The fourth factor is the staurosporine stock volume, 200 or 1,200 nL. Dilution volumes balance the reagent stocks, so the total solvent volume is 1,000–1,010 nL or 2,000–2,010 nL. The prompt therefore shows the level as "200 nL (total reaction volume about 1.0 µL)" or "1200 nL (… about 2.0 µL)".
- *A.* The file has 96 condition IDs. IDs 1 and 20 (HATU / DIPEA) and IDs 9 and 75 (TDBTU / DIPEA) have identical reagent sets and amounts. They are the same condition, so they are merged, and their runs become replicates. ID 1 has a single run.
- *Greedy cell drop.* It was not needed: every table has at least its minimum number of qualifying tasks (30; 12 for R).

**Completeness.** A cell counts as measured for a task when at least one of its runs has an outcome value recorded; this is checked without reading the value. Completeness is the share of the N cells measured.
- Missing (task, cell) pairs among the qualifying tasks: S 0, R 0, B 1 (s14: 23 of 24 cells), A 798 over all 253 qualifying tasks.
- Replicates are averaged. S, R and B have none in the grid; A has 529 cells with 2 runs and 4 with 3 or 4.

**Size cap (A).** A fixed random permutation of the 253 qualifying tasks is drawn with `numpy.random.default_rng(20261205).permutation(253)`, over the loader order. The builder walks this permutation, drops constant-outcome tasks, and keeps the first 120 non-constant ones. They are then put back in loader order. This is a uniformly random 120-subset of the non-constant qualifying tasks, fixed before any outcome is read. The permutation rank of every task is in `metadata.json`.

**Minimum number of tasks.** The minimum of 30 tasks (12 for R) and the greedy cell drop apply to the completeness rule, which is outcome-blind. Constant-outcome tasks are dropped afterwards, at step 3, and are counted in the build summary. A table is analysed if at least 4 non-constant tasks remain, since top-3 retrieval needs 3 sources; otherwise it is dropped and reported.

**Loader order** (it fixes task indices, tie-breaks and seeds):
- S: Core ID (X01–X12), then boron-reagent SMILES; B01–B10 in SMILES order.
- R and B: substrate SMILES, sorted.
- A: (amine SMILES, acid SMILES), sorted.

**Task names.** S `X<core>+B<boron>`; R `c01`–`c16`; B `s01`–`s40`; A `N<amine>+C<acid>`.

## 3. Outcomes

Outcomes are used as recorded; none is transformed.

- **S, R.** The desired product's UPLC-MS (UV 254 nm) peak area divided by that of the internal standard, biphenyl. This is the record's "Pdt-to-IS Ratio": the product `AREA` measurement with `uses_internal_standard` and `is_normalized`. It is unitless, and R has the same measurement as S. ORD gives no yield for these tables.
- **B.** `mono_bo + di_bo`: the LC-MS yield of the mono- plus di-borylated product.
  - This is the authors' yield target: `TARGET = mono` in `lsfml/experimental/net_utils.py` is `mo_frct + di_frct`. The binary `yes_no` is not used.
  - *Unit rule, fixed now.* If every recorded value of the retained tasks is ≤ 1, the prompt says "recorded as a fraction (0-1)" and prints the value without "%". Otherwise it says "%".
  - The builder applies the rule and reports only the chosen label.
- **A.** The desired product's `YIELD` percentage (UPLC, with internal standard), in %.

A task is dropped as constant if the standard deviation of its cell means is below 1e-9.

## 4. Attributes (RDKit, on the varying substrates)

They are computed exactly by the rules of section 4 of the pre-registration. Where a rule needed a reading, the reading is given here. The builder drops attributes that are constant over the retained tasks. Counts are over the qualifying tasks.

- **S** (counts over the 104 qualifying tasks):
  - *Halide type:* Cl 20, Br 72, I 12. The reacting halogen is the one lost between the aryl halide and the record's desired-product SMILES. X03 carries both Cl and Br; Br reacts.
  - *Heteroaryl halide:* yes 68. The smallest ring holding the C–X carbon contains N, O or S.
  - *Boron species:* boronic acid 22, boronate ester 82.
  - *Boron-bearing ring heteroaromatic:* yes 36. The smallest all-aromatic ring holding the C–B carbon contains N, O or S. The cyclohexenyl-Bpin counts as "no".
- **R** (16 tasks):
  - *Aldehyde vs ketone:* 8 / 8. Matched by SMARTS `[CX3H1](=O)[#6]` and `[#6][CX3](=O)[#6]`, exactly one match per compound, so carbamate and amide carbonyls are excluded.
  - *Carbonyl carbon bonded to an aromatic atom:* yes 6.
  - *α-branched:* yes 6. Some carbon bonded to the carbonyl carbon bears at least 2 carbon substituents besides the carbonyl carbon.
    - The rule is applied literally, so aryl carbonyls whose ipso carbon has two ring-carbon neighbours count as α-branched: c02, c04, c05, c07 and c09, plus c14 (piperidine-4-carbaldehyde).
    - c16 (benzothiazole-2-carbaldehyde) does not count: its α carbon is bonded to N and S.
- **B** (39 tasks):
  - *Aromatic N:* yes 28.
  - *Aromatic O or S:* yes 5.
  - *Number of aromatic rings:* SSSR rings whose atoms are all aromatic. 1: 7, 2: 20, ≥3: 9, and **0: 3**. The three steroids (s29, s33, s34) have no aromatic ring. The protocol lists only 1, 2 and ≥3, so 0 is kept as its own value.
- **A** (counts over the 253 qualifying tasks):
  - *Acid carbon class:* aromatic 111, aliphatic 142. It is the atom bonded to the COOH carbon.
  - *α-branched acid:* yes 124. Same literal rule as R, so aryl acids with two ring-carbon neighbours count.
  - *Amine class:* primary 220, secondary 33.
    - The nucleophilic N is the unique basic N–H amine N (`ord_load.AMINE`: not aromatic, not an amide, sulfonamide or hydrazine N).
    - Four "amines" are primary sulfonamides with no amine N. For them the sulfonamide NH2 is used (primary, not aniline).
    - Every other amine has exactly one match.
  - *Aniline:* yes 105. The N is bonded to an aromatic carbon.

## 5. Similarity and retrieval

- **Similarity.** Morgan Tanimoto (radius 2, 2,048 bits; `ord_load.tanimoto`) of the varying substrate. For S and A, the mean over the two components, as in test L's table C.
- **Retrieval ranking.** Test L's ranking function, in its branch for K and C, is called unchanged. Sources are sorted by similarity, descending, with ties broken by loader order. The top 3 are retrieved, and the top 1 defines NN-copy.
- **ARC-GP dictionary.** `arcgp.build_dictionary(attributes, similarity)`, as `run_v2.build`.

## 6. Questions, options and target rows

Test L's frozen builder loop (`scripts/test_L/build.py`, `build()`) runs unchanged; `build_l2.py` supplies the tables, prompts, ranking, seed and table order through that module's globals.

- **Seed.** `SeedSequence([20261205, table index, task index])`, with table index 0–3 in the order S, R, B, A. The R rows use a second generator, with an extra element 1.
  - 20261205 is the L2 seed of the pre-registration (size cap and bootstrap). Test L used 20261204 with its own table indices.
- **Target cells.** A target's cells are its measured cells only, so options, R rows and "correct" all refer to recorded outcomes. Its relative response is its outcome divided by its maximum over its measured cells.
- **Options.**
  - If N ≤ 24 (S 12, B 24; s14 has 23 measured cells), every measured cell is an option.
  - Otherwise (R 48, A 94), test L's rule on the measured cells: every near-optimal cell, at most 6; the remaining slots up to 24 drawn uniformly; the order shuffled.
- **Setting R.** 4 target cells are drawn uniformly from the measured cells, shown with their outcomes and removed from the options. The question is dropped if no near-optimal option remains.
- **Correct answer:** relative response ≥ 0.95.

## 7. Missing cells

Missing cells occur in A (at most 9 of 94 per retained task) and in one B task. They are imputed additively, as on the development tables:
- **ARC-GP and the contextual GP** receive the source matrix with NaN for missing cells and impute inside (`arcgp.prepare_sources` → `impute_additive`). This is exactly the path of the development tables.
- **NN-copy, kNN-mean and the LLM-retrieval prompt** use the same imputation, `arcgp.impute_additive` on each source row.
  - On a one-factor grid (S, A) the additive fit is saturated, so a missing cell takes the source's mean over its measured cells.
  - In the retrieval prompt such a value is marked: "Option k (not measured for this entry; value imputed additively from its measured cells) -> …".
  - kNN-mean divides each source row by the maximum of its imputed row.

On complete rows, everything is identical to test L.

## 8. Arms, prompts and analysis

**Arms.** These are test L's arms, with unchanged settings (`test_L_addendum.md` §4).
- *Non-LLM arms.* They use test L's helper functions, `nested_loso(preset v2)`, then `ARCGP(preset v3).fit(walk_cap = budget + 1)`, then `target_model`; Z takes the prior mean, R the posterior mixture mean after the 4 rows. The contextual GP and NN-copy / kNN-mean are as in test L.
  - `run_l2.model_job` is test L's `model_job`. Its one change is the source of each matrix, as in section 7.
  - *Budgets:* the test-B / test-L rule (8 if N ≤ 24; 10 if N ≤ 64; 20 otherwise), so S 8, R 10, B 8, A 20.
- *LLM arms.* Test L's `run_llm` is called unchanged, pointed at `runs/test_L2/`.
  - Backbones: `glm-4.5-air`, `glm-4.7` and `gpt-6-luna`, with thinking off, temperature 0, cache seed 0 and `gen_params(…, 'answer')`.
  - The same parser and choice rule are used. API errors are retried and never scored.
  - DeepSeek is not run: the account has no balance. It was descriptive in test L.

**Prompts.** These are test L's renderer and layout, unchanged: the system message, the RxnOptBench-style question, the R rows, the options, the source rows of the 3 retrieved sources on every option in similarity order, and then `rxnopt.PRIOR_INSTR` unchanged. Values are printed with 4 significant digits. Only the table-specific pieces below are new, and they come from the records:

| table | reaction type | reactants / product | fixed conditions | outcome line | option levels | source description |
|---|---|---|---|---|---|---|
| S | Pd-catalysed Suzuki-Miyaura cross-coupling of an aryl halide with an organoboron reagent | aryl halide SMILES (limiting); boron reagent SMILES; desired product SMILES from the record | 1536-well plate; aryl halide 100 nmol, boron reagent 150 nmol, precatalyst 10 nmol, base 200 nmol, water 400 nmol; DMSO 3 × 250 nL + 250 nL base stock solvent; ambient temperature; 22 h; nitrogen (glovebox); AcOH / DMSO quench containing the internal standard | product/IS area ratio (UPLC-MS, UV 254 nm, biphenyl; relative, not an absolute yield; unitless) | `condition = precatalyst: <name>, base: <name>, base stock solvent: <name>` | `aryl halide <SMILES> + boron reagent <SMILES>` |
| R | reductive amination of staurosporine (secondary amine) with an aldehyde or ketone, Ti(OiPr)4-mediated, with sodium triacetoxyborohydride | staurosporine SMILES (limiting); carbonyl SMILES; desired product SMILES | 1536-well plate; staurosporine 100 nmol, carbonyl 120 nmol, STAB 150 nmol; 22 °C; 18 h; glovebox | as S | solvent (DMA / NMP, with full names); Ti(OiPr)4 and acetic acid "<n> nmol (<k> equiv)"; staurosporine stock volume with the total volume (section 2) | `carbonyl compound <SMILES>` |
| B | Ir-catalysed aromatic C-H borylation with B2pin2 (late-stage functionalisation) | substrate SMILES (limiting); B2pin2 SMILES; product "the borylated substrate (…; the site is not given in the data file)" | [Ir(OMe)(cod)]2 [SMILES] 0.025 equiv; ligand 0.05 equiv; B2pin2 1 equiv; 0.1 mmol; 0.2 M; 80 °C; 18 h; N2 | LC-MS yield of borylated product (mono- plus di-borylated), with the unit by the rule of section 3 | `name [SMILES]` for the ligand (dtbpy, dmbpy, phen, Me4phen, 8-aminoquinoline, picolinaldehyde N,N-dibenzylhydrazone) and the solvent (cyclohexane, MeCN, CPME, 2-MeTHF) | `substrate <SMILES>` |
| A | amide coupling of a carboxylic acid with an amine | amine SMILES; acid SMILES; desired product SMILES | amine 1.0 mmol, acid 1.0 mmol (as recorded); DMF; 25 °C (stirred HTE plate); 2 h; air | UPLC yield of the amide (%) | `condition = activation agent: <name> (<amount>), additive: <name> (<amount>), base: <name> (<amount>)` (absent components omitted; amounts in mmol as recorded) | `amine <SMILES> + carboxylic acid <SMILES>` |

The source header reads "Measured outcomes of the option conditions for <other aryl halide-boron reagent pairs | other aldehydes and ketones | other substrates | other amine-carboxylic acid pairs> from the same screening table (most similar first):".

**Analysis.** `analyze_l2.py` runs test L's `analyse()` and `write_md()` unchanged, twice: on S, R, B and A, and on all nine tables.
- **L2-P1:** test L's L-P1 contrast, ARC-GP (all sources) minus LLM-retrieval, setting Z, on the L2 tables. L2-P2 and the secondaries likewise.
- **Bootstrap:** 4,000 resamples with `default_rng(20261205)`, stratified by table (and table × stratum for the gaps), equal table weight, two-sided p, Holm over the three backbones.
- **Nine-table pool:** test L's per-question records (`runs/test_L/`, hashed in test L's manifest) and L2's, equal weight over the nine tables. DeepSeek is left out of both.
- **Decision:** section 6 of the pre-registration. L2-P1 "holds" means estimate > 0 and Holm p < 0.05, on at least 2 of 3 backbones.

## 9. Deviations, clarifications and disclosures (before any outcome was read)

1. **R subset.** "The optimisation subset" is identified by the ORD identifier `experiment set = optimisation`.
2. **S grid.** It is not a complete factorial, so it has one factor, `condition`. 16 tasks fail completeness because of repeated cells.
3. **A conditions.** A condition is its reagent set with amounts. Two pairs of condition IDs are merged as identical (section 2).
4. **Minimum-task rule and constant tasks** (section 2). The minimum applies to the outcome-blind completeness count; constant tasks are dropped afterwards; a table needs at least 4 non-constant tasks.
5. **B outcome and unit rule** (section 3).
6. **Attribute readings** (section 4): the literal α-branching rule, the "0 aromatic rings" value, the reacting halogen taken from the product, and the sulfonamide N for the four sulfonamide "amines".
7. **Seed.** 20261205 for the options and R rows (section 6).
8. **Missing cells** (section 7). `run_l2.model_job` departs from test L's `model_job` only in which matrix each arm reads, and kNN-mean normalises by the maximum of the imputed row.
9. **Disclosures.**
   - To learn the B columns, a column survey printed for every column the number of distinct values. For the outcome columns this was `mono_bo` 90, `di_bo` 23 and `non_bo` 87, and the value set {0, 1} of the binary `yes_no`. No outcome value, distribution or other statistic was printed.
   - One S record was printed in redacted form, with outcomes replaced by their structure.
   - The lsfml source code (`README.md`, `experimental/preprocessh5.py`, `experimental/net_utils.py`) was read to identify the authors' yield target.
   - **Pipeline check, before this addendum.** The builder ran with every outcome replaced by a random surface on the measured pattern (`--synthetic 1`; no recorded outcome read). `run_l2.py smoke` then ran the non-LLM arms on the first 2 questions of each table. Output went to the session scratchpad outside the repository and was inspected only for errors, shapes, prompt layout and timing.
   - No accuracy of any arm and no recorded outcome has been seen.

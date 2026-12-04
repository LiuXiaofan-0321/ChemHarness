# Addendum to the pre-registration of test L3: inclusion decisions and the analysis that follows

*Written 2026-12-04, after step 2 (the outcome-blind loader) and before any outcome value of the seven candidate files was read and before the L3 primary test was computed. It applies section 3 of `test_L3_prereg.md` to every candidate and fixes what steps 3 to 5 do. Code: `scripts/test_L3/load.py` (step 2, outcome-blind). The outcome-blind summary is `runs/results/test_L3/metadata.{md,json}`.*

## 1. Data (step 1)

The seven candidate files were downloaded once (2026-12-04) from the ord-data repository through `media.githubusercontent.com`, into `data/raw/l3/<id8>/` (git-ignored). The full dataset ids came from the GitHub API listing of `data/<xx>`; each 8-character prefix of the pre-registration matched exactly one file. Every file is a Parquet file (magic `PAR1` at both ends), not an error page. URLs, sizes and sha256 values are in `runs/results/test_L3/data_sha256.txt`.

## 2. How the rules were applied (outcome-blind)

The same extraction is used for every candidate (`load.py`):
- **Sub-tables.** A file is split by its recorded reaction type, and each part is judged on its own. Only `d319c2a2` has two types: a Pd C–N part and a Suzuki–Miyaura part. An input that is absent from some reactions (for example, no ligand) is a level of the condition, not a new sub-table.
- **Task.** One task is one combination of the reactants whose identity varies over the sub-table (rule 1: "varying substrates or substrate pairs").
- **Cell.** One cell is one distinct condition. It covers the identity and amount of every non-reactant component, the amount of any reactant whose identity is constant, the temperature and the other recorded conditions.
- **Rules 1 and 2.** At least 8 tasks must reach ≥ 90% completeness on a grid of at least 12 cells. If needed, cells are dropped by the L2 greedy rule (the cell measured for the fewest tasks goes first), keeping at least 12 cells. Completeness counts only whether an outcome value is recorded, never the value.
- **Rule 3.** The kind of outcome is read from the measurement type of the desired product: yield, conversion or area.
- **Rule 4.** A candidate must not overlap a table already used (T1–T5, H1–H3, K, C, S, R, B, A). Three things are compared:
  - the ORD dataset id;
  - the source DOI in the description;
  - shared reaction ids with the ORD files of K, C, S, R and A.

## 3. Inclusion decisions

| id | ORD name | design (outcome-blind) | decision | reason |
|---|---|---|---|---|
| `a12fa15d` | Fig 7 data from Golden paper | 288 nucleophiles, each run once, all under one condition (Cs2CO3, KI, DMF, 70 °C) | **excluded** | rule 1: the grid has 1 cell |
| `eeba974d` | HTE Suzuki coupling dataset | 1 substrate pair (one aryl bromide, one boronic acid) × 352 conditions (base × ligand or none × solvent) | **excluded** | rule 1: 1 task |
| `10b940e7` | Imidazopyridines dataset | 384 aldehydes, each run once, all under one condition (fixed aminopyridine, isocyanide, TFA, iPrOH, 22 °C) | **excluded** | rule 1: the grid has 1 cell |
| `ac784568` | Nano CN Photochemistry Informers Library | 18 aryl halides (informer library) × 96 cells, a complete factorial: 12 photocatalyst systems × 4 loadings × 2 piperidine amounts; every cell measured once for every task; outcome UPLC-MS yield (%) | **qualifies** | passes rules 1–4 |
| `3b5db90e` | Ni-catalysed Suzuki–Miyaura | 5 substrate pairs (2 aryl chlorides, 5 boronic acids) × 90 phosphine ligands | **excluded** | rule 1: 5 tasks (< 8) |
| `cbcc4048` | Pd-catalysed Buchwald–Hartwig C–N | 1 substrate pair (3-bromopyridine, 4-phenylpiperidine) × 96 cells (16 precatalysts × 6 bases), in triplicate | **excluded** | rule 1: 1 task |
| `d319c2a2` | Pd CN Coupling Informer Library | C–N part: 18 aryl halides × 8 conditions. Suzuki part: 48 pairs (24 boronates × 2 indole halides), 2 or 3 of 5 conditions each | **excluded** | rule 1: 8 cells and 5 cells (< 12) |

- None of the seven candidates overlaps an earlier table by dataset id, DOI or reaction id.
- `ac784568` uses the Merck informer aryl halides, which also appear in `d319c2a2`. Neither file is a table used before, so rule 4 does not apply.
- No exclusion is close to the threshold. Every excluded candidate fails rule 1 by its design (one task, one condition, 5 tasks, or at most 8 cells), and no re-cut that keeps "task = varying substrate" changes that.

**One candidate of seven qualifies.** Section 3 of the pre-registration therefore applies: "If fewer than two candidates qualify, L3 adds no tables." `ac784568` is not used. No attributes are fixed for it, no questions are built from it, and no arm is run on it. None of its outcome values is read.

## 4. What steps 3–5 do under this branch

**Step 3 (manifest).**
- There are no L3 questions.
- `runs/results/test_L3/manifest.txt` records sha256 values of:
  - the analysis code (`scripts/test_L3/analyze_l3.py`, test L2's `analyze_l2.py`, and test L's frozen `analyze.py`);
  - `scripts/test_L3/load.py`;
  - the seven data files;
  - the per-question records of tests L and L2 that the test reads (`runs/test_L/` and `runs/test_L2/`: `questions.json`, `models.json`, `llm__<backbone>.jsonl` for the three backbones);
  - the manifests of L and L2;
  - the pre-registration, this addendum and the metadata.
- The question files match the hashes in the L and L2 manifests, and each `models.json` records the sha256 of its own manifest (checked on 2026-12-04).

**Step 4 (runs).** Not applicable: no L3 table, so no arm is run. No LLM call is made.

**Step 5 (analysis), `scripts/test_L3/analyze_l3.py`.** Test L's frozen `analyse()` runs unchanged through its module globals, as in L2, on the nine tables of L and L2 (H1, H2, H3, K, C, S, R, B, A). DeepSeek is left out.
- **L3-P1 (primary, section 4).** The statistic is ARC-GP (all sources) − LLM-retrieval in setting Z, with equal weight per table.
  - Inference is the stratified target bootstrap with 4,000 resamples and `default_rng(20261206)`, two-sided.
  - Holm correction runs over GLM-4.5-Air, GLM-4.7 and GPT-6-Luna.
  - On a backbone, L3-P1 "holds" if the estimate is > 0 and the Holm-adjusted p is < 0.01. It holds overall if it holds on at least 2 of 3 backbones.
  - The frozen code's own flag uses 0.05. It is reported, but it is not the L3 criterion.
- **Secondaries (section 4).**
  - L3-P1 on the L3 tables alone: not applicable, since there are none.
  - The same test in setting R, with Holm at 0.01.
  - The similarity-gap contrast (gap(LLM-retrieval) − gap(ARC-GP)), combined; on L3 alone it is not applicable.
  - Accuracy of every arm in the similarity-misleads stratum (and in the similarity-suffices stratum).
  - Per-table results.
- **Reading of sections 3 and 5 together (fixed now, before the test is computed).** Section 3 says that, under this branch, the test "is reported, and decides nothing new".
  - The nine-table pool uses only data already seen. It was already computed at α = 0.05, where it held on 2 of 3 backbones.
  - The section 5 outcome therefore stays at the "otherwise" branch, whatever the result at α = 0.01: the paper keeps "consistent in direction, not established".
  - The result at α = 0.01 is reported, together with this reading.
  - No further look will be run (section 1).

## 5. Deviations and disclosures

1. **Sub-table split by reaction type** (section 2). The pre-registration does not say how to handle a file with two reaction types. Splitting can only help a candidate qualify, and here it changes nothing: both parts of `d319c2a2` fail rule 1.
2. **Outcome-blind survey before the loader.** Before `load.py` was written, a structure survey ran in the session scratchpad, outside the repository. It printed for each file:
   - the input names, component roles, identities and amounts;
   - the conditions and the reaction-type identifiers;
   - the outcome measurement types;
   - one record in redacted form (`ord_load.redact`: outcomes replaced by their structure).
   It printed no outcome value or statistic.
3. **Dataset descriptions.** The ORD name and description were read from the Parquet key-value metadata (`ord.name`, `ord.description`).
4. **The assistant (Claude) wrote this addendum** and downloaded the files, under the user's explicit approval ("可以下载，跑 L3").

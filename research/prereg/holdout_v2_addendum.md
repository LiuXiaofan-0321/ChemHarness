# Addendum to the test-B pre-registration: the §4 rules applied to the metadata

*Written 2026-12-03 after step 2 (outcome-blind metadata load, `runs/results/holdout_v2/metadata.md`) and before any outcome value or outcome statistic of either table was read. Applies §4 of `holdout_v2_prereg.md` to the metadata. Sections 1–6 are fixed at this commit. Section 7 (V1 and the §6 predictions) is appended at step 4.*

## 1. Loading

- `ord-schema` and `protobuf` are not installed, and installing packages was not permitted. The serialized `ord.Reaction` messages are decoded by a pure-Python protobuf decoder, `scripts/holdout_v2/protodec.py`. It is driven by the official ORD schema, copied as `scripts/holdout_v2/reaction.proto` with its licence header. Unit tests on hand-built byte strings are in `tests/test_holdout_v2.py`.
- All 984 (K) and 9,632 (C) records decode with no unknown fields.
- The data files are read with pyarrow only. Their paths are passed as arguments, and Python runs with `-I`.

**Blindness up to this commit.** The decoder was checked on real rows through `ord_load.redact`, which replaces each outcome by its structure: product identifiers and roles, measurement types and analysis keys, and which value field is present.
- Free-text measurement `details` were printed only where the string is the same on every row of the file. Those are three design-level descriptions:
  - "LCMS peak area";
  - "LC-MS peak area of product normalized against internal standard …; values are relative, not absolute yield";
  - "UPLC-MS Assay Yields".
- Completeness counts whether a value is recorded. Every row has one.
- No outcome value, statistic or per-cell value was seen.
- The parquet files' embedded dataset `description` field was not printed.

## 2. Grid

### K: catalyst × base × solvent

**Rule-application note.** The file has 11 catalysts, not 6:
- 3 are used with both reaction types: XPhos, SPhos and tBuXPhos Pd G3;
- 3 are used with the amines only: BrettPhos, rac-BINAP and RuPhos Pd G3;
- 3 are used with the boronates only: APhos Pd G3, dppf Pd G3 and PEPPSI-IPr.

Each task therefore has 6 catalysts, which matches the expected "catalyst 6" of §2. With catalyst identity as the factor (11 levels), every task would cover 24 of 44 cells (55 %). The 90 % rule would then drop every task, and K would be lost on a technicality that §2 did not anticipate.

We therefore define the catalyst factor as the **6 catalyst positions per reaction type**:
- the 3 shared catalysts keep their identity;
- each type's 3 specific catalysts are aligned by a mechanical rule: case-insensitive alphabetical order of their names. This gives BrettPhos ↔ APhos (`type-specific 1`), rac-BINAP ↔ dppf (`type-specific 2`) and RuPhos ↔ PEPPSI-IPr (`type-specific 3`).

The other factors are:
- base: Cs2CO3, KOtBu;
- solvent: 1,4-dioxane, 2-MeTHF.

**Result:** 6 × 2 × 2 = **24 cells**, complete for all 41 tasks, one replicate per cell.

**Caveats.**
- Levels 4–6 of the catalyst factor are different chemicals in the two reaction types. A catalyst main effect transferred across reaction types is therefore partly a slot artefact, which models can avoid by routing the catalyst term by attribute (a).
- Reaction type is also confounded with the electrophile:
  - the amines are coupled with the tri-Boc 6-bromoindazole;
  - the boronates are coupled with free 3-amino-6-bromoindazole, with water added to the base.

### C: the largest fully crossed factorial

All levels in the file are:
- copper source: 4;
- base: 21, including "none";
- solvent: 4.

Six bases (K2CO3, K3PO4, DIPEA, Et3N, DMAP, none) are crossed with all 4 × 4 copper × solvent combinations. The other 15 bases appear only with Cu(OAc)2 in DCE, as a one-replicate screen.

The search is exhaustive over the level subsets of copper and solvent, with base levels added greedily by completeness. That shortcut is exact here, because every screening base's slice is at most 1/16 complete. It selects copper 4 × base 6 × solvent 4 = **96 cells**, 100 % complete for all 32 tasks.
- "Largest" is read as most factors, with ties broken by more cells.
- The best 2-factor design has 24 cells.
- Reading "largest" as most cells selects the same factorial.
- The 480 screening reactions outside the grid are not used.

C is retained.

**Discrepancy with the landing-page expectation (§2).** The file holds 22 sulfonamides, not 44.
- 10 of them are paired with both boronic acids (4-MeO- and 4-CF3-phenylboronic acid) and 12 with 4-MeO only.
- That gives 32 tasks.

## 3. Tasks, replicates, outcome

**K.**
- One task per coupling partner: 41 tasks, 21 amines (BH01–BH21) and 20 boronates (SM01–SM20). All are retained by the grid rule.
- Outcome as recorded: the LC-MS peak area of the product normalised to the internal standard (1,3,5-trimethoxybenzene). This is the `AREA` measurement with `uses_internal_standard` and `is_normalized`, i.e. relative product formation.
- Two tasks, BH11 (4-aminocyclohexanol) and BH16 (4-aminobenzyl alcohol), are flagged by the dataset as "ambiguous product determination" (`is_desired_product` false). The drop rule does not mention this flag, so they are kept, and their recorded product measurement is used like every other.

**C.**
- One task per (sulfonamide, boronic acid) pair: 32 tasks, all retained by the grid rule.
- Outcome as recorded: the UPLC-MS assay yield (%) of the desired mono-N-arylated product.
- Replicates are averaged (arithmetic mean). The replicate patterns are:
  - 31 tasks have 95 triplicate cells and one cell with 4 replicates (the Cu(OAc)2/K2CO3/DCE triplicate plus its screening run);
  - one task has 95 duplicate cells and one cell with 3 replicates.

**Both tables.**
- No transformation is applied (no clipping). Division by the task maximum happens only inside the metric.
- No cell is missing, so the additive imputation rule of §4 is not triggered.
- The **constant-outcome drop rule** needs outcomes. It is applied at step 4, the first step that reads them, and its result is recorded in §7.

## 4. Attributes (RDKit, by the §4 rules; implementation choices fixed here)

**K.** The coupling atom X is:
- the boron atom; or
- the unique basic N–H nitrogen, i.e. SMARTS `[NX3;H1,H2;!a]` that is not bonded to C=O/C=S, S(=O)(=O) or N. This excludes amide, carbamate and sulfonamide nitrogens.

The attachment atoms are the carbons bonded to X: one carbon, or two for the acyclic and cyclic secondary amines, where any of them decides. The attributes are:
- **(a) rtype:** boronate (Suzuki) vs amine (Buchwald–Hartwig).
- **(b) carbon:** the attachment atom is aromatic or not.
- **(c) ring:** the smallest ring holding the attachment atom contains N, O or S. Cyclic amines count their own ring nitrogen. An atom in no ring scores no.
- **(d) ortho:** some ring neighbour of the attachment atom (other than X, inside its smallest ring R) has a heavy-atom neighbour outside R. Ring fusion therefore counts, e.g. peri positions. An attachment atom in no ring scores no.

The coupling site was cross-checked against the recorded product structures (identifiers only). For all 39 partners with a product SMILES, the atom bonded to indazole C6 agrees with rule (b).

Counts:
- (a) 21 / 20;
- (b) 34 aromatic / 7 not;
- (c) 12 / 29;
- (d) 7 / 34.

**C.** X is the S of the primary sulfonamide, and the attachment atom is its carbon.
- **(a) boronic acid:** 4-OMe 22 / 4-CF3 10.
- **(b) carbon:** aromatic 22 / non-aromatic 10.
- **(c) heteroaromatic:** the attachment carbon is aromatic and its smallest aromatic ring contains N, O or S. 7 / 25.
- **(d) ortho:** the same rule as K (d). 10 / 22.

**Both tables.** No attribute is constant over the tasks. If constant-outcome drops at step 4 make one constant, it is dropped (§4). Dictionary kernels that are duplicate, equal to the universal kernel 0 or to I, or unidentifiable on the sources are dropped by the existing code (`build_dictionary`, `Dictionary.restrict`).

**Similarity.**
- Morgan radius 2, 2,048 bits, Tanimoto, over the varying substrate.
- K: the coupling partner.
- C: the mean of the sulfonamide and the boronic-acid Tanimoto matrices.

## 5. Budget, seeds, protocol

- K: N = 24, so **B = 8**. C: N = 96, so **B = 20**. 5 seeds.
- Every retained task is the target once; all others are sources.
- Metric: steps to the first relative response ≥ 0.95, or B + 1 if never reached.
- The floor (mean number of cells ≥ 95 % of the task maximum) is reported.

## 6. Arms and analysis: implementation (frozen code imported, not edited; verified unchanged since c717ba5)

The tables are built in `run_holdout.table_data` format by `scripts/holdout_v2/run_v2.py` and registered in the frozen modules' caches. The arms are:
- **ARC-GP v3:**
  - `ablation_shared.job` with arm `v3`, which is `preset('v3')`;
  - this is the same code path as `run_holdout.arc_job` and reproduces it seed by seed (checked in the ablation study);
  - `shared_support`, `shared_tied` and `v3_evidence` are run in the same job.
- **Contextual GP:** `contextual_gp.job`.
- **RGPE, MTGP:** `run_holdout.tbo_job`, after `transfer_bo.fit_source` on each table.
- **Cold start, random:** `run_holdout.context_job`.
- **Uniform corner:** `run_holdout.corner_job` with `uniform`, which uses the gate form on multi-factor grids and also reports the harness-code agreement.

**Clarification.** The §5 Shapley split "as in `ablation_shared`" needs `shared_tied_evidence` (S = ½[(v3 − shared_tied) + (v3_evidence − shared_tied_evidence)], W = ½[(v3 − v3_evidence) + (shared_tied − shared_tied_evidence)]). That arm is run as a descriptive arm.

**Statistics.**
- Paired campaign bootstrap, 4,000 resamples. Each comparison uses fresh generators (seed 0 for CIs, 1 for p), and p is two-sided.
- Primary Holm family (4): v3 − CGP and v3 − shared_support on K and on C.
- Secondary Holm family (4): v3 − RGPE and v3 − MTGP on K and on C.
- "P holds on a table" means d < 0 with Holm-adjusted p < 0.05.

**§7 decision rule, read as follows.**
- Branch "restore" applies if P1 and P2 both hold on the same table, for at least one table, and on no table is v3 − CGP > +0.5 with its 95 % CI excluding 0.
- Otherwise, branch "P1 only" applies if P1 holds on at least one table.
- Otherwise, framing (A) applies.

**MAP supports per factor.** Counted over targets from v3's decision-focused MAP structure, per main term.

**V1.** Computed with `heterogeneity.py`'s functions exactly as `expl_table_job` does: all non-constant tasks, `node_lml` → `node_logq` → `plug_full`, with a bootstrap CI from `boot_idx(k, C)` with k = 8 for K and k = 9 for C. The wrapper is checked to reproduce the stored V1 of T1 and H1.

## 7. Step 4: constant-outcome rule, V1 and the §6 predictions (appended before any arm is run)

*Computed 2026-12-03 by `run_v2.py v1` (`runs/results/holdout_v2/v1.json`). This is the first step that reads outcomes, and only through the drop rule and V1. No optimisation or arm has been run.*

**Wrapper check.** `v1_of` recomputes the stored V1 of T1 (0.018297) and H1 (0.004383) exactly, to 1e-12.

**Constant-outcome drop rule (§4).**
- K: one task is constant and is dropped, **BH02**, the Boc-octahydropyrrolo[3,4-c]pyrrole amine. K is run on **40 tasks**.
- C: no task is dropped; **32 tasks**.
- No attribute becomes constant.
- Dictionaries (none dropped):
  - K: {0, a:rtype, a:carbon, a:ring, a:ortho, s, I};
  - C: {0, a:boronic_acid, a:carbon, a:hetaryl, a:ortho, s, I}.

**V1** (full-covariance heterogeneity plug-in; 95 % campaign-bootstrap CI over tasks):

| table | tasks | V1 [95 % CI] | §6 band | pre-registered prediction for ARC-GP − CGP |
|---|---|---|---|---|
| K | 40 | **0.0073** [0.0046, 0.0205] | V1 ≤ 0.010 | within ±0.5 experiments (a tie) |
| C | 32 | **0.0041** [0.0010, 0.0118] | V1 ≤ 0.010 | within ±0.5 experiments (a tie) |

**Reading, fixed before the run.**
- By the §6 rule, V1 predicts a tie between ARC-GP and the contextual GP on both new tables. K's point estimate lies between H3 (0.0083) and T4 (0.0068); its upper CI bound reaches the T1 level.
- The prediction is checked against v3 − CGP: the prediction holds on a table if the mean lies in [−0.5, +0.5].
- The §7 decision rule is unchanged by this prediction.

## 8. Before the freeze (step 5)

- **Runner.** `scripts/holdout_v2/run_v2.py` contains the `run`, `report` and `freeze` subcommands, with the analysis exactly as in §6 of this addendum. The run refuses to start unless every hash in `runs/results/holdout_v2/manifest.txt` matches. It also refuses to start if `rows.json` exists.
- **Smoke test.** The full pipeline (every arm, the analysis and the report) was run once on **synthetic outcomes**: random log-additive surfaces generated by `build(..., synthetic=12345)`, 2 targets per table. This checked for crashes. No recorded outcome entered it, and its output stays outside the repository.
- **Tests.** The frozen tests (`tests/test_arcgp.py`, `tests/test_arcgp_shared.py`) and `tests/test_holdout_v2.py` pass: 57 tests.
- **Workers.** The run uses 7 worker processes.

# Pre-registration: prospective structure test on two new tables (test B)

*Written 2026-12-03, before the two data files exist on this machine. The code under test is frozen at commit c717ba5: `chemharness/arcgp.py`, `scripts/arcgp/contextual_gp.py`, `scripts/arcgp/ablation_shared.py`, `scripts/arcgp/heterogeneity.py`. This file is pushed to the public repository before any download, so its git timestamp precedes the data.*

## 1. Why this test

On the frozen holdouts H1–H3, ARC-GP ties the contextual GP (CGP). The shared-support ablation found no held-out value of per-term routing. The only table where per-term structure appears to matter is T1, which is a development table analysed post hoc.

Proposition 1 predicts a gain over a shared-context model only when different condition factors depend on different context features. H1 and H3 route every factor by the same support on most targets, so a tie there is expected.

This test asks, prospectively, whether ARC-GP beats CGP on new tables where the premise is plausible a priori. The outcome decides how the paper frames the method (§7).

## 2. Data (downloaded by the user, not by the assistant)

| Name | Source | Expected design (ORD landing-page metadata only) |
|---|---|---|
| **K: Koch indazole Suzuki / Buchwald–Hartwig** | ORD `ord_dataset-ac635aec48874e5baa28470ea59f0996` (CC-BY-SA) | 41 coupling partners (20 boronic acids, 21 amines) × catalyst 6 × base 2 × solvent 2 = 24 cells; outcome LC-MS relative product formation |
| **C: Chan–Lam sulfonamides** | ORD `ord_dataset-5c9a10329a8a48968d18879a48bb8ab2` (CC-BY-SA) | 44 sulfonamides × 2 boronic acids; Cu source 4, bases 21, solvents 4, triplicates; completeness unknown |

No outcome value of either dataset has been seen. Only the ORD landing-page descriptions were read: sizes, counts, factor names. Files go to `data/raw/ord_v2/` (new, empty, gitignored), and their sha256 hashes are recorded on arrival.

**A priori mechanistic expectation, stated before download.**
- In K, the base effect should depend on the reaction type, because a Buchwald–Hartwig amination and a Suzuki coupling need different bases.
- In K, the catalyst effect should depend on the coupling partner.
- So different factors depend on different features, which is the premise.
- For C we state no directional expectation.

## 3. Order of operations

1. **Record arrival.** On arrival, compute the sha256 of each file and commit the hashes.
2. **Metadata-only load.** A loader written after arrival reports the following, and nothing about outcomes:
   - factors, levels and tasks;
   - substrate structures and the derived attributes;
   - grid completeness and the replicate structure.

   It prints no outcome value or outcome statistic (no mean, range, quantile, missingness by outcome, or per-cell value). Its output goes to `runs/results/holdout_v2/metadata.md`.
3. **Addendum.** Apply the design rules of §4 to the metadata and write `holdout_v2_addendum.md` (grid, tasks, attributes, budget). Commit and push.
4. **V1 prediction.** Compute V1 per table with `heterogeneity.py`'s plug-in. It uses the completed task grids, so it does read outcomes, but it runs no optimisation and no arm. Apply the prediction rule of §6 and append the predictions to the addendum. Commit and push.
5. **Freeze.** Write a sha256 manifest of code, data, this file and the addendum (`runs/results/holdout_v2/manifest.txt`). Commit and push.
6. **Run once.** Run every arm once and report every number.
7. **Deviations.** A crash is fixed without any modelling change and re-run. Every deviation is logged in the report.

## 4. Design rules (fixed now)

### Tasks
- One task per substrate: K a coupling partner; C a (sulfonamide, boronic acid) pair.
- Drop a task only if its grid is less than 90% complete or its outcome is constant.
- Missing cells inside an otherwise complete task are imputed additively, as in `impute_additive` for the development tables.

### Grid
- K: catalyst × base × solvent, if complete.
- C: the largest fully crossed factorial of condition factors with at least 2 factors and at least 20 cells that is ≥ 90% complete for at least 90% of tasks. Ties are broken by more cells.
  - Replicates are averaged (arithmetic mean).
  - If no such factorial exists, C is dropped and the test runs on K alone. This is reported.

### Outcome
- As recorded, with no transformation.
- Divided by the task's maximum only inside the metric, as before.

### Context
Attributes are computed with RDKit from the varying substrate's structure, by these rules only:
- **K.**
  - (a) Reaction type: boronic acid or amine partner.
  - (b) Partner carbon class: the atom bonded to B or N is aromatic or not.
  - (c) Partner ring class: the ring holding that atom contains N, O or S, or not.
  - (d) Steric class: a heavy-atom substituent ortho to that atom, or not.
- **C.**
  - (a) Boronic-acid identity (2 values).
  - (b) Sulfonamide carbon class: S bonded to an aromatic or a non-aromatic carbon.
  - (c) Heteroaromatic ring at that carbon: yes or no.
  - (d) Ortho substituent: yes or no.
- **Similarity.** Morgan-fingerprint Tanimoto (radius 2, 2,048 bits) of the varying substrate. In C, the pair similarity is the mean over the two components.
- Kernels that are constant or unidentifiable on the sources are dropped by the existing (A3) code. If an attribute has the same value for every task, it is dropped.

### Budget and seeds
- Budget B = 8 if N ≤ 24; B = 10 if 24 < N ≤ 64; B = 20 if N > 64. This is the rule implied by H1–H3.
- 5 seeds.
- The floor (mean number of cells within 95% of a task's maximum) is reported.

### Arms
All arms run at commit c717ba5 with their holdout presets:
- ARC-GP v3;
- contextual GP;
- RGPE;
- MTGP;
- `shared_support`, `shared_tied` and `v3_evidence`;
- the uniform corner;
- cold start;
- random.

There is no LLM prior, because no role votes exist for these tables.

### Protocol
- Every task is the target once; all other retained tasks are sources.
- Metric: experiments to 95% of the target's maximum (B + 1 if never reached).

## 5. Hypotheses and tests

**Primary family (Holm over 4 tests).** Paired campaign bootstrap (4,000 resamples), two-sided p.
- **P1, learned structure beats one shared context kernel:** ARC-GP − CGP < 0, on K and on C.
- **P2, per-term structure carries it:** ARC-GP − `shared_support` < 0, on K and on C.

**Secondary (Holm separately, family of 4).**
- ARC-GP − RGPE < 0 and ARC-GP − MTGP < 0, on K and on C.

**Descriptive.**
- All other arms.
- Faster, slower and tied counts.
- The Shapley split of ARC-GP − CGP into per-term structure and decision weights.
- MAP supports per factor: does ARC-GP route base and catalyst by different attributes on K?

## 6. Heterogeneity prediction (V1, written into the addendum before any run)

For reference, V1 on earlier tables was: T1 0.0183, T2 0.0112, T3 0.0101, H3 0.0083, T4 0.0068, H1 0.0044, and 0 on the one-factor tables.

| V1 on a new table | Prediction for ARC-GP − CGP |
|---|---|
| V1 ≥ 0.015 (T1 level) | ≤ −1.0 experiments, with the CI excluding 0 |
| V1 ≤ 0.010 | within ±0.5 (a tie) |
| 0.010 < V1 < 0.015 | no directional prediction |

The 10-table Spearman correlation of V1 with the gain is exploratory, because 8 of the 10 tables were already seen.

## 7. Decision rule for the paper (pre-declared)

- **Restore per-term structure learning as the centre of the method** ("each condition's effect depends on its own features, and learning that structure is the remedy") if and only if both of these hold:
  - P1 and P2 both hold (Holm p < 0.05) on at least one new table;
  - on no new table is ARC-GP − CGP > +0.5 with a CI excluding 0.
- **If P1 holds but P2 does not**, claim that learned structure with decision-focused weights beats a shared-context GP. Per-term structure stays a descriptive finding of the atlas.
- **Otherwise**, keep the conservative framing (A):
  - the method's contribution is decision-focused structure learning;
  - "local features beat global similarity" is supported jointly by ARC-GP and the contextual GP;
  - "different features per condition" is descriptive only.

The results are reported in full whichever branch applies.

## 8. Disclosures

- The test is designed after every result on T1–T5 and H1–H3 was seen.
- Of K and C, only ORD landing-page metadata has been read (`runs/results/arcgp/datasets_candidates.md`).
- The assistant (Claude) wrote this protocol. A human downloads the data.

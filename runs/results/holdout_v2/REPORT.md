# Test B report: prospective ARC-GP vs contextual GP on two new ORD tables

The protocol is `research/prereg/holdout_v2_prereg.md`, with its addendum alongside. Commits:

| Step | Commit |
|---|---|
| Pre-registration | f7d1d8c |
| Data hashes | 10716a7 |
| Metadata and addendum | c95724c |
| V1 | 8e92fec |
| Freeze | a15a7cf |
| Results | f174c6d |

Every arm was run once (05:01–05:19). Nothing crashed and nothing was re-run. Full tables are in `results.md` and `results.json`; per-task rows are in `rows.json`.

## Verdict: §7 branch A (keep the conservative framing)

- Neither P1 nor P2 holds on either table.
- The contextual GP (CGP) is not clearly better anywhere.
- ARC-GP v3 is behind the CGP in point estimate on both tables.

## Primary family

Paired bootstrap with 4,000 resamples, Holm over 4 tests. d = v3 − arm; lower is better.

| Test | K (40 tasks, N = 24, B = 8) | C (32 tasks, N = 96, B = 20) |
|---|---|---|
| P1: v3 − CGP | +0.25 [−0.15, +0.70], Holm p 0.52 (faster / slower / tied 10 / 13 / 17) | +0.69 [−0.09, +1.66], Holm p 0.34 (6 / 12 / 14) |
| P2: v3 − shared_support | **+0.33 [+0.15, +0.55], Holm p < 0.001** (0 / 10 / 30) | +0.03 [−0.34, +0.41], Holm p 0.93 (8 / 9 / 15) |

P2 on K is significant in the wrong direction: one common support is never worse than per-term structure on any K task, and is better on 10 of 40.

**Secondary family (Holm), where nothing survives:**
- v3 − RGPE: −0.75 on K (p 0.30), −2.33 on C (p 0.084).
- v3 − MTGP: −0.25 on K (p 0.65), −2.38 on C (p 0.12).

## Mean steps

| Arm | K | C |
|---|---|---|
| v3 | 5.42 | 5.59 |
| contextual GP | 5.17 | 4.91 |
| shared_support | 5.10 | 5.56 |
| shared_tied | 5.12 | 5.81 |
| v3_evidence | 5.22 | 5.38 |
| shared_tied_evidence | 5.22 | 5.00 |
| RGPE | 6.17 | 7.92 |
| MTGP | 5.67 | 7.97 |
| uniform corner | 6.10 | 7.47 |
| cold start | 7.33 | 14.79 |
| random | 7.24 | 17.44 |

Floor (cells within 95 % of the task maximum): K 1.05 of 24; C 2.28 of 96.

## Shapley split of v3 − CGP (descriptive)

S = per-term structure; W = decision vs evidence weights.

| Table | S | W | S×W | Rest |
|---|---|---|---|---|
| K | +0.15 | +0.05 | +0.30 [+0.05, +0.57] | +0.05 |
| C | +0.08 | **+0.52 [+0.05, +1.02]** | −0.59 | +0.09 |

On C, decision-focused weights cost experiments relative to evidence weights.

## V1 and the §6 prediction

Both tables fall in the "tie" band (V1 ≤ 0.010).

| Table | V1 [95 % CI] | v3 − CGP | Prediction |
|---|---|---|---|
| K | 0.0073 [0.0046, 0.0205] | +0.25 | holds |
| C | 0.0041 [0.0010, 0.0118] | +0.69 | fails: outside ±0.5, though the CI includes 0 |

Exploratory: the Spearman correlation of V1 with v3 − CGP over 10 tables is −0.72 (p 0.024). It is driven by T1, and 8 of the 10 tables had been seen before.

## MAP supports

**K**
- Base and solvent use the full support (all attributes + similarity) on 40/40 targets.
- Catalyst uses the full support on 24 targets, reaction type alone on 10, and other subsets on 6.
- Base and catalyst supports differ on 16/40 targets. This is not the a priori pattern (base by reaction type, catalyst by partner).

**C**
- Copper uses the full support on 32/32 targets.
- Base uses the full support on 29 and similarity alone on 3.
- Solvent is private on 16 and uses the full support on 16.

**Structure posterior:** diffuse, with an effective sample size of about 17,800 out of 575,000 structures.

## Deviations and disclosures

1. **K catalyst factor.** K has 11 catalysts: 6 per reaction type, 3 of them shared. Using catalyst identity as the factor would have dropped every task. The factor is therefore 6 catalyst positions per reaction type: shared catalysts keep their identity, and type-specific ones are paired alphabetically, so slots 4–6 are different chemicals across reaction types. This was fixed before any outcome was read.
2. **C design.** C has 22 sulfonamides and 32 tasks, not 44 × 2. The grid rule chose Cu 4 × base 6 × solvent 4; the 480 screening runs outside that grid are unused.
3. **Constant-outcome rule.** It was applied at step 4, because it needs outcomes. It dropped one K task (BH02).
4. **Extra arm.** `shared_tied_evidence` was added as a descriptive arm, because the Shapley split needs it.
5. **Attribute rules.** Implementation choices for the attribute rules were written into the addendum before any outcome was read.
6. **Code paths.**
   - ARC-GP v3 ran through `ablation_shared.job`, the same code path as before.
   - The uniform corner used its gate form and matched the original harness code on 40/40 and 32/32 campaigns.
7. **Decoder.** The data were read with a new pure-Python protobuf decoder (`scripts/holdout_v2/`), because `ord-schema` is not installed.
8. **Smoke test.** The pipeline was smoke-tested on synthetic outcomes only, before the freeze.
9. **Blinding.** No outcome value was seen before step 4.
10. **Bootstrap caveat.** The bootstrap treats leave-one-task-out targets as independent, although they share sources.
11. **Agent permissions.** The agent that ran the test was blocked from writing this file; its content was transcribed from the agent's report.

## Pooled over all five held-out tables (exploratory; `runs/results/heldout_pooled/`)

Equal-weight mean over H1, H2, H3, K and C, with a stratified target bootstrap.

| Pair | Pooled d [95 % CI] |
|---|---|
| v3 − CGP | +0.24 [−0.07, +0.56] |
| v3 − RGPE | −1.08 [−1.58, −0.58] |
| v3 − MTGP | −1.34 [−2.07, −0.64] |
| v3 − uniform | −0.92 [−1.37, −0.51] |
| CGP − RGPE | −1.32 [−1.85, −0.80] |
| CGP − MTGP | −1.58 [−2.32, −0.94] |
| CGP − uniform | −1.16 [−1.66, −0.71] |

Learned feature-structured transfer, whether ARC-GP or the contextual GP with ARC-GP's attribute and similarity kernels, beats task-level similarity transfer and pooling on held-out tables. ARC-GP's per-term structure and decision weights add nothing over one learned context kernel.

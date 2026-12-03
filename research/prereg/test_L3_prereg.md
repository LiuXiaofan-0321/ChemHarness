# Pre-registration: test L3, the final look of a group-sequential static test

*Written 2026-12-03, before any L3 data file is on this machine. Pushed before any download.*

**What is frozen.** ARC-GP, the contextual GP and all arms are frozen exactly as in tests L and L2: `chemharness/arcgp.py`, `scripts/arcgp/*`, `scripts/test_L/*`, and the `scripts/test_L2/` adapters. New code may only load tables, compute attributes and build questions.

## 1. Why, and what was already seen

The claim under test is ARC-GP (all sources) − LLM-retrieval > 0 in setting Z, the question of L-P1. It has been looked at twice:

| Look | Tables | Result |
|---|---|---|
| 1 | test L: H1, H2, H3, K, C | +8.5 / +7.7 / +5.7 points; Holm p 0.069 / 0.095 / 0.133; failed |
| 2 | test L2: S, R, B, A | +9.4 / +6.4 / +4.1 points; held on 1 of 3; failed. Nine-table pooled (secondary): significant on 2 of 3 |

This is the **third and final look**. Its primary test therefore uses a stricter level: two-sided **α = 0.01** per backbone (Holm over three backbones at family level 0.01). This is more conservative than splitting 0.05 equally across three looks (0.0167).

**No further look will be run, whatever the result.**

## 2. Candidate tables (ORD, CC-BY-SA-4.0; only names and descriptions have been read)

| id | Name in ORD | Reactions |
|---|---|---|
| `ord_dataset-a12fa15d…` | Fig 7 data from Golden paper (3-(1-chloroethyl)pyridine with a range of nucleophiles) | 288 |
| `ord_dataset-eeba974d…` | HTE Suzuki coupling dataset (JACS 2022, Figure 2) | 376 |
| `ord_dataset-10b940e7…` | Imidazopyridines dataset (3-component reaction) | 384 |
| `ord_dataset-ac784568…` | Nano CN Photochemistry Informers Library | 1,728 |
| `ord_dataset-3b5db90e…` | Ni-catalysed Suzuki–Miyaura (aryl chlorides × boronic acids × phosphine ligands) | 450 |
| `ord_dataset-cbcc4048…` | Pd-catalysed Buchwald–Hartwig C–N (precatalysts, ligands, bases) | 288 |
| `ord_dataset-d319c2a2…` | Pd CN Coupling Informer Library | 264 |

The full ids are taken from the ORD listing at download time.

## 3. Inclusion rules (fixed now; applied outcome-blind)

A candidate enters L3 only if all of these hold:
1. **Tasks.** At least **8 tasks** (varying substrates or substrate pairs) share one condition grid of at least **12 cells**.
2. **Completeness.** Each kept task has at least 90% of the cells (the L2 greedy cell-dropping rule, with minimum 8 tasks).
3. **Outcome.** The outcome is non-negative (yield, conversion or area ratio).
4. **No overlap.** The table is not a re-cut of a table already used: T1–T5, H1–H3, K, C, S, R, B or A.

Tasks with a constant outcome are dropped at the run step.

**Everything else as in L2 §4:**
- grid construction and imputation;
- attribute rules: RDKit, two to four binary or ternary attributes of the varying substrate. The rules are fixed per table in the addendum before outcomes are read, from the same feature families as L2: reacting-group class, aromatic/heteroaromatic, ortho or α-substitution, partner identity class;
- Morgan Tanimoto similarity;
- options, settings Z and R, arms, prompts, backbones (GLM-4.5-Air, GLM-4.7, GPT-6-Luna), and seed 20261206.

If fewer than two candidates qualify, L3 adds no tables. The primary test is then computed on the tables of L and L2 alone, at α = 0.01. That test was already computed as a secondary at α = 0.05; it is reported, and decides nothing new.

## 4. Hypotheses

**Primary (L3-P1).** Combined over **all** qualifying tables of L, L2 and L3:
- the statistic is ARC-GP (all sources) − LLM-retrieval in setting Z, with equal weight per table;
- inference is a stratified target bootstrap (4,000 resamples, seed 20261206), two-sided;
- Holm correction over the three backbones at **α = 0.01**;
- L3-P1 holds if it holds on at least 2 of 3 backbones.

**Secondary.**
- L3-P1 on the L3 tables alone.
- The same test in setting R.
- The similarity-gap contrast, combined and on L3 alone.
- Accuracy in the similarity-misleads stratum.
- Per-table results.

## 5. Decision for the paper (pre-declared)

**If L3-P1 holds:** the paper states that ARC-GP's static advantage over LLMs given similar cases is established on held-out tables. The statement is made at the combined level, with the three looks and the α correction disclosed.

**Otherwise:** the paper keeps "consistent in direction, not established". No further test will be run.

## 6. Order of operations

The order is as in L2, each step pushed before the next:
1. download and record sha256;
2. outcome-blind metadata and addendum, with inclusion decisions;
3. questions and manifest;
4. run every arm once;
5. combined analysis.

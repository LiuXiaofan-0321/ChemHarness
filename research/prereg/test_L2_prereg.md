# Pre-registration: test L2, a prospective replication of test L on four unseen public tables

*Written 2026-12-03, before any of the four data files below is on this machine. Pushed to the public repository before any download.*

**What is frozen.**
- Code: ARC-GP, the contextual GP and the test-L arms are frozen at commit 7bd377b: `chemharness/arcgp.py`, `scripts/arcgp/*`, `scripts/test_L/*`.
- No setting of any arm may change.
- New code may only load the tables, compute attributes and adapt the question builder.

## 1. Why

In test L (`similarity_vs_structure_prereg.md` §L), the primary test L-P1 failed after Holm correction:
- ARC-GP minus LLM-retrieval was +8.5, +7.7 and +5.7 points;
- the Holm p-values were 0.069, 0.095 and 0.133.

The similarity-dependence test L-P2 held on all three backbones. The pre-declared decision rule tied the paper's diagnosis framing to L-P1, and the paper (v8) departs from that rule with a disclosure.

L2 asks the L-P1 question again, prospectively, on tables no one in this project has seen. Its result decides the framing (§6).

## 2. Data (downloaded after this file is pushed; only public sources)

| Name | Source | Expected design (from metadata only) | Outcome |
|---|---|---|---|
| **S: Cernak Suzuki informer** | ORD `ord_dataset-3b8a2ef300e145468579027f206a3ac8` (CC-BY-SA-4.0), via the ord-data GitHub repository | 12 aryl halides × 10 boron reagents = 120 tasks × 12 conditions | yield or LC-MS area as recorded |
| **R: Cernak reductive amination** | ORD `ord_dataset-2be11f57f3304e678ea8469baf6dd1bc` (CC-BY-SA-4.0); the "optimisation" subset only | 16 carbonyl compounds × 48 conditions | as recorded |
| **B: Nippa late-stage borylation** | GitHub `ETHmodlab/lsfml`, `lsfml/data/experimental_rxndata.csv` (MIT) | 40 substrates × 24 conditions (ligand 6 × solvent 4) | LC-MS yield (not the binary label) |
| **A: AIChemEco amide coupling** | ORD `ord_dataset-47eaacc46c3a4487bbdf99adb1a15e41` (CC-BY-SA-4.0) | 632 amine–acid pairs × 95 conditions, partly filled | yield as recorded |

**Excluded in advance.** The Nie photo-organocatalysis table: its outcome is ee, which can be negative, and only 10 tasks share the grid.

## 3. Order of operations

1. Download the files into `data/raw/l2/` (gitignored, one sub-directory per source), record their sha256, commit and push.
2. A metadata-only loader reports factors, levels, tasks, completeness and attributes, and no outcome value or statistic. Apply §4 and write an addendum (`research/prereg/test_L2_addendum.md`); commit and push.
3. Write a sha256 manifest of code, data, questions, this file and the addendum; commit and push.
4. Run every arm once. API errors are retried; prompts are never changed.
5. Report every number.

## 4. Design rules

**Tasks.** One task per varying substrate (S: a halide–boron pair; R: a carbonyl; B: a substrate; A: an amine–acid pair).

**Grid.**
- If the condition cells form a complete factorial of at least 2 factors, the factors are used. Otherwise each distinct condition is a level of one factor, "condition".
- *Completeness.* A task is kept if at least 90% of the grid's cells are measured. Missing cells are imputed additively, as in the development tables. Replicates are averaged.
- If fewer than 30 tasks qualify (S, B, A) or fewer than 12 (R), cells are dropped greedily: the cell measured for the fewest tasks goes first. This continues until enough tasks qualify, keeping at least 12 cells. If that fails, the table is dropped.
- Tasks with a constant outcome are dropped.

**Size cap.** If more than 120 tasks qualify, a fixed random subset of 120 is used, for both targets and sources (seed 20261205).

**Attributes** (RDKit, on the varying substrates, by these rules only; constant attributes are dropped):
- *S:* halide type (Cl / Br / I / other); heteroaryl halide (the ring holding the C–X carbon contains N, O or S); boron species (boronic acid or boronate ester); the boron-bearing ring is heteroaromatic.
- *R:* aldehyde or ketone; carbonyl carbon bonded to an aromatic atom; α-branched (the carbon α to the carbonyl bears at least 2 carbon substituents).
- *B:* contains an aromatic N; contains an aromatic O or S; number of aromatic rings (1, 2, ≥3).
- *A:* acid carbon class (aromatic or aliphatic); α-branched acid; amine class (primary or secondary); aniline (N bonded to an aromatic carbon).

**Similarity.** Morgan Tanimoto (radius 2, 2,048 bits) of the varying substrate. For two-component tasks (S, A), the mean over the components.

**Questions and arms.** As in test L, unchanged:
- options are every cell if N ≤ 24, otherwise 24 cells by the test-L rule;
- "correct" means within 95% of the target's maximum;
- settings Z and R;
- retrieval of the top 3 sources by similarity;
- arms: LLM-knowledge, LLM-retrieval, NN-copy, kNN-mean, ARC-GP (all sources), ARC-GP (3 sources), contextual GP;
- prompts rendered by the test-L renderer, with each table's reaction description.

**Backbones.** GLM-4.5-Air, GLM-4.7 and GPT-6-Luna, with the same settings as test L.

## 5. Hypotheses

**Primary L2-P1.** ARC-GP (all sources) minus LLM-retrieval > 0 in setting Z, pooled with equal weight over the L2 tables. Stratified target bootstrap (4,000 resamples, seed 20261205), two-sided, Holm over the three backbones.

**Secondary.**
- L2-P2, the similarity-gap difference, as in test L.
- L2-P1 in setting R.
- Per-table results, copy rates, relative response, and ARC-GP (3 sources) minus LLM-retrieval.
- Pooled over all nine tables of test L and L2, with equal table weight: L-P1 and L-P2.

## 6. Decision for the paper (pre-declared)

**If L2-P1 holds (Holm p < 0.05) on at least 2 of 3 backbones:**
- the static advantage beyond the benchmark is established by a prospective replication;
- the paper keeps its v8 framing ("LLMs answer by similarity; learning relatedness in effect space helps"), now consistent with the original rule;
- the v8 disclosure is replaced by a report of L and L2.

**Otherwise, the original rule's third branch applies strictly:**
- The title and abstract do not present "LLMs answer by similarity" as the paper's thesis.
- The familiarity and similarity-dependence results are reported as findings in the body.
- The remedy is claimed only on RxnOptBench and in sequential optimisation.
- The static result beyond the benchmark is reported as not established.

## 7. Disclosures

- The protocol was written after test L's results were seen.
- Only ORD and GitHub metadata of the four tables has been read (`runs/results/arcgp/datasets_candidates.md`).
- The assistant (Claude) wrote this protocol and downloads the public files under the user's standing instruction to download public GitHub data.

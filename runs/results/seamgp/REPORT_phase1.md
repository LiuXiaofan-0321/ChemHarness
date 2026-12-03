# SEAM-GP phase 1 report

**Verdict: negative.** All six pre-registered gates (G1–G6) failed. Phase 2 (holdouts) was **not run**: no freeze manifest was written and no holdout data was read. Following the spec's fallback B, the main method stays ARC-GP v3 (decision-focused generalised-Bayes weights on the v3 member set). The continuous task-metric family goes to the appendix as a negative result on learnability.

Detailed tables are in `phase1.md` and `phase1.json`. The pre-registration is in `config_log.jsonl` (entry `preregistration`, written before the run). The static meta-split results are in `static.md` and `static.json`.

## Implementation (`chemharness/seamgp.py`)

The module contains:
- the CND distance dictionary and per-term task kernels;
- Stage A: penalised evidence plus Laplace candidates, with the A3 hierarchy (m_table, ω);
- Stage B: the Gibbs posterior π_s·Z^λ·e^{−ηL}, with λ ∈ {0, ¼, ½, 1} chosen by nested LOSO;
- Stage D: a leave-one-table-out meta-prior;
- the effect-heredity prior;
- the zero-source `StructurePlan`;
- all corners as presets.

**Corner checks**
- The v3 corner reproduces `dev_v3.json` seed for seed on 138/138 targets, with an identical loss table.
- `v3_evidence` and `shared_support` match the stored rows.
- The contextual-GP corner matches to 5e-14, and its zero-shot walk agrees on 138/138 targets.
- The RGPE corner was tested structurally only, because it is a different model and cannot be aligned to the stored rows.

**Tests:** 25 new tests; 99 pass across the whole suite.

**Decisions where the spec left a choice**
- The relevance prior is centred at the class total, m_g = m_class − log n_c. With a centre of 0 the kernel collapses to the identity.
- Analysis definitions were logged before the run.

## Development leave-one-task-out (138 targets; lower is better)

Pooled differences are SEAM-GP (WAHL) minus the comparator, with table-cluster CIs.

| comparator | d | 95 % CI |
|---|---|---|
| ARC-GP v3 | +0.14 | [−0.37, +0.60] |
| contextual GP | −0.36 | [−1.76, +0.07] |
| RGPE | −0.82 | [−3.04, −0.15] |
| MTGP | −1.01 | [−3.68, −0.29] |
| best heuristic (post hoc) | +0.24 | [+0.06, +0.84] |

SEAM minus v3, per table: T1 +0.92, T2 +0.73, T3 −1.70 (n.s.), T4 +0.30, T5 +0.05.

## Shapley split of SEAM-GP minus v3_evidence (2^4, exact)

| factor | T1 | pooled |
|---|---|---|
| W decision weights | −2.07 [−3.34, −1.04] | −0.19 |
| H hierarchy | −1.01 [−2.14, −0.19] | −0.15 |
| A continuous members | +0.46 | +0.10 |
| L learned λ | +0.29 | +0.02 |
| total | −2.33 | −0.22 |

## Learnability

- The learnability index Λ_e is about 0 for every context mode on every term (Λ_active ≤ 0.36).
- The one-parameter pool model has Λ between 1 and 238.
- So continuous relevance parameters are not identifiable with C = 9–63 source tasks, and λ mostly selects 0.

## Gates

- **G1 fail.**
  - Pooled −0.21 against the −1.0 threshold. Note that v3 itself is only −0.36 relative to v3_evidence, so the threshold was out of reach even for v3.
  - Fallback A (v3 member set with SEAM Stage B): −0.24, also a fail.
  - A post hoc refit diagnostic (λ = 0) brings T1 from 3.33 to 2.33, below v3's 2.67. Pooled over the five tables, refit − v3 is −0.02 [−1.06, +0.38], so leakage from fixed θ explains only part of the gap.
- **G2 fail → fallback B.**
  - v3 member set with SEAM Stage B minus v3: 0.00.
  - The hierarchy helps only the continuous members (flat − hierarchical +0.30 [+0.07, +0.94]).
- **G3 fail.** MAP vs mixture differs by +0.05, so Proposition 3 is dropped from the main text.
- **G4 neither.** Shared support is +3.83 worse on T1, but with Λ ≈ 0 this cannot be attributed to routing.
- **G5 fail.** No cell reaches Λ ≥ 10. Coverage is 0.80–0.86 and split-half agreement is 0.45. Only the proper-score item passes (3 of 5 tables).
- **G6 fail.**
  - On 71 crossed test questions, SEAM-GP (C = 0, no LLM) is 3.8 points below the hand rule (p = 0.80), and the decision prior is 2.8 points below the evidence prior.
  - On single-factor questions it is 4–8 points above the re-tuned ARC-GP-static, but still below the hand rule and DSD.

## Conclusion

The learning upgrade adds nothing measurable:
- The useful component, decision-focused structure weights, is already in v3.
- The continuous relevance family cannot be learned from 9–63 tasks.

The paper's method remains ARC-GP v3. The learnability index is reported as an explanation of why richer task metrics do not pay off at this scale.

## Deviations (disclosed)

- Fingerprint principal coordinates were computed from development tasks only, so holdouts were not touched.
- In the static setting, measured rows were not pooled across questions. Another question's measured row can be this question's answer, so pooling would leak.
- SEAM-DF was not implemented.
- `scripts/seamgp/common.py` was renamed to `seamcommon.py` during the development run to fix a module-name clash. Only imports changed; this is logged.

Static per-question records are in `runs/seam_static/` (gitignored). Committed static results contain only aggregates.

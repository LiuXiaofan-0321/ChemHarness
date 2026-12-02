# Algorithm brainstorm: shared context (2026-12-02)

## Goal

Design a novel ML algorithm that meets the ICML 2027 main-track bar for algorithmic novelty and empirical strength. The deadline is 2027-01-22, about 7 weeks away. Hardware is CPU only.

The current system was judged too simple. It is a collection of heuristics: per-factor routing of main effects, a design-centre rule, and leave-one-out gates. The application framework ("harness") stays, but only as the place where the algorithm is applied. The algorithm is the contribution. Results are the final judge.

## Problem setting

### Sequential setting
- There is a family of related **campaigns** (tasks).
- Campaign c optimises an unknown response y_c(x) over a discrete design space x = (x¹, …, x^m).
  - There are m = 1–4 categorical **factors**, each with 2–22 levels.
  - The grid has 20–308 points.
- Campaigns differ by a **context** z_c, which describes the material that varies between campaigns. It has three parts:
  - categorical attributes a₁…a_K, with K = 2–5 per table;
  - a fingerprint vector;
  - a short text.
- Completed (source) campaigns are fully measured.
- The target campaign starts with no data and has a budget of 20 sequential evaluations (8 on small tables).
- Metric: the number of evaluations needed to reach 95% of the target's maximum. Evaluation is leave-one-campaign-out.

There are five public tables, with campaigns × grid points as follows:

| Table | Campaigns × grid points |
|---|---|
| T1 | 12 × 308 (3 factors) |
| T2 | 15 × 264 |
| T3 | 10 × 96 |
| T4 | 37 × 20 |
| T5 | 64 × 24 |

### Static setting (RxnOptBench)
- There are 1,160 multiple-choice questions.
- Each question has 2–10 candidate design points from a published table, plus 2–5 measured rows from the same table.
- The task is to pick the best candidate. Accuracy is the metric.

### Side information
An LLM can propose structural hypotheses:
- for each factor, which context attribute governs whether its effects transfer between campaigns (its "role");
- which factors interact;
- which identities are equivalent.

The LLM's numeric value predictions are poor.

## What we already know (all reusable; no re-runs needed)

### Factor-level routing
For each factor f, borrow f's main-effect profile only from source campaigns that share the attribute r(f). This beats global similarity weighting by a large margin on T1, measured as evaluations to 95%:

| Method | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| Uniform | 10.1 | 7.0 | 9.4 | 2.7 | 3.3 |
| Global Tanimoto similarity | 9.2 | 4.9 | 8.1 | 2.8 | 3.1 |
| Data-learned routing (attribute chosen per factor by leave-one-campaign-out) | 3.4 | 7.3 | 8.4 | 2.8 | 3.1 |
| Correct-role routing | 2.9 | 4.9 | 10.2 | 2.5 | 3.0 |

- **T2:** routing ties with similarity.
- **T3:** factor interactions carry 28–39% of variance, so main-effect transfer fails there, and whole-condition transfer helps (9.4 vs 14.4, not significant).
- **T4 and T5:** at the floor.

### Role hypotheses from textbooks or LLMs
- They are correct for 6–7 of 9 factors on familiar tables.
- They are correct for 1–3 of 3 factors on new tables, but never for the strongest attribute.

### Transfer-kernel regression
For the main T1 factor, agreement between campaign pairs rises with a shared role attribute (+0.68 [0.18, 1.19]) but not with fingerprint similarity. Elsewhere the regression is weak.

### Gates
A per-factor "structure gate" accepts a routing only if it predicts held-out campaigns at least as well as a flat fallback. It prevents harm but adds no gain.

A transfer-form gate chooses between main effects, whole condition, and a hybrid.

### Static setting results
| Method | Accuracy (single / all) |
|---|---|
| Model-free level / design-centre rule | 0.604 / 0.387 |
| Model-free rule + LLM prior as tie-breaker and fallback | +2.5 to +5.9 points over the rule |
| Solution memories (ChemAgent-like: store the model's own self-verified answers) | about 10 points below the rule + LLM, on 2 of 3 backbones; tie on the strongest |

### Theory so far, all elementary
- **Prop. 1:** self-verified memory has zero conditional mutual information with outcomes.
- **Prop. 2:** a Hedge no-harm bound.
- **Prop. 3:** with factor-specific role attributes, any single global weighting has an irreducible bias, while per-factor routing is consistent.
- **Prop. 4:** in one-factor-at-a-time tables the design centre is the unique max-overlap point.

### Baselines
- RGPE and a multi-task GP (ICM) are being added now.
- Literature to beat or position against includes:
  - FSBO (Wistuba & Grabocka 2021), ABLR (Perrone et al. 2018), MetaBO, HyperBO;
  - transfer GPs, multi-task BO (Swersky 2013);
  - LLAMBO, GOLLuM;
  - SciSelect-Gym, MEMIG;
  - invariant causal prediction;
  - hierarchical Bayesian and mixture-of-experts transfer.

## Constraints for any proposal

- Evaluate on the five tables above, plus the static benchmark if relevant.
- CPU only. Implementation must fit in about 2 weeks by one engineer.
- Must include a theorem worth stating, e.g. identifiability, posterior consistency, regret, or a safety / no-negative-transfer guarantee.
- Must have a credible reason to beat RGPE, multi-task GP, and FSBO-style baselines on these data.
- Honest risk assessment: what would make it fail on T2/T3?
- Write in ML terms. Keep domain description minimal.

# Brief for the learning upgrade of ARC-GP (pure ML terms)

## Setting

- A family of related **tasks** (campaigns).
- Each task c measures a response y_c(x) on a categorical full-factorial grid x = (x¹, …, x^m):
  - m = 1–3 factors;
  - each factor has 2–22 levels;
  - the grid has 20–308 cells.
- Each task has a **context**:
  - a few categorical attributes;
  - a continuous descriptor vector (a 2048-bit fingerprint for every task; 10–30 real-valued descriptors for some tables).
- Completed source tasks are fully measured.
- A new target task starts empty. The metric is the number of evaluations needed to reach 95% of the target's maximum (budget 8–20), with leave-one-task-out evaluation.
- There are 8 such tables:
  - 5 development tables, T1–T5, with 10–64 tasks each;
  - 3 frozen holdout tables, H1–H3.
- A second, **static** setting has 1,160 questions from 235 independent sources. Each question offers 2–10 candidate cells from one table, plus 2–5 measured cells of that table, and asks for the best candidate. There are no source tasks inside a question. The 235 sources are themselves a large population of small tables, so they can be used for meta-learning across sources: fit on early sources, test on later ones.

## Current method: ARC-GP (implemented)

- **Kernel.** Over (task, cell): k((c,x),(c',x')) = Σ_e K_e(c,c') P_e(x,x'), with one term e per ANOVA component (main effects, pairs, remainder).
- **Per-term task covariance.** K_e = s_e²(π₀·11ᵀ + Σ_{b∈S_e} π_b G_b + π_I·I), over a dictionary of task kernels: universal, attribute-match per attribute, a similarity kernel on the fingerprint, and identity.
- **Support.** S_e is a discrete latent subset (the "additive support lattice").
- **Source side.**
  - Closed-form evidence: levels act as replicates.
  - Structures are weighted by a generalised-Bayes posterior on a leave-one-source-out decision loss.
- **Target side.** Prequential reweighting, then EI.
- **LLM prior.** An optional LLM "role vote" prior tilts the support prior.
- **Corners.** Hand-designed heuristics are exact corners of this model, and so is a zero-source version for the static setting.

## Results so far (honest)

- **Theory.** Identifiability from sources is confirmed on synthetic worlds; the error rate follows the predicted levels × tasks scaling.
- **Development tables.**
  - On T1, ARC-GP beats single-shared-kernel transfer BO: −7 steps vs RGPE and MTGP, −3.7 vs a contextual GP.
  - It ties elsewhere.
  - It matches the best hand-designed heuristic without being told which one that is.
- **Holdouts.**
  - It beats RGPE on H1 (−1.39, Holm p = 0.015).
  - It ties a contextual GP and the pre-selected heuristic.
- **Negative findings.**
  - The LLM prior gives no measurable benefit with few sources: attribute kernels are not identifiable from ≤2 sources.
  - The zero-source static model does not beat the hand rule it contains.
  - A primary heterogeneity index did not predict the gains. A post hoc variant that includes per-term "no-transfer" share did predict them (exploratory).
- **Open ablation.** It is not yet known whether per-term routing carries the gain, i.e. ARC-GP with one shared support for all terms. That ablation is running.
- **Data observation.** The evidence prefers additive combinations of attributes, or the fingerprint similarity, over any single attribute. Interaction terms carry 28–39% of variance on one table and do not transfer.

## The ask (from the authors)

1. Every task in the paper must use one method: sequential tables and the static setting.
2. The method must be learning-centred, at the depth of strong ICML transfer/meta-BO papers (FSBO, HyperBO, ABLR, RGPE, MetaBO, deep-kernel and task-embedding work). It should not select among hand-defined categories.
3. The scientific question is general: *are condition effects separable?* That is, how much of each factor's effect is independent of the other factors (main effect vs interaction), and of the task (transferable vs task-specific)? Does the task-dependent part depend on the whole context or on a few local features?

## Constraints

- CPU only.
- About 2 weeks of implementation for one engineer.
- Reuse ARC-GP's code paths.
- Every learned component must be validated by leave-one-task-out on the development tables, then frozen and run once on holdouts.
- Small data: 10–64 tasks per table; 235 static sources.

# D. LLMs as generators of testable structural hypotheses

Lens: the language model is a **proposal distribution over discrete transfer programs**; completed campaigns and the
target's own observations supply an **exact likelihood**; inference is Bayesian model averaging over programs with a
null program always present. The LLM never supplies a number. Written 2026-12-02 against `CONTEXT.md`,
`chemharness/{structure,trust,interaction,memory,harness}.py`, `scripts/mech_role/*` and `runs/results/mech_role/`.

One deep algorithm (PACT, Section 2) and one extension that reuses all of its machinery (closed-loop refinement with
active discrimination, Section 3). Section 1 restates the problem in ML terms and records a one-hour numerical probe
that grounds the predictions. Section 4 is the honest risk assessment.

---

## 1. The problem as ML, and what the data already say

### 1.1 Setting

- Tasks (campaigns) c = 1..C share a finite design grid X = ∏_{f=1}^m L_f, m ≤ 4 factors, |L_f| = 2–22, |X| = 20–308.
- Each task has a context z_c: K = 2–5 categorical attributes a_c ∈ A_1 × … × A_K, a fingerprint, a short text.
- Sources are completely observed on the grid; the target starts empty, 20 (or 8) sequential evaluations, metric = steps
  to 95 % of the target maximum, leave-one-task-out.
- Side information: an LLM can emit *structure* (per factor, which attribute governs transfer; which factor pairs
  interact; which levels/contexts are equivalent). Its value predictions are known to be useless here.

### 1.2 What the existing results mean in model terms

| Observation (CONTEXT.md / mech_role REPORT) | Reading |
|---|---|
| Per-factor attribute routing beats any single global source weighting on T1 (2.9 vs 9.2) | Task relatedness is **component-specific**: the coregionalisation of the ligand main effect is indexed by one attribute, that of the base by another. A single task kernel (RGPE weights, ICM matrix B, Tanimoto) is biased (Prop. 3). |
| Data-learned routing works on T1 (3.4) but hurts on T2 (7.3 vs 7.0 uniform) | Hard masking with a `gain > 0` threshold has no Occam penalty and no soft fallback: on T2 most transfer is global (mean r 0.64–0.74) and masking 2/3 of the sources costs more than the tiny group effect gains. A variance-component model fixes both. |
| T3: interactions carry 28–39 % of variance; whole-condition transfer helps (9.4 vs 14.4) | The hypothesis space must include interaction and residual components with their own task kernels; "main / pairs / full / hybrid" are points in that space, not separate methods. |
| LLM roles correct 6–7/9 on familiar tables, 1–3/3 on new tables, never for the strongest attribute | The LLM is a **noisy proposal** with accuracy a ≈ 0.4–0.7 over a hypothesis set of size M = 3–6. It must be *calibrated* and *testable*, not trusted. |
| Gates prevent harm but add nothing | Gates are crude plug-in Bayes factors (LOO correlation ≥ fallback). The exact marginal likelihood gives graded evidence, soft weights and a principled prior-vs-data trade-off. |

### 1.3 One-hour probe: do exact Bayes factors see the structure? (`bf_probe.py`, scratchpad)

Script: `/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/bf_probe.py`
(reads the five tables through `scripts/mech_role/tables.py`; no LLM; not a result for the paper, only a feasibility check).

Model for one factor f: the C × |L_f| matrix B̂_f of per-campaign main-effect vectors (relative scale, centred) is
N(0, T_r ⊗ I), T_r = v (π_0 11ᵀ + π_1 G_r + π_2 I), G_r(c,c') = 1[same value of attribute r]; r = ∅ (global) has π_1 = 0.
v integrated under Jeffreys (Student-t marginal), (π_0, π_1, π_2) averaged over a 55-point simplex grid (uniform prior).
Log Bayes factor vs ∅, and posterior with a uniform prior over {∅} ∪ attributes:

| Table | Factor | log BF per attribute (vs global) | posterior | nats / campaign (prequential slope) |
|---|---|---|---|---|
| T1 Suzuki | ligand | leaving_group **+10.5**, boron +0.5 | 1.00 on leaving_group | +0.87 |
| T1 | base | leaving −1.5, boron_species **+10.9** | 1.00 on boron_species | +0.91 |
| T1 | solvent | leaving −1.2, boron_species **+5.2** | 0.99 on boron_species | +0.44 |
| T2 BH | ligand | halogen **+3.2**, arene −1.1, ring −0.6 | 0.93 on halogen | +0.21 |
| T2 | base | halogen +2.5, arene −0.1, ring −0.1 | 0.82 on halogen | +0.17 |
| T2 | additive | halogen **+23.6**, arene −1.7, ring −1.7 | 1.00 on halogen (LLM/textbook said ring) | +1.57 |
| T3 Amide | activator | −1.5 / −1.3 / −1.1 | 0.54 on global, rest spread | −0.11 |
| T3 | base | −0.7 / −0.0 / +0.5 | ≈ uniform | +0.05 |
| T3 | solvent | −0.7 / −1.0 / −0.5 | ≈ uniform | −0.05 |
| T4 Deoxyf | fluoride | degree +8.3, activation +7.4, cyclic **+19.0** | 1.00 on cyclic | +0.51 |
| T4 | base | degree **+27.4**, activation +1.7, cyclic +13.5 | 1.00 on degree (LLMs said none/activation) | +0.74 |
| T5 Aryl | ligand | imidazole +14.3, imid_c2 −1.7, aryl_bromide **+123.5**, class +70.2 | 1.00 on aryl_bromide (2 of 3 LLMs said imid_c2) | +1.93 |

Prequential growth of the winning log BF on T1 ligand: 0.9 (3 campaigns), 1.1 (4), 3.6 (6), 5.9 (8), 10.5 (12).
Three consequences used below:

1. The exact evidence recovers the known structure where it exists and stays flat (≈ uniform posterior) on T3
   instead of over-splitting. Occam works without a gate.
2. The **identification rate Δ is 0.2–0.9 nats per completed campaign** on the tables where structure exists. A prior
   worth log 4 ≈ 1.4 nats (Theorem 1) therefore decides the structure for the first ≈ 2–5 completed campaigns and is
   irrelevant after ≈ 8. This is the regime in which the LLM is essential, and it is exactly the regime the current
   leave-one-out protocol (9–63 sources) never tests.
3. Identification ≠ optimisation gain. T4/T5 have decisive structure but are at the metric floor (10–12 % of grid
   points are within 95 % of the max). Gains require identifiable structure *and* a hard target *and* few sources.

---

## 2. Algorithm 1 — PACT: Program-Averaged Contextual Transfer

(name provisional)

### 2.1 Core idea and math sketch

**Idea.** Model all campaigns jointly with an additive multi-task GP whose *every component* (each factor's main
effect, each pair interaction, the residual) has its own task kernel, and whose task kernels are indexed by a discrete
**program** S: which partition of the campaign set each component's effects are exchangeable within (given attribute,
LLM-constructed attribute, or none), which pairs transfer, and which levels are equivalent. The LLM proposes a
distribution over programs; a calibrated trust parameter mixes it with the uniform prior; the sources' complete data
give a posterior over programs that **factorises exactly across components** (closed form, Kronecker Gaussians); the
target's own observations update the program posterior online; acquisition is EI (or Thompson sampling) under the
program-averaged predictive. Hard routing, uniform transfer and the "full/hybrid" forms are single programs with fixed
variance ratios, so the existing heuristics are plug-in approximations of PACT; the gates are crude Bayes factors.

**Model.** Relative, centred outcome z_c(x) = y_c(x)/max y_c − mean. ANOVA decomposition on the grid:

z_c(x) = Σ_f β_{f,c}(x_f) + Σ_{f<g} γ_{fg,c}(x_f, x_g) + ξ_c(x), with sum-to-zero constraints (orthogonal subspaces).

Program S = ( {r_f}_f , {q_fg}_{f<g} , q_ξ , {π_f}_f ):

- r_f ∈ R_f = {∅} ∪ {given attributes} ∪ {LLM-constructed partitions of the campaign set} — the campaign partition
  within which factor f's main effects are exchangeable (∅ = one group, i.e. global transfer).
- q_fg ∈ Q_fg = {off, ∅, r_f, r_g, r_f ∧ r_g, LLM-declared} — task structure of the pair interaction table.
- q_ξ ∈ {off, ∅, partition, Tanimoto^γ} — task structure of the residual (this is "whole-condition" transfer).
- π_f ∈ Π_f = {identity} ∪ {LLM level classes} — level kernel K_f(l,l') = (1−ω) 1[l=l'] + ω 1[π_f(l)=π_f(l')],
  centred within the component subspace.

Component prior, e.g. for factor f with hypothesis r = r_f: stack the campaign vectors into B_f (C × |L_f|),

vec(B_f) ~ N( 0, T_f ⊗ K̃_f ),  T_f(c,c') = v_f [ π_0 + π_1 1[G_r(c)=G_r(c')] + π_2 1[c=c'] ],

(π_0,π_1,π_2) on the simplex (π_1 ≡ 0 if r = ∅), uniform prior on a grid; v_f with Jeffreys prior → Student-t
marginal in closed form. Interactions and residual: the same form with Kronecker level kernels. Measurement noise is
absorbed into the campaign-specific term π_2 (no replicates on these grids, so ξ and noise are confounded anyway).

**Exact source posterior.** On complete balanced grids the ANOVA projections are sufficient and independent, so

p(S | D_src) ∝ p(S) · ∏_f p(B̂_f | r_f, π_f) · ∏_{f<g} p(Γ̂_fg | q_fg, π_f, π_g) · p(Ξ̂ | q_ξ),

and with a product prior the posterior factorises: each component's hypotheses are scored independently by a
Kronecker Student-t marginal likelihood (O(C³ + |L|³) per hypothesis per grid point; microseconds). |R_f| ≤ 8,
|Q_fg| ≤ 7, so the full program space is a few thousand programs at most and is enumerated.

**Zero-shot target row.** Given S, the target's row of every task kernel is fixed by its attributes (no free
parameter). The transferred component for the target is the BLUP

m_{f,t} = Σ_c w_{f,c} B̂_{f,c},  w_f = T_f(t,·) (T_f(·,·))^{-1},  V_{f,t} = [T_f(t,t) − T_f(t,·) T_f^{-1} T_f(·,t)] K̃_f.

Same-group sources get weight ∝ π_0 + π_1, other-group sources ∝ π_0, shrunk by π_2: this *is* attribute routing
when π_0 → 0 and uniform transfer when π_1 → 0, and it interpolates continuously between them with ratios fitted by
evidence. A wrong partition hypothesis is self-limiting: its fitted π_1 ≈ 0 makes it predict like the global one.

**Online program update from target data.** The target function on the grid under S is f_t ~ N(m_S, Σ_S) with
m_S = Σ components, Σ_S = Σ expanded V's (n × n, n ≤ 308). Observations y_t(x_i) = a_t + b_t f_t(x_i) + ε_i
(target offset a_t marginalised flat; scale b_t > 0 profiled on a 1-D grid; the offset/scale is necessary because the
target maximum is unknown). Then

p(S | D_src, y_t) ∝ p(S | D_src) · p(y_t | S, D_src),

exact over the pruned product set (keep component hypotheses with source posterior ≥ 10⁻³). Because the hypothesis
set is small and shared-form, this posterior concentrates after a handful of target points, unlike RGPE's C source
weights or an ICM target row.

**Acquisition.** EI is linear in the predictive law, so EI under the mixture is Σ_S p(S|·) EI_S(x), closed form.
Alternatives: greedy on the mixture mean (the planner the existing arms use), or **structural Thompson sampling**
(S ~ p(S|·), then argmax of the posterior mean under S), which explores *between structural hypotheses* at no cost.

**LLM proposal prior and calibrated trust.** From the structure sheets (3–8 samples per backbone at T = 0.7; the 15
existing role files already give q for the roles), q_f(r) = vote share. Prior p(r_f) = ρ_f q_f(r) + (1 − ρ_f) u(r),
u uniform over R_f (which always contains ∅: the null program has prior mass ≥ (1−ρ)/|R_f|). Trust
ρ_f = σ(θ_0 + θ_1 · unanimity_f), θ fitted by maximum evidence across the *other* tables (leave-one-table-out
empirical Bayes; 2 parameters, 12 factors). Theorem 1(v) says the optimum is a function of the LLM's accuracy, so the
fitted ρ is interpretable and checkable (≈ 0.6 for unanimous votes, ≈ 0.3 for 2–1 splits is what the current
annotation table predicts).

**MDL reading.** Two-part code: L(S) = −log p(S) (the LLM shortens the code of chemically plausible programs),
L(D | S) = −log marginal likelihood. Same objective, useful for the exposition.

### 2.2 Closest published work and the precise difference

1. **RGPE (Feurer et al., 2018/22), multi-task GP / ICM (Bonilla et al., 2007; Swersky et al., 2013), contextual GP
   bandits (Krause & Ong, 2011).** All use *one* task kernel for the whole input: RGPE one weight per source learned
   from target ranks (C = 11–63 weights from ≤ 20 points), ICM one coregionalisation matrix whose target row must be
   learned from target data, Krause–Ong a fixed product kernel over context. PACT has a *separate* task kernel per
   additive component, each indexed by a discrete partition hypothesis chosen by exact evidence, and the target row is
   determined by attributes (zero-shot). Prop. 3 is the formal reason the single-kernel methods are biased on T1.
   Linear models of coregionalisation (Álvarez et al., 2012) allow component-wise B's but learn them as free matrices
   (no partitions, no proposal, infeasible at C ≈ 10).
2. **LLM-prior Bayesian optimisation with no-harm guarantees: πBO (Hvarfner et al., 2022), LLINBO (Chang et al.,
   2025), HapBO (Giroux et al., 2026), and LLM priors in reaction BO: Patel et al. (2025), TagBO (Yuan et al., 2026),
   BOLT (Zeng et al., ICLR 2026).** These inject the LLM's belief about *where the optimum is* or *which candidates
   are good* (a utility over X, warm-start points, ordinal relations among levels) and bound the damage of a bad
   belief by decay, accept/reject or a bounded multiplier. PACT injects beliefs about *the relatedness structure
   between tasks per component* (a prior over programs), lets the data test them with exact Bayes factors, and its
   no-harm statement is about evidence: a wrong structural prior costs at most log(1 + κ/(M−1)) nats (Theorem 1), not
   about acquisition. The chemistry-side works use the LLM's values (preferences, rankings), which this project has
   measured to be poor.
3. **LLM-proposed probabilistic programs scored by evidence: ModelSMC (Wahl et al., 2026), BMD (Yuh et al., 2026),
   Large Language Bayes (Domke, 2025), Automated Statistical Model Discovery (Li et al., ICML 2024), the Automatic
   Statistician kernel search (Duvenaud et al., 2013).** Same philosophy (LLM proposes, likelihood decides), but their
   hypothesis spaces are open-ended simulator/functional-form programs for one system, scored by SMC or BIC. PACT's
   program space is a finite set of partitions over tasks and levels in a multi-task model, with *exact factorised*
   marginal likelihoods, a mixture-with-uniform prior whose trust is meta-calibrated across tables, and the objective
   is sequential optimisation of a new task rather than model recovery. Invariant causal prediction (Peters et al.,
   2016) is the statistical ancestor of "a role is an invariance of factor f's effect within an attribute group".

To my knowledge no published method lets an LLM specify component-wise task relatedness of a multi-task GP, nor
quantifies the LLM structural prior in units of completed tasks. This should be re-checked before submission
(BOLT/TagBO/LLINBO/HapBO all appeared in 2025–26; the area moves fast).

### 2.3 Theorem 1 — evidence value of a structural prior

**Setting.** One component; hypothesis set R, |R| = M ≥ 2, true hypothesis r*. Completed campaigns arrive one at a
time with contexts drawn i.i.d. from a fixed distribution over attribute values. Prequential log-likelihood ratios
ℓ_{r,c} = log p(D_c | r*, D_{<c}) − log p(D_c | r, D_{<c}). Prior p_ρ = ρ q + (1−ρ) u with q the LLM proposal and u
uniform; κ := ρM/(1−ρ). N_δ(p) := the smallest C such that with probability ≥ 1−δ the posterior of r* after C
campaigns is ≥ 1−δ.

**Assumptions.** (A1, identifiability margin) E[ℓ_{r,c} | D_{<c}] ≥ Δ > 0 for every r ≠ r* and every c.
(A2, bounded increments) |ℓ_{r,c} − E[ℓ_{r,c} | D_{<c}]| ≤ b.

**Statement.** Let ε_δ := b² · 2 log(M/δ) / Δ² (a second-order term independent of the prior). Then

- (i) *uniform baseline*: N_δ(u) ≤ log((M−1)/δ)/Δ + ε_δ;
- (ii) *gain when the proposal is right* (q(r*) = 1): N_δ(p_ρ) ≤ N_δ(u) − log(1+κ)/Δ + ε_δ;
- (iii) *bounded cost when the proposal is wrong* (q(r*) = 0, any q): N_δ(p_ρ) ≤ N_δ(u) + log(1 + κ/(M−1))/Δ + ε_δ;
- (iv) *consistency for any proposal*: for ρ < 1, p(r* | D_{1:C}) → 1 almost surely;
- (v) *calibration*: if the proposal is correct with probability a and otherwise points to a uniformly random wrong
  hypothesis, E[−log p_ρ(r*)] is minimised at ρ* = (aM − 1)/(M − 1) (positive iff a > 1/M), and the expected
  campaigns saved relative to u are positive whenever
  a > log(1 + κ/(M−1)) / [log(1+κ) + log(1 + κ/(M−1))]  (= 0.40 for M = 3, 0.35 for M = 4 at ρ = ½).

At ρ = ½: gain log(M+1) nats, cost ≤ log((2M−1)/(M−1)) nats — 1.39 vs 0.92 (M = 3), 1.61 vs 0.85 (M = 4),
1.95 vs 0.79 (M = 6). The asymmetry grows with M, i.e. with the number of alternatives the proposal lets you skip; this
is why enlarging R_f with LLM-constructed partitions makes the LLM *more* valuable, not riskier.

**Proof idea.** Posterior odds of r vs r* = prior odds × exp(−Σ_c ℓ_{r,c}). Σ_c (ℓ_{r,c} − E[ℓ_{r,c} | D_{<c}]) is a
martingale with bounded increments; Azuma–Hoeffding and a union bound over the M−1 alternatives give
Σ_c ℓ_{r,c} ≥ CΔ − b√(2C log(M/δ)) for all r simultaneously with probability ≥ 1−δ. The posterior of r* exceeds 1−δ
once Σ_{r≠r*} (p(r)/p(r*)) e^{−Σℓ_{r,c}} ≤ δ/(1−δ). With the uniform prior this needs CΔ ≳ log((M−1)/δ). A right
proposal divides every alternative's prior odds by 1+κ, shifting the threshold by −log(1+κ). A wrong proposal
multiplies *one* alternative's prior odds by 1+κ and leaves M−2 untouched, so the sum becomes (M−1+κ) e^{−CΔ}: the
threshold shifts by log((M−1+κ)/(M−1)) = log(1 + κ/(M−1)). (iv): A1 plus the martingale SLLN (or Azuma +
Borel–Cantelli). (v): differentiate −a log(ρ + (1−ρ)/M) − (1−a) log((1−ρ)/M).

**Remarks.** (a) Δ is measurable: the probe gives 0.4–0.9 nats/campaign on T1, 0.2–1.6 on T2, ≈ 0 on T3, so the
theorem predicts the prior decides T1 for the first ≈ 2–4 completed campaigns and never decides T3 — a falsifiable
prediction for the stream experiment of Section 2.5. (b) In the prequential model with unknown variance ratios the
early increments are smaller than the asymptotic slope (probe: 0.9 nats after 3 campaigns vs 0.87/campaign overall),
so A1's Δ is the conservative early rate. (c) The theorem is about structure identification. It does not bound steps
to 95 %; the link to the optimisation metric is empirical (Section 2.4). A Bayesian-regret remark is available: under
program S the model is a Bayesian linear bandit with d_S = Σ_f (|L_f|−1) (+ pair cells) parameters instead of |X|,
and Thompson sampling's information-ratio bound (Russo & Van Roy, 2016) scales with d_S; this is the formal reason
structured transfer helps in the first evaluations, but I would keep it as a remark.

### 2.4 Why it should beat RGPE, multi-task GP and FSBO on these tables, with predictions

**Mechanisms.** (1) Component-specific task kernels (Prop. 3): on T1 no single source weighting serves ligand
(leaving group) and base (boron species) at once; RGPE/ICM/FSBO have one. (2) Zero-shot target row: transfer is
available before the first target observation, whereas RGPE needs ≥ 3 target points for non-uniform weights and ICM
must learn the target row; the metric is dominated by the first picks. (3) Hypothesis count: (K+1)^m programs with a
shared parametric form versus C free source weights (RGPE) or a learned embedding (FSBO, ABLR, PFN-style
meta-surrogates need hundreds of tasks; we have 10–64 and no shared continuous features). (4) Soft variance-component
weights with Occam: fixes the T2 failure of hard data routing. (5) Interactions and residual transfer inside the same
posterior: subsumes the "full/hybrid" forms that carry T3.

**Predicted steps to 95 % (leave-one-task-out; my estimates, not results).**

| Table | uniform | best existing arm | RGPE / ICM-MTGP (my guess) | PACT, uniform program prior (no LLM) | PACT + LLM prior |
|---|---|---|---|---|---|
| T1 (12 × 308) | 10.1 | 2.9 (textbook/LLM role) | 6–9 | 3.0–3.4 | **2.7–2.9** |
| T2 (15 × 264) | 7.0 | 4.9 (role = Tanimoto) | 5–7 | 4.8–5.5 | 4.5–5.0 |
| T3 (10 × 96) | 9.4 | 8.1 (Tanimoto, n.s.) | 8–10 | 8.5–9.5 | 8.5–9.5 (no gain expected) |
| T4 (37 × 20) | 2.7 | 2.5 | 2.5–3.0 | 2.5–2.7 | 2.5–2.7 (floor) |
| T5 (64 × 24) | 3.3 | 2.95 | 3.0–3.5 | 2.9–3.1 | 2.9–3.1 (floor) |

In leave-one-out, PACT's gain over the best *existing heuristic* is ≤ 0.5 steps everywhere; the margin that matters is
over RGPE/MTGP/FSBO on T1 (and probably T2), and that margin follows from Prop. 3 rather than from tuning.

**Where the LLM is essential — the stream protocol.** Campaigns complete in a random order; after k completed
campaigns the (k+1)-th is the target; report steps to 95 % and posterior mass on the data-identified structure as
functions of k, averaged over ≥ 20 orders. Predictions from Theorem 1 and the probe: at k = 2–4 on T1, data-only
PACT ≈ uniform ≈ 8–10 steps while PACT + LLM ≈ 4–6 (the role is right and worth ≈ 1.4 nats against Δk ≈ 1–2 nats
of evidence); the curves merge by k ≈ 8. On T2 the LLM's wrong additive role (ring) is overturned by k ≈ 3 (Δ = 1.6
nats/campaign) and costs < 1 campaign (Theorem 1(iii)). On T3 nothing is identified at any k and both curves sit at
the global-transfer level. This experiment is where the paper's "LLM structure, not LLM values" claim becomes
measurable, and none of RGPE/MTGP/FSBO can use the structural prior at all.

**How it fails on T2.** Transfer on T2 is mostly global and weak (Δ ≈ 0.2 nats/campaign for ligand/base), so the
program posterior stays diffuse and PACT reduces to soft global transfer plus interaction components; the realised
gain hinges on whether the base × additive interaction (22 % share) and the additive → halogen structure translate into
earlier top picks. Two concrete risks: the target scale b_t is badly estimated from < 4 points and EI mis-ranks (use
the rank-only greedy variant as the control); the 22-level additive factor with 12 observations per level per source
makes B̂ noisy, and a diffuse π grid can over-shrink early picks (plug-in MAP ratios as a fallback).

**How it fails on T3.** No component has identifiable structure (all |log BF| < 1.5 nats, posterior ≈ uniform), three
factors interact (28–39 %), and whole-condition agreement is r ≈ 0.17. PACT then equals a global hierarchical
transfer with Occam-weighted residual: it should match uniform-full (9.4) and may not reach Tanimoto's 8.1. Mitigation
is to include a Tanimoto^γ task kernel as a q_ξ hypothesis so the posterior can select it, but with 9 sources the
Bayes factor for it will be weak. The target-side program update needs ≈ 5 observations before it discriminates
anything, which is a quarter of the budget. Predict a tie, say so, and let T3 be the table where the method is shown
not to hurt.

**Cross-cutting risk.** Identification is not gain: T4/T5 have decisive structure (+19 to +123 nats) and are at the
floor. The honest headline is T1 plus the stream curves plus the theorem, not five tables of improvement.

### 2.5 Implementation plan (≤ 2 weeks, one engineer, CPU)

Protocol constants, tables, seeds, metric and bootstrap come from `scripts/mech_role/seq_eval.py` and `tables.py`
(import, do not copy), so every new arm is paired with the existing arms and with `transfer_bo.py` when it lands.
Run everything with `.venv/bin/python -I`. Dense linear algebra only (numpy/scipy); no new packages.

- **Days 1–2 — `chemharness/program.py`.** ANOVA sufficient statistics on complete grids (least squares for the 1–2
  missing cells on T2); hypothesis enumeration R_f, Q_fg, q_ξ, Π_f; Kronecker Student-t marginal likelihood with the
  simplex grid; factorised source posterior. Unit tests on synthetic data generated from the model: planted programs
  are recovered; a partition with zero group variance never beats ∅ by more than the grid's Occam cost.
- **Day 3 — target side.** BLUP weights and grid covariance per S; offset/scale profile; target evidence; pruned
  product posterior; EI_mix, greedy-on-mean, structural TS. Expose as a planner that plugs into the seq_eval job.
- **Day 4 — leave-one-out with uniform program prior** on all five tables (data-only PACT). Compare with the
  existing arms (same JSON schema, paired bootstrap). This arm alone tests mechanisms (1)–(5) without any LLM.
- **Day 5 — LLM proposals.** Reuse the 15 role files for q_f. New structure-sheet prompt for pair interactions,
  residual transfer, level classes and constructed campaign partitions (returned as explicit groupings or RDKit-SMARTS
  rules that are executed, never trusted as text): 3 backbones × 5 tables × 3 samples ≈ 45 calls via the GPT relay and
  GLM (20 concurrent → minutes). Build unanimity features; fit ρ(θ) leave-one-table-out.
- **Days 6–7 — main experiments.** Leave-one-out with LLM prior (3 backbones) and with the oracle (textbook) prior;
  the stream protocol (20 random orders, k = 2..C−1; steps and posterior-on-structure vs k); RGPE/MTGP comparisons.
- **Day 8 — Algorithm 2** (Section 3) on T2-additive, T4, T5 in the prequential stream.
- **Day 9 — ablations.** Hard-mask limit (π_0 = π_2 = 0) vs soft; plug-in ML ratios vs grid marginal (no Occam);
  no target-side update; EI vs greedy vs TS; ρ ∈ {0, .25, .5, .75, 1}; LLM level classes vs data-clustered level
  classes (hierarchical clustering of source effect profiles — the fair no-LLM competitor for equivalences); with and
  without the Tanimoto^γ residual hypothesis.
- **Day 10 — theory check and write-up.** Measure Δ per component from prequential log BFs; compare the predicted
  crossover k* ≈ log(1+κ)/Δ with the observed merging of the stream curves; figures: posterior over programs vs k,
  steps vs k, calibration of ρ.

Compute: a (table, target, seed, arm) run is a few thousand 20-dimensional Gaussian evaluations per step, well under
a second; the full leave-one-out sweep is minutes to an hour per table on 8 cores; the stream protocol is ≈ 20× that.
API: ≤ 300 calls in total including Algorithm 2 (a few dollars).

Optional (static benchmark, RxnOptBench): the level-class component gives a hierarchical shrinkage prior over levels
for the 2–5 precedent rows; a +1–2 point gain over the design-centre rule is plausible but it is not the paper's
centre.

### 2.6 Paper title

"Programs, Not Values: Language Models as Proposal Distributions over Transfer Structure in Bayesian Optimisation"

(alternative: "Which Past Experiments Matter for Which Factor? Exact Bayesian Averaging over LLM-Proposed Transfer
Programs for Few-Campaign Experimental Design")

---

## 3. Algorithm 2 — Closed-loop structural refinement with active discrimination

Built entirely on PACT's posterior; adds two loops and one theorem.

### 3.1 Core idea and math sketch

**Idea.** When the data reject every hypothesis in the current program space for a component — the evidence shows
structure (a saturated "campaign-specific" model beats ∅) but no partition explains it — the LLM is re-queried with
*symbolic* evidence (which campaign pairs agree and which disagree on that component, as sets of contexts, never
numbers) and asked for executable partitions of the campaign set. New hypotheses enter the mixture with a fixed total
prior mass ε and are scored prequentially, i.e. only on campaigns completed after they were proposed. On the target,
acquisition trades exploitation against discrimination between surviving programs by structural Thompson sampling
(default) or an information bonus.

**Trigger** (per component, after each completed campaign or at target step n): posterior mass on the current
hypothesis set's non-null members < τ₁ **and** log BF(saturated vs ∅) > τ₂ **and** log BF(saturated vs best) > τ₃.
On the probe this fires for T2-additive under the LLM's set {ring} (data: halogen) and for T4/T5 under the LLMs'
sets, and does not fire on T3 (no structure to explain).

**Proposal.** Prompt contains contexts (SMILES/attributes) of the campaigns, the agreement/disagreement pair sets for
the component, and asks for ≤ 3 partitions as explicit groupings or RDKit-evaluable rules with a one-line mechanism.
Parsed partitions that coincide with existing hypotheses are discarded; the rest become H_k with mass ε_k, taken
proportionally from the current weights; ≤ 2 rounds per component.

**Active discrimination.** Mutual information between the next observation and the program under the Gaussian
mixture, I(y(x); S) ≈ ½ log(1 + Var_S[μ_S(x)] / E_S[s_S(x)²]) (exact if the mixture were Gaussian), added to EI_mix with
weight λ_n = λ₀/n so it acts in the first few steps only; or structural TS, which discriminates automatically when
programs disagree on the argmax and needs no tuning.

### 3.2 Closest published work and the precise difference

1. **BMD — Bayesian Model Discovery with Language Models: closing the loop between hypotheses and experiments (Yuh et
   al., 2026)** and **Model Discovery Agent (2026)**: LLM proposes model families, evidence weights them, experiments
   are chosen by expected information gain over families and parameters, residual diagnostics are fed back to the LLM.
   Same loop shape. Differences: our hypotheses are partitions in a multi-task model and the feedback is a symbolic
   agreement graph rather than numeric residuals (which would re-inject the "LLM values" channel we know is poor); our
   scoring is prequential to block post-hoc overfitting; the objective is optimising a new task, so discrimination is
   traded against exploitation (TS) instead of maximised; and we state a growing-hypothesis-set guarantee.
2. **ModelSMC (Wahl et al., 2026), LLM-SR (Shojaee et al., 2025), FunSearch (Romera-Paredes et al., 2024)**: LLM as a
   proposal/mutation operator in SMC or evolutionary search over programs scored by fit. Ours has a finite exact-
   evidence hypothesis space, so no sampler is needed; the LLM is called only when the data demand a new partition.
3. **Active structure learning (Tong & Koller, 2001; Murphy, 2001) and BALD (Houlsby et al., 2011)**: experiments
   chosen to discriminate structural hypotheses. We apply this to a program posterior inside an optimisation loop with
   a decaying weight or TS, and the "experiments" are the target's own evaluations.

### 3.3 Theorem 2 — a growing hypothesis set cannot hurt by more than log 1/(1−ε)

**Setting.** A Bayesian mixture predictor over hypotheses with prior p₀ on the initial set H₀ (which contains the null
program ∅ with p₀(∅) ≥ α). At times k = 1..K (chosen by any rule, including one that looks at the data), sets H_k are
added: every existing weight is multiplied by (1 − ε_k) and mass ε_k is distributed over H_k; Σ_k ε_k ≤ ε < 1.
L_T(h) = cumulative prequential log-loss of hypothesis h on the stream of observations (completed campaigns and/or
target points); L_T(mix) = that of the time-varying mixture.

**Statement.** For every h ∈ H₀, L_T(mix) ≤ L_T(h) − log p₀(h) + log(1/(1−ε)). In particular
L_T(mix) ≤ L_T(∅) + log(1/α) + log(1/(1−ε)): the closed loop is never worse than the no-LLM null learner by more than a
constant number of nats, whatever the LLM proposes and however many times it is asked; it is better whenever a proposed
partition predicts later campaigns better than every member of H₀.

**Proof idea.** The mixture's predictive probability of each observation is at least (current weight of h) × (h's
predictive), and the weight of h ∈ H₀ at any time equals p₀(h) × ∏_{k so far}(1−ε_k) × exp(−L(h)) / normaliser;
telescoping gives L_T(mix) ≤ L_T(h) − log p₀(h) − Σ_k log(1−ε_k), and −Σ log(1−ε_k) ≤ −log(1 − Σ ε_k) by convexity.
The guarantee is prequential, which is exactly why hypotheses must be scored only on data arriving after they were
proposed; re-scoring a post-hoc partition on the campaigns that generated it voids the bound (and is the standard
"LLM looked at the data" failure). The theorem bounds log-loss, not steps to 95 %; the optimisation consequence is
empirical.

### 3.4 Why it helps beyond PACT, predictions, failure modes

Helps precisely where PACT with a fixed hypothesis set cannot: the right partition is not in the given attribute list
or the LLM's first sheet. Real instances in the data: T2-additive (data: halogen, LLM: ring — here the right attribute
*is* in the list, so this tests the trigger and recovery rather than construction), T5 (aryl-bromide identity; one
backbone proposed arbr_class pre-registration, two did not), T4-base (degree/cyclic vs the LLMs' none/activation).
Predicted: in the stream, recovery of the data-identified partition within 1–2 re-queries on T2/T4/T5 for ≥ 2 of 3
backbones; steps gain only on T2 (≈ 0.3–0.5 at small k), none on T4/T5 (floor). On T3 the trigger should stay silent;
if it fires and proposals are accepted, Theorem 2 says the cost is ≤ log(1/(1−ε)) ≈ 0.1 nats at ε = 0.1 — the risk is
wasted calls, not harm. Failure modes: the LLM returns partitions that are functions of the *outcome* ordering it can
infer from the agreement graph (leakage through symbols; mitigated by anonymising campaign ids and giving only
contexts); constructed rules that fail to execute (discard); on T2/T3 the agreement graph is too noisy to be informative
and proposals are random (then they simply die under the prequential scoring).

### 3.5 Implementation (fits in Day 8 of the plan above)

Trigger statistics come from PACT's component evidences plus one saturated model (π_2 → 1). Prompt builder from
`scripts/mech_role/elicit_roles.py` scaffolding; partition parsing with explicit groupings first, RDKit rules second,
executed in a subprocess with `-I`. Prequential scoring is a bookkeeping change (store proposal time per hypothesis).
≤ 5 re-queries per (table, component, backbone) → ≤ 150 calls. TS acquisition is one line given PACT's posterior.

### 3.6 Paper title

"Closing the Loop on Structural Hypotheses: Language-Model Proposals, Exact Evidence and No-Harm Refinement in
Transfer Bayesian Optimisation" (if Section 3 is folded into the PACT paper, it is Section 5 and Theorem 2.)

---

## 4. Honest assessment

- **What is genuinely new.** Component-wise, program-indexed coregionalisation with an exact factorised posterior;
  the LLM as a calibrated proposal distribution over partitions (including constructed attributes and level classes
  that no data-only search can enumerate); a theorem that prices a structural prior in completed campaigns, with a
  calibration rule; a prequential growing-set no-harm bound for closed-loop proposals; and an evaluation protocol
  (campaign stream) in which the LLM's contribution is visible and falsifiable.
- **What a reviewer will say.** "A hierarchical ANOVA with model averaging and a soft prior": true as to the pieces;
  the answer is the combination, the exactness, the theory, and that the existing heuristics (and gates) are its
  plug-in approximations. "The LLM is optional with ≥ 8 campaigns": also true, by design (consistency); the claim is
  scoped to few completed campaigns and to hypothesis spaces too large to search.
- **Where it can disappoint.** Leave-one-out margins over the best heuristic are small on every table; T3 is a tie
  at best; T4/T5 are at the floor; if RGPE/ICM turn out to reach ≈ 4 on T1 (I expect 6–9), the headline margin
  shrinks. The stream experiment and the measured Δ are what make the paper, and they must be run before the
  framing is fixed.
- **Numbers in this note that are measured vs guessed.** Measured: everything in Section 1.3 (one probe, main effects
  only, no LLM). Guessed: every entry in the Section 2.4 table except the uniform and best-existing-arm columns.

# A. Bayesian / hierarchical meta-learning over transfer structure

Lens: Bayesian ML, meta-learning. Date: 2026-12-02.
Inputs read: `research/algo_brainstorm/CONTEXT.md`; `chemharness/{structure,memory,acquire,harness,interaction,mechrole}.py`;
`scripts/mech_role/{tables,seq_eval,transfer_bo}.py`; `runs/results/mech_role/summary.md` (kernel regression,
sequential arms, gate-vs-main deltas). Table facts used below (from `tables.load`): T1 = SUZUKI 12 x 308, levels
11/7/4, attributes 4 x 3 (crossed); T2 = BH 15 x 264, levels 4/3/22, attributes halogen(3)/arene(5)/ring(2; a function
of arene); T3 = AMIDE 10 x 96, levels 8/4/3, attributes 3/2/2; T4 = DEOXYF 37 x 20, levels 5/4; T5 = ARYL 64 x 24,
one factor with 24 levels, attributes 8 x 8 crossed (+2 coarsenings).

## 0. Recommendation

Build **one** algorithm, the *Latent Routing GP* (LRGP, Section 1): an additive multi-task GP over (context, design)
in which each ANOVA term (main effect or interaction) has its own task covariance, and that covariance is a sparse
additive kernel over the context attributes whose **support is a discrete latent variable** — *which attribute
defines the invariance class of which factor's effect*. The LLM's role hypotheses are a structured prior on that
support; the sources identify it with zero target data (Theorem 1); the target's observations sharpen it online;
acquisition is Bayesian model averaging over structures. Every heuristic currently in the harness (uniform,
attribute routing, flat, data-learned, whole-condition, hybrid, the structure gate, the transfer-form gate, the ridge
corrector) is a MAP corner case of this one model (Section 1.3), which is the honest way to say "the heuristics were
right but unprincipled". Algorithm B (Section 2) is a nonparametric extension for the regime where no listed
attribute is the right one; build it only as an ablation after the week-1 go/no-go (Section 1.7).

What this buys relative to the current numbers is mostly *robustness*, not a new best: each heuristic loses by
2–4 steps on some table (data-learned on T2, roles on T3 and on new tables, similarity on T1); LRGP should match the
best heuristic on every table without being told which one, and should beat RGPE / MTGP / contextual GP by a clear
margin on T1 and probably T2 for a reason that is a theorem, not a tuning choice. It will not rescue T3 (Section 1.5).

---

## 1. Algorithm A — Latent Routing GP (LRGP)

### 1.1 Core idea

Transfer in this problem is a question about *task covariance*, and the right unit of task covariance is the ANOVA
term, not the task: the ligand effect of campaign c may be shared with campaigns that share c's leaving group while
its base effect is shared with campaigns that share c's boron species (the existing Prop. 3 says a single
task-level weighting is biased for exactly this reason). LRGP therefore gives every term e its own C x C task
covariance K_Z^(e), restricts K_Z^(e) to the span of attribute-match kernels {M_a}, 11^T and I, and treats the
*support* S_e of that expansion as a latent variable. Because the kernel is indexed by observed context, the
target's row of every task covariance is a deterministic function of its known attributes once S_e is known: the
target's transfer weights are available before its first experiment. The sources (fully observed, C x d_e contrast
statistics per term) carry strong evidence about S_e; the LLM's role hypotheses tilt the prior on S_e; the target's
first observations update S_e further and the acquisition averages over it. Interactions are handled by the same
machinery with two separate questions per term — does the term have variance at all (ANOVA support) and does it
transfer (context support) — which is what T3 needs ("interactions exist but are campaign-specific").

### 1.2 Model, inference, acquisition

**Notation.** Campaigns c in [C] (sources) and t (target); factors f in [m] with level sets L_f; attributes a in [K],
a(c) the target's/source's value; ANOVA terms e in E = {f} ∪ {(f,g)} ∪ {higher order}, with orthonormal
sum-to-zero contrast matrices Φ_e (n x d_e), d_f = |L_f| − 1, d_fg = (|L_f| − 1)(|L_g| − 1). For a balanced full
factorial the column spaces of different Φ_e are mutually orthogonal and orthogonal to 1.

**Generative model.**
```
y_c(x) = μ_c + Σ_{e ∈ A} φ_e(x)^T θ_{c,e} + ε_c(x),      ε_c ~ N(0, s_c^2)             (per campaign)
[θ_{1,e}, ..., θ_{C,e}, θ_{t,e}]^T  ~  MN(0, K_Z^(e), I_{d_e})                           (per term, across campaigns)
K_Z^(e)(c,c') = κ_e^2 + Σ_{a ∈ S_e} τ_{e,a}^2 1[a(c) = a(c')] + σ_e^2 1[c = c']           (context kernel)
```
Structure variable S = (A, {S_e}_{e ∈ A}): A ⊆ E is the ANOVA support (main effects always in A; pairs and the
saturated term optional), S_e ⊆ [K] the transfer support of term e. Three regimes of (κ, τ, σ) per term: *global*
(κ^2 dominant: all sources inform), *routed* (τ_a^2 dominant: sources sharing attribute a inform), *private*
(σ_e^2 dominant: the term exists but must be learned from the target). Hyperparameters φ_e = (κ_e^2, {τ_{e,a}^2},
σ_e^2). Per-campaign location/scale: sources on the relative scale already used by `main_effects`; μ_t ~ N(μ̄, ν^2).
Optional and off by default: a Kronecker level kernel K_L^(e) (d_e x d_e, shrunk sample covariance of source
contrasts; also where "equivalent identities" from the LLM would enter) and a rank-Gaussianising transform per
campaign for zero-inflated responses.

**Prior over structure (where the LLM enters, and the only place).** With LLM vote shares v_{e,a} (fraction of
samples/models naming attribute a as the role of term e; v_{e,∅} for "none"; v_{fg} for "f and g interact"):
```
p(S_e = {a}) ∝ exp(η v_{e,a}),   p(S_e = ∅) ∝ exp(η v_{e,∅}),   p(S_e = private) = ε_0 (fixed floor),
p(e ∈ A) = sigmoid(logit π_pair + η_pair v_e)   for pair terms;   p(S) = Π_e p(S_e) p(e ∈ A).
```
Hypothesis set per term: 𝒮_e = {∅} ∪ {{a}: a ∈ [K]} ∪ {LLM set if it names several} ∪ {private}: |𝒮_e| ≤ K + 3 ≤ 8.
Two-attribute supports {a, b} are an ablation (|𝒮_e| ≤ 18). η, η_pair, π_pair and a Beta hyper-prior on the
intraclass ratio (κ^2 + Σ τ^2)/(κ^2 + Σ τ^2 + σ^2) are the *meta-learned* quantities: ≤ 4 scalars fitted by
leave-one-table-out type-II maximum likelihood of the sources' evidence (below). With five tables this is all the
meta-learning the data can support, and the notes should say so.

**Stage 1 — exact, factorised inference from the sources (no target data).** For each source c compute the ANOVA
sufficient statistics θ̂_{c,e} = Φ_e^T y_c (noise s_c^2 I_{d_e}; s_c^2 pooled from residuals after main + pair terms,
with a floor — in an unreplicated factorial the highest-order interaction is confounded with noise, which must be
stated). Stack B_e ∈ R^{C x d_e}. Marginally the d_e columns of B_e are iid N(0, Σ_e), Σ_e = K_Z^(e)[sources] +
diag(s_c^2). So
```
log p(B_e | S_e, φ_e) = −(d_e/2) log det Σ_e − ½ tr(Σ_e^{-1} B_e B_e^T) − (C d_e/2) log 2π ,
log p(B_e | S_e) ≈ Laplace over φ_e with log-normal priors (BIC as a cheap check),
```
a C x C computation per (e, S_e). For each hypothesis the target's prior for term e is the BLUP
```
θ_{t,e} | B_e, S_e ~ N(B_e^T w_e,  v_e I_{d_e}),   w_e = Σ_e^{-1} k_e,   k_e = (K_Z^(e)(t,c))_c,
v_e = K_Z^(e)(t,t) − k_e^T Σ_e^{-1} k_e .
```
w_e is the routing weight vector — derived, not declared. With κ^2 = 0 and τ_a^2 ≫ σ^2 + s^2 it is 1/n_a on the
sources sharing a(t) and 0 elsewhere (= `AttributeRouting`); with S_e = ∅ it is uniform shrinkage (= `Uniform`);
when no source shares the target's attribute value, k_e = κ^2 1 gives the uniform-shrunk fallback *and* v_e
retains the un-borrowed τ_a^2, so the acquisition explores that factor more. Pair/saturated terms get the same
treatment; a saturated term with S = ∅ is whole-condition transfer, a saturated term with a fingerprint kernel
added to the attribute basis is RGPE-style whole-surface similarity. The structure posterior from sources alone is
p(S | sources) ∝ p(S) Π_e p(B_e | S_e): exact and factorised over terms; cost O(Σ_e |𝒮_e| (C^3 + C^2 d_e)) —
milliseconds.

**Stage 2 — target, online.** Under structure S the target response is a GP with a *transferred mean* and an
*additive centred-Hamming kernel whose amplitudes come from the sources*:
```
m_S(x) = μ̄ + Σ_{e ∈ A} φ_e(x)^T B_e^T w_e(S),
k_S(x, x') = ν^2 + Σ_{e ∈ A} v_e(S) · φ_e(x)^T φ_e(x')  ( = v_e (1[x_e = x'_e] − 1/|L_e|) for one-hot terms ) + s_t^2 δ .
```
Given D_n = {(x_i, y_i)}_{i ≤ n}: posterior predictive (μ_S, σ_S^2) on the grid in O(n^3 + |A| N n) per structure
(dual form; the N x n per-term match matrices are shared across S), marginal likelihood p(D_n | S) in closed form,
and
```
p(S | sources, D_n) ∝ p(S) Π_e p(B_e | S_e) · p(D_n | S) .
```
Exact enumeration over the main-effect supports times pair inclusion: ≤ 8^3 · 2^3 = 4096 structures for m = 3
(T1–T3), ≤ 8^2 · 2 for T4, 8 for T5; Gibbs over terms for m = 4. Per acquisition step ≤ 4096 x ~4e4 flops ≈ 0.15 GF,
well under a second in numpy; the whole five-table LOCO suite is minutes to an hour on 8 cores.

**Acquisition (Bayesian model averaging; three variants, one default).**
- *EI-BMA (default)*: the predictive is a Gaussian mixture, and expectation is linear, so
  EI(x) = Σ_S p(S | ·) EI_S(x) exactly; no sampling.
- *TS-BMA (the arm the theorem is about)*: sample S ~ p(S | ·), then θ from the posterior under S, pick the argmax.
- *KG-BMA (the "value of disambiguating the structure" variant)*: one-step knowledge gradient under the mixture,
  KG(x) = E_{y ~ p_mix(· | x)}[max_{x'} μ_mix(x' | D_n ∪ {(x, y)})] − max_{x'} μ_mix(x' | D_n), Monte Carlo over y
  (32 draws) for the top-k (k = 30) EI candidates. The re-weighting of p(S | ·) inside μ_mix is what rewards a point
  on which structures disagree about the argmax; a pure structure-information term I(S; y(x) | D_n) is a cheaper
  ablation for the first 2–3 steps. In my judgement the gain over EI-BMA will be small at B = 20 because structures
  that disagree about the argmax already differ in μ_mix and σ_mix, so EI explores them; it is worth one ablation,
  not a headline.
- A *private* (no-transfer) structure is always in the mixture with prior mass ≥ ε_0; this is what makes Remark 2
  (no-negative-transfer) hold.

**Static setting (optional).** With zero sources the same model is a Bayesian ANOVA with a structured prior on the
term variances (meta-learned across tables: main-effect variance ≫ interaction variance) and the LLM's interaction
prior; 2–5 measured rows then rank candidates by posterior mean. The design-centre rule is its max-overlap limit
(existing Prop. 4). Expected gain 0–2 points over rule + LLM tie-break; schedule it last.

### 1.3 The current heuristics as corner cases

| harness component | LRGP special case |
|---|---|
| `UniformStructure` | S_e = ∅, κ^2 ≫ σ^2 |
| `AttributeRouting(route)` | S_e = {r(e)}, κ = σ = 0 (fallback-to-uniform ≈ κ^2 > 0) |
| `FlatAttributeStructure` | S_e = [K], equal τ_a^2, σ^2 large |
| `DataLearnedStructure` | MAP over {{a}} with a gap statistic instead of the evidence |
| `ConditionTransfer` full / hybrid | saturated term in A with one context kernel tied across terms / main routed + pair terms tied |
| `GatedStructure`, `select_form` | LOCO model selection between two or three structures; BMA replaces hard selection |
| `OnlineCorrector` (ridge on one-hot + prior feature) | the stage-2 Bayesian linear model with prior mean m_S and per-term variances v_e |
| RGPE / MTGP (`transfer_bo.py`) | one free task covariance for all terms (Theorem 1(iii) is the formal difference) |

`ElicitedStructure` (LLM pairwise relevance scores) is *not* a corner case; it lives in a different structure space
and should stay as a baseline.

### 1.4 Closest published work and the precise difference

1. **Bonilla, Agakov & Williams (AISTATS 2007), "Kernel multi-task learning using task-specific features"**;
   Bonilla, Chai & Williams (NeurIPS 2008) ICM; Swersky, Snoek & Adams (NeurIPS 2013) multi-task BO. One
   coregionalisation matrix shared by every input dimension, either free or a fixed kernel of task descriptors.
   LRGP: one task covariance *per ANOVA term*, each a sparse additive kernel over descriptors with a *latent
   support*, averaged over by BMA. Theorem 1(iii) states what the free-B family cannot do that LRGP does (zero-shot
   target row); the product-kernel contextual GP of Krause & Ong (NeurIPS 2011) is the strongest fair member of
   that family and must be a baseline.
2. **Gardner, Guo, Weinberger, Garnett & Grosse (AISTATS 2017), "Discovering and exploiting additive structure for
   Bayesian optimization"** (and Duvenaud et al., ICML 2013). Posterior over structures sampled by MCMC inside BO,
   acquisition averaged over samples — the same inference pattern. Their latent structure is the additive
   decomposition of a *single task's input space*; LRGP's input decomposition is known (the factors) and the latent
   structure is on the *task/context side* (which attribute indexes sharing for which term), identified from
   completed tasks before any target data and tilted by an LLM prior, with exact enumeration.
3. **Feurer, Letham, Hutter & Bakshy (2018; TMLR 2022) RGPE**, and **Wistuba, Schilling & Schmidt-Thieme (ML 2018)
   TAF**. Ensembles over *source models* with one weight per source from the target's ranking loss or meta-features;
   TAF is an EI mixture over sources. LRGP mixes over *structures*, its weights are posterior probabilities of a
   context-indexed hypothesis class that is informative at n = 0, and sharing is per term rather than per source.

Also to position against: Peters, Bühlmann & Meinshausen (JRSS-B 2016) invariant causal prediction — LRGP's S_e is
the attribute *within whose levels the term's effect is invariant*, i.e. the environment variable is latent and
chosen per term, whereas ICP searches predictor sets given known environments; HyperBO (Wang et al., JMLR 2024)
learns a GP prior from iid tasks with no context; FSBO (Wistuba & Grabocka, ICLR 2021) and ABLR (Perrone et al.,
NeurIPS 2018) need hundreds of tasks; πBO (Hvarfner et al., ICLR 2022) and LLAMBO put priors on the optimum or on
values — LRGP puts the LLM prior on *structure only*, consistent with the finding that LLM value predictions are
poor; Chen & Dunson (Biometrics 2003) random-effects selection is the classical statistics of "which variance
components are nonzero".

### 1.5 Theorem worth stating

**Theorem 1 (identifiability and posterior concentration of per-term transfer structure from completed campaigns;
zero-shot target weights).** Fix a term e with d = d_e contrast dimensions and C completed campaigns. Call the
sources' attribute design *non-confounded* if the C x C matrices 11^T, I_C and M_a = (1[a(c) = a(c')])_{c,c'},
a ∈ [K], are linearly independent. Let the columns of B_e be iid N(0, Σ(S*, φ*)) with
Σ(S, φ) = κ^2 11^T + Σ_{a ∈ S} τ_a^2 M_a + σ^2 I + D, D known, φ ranging over a compact set on which τ_a^2 ≥ τ_min^2 > 0
for a ∈ S.
(i) *Identifiability.* (S, φ) ↦ Σ(S, φ) is injective. Hence S* and φ* are identified from the sources alone, and for
every target context z_t the transfer weights w_e(z_t) = Σ(S*, φ*)^{-1} k_e(z_t) and residual variance v_e(z_t)
are determined with **zero** target observations.
(ii) *Concentration.* Let p(S | B_e) ∝ p(S) ∫ p(B_e | S, φ) p(φ) dφ with p(φ) bounded on the compact set, and let
Δ(S) = inf_φ KL(N(0, Σ(S*, φ*)) ‖ N(0, Σ(S, φ))) (> 0 for S ≠ S* by (i) and compactness). Then for an absolute
constant c > 0 and constants c_1, c_2 depending only on C and the compact set,
```
P( p(S* | B_e) < 1/2 )  ≤  Σ_{S ≠ S*} (p(S) / p(S*)) · c_1 · exp( −c · d · Δ(S) + c_2 log d ).
```
Evidence for the true structure accumulates exponentially in the number of contrast dimensions d_e times a
separation that is a sum over the campaign pairs on which S and S* disagree about sharing; the prior enters only
through log p(S)/p(S*).
(iii) *Separation from free coregionalisation.* In any model whose target–source covariances b_t = (B_{t,c})_{c ≤ C}
are free parameters (ICM, LMC, RGPE-type ensembles), b_t does not enter the sources' likelihood, and the mean of n
target observations is the image of b_t under an n x C linear map. For n < C the posterior over b_t is
prior-determined on a (C − n)-dimensional affine subspace, and for a prior exchangeable over grid points the first
acquisition is uniform over the grid (H(A*) = log N).

*Proof idea.* (i) Linear independence makes the coefficients (κ^2, τ_a^2, σ^2) of Σ − D in the basis
{11^T, M_a, I} unique; S is the support of the τ's. (ii) log p(B_e | S, φ) = Σ_{j ≤ d} ℓ_j(S, φ) with ℓ_j iid over the
columns. For a wrong S the profiled log-likelihood ratio is sup_φ Σ_j [ℓ_j(S, φ) − ℓ_j(S*, φ*)]; each summand is a
quadratic form of a Gaussian vector (sub-exponential by Hanson–Wright) with mean −KL_φ ≤ −Δ(S); Bernstein's
inequality at the projection point and a covering argument over the compact φ-set (dimension ≤ K + 2, Lipschitz
in φ) give the exponential rate with a polynomial prefactor; the Laplace integral over φ perturbs by O(log d);
union bound over 𝒮. (iii) Factorise the joint likelihood into the sources' term (independent of b_t) and the
target's; the target's mean is Φ-weighted linear in b_t.

*What it says about the data.* T1's ligand term has d_e = 10 and the two attributes form a crossed 4 x 3 design
(non-confounded), which is why leaving_group is identified at permutation p = 0.001; the solvent term has d_e = 3,
so its structure should stay uncertain and BMA, not selection, is the right call. On T2 'ring' is a coarsening of
'arene' (M_arene ≤ M_ring entrywise), still linearly independent, so identifiable but weakly. On T5 the 8 x 8
crossed design is the best case; the data-best attribute (aryl_bromide) differs from every LLM's pick, and the
theorem predicts the evidence should override the prior. T4 and T5 (37 and 64 campaigns) allow an empirical
check of the rate by subsampling sources.

**Corollary (Bayesian regret of TS-BMA; how structure uncertainty enters).** With the stage-2 linear model of
feature dimension d_tot = 1 + Σ_{e ∈ A} d_e over a grid of N points, Thompson sampling from the BMA posterior has
E[Regret_T] ≤ sqrt(½ d_tot T H_π(A*)) ≤ sqrt(½ d_tot T [H(A* | S) + H(S)]), where π is the n = 0 prior informed by
sources and the LLM (Russo & Van Roy, JMLR 2016, Props. 1 and 5 — the information-ratio bound Γ ≤ d/2 holds for any
prior over θ in a linear bandit with bounded mean rewards; Gaussian noise via Dong & Van Roy 2018; the second
inequality is the chain rule). The bound is *not* numerically tight at T = 20 (≈ 35 for d_tot = 20, N = 308); its
content is structural: transfer helps exactly through the prior entropy of the optimum, the structure costs at most
H(S) ≤ Σ_e log |𝒮_e| nats, and the LLM prior and the source evidence reduce H(S). Report estimated H_π(A*) per table
as a predicted difficulty index next to the measured steps — it should order T1 < T2 < T3.

**Proposition (identifiability of structure from a few target observations; predictive equivalence).** For two
structures S, S' with target prior means m_S, m_S' on the grid, the expected log Bayes factor from n observations
at x_1..x_n is ½ Σ_i (m_S(x_i) − m_S'(x_i))^2 / (s^2 + v̄) + lower-order variance terms, so n ≥ 2 (s^2 + v̄)
log(1/δ)/Δ^2 observations at points with |m_S − m_S'| ≥ Δ separate them with probability ≥ 1 − δ; the acquisition
that maximises the posterior-weighted variance of m_S(x) across S is the first-order optimal design. If
m_S = m_S' and k_S = k_S' on the grid, the two structures are predictively equivalent and BMA over them equals
either one — non-identifiability from the target is harmless.

**Remark 2 (no-negative-transfer, assumption-free).** For any target sequence, the BMA predictive's cumulative log
loss is at most that of any single structure plus log 1/p(S); with the private structure at mass ε_0 this bounds
the harm of wrong transfer by log 1/ε_0 nats in total, with no assumption on the data. (The Bayesian analogue of
the existing Hedge no-harm bound, Prop. 2.)

### 1.6 Why it should beat RGPE, MTGP and FSBO here; predicted gains; how it fails on T2/T3

*Mechanisms.* (a) Zero-shot informed start: Theorem 1(iii) — RGPE's weights are uniform below 3 observations and
estimate C − 1 numbers from ≤ 20; MTGP's w_t likewise; both start from a hand-chosen equal-weight mean. (b)
Per-term sharing: a single task covariance is biased when roles differ across factors (existing Prop. 3; the
contextual product kernel k_z ⊗ k_x has the same defect). (c) BMA instead of selection: `data` (point selection by a
gap statistic) is 3.4 on T1 but 7.3 on T2; evidence-weighted averaging with an Occam penalty should give ≈ ∅ on T2.
(d) Exists-vs-transfers separation for interactions, so the within-target model knows to explore combinations on
T3 while not borrowing them. (e) FSBO/ABLR meta-learn deep features from hundreds of tasks; with 10–15 tasks and
context as features they should underperform MTGP; cite, run, do not expect a contest.

*Predicted steps to 95% (mean over campaigns; current arms from `summary.md`; RGPE/MTGP are my expectations — their
run has not finished).*

| Table | Best current arms | RGPE / MTGP (expected) | LRGP (predicted) | Mechanism | How it fails |
|---|---|---|---|---|---|
| T1 | role 2.92, data 3.42, flat 8.17, uniform 10.08 | 5–9 | 2.9–3.3 | strong stage-1 evidence (d_lig = 10, crossed design) + prior; routed start; BLUP shrinkage | Occam penalty leaves solvent at ∅ (≈ +0.3); zero-inflated Cl campaigns break Gaussianity (copula transform) |
| T2 | dft 4.47, role/tanimoto 4.93, flat 5.07, uniform 7.00, data 7.27 | 5–7 | 4.5–5.2 | all main effects transfer globally (r 0.64–0.74) → S = ∅ with high κ^2; fixes `data` | LLM says 'ring' for additive (data: halogen, weak); too large η costs 0.5–1 step; 95% set small → acquisition noise |
| T3 | tanimoto-full 8.1, data 8.4, uniform-full 9.4 (main-only 14.4) | 8–11 | 8–10 | pair terms present but private → explores interactions; saturated-term structure covers whole-condition transfer | nothing transfers (interaction-only r 0.04–0.25); 10 sources → diffuse structure posterior; CI half-width ≈ 5 → no significant claim possible |
| T4 | role 2.53, flat 2.57, uniform 2.68 | 2.6–3.2 | 2.5–2.7 | floor | none |
| T5 | role 2.95, tanimoto 3.06, uniform 3.34 | 3.1–3.6 | 2.9–3.1 | 64 crossed campaigns identify aryl_bromide, overriding the LLM | floor |

Honest summary of the expected headline: ties the best heuristic on every table while no heuristic does; beats the
transfer-BO baselines by 2–5 steps on T1 and 0–2 on T2; nothing significant on T3–T5. The paper's empirical weight
must therefore sit on (i) the across-table robustness, (ii) the T1/T2 margin over RGPE/MTGP/contextual GP, and (iii)
the structure-identification diagnostics (posterior over S vs the permutation-test gaps; concentration vs number
of sources on T4/T5), not on T3.

*T2-specific risks.* Nested hypotheses with weak attribute signals: the evidence may put mass on {halogen} for
ligand (gap +0.21, p < 0.001) and ∅ for base/additive — fine, ≈ flat. The LLM prior is wrong on additive ('ring',
gap −0.02); with κ^2 > 0 the BLUP keeps every source in with reduced weight, so the cost is bounded, but a large
meta-learned η would hurt. The within-target phase dominates T2 (uniform 7.0 vs best 4.5): EI-BMA vs the current
greedy-ridge matters here, and TS could waste steps at B = 20 — report both.

*T3-specific risks.* Interactions are 28–39% of variance and do not transfer by any listed attribute; the model's
honest answer is "learn them from the target", which needs ~20 points on an 8 x 4 x 3 grid — parity with
uniform-full, ±1.5. If the truth is "copy the best condition of the most similar campaign" (top-1 transfer 0.45–0.61
relative yield, i.e. not very good either), per-term sharing dilutes it unless a saturated-term-with-fingerprint
structure is in 𝒮 — include it. With 10 sources the pair-term evidence is weak, so the structure posterior over
pairs will be diffuse: safe, not sharp.

### 1.7 Implementation plan (≤ 2 weeks, one engineer, CPU, numpy/scipy only)

Reuse: `scripts/mech_role/tables.py` (`load`, `ATTRS`, `CHEM_ROLES`, `TCampaign.rel`), `scripts/mech_role/seq_eval.py`
(`BUDGET`, `SEEDS`, `steps`, `boot`, LOCO protocol, JSON layout), `scripts/mech_role/kernel.py` (`llm_routes` votes,
`tanimoto_matrices`), `scripts/mech_role/transfer_bo.py` (`build_grid`, `hamming`, GP utilities, paired-comparison
output; RGPE/MTGP arms), `chemharness/memory.py::main_effects`, `chemharness/interaction.py::pair_interactions`.
New module `chemharness/latent_routing.py` (~500 lines) with: `anova_stats` (orthonormal contrasts; least squares
for BH's 1–2 missing cells), `ContextKernel` + `fit_evidence` (L-BFGS over log φ, Laplace), `StructurePrior` (LLM
votes → log prior; η), `TargetModel` (m_S, k_S, posterior, log marginal likelihood), `BMAPlanner` (enumeration,
EI/TS/KG), plus a `StructureOracle` adapter (`weights` = posterior-mean BLUP weights) so LRGP also runs as a drop-in
arm in `seq_eval.build_arms` for a first sanity check.

- **Day 1–2.** Sufficient statistics and stage-1 evidence for every (table, LOCO target, term, S_e). Diagnostic:
  posterior over S_e vs the gap/permutation table in `summary.md` §1 (must recover leaving_group / boron_species on
  T1 ligand/base, {∅, halogen} on T2 ligand, aryl_bromide on T5).
- **Day 3–4.** `TargetModel` + EI-BMA; LRGP-as-oracle arm and full LRGP arm in the `seq_eval` protocol; run T1, T4,
  T5. **Go/no-go (end of day 4):** T1 ≤ 3.5 with a flat structure prior; T5 posterior names aryl_bromide; T1 solvent
  stays uncertain rather than wrong. Failing (a) means the evidence/hyper-prior is miscalibrated — fix before
  anything else; failing twice means stop and reconsider.
- **Day 5–6.** Pair and saturated terms (exists/transfers split), pair inclusion in the enumeration; run T2, T3;
  compare the gate-vs-main deltas in `summary.md` §5 with the model's pair posteriors.
- **Day 7.** LLM prior from `kernel.llm_routes` votes; leave-one-table-out η, η_pair, π_pair, Beta hyper-prior.
  Ablations: flat vs LLM vs chemist prior; MAP structure vs BMA; with/without pairs; isotropic vs Kronecker level
  kernel.
- **Day 8.** Contextual-GP baseline (attribute kernel ⊗ Hamming kernel, type-II ML) on top of `transfer_bo.py`'s
  utilities — the baseline a reviewer will ask for; align with the RGPE/MTGP outputs for paired deltas.
- **Day 9–10.** TS-BMA and KG-BMA arms; copula transform ablation; H_π(A*) estimates per table; concentration vs
  number of sources on T4/T5 (subsample 5/10/20 sources).
- **Day 11–12.** Static benchmark variant (zero-source Bayesian ANOVA with LLM interaction prior) — optional.
- **Day 13–14.** Buffer, theorem write-up, figures (structure posterior over steps; routing weights derived vs
  declared; predicted difficulty vs measured steps).

Compute: stage 1 is seconds per table; stage 2 ≈ 20–150 ms per step; the full suite (≈ 1500 runs x ≤ 20 steps) is
well under an hour on 8 cores, so sweeping η, ε_0 and the hypothesis class is affordable.

### 1.8 Title

*"Who Informs Which Factor: Latent Context-Indexed Coregionalisation for Few-Shot Transfer Optimisation"*
(alternative: *"Transfer Structure as a Latent Variable: Factor-Level Routing Inferred from Completed Campaigns and
Language-Model Priors"*).

---

## 2. Algorithm B — Latent-partition routing with a distance-dependent CRP prior (fallback / extension)

### 2.1 Core idea and math

A's hypothesis class is the attribute-induced partitions of the campaigns. On new tables the LLM "is never right
for the strongest attribute", and the right grouping may not be in the attribute list at all. B replaces 𝒮_e by
*all* partitions π_e of the campaigns (sources plus target), with a distance-dependent Chinese restaurant process
prior (Blei & Frazier, JMLR 2011): campaign c links to c' with probability ∝ exp(−λ_e · dist_e(c, c')), where
dist_e combines attribute mismatch under the LLM's role for e, fingerprint distance and text distance with
learned weights; the connected components of the link graph are the blocks. Given π_e, the model is A's with the
block-indicator matrix M_{π_e} in place of the attribute kernels:
```
K_Z^(e)(c,c') = κ_e^2 + τ_e^2 1[π_e(c) = π_e(c')] + σ_e^2 1[c = c'] .
```
Inference: collapsed Gibbs over customer links (one sweep = C link resamples per term, each a C x C Gaussian
evidence; O(C · G · d_e) with G blocks), the target's link resampled from its own observations through the stage-2
marginal likelihood; acquisition = EI averaged over the post-burn-in samples of π. Cost: ~200 sweeps x C x |E| x
C^3 ≈ 1e8 flops per acquisition step — fine on CPU.

### 2.2 Closest work and difference

Blei & Frazier (2011) ddCRP; infinite mixtures of GP experts (Rasmussen & Ghahramani, NeurIPS 2002) and
hierarchical GP mixtures (Shi, Murray-Smith & Titterington, 2005); clustered multi-task learning (Jacob, Bach &
Vert, NeurIPS 2009; Kumar & Daumé III, ICML 2012). Difference: partitions per *ANOVA term* rather than per task;
the ddCRP distance is built from LLM role hypotheses and attributes; the target is assigned from a handful of
observations and the assignment posterior is averaged inside the acquisition.

### 2.3 Theorem

*Few-shot assignment.* Given the sources' partition with G blocks whose term-e block means are separated by at
least Δ in the target predictive at the chosen designs, the posterior probability of the target's correct block
exceeds 1 − δ after n = O((s^2 + v̄) log(G/δ) / Δ^2) observations (Gaussian likelihood ratio + union bound), versus
C − 1 free weights for RGPE. Consistency of the ddCRP over the sources themselves is harder and I would not claim it.

### 2.4 Why it could beat the baselines, and why it probably will not here

It wins only where A's class is wrong: a grouping outside the attribute list. With C = 10–15 the ddCRP will mostly
return singletons or one block (no partition is supported by 10 campaigns unless the attribute prior pulls it),
so B ≈ A on T1–T3 and ≈ uniform at worst. On T4/T5 (37/64 campaigns) it can find groupings the attributes miss
(e.g. a subset of aryl bromides) but the metric is at the floor. Predicted: T1 2.9–3.6, T2 4.6–5.5, T3 8–10.5,
T4/T5 tie. Failure on T2/T3: the extra flexibility costs posterior mass on 10–15 campaigns; the mixing of
link-Gibbs over the target's link with ≤ 20 observations is slow; the gain is only credible on larger tables.

### 2.5 Implementation plan

One week after A exists: `LatentPartitionKernel` (M_π in place of the attribute basis), ddCRP link Gibbs (~250
lines), sample-averaged acquisition; evaluate as an ablation arm in the same protocol. Do not build before A's
go/no-go passes.

### 2.6 Title

*"Who Shares With Whom: Nonparametric Latent Partitions for Factor-Level Transfer"*

---

## 3. Honest risk ledger (both algorithms)

- The whole approach is kernel learning plus model selection in a hierarchical Gaussian model. Reviewers will say
  so; the defensible novelty is the latent context-indexed structure *per term* (invariance class as a latent
  variable), the zero-shot target row (Theorem 1), the exists-vs-transfers split, the structure-only use of the LLM,
  and robustness across five tables where every heuristic and RGPE/MTGP fail somewhere.
- Gaussianity is false for yields (zero-inflation, bounded range); the identification theorem does not need it to
  be useful, the no-harm remark holds regardless, but predictive calibration does — rank-Gaussianisation per
  campaign is a one-day ablation.
- T3 cannot become a win; say so in the paper. The T3 contribution is "no harm, knows what it cannot transfer".
- Meta-learning across five tables is ≤ 4 scalars. Call it empirical Bayes on the hyper-prior, not meta-learning.
- RGPE/MTGP numbers above are predictions made before their run finished; replace them on arrival.

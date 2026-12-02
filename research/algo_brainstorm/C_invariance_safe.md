# C. Transfer as invariance, with anytime-valid guarantees

Lens: causal invariance / sequential testing / bandits. Written 2026-12-02 against `CONTEXT.md`,
`chemharness/{structure,gates,acquire,memory,interaction}.py`, `runs/results/mech_role/summary.md` and the
protocol of `scripts/mech_role/transfer_bo.py`. One deep algorithm (Section 1, IBT) and one assumption-light
variant that shares its hypothesis class and acquisition (Section 2, CET). Section 3 lists the shared evaluation,
ablations and what would falsify the claims.

Notation. Campaigns c ∈ C; the target is t, the sources S = C \ {t} (fully measured). Factors f = 1..F with level sets
L_f; design x = (x_1..x_F), grid X, |X| ≤ 308. Attributes a_k : C → V_k, k = 1..K. Outcomes are on the relative scale
(y ∈ [0, 1], each campaign divided by its own maximum). For a source s: main-effect profile β_{s,f} ∈ R^{|L_f|}
(`memory.main_effects`), interaction residual r_s(x) and centred whole table T_s(x) (`memory.ConditionTransfer`).

---

## 0. Diagnosis: why the present gate protects but does not gain

The target's data can do three things to a transfer: (i) correct values, (ii) reweight structure, (iii) certify
structure. The harness does only (i).

1. `GatedStructure` decides once, before the target starts, from leave-one-source-out agreement on 9–63 completed
   campaigns, and outputs a binary verdict per factor. Its result is therefore pointwise the proposal or the
   fallback, never better than either, and its source-only evidence is noisy exactly where it matters (BH: the
   data-learned arm picks the `full` form for 9/15 targets and lands at 7.27 vs 5.80 for main-only).
2. The target's own 20 observations enter only through `OnlineCorrector`, a ridge on one-hot levels with the prior
   as one feature. It corrects values under a fixed routing; it cannot say "the base profile I was given is from
   the wrong cell of campaigns".
3. The transfer-form gate (main / hybrid / full) is likewise one-shot.
4. Acquisition is greedy on the corrected prior. Nothing explores where competing structures disagree, so a wrong
   structure is discovered only by accident.
5. The LLM's role is a hard proposal. It cannot be partially trusted, and its price when wrong is unbounded in the
   current design (it is bounded only by the gate, which brings us back to 1).

Everything below is one object that repairs 1–5 at once: a finite class of *invariance hypotheses* about which past
campaigns are exchangeable with the target for which component of the response; a weight vector over that class
that is simultaneously a Bayesian posterior, an exponential-weights forecaster and a vector of e-values; Thompson
sampling over the class as acquisition; and betting e-processes that certify structural conclusions anytime-validly
under the adaptive design.

---

## 1. Algorithm 1 — IBT: Invariance-Betting Transfer

### 1.1 Core idea

A role assignment "factor f transfers between campaigns that share attribute a_k" is an invariance hypothesis: the
profile β_{c,f} is exchangeable across the campaigns c in the same cell of a_k. Each such hypothesis, read off the
sources alone, gives not only a transferred mean profile (the cell average) but also a predictive variance (the
within-cell dispersion), so a correct, specific hypothesis is *sharp* and a vague one (pool everything) is *wide*.
Put every candidate hypothesis for every factor, plus the pooling and no-transfer extremes and whole-table
single-source hypotheses, into one finite class Σ; each σ ∈ Σ is a structured Gaussian model of the target with
closed-form posterior. Weight the class by prequential likelihood on the target's own observations (Bayes = Hedge
with log loss = e-values relative to any fixed member), choose the next experiment by sampling structures and values
from the mixture (Thompson sampling over structures; with M samples it becomes "most probable optimum"), and run,
in parallel, betting e-processes on bounded squared-error differences that certify, per factor, that a transfer
beats pooling or beats no transfer, with Ville-type error control valid at every stopping time and under the
adaptive design. The LLM contributes a prior over Σ, never a number. The method protects because the mixture never
pays more than log(1/π(σ*)) relative to the best member including no-transfer, and gains because a correct sharp
hypothesis takes over the mixture in a handful of observations and then drives acquisition with a tight prior; in
Bayesian regret the price of structural uncertainty is H(σ*) ≤ log|Σ| rather than anything that scales with |X|.

### 1.2 Math sketch

**Hypothesis class.** For each factor f, H_f = {∅} ∪ {a_1..a_K} ∪ {a_k ∧ a_j} ∪ {⊥}, read as invariance sets of
sources:

- S_f^{∅} = S (pool everything; the `uniform` arm),
- S_f^{a_k} = {s : a_k(s) = a_k(t)} (the `AttributeRouting` arm; an ICP-style environment cell),
- S_f^{a_k∧a_j} = intersection (the next level of the pooling lattice; kept only if non-empty),
- S_f^{⊥} = ∅ (no transfer for this factor; the cold-start arm).

Hypotheses with identical induced set S are merged (for a given target several attributes often induce the same
set; this also shrinks |H_f|). The form of transfer is a hypothesis too, h_0 ∈ H_0 = {⊥ (main effects only)} ∪
{∅, a_1..a_K} (transfer the interaction residual r from that cell: the `hybrid` form) ∪ {s ∈ S} (transfer the whole
table of one source: the `full` form, one source at a time, which contains RGPE's base models). A structure is
σ = (h_0, h_1..h_F), Σ = H_0 × ∏_f H_f with the whole-table members ignoring (h_f). Sizes after dedupe: SUZUKI
≤ 4·64 + 11, BH ≤ 5·125 + 14, AMIDE ≤ 5·125 + 9, DEOXYF ≤ 5·25 + 36, ARYL ≤ 6 + 63; every member is a Gaussian
linear model with ≤ 20 observations, so enumeration is cheap on CPU.

**Source-only statistics per hypothesis.** For S = S_f^h with |S| ≥ 2:
b_f^h(l) = mean_{s∈S} β_{s,f}(l),  v_f^h(l) = (1 + 1/|S|) · Var_{s∈S} β_{s,f}(l) ∨ v_min.
The factor (1 + 1/|S|) is the predictive variance of a new exchangeable draw from the cell. For |S| = 1 use the
global between-source variance v_0; for ⊥, b = 0 and v = v_0. The same for interaction residuals g^{h_0}(x),
u^{h_0}(x) and whole tables. The remainder variance s_σ² (noise plus whatever the form does not carry) is the
within-table residual variance of the sources under that form. **Nothing from the target is used here**, so these
quantities are legitimate prior inputs for the sequential tests below.

**Model under σ.** y(x) = μ + ρ · m_σ(x) + Σ_f δ_f(x_f) + γ(x) + ε, with
m_σ(x) = Σ_f b_f^{h_f}(x_f) + g^{h_0}(x) (or T_s(x) for a whole-table σ), μ ~ N(0, τ_μ²) (τ_μ large; the first
observation sets the scale), ρ ~ N(1, τ_ρ²) (the existing corrector's "prior as a feature"), δ_f(l) ~ N(0,
v_f^{h_f}(l)), γ(x) ~ N(0, u^{h_0}(x)), ε ~ N(0, s_σ²). Equivalently a GP with mean m_σ and kernel
k_σ(x, x') = τ_μ² + τ_ρ² m_σ(x) m_σ(x') + Σ_f v_f^{h_f}(x_f) 1[x_f = x'_f] + u^{h_0}(x) 1[x = x'] + s_σ² 1[x = x'].
Posterior and one-step predictive N(m_{σ,t}(x), s_{σ,t}²(x)) are closed-form. `OnlineCorrector` is this model with
a single σ and homoscedastic v; the hypothesis-specific v is what makes correct structures sharp.

**Weights (one object, three readings).** Prior π(σ) = π_0(h_0) ∏_f π_f(h_f) with
π_f = (1 − λ − κ) · Unif(H_f) + λ · π_f^{LLM} + κ · π_f^{data},
where π_f^{LLM} is the elicited vote distribution over roles (already available: 3 samples at T = 0.7) and
π_f^{data}(h) ∝ exp(η_s · Σ_{s∈S} log-predictive score of h's cell on source s, leave-one-source-out) — the present
`DataLearnedStructure` / `GatedStructure` evidence, turned from a verdict into a prior. After observing (x_i, y_i),
W_t(σ) ∝ π(σ) ∏_{i≤t} N(y_i; m_{σ,i}(x_i), s_{σ,i}²(x_i))^η.
With η = 1 this is the Bayesian posterior over Σ (prequential marginal likelihood); it is also exponential weights
with log loss, and for any fixed g ∈ Σ the ratio W_t(σ)/W_t(g) · π(g)/π(σ) is a nonnegative martingale under the
process in which g's predictive is correct, i.e. an e-process for "g is the right description" against σ. η < 1
(tempered) is the robustness knob for the zero-inflated outcomes (Section 1.5).

**Acquisition: Thompson sampling over structures.** Draw σ_j ~ W_{t−1}, then f_j ~ posterior under σ_j (a joint
sample over unmeasured x), j = 1..M; choose x_t = argmax_x #{j : argmax f_j = x}. M = 1 is exact TS for the
hierarchical model; M → ∞ is the most-probable-optimum rule, which is the one-step-optimal policy for the metric
"first step at which y ≥ 0.95 · max" when measured designs are removed from the candidate set (it maximises the
probability that the next experiment is a hit). Default M = 64. Structure exploration is automatic: two structures
with comparable weight and different argmaxes alternate; the one whose argmax yields badly loses weight by a factor
exp(−Δ²/2s²) per discriminating observation. An information-directed variant (choose x minimising
E[regret]² / I(y(x); σ)) is implementable exactly because Σ is finite and predictives are Gaussian; keep it as an
ablation, not the default.

**Certificates: betting e-processes on bounded loss differences.** For factor f and hypotheses h, g ∈ H_f, let
ŷ_{h,t} be the predictive mean (clipped to [0, 1]) of the model with factor f fixed to h and all other components
marginalised under W_{t−1}; ŷ_{g,t} likewise; both are F_{t−1}-measurable. Define the loss difference
d_t = (ŷ_{g,t} − y_t)² − (ŷ_{h,t} − y_t)² ∈ [−1, 1] and the e-process
E_t^{f: h ≻ g} = ∏_{i≤t} (1 + λ_i d_i), λ_i ∈ [0, 1/2] predictable (plug-in Kelly: λ_i = clip(mean_{<i} d /
(var_{<i} d + mean² ), 0, 1/2), or ONS).
Report "transfer by h beats g for factor f" when E_t ≥ 1/α. Two certificates per factor are the ones the paper
needs: h ≻ ∅ (routing beats pooling: the mechanistic-role claim) and mix ≻ ⊥ (any transfer beats none: the
no-negative-transfer claim). Averaging e-processes over h with prior weights gives one e-process for "some routing
beats pooling" without a Bonferroni correction (an average of e-values is an e-value).

**Pseudo-code.**
```
precompute from sources: β_{s,f}, r_s, T_s; for each σ: m_σ, k_σ (cells, dispersions, remainder s_σ²); prior π
W ← π;  D ← ∅;  E[f, h, g] ← 1
for t = 1..B:
    for σ in Σ: posterior under σ given D → m_{σ,t}(x), s²_{σ,t}(x) on unmeasured x        (n ≤ 20 Cholesky each)
    sample (σ_j, f_j)_{j≤M} from W × posterior;  x_t ← most frequent argmax_x f_j
    y_t ← experiment(x_t);  D ← D ∪ {(x_t, y_t)}
    W(σ) ← W(σ) · N(y_t; m_{σ,t}(x_t), s²_{σ,t}(x_t))^η;  normalise
    for f, h, g: d ← (ŷ_g − y_t)² − (ŷ_h − y_t)²;  E[f,h,g] ← E[f,h,g] · (1 + λ_t d)
    emit certificates {(f, h ≻ g) : E[f,h,g] ≥ 1/α}
```
Cost per step for BH: ≈ 650 models × (20² · 264) flops ≈ 7·10⁷; the whole BH sweep (15 targets × 5 seeds × 20
steps) is well under a CPU-minute in vectorised numpy.

**What the LLM is for.** Only π^{LLM}. Its votes become mass λ on structures; nothing else it says is used. The
theorem below bounds what a wrong π^{LLM} can cost.

### 1.3 Closest published work and the precise difference

1. **RGPE** (Feurer, Letham, Hutter, Bakshy, "Practical transfer learning for Bayesian optimization", arXiv
   1802.02219; TMLR 2022). Ensemble of one GP per source plus the target GP; weights are bootstrap frequencies of
   having the lowest pairwise ranking loss on the target observations; EI on the ensemble; a dilution heuristic
   removes sources. Difference: RGPE's hypotheses are *whole sources* with one weight each, so a source that is
   right for the ligand profile and wrong for the base profile cannot be used for one and not the other (Prop. 3 in
   `CONTEXT.md`: any single global weighting has irreducible bias when roles are factor-specific). IBT's members are
   factor-level invariance sets indexed by attributes, with whole-source members as a subset. Weights are
   prequential likelihoods (a posterior with a regret bound and an e-value reading) instead of bootstrap ranking
   frequencies with no guarantee; acquisition samples structures instead of taking EI on a fixed ensemble;
   dilution is replaced by the no-transfer member of the class and by Theorem 1.
2. **Invariant causal prediction** (Peters, Bühlmann, Meinshausen, JRSS-B 2016) and its sequential version
   (Pfister, Bühlmann, Peters, "Invariant causal prediction for sequential data", JASA 2019). ICP tests, for each
   candidate predictor set, whether Y | X_S is invariant across environments and intersects the accepted sets.
   Difference: ICP searches over *predictor sets* on passively observed data to recover causal parents; IBT
   searches over *pooling sets of environments* (which campaigns share a factor's profile), the quantity that
   decides how far to transfer, on data that are being collected adaptively for optimisation with a budget of 20,
   and uses e-processes (optional stopping and adaptive design are free) rather than fixed-level tests. The
   coarse-to-fine lattice ∅ ⊃ a_k ⊃ a_k ∧ a_j ⊃ ⊥ is the ICP acceptance structure transported to pooling.
3. **Testing by betting / e-processes for bounded means and the information-theoretic analysis of TS**
   (Shafer, JRSS-A 2021; Waudby-Smith & Ramdas, JRSS-B 2024, "Estimating means of bounded random variables by
   betting"; Russo & Van Roy, JMLR 2016, "An information-theoretic analysis of Thompson sampling"). IBT uses the
   first two as-is for the certificates and the third for the regret theorem. Difference is the object tested and
   bounded: the null is "transfer under h does not reduce one-step predictive error over g at the designs the
   optimiser chooses", which is exactly the decision-relevant no-negative-transfer statement, and the TS prior is a
   mixture over a finite structure class, which makes the entropy term in the regret bound a structure entropy.
   To my knowledge no transfer-BO method has an anytime-valid certificate of transfer benefit, and no BO method
   uses e-processes.

Also related, with one-line distinctions: multi-task GP / ICM (Bonilla et al. 2008; Swersky et al. 2013): one task
covariance for all inputs, estimated from ≤ 20 target points; cannot express factor-specific relatedness. FSBO
(Wistuba & Grabocka, ICLR 2021), ABLR (Perrone et al. 2018), HyperBO (Wang et al. 2024): meta-learned shared
representations; need many tasks and gradient training; a learned task embedding is again a global similarity.
GP-Hedge (Hoffman, Brochu, de Freitas, UAI 2011): Hedge over acquisition functions with bandit feedback; IBT hedges
over generative structures with full-information log loss (every observation scores every structure), which is why
the regret is log|Σ| and not √(T|Σ|). Model selection in bandits (CORRAL, Agarwal et al. 2017; regret balancing,
Pacchiano et al. 2020; Cutkosky et al. 2021): base learners are policies run in a master; here base hypotheses are
models that all read the same data. Conservative bandits (Wu et al. 2016): a cumulative-reward constraint versus a
baseline policy; IBT's safety is about structural decisions and is anytime-valid. πBO (Hvarfner et al., ICLR 2022)
and LLAMBO / GOLLuM: a prior on the *optimum's location* or on values; IBT's LLM prior is on *structure*, and
Theorem 2(b) prices it. Simchowitz et al. (COLT 2021, "Bayesian decision-making under misspecified priors"): general
misspecified-prior TS bounds; the mixture-prior argument in Theorem 2(b) is a one-line special case tailored to
"LLM mass λ on possibly wrong structures". Grünwald ("The e-posterior", Phil. Trans. A 2023): e-values as posterior
surrogates; used in Section 2.

### 1.4 Theorem

Assumptions. (A1) Outcomes y_t ∈ [0, 1]; predictive means clipped to [0, 1]. (A2) Designs x_t are chosen by any rule
measurable with respect to F_{t−1} = σ(x_1, y_1, .., x_{t−1}, y_{t−1}) (TS with external randomness included). For
part (b) only: (A3) under each σ the mean reward is linear in a fixed d-dimensional feature φ(x) (one-hot levels and,
for interaction / whole-table members, cell indicators, so d ≤ |X|) with Gaussian prior on the coefficient and
1-sub-Gaussian noise after scaling, and the structure is drawn σ* ~ π_0.

**Theorem (safety and the price of structure).**

(a) *Anytime-valid no-negative-transfer certificate.* Fix f, h, g and define d_t and E_t as in 1.2 with predictable
λ_t ∈ [0, 1/2]. Under the null H_0^{h≻g}: E[d_t | F_{t−1}] ≤ 0 for all t (transfer by h does not reduce expected
one-step squared error relative to g at the queried designs), E_t is a nonnegative supermartingale with E_0 = 1,
hence P_{H_0}(∃ t ≤ B : E_t ≥ 1/α) ≤ α. Consequently any rule that adopts h over g only once E_t ≥ 1/α adopts a
non-improving transfer with probability at most α, simultaneously over all stopping times and under the adaptive
design, with no distributional assumption beyond (A1). The prior-weighted average over h of these processes is an
e-process for the intersection null "no routing beats g", so "some transfer helps for factor f" is certified without
a multiplicity correction. If instead h improves over g with E[d_t | F_{t−1}] = m > 0 and conditional variance ≤ v,
the plug-in Kelly bet grows at rate ≥ m²/(2(v + m²)) nats per observation, so the certificate appears after about
2 log(1/α)(v + m²)/m² observations.

(b) *Bayesian regret of TS over the structure mixture, and the bounded price of a wrong LLM prior.* Under (A3), TS
with prior π over σ (and the Gaussian priors within σ) satisfies
E[ Σ_{t≤T} ( y(x*) − y(x_t) ) ] ≤ √( ½ d T H_π(x*) ),  H_π(x*) ≤ H_π(σ) + E_π[ H(x* | σ) ].
If the algorithm uses π_λ = (1 − λ) π_0 + λ π^{LLM} while σ* ~ π_0 (the LLM may be arbitrarily wrong), then
E_{π_0}[ Regret_T(TS(π_λ)) ] ≤ (1 − λ)^{−1} · √( ½ d T H_{π_λ}(x*) ).
If π^{LLM} is a point mass on σ*, H_{π_λ}(σ) ≤ h_2(λ) + (1 − λ) H_{π_0}(σ): the structural entropy term shrinks by the
factor (1 − λ) up to one bit. With λ = ½ a wrong LLM costs at most a factor 2 in Bayesian regret, and a right LLM
removes half the structural entropy.

*Proof idea.* (a) 1 + λ_t d_t ≥ 1 − ½ > 0 by (A1); E[1 + λ_t d_t | F_{t−1}] = 1 + λ_t E[d_t | F_{t−1}] ≤ 1 under the
null because λ_t is predictable; Ville's maximal inequality for nonnegative supermartingales gives the time-uniform
bound; (A2) is all that is needed about the design because the null is stated conditionally on F_{t−1}. Averaging
supermartingales with weights summing to one preserves the supermartingale property. The growth rate is the
second-order expansion of E log(1 + λ d) at the Kelly λ. (b) Russo & Van Roy 2016, Prop. 1 (regret ≤ √(Γ̄ H(A*) T))
and Prop. 5 (Γ_t ≤ d/2 whenever the mean reward is linear in a d-dimensional parameter, for *any* prior on the
parameter; a mixture over σ of Gaussians is such a prior). The entropy inequality is the chain rule
H(x*) ≤ H(x*, σ) = H(σ) + H(x* | σ). The misspecification factor is a change of measure: π_0(σ) ≤ π_λ(σ)/(1 − λ)
pointwise and the per-σ conditional law of (θ, noise) is the same under both priors, so the expectation of the
nonnegative pseudo-regret under π_0 is at most (1 − λ)^{−1} times its expectation under π_λ, which is the
well-specified Bayesian regret of TS(π_λ). The entropy of a mixture is at most h_2(λ) plus the mixture of entropies.

*Remark (identification rate, frequentist).* Fix σ* and a wrong σ. Conditional on F_{t−1}, the log posterior odds
of σ against σ* change by log N(y_t; m_σ)/N(y_t; m_{σ*}), whose expectation under σ*'s predictive is
−KL(N(m_{σ*,t}, s²_{σ*,t}) ‖ N(m_{σ,t}, s²_{σ,t})) ≈ −(m_{σ*,t} − m_{σ,t})² / 2s². Whenever the two structures disagree
at the chosen design by Δ, the wrong one loses Δ²/2s² nats; TS over structures chooses such designs with
probability ≈ W(σ) + W(σ*) because the two argmaxes differ. So a correct hypothesis that is sharp (small s² because
small within-cell dispersion) and distinct (large Δ) wins the mixture in O((s²/Δ²) log(1/π(σ*))) observations, after
which acquisition runs under a tight prior; this is the gain mechanism, and it is the one that the one-shot gate
lacks.

*Honesty about constants.* At T = 20 the regret bound of (b) is loose numerically (for SUZUKI d ≈ 20, so the
right-hand side is ≈ 14 √H). Its content is structural: the entropy of a finite structure class and the factor
(1 − λ)^{−1} replace |X|- or γ_T-dependent terms, and the bound is what the synthetic study (Section 3) checks
qualitatively. Part (a) is tight and is the result to headline; its certificates will fire within 20 observations
only where per-observation loss gaps are large (SUZUKI ligand; probably ARYL aryl_bromide), which is the right
behaviour for a claim the paper makes with error control. The acting weights W are much faster than the
certificates; the paper should say that the *decisions* are soft and the *claims* are certified.

### 1.5 Why it should beat RGPE, multi-task GP and FSBO on these tables

Mechanisms. (1) Factor-level invariance sets are the right hypothesis class for these tables: on SUZUKI no source
shares both attributes with any target (4 × 3 design), so any whole-source weighting (RGPE, ICM, any task
embedding) is wrong for at least one factor of every source, while IBT routes each factor separately. (2) Source-
only dispersions make correct hypotheses sharp, so the posterior over Σ moves in a few observations; RGPE needs
≥ 3 target points before any weight departs from uniform and its first two picks come from the uniform ensemble
mean (= the `uniform` arm, 10 steps on SUZUKI). (3) The class contains the `uniform`, `AttributeRouting`, `hybrid`,
`full` and single-source members, so IBT is never structurally poorer than the best existing arm or than RGPE's
ensemble; it adds reweighting from target data and structure-aware acquisition. (4) ICM estimates a task covariance
from ≤ 20 points and 5 sources; FSBO needs many tasks and GPU training; both are global-similarity models.

Predicted means (steps to 95 %, same protocol as `seq_eval.py`; present best arm in brackets; RGPE / ICM are my
expectations for the baselines now being added):

| Table | present best | IBT predicted | RGPE / ICM expected | floor (mean cells ≥ 0.95) |
|---|---|---|---|---|
| T1 SUZUKI (12 × 308) | 2.92 chem_role, 3.42 data | 2.4–2.8 with LLM prior; 2.8–3.1 without any LLM input | 6–9 / 6–9 | 11.4 of 308: ≈ 1.3 |
| T2 BH (15 × 264) | 4.93 chem_role = tanimoto, 5.07 flat | 3.8–4.5 (whole-condition routed by halogen is in the class; top-1 transfer 0.70–0.93) | 5–6 / 5–7 | 5.4 of 264: ≈ 1.5 |
| T3 AMIDE (10 × 96) | 8.10 tanimoto (full), 8.40 data | 7.0–8.5; honest central guess 7.8 | 7.5–9 / 8–10 | 2.6 of 96: ≈ 2 |
| T4 DEOXYF (37 × 20, B = 8) | 2.53 chem_role, 2.57 flat | 2.3–2.6 | 2.6–2.9 / 2.7–3.0 | 2.1 of 20: ≈ 1.6 |
| T5 ARYL (64 × 24, B = 8) | 2.95 chem_role, 3.06 tanimoto | 2.7–2.9 (aryl_bromide ∧ imid_c2 cell has 4 sources; data-best attribute enters by evidence, not by the chemist) | 3.0–3.3 / 3.0–3.4 | 2.8 of 24: ≈ 1.7 |

The honest headline is not "large gains on T1" (headroom is ≈ 1 step) but: matching the correct-role arm on T1
without trusting the LLM; beating every present arm and the transfer-BO baselines on T2; and never losing on T3–T5
with a certificate that says so. The gain over the present `data` arm (3.42 → ≈ 2.9 on T1, 7.27 → ≈ 4.3 on T2) is
the cleanest demonstration that target-side reweighting repairs source-side mistakes.

How it fails on T2 / T3.

- *Misspecified Gaussian predictive.* Yields are zero-inflated and bounded; one zero at a design where a sharp
  hypothesis predicted 0.6 wipes that hypothesis out even if the zero is an outlier. Mitigation: tempered η ∈
  {½, 1}, chosen on sources only; a Student-t predictive (scale mixture) if needed; and Section 2's nonparametric
  weights as a robustness check. Theorem (a) does not depend on the Gaussian form.
- *T3: the true structure is not in Σ.* On AMIDE interactions carry 28–39 % of the variance and no attribute cell
  shows invariance of anything (all role coefficients have CIs covering 0). Then W concentrates on single-source
  whole-table members and IBT degenerates to a Bayesian RGPE: expect ≈ tanimoto-full (8.1), i.e. no gain, with
  the no-transfer member guaranteeing no loss. Adding attribute-cell pairwise-interaction members
  (`interaction.py` tables) is the only lever; its evidence table shows little to transfer.
- *T2: weight dilution and overconfident cells.* BH has K = 3 attributes, a 22-level additive factor and 5 campaigns
  per halogen cell; many members have similar predictive quality, so W moves slowly and TS behaves like `flat`
  (≈ 5.1). Dedupe by induced set and a mild prior over the lattice (coarser first) help. Dispersion from 2–4
  sources is itself noisy: use an inverse-gamma prior on v with LOO-calibrated scale and a floor v_min, calibrated
  on sources only.
- *First-pick dominance.* With budget 8–20 and floors near 1.5, the mean is dominated by the first two picks. If
  neither the LLM nor the source-LOO prior is informative, the mixture is diffuse at t = 1 and the first pick is a
  consensus pick, which on SUZUKI resembles `flat` (8 steps). The source-LOO prior repairs SUZUKI; on BH it was
  misleading (data arm 7.27) and must be repaired by target evidence in the first 2–3 observations, which is the
  concrete test of the gain mechanism.

### 1.6 Implementation plan (≤ 2 weeks, one engineer, CPU)

Reuses `memory.main_effects`, `memory.ConditionTransfer`, `interaction.pair_interactions`, the campaign loaders in
`scripts/mech_role/tables.py`, and the protocol constants, seeds, metric and bootstrap of `seq_eval.py` (as
`transfer_bo.py` does). New module `chemharness/invariance.py` (≈ 500 lines) plus a driver
`scripts/mech_role/ibt_eval.py`.

- Days 1–2. Hypothesis enumeration with induced-set dedupe; source-only statistics (cell means, dispersions with
  (1 + 1/|S|), remainder variances per form, v_0, v_min); priors π^{data} (LOO log score on sources) and π^{LLM}
  (vote distributions from `llm_roles/*.json`). Unit tests: a member equals `AttributeRouting` + `OnlineCorrector`
  when v is homoscedastic and W is a point mass.
- Days 3–4. Vectorised Gaussian posteriors for all members (shared one-hot features; batched Cholesky, n ≤ 20);
  prequential weights with η; e-processes with plug-in Kelly λ_t; certificate logging per (target, factor, h, g).
- Days 5–6. Acquisition: TS over structures with M samples; EI on the mixture (for comparability with RGPE); IDS
  over structures as an ablation. Plug into the `SequentialPlanner` protocol.
- Days 7–8. Full sweep on the five tables with the existing seeds; paired deltas against every arm in
  `runs/results/mech_role/seq/*.json` and against RGPE / ICM from `transfer_bo.json`. Ablations: λ = 0 (no LLM),
  κ = 0 (no source prior), η → 0 (no target reweighting: recovers the present gate), hard-certificate-only routing,
  M = 1 vs 64, no whole-table members, no lattice depth 2.
- Days 9–10. Synthetic study with planted invariance (campaign profiles drawn per attribute cell; vary |Σ|,
  dispersion, noise, LLM correctness and λ): check that steps-to-95 % scale with log|Σ|, that a wrong LLM costs
  ≤ (1 − λ)^{−1} empirically, and that certificate error ≤ α under adaptive design. Robustness: zero-inflation,
  tempered η.
- Days 11–12. Certificate tables per factor and table (fraction of targets with h ≻ ∅ certified at α = 0.1; the
  anytime-valid form of the paper's scientific question). Optional: static RxnOptBench items that come from tables
  with several substrates, using the mixture's most-probable-optimum as the picker (the measured rows play the
  role of the target observations); skip if the loaders do not expose campaign structure.
- Days 13–14. Figures (e-process trajectories per factor on SUZUKI / BH; W over time; regret vs log|Σ| on
  synthetic), write-up, repro script.

### 1.7 Paper title

"Betting on Invariance: Anytime-Valid Factor-Level Transfer for Few-Shot Experimental Optimisation"
(alternatives: "Which Past Experiments Are Exchangeable with Mine? Invariance Hypotheses, E-Processes and
Thompson Sampling for Transfer across Campaigns"; "Transfer as Invariance: Structure-Level Thompson Sampling with
Certified No-Negative-Transfer").

---

## 2. Algorithm 2 — CET: Conformal-Exchangeability Transfer (assumption-light variant)

Shares Σ, the source-only statistics and the acquisition of IBT; replaces the Gaussian prequential weights by
exchangeability martingales, so that both the weights and the certificates need no likelihood at all.

1. **Core idea and sketch.** Hypothesis h for factor f (or form h_0) says the target is exchangeable with the
   campaigns in its cell. Because every source is fully measured, this can be tested at the very design just
   queried: after a within-campaign standardisation (rank or centred relative scale), the target's value at x_t
   should be an exchangeable member of {ȳ_s(x_t) : s ∈ S^h} ∪ {y_t}. The smoothed conformal p-value p_t = (#{s : ȳ_s(x_t) > y_t} +
   U · #{values equal to y_t, the target's own included}) / (|S^h| + 1), U ~ Unif[0, 1], is, under exchangeability
   given F_{t−1} and x_t, exactly Unif[0, 1] and independent of the past (adaptive x_t is harmless because the comparison set is formed at the same design). A test
   martingale M_t^h = ∏_i b(p_i) with a betting function b ≥ 0, ∫ b = 1 (simple-jumper or a power mixture b(p) =
   ∫ κ p^{κ−1} dκ) grows when the target is systematically outside its cell. Weights are the e-posterior
   W_t(h) ∝ π(h) / M_t^h; the point prediction under h is the cell mean as in IBT; acquisition as in IBT with the
   mixture of predictions and a nonparametric spread (cell quantiles) in place of Gaussian posteriors.
2. **Closest work.** Vovk, Nouretdinov, Gammerman (ICML 2003, "Testing exchangeability on-line") and Vovk (Stat.
   Sci. 2021, "Testing randomness online"): conformal test martingales for a single stream; CET tests
   exchangeability *across environments within an attribute cell* as a transfer hypothesis and does so under an
   adaptive design by conditioning on the queried design. Grünwald (2023, "The e-posterior"): e-values as posterior
   surrogates; CET uses exactly this to turn martingales into weights, which to my knowledge has not been done for
   transfer. Pfister et al. (JASA 2019): sequential invariance tests for causal discovery; CET's objects are pooling
   sets and the output drives acquisition.
3. **Theorem.** Under H_h (conditional exchangeability of the standardised target value with the cell's values at
   the queried design, for every t), the p_t are conditionally uniform on {1/(|S|+1), .., 1} (with the randomised
   tie-break, exactly uniform on [0, 1]) and independent of F_{t−1}; hence M_t^h is a nonnegative martingale with
   M_0 = 1 and P_{H_h}(∃ t : M_t^h ≥ 1/α) ≤ α for any adaptive design. Proof: conformal exchangeability plus Ville.
   Power remark: with |S| = 3 the p-value takes four values and a single observation carries ≤ log 4 nats against
   h, so certificates need |S| ≥ 4 to be useful within 8–20 observations; cells on SUZUKI (3) are borderline, on
   BH (4), DEOXYF (15–18) and ARYL (7) fine.
4. **Why / where it beats baselines; failures.** It cannot beat IBT when IBT's Gaussian model is adequate (less
   power per observation); it should beat IBT on the zero-inflated tables (AMIDE, DEOXYF) if IBT's weights are
   found to over-react, and it beats RGPE / ICM for the same structural reasons as IBT. Predicted: within ±0.3 of
   IBT on T1 / T2 / T5, possibly −0.5 on T3 / T4 if zero-inflation hurts IBT. Fails when the target's scale is
   far from the cell's (standardisation with ≤ 3 target points is noisy; use rank-based standardisation) and when
   cells are small (power).
5. **Plan.** Two extra days on top of IBT's code path (p-values at the queried design, betting function, e-posterior
   weights, nonparametric spread for sampling); evaluate as an ablation row in the same sweep.
6. **Title.** "Exchangeable with Whom? Conformal Test Martingales for Safe Transfer across Experimental Campaigns".

---

## 3. Shared evaluation, ablations, and what would falsify the claims

- Protocol: identical to `seq_eval.py` / `transfer_bo.py` (leave-one-campaign-out, same budgets, seeds, metric,
  campaign bootstrap, Holm correction for the paired comparisons already used in the paper).
- Primary comparisons: IBT vs RGPE, vs ICM, vs the best present arm per table, vs `uniform`/`cold` (safety).
  Secondary: certificate tables; the η → 0 ablation (recovers today's gate) is the direct test of "target-side
  reweighting is where the gain comes from".
- Falsifiers: (i) IBT not better than `flat` on T2 within CI means the hypothesis class is too diffuse for 20
  observations and the paper's gain claim fails on the one table where it was expected; (ii) certificates firing on
  AMIDE at the nominal rate when the role coefficients are null means the certificate machinery is miscalibrated
  under adaptive design (check with label permutation of attributes, as in `gap_perm.py`); (iii) the synthetic
  study not showing log|Σ| scaling means TS over structures is not doing the work and the gain is from the model
  average alone.
- Reporting: the paper's scientific question ("is transferability decided by the role attribute?") gets its
  sequential, anytime-valid answer: per factor, the fraction of target campaigns in which "role ≻ pool" was
  certified, alongside the posterior weight on the role member at the end of the budget; wording stays "partially
  supported" where the certificates say so.

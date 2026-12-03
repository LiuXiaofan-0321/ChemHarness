# SEAM-GP: the learning upgrade of ARC-GP

Specification for the one-method, learning-centred successor of ARC-GP. Written against
`research/algo_brainstorm/CONTEXT_v2.md` and `chemharness/arcgp.py` only. ML terms throughout.

Reading guide: §0 design update from the shared-support ablation (decision-focused learning is the core, per-term
routing a validated choice); §1 name and statement; §2 model; §3 objectives, inference, complexity, pseudocode, mapping onto
`arcgp.py`; §4 how each task uses it; §5 theorems; §6 positioning; §7 the separability atlas; §8 evaluation
protocol and go/no-go numbers; §9 risks and fallback; §10 title and abstract; §11 two-week plan; Appendix: gradients,
Laplace details, canonical readouts.

---

## 0. Design update (shared-support ablation, received while drafting)

The ablation that was open in CONTEXT_v2 has finished and it changes the headline, not the model class:

- On the holdouts per-term routing gives no measurable gain over one shared support (+0.03 [−0.13, +0.19]; −0.11;
  Holm p = 1 everywhere; two holdouts have one factor, so routing is vacuous there).
- The Shapley split of v3's −3.67 steps over the contextual GP on T1: **decision-focused weights vs evidence weights
  −2.62 [−5.63, −0.62]**; per-term routing −1.12 (CI includes 0); their interaction −1.25; the private option 0.00.
  With evidence weights a shared-support ARC-GP ties the contextual GP.
- The MAP structure routes every factor the same way on T1 and on the holdouts; the T1 routing benefit comes from
  **averaging over many variants**, not from distinct per-term supports.

Consequences adopted throughout this spec:

1. **The core of the method is decision-focused learning of the transfer structure**: a generalised-Bayes (Gibbs)
   posterior over transfer hypotheses whose loss is the sequential-decision metric itself, replayed leave-one-source-out,
   with a learned bulk/tail tempering and a PAC-Bayes-calibrated temperature; the likelihood is used to *generate and
   calibrate* candidates, not to weight them. §3.2–3.3, Theorems 1–3.
2. **The ensemble is the mechanism**: the Gibbs posterior is kept as a mixture (never a MAP), and the candidate set is
   enlarged from a finite lattice to a continuous, learned family sampled from the evidence posterior
   (Proposition 3 says why averaging helps the walk loss).
3. **Per-term structure is a modelling choice to validate, not the claim**: the ANOVA split stays (it is the hypothesis
   class, the private/transfer gate for interactions and the object the atlas measures), but per-term context kernels
   shrink to one table-level centre by default (ω learned; the shared corner is the prior mean), and the paper reports
   the routing contribution as what it is. Theorem 4 predicts that per-term differences are below the detection
   threshold at these sizes, which is consistent with the ablation.
4. **Separability is measured, not claimed as the optimisation mechanism**: the atlas (§7) adds a *tail* separability
   (is the near-optimal set determined by main effects?) next to the *bulk* one (variance shares), because the ablation
   says bulk and tail disagree.

---

## 1. Name and statement

**SEAM-GP** — *Separable-Effect, Adaptive-Metric GP with decision-focused structure learning*.

SEAM-GP is a coregionalised ANOVA Gaussian process whose **transfer structure is learned for the optimisation objective
rather than for the likelihood**. The response of each task is split into orthogonal effect terms (main effects,
pairwise interactions, remainder) and each term has a task covariance
T_e = π_{e,0} 11ᵀ + Σ_q π_{e,q} exp(−Σ_g w_{e,q,g} d_g) + π_{e,I} I: a universal share, one or two context kernels with
continuous relevance weights w over a dictionary of per-feature task distances (Hamming per categorical attribute,
Tanimoto distance and its principal coordinates for the fingerprint, squared distances for real descriptors) and a
task-specific share; every ARC-GP support, every hand heuristic, the contextual GP and RGPE are corners of this space,
and no hand-defined category is selected. Learning has two stages with different objectives. **Stage A (bulk)**: because
levels act as replicates, the per-term marginal likelihood is closed form, so penalised evidence with a hierarchical
prior (Dirichlet share priors by term kind; a table-level relevance centre with learned per-term deviation ω; a
term-share prior learned across tables and across the 235 static sources) yields a calibrated *candidate ensemble* of
zero-shot predictors (Laplace samples over modes and over the number of components). **Stage B (tail, the core)**: the
ensemble is re-weighted by a generalised-Bayes posterior ρ(θ) ∝ p_A(θ)^λ exp(−η L_dec(θ)), where L_dec is the
leave-one-source-out *replayed walk loss* (position of the first near-optimal cell when a source's cells are visited in
the order of the zero-shot mean fitted on the other sources), η follows the PAC-Bayes exponential-weights rule and the
bulk/tail tempering λ ∈ [0, 1] is learned by nested leave-one-source-out; the target then re-weights the same ensemble
prequentially and acquires with EI/NOP. With C = 0 sources the same model and the same two-stage learning (evidence vs
decision-trained term-share prior over the static population) is the static/zero-source model, so one method serves
every task. The fitted model is also the paper's **separability atlas**: per effect, the variance separable from other
factors, its universal / context / task-specific split, the features its transfer depends on, and — new — whether the
*near-optimal set* is determined by main effects (tail separability), with an identifiability theorem and a learnability
index saying when these are measurable from (levels × tasks) data.

---

## 2. Model

### 2.1 Setting and notation (as in `arcgp.py`)

- A table has tasks c = 1..C (sources, fully measured after additive imputation) and a target t. All share a categorical
  full-factorial grid X with N cells, m ∈ {1,2,3} factors with L_f levels.
- `AnovaBasis` gives orthogonal projectors P_e of rank d_e for the terms e ∈ ℰ (main f; pairs; remainder), with kind
  k(e) ∈ {main, pair, rem}, Σ_e P_e = I − J/N.
- Standardised sources Y_s ∈ ℝ^{C×N} (`prepare_sources`); term coordinates B_e = Y_s Φ_e ∈ ℝ^{C×d_e}; Gram W_e = B_e B_eᵀ.
- Context of task c: categorical attributes a ∈ 𝒜 with values v_a(c); fingerprint bit-vector b_c ∈ {0,1}^{2048}; real
  descriptors z_c ∈ ℝ^{D_r} on some tables.

### 2.2 Feature groups and task distances (the "dictionary of distances")

A group g ∈ 𝒢 is a fixed, conditionally negative definite (CND) task distance d_g(c, c') ≥ 0 with d_g(c, c) = 0:

| group | distance | count |
|---|---|---|
| attribute a | Hamming d_a = 1[v_a(c) ≠ v_a(c')] | |𝒜| (de-duplicated as in `build_dictionary`) |
| fingerprint, global | Tanimoto distance d_fp = 1 − S_tan(c, c') | 1 |
| fingerprint, principal coordinates k = 1..D_f | d_{pc_k} = (u_k(c) − u_k(c'))², u = leading PCs of the centred Tanimoto kernel over **all** sequential-table tasks (unsupervised, shared across tables so the coordinates are comparable) | D_f = 8 default |
| real descriptor j | d_j = (z_j(c) − z_j(c'))², z standardised per table | D_r ≤ 30 |

Each continuous group is rescaled so that its mean over task pairs is 1 (so relevance weights are comparable across
groups). G = |𝒢| ≈ 3 + 1 + 8 + D_r. Any additional fixed PSD unit-diagonal kernel (for example the raw Tanimoto
similarity S_tan, to reproduce ARC-GP's `sim` corner exactly) may be added as a frozen component (§2.6).

Why distances rather than a linear metric on a feature vector: Hamming on attributes makes the attribute-match kernel an
exact corner (w_a → ∞), Tanimoto distance is CND so exp(−w d_fp) = e^{−w} exp(w S_tan) is PSD for every w ≥ 0 (Schur),
and a weighted sum of CND distances is CND, so every component kernel below is PSD by Schoenberg's theorem — no
projection step and no PSD repair.

### 2.3 Per-term task covariance (the SEAM kernel)

For term e with r_e ∈ {0, 1, 2} context components,

    K_{e,q}(c, c') = exp( − Σ_{g∈𝒢} w_{e,q,g} d_g(c, c') ),          w_{e,q,g} = exp(u_{e,q,g}) ≥ 0,
    T_e            = π_{e,0} 11ᵀ + Σ_{q=1}^{r_e} π_{e,q} K_{e,q} + π_{e,I} I,     π_e ∈ Δ^{r_e+1}, π_{e,I} ≥ π_min,
    Σ_e            = s_e² T_e.

T_e has unit diagonal: π_{e,0} is the share of term-e variance every task shares, π_{e,q} the share whose transfer
depends on context through the learned relevance vector w_{e,q}, π_{e,I} the share no other task predicts. The
**sum** over components is deliberate: the sources prefer additive combinations of attributes ("similar if either
matches") over single attributes, and a product kernel cannot express "either".

Parameters per term: θ_e = (π_e, u_e), p_e = (r_e + 1) + r_e G. Unconstrained parametrisation: additive-log-ratio for
π with the hard floor π_{e,I} = π_min + (1 − π_min)·softmax_I (keeps T_e invertible, as `pi_min` does now), u ∈ ℝ^G.

### 2.4 Full kernel and likelihood (levels act as replicates — unchanged)

    k((c, x), (c', x')) = Σ_e s_e² T_e(c, c') P_e(x, x'),

so the columns of B_e are i.i.d. N(0, s_e² T_e) and the per-term evidence with s_e² integrated under Jeffreys is exactly
`term_fit`'s node formula, now evaluated at continuous θ_e:

    ℓ_e(θ_e) = −(d_e / 2) log det T_e(θ_e) − (C d_e / 2) log tr( T_e(θ_e)^{-1} W_e ) + const.

The sufficient statistic of term e is W_e; the kriging weights and residual variance of the target row are
w_e(θ) = T_e^{-1} k_e, v_e(θ) = ŝ_e² (1 − k_eᵀ w_e) with k_e = T_e[sources, t], exactly as in `term_fit`.

### 2.5 Hierarchical prior (the learned part that keeps 10–64 tasks honest)

Three levels; every hyperparameter is learned by type-II maximum likelihood and validated by leave-one-table-out (§8).

**Within a table, across terms.**
- Share vector: (π_{e,0}, Σ_q π_{e,q}, π_{e,I}) ~ Dirichlet(α_{k(e)}), the split among the r_e components ~ Dirichlet(1).
  Hyper α_k ∈ ℝ³_+ per term kind (9 numbers).
- Relevance: u_{e,q} ~ N(m_table, ω² I_G). m_table ∈ ℝ^G is the table's shared relevance centre; ω is the per-term
  deviation scale. ω → 0 ties the context kernel across all terms (the contextual-GP / shared-routing corner); ω → ∞ is
  fully per-term routing. ω is learned per table by type-II ML on a grid {0.25, 0.5, 1, 2, 4} (log-units), so the
  "per-term vs shared" question of the open ablation becomes a continuous dial with its own evidence.
- Number of components: r_e ∈ {0, 1, 2} uniform a priori; the `private` option (π_{e,I} = 1) is kept as an explicit
  option with floor mass ε₁ as now; r_e = 0 is `pool`.

**Across tables (dev tables, then frozen).**
- α_k (shares by kind), and m_class ∈ ℝ³ with s_0²: the prior mean and spread of m_table entries by group class
  (attribute / fingerprint / descriptor). Attributes differ between tables, so only the class-level centre is shared.

**Across populations (dev tables' tasks + the static population: 1,160 questions from 417 source tables in 210
papers, of which 52 tables are crossed designs and 365 are one-factor-at-a-time).**
- Term-share prior with **effect hierarchy**. The measured atlas (coordinator, Stage-1 posteriors on the 8 tables) says:
  main effects carry 0.64 of effect variance on average (range 0.37–0.90; 0.75 of the across-task reproducible part);
  the per-factor main share φ_f ∈ [0.03, 0.84] has Spearman 0.91 with the factor's total effect size (dominant factors
  act through main effects, minor factors through interactions); about half of interaction variance is shared across
  tasks; the 52 crossed static tables give a main share of 0.61 [0.56, 0.67] against a white-noise reference of 0.46.
  So the prior over within-task shares ρ = (s_e² d_e / Σ s² d)_e is a Dirichlet whose mean is a *heredity* function of
  the factors' total effect sizes τ_f (the share of the task's variance attributable to factor f through any term):

      E[ρ_f]    ∝ τ_f · σ(a₀ + a₁ log τ_f)                     (main part of factor f grows with its size)
      E[ρ_{fg}] ∝ (τ_f τ_g)^{κ_h} · d_{fg}^{κ_d} · exp(b_pair)      (interactions inherit from their parents)
      E[ρ_rem]  ∝ (Π_f τ_f)^{κ_h / (m-1)} · d_rem^{κ_d} · exp(b_rem)

  with concentration a. Hyper (a₀, a₁, κ_h, κ_d, b_pair, b_rem, a): 7 numbers. With sources, τ_f is the transferable
  estimate from Stage A (so the prior of the cold-start structure S_⊥ and of every private term is informed by the
  factor's size in the sources); with no sources, τ is marginalised over its own population prior and updated
  prequentially from the measured cells. Learned from the exact ANOVA shares of every fully measured dev-table task, from
  the 52 crossed static tables (interaction shares) and from all 417 static tables (main-effect structure; in a
  one-factor-at-a-time design only main effects are identifiable, which the likelihood handles by itself because the
  interaction projectors are not observed). Validation is by paper-level splits (§8.3). This prior is the whole model
  when a task has no sources (§4.2–4.3).
- Within-main-term shares, posterior means over 18 terms: universal 0.27, attribute-dependent 0.33, similarity 0.16,
  task-specific 0.24 (grid floor 0.1); in 10 of 15 main terms with a similarity kernel, 1–3 additive attributes beat
  similarity alone and the best model is attributes plus a small similarity term. These are the initial values of
  α_main and of the class centres m_class (attribute groups above the fingerprint groups) and the reason the default
  component count is r_e ≤ 2 with one attribute-dominated and one fingerprint-dominated component. They are starting
  points of a learned prior, not fixed constants.

### 2.6 Corners (what the parameter space contains)

| existing object | SEAM-GP parameter setting |
|---|---|
| ARC-GP `pool` | r_e = 0 |
| ARC-GP `private` | π_{e,I} = 1 |
| ARC-GP `route:a` | r_e = 1, w on group a only, w_a → ∞ (K = G_a exactly) |
| ARC-GP additive support {a, b} | r_e = 2, one component per attribute, each w → ∞ |
| ARC-GP `sim` | one frozen component K = S_tan (or the learned exp(−w d_fp)) |
| whole lattice (`support_lattice`) | the finite set of the above; `simplex_nodes_k` = a grid over π |
| contextual GP (one task kernel for every effect) | ω → 0 and α_k → ∞·(fixed point): tied (π, u) across terms |
| ICM / MTGP with a free task matrix | not a corner (free B has no target row); SEAM-GP is the context-parametrised sub-family |
| RGPE-style source weighting | one term, nugget limit, hard (η → ∞) Gibbs weights (`CORNERS`) |
| hand heuristics `uniform/route/flat/similarity/data/gate` | BLUP limits as in `Corner` |
| zero-source hand rule (additive level means) | C = 0, ρ_inter → 0, equal main shares |
| zero-source SEAM-GP | C = 0, ρ ~ Dirichlet(γ(shape)) |

---

## 3. Learning objectives, inference, complexity

### 3.1 Objectives at a glance

| stage | objective | fits | data | role |
|---|---|---|---|---|
| A1 | per-term penalised evidence J_e(θ_e) = ℓ_e(θ_e) + log prior | (π_e, u_e) for each r_e ∈ {0,1,2} | W_e | candidate zero-shot predictors (**bulk**) |
| A2 | Laplace / Occam weights over modes and r_e | mixture p_A over candidates | W_e | calibrated proposal, not the final weights |
| A3 | table-level type-II for (m_table, ω) | hierarchy across terms | all W_e | shrink per-term routing toward the shared centre |
| **B1** | Gibbs posterior ρ(S) ∝ p_A(S)^λ exp(−η L_dec(S)) | weights of structures / ensemble members | LOSO replayed campaigns | **the core: decision-focused (tail)** |
| B2 | nested LOSO over λ ∈ {0, ¼, ½, 1}; η by the PAC-Bayes rule | bulk/tail tempering | LOSO replays | learned trade-off; v3 is λ = 0 with a structural prior, evidence weighting is λ = 1, η = 0 |
| C | prequential update on the target (exact Gaussian evidences) | structure × β × intercept | target observations | unchanged Stage 2 |
| D | meta: α_k, m_class, s_0, heredity (a₀, a₁, κ_h, κ_d, b_pair, b_rem, a) | hyperpriors | dev tables + static population | leave-one-table-out, then frozen |

### 3.2 Stage A — evidence: closed form, continuous parameters, candidate ensemble

For every term e and every r_e ∈ {0, 1, 2}:

1. Maximise J_e(θ) = ℓ_e(θ) + log Dir(π_e; α_{k(e)}) + Σ_q log N(u_{e,q}; m_table, ω² I) + log|∂π/∂(ALR)| by L-BFGS
   (analytic gradients, Appendix A). Starts: the ARC-GP corners (pool; each attribute group alone with w = 4, others
   −∞; fingerprint groups alone; attribute pairs for r = 2; the lattice MAP found by the current `term_fit`) plus R = 8
   random starts from the prior. Cluster converged points by ‖T_e(θ̂) − T_e(θ̂')‖_F < 10⁻³ into distinct modes.
2. Laplace evidence per mode: log Z_mode = J_e(θ̂) + ½ log det(2π H⁻¹), H = −∇²J_e(θ̂) (finite differences of the
   analytic gradient; p_e ≤ 60). The Occam factor penalises components whose relevance vector is poorly determined —
   this is the complexity control for r_e, replacing the lattice's size prior.
3. Options of term e: `private` (closed form, w = 0, v = tr W_e / dof, floor mass ε₁), `pool` (r = 0 mode), and the
   r = 1, 2 modes with the K_e ≤ 6 largest Laplace weights. Prior over r_e uniform. p_A(option) ∝ Z_mode · p(r_e),
   renormalised with the floors exactly as `p0_terms` does now.
4. Each kept mode gets S = 16 Laplace draws θ⁽ˢ⁾ ~ N(θ̂, H⁻¹) (rejecting draws with π_{e,I} < π_min). Each draw gives
   kriging weights w⁽ˢ⁾ = T_e⁻¹k_e and residual variance v⁽ˢ⁾ — the current node arithmetic of `term_fit` with the
   simplex grid replaced by posterior draws, including the spread term. The mode's summary (w̄, v̄) is their average
   (used by the `evidence` ablation); Stage B keeps the draws as ensemble members.

### 3.3 Stage B — decision-focused generalised Bayes (the core)

**Hypotheses.** A structure S assigns one option (and one Laplace draw) to every main term and `private`/`transfer` to
every interaction term, as in `decision_weights`; interactions transfer with their evidence-averaged non-private kriging
weights. The structure set is the pruned product (cap 512–4096) **with the draw index as part of S**, so the set is a
sample from the continuous Stage-A posterior rather than a finite lattice; v3's lattice is the special case "one node
average per option". K = |S| members.

**Loss.** For every held-out source j (leave-one-source-out, `nested_loso`): the zero-shot mean of S for j is
m_S^{(−j)} = Σ_e P_e Y_{−j}ᵀ w_{e,S}^{(−j)} with the kriging weights recomputed on the other C − 1 sources at the member's
*fixed* θ (cheap; the refit variant, which re-runs Stage A without j and matches modes by nearest T_e, is the robustness
check in §8.5). The loss is the replayed campaign: walk_j(S) = expected position of the first cell with ≥ 95 % of j's
maximum when j's observed cells are visited in decreasing m_S^{(−j)} (`walk_steps`, random ties, capped at B + 1),
normalised to [0, 1]: L_dec(S) = (1/n) Σ_j (walk_j(S) − 1)/B. This is the paper's metric itself; nothing is proxied.

**Posterior.**

    log ρ(S) = λ · log p_A(S) − η · n · L_dec(S) − log Z,     η = η_rule(K, n) = √(8 log K / n)   (`eta_rule`),

λ ∈ {0, ¼, ½, 1} chosen by nested leave-one-source-out (inner replays on C − 2 sources, outer walk on the held-out one;
`gibbs_weights` unchanged). λ = 0 is v3 (structural prior only; the evidence enters through the kriging weights inside a
member); (λ, η) = (1, 0) is pure evidence weighting. ρ is *never* collapsed to a MAP: Proposition 3 and the ablation
both say the mixture is the mechanism. The Stage-2 `StructurePlan` is ρ over the kept members.

**Tail-aware loss variants (ablations, same code path).** The censored tail log score of `csl_gate` (bulk/tail split at
r = 1.645), the argmax log score of `amls_gate`, and a Plackett–Luce *soft walk* (expected position under a softmax
with temperature τ over m_S) which is differentiable in θ and allows **SEAM-DF**: gradient fine-tuning of the members'
θ on the LOSO soft-walk loss through w = T⁻¹k (implicit differentiation; Appendix A). SEAM-DF is an ablation, not the
default: with n = 10–64 held-out sources end-to-end decision training is expected to overfit, and the Gibbs posterior
over evidence-generated candidates is the regularised version of the same idea.

**Target side (unchanged Stage 2).** Exact Gaussian evidences re-weight the members and the β grid prequentially,
intercept marginalised, EI / NOP acquisition. Ablation: a tail-aware prequential score (tempered likelihood `cfg.eta`
plus the censored score of the observations above the running best).

### 3.4 Stage A3 — the hierarchy across terms

Alternate two or three rounds: (i) per-term Stage A at the current (m_table, ω); (ii) m_table ← Laplace-weighted mean
of the û_{e,q} over terms and components, ω ← arg max on the grid {0.25, 0.5, 1, 2, 4} of Σ_e log Z_e(ω) (type-II).
Small ω means one shared context kernel for every effect (the contextual-GP / shared-support corner); the posterior of ω
is itself a reported separability quantity (routing heterogeneity, §7).

### 3.5 Stage D — meta-learning across tables and across the static population

- α_k (k ∈ {main, pair, rem}), m_class, s_0: maximise Σ_{tables} Σ_e log Z_e by Nelder–Mead on ≤ 15 hyperparameters,
  evidence only (no LOTO loop inside), with a weak hyper-hyper prior (log-normal, sd 1) because there are 5 tables.
- Heredity prior (a₀, a₁, κ_h, κ_d, b_pair, b_rem, a): maximise the Dirichlet log-likelihood of the exact ANOVA shares of
  all fully measured dev-table tasks + the marginal likelihood of the measured cells of the training-split static
  tables under the zero-source model (§4.2), where τ_f is marginalised over its population prior. Decision-trained
  variant (the static Stage B): Gibbs weights over a share grid with loss = 1 − P(picked = best) on the training split.
- Frozen as one YAML with a commit hash before any holdout or static test run.

### 3.6 Complexity

- Stage A per target: E terms × 3 values of r × (8 corners + 8 random starts) × ≈150 L-BFGS iterations ×
  O(C³ + p_e C²). For C = 64, p_e ≤ 50: ≈ 7 × 3 × 16 × 150 × 4.6·10⁵ ≈ 2·10¹⁰ flops ≈ 20–90 s in numpy per target.
  Hessians by finite differences of gradients: p_e + 1 gradient evaluations per mode.
- LOSO replays with fixed θ: C × K × O(C³ + N C); for C = 64, K = 512, N = 308: ≈ 10⁹ flops. Refit variant: ≈ C × Stage A
  with warm starts (20 iterations): ≈ 10 min per target.
- Stage 2: unchanged, O(K (n³ + N n)) per acquisition step.
- One LOTO pass over a 64-task table ≈ 1–2 CPU-hours; all five dev tables ≈ 4–6 h; static training split ≈ 15 min.
  Meta grids run on evidence, so no LOTO is nested inside a hyperparameter search.

### 3.7 Pseudocode

```
def seam_stage_A(Ys, basis, dist, hyper, m_table, omega):           # per table, sources only
    opts = {}
    for e in basis.terms:
        W = project(Ys, e) @ project(Ys, e).T                        # C x C Gram (existing)
        modes = [private_option(W, e)]                                # closed form
        for r in (0, 1, 2):
            for theta0 in corner_starts(r, dist) + random_starts(r, hyper, R=8):
                theta = lbfgs(lambda th: -J_e(th, W, dist, e, hyper, m_table, omega), theta0)
                modes.append(theta)
            modes = cluster_by_T(modes, tol=1e-3)
        for mode in modes:
            mode.logZ   = J_e(mode.theta) + 0.5*logdet(2*pi*inv(hessian(J_e, mode.theta)))
            mode.draws  = laplace_draws(mode, S=16, pi_min)
            mode.w, mode.v = [kriging(theta_s, dist, W, e) for theta_s in mode.draws]   # term_fit arithmetic
        opts[e] = top_k(modes, K=6, by="logZ", keep="private")
    return opts                                                       # p_A(option) ∝ exp(logZ) p(r), floors eps1

def seam_stage_A3(Ys, basis, dist, hyper):
    m_table, omega = hyper.m_class[class_of_groups], 1.0
    for _ in range(3):
        opts = seam_stage_A(Ys, basis, dist, hyper, m_table, omega)
        m_table = weighted_mean([mode.theta.u for e in opts for mode in opts[e]], weights=exp(logZ))
        omega   = argmax_grid([0.25, 0.5, 1, 2, 4], lambda om: sum_logZ(opts, om))
    return opts, m_table, omega

def seam_stage_B(opts, Y_src, basis, dist, budget, lam_grid=(0, .25, .5, 1)):
    S_set, logpA = product_structures(opts, cap=512, with_draw_index=True)   # as decision_weights/main_structures
    L = zeros(len(S_set))
    for j in sources:                                                 # LOSO replayed campaigns
        w_minus_j = kriging_without(j, S_set, dist)                   # theta fixed, C-1 sources
        m = zero_shot_mean(S_set, Y_src without j, w_minus_j)
        L += (walk_steps(m, near_j, obs_j, cap=budget+1) - 1) / budget
    L /= n_sources
    eta = eta_rule(len(S_set), n_sources)
    lam = nested_loso_select(lam_grid, opts, Y_src, L)                # inner replays on C-2 sources
    log_rho = lam*logpA - eta*n_sources*L;  log_rho -= logsumexp(log_rho)
    return StructurePlan(S_set, log_rho)                              # mixture, never argmax

def seam_target(plan, Y_src, basis, avail, cfg):                      # unchanged Stage 2
    model = TargetModel(arc_like(plan, Y_src), avail, plan=plan)
    for step in range(budget):
        mix = model.condition(O, y)                                   # prequential: members x beta x intercept
        x = acquire(model, O, y, rule=cfg.acquisition)
        observe(x)

def seam_zero_source(shape, measured_cells, y, candidates, hyper):    # static questions / cold start
    basis = AnovaBasis(shape)
    grid, logp = heredity_share_grid(shape, hyper, n=48)              # rho ~ Dir(gamma(shape)), tau marginalised
    plan = StructurePlan(names=grid_labels, w=zeros, v=[rho_e * N / d_e for rho_e in grid], logp=logp)
    model = TargetModel(empty_sources(basis), avail=all_cells, plan=plan)
    mix = model.condition(measured_cells, y)
    return argmax(prob_best(mix, candidates, draws=2000))             # 0-1 decision: P(candidate is the max)
```

### 3.8 Mapping onto `arcgp.py` (reuse, not rewrite)

| spec object | code |
|---|---|
| distances d_g, feature groups | new `distances.py`: `attribute_kernel`-style Hamming, Tanimoto + PCs, descriptors; replaces `build_dictionary` when `cfg.hset == 'metric'` |
| T_e(θ), K_{e,q}, gradients | new `seam_kernel.py` (Appendix A); unit test: w_a → ∞ reproduces `Dictionary['a:…']`, r = 0 reproduces `pool` nodes |
| J_e, L-BFGS, Laplace, draws | new `term_fit_metric()` returning a `TermFit` whose `hyps` are modes with `nodes` = Laplace draws; `_hyp_nodes` → `T(θ), k(θ)`; `term_fit`'s node averaging reused verbatim |
| p_A with floors | `ARCGP.p0_terms` unchanged |
| hierarchy (m_table, ω) | new loop in `ARCGP.fit` when `cfg.hset == 'metric'` |
| structures, LOSO walk, η, λ | `main_structures`, `nested_loso` (fixed-θ variant: skip the inner `term_fit`, recompute kriging only), `walk_steps`, `eta_rule`, `gibbs_weights`, `decision_weights` with `lprior ← λ·log p_A` |
| Stage 2 | `TargetModel`, `StructurePlan`, `Mixture`, `acquire` unchanged |
| zero source | `StructurePlan` with `w = 0`, `v` from the heredity grid; `TargetModel` without a source row |
| corners | `CORNERS`, `Corner` unchanged; new preset `'seam'`; ablation presets `'seam_lattice'` (A restricted to lattice corners), `'seam_shared'` (ω → 0), `'seam_evidence'` (λ = 1, η = 0), `'seam_map'` (argmax S) |

---

## 4. How each task uses the one model

### 4.1 Sequential tables (T1–T5, H1–H3), leave-one-task-out

Sources = the other tasks of the table. Stage A3 → candidate ensemble; Stage B → decision posterior ρ over members
(LOSO replays on the sources only, no target data); first pick = argmax of the prior mixture mean; then Stage 2
prequential re-weighting + EI/NOP until the budget. Outputs per target: steps to 95 %, the posterior over members, the
atlas readouts (§7) from Stage A and from ρ. Everything that touches the target is unchanged from ARC-GP; what changed
is how the prior mixture over structures is learned (continuous members, hierarchy, λ).

### 4.2 Static questions (1,160 questions, 417 tables, 210 papers)

No sources: C = 0, so T_e is irrelevant and the model is f ~ N(μ, Σ_e v_e P_e) with v_e = ρ_e N / d_e, ρ ~ Dirichlet
(heredity prior, τ marginalised), noise s_t², β scale grid, intercept marginalised — a `StructurePlan` with w = 0 and
a share grid instead of structures. Conditioning on the 2–5 measured cells (pooled over all questions of the same
table, de-duplicated, when they are from one table) re-weights the share grid prequentially (so a table whose measured
cells already contradict additivity moves mass to interaction shares) and the decision is argmax_c P(f(c) is the
maximum among the candidates) from 2,000 joint posterior draws (`joint_cov`). Learned parts: the heredity hyper
(Stage D) by evidence on the training papers and, as the static Stage B, Gibbs weights over the share grid trained on
the decision loss 1 − P(best) of the training questions with the same η rule — the exact analogue of "evidence vs
decision weights" in the sequential setting, which §8.3 tests. The hand rule (additive level means) is the corner
ρ_inter → 0 with equal main shares; in a one-factor-at-a-time table (88 % of the static tables) only main effects are
observable and the two coincide up to the shrinkage of level means, so the measurable headroom is in the 52 crossed
tables (main-effect prediction picks the best level 0.69 of the time there; random 0.52).

### 4.3 Zero-source start of a sequential task, and few sources

With C = 0 the sequential model *is* §4.2 (cold-start structure S_⊥ with the heredity share prior). With 1–2 sources
Stage A is prior-dominated (Theorem 4's learnability index is < 1), the Laplace modes sit at the hierarchy centre,
ρ is close to p_A^λ, and the model degrades gracefully to a shared-context GP with the meta-learned share prior — the
regime in which the LLM prior was found uninformative and in which no method should claim routing.

---

## 5. Theorems

Notation: n sources; d_e replicate columns of term e; B the budget; losses in [0, 1]; π a prior over a finite member set
of size K; ρ a posterior; R(S) = E_task[(walk(S) − 1)/B] the expected normalised walk loss on a new task of the table;
R̂_n its LOSO estimate.

### Theorem 1 (bulk–tail mismatch: evidence weighting can be decision-suboptimal). **New.**

*Setting.* Two zero-shot predictors S₁, S₂ for the same target family. S₁ has the larger marginal likelihood on the
sources (bulk fit) but its ranking of the top cells is wrong on a fraction q of the tasks; S₂ has smaller likelihood by
a factor exp(−Δ · d) per task (d = total replicate count), but ranks a near-optimal cell first on every task.

*Statement.* (a) The evidence mixture puts weight ≥ 1 − K e^{−nΔd} on S₁ and therefore has expected normalised walk loss
≥ q (1 − 1/B) − K e^{−nΔd}, independently of how wrong S₁'s top ranking is; the Gibbs posterior with η = √(8 log K / n)
puts weight ≤ e^{−η n q}/(1 + e^{−η n q}) on S₁ and has walk loss ≤ q (1 − 1/B) · e^{−η n q}/(1 + e^{−η n q}), which is
below the evidence loss as soon as q > √(8 log K / n)/n · log(…), i.e. for every fixed q once n is moderate. (b) For
*any* pair of predictors the excess expected walk loss of the evidence mixture over the decision mixture can be made
≥ ½ (1 − 1/B) with an arbitrarily large evidence gap Δ, because the marginal likelihood is a bulk functional (it
integrates whitened squared error over all N cells) while the walk loss depends on the order statistics of the top cells
only. (c) Conversely, the decision posterior's excess risk over the best member is at most the PAC-Bayes rate of
Theorem 2, uniformly over the evidence gap.

*Assumptions.* Exchangeable tasks within a table; the near-optimal set of a task has ≥ 1 cell; predictors fixed before
the comparison (or Theorem 2's caveat).

*Proof idea.* (a) Bayes-factor concentration: log evidence difference n d Δ is linear in the replicates, so the evidence
posterior is exponentially concentrated on the bulk-best predictor, independently of its tail behaviour; the walk loss
of S₁ is q(1 − 1/B) at least (a wrong top cell costs ≥ 1 step on a fraction q of tasks). (b) Construct the pair on a grid
with one dominant main effect and a small interaction that flips the argmax: S₂ = additive fit (near-optimal argmax,
poor bulk fit of the interaction), S₁ = interaction-transferring fit with the interaction's sign learned from sources
whose argmax cell differs; the likelihood gap scales with the interaction's variance share, the walk gap with the
probability that the transferred interaction moves the argmax. This is the mechanism the Shapley split measured
(−2.62 steps for decision vs evidence weights). (c) is Theorem 2. *Standard ingredients, new statement.*

### Theorem 2 (PAC-Bayes guarantee for the decision posterior with the evidence posterior as prior). **Standard, adapted.**

*Assumptions.* Tasks of a table are exchangeable; the member set and the prior π_λ ∝ p_A^λ are fixed before the LOSO
losses are computed (see caveat); losses ℓ_j(S) = (walk_j(S) − 1)/B ∈ [0, 1]; K members; n held-out sources.

*Statement.* With probability ≥ 1 − δ over the sources, simultaneously for all ρ,

    E_{S∼ρ} R(S) ≤ E_{S∼ρ} R̂_n(S) + [ KL(ρ ‖ π_λ) + log(2√n/δ) ] / (η n) + η / 8,

and the Gibbs posterior ρ ∝ π_λ exp(−η n R̂_n) is the minimiser of the right-hand side (Catoni/McAllester form). With
η = √(8 log K / n) and π_λ uniform the bound is R̂_n + √(log K / (2n)) · (1 + o(1)) — the `eta_rule` already in the code.
With π_λ = p_A^λ, KL(ρ ‖ π_λ) ≤ log K − λ · E_ρ log p_A + log Z_λ: a member the evidence likes costs less, a member the
evidence dislikes costs more — so λ is the price of disagreeing with the bulk, and §3.3's nested LOSO over λ is a
bound-minimisation up to constants.

*Caveats (stated in the paper).* (i) LOSO losses are dependent through the shared fits; the bound holds exactly for
exchangeable losses conditional on fixed members, approximately otherwise (uniform-stability argument of leave-one-out
estimators gives an additive O(1/n) term). (ii) p_A is computed on the same sources (data-dependent prior); the clean fix
is to compute p_A on the Gram statistics W_e and the losses on the LOSO replays with members' θ fixed — the two use the
same data, so either invoke a stability-based data-dependent-prior PAC-Bayes bound (standard) or report the bound as a
heuristic for η. The learning rate rule is not affected by the caveat.

*Proof idea.* Donsker–Varadhan change of measure + Hoeffding's lemma on [0, 1] losses (standard).

### Proposition 3 (why averaging over variants lowers the walk loss). **New (simple).**

*Assumptions.* On a task, members k = 1..K produce zero-shot means m_k = m* + ε_k with ε_k exchangeable, mean zero,
covariance σ² Σ₀ (any Σ₀), with pairwise correlation ρ̄ < 1 across members; m* ranks a near-optimal cell x* first by a
margin; walk(·) is the position of the first near-optimal cell under the induced order.

*Statement.* The expected walk steps of the mixture mean m̄ = (1/K) Σ_k m_k are ≤ the average expected walk steps of the
members, with strict inequality when σ² > 0 and ρ̄ < 1; the noise variance of m̄ is σ²(1 + (K−1)ρ̄)/K. For Gaussian ε,
E[walk(m̄)] = 1 + Σ_{x ∉ near} P(m̄(x) > m̄(x*)) and each term is increasing in the noise variance, so the reduction is
monotone in the number of effectively independent members. The same statement holds for the *decision mixture* ρ in
place of the uniform average, with variance Σ_k ρ_k² replacing 1/K — so an ESS-collapsed ρ (near-MAP) loses the
benefit, which is why `decision_weights` reports `ess` and why Stage B never takes an argmax.

*Proof idea.* P(m̄(x) > m̄(x*)) = Φ(−Δ(x)/√(2 v_x)) with Δ(x) = m*(x*) − m*(x) > 0 and v_x the noise variance of the
difference; monotone in v_x; averaging reduces v_x by the stated factor. Covers the "benefit comes from averaging over
many per-term variants" finding and predicts that enlarging the member set with Laplace draws (continuous family) helps
only through independent variants, not through more copies of the same routing.

### Theorem 4 (identifiability and sample complexity of per-term relevance; the learnability index). **New statement, standard tools.**

*Setting.* B_e ∈ ℝ^{C×d_e} with i.i.d. columns N(0, s² T(θ*)), θ* interior to a compact Θ with π_I ≥ π_min, p = p_e
parameters, n_p = C(C−1)/2 task pairs with distance vectors d_{cc'} ∈ ℝ^G.

*(a) Identifiability.* Necessary: n_p ≥ p (for C = 10 and r = 1 this is G ≤ 43; r = 2: G ≤ 21). Sufficient for local
identifiability: the Jacobian of (π, u) ↦ (T_{cc'})_{c<c'} has rank p at θ*; for distance designs in general position
this holds whenever n_p ≥ p (analytic map, full rank at one point ⇒ full rank off a proper subvariety). Sharp failure:
if r = 1 and the only active group is one binary (Hamming) group, (π₀, π₁, w) is not identifiable — a universal share
and a soft match are aliased; the canonical readouts of Appendix C (universal share = correlation the two least similar
tasks share) resolve it and coincide with the lattice's `route` for this case.

*(b) Rate.* Let J̃ = (T^{-1/2} ⊗ T^{-1/2}) ∂vec T/∂θ at θ* (whitened Jacobian) and ν_e = λ_min(J̃ᵀJ̃)/C (per-task information
strength). The Fisher information of θ_e is (d_e/2) J̃ᵀJ̃ ⪰ (d_e C ν_e / 2) I_p, so every unbiased estimator has
E‖θ̂ − θ*‖² ≥ 2p/(d_e C ν_e), and the penalised MLE satisfies, with probability ≥ 1 − δ, for d_e C ν_e ≥ c₀ (p + log 1/δ) L²,

    ‖θ̂_e − θ_e*‖ ≤ c₁ √( (p + log(1/δ)) / (d_e C ν_e) ),

L the smoothness constant of the whitened map on Θ. Every atlas readout that is Lipschitz in θ (shares, relevances,
N_eff) inherits the rate. For T = π₀11ᵀ + (1−π₀)I the information is (d/2)[1/π₀² + (C−1)/(1−π₀)²], i.e. ν ≈ (1−π₀)⁻²:
the known "levels × tasks" law is the universal-share case. For local directions on generic descriptors ν_e grows with
C (information up to d_e C²), so the bound is conservative there; the synthetic study measures the slope.

*(c) Learnability index.* Λ_e = d_e C ν̂_e / p_e, computed from the data at θ̂. Λ_e ≳ 10: the term's relevance is
determined by its own replicates; Λ_e ≲ 1: the hierarchy (m_table, ω, α) decides and the readout is the prior's. It is
reported per term and table in the atlas.

*(d) Corollary (per-term vs shared routing is a model-selection problem with a threshold).* The Laplace comparison of
per-term parameters (Σ_e p_e) against one shared parameter (p) prefers the truth with probability ≥ 1 − δ iff
Σ_e d_e KL(Σ_e(θ_e*) ‖ Σ_e(θ̄)) ≥ ((Σ_e p_e − p)/2) log(Σ_e d_e C) + c(δ), θ̄ the KL-projection onto the shared family;
since KL ≈ ¼‖whitened difference‖_F², per-term differences smaller than ≈ √(2 Δp log(d_e C) / (d_e C)) per task pair are
undetectable. At the dev/holdout sizes this threshold is above the measured per-term differences except possibly on T1,
which is the ablation's finding (MAP routes all factors the same way; routing −1.12 with CI covering 0).

*Proof idea.* (a) inverse function theorem on an analytic map; dimension count. (b) Hanson–Wright / Bernstein
concentration of the p whitened quadratic statistics ⟨J̃_k, Ŵ − Σ⟩ with d_e replicates, uniform over an ε-net of Θ;
local strong convexity of −log det T − C log tr(T⁻¹W) at θ* with curvature ≥ d_e C ν_e/2; standard M-estimation
localisation (van der Vaart–Wellner / Spokoiny finite-sample Wilks). (d) Schwarz–Laplace consistency with the per-term
replicate counts.

### Remarks on what is *not* claimed

- No meta-learning bound across tables: with 5 dev tables any such bound is vacuous and is not stated as a theorem.
- The corner statements (ARC-GP lattice, contextual GP, RGPE, hand heuristics as parameter settings) are verifications,
  listed in §2.6, not theorems.
---

## 6. Positioning (exact differences)

The one-line difference to all of them: every listed method learns its transfer structure by (marginal) likelihood or
by a ranking proxy on the *source models*; SEAM-GP learns the transfer structure of a multi-task GP by generalised Bayes
on the *replayed decision metric* with a PAC-Bayes-calibrated temperature and a learned bulk/tail tempering, over a
per-effect hypothesis class whose candidates come from a closed-form evidence.

| method | what is learned, by what objective | task covariance / zero-shot for a new task | relation to SEAM-GP |
|---|---|---|---|
| **FSBO** (deep-kernel GP meta-trained across tasks, per-task fine-tuning) | NN feature map on inputs, by pooled marginal likelihood | none explicit; transfer through shared input features; needs hundreds of tasks | likelihood-trained (bulk); no task context; no effect decomposition. SEAM-GP has no NN, uses 10–64 tasks, and weights by the decision loss |
| **HyperBO** (meta-learned GP prior: mean + kernel hyperparameters) | GP prior by pooled NLL/KL, tasks i.i.d. from one GP | none; each new task independent given the prior | equals SEAM-GP's zero-source limit with an evidence-trained share prior (λ = 1, η = 0, C = 0). SEAM-GP adds context-dependent kriging of the mean and decision-trained priors |
| **ABLR** (shared NN basis + per-task Bayesian linear regression) | shared features by pooled NLL | none; transfer via shared features (≈ our universal share only) | no task-specific vs context split; bulk objective; SEAM-GP's universal component is ABLR's shared basis in the ANOVA basis |
| **RGPE** (ranking-weighted ensemble of per-source GPs) | one weight per source from a pairwise ranking loss (LOO bootstrap) | no covariance model; weights apply to the whole function | decision-adjacent but on source models and with a ranking proxy, one weight vector for all effects, hard weights, no context, nothing zero-shot before target data. RGPE is the one-term, nugget-limit, η → ∞ corner |
| **MetaBO** (RL-learned neural acquisition function) | acquisition policy by RL over many (simulated) tasks | standard GP model | decision-focused at the acquisition level; needs simulation-scale task counts. SEAM-GP keeps EI/NOP and puts the decision objective into the *model's transfer structure* with a finite-sample guarantee |
| **Deep-kernel transfer / DKT** | NN features on inputs, GP head, by marginal likelihood (few-shot episodes) | none over tasks | bulk-trained, non-identifiable features; SEAM-GP's learned part is an identifiable per-effect relevance over task-context distances with Theorem 4's rate |
| **Contextual GP** (Krause–Ong: k_x ⊗ k_z or sums) | one context kernel for all effects, by evidence | yes (context kernel) | the ω → 0, α → ∞ corner of SEAM-GP with evidence weights; the ablation says this corner is as good as per-term routing but loses −2.62 steps to decision weighting |
| **ICM / LMC / MTGP** (free coregionalisation B_q) | free C×C task matrices by evidence | no row for an unseen task (cold start) | SEAM-GP is the context-parametrised sub-family with ANOVA projectors as the latent processes (no input kernel hyperparameters), zero-shot by construction, and decision-weighted |
| **ARC-GP v3** (this project) | discrete lattice of supports, Gibbs weights on the LOSO walk | yes | SEAM-GP = v3 with (i) continuous, learned context kernels and Laplace members, (ii) the evidence posterior as a tempered prior (λ), (iii) the across-terms and across-tables/populations hierarchy with the heredity share prior, (iv) the same model for the static setting. v3 is λ = 0 with the lattice as member set |

Also related, one line each: additive GPs / functional ANOVA (the input-side decomposition we use, without task
dimension); Sobol indices (our bulk shares are Sobol indices extended by a task dimension); multi-task BO with
Tanimoto-type task similarity (a frozen `sim` component); PAC-Bayes BO / Gibbs-posterior model selection (our Stage B
is this, with the metric itself as the loss); decision-focused learning / "predict-then-optimise" (our loss is the
downstream decision cost, but the optimisation is a sequential campaign, replayed, not a one-shot LP).

---

## 7. The separability atlas

### 7.1 What the fitted model measures (per table, per effect, with 90 % intervals from the Laplace/Gibbs mixtures)

**Bulk separability (variance).**
- ρ_e: share of a task's effect variance in term e (main vs interaction); per factor, φ_f = ρ_f / (ρ_f + ½Σ_g ρ_{fg} + …),
  the factor's main-effect share; the heredity law φ_f vs τ_f (the measured Spearman 0.91) with the fitted (a₀, a₁, κ_h).
- Within term e: canonical universal U_e, context X_e = Σ_q π^{can}_{e,q}, task-specific I_e = π_{e,I} (Appendix C), so
  "transferable" = U_e + X_e. Current measured means for main terms: 0.27 / 0.49 / 0.24.
- Relevance: r_{e,q,g} = w_{e,q,g} d̄_g / Σ_{g'} w_{e,q,g'} d̄_{g'} (mean contribution to the exponent); effective number
  of features N_eff = 1/Σ_g r², locality index = relevance on attribute groups vs fingerprint/descriptor groups
  ("few local features" vs "the whole context"); routing heterogeneity = posterior of ω and the cosine between terms'
  relevance vectors.
- Learnability index Λ_e (Theorem 4c) next to every number, so a reader sees which cells are data and which are prior.

**Tail separability (decision).** New, because bulk and tail disagree (§0):
- T_f: the probability, over tasks, that the additive (main-effects-only) predictor ranks a near-optimal cell first
  (or within the budget) when the interaction terms are dropped — estimated on the fully measured tasks of a table and
  on the 52 crossed static tables (where the measured value of "main-effect prediction picks the best level" is 0.69
  against 0.52 at random).
- The decision share of interactions: the expected increase in walk steps when interactions are set private vs
  transferred under the decision posterior (the Stage-B marginal of `transfer` per interaction term).
- The bulk–tail gap: ρ_inter against 1 − T_f, per table — the empirical content of Theorem 1.

**Population scale (static).** Distribution over the 417 tables of the main-effect share posterior (crossed tables)
and of the per-factor level-dominance statistics (all tables); the heredity prior fitted on dev tables against the one
fitted on the static population (does the share prior transfer across populations?).

### 7.2 The figure

Panel A (one row per table, one column per term grouped by kind): stacked bars universal / context / task-specific,
bar width ∝ ρ_e, hatched when Λ_e < 1. Panel B: relevance heat map terms × feature groups with the table-level centre
m_table as a marginal row. Panel C: tail separability T_f against bulk share ρ_f per factor, dev and holdout tables and
the 52 crossed static tables, with the heredity curve. Panel D (validation): predicted vs observed transfer gain (§7.3).

### 7.3 How the measurements are validated (pre-registered)

1. *Synthetic calibration.* Worlds drawn from the model at every (C, d_e, G) of the real tables: RMSE of shares ≤ 0.08
   when Λ_e ≥ 10, interval coverage of the 90 % Laplace intervals ∈ [0.85, 0.95]; recovery of planted relevance
   (AUC of "group active" ≥ 0.9 at Λ_e ≥ 10); the slope of log RMSE vs log(d_e C) ≈ −0.5 (Theorem 4b).
2. *Split-half reliability on real tables.* Random halves of tasks; Spearman of per-term (ρ_e, U_e, X_e, I_e) across
   halves ≥ 0.6 on tables with ≥ 24 tasks (reported, not thresholded, on smaller tables).
3. *Proper-score validation of the measurement model.* LOSO predictive log density of the held-out task's term
   coordinates B_{e,j} under the fitted T_e beats the shared-routing and the universal-only alternatives on ≥ 3 of 5
   dev tables — a test of the covariance model that does not go through BO.
4. *Pre-registered gain prediction.* The model-implied transferable share Σ_e ρ_e (U_e + X_e) and the per-target
   effective sample size n_eff = (Σ_c w_c)²/Σ_c w_c² predict the LOTO gain over the no-transfer baseline (Spearman across
   table × term units and across targets within tables); this replaces the post hoc heterogeneity index with a
   quantity defined before the holdout run.
5. *Permutation null for relevance.* Shuffle descriptors across tasks: relevance ≈ 1/G, intervals cover it, Λ_e drops.
6. *Tail validation.* T_f estimated on dev tables predicts the Stage-B `transfer` marginal of the interaction terms and
   the walk-loss difference between the additive and the full members (Spearman across tables ≥ 0.6 expected; reported).

The atlas is a measurement with its own validation; the optimisation claims of the paper do not rest on it (§0).
---

## 8. Evaluation protocol

Primary metric everywhere: steps to reach 95 % of the target's maximum (capped at B + 1), paired per target against the
comparators, with the harness's tie-break. Secondary: simple regret at B/2 and B, calibration (predictive log density
of the observed cells), ESS of ρ.

### 8.1 Leave-one-task-out on the development tables (T1–T5)

- Comparators (same harness, same seeds): ARC-GP v3; the contextual GP; RGPE; MTGP; the best hand heuristic
  (pre-selected per table as in the current paper); no-transfer GP; and the SEAM-GP ablation corners of §8.4.
- Statistics: per table, paired Wilcoxon signed-rank on per-target steps, Holm over the 5 tables; pooled mean paired
  difference with a cluster (table) bootstrap CI; win/tie/loss counts.
- **Shapley decomposition, pre-registered** (the analysis that produced §0, repeated for SEAM-GP): factors {decision
  weights vs evidence weights (η), continuous members vs lattice (A), hierarchy vs flat (ω, α), λ learned vs λ = 0},
  2⁴ = 16 configurations, same code path, full Shapley values with bootstrap CIs on T1 and pooled.

### 8.2 Nested hyperparameter validation, then freeze

- Stage-D hyperparameters are fitted leave-one-table-out: fit on 4 dev tables (+ the static training split for the
  heredity prior), run LOTO on the 5th; report the LOTO result with the held-out hyperparameters, not with the
  in-sample ones.
- λ, ω are fitted *inside* each table from sources only (nested LOSO / type-II), so they need no outer loop.
- Freeze: one YAML (all hyperparameters, member cap, seeds, acquisition) + commit hash, written before any holdout run.
  Disclose everything that was looked at before the freeze, as in the current holdout report.

### 8.3 Frozen holdouts and the static splits

- H1–H3: one run each, pre-registered tests: SEAM-GP vs ARC-GP v3, vs contextual GP, vs RGPE, vs pre-selected
  heuristic; Holm over the 4 × 3 tests. Routing is vacuous on the two one-factor holdouts; say so in the table.
- Static population: split **by paper** (210 papers; tables of one paper never straddle splits) in index order (early
  papers → training 60 %, validation 20 %, test 20 %). Fit the heredity prior (evidence) and the decision-trained share
  weights on the training split, choose between them and set η on the validation split, run once on the test split.
  Report separately for crossed and one-factor-at-a-time tables. Metrics: top-1 accuracy (paired McNemar vs the hand
  rule), mean normalised regret of the chosen candidate, log score of P(best).
- Cross-population check: the heredity prior fitted on the dev tables only, evaluated on the static test split, and vice
  versa (does the share prior transfer between populations?).

### 8.4 Ablations (all presets of the same code path)

| preset | removes | question |
|---|---|---|
| `seam_evidence` | η = 0, λ = 1 | is decision weighting the mechanism (expected: yes, ≈ −2.6 steps on T1) |
| `seam_map` | mixture → argmax member | is the ensemble the mechanism (Proposition 3) |
| `seam_lattice` | continuous members → lattice corners only (= v3 member set) | what the learned, continuous family buys |
| `seam_shared` | ω → 0 (one context kernel for all effects) | per-term routing, now as a validated choice |
| `seam_flat` | hierarchy off (flat α, no m_table, no heredity) | what the meta-learned priors buy on small tables |
| `seam_lambda0` | λ = 0 | does tempering by the evidence help over v3's structural prior |
| `seam_df` | Stage B → gradient fine-tuning on the soft walk (SEAM-DF) | does end-to-end decision training beat the Gibbs posterior (expected: overfits) |
| `seam_r{0,1,2}` | r_e fixed | component count |
| `seam_nofp` / `seam_noattr` | feature classes removed | which context carries the transfer |
| static: `evidence_prior` / `decision_prior` / `hand_rule` / `flat_shares` | | the static analogue of the evidence vs decision question |

### 8.5 Robustness

LOSO replays with refit (vs fixed θ); η × {0.5, 1, 2} (the rule's constant); cap 512 vs 4096; S = 4/16/64 draws;
PCA dimension D_f ∈ {4, 8, 16}; standardisation 'sd' vs 'rank'.

### 8.6 Synthetic study

Worlds drawn from SEAM-GP with planted structure: (a) *routed* (per-term relevance differs), (b) *shared*, (c)
*universal*, (d) *private interactions with effect hierarchy*, (e) *bulk–tail adversarial* (Theorem 1's construction:
a dominant additive surface plus a small interaction that flips the argmax in a fraction q of tasks), (f) misspecified
(tree-structured task similarity; heteroscedastic levels, breaking the replicate assumption; 20 % missing cells).
Sizes C ∈ {8, 16, 32, 64}, levels L ∈ {3, 6, 12, 22}, G ∈ {8, 16, 32}, 50 replicates each. Measured: parameter and
share recovery (Theorem 4 slopes; Λ_e as a predictor of error), detection power of per-term vs shared (ROC against
Theorem 4d's threshold), steps vs the oracle-structure GP, and — the key panel — decision vs evidence weights as a
function of q and of the interaction share (Theorem 1), where the gap should appear exactly when bulk and tail disagree.

### 8.7 Go/no-go (pre-registered numbers)

| gate | criterion | consequence if failed |
|---|---|---|
| G1 core (decision learning) | on dev LOTO, SEAM-GP vs `seam_evidence`: pooled Δ ≤ −1.0 step, Holm p < 0.05 on ≥ 2 tables; no table worse by > +0.5 | the paper's mechanism is not reproduced by the upgrade → fallback A (§9) |
| G2 upgrade over v3 | SEAM-GP vs ARC-GP v3: pooled Δ ≤ −0.5 with cluster-bootstrap CI excluding 0, or Δ ≤ −0.25 with ≥ 3 tables improved and none worse by > +0.25 | ship v3's member set (fallback B); keep the hierarchy only if `seam_flat` loses to it |
| G3 ensemble | `seam_map` worse than SEAM-GP by ≥ +0.5 pooled | otherwise drop Proposition 3 from the main text |
| G4 routing | `seam_shared` within ±0.25 of SEAM-GP on every table → report "routing not separable at these sizes" with Theorem 4d; if SEAM-GP beats `seam_shared` by ≤ −0.5 on a table with Λ_e ≥ 10 → report as a validated choice | neither: report as is |
| G5 atlas validity | §7.3 items 1–3 pass | atlas restricted to cells with Λ_e ≥ 10; the rest reported as prior-dominated |
| G6 static | on the test split, crossed tables: top-1 accuracy ≥ hand rule + 3 points with one-sided McNemar p < 0.05 (≈ 230 questions, so this is about one standard error of accuracy; the paired test is what has power); decision-trained prior ≥ evidence prior | report a tie; the one-method requirement is still met |
| G7 holdouts (once) | ties or beats v3 on all three (Δ ≤ +0.25); beats RGPE on ≥ 2 | report honestly; no re-runs |

---

## 9. Risks (small data) and the fallback

1. **v3 already captures the decision gain.** The −2.62 steps come from Gibbs weights on the walk loss, which v3 has. The
   upgrade's additional learning (continuous members, λ, hierarchy) may add little → G2 fails while G1 passes. This is
   the most likely outcome and the fallback is planned for it (below).
2. **Non-identifiable relevance at C = 10–20.** Theorem 4: p_e ≈ 25–50 against d_e C ≈ 20–200 → Λ_e < 1 on most terms of
   the small tables; Stage A collapses to the hierarchy centre. Mitigation: D_f = min(8, C − 2) fingerprint coordinates,
   the ω/α hierarchy, and the atlas marks prior-dominated cells.
3. **Laplace on simplex boundaries and multi-modality.** ALR parametrisation, Dirichlet α > 1, mode clustering, draws
   rejected below π_min; if coverage fails on synthetic data, replace draws by a 2-level simplex grid per mode (the
   current node machinery).
4. **Decision loss variance with n = 10 held-out sources.** η_rule shrinks toward the prior; the nested-LOSO choice of λ is
   noisy → λ grid of 4 values only, and λ = 0 (v3) is the default when the inner differences are < 0.1 step.
5. **Data-dependent prior in Theorem 2.** Stated as a caveat; the η rule does not depend on it.
6. **Meta-prior from 5 tables.** Weak hyper-hyper priors, leave-one-table-out reporting, and the static population as a
   second, independent source for the share prior (417 tables, 52 crossed).
7. **Static headroom.** 88 % one-factor-at-a-time tables where the model equals the hand rule up to shrinkage; the
   measurable gain lives in 52 crossed tables (≈ 230 test questions overall, fewer crossed) → G6 may be a tie.
8. **Compute/time.** Two weeks is tight; §11 orders the work so that the core (Stage B over continuous members + Shapley)
   is done by day 5 and everything after is additive.

**Fallback A (G1 fails: the upgrade does not reproduce the decision gain).** Something in the continuous member set
broke the walk-loss replays (most likely leakage from fixed θ or ESS collapse); revert Stage B to v3's member set and
debug with the refit variant and the ESS diagnostic before any further claim.

**Fallback B (G1 passes, G2 fails: learned members do not beat v3).** The paper is *decision-focused generalised-Bayes
transfer*: v3's member set with the Stage-B machinery, Theorems 1–3, the pre-registered Shapley decomposition, the
hierarchy only where `seam_flat` loses, the static setting via the decision-trained share prior, and the atlas as the
measurement section. The continuous family moves to the appendix as a negative result explained by Theorem 4
(learnability index below 1 on the small tables). That is a coherent ICML paper whose headline is the mechanism the
ablation actually found, not a per-term routing story.

---

## 10. Title and abstract

**Title.** *Fit the Tail, Not the Bulk: Decision-Focused Transfer Structure for Bayesian Optimisation on Factorial Grids*
(alternative: *Which Transfer Structure Should an Optimiser Believe? Generalised-Bayes Learning of Multi-Task GP Priors
from Replayed Campaigns*).

**Abstract.** Transfer Bayesian optimisation over a family of related tasks on categorical factorial grids must decide
how much of each effect — main effects and interactions — to borrow from completed tasks and through which context, and
the standard answer, a multi-task GP fitted by marginal likelihood, optimises the fit of the whole response surface
although the optimiser only cares about its top cells. We propose SEAM-GP, a coregionalised ANOVA GP whose per-effect
task covariances are learned over a dictionary of task-context distances by closed-form evidence to form a calibrated
ensemble of zero-shot predictors, and whose weights over that ensemble are then learned by a generalised-Bayes posterior
on the decision metric itself, replayed leave-one-source-out, with a PAC-Bayes temperature and a learned bulk/tail
tempering; hierarchical priors over variance shares, including an effect-hierarchy law tying interaction shares to
factor sizes, are meta-learned across tables and across a population of 417 single-task sources so that the same model
with no sources answers static best-candidate questions. We prove that evidence weighting can be decision-suboptimal by
an arbitrarily large margin while the decision posterior's excess loss is bounded, that averaging over near-equivalent
transfer structures lowers the expected steps to the optimum, and we give identifiability and sample-complexity results
for per-effect relevance with a learnability index that says when per-effect routing is measurable. On [5] development
and [3] frozen holdout tables SEAM-GP [matches/improves on] ARC-GP, RGPE, MTGP and a contextual GP, and a pre-registered
Shapley decomposition attributes [X] of the gain to decision-focused weighting, [Y] to the ensemble and [Z] to routing
(not significant); on [N] static questions the decision-trained prior [ties/beats] the hand rule. The fitted model
doubles as a separability atlas: main effects carry 0.64 of effect variance, of which about a quarter is universal, half
context-dependent through one to three attributes plus a weak similarity term, and a quarter task-specific, while
interactions are concentrated in minor factors and are decision-relevant on a measurable fraction of tasks.
(Bracketed numbers are filled by the protocol of §8, not before.)

---

## 11. Two-week plan (one engineer, CPU)

| days | deliverable | gate |
|---|---|---|
| 1–2 | `distances.py`, `seam_kernel.py` with analytic gradients and gradient checks; corner unit tests (w → ∞ = attribute kernel; r = 0 = pool; frozen S_tan = `sim`) | tests pass |
| 3–4 | `term_fit_metric()` (L-BFGS multi-start, mode clustering, Laplace, draws → `TermFit`); `ARCGP.fit(hset='metric')`; fixed-θ LOSO replays; Stage B with λ grid; presets `seam*` | T1 LOTO runs end to end |
| 5 | pre-registered 2⁴ Shapley run on T1 (fast table first); ESS diagnostic | G1 on T1 decided early |
| 6–7 | hierarchy loop (m_table, ω); Stage D evidence fits; heredity prior from dev tasks + static training split; zero-source `StructurePlan`; static evaluation script with paper-level splits | static validation numbers |
| 8–9 | atlas extraction (bulk, tail, relevance, Λ_e) and validation scripts (§7.3 items 1–6); synthetic study harness incl. the bulk–tail adversarial world | G5 |
| 10 | full dev LOTO for all presets of §8.4 (parallel over tables); leave-one-table-out hyperparameters | G1–G4 |
| 11 | freeze YAML + commit hash; holdouts once; static test once | G6–G7 |
| 12 | figures (atlas, synthetic slopes, Shapley), result tables, the honest-negatives section | |
| 13–14 | buffer: refit-LOSO robustness, SEAM-DF ablation, writing | |

---

## Appendix A — gradients and the SEAM-DF surrogate

With T = π₀11ᵀ + Σ_q π_q K_q + π_I I, K_q = exp(−Σ_g w_{q,g} D_g) (elementwise, D_g the C×C distance matrix of group g),
A = T⁻¹, Q = tr(A W):

    ℓ = −(d/2) log det T − (C d/2) log Q
    ∂ℓ/∂T   = −(d/2) A + (C d / (2Q)) A W A                               (symmetric C×C)
    ∂T/∂π_q = K_q,  ∂T/∂π₀ = 11ᵀ,  ∂T/∂π_I = I                                (then chain through the ALR map)
    ∂T/∂u_{q,g} = −π_q w_{q,g} (K_q ∘ D_g)                                  (w = e^u)
    ∂ℓ/∂θ_k = ⟨∂ℓ/∂T, ∂T/∂θ_k⟩_F                                            O(C²) per parameter after A and AWA.

Dirichlet log prior on π with the ALR Jacobian Σ_i log π_i; Gaussian log prior on u. Hessian by central differences of
the gradient (p + 1 extra gradient calls per mode). Kriging: w = A k, v = ŝ² (1 − kᵀw), ŝ² = Q/dof.

SEAM-DF soft walk: with scores m(x) on the held-out task's cells and temperature τ, the Plackett–Luce expected position of
the near-optimal set is Σ_x σ_τ(m)(x) · rank-weights; its gradient w.r.t. θ passes through m = Σ_e P_e Y_{−j}ᵀ w_e(θ) and
∂w/∂θ = −A (∂T/∂θ) w + A ∂k/∂θ (implicit differentiation). Used only in the `seam_df` ablation.

## Appendix B — Laplace details

ALR coordinates for π with the floor π_I = π_min + (1 − π_min)·softmax_I; draws θ⁽ˢ⁾ ~ N(θ̂, H⁻¹) with H regularised to
λ_min ≥ 10⁻⁶; rejection of draws whose T is not invertible (never happens with the floor); S = 16 by default; the
option's (w̄, v̄) includes the spread term Σ_s ω_s (w_s − w̄)ᵀ W (w_s − w̄)/d exactly as `term_fit` does for grid nodes.

## Appendix C — canonical readouts (resolve the universal/soft-match aliasing)

For each component kernel let m_q = min_{c≠c'} K_q(c, c') over the table's tasks. Define π₀^{can} = π₀ + Σ_q π_q m_q,
π_q^{can} = π_q (1 − m_q), π_I^{can} = π_I. T is unchanged; the readouts are identifiable whenever T is (Theorem 4a), and
for a single binary group they equal the lattice's `route` decomposition exactly. Reported shares U_e, X_e, I_e are the
canonical ones; the raw π are given in the supplement as parametrisation-dependent.

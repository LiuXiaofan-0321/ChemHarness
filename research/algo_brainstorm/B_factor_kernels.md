# B. Factor-wise coregionalization: kernels and GPs for factor-level, context-conditioned transfer

Author lens: GPs / kernel methods / transfer BO. Written 2026-12-02 against `CONTEXT.md`, `chemharness/{structure,memory,acquire,interaction}.py`, `scripts/mech_role/{transfer_bo,kernel,seq_eval,tables}.py` and the results in `runs/results/mech_role/`. Pilot numbers below come from two throw-away scripts in the session scratchpad (`pilot_fwc.py`, `pilot_seq.py`); they are design-time sanity checks, not an evaluation (one seed, no CIs, no gate, no LLM prior).

## 0. Summary

One algorithm, **FwC-GP (factor-wise coregionalized GP)**: a multi-task GP over (campaign, design point) whose latent processes are the ANOVA components of the factorial grid (main effect of each factor, each pairwise interaction, ..., the full-order remainder) and whose coregionalization matrix is *different for every component* and *parametrised by the campaign context*: `B_u(z, z') = sum_b theta_ub G_b(z, z')` over a small dictionary of PSD task kernels built from the context (constant = universal transfer, one attribute-match kernel per context attribute, fingerprint Tanimoto, text cosine, identity = no transfer). The current heuristics (uniform, attribute routing, similarity weighting, data-learned routing) are vertices of this parameter cone; the GP learns a point in it per component from the completed campaigns, gives calibrated per-component conditional variances, replaces the ridge corrector by exact conditioning, handles interactions as extra components, and takes the LLM's role hypotheses as a Dirichlet prior over the dictionary weights.

Three facts make it work and make it cheap:

1. **Lemma 1.** Any kernel on a categorical full factorial that is invariant to relabelling levels is diagonal in the ANOVA basis (`K = sum_u lambda_u P_u`). The exponentiated-Hamming kernel of the RGPE/ICM baselines and COMBO's diffusion kernel are 1-parameter-per-factor members of this family; the ICM baseline is `sum_u (lambda_u B) ⊗ P_u`, one `B` for all components. FwC is `sum_u B_u(z, z') ⊗ P_u`: the most general level-exchangeable multi-task kernel, with the only modelling choice being how `B_u` depends on context.
2. **Levels are replicates.** For fully observed sources, inference is exactly block-diagonal per component; the sufficient statistic for `B_u` is the C x C Gram matrix of the sources' projected tables, which has `d_u = prod_{f in u}(L_f - 1)` i.i.d. replicates. `B_u` is identified from the sources alone (zero-shot transfer, no target data needed) and the estimation rate is `d_u^{-1/2}`. This is why the T1 ligand (11 levels) routes cleanly and the solvent (4 levels) does not, and predicts that pairwise interaction components (d = (L_f-1)(L_g-1)) are *better* identified than small main effects.
3. **CPU cost is trivial.** Per target: `O(sum_u (C^3 + C^2))` for structure, `O(N n^2 + n^3)` per sequential step. The whole five-table LOO benchmark runs in minutes in numpy.

Pilot (honest leave-one-campaign-out, structure fitted on sources only, greedy acquisition, one seed, Section 2.7): with main-effect transfer FwC needs 3.25 steps on T1 (RGPE 9.78, ICM 10.08, data-learned routing 3.42, oracle textbook roles 2.92) and 4.00 on T2 (best recorded arm 4.93, RGPE 5.89); with all components transferred it is at or below the best arm on T4/T5 (2.38, 2.92) and reaches 8.9 on T3 (Tanimoto 8.1). The pilot also found the one thing the implementation must get right: MAP-estimated interaction transfer helps on T3 and hurts on T1/T2, so ϑ must be estimated by held-out predictive score (or Bayesian-averaged) with the independence vertex always available: the GP form of the harness's transfer-form gate, per component. Predicted final numbers (steps to 95%): T1 2.9-3.3, T2 4.0-4.8, T3 8.5-10 (may lose to Tanimoto), T4/T5 at floor.

A second, compact algorithm (Section 3) relaxes the exchangeability of levels with a Kronecker task x level covariance; it is an extension of A, not an alternative, and only worth doing if A's within-target learning is the bottleneck.

---

## 1. The setting in GP terms, and the structural fact everything uses

**Tasks.** Campaigns `c = 1..C`, each a table `y_c in R^X` over the same grid `X = prod_f [L_f]`, `N = prod_f L_f` (T1: 11 x 7 x 4 = 308; T2: 4 x 3 x 22 = 264; T3: 8 x 4 x 3 = 96; T4: 5 x 4 = 20; T5: 24). Context `z_c = (a_c, phi_c, t_c)`: categorical attributes (`K` = 2-5, several are coarsenings of a substrate identity), a fingerprint, a text. Sources fully observed (T2: 5 of 15 x 264 cells missing, impute). Target: 0 -> 20 (or 8) sequential observations, metric = hitting time of 95% of the target maximum.

**ANOVA decomposition of the grid.** For each factor f let `J_f = 11^T / L_f` (averaging along axis f) and `I_f`. For `u ⊆ [m]`, `P_u = ⊗_{f in u} (I_f - J_f) ⊗ ⊗_{f not in u} J_f`. The `P_u` are mutually orthogonal projectors, `sum_u P_u = I_N`, `rank P_u = d_u = prod_{f in u}(L_f - 1)`, `(P_u)_{xx} = d_u / N` for all x. `P_{{f}} y` is the centred main-effect profile of f (what `memory.main_effects` computes, broadcast to the grid), `P_{{f,g}} y` the pure two-factor interaction table (what `interaction.pair_interactions` computes), and `P_{[m]} y` the full-order remainder. `V_u = range(P_u)`; `Q_u` an orthonormal basis (Kronecker product of Helmert contrasts; explicit, never needed except for the theory).

**Lemma 1 (level-exchangeable kernels).** Let `G = S_{L_1} x ... x S_{L_m}` act on X by relabelling levels within each factor. A PSD kernel on X is G-invariant iff `K = sum_u lambda_u P_u`, `lambda_u >= 0`. A PSD kernel on `[C] x X` that is invariant under G acting on X alone is `sum_u B_u ⊗ P_u` with `B_u` PSD C x C.
*Proof.* `R^X = ⊕_u V_u` with `V_u = ⊗_{f in u} W_f ⊗ ⊗_{f not in u} 1_f`, `W_f` the standard irrep of `S_{L_f}`; the `V_u` are pairwise non-isomorphic irreps of the product group; Schur's lemma. For the multi-task case apply Schur to the X-part only.
*Consequences.* (i) The baselines' exponentiated Hamming kernel `prod_f [e^{-1/l_f} + (1 - e^{-1/l_f}) 1[x_f = x'_f]]` has `lambda_u = prod_{f in u}(1 - e^{-1/l_f}) prod_{f not in u}(L_f e^{-1/l_f} + 1 - e^{-1/l_f})` (checked numerically to 1e-15 on all five grids; the ligand component gets 9.0, the three-way remainder 0.19 for `l = (0.5, 1.25, 2)` on T1): a geometric decay in interaction order with m parameters. (ii) The ICM baseline is `B ⊗ K_x = sum_u (lambda_u B) ⊗ P_u`: one coregionalization for every component. (iii) The isotropy inside each `V_u` is what "levels are exchangeable a priori" means; Algorithm B drops it.

---

## 2. Algorithm A: FwC-GP (factor-wise coregionalized GP)

### 2.1 Core idea

Model every campaign table as a sum of ANOVA components and let each component be a separate multi-task GP across campaigns, with its own task kernel built from the campaign contexts. The task kernel of component u is a non-negative combination of a fixed dictionary of PSD context kernels: universal (transfer from everyone), one per categorical attribute (transfer from campaigns sharing that attribute: the "role" hypothesis), substrate-identity kernels (finest level of that hierarchy), fingerprint Tanimoto, text cosine, and identity (no transfer). Because sources are complete tables, the sources' component coefficients are observed exactly and are i.i.d. across the `d_u` basis directions of the component; the mixture weights are therefore estimated per component by marginal likelihood from a C x C Gram matrix with `d_u` replicates, *before* any target measurement, and the target's prior is the exact Gaussian conditional given all sources: a kriging-across-campaigns mean (per-component source weights that generalise `FactorRoutedTransfer.prior`) plus a per-component conditional variance that says how much of that component remains unknown. Sequential conditioning on the target's own measurements replaces the ridge corrector; EI or UCB on the resulting posterior replaces the greedy rule; interactions are components like any other; LLM hypotheses become priors over the dictionary weights.

### 2.2 Math sketch

**Standardisation.** `ỹ_c = (y_c - mean(y_c)) / sd(y_c)` per source (as the baselines do). The target's intercept gets a vague prior (add `kappa 11^T`, kappa large: ordinary kriging); its scale is set from the sources' `sd/max` ratio or estimated online (the metric is scale-free, so only the ranking matters).

**Model.** For every component `u != ∅`, let `A_u in R^{C x d_u}` hold the coefficients `Q_u^T ỹ_c` of the C campaigns. Columns of `A_u` are i.i.d. `N_C(0, Σ_u)`,
```
Σ_u(ϑ_u) = sum_{b in D} ϑ_ub G_b,    ϑ_u >= 0,
D = { G_0 = 11^T (universal),  G_k = [a_k(c) = a_k(c')] for k = 1..K (attribute match; include identity kernels of each
      varying substrate component, so the attribute kernels are a coarsening hierarchy),  G_phi = Tanimoto Gram,
      G_t = TF-IDF cosine Gram,  G_I = I (task-specific) }.
```
Every element is PSD (Grams of one-hot / normalised vectors; Tanimoto is PSD), so `Σ_u` is PSD. Observations add `σ_n^2 I` (single-replicate tables cannot separate `σ_n^2` from `ϑ_{u,I}`; fix `σ_n^2` to a small fraction of unit variance or to known assay repeatability). The joint prior over all tables is `sum_u Σ_u(ϑ_u) ⊗ P_u + σ_n^2 I` (Lemma 1). Components are independent a priori; no isotropy assumption *across* components is made.

**Inference, step 1: structure from the sources (zero-shot).** Because the sources are complete and the `P_u` are orthogonal, the likelihood factorises over components and depends on the sources only through the Gram matrices
```
W_u = Ỹ_S P_u Ỹ_S^T   (C_S x C_S; entries <P_u ỹ_c, P_u ỹ_c'>; basis-free; O(C N m) to compute),
log p(Ỹ_S | ϑ_u) = -(d_u/2) log det Σ_u^{SS}(ϑ_u) - (1/2) tr(Σ_u^{SS}(ϑ_u)^{-1} W_u) + const.
```
The overall scale `s_u` is profiled in closed form (`ŝ_u = tr(Σ̃^{-1} W_u) / (C_S d_u)`). The shape (a point on the |D|-1 simplex) is either maximised (L-BFGS on log ϑ, 3 restarts; what the pilot does) or integrated: a fixed quadrature design on the simplex (vertices, edge midpoints, ~300 Dirichlet draws) gives `p(ϑ_u | Ỹ_S)` up to normalisation with one C x C Cholesky per node. Report the **role posterior** `P(attribute k carries most of component u's transferable variance | sources)` and use the posterior-mean kernel `Σ̄_u = E[Σ_u(ϑ_u) | Ỹ_S]` (PSD, convex combination) for prediction. Prior over the shape: Dirichlet(α_u), see 2.3.

*Estimator choice (from the pilot, 2.7).* The marginal likelihood is the natural criterion under (A2), but with C_S = 9-14 sources and an ill-conditioned dictionary the MAP over-states the transferable share of interaction components. The robust alternative, still closed-form and still per component, is the **leave-one-source-out predictive score**: with `Σ = Σ_u^{SS}(ϑ)` and `Q = Σ^{-1}`, the LOO prediction error of source c's component from the other sources is `e_c = (Q A_u)_c / Q_cc` (Rasmussen & Williams 5.4.2, applied to each of the d_u columns), so `CV(ϑ) = sum_c ||e_c||^2 / d_u` or the LOO log predictive density costs one C x C inverse per ϑ. Bachoc (2013) shows CV is more robust than ML to covariance misspecification, which is exactly the regime here. Use CV (or the Bayesian average) as the default estimator and keep the independence vertex `G_I` in every mixture: a component whose kriged mean does not predict held-out sources then gets `ŵ_u → 0` automatically. This is `GatedStructure` / `GatedPairs` / the transfer-form gate, done once per component, inside the model, with no extra pass.

**Inference, step 2: conditional prior for the target t.** Per component,
```
w_u = (Σ̄_u^{SS})^{-1} Σ̄_u^{St}  in R^{C_S}         (kriging weights across campaigns: the per-factor source weights)
m_u = sum_c w_uc P_u ỹ_c  in R^N                       (transferred component)
v_u = Σ̄_u^{tt} - Σ̄_u^{tS} w_u  >= 0                  (what remains unknown of component u)
ỹ_t ~ N( sum_u m_u ,  sum_u v_u P_u + σ_n^2 I + kappa 11^T ).
```
Special cases: `ϑ_u = e_k` (hard routing) gives `w_uc ∝ 1[a_k(c) = a_k(t)]` and `v_u = s_u^2 τ_u^2 / (n_k s_u^2 + τ_u^2)` with `n_k` matching sources, `ϑ_u = e_0` gives uniform weights, `ϑ_u = e_phi` gives Tanimoto weighting, `ϑ_u = e_I` gives `w_u = 0`, `v_u = s_u^2` (cold start for that component). The shrinkage of `m_u` towards 0 by `(1 - v_u / Σ̄_u^{tt})` is what the structure gate does by hand.

**Inference, step 3: target posterior.** After n observations at cells O: `μ = m + K_{·O}(K_{OO})^{-1}(ỹ_O - m_O)`, `Σ = K - K_{·O}(K_{OO})^{-1}K_{O·}`, `K = sum_u v_u P_u + σ_n^2 I + kappa 11^T`. Cost `O(N n^2 + n^3)` per step (N <= 308, n <= 20). Optional **online structure update**: re-weight the quadrature nodes by `p(ỹ_O | ϑ_u, Ỹ_S)` (an n-dimensional Gaussian density per node): a Bayesian analogue of RGPE's target-data-driven re-weighting, but starting from the sources' evidence instead of from uniform.

**Acquisition.** Default: greedy posterior-mean argmax (what the recorded harness arms use, so the comparison with them is about the model; the pilot shows EI costs 0.3-1.0 steps under the 20-step hitting-time metric). Ablation: log-EI on the standardised latent posterior (what the RGPE/ICM baselines use). First picks are the argmax of the zero-shot prior mean, as in `seq_eval`.

**Complexity.** Structure: `sum_u Q_nodes (C^3/3 + C^2)`, with `Q_nodes ~ 300`, `C <= 63`, `|u| <= 7`: < 1 s per target. Prior: `O(C N)` per component. Sequential: `O(N n^2 + n^3)` per step. T5 (64 targets x 5 seeds x 8 steps) is the largest job and takes well under a minute. No GPU, no autodiff: numpy + scipy.

### 2.3 How the LLM's structural hypotheses enter as kernel priors

- **Role of factor f** (`r(f) = attribute k`, or "none" = universal): Dirichlet prior on the shape of `ϑ_{{f}}` with `α_b = 1 + κ 1[b = r(f)]`. κ is in units of replicates (levels): the log Bayes factor between the LLM's vertex and the data's best vertex grows like `d_u` times a KL divergence, so the prior decides when `d_u` is small (T1 solvent d = 3, T2 ligand d = 3, base d = 2, all of T3) and is overridden when `d_u` is large (T1 ligand d = 10, T2 additive d = 21). This is the formal version of "a role is a hypothesis gated by completed campaigns". κ = 2 a priori; sweep {0, 1, 2, 5, 10} and test with deliberately wrong roles (the "never the strongest attribute" regime on new tables).
- **Declared interacting pairs (f, g):** half-normal prior on the component scale `s_{{f,g}}` with 2x the default scale (or an inclusion probability); undeclared pairs keep the default shrinkage `s_u^2 ∝ ρ^{|u|}` (the Hamming/COMBO geometric profile as the *prior centre* of the eigenvalue profile, learnable per component).
- **Equivalent identities (levels):** `k^lev(l, l') = 1` inside an equivalence class, i.e. merge levels; `P_u` then becomes the projector for the quotient design (balanced replicates; the algebra is unchanged).
- **Elicited pairwise relevance** (`ElicitedStructure`): add the Gram matrix of the LLM's per-factor campaign partition as a dictionary element `G_LLM`; its weight is learned, so a wrong partition is switched off when `d_u` allows.
- The LLM's numeric predictions are not used anywhere (they are poor; CONTEXT).

### 2.4 Relation to the current harness

| Harness piece | FwC-GP counterpart |
|---|---|
| `main_effects`, `pair_interactions` | `P_u ỹ_c` for `|u| = 1, 2` (identical up to centring/normalisation) |
| `UniformStructure`, `AttributeRouting`, `SimilarityStructure`, `FlatAttributeStructure` | vertices / fixed points of the ϑ-cone: `e_0`, `e_k`, `e_phi`/`e_t`, `(1/K) sum_k e_k` |
| `DataLearnedStructure` (argmax over attribute gaps) | MAP over the same hypotheses but with soft weights, a universal term and an independence term, and a proper likelihood (the gap statistic is the method-of-moments version of the same covariance model) |
| `FactorRoutedTransfer.prior` (normalised weighted mean) | `m_u = sum_c w_uc P_u ỹ_c` with kriging weights (accounts for redundancy among sources and for their noise) |
| `GatedStructure`, `GatedPairs`, transfer-form gate | shrinkage `1 - v_u/Σ_u^{tt}` per component, computed from the same evidence; no separate LOO pass |
| `ConditionTransfer("full"/"hybrid")` | all components with a universal kernel / main effects routed + interactions universal |
| `OnlineCorrector` (ridge, α = 10, start after 2) | exact Gaussian conditioning with per-component prior variances `v_u` (one α per component, learned) |
| `SequentialPlanner` (greedy) | EI/UCB on the posterior; greedy is the ablation |
| transfer-kernel regression (`kernel.py`: agreement ~ role + Tanimoto + text) | the role posterior; same question, likelihood-based, and then used for prediction |

### 2.5 Positioning

| Method | Transfer unit | Where task similarity comes from | Zero-shot (before target data)? | Factor-specific relevance? | Tasks needed |
|---|---|---|---|---|---|
| ICM / LMC (Bonilla 2007; Álvarez 2012; Swersky 2013 MTBO) | whole function; shared `B` (LMC: `B_q` per latent process, free-form) | free-form `B`, estimated from target data | no (needs ≥ 3 target points; baseline uses the 5 most central sources until then) | no (one `B`; LMC's `B_q` are not tied to factors and not context-parametrised) | few |
| RGPE (Feurer et al. 2018/2022) | whole source posteriors | ranking loss on target data | no (uniform until 3 points) | no (one weight per source) | few |
| Transfer GPs: HGP/MHGP/BHGP (Tighineanu 2022), warm-start (Poloczek 2016), env-GP (Shilton 2017), Vizier stacking (Golovin 2017) | whole function (sources' posterior as prior mean / residual GP) | none or scalar | partly (mean from sources; which sources is fixed) | no | few |
| FSBO / deep-kernel transfer (Wistuba & Grabocka 2021) | shared deep feature map | learned across many tasks | partly | implicit, no context | hundreds |
| ABLR (Perrone 2018) | shared NN features, per-task linear head | none | no (head needs target data) | no | tens-hundreds |
| HyperBO (Wang et al. 2024) | shared GP prior (mean, kernel) | none (all tasks exchangeable) | yes, but one prior for all tasks | no | tens |
| Contextual GP bandits (Krause & Ong 2011) | `k_z ⊗ k_x` or `k_z ⊕ k_x` | one context kernel | yes | no (= FwC with ϑ_u shared; Cor. 1) | any |
| Additive GPs / OAK / ANOVA kernels (Duvenaud 2011; Kandasamy 2015; Durrande 2013; Lu et al. 2022) | per-component, single task | — | — | n/a | 1 |
| COMBO (Oh 2019), CoCaBO (Ru 2020) | single task, categorical | — | — | n/a | 1 |
| Invariant causal prediction (Peters 2016) | conditional invariance across environments | the attribute that makes the conditional invariant | — | yes, but hard selection and not predictive | many envs |
| **FwC-GP** | each ANOVA component | per-component MKL over context kernels, learned from sources | yes | yes | ≥ ~5 |

**Closest three and the precise difference.**
1. *LMC / ICM, Swersky et al. 2013.* FwC is an LMC whose latent processes are the ANOVA components (`Q = 2^m - 1`, fixed, orthogonal) and whose `B_q(z, z')` is a context-parametrised MKL instead of a free-form matrix. Consequences: the target's row of `B_q` is known before any target data; the number of transfer parameters per component is `|D| ≤ 9` instead of `O(C)`, so all 63 sources of T5 are used (the ICM baseline had to cap at 5); inference is block-diagonal with closed-form sufficient statistics instead of a `(CN) x (CN)` system. The ICM baseline is exactly FwC with ϑ_u ∝ ϑ for all u (Lemma 1), which Corollary 1 shows is misspecified when roles differ.
2. *Krause & Ong 2011, CGP-UCB.* Their kernel is `k_z ⊗ k_x` (or `⊕`); ours is `sum_u k_z^{(u)} ⊗ P_u`, one context kernel per component, learned by marginal likelihood from complete source tables. Their regret bound uses the joint information gain of one product kernel; Theorem 2 decomposes it per component and shows that transferred components drop out.
3. *Orthogonal additive kernels: Durrande et al. 2013 (ANOVA kernels, zero-mean RKHS), Lu, Boukouvalas & Hensman 2022 (OAK).* They impose orthogonality constraints to make additive components identifiable in continuous inputs; on a categorical full factorial the ANOVA projectors are exact and free (Lemma 1), and the novelty is multi-task: each orthogonal component gets its own coregionalization. Kandasamy 2015 (Add-GP-UCB) gives the additive regret machinery that Theorem 2 adapts.
Also distinct from: RGPE (per-source scalar weights, needs target data; FwC's online structure update is the Bayesian analogue but per component and seeded by the sources' evidence); HyperBO (one prior for all tasks = our universal term only); FSBO/ABLR (no context, too few tasks here); GOLLuM / LLAMBO (LLM embeddings or LLM as surrogate: text enters as one dictionary element whose weight is learned, and the pilot shows text can masquerade as a substrate-identity kernel); hierarchical-Bayes / mixture-of-experts transfer (FwC mixes *covariances*, not predictions); ICP (soft, per-component, predictive version of "which attribute makes the effect invariant").

### 2.6 Theory

**Theorem 1 (identifiability and consistency of factor-wise transfer structure).** Fix a component u. Assume
(A1) the C campaign tables are complete factorials, standardised;
(A2) the columns of `A_u` are i.i.d. `N_C(0, Σ_u(ϑ*))`, `Σ_u(ϑ) = sum_{b in D} ϑ_b G_b`, `ϑ* >= 0`, `ϑ*_I > 0` (A2 is exactly the level-exchangeability of Lemma 1 inside `V_u`);
(A3) `{G_b}_{b in D}` are linearly independent in `Sym(C)` (a property of the campaign *design* only; after removing exact duplicates it holds on all five tables with every LOO source set: pilot, full rank with `σ_min/σ_max ≈ 0.015-0.03`, i.e. identifiable but ill-conditioned because text/fingerprint kernels are close to substrate-identity kernels; on T1 and T5 some attribute kernels *coincide* with identity kernels, see 2.7).
Then (i) `ϑ*` is identified by the law of a single column, hence by the sources alone, before any target observation; (ii) the MLE over the cone is consistent as `d_u -> ∞` with C fixed, and at interior points `sqrt(d_u)(ϑ̂ - ϑ*) ⇒ N(0, I(ϑ*)^{-1})`, `I_{bb'} = (1/2) tr(Σ^{-1} G_b Σ^{-1} G_{b'})`; on the boundary of the cone the limit is the projected Gaussian of Self & Liang (1987) and consistency still holds; (iii) the plug-in kriging weights `ŵ_u` and conditional variance `v̂_u` converge to their oracle values at rate `d_u^{-1/2}` (delta method; `Σ_u ≻ 0` because `ϑ*_I > 0`).
*Proof idea.* (A2) is a linear covariance structure model (Anderson 1973, "Asymptotically efficient estimation of covariance matrices with linear structure") with `d_u` i.i.d. replicates; identifiability of such a model is equivalent to linear independence of the basis matrices; consistency and asymptotic normality of its MLE are Anderson's theorems (or standard M-estimation with a compact reparametrisation of the cone); the boundary case is Self & Liang; (iii) is the delta method applied to the smooth maps `ϑ -> w_u(ϑ), v_u(ϑ)`.

*Corollary 1 (shared coregionalization is inconsistent when roles differ; generalises Prop. 3).* If `ϑ*_u` and `ϑ*_{u'}` are not proportional, any estimator constrained to a common shape across components (ICM, LMC with one `B`, CGP-UCB with one `k_z`, RGPE's per-source weights) has transfer weights with asymptotically non-vanishing bias for at least one of u, u'. FwC's weights are consistent for both.

*Corollary 2 (asymptotic no-negative-transfer).* If `ϑ*_u = ϑ*_I e_I` then `ŵ_u -> 0`, `v̂_u -> s_u^2`: the FwC prior for component u converges to the cold-start prior. (Not a finite-`d_u` guarantee; for `d_u ≤ 3` the Dirichlet prior or an explicit gate is still needed.)

*Remark (levels are replicates).* The rate is in `d_u = prod_{f in u}(L_f - 1)`, not in C. C sets the dimension of `Σ_u` and (via A3) *which* structures are distinguishable at all; the levels decide *how well*. On T1: ligand d = 10, base 6, solvent 3; T2: ligand 3, base 2, additive 21, base x additive 42; T3: activator 7, base 3, solvent 2, three-way 42. So FwC predicts clean routing for the T1 ligand and the T2 additive, weak identification for the T2 ligand/base main effects, and *better* identification of the T2 base x additive interaction than of either main effect: a non-obvious prediction the data can check (the kernel analysis already found interaction-only agreement r = 0.46 for that pair).

**Theorem 2 (regret is paid only for components that did not transfer).** Condition on the sources and fix ϑ (oracle or plug-in). The target's prior is the GP of 2.2: `ỹ_t = sum_u Q_u a_u + ε`, `a_u ~ N(m_u, v_u I_{d_u})`, `ε ~ N(0, σ_n^2)`. Run GP-UCB on the finite set X with `β_t = 2 log(N t^2 π^2 / 6δ)`. Then with probability ≥ 1 - δ,
```
R_T <= sqrt(C_1 T β_T γ_T),   C_1 = 8 / log(1 + σ_n^{-2}),
γ_T <= (1/2) sum_u d_u log( 1 + T v_u / (N σ_n^2) ).
```
Under hard routing with `n_u` sources sharing the role attribute, `v_u = s_u^2 τ_u^2 / (n_u s_u^2 + τ_u^2) = O(1/n_u)`; under no transfer `v_u = s_u^2`. The effective dimension `sum_u d_u log(1 + T v_u/(Nσ^2)) / log(1 + T/(Nσ^2))` interpolates between 0 (everything transferred) and `N - 1` (nothing transferred: the cold-start additive GP).
*Proof idea.* Srinivas et al. 2010, Theorem 1 (Bayesian setting, finite decision set) applied to the conditional GP. For the information gain write `K_A = Φ_A V Φ_A^T` with `Φ_A` the rows of `[Q_u]_u` at the chosen points and `V = ⊕_u v_u I_{d_u}`; `log det(I + σ^{-2} Φ_A V Φ_A^T) = log det(I + σ^{-2} V^{1/2} Φ_A^T Φ_A V^{1/2}) <= sum_j log(1 + σ^{-2} v_{u(j)} M_jj)` (Hadamard) with `sum_{j in u} M_jj = sum_{x in A} (P_u)_{xx} = T d_u / N` (Lemma 1's `(P_u)_{xx} = d_u/N`); Jensen on the concave log gives the bound for every A, hence for the maximiser. Simple regret `<= R_T / T` bounds the hitting time of the 95% level in the usual way.

**Which theorem to put in the paper.** Theorem 1 with Corollaries 1-2 and the "levels are replicates" remark: it is specific to this structure, explains the empirical pattern already measured (T1 ligand vs solvent; data-learned routing failing on T2), and yields a testable prediction. Theorem 2 is standard machinery and goes in the appendix as the safety statement.

### 2.7 Why it should beat RGPE, the ICM and FSBO here; predicted gains; pilot

**Mechanism.** On T1 each target has no other campaign sharing both attributes, 2 sharing only the boron species and 3 sharing only the leaving group. Any method with one weight per source (RGPE, ICM, Tanimoto, uniform) must average over sources that are right for the ligand and wrong for the base or vice versa; the measured numbers confirm it: RGPE 9.78, ICM 10.08, uniform 10.08, Tanimoto 9.17 vs role routing 2.92 (`transfer_bo.md`). FwC can take the ligand from the leaving-group-matched sources and the base/solvent from the boron-matched ones, with soft weights, so the mechanism that gives 2.9 is representable and, by Theorem 1, learnable from the sources (d = 10 for the ligand). FSBO/ABLR have no context and 9-63 tasks: they cannot even represent the mechanism. HyperBO learns one prior for all tasks = our universal term alone (≈ uniform, 10.1).

**Pilot, part 1: structure recovery and zero-shot prediction** (`pilot_fwc.py`; MAP ϑ per component fitted on the LOO sources; LOO Pearson r between the kriged component `m_u` and the held-out `P_u ỹ_t`, vs. the uniform mean of the sources; `v_u/Σ_u^{tt}` = share of the component left unexplained):

| table | component u | d_u | var. share | MAP dictionary weights (largest; sum to 1) | LOO r: kriged / uniform mean | unexplained `v_u / Σ_u^{tt}` |
|---|---|---|---|---|---|---|
| T1 | ligand | 10 | 0.39 | text .64, leaving_group .13 (= same-electrophile .13, identical Gram on this design), indep .09 | **0.90** / 0.60 | 0.16 |
| T1 | base | 6 | 0.04 | boron .21 (= same-nucleophile .21), indep .33, text .16 | 0.62 / 0.35 | 0.50 |
| T1 | solvent | 3 | 0.23 | boron .31 (= same-nucleophile .31), indep .22, const .06 | 0.66 / 0.40 | 0.35 |
| T1 | ligand x solvent | 30 | 0.16 | indep .70, leaving_group .09 | 0.31 / 0.17 | 0.91 |
| T1 | 3-way remainder | 180 | 0.09 | indep .67, text .18 | 0.41 / 0.35 | 0.84 |
| T2 | ligand | 3 | 0.19 | text .44, const .24, indep .16, halogen .15 | 0.90 / 0.82 | 0.25 |
| T2 | base | 2 | 0.12 | const .58, halogen .17, arene .15 | 0.80 / 0.85 | 0.16 |
| T2 | additive | 21 | 0.40 | const .55, tanimoto .22, halogen .11, indep .09 | 0.86 / 0.79 | 0.26 |
| T2 | base x additive | 42 | 0.14 | const .32, indep .27, halogen .20, arene .18 | **0.76** / 0.66 | 0.42 |
| T2 | 3-way remainder | 126 | 0.05 | indep .47, arene .24, halogen .19 | 0.58 / 0.40 | 0.69 |
| T3 | activator | 7 | 0.29 | tanimoto .86, const .13 | 0.40 / 0.39 | 0.79 |
| T3 | base | 3 | 0.06 | text .46, elec .20, steric .19, ring .14 | 0.44 / 0.44 | 0.42 |
| T3 | activator x base | 21 | 0.19 | indep .48, tanimoto .35, steric .17 | 0.26 / 0.22 | 0.90 |
| T3 | 3-way remainder | 42 | 0.28 | indep .84, const .15 | 0.34 / 0.35 | 0.91 |
| T4 | fluoride | 4 | 0.56 | tanimoto .44, cyclic .17, degree .14, const .10 | 0.51 / 0.49 | 0.45 |
| T4 | base | 3 | 0.34 | degree .41, tanimoto .22, indep .16, text .12 | 0.60 / 0.56 | 0.44 |
| T4 | fluoride x base | 12 | 0.10 | tanimoto .48, indep .44 | 0.31 / 0.27 | 0.86 |
| T5 | ligand | 23 | 1.00 | const .36, indep .31, tanimoto .23, arbr_class .04, aryl_bromide .03 | 0.78 / 0.66 | 0.38 |

Reading. (i) The MAP recovers the textbook roles on T1 without being told them: ligand -> leaving group (the text kernel takes most of the weight, but on this design it acts as a smoothed same-electrophile kernel, which is *identical* to the leaving-group kernel: 4 electrophiles, one leaving group each), base and solvent -> boron species. (ii) It transfers the T1 ligand with r = 0.90 vs 0.60 for uniform averaging and leaves 16% of it unexplained. (iii) On T2 the base and additive main effects are mostly universal (constant .55-.58, as the agreement r = 0.74 said) and the base x additive interaction transfers (r = 0.76, 58% explained): the first realisation of the Remark's prediction that a d = 42 interaction can be better identified than d = 2-3 main effects. (iv) On T3 everything is weakly transferable (r 0.2-0.6, 60-90% unexplained) and the model says so through `v_u`, which is what the acquisition needs. (v) On T4 the base routes by `degree` (the pre-registered role); on T5 universal + Tanimoto + task-specific; the aryl-bromide attributes get little weight because Tanimoto absorbs them (collinearity, see A3). (vi) The MAP weights are individually unstable where kernels are collinear (text vs identity vs attribute); the kriged predictions are not.

**Design-level confounding exposed by (A3).** With substrate-identity kernels in the dictionary the rank drops to 6 of 8 on T1 and 8 of 10 on T5: on T1, "same leaving group" and "same electrophile" are the *same* matrix (each electrophile carries its own leaving group), and likewise boron species vs nucleophile; on T5 `imidazole`/`aryl_bromide` duplicate the identity kernels. So the T1 design cannot distinguish "the ligand transfers along the leaving group" from "the ligand transfers between campaigns of the same electrophile"; only a design with ≥ 2 electrophiles per leaving group could. This is a fact about the published tables that the paper should state (it bounds what the role claim can mean on T1) and a reason to prefer T5-like crossed designs for new experiments. De-duplicate exact duplicates before fitting; keep coarsenings (`arbr_class`, `imid_c2`) which are distinguishable.

**Pilot, part 2: end-to-end, same protocol as `seq_eval.py`** (greedy posterior-mean acquisition, no gate, no LLM prior, one deterministic seed, vague intercept, scale from the sources' sd/max; `pilot_seq.py`). Steps to 95% of the target maximum, mean over campaigns, compared with the recorded arms (`transfer_bo.md`, `seq/*.json`; those are means over 5-10 seeds):

| arm (steps to 95%, mean over campaigns) | T1 (12) | T2 (15) | T3 (10) | T4 (37) | T5 (64) |
|---|---|---|---|---|---|
| RGPE / ICM (`transfer_bo.md`) | 9.78 / 10.08 | 5.89 / 6.47 | 9.01 / 10.90 | 2.98 / 2.65 | 3.10 / 3.22 |
| uniform / flat / data-learned routing | 10.08 / 8.17 / 3.42 | 7.00 / 5.07 / 7.27 | 9.40 / 11.10 / 8.40 | 2.68 / 2.57 / 2.81 | 3.34 / 3.25 / 3.14 |
| role routing (textbook) / Tanimoto | **2.92** / 9.17 | 4.93 / 4.93 | 10.20 / **8.10** | 2.53 / 2.78 | 2.95 / 3.06 |
| FwC pilot A: all components transferred, MAP ϑ, greedy | 5.00 | 5.73 | 9.80 | **2.38** | **2.92** |
| FwC pilot A + EI instead of greedy | 5.33 | 6.73 | 10.30 | – | – |
| FwC pilot B: main effects transferred, interaction means set to 0 (variances kept) | 3.25 | **4.00** | 14.60 | – | – |
| FwC pilot C: A + target scale re-estimated online (n ≥ 3) | 5.00 | 5.47 | 8.90 | – | – |
| FwC pilot D: B + C | 3.92 | 3.93 | 14.60 | – | – |
| FwC pilot A with σ_n^2 = 0.01 / 0.2 | 4.92 / 5.00 | 5.73 / 5.80 | 9.80 / 9.80 | – | – |
| mean relative yield of the first (zero-shot) pick: pilot A / role / Tanimoto / RGPE | 0.81 / 0.86 / 0.79 / 0.70 | 0.82 / 0.72 / 0.87 / 0.74 | 0.55 / 0.69 / 0.62 / 0.69 | – | – |

What the pilot says (one seed, crude scale handling, no Bayesian average, no gate, so read differences > 1 step only):
1. **The mechanism works where the theory says it should.** With main-effect transfer only (pilot B) FwC gets 3.25 on T1 from the sources alone, between the data-learned routing (3.42) and the oracle textbook roles (2.92), and 6.5 steps below RGPE/ICM; on T2 it gets 4.00, below every recorded arm (best 4.93) and below RGPE (5.89): the universal base term and soft weights do what the hard-mask `data` arm (7.27) could not. On T4/T5 the full model is already at or below the best recorded arm (2.38 vs 2.53; 2.92 vs 2.95).
2. **MAP-estimated interaction transfer hurts on T1/T2 and is essential on T3.** Transferring the kriged interaction means costs 1.7 steps on T1 and 1.7 on T2 (A vs B) but saves 4.8 on T3 (A 9.8 vs B 14.6); with the online scale, T3 reaches 8.9 (Tanimoto 8.1). The kriged interaction components have positive LOO correlation (0.3-0.6) yet degrade the *argmax* on T1/T2: the ML/MAP fit over-estimates their transferable share (ill-conditioned dictionary, C = 11-14, text/arene kernels fitting the sample covariance). Two consequences for the design, both inside the model: (a) estimate ϑ_u by leave-one-source-out predictive score (closed-form GP LOO residuals from `(Σ_u^{SS})^{-1}`; Bachoc 2013 shows CV is more robust than ML under covariance misspecification) or at least Bayesian-average over ϑ rather than take the MAP; (b) keep the independence vertex in every mixture so a component whose kriged mean does not predict held-out sources is switched off. This is the GP form of the harness's transfer-form gate, which picks `main` on 9/12 T1 targets and `full` on T3, and it must be per component and data-driven, not a fixed choice.
3. **Greedy beats EI** under a 20-step hitting-time metric with this prior (A vs A+EI: +0.3 to +1.0 steps). Keep the posterior-mean argmax as the default acquisition (it is also what the recorded arms use, so the comparison is about the model), report EI as the ablation, and consider a hitting-time acquisition `P(ỹ(x) ≥ q)` only if time allows.
4. **Zero-shot first picks are competitive** on T1/T2 (0.81/0.82 vs 0.86/0.87 for the best arm and 0.70/0.74 for RGPE) and worse on T3 (0.55 vs 0.69), where the first pick needs the whole-condition prior that FwC shrinks heavily. The remaining gap to the T1 oracle (3.25 vs 2.92) is in the first 3 picks of the two low-yield Cl campaigns; a Dirichlet prior with the (correct) LLM roles should close part of it.
5. σ_n^2 is irrelevant in [0.01, 0.2]; the online scale helps T2/T3 and should carry a log-normal prior centred on the sources' ratio (its pure-ML version cost one T1 campaign 16 steps in pilot D).

**Predicted final numbers** (after the 2-week implementation: CV/Bayesian ϑ with the independence vertex, per-component inclusion by held-out predictive gain, online scale with a prior, greedy acquisition, LLM Dirichlet prior with κ = 2), steps to 95%, lower is better:

| | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| RGPE / ICM (measured) | 9.8 / 10.1 | 5.9 / 6.5 | 9.0 / 10.9 | 3.0 / 2.7 | 3.1 / 3.2 |
| best existing arm (measured) | 2.9 (role) | 4.9 (role, Tanimoto) | 8.1 (Tanimoto) | 2.5 (role) | 2.95 (role) |
| FwC-GP (predicted) | **2.9-3.3** | **4.0-4.8** | 8.5-10 | 2.3-2.6 | 2.9-3.1 |
| why | learned per-component routing ≈ oracle roles (pilot B 3.25) | universal base + soft weights (pilot B 4.00); the base x additive interaction is a further gain only if its inclusion gate fires | weak transfer; interaction/whole-table transfer must be kept (pilot C 8.9); honest tie or loss vs Tanimoto | floor; pilot 2.38 | floor; pilot 2.92 |

Significance expectations: T1 vs RGPE/ICM: paired difference ≈ -6.5 with CI excluding 0 (the role arm already shows [-9.9, -4.4]); T2 vs RGPE: -1.5 to -2, CI plausibly excluding 0 with 15 campaigns if the pilot's 4.0 holds over seeds; T2 vs role/Tanimoto: -0.5 to -1, CI including 0; T3-T5: no significant differences expected in either direction. The paper's win is T1 + T2 + the explanation (Theorem 1) + the structure-recovery figure, not T3-T5.

### 2.8 How it could fail on T2 and T3, and what to do about it

**T2 (BH).**
- *Few replicates for the factors that matter:* ligand d = 3, base d = 2. `ϑ̂_u` is diffuse (the pilot's base weights `const 0.58 / halogen 0.17 / arene 0.15` are not to be trusted individually). Prediction is more stable than the decomposition (collinearity hurts the weights, not the fitted covariance), but a wrong vertex can still be picked. Mitigations: Bayesian averaging over ϑ (never a single vertex), the Dirichlet prior from the LLM (roles are correct for ligand and base on T2), and the universal term, which is in every mixture. Note `data` fell to 7.3 on T2 precisely by hard-selecting an attribute from noise.
- *The optimum is driven by base x additive:* if FwC's interaction component transfers (pilot: r 0.77, 58% explained) this is a gain; if the target's interaction is idiosyncratic the prior mean is wrong in exactly the cells that matter and the posterior variance (`v_u ≈ 0.4 s_u^2`) must rescue it through exploration; with greedy acquisition it would not. EI is therefore not optional on T2.
- *Missing cells:* 5 of 3960 source cells; imputing them with the campaign's additive fit changes `W_u` negligibly, but the ANOVA basis needs the complete grid, so imputation is required (same as the ICM baseline).
- *Scale of the target:* vague intercept + source-derived scale; if a target has a much flatter table than the sources (one T5 campaign is all zero), the standardised prior mean is over-confident. Estimate the scale online once n ≥ 4 (cheap: one scalar ML).

**T3 (AMIDE).**
- *Nothing transfers at the component level* (kriging r 0.2-0.6; 60-90% unexplained; the three-way remainder carries 28% of variance and is 84% task-specific). FwC's prior mean is then close to flat and the method degrades to a cold-start additive GP with calibrated variances. Cold start on this table is 15.9 steps (`cold`), uniform transfer 9.4, Tanimoto whole-condition 8.1: the universal and Tanimoto dictionary elements give FwC the same information the Tanimoto arm uses (the pilot puts 0.86 of the activator's weight on Tanimoto), so a tie around 8-9 is the realistic outcome and a loss to 8.1 is possible because EI spends steps on exploration that a lucky prior does not need.
- *Over-smoothing:* the additive + pairwise prior pulls the posterior towards main effects; if the optimum is an idiosyncratic three-way cell, FwC finds it no faster than random *unless* the remainder component keeps enough variance: with `v_{[m]} ≈ 0.9 s^2` it does. Do not shrink the remainder by a geometric prior on T3-like tables; let `ϑ` decide.
- *Fingerprint kernel picking up spurious structure* (the `data` arm did this on T2): Bayesian averaging and the independence term bound the damage; report the posterior, not the MAP.
- *Honest statement for the paper:* "FwC transfers what is transferable; on a table where the interaction structure is campaign-specific it correctly declines to transfer and performs as a well-calibrated single-task GP."

**General.**
- *MAP over-transfer of interactions (observed in the pilot):* kriged interaction means with LOO r = 0.3-0.6 still cost 1.7 steps on T1 and T2, while removing them costs 4.8 steps on T3. Any fixed choice loses on some table; the estimator must decide per component from held-out sources (CV-estimated ϑ with the independence vertex, 2.2) and the paper must show the per-component decisions. If the CV criterion is too noisy with 9 sources (T3), fall back to a two-level decision (transfer main effects always; transfer interactions only when their pooled LOO gain is positive), which is what the current gate does and what pilot B/A implement by hand.
- (A2) isotropy within `V_u` is false when similar levels (similar ligands) have correlated effects; this reduces the effective number of replicates and makes Theorem 1's rate optimistic. Algorithm B addresses it; the practical check is a permutation test of the columns of `A_u`.
- Ill-conditioning of the dictionary (`σ_min/σ_max ≈ 0.015`) means the *role posterior* must be reported over coarse hypotheses (attribute-match vs similarity vs universal vs none), not over individual kernels, and that text and fingerprint kernels can masquerade as identity kernels (already observed in `kernel.py`: corr(role, text) = 0.69 on the T1 base).
- T4/T5 budget 8: EI's exploration can cost ~0.2 steps against the floor; use greedy for the first two picks (already the protocol) and switch to EI; or report both.

### 2.9 Implementation plan (≤ 2 weeks, one engineer, CPU)

Reuse: `scripts/mech_role/tables.py` (loaders, attributes, substrates), `kernel.py` (Tanimoto/text Grams), `seq_eval.py` (protocol, seeds, metric, bootstrap), `transfer_bo.py` (standardisation, log-EI, pairing with recorded arms). New code lives in one module `chemharness/fwc.py` (~400 lines) plus a script `scripts/mech_role/fwc_eval.py`.

- **Days 1-2. ANOVA machinery.** Grid tensor per table; `P_u` via axis means (no N x N matrices needed for projections); Gram statistics `W_u`; imputation of missing cells by the campaign's additive fit; unit tests: Parseval (`sum_u ||P_u y||^2 = ||y - mean||^2`), `P_u P_v = 0`, Lemma 1 check for the Hamming kernel (the pilot already does this), `(P_u)_{xx} = d_u/N`.
- **Days 3-4. Structure estimation.** Dictionary builder (constant, attributes, substrate identities with exact-duplicate removal, Tanimoto, text, identity, optional LLM partition); profiled-scale log-likelihood; MAP (L-BFGS, 3 restarts), closed-form LOO predictive score, and simplex quadrature with Dirichlet prior; role posterior over coarse hypotheses; A3 rank check per table; reproduce `kernel.py`'s ranking of attributes per factor as a consistency check. The pilot scripts (`pilot_fwc.py`, `pilot_seq.py`, ~350 lines) already do the ANOVA projections, the MAP fit, the kriging prior and the sequential loop; port them rather than rewrite.
- **Days 5-6. Zero-shot prior and sequential loop.** `w_u, m_u, v_u`; vague intercept; scale from sources, then online with a log-normal prior (n ≥ 3); exact conditioning; greedy (default) and log-EI; plug into the `seq_eval` protocol (same seeds/budgets/metric), run all five tables, pair with the recorded arms and with `transfer_bo.json`; campaign-bootstrap CIs. First target: reproduce pilot B/A/C numbers (T1 3.25, T2 4.00, T3 8.9, T4 2.38, T5 2.92) under the real protocol with 5-10 seeds.
- **Days 7-8. Per-component inclusion and the T3 question.** CV-estimated ϑ vs MAP vs Bayesian average, each with the independence vertex; verify that the per-component decision reproduces "main effects on T1/T2, interactions on T3" from the sources alone (this is the paper's key mechanism figure after structure recovery); the T2 base x additive prediction (Remark after Thm 1); geometric prior centre on `s_u` as an option; ablations: (a) ϑ shared across components (= context-ICM; isolates "factor-wise"), (b) vertices only (= hard routing / similarity; isolates "soft, learned"), (c) main effects only, (d) no universal term, (e) no fingerprint/text, (f) greedy vs EI, (g) MAP vs CV vs Bayesian average, (h) with/without online structure update.
- **Days 9-10. LLM priors.** κ sweep with the recorded role annotations (chemist, GPT-6.2-Sol, GPT-6-Luna, GLM-4.7; `llm_roles/*.json`); deliberately wrong roles; declared pairs; level equivalences; the "role posterior vs annotated role" figure (one panel per factor, five tables).
- **Days 11-12. Theory checks and static benchmark.** Simulation of Theorem 1 (error of `ϑ̂` vs `d_u`, Fisher information; boundary behaviour); misspecification experiment for Corollary 1 (fit the shared-shape model on T1, show the biased weights). Optional: RxnOptBench with the single-task FwC prior (`sum_u s_u^2 P_u`, scales from the measured rows' table or from a related table) as the "model-based rule" with the LLM prior as tie-breaker; expected +0-2 points over the model-free rule, so only if time remains.
- **Days 13-14. Write-up:** method figure (ANOVA components x task kernels), structure-recovery figure, main table with paired CIs, ablation table, failure analysis on T3.

Risk buffer: if the Bayesian quadrature is unstable, ship MAP + the Dirichlet prior (what the pilot already does, with no prior).

### 2.10 Paper title

"Which Past Campaign Informs Which Factor? Factor-wise Coregionalization for Transfer Bayesian Optimization over Factorial Designs"
(alternative: "Levels Are Replicates: Identifying Factor-Specific Transfer Structure for Multi-Task Bayesian Optimization")

---

## 3. Algorithm B (compact, optional): Kronecker task x level coregionalization

1. **Core idea.** Drop the within-component isotropy (A2): let `A_u ~ MN(0, Σ_u(ϑ_u), Λ_u)`, a matrix-normal with task covariance `Σ_u` (as in A) and a level covariance `Λ_u` on `V_u` learned from the sources (`d_u x d_u`; for a main effect this is the covariance of level effects across campaigns, i.e. "similar ligands behave alike"). Kernel: `sum_u Σ_u(ϑ_u) ⊗ Q_u Λ_u Q_u^T`. Inference: flip-flop MLE (Dutilleul 1999) alternating closed-form updates of `Σ_u` (given `Λ_u`, with `tr(Λ_u) = d_u` to fix the scale) and `Λ_u` (given `Σ_u`), shrunk towards `I` with a Ledoit-Wolf-type weight because `C_S < d_u` on T2 (additive, d = 21, 14 sources) and T5 (d = 23, 63 sources is fine). Prediction: the same conditional as A but with `v_u P_u` replaced by `v_u Q_u Λ_u Q_u^T`; a measured level now informs correlated levels. Acquisition and complexity unchanged (`Λ_u` is `d_u x d_u`, d ≤ 180 on T1's remainder; use `Λ = I` for components with `d_u > C_S`). A descriptor kernel on levels (DFT descriptors where available) can be added as the prior centre of `Λ_u`, which also admits unseen levels.
2. **Closest works.** Matrix-variate / Kronecker GPs (Stegle et al. 2011; Bonilla et al. 2007's ICM is `B ⊗ K_x` with a parametric `K_x`): B learns a free `Λ_u` per *component* and ties the task side to context. LVGP (Zhang, Apley & Chen 2020): latent embeddings of categorical levels learned within one task; B learns the level covariance *across* tasks, for each ANOVA component. Kronecker covariance estimation (Werner, Jansson & Stoica 2008): the identifiability/consistency results B relies on.
3. **Theorem.** Identifiability of `(Σ_u, Λ_u)` up to a scalar given `tr Λ_u = d_u`, and consistency of the flip-flop MLE as `min(C_S, d_u) -> ∞` with the ratio bounded (Werner et al. 2008 give the asymptotic normality; the shrinkage version follows Ledoit-Wolf's consistency). The point of stating it: it quantifies the loss of "replicates" relative to Theorem 1 (effective replicates = `tr(Λ)^2 / tr(Λ^2) ≤ d_u`).
4. **Why / where it helps.** Only within-target learning changes (the zero-shot prior mean is identical to A's if `Λ_u` is estimated from the same sources, up to the weighting of directions). Gains plausible on T1 (ligand: 11 levels, 11 sources) and T5 (24 levels, 63 sources), ≤ 0.3 steps; T2/T3 risk: `C_S < d_u` makes `Λ̂` degenerate, and over-shrinking towards `I` returns A, so B cannot be much worse than A but adds a tuning knob. On T3 B does nothing for the real problem (campaign-specific interactions).
5. **Plan.** 3 days on top of A (days 12-14 if A is finished early): flip-flop with shrinkage, permutation test of (A2) per component (the diagnostic that justifies B), rerun T1/T5.
6. **Title.** "Levels Are Not Exchangeable: Kronecker Task x Level Priors for Transfer over Categorical Designs" (as a section of the A paper, not a separate paper).

---

## 4. Figures and ablations that carry the paper

1. *Structure recovery.* For every (table, factor): posterior mass on {attribute-match (which one), substrate identity, fingerprint, text, universal, none}, next to the chemist's and the three LLMs' annotations and `kernel.py`'s gap statistic. This is the paper's scientific question (does transfer follow a factor-specific attribute rather than overall similarity?) answered per factor with a likelihood, and it is the same model that then optimises.
2. *Levels are replicates.* Error of `ϑ̂` and of the kriging weights vs `d_u`, from (i) simulation under (A2) and (ii) sub-sampling levels of the T1 ligand and the T2 additive.
3. *Main table.* Steps to 95% with paired campaign-bootstrap CIs: FwC vs RGPE, ICM, role routing, data-learned routing, Tanimoto, uniform, on all five tables; plus the ablation (a) "shared ϑ" (context-ICM) which should collapse to ≈ 10 on T1 and is the cleanest demonstration of Corollary 1.
4. *Calibration.* Predicted `v_u` vs realised LOO residual energy per component (the `v_u` are the method's claim about what it does not know; T3 is where this matters).
5. *LLM prior.* Steps vs κ for correct and deliberately wrong roles; shows that the prior helps where `d_u` is small and cannot hurt where `d_u` is large.

## 5. What I would not do

- Deep kernels or meta-learned feature maps (FSBO-style): 9-63 tasks, no GPU, and the structure here is discrete and known; it would be a weaker model that is also harder to explain.
- A free-form `B_u` per component (LMC with learned matrices): not identifiable before target data, and C is too small for `C^2/2` parameters per component.
- Thompson sampling over structures as the headline acquisition: it adds variance to a metric evaluated on 10-15 campaigns; keep it as a one-line ablation.
- Spending time on T3 beyond the honest failure analysis: the data say the structure there is campaign-specific; no transfer method will get a CI-excluding-zero gain over Tanimoto on 10 campaigns.
- Trusting MAP marginal likelihood for the interaction components (pilot: it costs 1.7 steps on T1 and T2). Use the held-out predictive score or the Bayesian average, and show the per-component decisions in the paper.
- Using EI as the headline acquisition for a 20-step hitting-time metric; the pilot loses 0.3-1.0 steps to it on every large table. Greedy by default, EI as the ablation.

# SYNTHESIS — one algorithm from four brainstorms

Written 2026-12-02 as lead author / area chair. Inputs: `CONTEXT.md`, `A_bayes_structure.md` (LRGP),
`B_factor_kernels.md` (FwC-GP, pilots), `C_invariance_safe.md` (IBT), `D_llm_hypotheses.md` (PACT, probe,
stream protocol), `runs/results/mech_role/{transfer_bo.md,summary.md}`, the three pilot scripts in the session
scratchpad (`pilot_fwc.py`, `pilot_seq.py`, `bf_probe.py`), and a web check of the closest literature (Section 3).
Everything below is a specification; no new experiment was run for this document. Numbers quoted as "measured" come
from `transfer_bo.md` / `summary.md`; numbers quoted as "pilot" come from B's one-seed pilots or D's probe.

---

## 0. Decision summary

**One algorithm: ARC-GP — ANOVA-term, Attribute-Routed Coregionalisation.** A multi-task GP over
(campaign, design point) whose latent processes are the ANOVA terms of the factorial grid (main effects, pairwise
interactions, higher-order remainder), where *every term has its own task covariance*, that covariance is a
non-negative combination of a fixed dictionary of context kernels (universal, one attribute-match kernel per context
attribute, fingerprint similarity, identity), and the *support* of the combination — which kernels are switched on
for which term — is a discrete latent variable identified from the completed campaigns alone (the d_e contrast
dimensions of a term are i.i.d. replicates, so evidence grows with the number of levels, not with the number of
campaigns). Language-model role hypotheses enter only as a calibrated prior over that latent support. The target's row
of every task covariance is a known function of its context, so the transferred prior is available before the first
experiment; the target's own observations re-weight the structures online; acquisition is averaged over structures
and maximises the probability that the next experiment is within 5 % of the maximum (the metric). A no-transfer
structure with fixed prior mass makes the mixture never worse than cold start by more than a constant number of nats.

What is taken from each brainstorm, and what is dropped:

| From | Kept in ARC-GP | Dropped (and why) |
|---|---|---|
| A (LRGP) | latent support per term; exact enumeration + Bayesian model averaging; zero-shot target row and Theorem 1(iii) (free coregionalisation cannot do this); private structure with floor mass; H(S) regret remark | ddCRP partitions (needs ≥ 30 campaigns; T4/T5 are at the floor) |
| B (FwC-GP) | Lemma 1 (level-exchangeable kernels are diagonal in the ANOVA basis); dictionary cone and its vertices = heuristics; "levels are replicates" rate d_e^{-1/2}; pilot numbers as calibration targets; LOO-source predictive score as the pre-registered fallback estimator; Theorem 2 (regret only for non-transferred terms); the per-component mechanism figure | Kronecker task × level covariance (≤ 0.3 steps, adds a knob); text kernel in the default dictionary (masquerades as substrate identity) |
| C (IBT) | private member as the safety mechanism; prequential (Bayes = Hedge = e-value) weighting of structures by target data; hit-probability acquisition as the metric-matched rule; anytime-valid certificate as a *reporting* layer (Proposition 4) | betting as a *control* layer; CET conformal variant; two-attribute lattice depth by default |
| D (PACT) | simplex-grid, Jeffreys-scale, Student-t exact evidence (no MAP); LLM vote shares as a mixture prior with a trust parameter fitted leave-one-table-out; Theorem 2 (evidence value of the prior in campaigns, with calibration); campaign-stream protocol; prequential bookkeeping | closed-loop LLM re-querying with constructed partitions (not in two weeks; stated as future work); LLM level-equivalence classes (ablation only) |

Why this merge clears the ICML bar: the four proposals are the same hierarchical model seen from four sides. ARC-GP
is that model stated once, with (i) a theorem that explains the pattern already measured on these tables (routing
works for the 11-level T1 ligand, not for the 4-level solvent; data-learned hard routing fails on T2), (ii) a priced
role for the language model that is falsifiable in a protocol no transfer-BO baseline can enter, (iii) a per-term
transfer-form decision inside the model that subsumes every heuristic and gate in the current harness, and (iv) a
credible mechanism, already seen in a pilot, for beating RGPE / ICM by ~6 steps on T1 and ~1.5–2 on T2.

---

## 1. The algorithm

### 1.1 Name and one-paragraph statement

**ARC-GP (ANOVA-term, Attribute-Routed Coregionalisation).** Let the response of campaign c on the factorial grid be
decomposed into orthogonal ANOVA terms e (main effects, pairs, remainder). ARC-GP is the multi-task GP
`k((c,x),(c',x')) = Σ_e K^(e)(c,c') · P_e(x,x')`, where P_e is the orthogonal projector onto term e and K^(e) is a
term-specific task covariance of the form `s_e² Σ_b π_{e,b} G_b(z_c, z_c')` over a dictionary {G_b} of PSD context
kernels (universal, attribute-match for each attribute, fingerprint Tanimoto, identity). The support pattern
h_e ∈ H_e = {private, pool, route(a) for each attribute a, sim} of the weights π_e is a discrete latent variable with
an LLM-tilted prior; the sources' complete tables give its posterior in closed form, factorised over terms, before
any target data; the target's zero-shot prior is the exact Gaussian conditional given the sources under each
structure; the target's observations update the posterior over structures; acquisition is the structure-averaged
probability of hitting 95 % of the maximum; a no-transfer structure with fixed prior mass bounds the harm of any
wrong transfer. The current heuristics (uniform, attribute routing, similarity weighting, data-learned routing,
main / hybrid / full transfer form, the structure and transfer-form gates, the ridge corrector) are vertices or
plug-in approximations of this one model.

### 1.2 Setting and notation

- Campaigns c ∈ [C] (sources, complete tables) and target t. Factors f ∈ [m], level sets L_f, grid X = Π_f L_f,
  N = |X| (20–308). Context z_c = (a_1(c), …, a_K(c), fingerprint φ_c, text) — text unused by default.
- Terms e ∈ E = non-empty subsets of [m]: |e| = 1 main effects, |e| = 2 pairs, e = [m] the remainder (for m = 2 the
  pair *is* the remainder; for m = 1, E = {main}). d_e = Π_{f∈e}(L_f − 1).
- Orthonormal ANOVA basis: for factor f let H_f ∈ R^{L_f×(L_f−1)} be Helmert contrasts (orthonormal, ⊥ 1). For term e,
  Φ_e = ⊗_{f∈[m]} (H_f if f ∈ e else 1_f/√L_f) ∈ R^{N×d_e} (grid flattened in C order). P_e = Φ_e Φ_eᵀ. The P_e are
  mutually orthogonal, Σ_e P_e = I − 11ᵀ/N, (P_e)_{xx} = d_e/N. P_e y is computed by axis means (B's
  `anova_project`), never by N×N products.
- Standardisation: sources ỹ_c = (y_c − ȳ_c)/σ_c (σ_c in yield units kept for the target scale prior). Constant
  campaigns are dropped as sources. Missing cells (T2: 5 of 3960) imputed by the campaign's additive fit, 10 rounds.
- Sufficient statistics: B_e ∈ R^{C×d_e}, row c = Φ_eᵀ ỹ_c; Gram W_e = B_e B_eᵀ (C×C). ‖B_e[c]‖² = ‖P_e ỹ_c‖² = the
  energy of term e in campaign c.

**Lemma 1 (level-exchangeable kernels; B §1, classical).** A PSD kernel on [C]×X invariant under relabelling levels
within each factor is exactly Σ_e K^(e) ⊗ P_e with K^(e) PSD C×C. The exponentiated-Hamming kernel used by the
RGPE/ICM baselines is the single-task case with one eigenvalue per term (geometric in |e|); ICM = Σ_e (λ_e B) ⊗ P_e,
one coregionalisation matrix for every term. Proof: Schur's lemma on the irreps of Π_f S_{L_f}; cite Stitson et al.
1997 / Durrande et al. 2013 for the ANOVA-kernel decomposition. Stated as a lemma, not a contribution.

### 1.3 Generative model

**Dictionary of context kernels** on all C+1 campaigns (so the target's row is known from its context):
```
G_0  = 11ᵀ                          universal transfer
G_a  = [a(c) = a(c')]  for a ∈ [K]  attribute match (one per context attribute; exact duplicates removed,
                                     and any G_a equal to G_0 or I removed; coarsenings such as T2 'ring'
                                     of 'arene' are kept — they are linearly independent)
G_s  = Tanimoto(φ_c, φ_c')           fingerprint similarity (PSD; unit diagonal)
G_I  = I                             task-specific (no transfer)
```
All elements have unit diagonal. Substrate-identity and text kernels are *not* in the default dictionary (B's rank
check: identity kernels duplicate attribute kernels on T1/T5 and text is collinear with them); they are ablations.

**Per-term task covariance and latent support.** For each term e,
```
K^(e) = s_e² Σ_{b ∈ supp(h_e)} π_{e,b} G_b ,   π_e on the simplex over supp(h_e),   π_{e,I} ≥ π_min
h_e ∈ H_e = { private: supp = {I}
            , pool:    supp = {0, I}
            , route(a): supp = {0, a, I}  with π_a ≥ π_min      (one per attribute a)
            , sim:     supp = {0, s, I}  with π_s ≥ π_min }
```
|H_e| = K + 3 (T1: 5, T2/T3/T4: 6, T5: 7). Ablation: two-attribute supports route(a,b) and route(a)+sim
(|H_e| ≤ 18). The remainder term e = [m] uses H = {private, pool, sim} (pool/sim on the remainder *is*
whole-condition transfer, uniform or similarity-weighted; private on the remainder is "interactions exist but are
campaign-specific").

Generative law per term: the d_e columns of [B_e; b_{t,e}] are i.i.d. N_{C+1}(0, K^(e)). Target response:
```
f_t(x) = Σ_e Φ_e(x)ᵀ b_{t,e}      (standardised units)
y_t(x) = μ_t + β_t f_t(x) + ε,   ε ~ N(0, β_t² s_t²),   μ_t ~ N(0, ν²) (vague),   β_t ~ LogNormal(log β̄, σ_β²)
```
with β̄ = mean_c σ_c (the sources' yield-unit scale). Note: the target's observations are raw yields; `TCampaign.rel`
is used only for the metric.

**Scale and within-hypothesis weights.** s_e² carries a Jeffreys prior p(s²) ∝ 1/s² (common to all h ∈ H_e, so
Bayes factors are well defined); π_e carries a uniform prior over a fixed simplex grid Π_h with step 1/10 and
π_min = one grid step (|Π_pool| = 9: π_0 ∈ {0.1, …, 0.9}; |Π_route| = |Π_sim| = 45: compositions of the remaining
8 tenths into (π_0, π_a, π_I) after reserving one tenth each for π_a and π_I). No MAP anywhere:
B's pilot showed MAP over-states the transferable share of interaction terms by 1.7 steps on T1/T2.

**Prior over structure — the only place the LLM enters.** With LLM vote shares q_e(h) over {pool, route(a)}
(q_e(pool) = share of "none"; from the n = 3 samples per backbone in `runs/results/mech_role/llm_roles/*.json`;
q_e(sim) = 0, q_e(private) = 0):
```
p(h_e)        = (1 − ρ_e) · u_e(h_e) + ρ_e · q_e(h_e)     over h_e ≠ private,  u_e uniform on H_e \ {private}
p(h_e = priv) handled by the floors below (the LLM can never remove the no-transfer option)
ρ_e           = sigmoid(θ_0 + θ_1 (u_e − 2/3)),   u_e = max_h q_e(h) ∈ {1/3, 2/3, 1}  (unanimity)
```
θ = (θ_0, θ_1) is the *only* meta-learned quantity: fitted by leave-one-table-out empirical Bayes, maximising
Σ_{terms e of the other four tables} log Σ_h p_θ(h) p(B_e | h) (the sources' marginal likelihood under the prior).
Default if the fit is degenerate: ρ = 0.5 for unanimous votes, 0.3 for 2–1 splits (Theorem 2(v) gives
ρ* = (aM − 1)/(M − 1) for proposal accuracy a; a ≈ 0.6, M = 4 ⇒ ρ* ≈ 0.47). LLM pair-interaction votes and level
equivalences are *not* used by default (ablation; the data estimate pair energies directly).

**Floors (the safety mechanism, Section 1.7).** After the source update, the structure prior for the target phase is
```
p_0(h_e) = (1 − ε_1) · p(h_e | B_e, LLM) + ε_1 · 1[h_e = private]            per term
p_0(S)   = (1 − ε_0) · Π_e p_0(h_e)       + ε_0 · 1[S = S_⊥]                 S_⊥ = all terms private (cold start)
```

### 1.4 Inference

**Stage 1 — sources, closed form, factorised over terms (no target data).** For term e, hypothesis h, node π ∈ Π_h:
```
T_π   = Σ_b π_b G_b[sources, sources]                        (C×C; Cholesky)
ℓ(e,h,π) = −(d_e/2) log det T_π − (C d_e/2) log Q_π,   Q_π = tr(T_π⁻¹ W_e)       (Jeffreys scale integrated;
                                                               the constant depends on (C, d_e) only and cancels)
log p(B_e | h) = log mean_{π ∈ Π_h} exp ℓ(e,h,π)              (uniform node prior)
p(h | B_e, LLM) ∝ p(h) p(B_e | h);   ω_π = p(π | h, B_e) ∝ exp ℓ(e,h,π)
```
Per node, the target's kriging quantities (k_π = Σ_b π_b G_b[sources, t]; G_b[t,t] = 1):
```
ŝ²_π = Q_π / (C d_e − 2)                     (posterior mean of s_e² under Jeffreys)
w_π  = T_π⁻¹ k_π                             (C weights on the sources)
v_π  = ŝ²_π (1 − k_πᵀ w_π)                   (residual variance per contrast dimension)
w̄_h  = Σ_π ω_π w_π ;   v̄_h = Σ_π ω_π v_π + Σ_π ω_π ‖(w_π − w̄_h)ᵀ B_e‖² / d_e      (mixture mean and variance)
private: w̄ = 0,  v̄ = tr(W_e) / (C d_e − 2)
```
Cost: Σ_e |H_e| |Π_h| (C³/3 + C²) ≤ 7 · 7 · 45 · 64³/3 ≈ 2·10⁸ flops on T5 (64 campaigns); milliseconds elsewhere.
Diagnostics written per (table, target, term): p(h | B_e) with and without the LLM prior, data-best attribute, LLM
votes, chemist role — this table is the paper's answer to the scientific question.

**Stage 2 — target, online.** Structures S = (h_e)_e over the *pruned* product set: per term keep the hypotheses with
p_0(h_e) ≥ 10⁻³ (private is always kept by the floor); if the product exceeds 4096 keep the 4096 of largest p_0(S);
add S_⊥. Under S the target prior on the grid (standardised units) is
```
m_S = Σ_e Φ_e B_eᵀ w̄_{h_e}  ∈ R^N ,     K_S = Σ_e v̄_{h_e} P_e  (N×N; a linear combination of |E| fixed matrices)
```
After n observations at cells O with raw yields y_O, for each S and each β on a 9-point log-grid
(log β̄ ± 1.2, prior LogNormal(log β̄, σ_β²)):
```
y_O | S, β  ~  N( β m_S[O],  β² (K_S[O,O] + s_t² I) + ν² 11ᵀ )          (μ_t marginalised)
log p(y_O | S) = logsumexp_β [ log p(y_O | S, β) + log p(β) ]
p(S | y_O) ∝ p_0(S) · exp( η · log p(y_O | S) )                              (η = 1: Bayes; η < 1: tempered)
```
Posterior of f on the grid under (S, β): standard Gaussian conditioning (n ≤ 20; the N×n cross-covariance is
K_S[:,O], shared structure across S so the per-term pieces P_e[:,O] are cached once). Cost per step:
|S_pruned| · 9 · (n³ + N n²) ≤ 4096 · 9 · 1.3·10⁵ ≈ 5·10⁹ worst case, ≈ 10⁸ typical (|S_pruned| ≈ 20–100).

### 1.5 Acquisition

The metric is the first step at which y ≥ 0.95 · max y. The myopic policy that minimises its expectation maximises
the probability that the *next* experiment is a hit. Default acquisition, **NOP (near-optimum probability)**, in its
cheap marginal form:
```
q̂   = 0.95 · max_x μ_mix(x)                                           (μ_mix in yield units: Σ_{S,β} p(S,β) (μ̂_t + β μ_{S,β}))
NOP(x) = Σ_{S,β} p(S,β | y_O) · Φ( (μ̂_t + β μ_{S,β}(x) − q̂) / (β σ_{S,β}(x)) ),    x ∉ O
```
This is probability-of-improvement with the metric's threshold instead of the incumbent, averaged over structures
(Kushner 1964). First pick (n = 0): argmax of the prior mixture mean (deterministic; matches the protocol's "first
pick from the arm's own prior"). Ties: seeded random order (as `transfer_bo.py`). Ablations: greedy posterior-mean
argmax (B's pilot default; beat EI by 0.3–1.0 steps), EI-BMA (exact mixture EI, as A/D), TS over structures
(sample S then θ; C's and A's theorem arm), joint-sample NOP (M = 256 joint draws; accounts for the uncertainty of
the maximum). Pre-registered switch: if at checkpoint G3 NOP is worse than greedy by > 0.3 steps on the paired
T1 + T2 mean, greedy becomes the default and NOP the ablation; the paper reports both either way. Theorem 3 is
stated for UCB (fixed structure) and TS (mixture); NOP has no regret theorem and the paper says so.

### 1.6 Interactions: the transfer-form decision inside the model

Pairs and the remainder are terms like any other, so each gets the same per-term decision from the sources:
`private` (exists — its variance v̄ = mean energy — but is learned from the target: the GP explores combinations),
`pool`/`sim` (whole-condition transfer, uniform or similarity-weighted), `route(a)`. "Exists" is not a separate binary:
a pair with no real interaction has energy ≈ noise and gets a small v̄ automatically; an interaction-order shrinkage
prior (s_e² ∝ γ^{|e|}) is an ablation, not a default. For m = 2 the pair is the remainder and is confounded with
noise in an unreplicated factorial; this is stated, and s_t² is the noise floor. The harness's main / hybrid / full
forms are the corner cases (all pairs private / pairs routed by the roles / all terms pool); its one-shot
transfer-form gate becomes a posterior that the target's observations can revise.

### 1.7 Safety: decision

**Decision: the no-transfer component with fixed mass is the safety mechanism; the betting layer is a certificate
for the scientific claim, not a control.** Reasons: (i) the per-term floor ε_1 and the cold-start structure S_⊥ at
mass ε_0 give an assumption-free bound (Theorem 3(b)): the mixture's cumulative log loss never exceeds that of cold
start by more than log(1/ε_0) nats, and that of "term e private" by more than log(1/ε_1) — the Bayesian form of the
existing Hedge bound (Prop. 2) at zero implementation cost; (ii) the hitting-time metric is decided in the first
2–5 picks, where e-processes cannot have power; (iii) the acting weights p(S | y_O) are already the prequential
likelihood weights C proposed (Bayes = exponential weights with log loss = e-values against any fixed member).
What survives from C: the anytime-valid certificate (Proposition 4) on bounded squared-error differences between
the "route(a)" and "pool" predictions for factor f, with plug-in Kelly bets, reported per factor as the fraction of
targets with "route ≻ pool" certified at α = 0.1, and "mix ≻ private" as the no-negative-transfer certificate. It
is implemented last (day 12) and dropped if the schedule slips; no decision in the loop depends on it.

### 1.8 The current heuristics as corner cases

| Harness / baseline | ARC-GP special case |
|---|---|
| `UniformStructure` | h = pool for every term, π_I → π_min |
| `AttributeRouting(r)` (chem_role, llm_role) | h_f = route(r(f)) with π_0 → 0; pairs private |
| `FlatAttributeStructure` | route(a) averaged over a with equal π (ablation hypothesis) |
| `DataLearnedStructure` | MAP over {route(a)} by a gap statistic instead of the evidence; no pool/private; no Occam |
| `SimilarityStructure` (tanimoto / text / dft) | h = sim for every term |
| `ConditionTransfer` main / hybrid / full | pairs + remainder private / routed / pool |
| `GatedStructure`, transfer-form gate | hard LOCO selection between two or three structures → posterior over h_e |
| `OnlineCorrector` (ridge, prior as feature) | exact conditioning with per-term prior variances v̄_e and the scale β_t |
| RGPE / MTGP (`transfer_bo.py`) | one task covariance shared by all terms, estimated from target data (Corollary 1) |
| Krause–Ong contextual GP | k_z ⊗ k_x = one context kernel shared by all terms (Corollary 1) |

### 1.9 Pseudocode

```
ARC-GP(target t, sources {y_c}, contexts {z_c}, LLM votes q, budget B)

Stage 0  (preprocessing)
  impute missing source cells (additive fit, 10 rounds); standardise sources; drop constant sources
  build Helmert bases Φ_e, projector action P_e(·) by axis means, for all e ∈ E
  B_e ← [Φ_eᵀ ỹ_c]_c ;  W_e ← B_e B_eᵀ                                  for all e
  dictionary {G_b} on sources ∪ {t}; de-duplicate; drop G_b ∈ {G_0, I}
  simplex grids Π_h (step 1/10, π_I ≥ π_min, named element ≥ π_min)

Stage 1  (structure from sources; closed form)
  for e ∈ E, h ∈ H_e, π ∈ Π_h:
      T ← Σ_b π_b G_b[S,S];  L ← chol(T);  Q ← tr(T⁻¹ W_e)
      ℓ[e,h,π] ← −(d_e/2)·2Σ log diag L − (C d_e/2) log Q
      ŝ² ← Q/(C d_e − 2);  w ← T⁻¹ k_π;  v ← ŝ²(1 − k_πᵀ w)
  log p(B_e|h) ← logmeanexp_π ℓ[e,h,·];   p(h|B_e,LLM) ∝ p_θ(h) p(B_e|h)
  ω_π ∝ exp ℓ[e,h,π];  w̄_h, v̄_h ← mixture mean / variance over π
  p_0(h_e) ← (1−ε_1) p(h_e|B_e,LLM) + ε_1·1[priv]
  emit structure diagnostics (posterior per term, with/without LLM)

Stage 2  (target)
  S_set ← pruned product of {h_e : p_0(h_e) ≥ 1e-3}  (cap 4096 by p_0) ∪ {S_⊥};  p_0(S) with ε_0 on S_⊥
  for S ∈ S_set:  m_S ← Σ_e Φ_e B_eᵀ w̄_{h_e};  K_S ← Σ_e v̄_{h_e} P_e
  O ← ∅;  x_1 ← argmax_x Σ_S p_0(S) m_S(x)
  for n = 1 .. B:
      y_n ← experiment(x_n);  O ← O ∪ {(x_n, y_n)}
      for S ∈ S_set, β ∈ β-grid:
          log p(y_O|S,β) ← Gaussian log-density with mean β m_S[O], cov β²(K_S[O,O]+s_t² I)+ν² 11ᵀ
          μ_{S,β}, σ²_{S,β} on the grid ← conditioning
      p(S,β|y_O) ∝ p_0(S) p(β) exp(η log p(y_O|S,β))
      q̂ ← 0.95 · max_x μ_mix(x);   x_{n+1} ← argmax_{x∉O} Σ_{S,β} p(S,β|y_O) Φ((μ̂_t+β μ_{S,β}(x) − q̂)/(β σ_{S,β}(x)))
      (optional) update certificates E[f, route(a) ≻ pool], E[f, mix ≻ priv] with d_n = loss differences, Kelly λ_n
      stop if y_n ≥ 0.95 · max y   (metric; the loop itself runs to B for logging)
```

### 1.10 Complexity

Stage 1: O(Σ_e |H_e| |Π_h| C³) — ≤ 0.2 s on T5 (C = 63), milliseconds on T1–T4. Stage 2 per step:
O(|S_pruned| · 9 · (n³ + N n²)) — typical 10⁸ flops (≈ 50 ms numpy), worst case 5·10⁹ (≈ 2 s) only if pruning
leaves 4096 structures. Full LOCO suite (925 campaign × seed runs, ≤ 20 steps) ≈ 15 min on 8 cores typical; the
campaign-stream protocol (20 orders × Σ_k runs) ≈ 20× that, a few hours. Memory: |E| matrices of N² doubles (≤ 7 ·
308² · 8 B = 5 MB). numpy + scipy only; no autodiff, no GPU.

### 1.11 Hyperparameters and defaults

| Symbol | Meaning | Default | Sweep / note |
|---|---|---|---|
| simplex step | grid over π within a hypothesis | 1/10 | 1/20 as a check (≤ 4× cost) |
| π_min | floor on π_I and on the named element (one grid step) | 0.1 | 0.05 with step 1/20; 0.2 |
| ε_1 | per-term floor on private | 0.01 | {0.001, 0.05} |
| ε_0 | mass on the cold-start structure S_⊥ | 0.05 | {0.01, 0.2}; bound log(1/ε_0) ≈ 3 nats |
| ρ_e | LLM trust | fitted (θ_0, θ_1) LOTO; fallback 0.5 / 0.3 | ρ ∈ {0, .25, .5, .75, 1} ablation |
| η | tempering of the target likelihood | 1 | 0.5 (zero-inflation), 0 (= no target-side structure update) |
| prune / cap | hypotheses kept per term / structures | 10⁻³ / 4096 | 10⁻² / 512 if slow |
| ν² | intercept prior variance (yield units) | 10⁴ | vague; irrelevant above 10² |
| β̄, σ_β | target scale centre / log-sd | mean_c σ_c ; 0.5 | σ_β ∈ {0.25, 1}; 9-point grid at log β̄ ± 1.2 |
| s_t² | target noise (standardised units) | 0.05 | pilot: irrelevant in [0.01, 0.2] |
| dictionary | context kernels | {G_0, G_a (dedup), G_s, G_I} | + text, + substrate identity (ablations) |
| H_e | hypotheses per term | {priv, pool, route(a), sim} | + route(a,b), route(a)+sim (ablation) |
| acquisition | default | marginal NOP | greedy / EI-BMA / TS / joint NOP |
| first pick | n = 0 rule | argmax prior mixture mean | protocol-conform |
| imputation | missing source cells | additive fit, 10 rounds | as the ICM baseline |
| rank-Gaussianisation | per-campaign copula transform | off | on (ablation, zero-inflated tables) |
| certificates | α, bet | 0.1, plug-in Kelly λ ∈ [0, ½] | ONS as alternative |
| budgets / seeds / metric | protocol | `seq_eval.BUDGET`, `SEEDS`, `steps`, `boot` (NB = 4000) | unchanged |

---

## 2. Theory

The four results tell one story: the transfer structure of each ANOVA term is identifiable from completed campaigns
with the levels as replicates (Thm 1), shared coregionalisation cannot be (Cor. 1), a structural prior from a
language model is worth a quantifiable number of completed campaigns and costs a bounded number when wrong (Thm 2),
optimisation then pays regret only for the terms that did not transfer and the mixture is never worse than cold
start by more than a constant (Thm 3), and the structural claim can be certified anytime-validly (Prop. 4).

### Theorem 1 (identifiability and concentration of per-term transfer structure; levels are replicates)

*Setting.* Fix a term e with d = d_e and C sources. The columns of B_e are i.i.d. N_C(0, Σ*),
Σ* = s*² Σ_b π*_b G_b[S,S] with (h*, π*) in the hypothesis class (grid model; see the remark for misspecification)
and π*_I ≥ π_min. (A3, non-confounded design) the matrices {G_b[S,S]} appearing in ∪_h supp(h) are linearly
independent in Sym(C). [Checked on all five tables and all LOCO source sets by the pilot after de-duplication:
full rank, σ_min/σ_max ≈ 0.015–0.03.]

(i) *Identifiability.* The map (h, s², π) ↦ Σ(h, s², π) is injective on the class. Hence h*, s*², π* and, for every
target context z_t, the kriging weights w_e(z_t) = Σ*⁻¹ k(z_t) and residual variance v_e(z_t) are determined by the
sources' law alone — with zero target observations.

(ii) *Concentration.* Let KL_prof(Σ* ‖ T) = ½[C log(tr(T⁻¹Σ*)/C) − log det(T⁻¹Σ*)] (the KL between centred Gaussians
after profiling the scale; ≥ 0 with equality iff T ∝ Σ*) and Δ_e(h) = min_{π ∈ Π_h} KL_prof(Σ* ‖ Σ_b π_b G_b) > 0
for h ≠ h* by (i). For any prior with p(h*) > 0 there are constants c, c', d_0 depending only on C, π_min and the
condition numbers of the dictionary such that for d ≥ d_0
```
P( p(h* | B_e) < ½ )  ≤  Σ_{h ≠ h*} |Π_h| (|H_e| − 1) (p(h)/p(h*)) · exp( −c · d · Δ_e(h) + c' log d ).
```
Evidence accumulates linearly in the number of contrast dimensions d_e = Π_{f∈e}(L_f − 1), not in C; C enters only
through (A3) (which structures are distinguishable at all) and the constants.

(iii) *Free coregionalisation is not identified from the sources.* In any model whose target–source covariances
(B_{t,c})_c are free parameters (ICM, LMC, RGPE-type source weights), they do not enter the sources' likelihood; after
n target observations their posterior is prior-determined on a (C − n)-dimensional affine subspace, and for a prior
exchangeable over grid points the first acquisition is uniform over the grid.

**Corollary 1 (shared coregionalisation is inconsistent when roles differ; generalises Prop. 3).** If Σ*_e and
Σ*_{e'} are not proportional, any estimator constrained to a common task covariance across terms (ICM with one B,
Krause–Ong with one k_z, RGPE's per-source weights) has kriging weights with asymptotically non-vanishing bias for at
least one of e, e' as d_e, d_{e'} → ∞; ARC-GP's weights are consistent for both.

*Proof sketch.* (i) Σ = Σ_b s²π_b G_b is a linear combination of linearly independent matrices, so the coefficients
s²π_b are unique (Anderson 1973, linear covariance structures); Σ_b π_b = 1 recovers s², the support recovers h
(hypotheses are distinct supports because the named element carries π ≥ π_min).
The target row k(z_t) = Σ_b s²π_b G_b[S, t] is a function of the identified coefficients and the observed contexts.
(ii) The Jeffreys-integrated log evidence equals the scale-profiled log likelihood up to O(log d) (Laplace).
Per node, (1/d) Q_π = (1/d) Σ_j b_jᵀ T_π⁻¹ b_j is a mean of d i.i.d. quadratic forms of Gaussian vectors with mean
tr(T_π⁻¹Σ*) and sub-exponential tails (Hanson–Wright); Bernstein gives P(|Q_π/d − tr| > ε tr) ≤ 2 exp(−c d min(ε, ε²)).
On the complement the log-likelihood ratio of (h, π) against (h*, π*) is ≤ −d(Δ_e(h) − O(ε)) + O(log d); the grid is
finite so a union bound over nodes replaces any covering argument; a union over h ≠ h* and Markov on the posterior
odds give the display. (iii) The joint likelihood factorises into the sources' term, which does not contain B_{t,·},
and the target's term, whose mean is linear in B_{t,·} through an n × C matrix. Corollary: the kriging-weight map is
injective in the shape of Σ given (A3), so a common shape cannot equal both Σ*_e and Σ*_{e'}.
*Standard:* Anderson 1973 (identifiability ⇔ linear independence), Hanson–Wright/Bernstein, Laplace. *New:* the
application to a per-term, context-indexed class with the target row as the object identified, the rate in d_e, and
the corollary against shared coregionalisation.

*Remarks.* (a) Misspecification: if π* ∉ Π_{h*} replace Δ_e(h) by Δ_e(h) − min_{π∈Π_{h*}} KL_prof(Σ* ‖ Σ(h*,π));
the posterior concentrates on the KL-closest node. (b) Gaussianity of yields is false (bounded, zero-inflated); (i)
is distribution-free given second moments, (ii) needs sub-Gaussian columns — the copula ablation tests the
sensitivity. (c) What it predicts on the data: T1 ligand d = 10 with a crossed 4 × 3 attribute design is the best
case (probe: +10.5 nats for leaving_group); T1 solvent d = 3 should remain uncertain and BMA, not selection, is right;
T2 additive d = 21 identifies halogen (+23.6 nats) against the LLM's 'ring'; a d = 42 pair term (T2 base × additive)
is predicted to be *better* identified than a d = 2–3 main effect — a non-obvious, testable prediction (pilot:
r = 0.76 kriged vs 0.66 uniform). T4/T5 (37/64 campaigns) allow a check of the rate by subsampling levels and sources.

### Theorem 2 (evidence value of the structural prior, in completed campaigns)

*Setting.* One term; non-private hypotheses H with |H| = M ≥ 2 and true h*. Completed campaigns arrive one at a time
with contexts i.i.d. from a fixed law; prequential log-likelihood ratios ℓ_{h,c} = log p(B_e^{(c)} | h*, B_e^{(<c)})
− log p(B_e^{(c)} | h, B_e^{(<c)}) (closed form from Stage 1 run on the first c campaigns). Prior
p_ρ = ρ q + (1 − ρ) u, q the LLM proposal, u uniform, κ := ρM/(1 − ρ). N_δ(p) := the smallest C such that with
probability ≥ 1 − δ the posterior of h* after C campaigns is ≥ 1 − δ.
(A1, margin) E[ℓ_{h,c} | past] ≥ Δ > 0 for all h ≠ h* and all c. (A2) |ℓ_{h,c} − E[ℓ_{h,c} | past]| ≤ b.

*Statement.* With ε_δ := 2 b² log(M/δ)/Δ²:
(i) N_δ(u) ≤ log((M − 1)/δ)/Δ + ε_δ;
(ii) if q(h*) = 1: N_δ(p_ρ) ≤ N_δ(u) − log(1 + κ)/Δ + ε_δ (campaigns saved);
(iii) if q(h*) = 0 (any wrong q): N_δ(p_ρ) ≤ N_δ(u) + log(1 + κ/(M − 1))/Δ + ε_δ (bounded cost);
(iv) for ρ < 1, p(h* | B_e^{(1:C)}) → 1 a.s. for any q (consistency);
(v) if the proposal is right with probability a and otherwise uniform over wrong hypotheses, E[−log p_ρ(h*)] is
minimised at ρ* = (aM − 1)/(M − 1), and the expected saving is positive iff
a > log(1 + κ/(M−1)) / [log(1 + κ) + log(1 + κ/(M−1))] (= 0.40 for M = 3, 0.35 for M = 4 at ρ = ½).
At ρ = ½: gain log(M + 1) vs cost ≤ log((2M − 1)/(M − 1)) nats — 1.39 vs 0.92 (M = 3), 1.61 vs 0.85 (M = 4).

*Proof sketch.* Posterior odds = prior odds × exp(−Σ_c ℓ_{h,c}); Σ_c(ℓ − E[ℓ | past]) is a bounded-increment
martingale; Azuma–Hoeffding and a union bound over M − 1 alternatives give Σ_c ℓ_{h,c} ≥ CΔ − b√(2C log(M/δ))
simultaneously; a right proposal divides every alternative's prior odds by 1 + κ, a wrong one multiplies one
alternative's by 1 + κ and leaves M − 2 untouched; (iv) by the martingale SLLN; (v) by differentiation.
*Standard:* all tools. *New:* the statement itself — a structural LLM prior priced in completed campaigns, with the
calibration rule that the LOTO fit of ρ estimates. The measured prequential slopes (probe: 0.87 / 0.91 / 0.44
nats per campaign on T1 ligand / base / solvent; 0.21 / 0.17 / 1.57 on T2; ≈ 0 on T3; 0.51 / 0.74 on T4; 1.93 on T5)
are the Δ's; with κ = 4 (ρ = ½, M = 4) the prior is worth ≈ log 5 / Δ ≈ 2–4 campaigns on T1 and never decides T3 —
the falsifiable prediction for the stream protocol (Section 4.3). Theorem 2 bounds identification, not steps to
95 %; the link is empirical.

### Theorem 3 (regret is paid only for non-transferred terms; the mixture never pays more than a constant)

(a) *Fixed structure, GP-UCB.* Condition on the sources and a structure S. The target prior is the GP of §1.4 with
per-term variances v_e = v̄_{h_e}. Run GP-UCB on the grid X with β_n = 2 log(N n² π²/6δ) and noise s_t². With
probability ≥ 1 − δ,
```
R_T ≤ sqrt(C_1 T β_T γ_T),   C_1 = 8/log(1 + s_t⁻²),
γ_T ≤ ½ Σ_e d_e log( 1 + T v_e / (N s_t²) ).
```
Under route(a) with n_a sources sharing the target's attribute, v_e = O(ŝ²_e/n_a) → the term contributes O(d_e T v_e/(N s_t²)) ≈ 0;
under private, v_e = ŝ²_e and the term contributes d_e log(1 + T ŝ²_e/(N s_t²)): the effective dimension interpolates
between 0 (everything transferred) and N − 1 (cold-start additive GP). Simple regret ≤ R_T/T bounds the hitting time
of the 95 % level in the usual way.

(b) *No-negative-transfer of the mixture (assumption-free).* For any sequence of observations, the cumulative log
loss of the structure-averaged predictive satisfies L_T(mix) ≤ L_T(S) − log p_0(S) for every S in the mixture;
in particular L_T(mix) ≤ L_T(S_⊥) + log(1/ε_0) (never worse than cold start by more than log(1/ε_0) nats) and
L_T(mix) ≤ L_T(S with h_e = private) + log(1/ε_1) + Σ_{e'≠e} log(1/p_0(h_{e'})) (wrong transfer of one term costs at
most log(1/ε_1) nats beyond the rest). Growing the hypothesis set at fixed total mass ε (D's closed loop) adds
log(1/(1 − ε)).

(c) *TS over the mixture (remark).* Under the Stage-2 linear model with d_tot = Σ_e d_e features, Thompson sampling
from the mixture prior has Bayesian regret ≤ sqrt(½ d_tot T H_π(x*)) ≤ sqrt(½ d_tot T [H(S) + E H(x* | S)]), with
H(S) ≤ Σ_e log|H_e|; the LLM prior and the source evidence enter only by lowering H(S). If the algorithm uses
π_λ = (1−λ)π_0 + λ π^LLM while S ~ π_0, the regret is at most (1 − λ)⁻¹ times the well-specified bound.

*Proof sketch.* (a) Srinivas et al. 2010, Thm 1 (Bayesian, finite set) on the conditional GP; for γ_T write
K_A = Φ_A V Φ_Aᵀ with V = ⊕_e v_e I_{d_e}; log det(I + s⁻² K_A) = log det(I + s⁻² V^{1/2} Φ_AᵀΦ_A V^{1/2}) ≤ Σ_j
log(1 + s⁻² v_{e(j)} M_jj) (Hadamard) with Σ_{j∈e} M_jj = Σ_{x∈A} (P_e)_{xx} = T d_e/N (Lemma 1), then Jensen.
(b) Bayesian mixture = exponential weights with log loss: the mixture's predictive probability of each observation is
at least the current weight of S times S's predictive; telescoping. (c) Russo & Van Roy 2016, Props. 1 and 5
(information ratio ≤ d/2 for any prior in a linear bandit), chain rule for entropy, change of measure
π_0 ≤ π_λ/(1 − λ). *Standard:* all machinery; (a)'s per-term decomposition of γ_T and (b)'s reading as a
no-negative-transfer guarantee for transfer BO are the new statements. The bounds are numerically loose at T = 20
(≈ 35 for d_tot = 20, N = 308); their content is structural, and the paper says so.

### Proposition 4 (anytime-valid certificate of "routing beats pooling"; C's Theorem (a))

For factor f and hypotheses h ≻ g (route(a) vs pool; mix vs private), let ŷ_{h,n}, ŷ_{g,n} be the F_{n−1}-measurable
predictive means at x_n (clipped to [0, 1] on the relative scale) of the mixture with h_f fixed to h, resp. g, and
d_n = (ŷ_{g,n} − y_n)² − (ŷ_{h,n} − y_n)² ∈ [−1, 1]. With predictable λ_n ∈ [0, ½], E_n = Π_{i≤n}(1 + λ_i d_i) is a
nonnegative supermartingale under H_0: E[d_n | F_{n−1}] ≤ 0, so P_{H_0}(∃ n ≤ B: E_n ≥ 1/α) ≤ α under any adaptive
design (Ville). The prior-weighted average over h is an e-process for "no routing beats pooling" with no multiplicity
correction. *Standard* (Shafer 2021; Waudby-Smith & Ramdas 2024); used only for reporting (Section 4.7).

---

## 3. Novelty

Web check (2026-12-02; standard searches on the per-component coregionalisation, LLM-prior BO, e-processes in BO,
and chemistry transfer-BO lines): no published method found with per-ANOVA-term, context-indexed task covariances
whose support is a latent variable identified from completed tasks. Closest hits and exact differences:

| Work | What it does | Exact difference from ARC-GP |
|---|---|---|
| ICM / LMC — Bonilla, Chai & Williams 2008; Álvarez, Rosasco & Lawrence 2012; Swersky, Snoek & Adams 2013 (MTBO) | one free coregionalisation B (ICM) or free B_q per latent process (LMC), learned from all observations | ARC's latent processes are the fixed, orthogonal ANOVA terms and each B_e is a *context-indexed* combination with latent support; the target row is known before target data (Thm 1(iii) says the free-B family cannot have this); ≤ K+3 hypotheses per term instead of O(C) free parameters, so all 63 T5 sources are used (the ICM baseline had to cap at 5) |
| Bonilla, Agakov & Williams 2007 (task-specific features) | task-descriptor kernel k(t, t') shared by the whole input | one descriptor kernel for all inputs = ARC with h_e tied across terms (the "context-ICM" ablation; Cor. 1 shows it is biased when roles differ); no latent support, no evidence over supports |
| RGPE — Feurer, Letham, Hutter & Bakshy 2018/2022; TAF — Wistuba et al. 2018 | one weight per *source* from the target's ranking loss; uniform below 3 points | ARC weights *structures*, not sources; weights are informative at n = 0 from the sources' evidence; sharing is per term (a source can be right for the ligand and wrong for the base — on T1 no source shares both attributes with any target, which is why RGPE measures 9.78 vs 2.92 for routing) |
| FSBO — Wistuba & Grabocka 2021; ABLR — Perrone et al. 2018; HyperBO — Wang et al. 2024 | meta-learned deep features / shared GP prior from many iid tasks, no context | 9–63 tasks, discrete known input structure, context attributes; ARC's hypothesis class is K+3 per term; HyperBO ≈ ARC's pool-only model; FSBO-lite is run as a baseline, not expected to compete |
| Krause & Ong 2011 (CGP-UCB) | k_z ⊗ k_x (or ⊕), one context kernel, regret via joint information gain | Σ_e k_z^(e) ⊗ P_e — one context kernel *per term*, learned from complete sources; Thm 3(a) decomposes γ_T per term and transferred terms drop out; must be a baseline (Section 4.2) |
| COMBO — Oh et al. 2019; CoCaBO — Ru et al. 2020 | single-task categorical BO (diffusion / Hamming kernels) | single task; Lemma 1 shows their kernels are one-eigenvalue-per-term members of ARC's family |
| Additive GPs — Duvenaud et al. 2011; Add-GP-UCB — Kandasamy et al. 2015; ANOVA/OAK kernels — Durrande et al. 2013, Lu et al. 2022 | additive / orthogonal components within one task | ARC's novelty is multi-task: each orthogonal component gets its own coregionalisation; on a categorical full factorial the orthogonal projectors are exact and free; Kandasamy's additive regret machinery is adapted in Thm 3(a) |
| Gardner et al. 2017 (additive structure discovery in BO); Duvenaud et al. 2013 | posterior over *input* additive structures of one task, sampled by MCMC, acquisition averaged over structures | same inference pattern (we cite it as such); ARC's input decomposition is known and the latent structure is on the *task/context* side, identified from completed tasks before any target data and tilted by an LLM prior, with exact enumeration |
| Yoon et al. 2022 (doubly mixed-effects GP, AISTATS) | direct/Kronecker-sum kernels splitting effects into shared / task-specific / sample-specific | no ANOVA terms, no task descriptors, no latent support, regression not BO; the closest "mixed effects" ancestor |
| Melkumyan & Ramos 2011 (multi-kernel GPs) | different covariance function per *task* | per task, not per ANOVA term; no context indexing |
| LLM-prior BO — LLAMBO (Liu et al. 2024), πBO (Hvarfner et al. 2022), LLINBO (Chang et al. 2025), BOLT (Zeng et al. 2025), TagBO (2025/26), LGBO (ICLR 2026); chemistry: Felton et al. 2023 MTBO, CURRYBO 2025, LLM-preference transfer (Digital Discovery 2026) | the LLM supplies beliefs about *where the optimum is*, candidate rankings, warm starts, or acts as surrogate; harm bounded by decay / rejection / constraints | ARC uses the LLM only for the *relatedness structure between tasks per term*, consistent with the measured fact that its value predictions are poor; the prior is priced in campaigns (Thm 2) and calibrated by empirical Bayes; the data can and do override it (T2 additive: 'ring' → halogen at +23.6 nats). HapBO (cited in D) could not be confirmed; drop the citation unless found |
| LLM-proposed programs scored by evidence — Automatic Statistician (Duvenaud 2013), Li et al. ICML 2024, Large Language Bayes (Domke 2025), BMD (2026) | open-ended model search for one system, scored by SMC/BIC | finite class of partitions over tasks in a multi-task model; exact factorised evidence; objective is optimising a new task |
| Invariant causal prediction — Peters, Bühlmann & Meinshausen 2016; Pfister et al. 2019 | search predictor sets whose conditional is invariant across *known* environments | ARC's h_e is the *environment variable within which term e is invariant*, chosen per term from completed tasks and used predictively; the ∅ ⊃ route(a) ⊃ private lattice is ICP's acceptance structure transported to pooling |
| Variance-component selection — Chen & Dunson 2003; linear covariance structures — Anderson 1973 | which random effects are non-zero; MLE theory for Σ = Σ θ_b G_b | the classical statistics ARC rests on (cited in Thm 1); ARC adds the context-indexed design, the per-term class and the transfer use |
| Testing by betting — Shafer 2021; Waudby-Smith & Ramdas 2024; GP-Hedge (Hoffman et al. 2011) | e-processes for bounded means; Hedge over acquisitions | used as-is for Prop. 4; to our knowledge no transfer-BO method reports an anytime-valid certificate of transfer benefit |

**Already published, and how we adjust.** (1) Lemma 1 (ANOVA diagonalisation of level-exchangeable kernels) is
classical: stated as a lemma with citations, not claimed. (2) BMA over structures inside BO is Gardner 2017's
pattern: cited as the inference pattern; our structure is on the task side. (3) Linear-covariance identifiability and
MLE consistency are Anderson 1973: cited; our contribution is the per-term class, the target-row object and the rate
in d_e. (4) LLM-proposes / likelihood-decides is the Automatic-Statistician line: cited; our object (task partitions
per term) and pricing (Thm 2) are new. (5) The e-process certificate is standard: Prop. 4 is marked standard and kept
out of the headline. The claimed contributions are therefore: the ARC model (latent per-term transfer support with a
context-determined target row), Theorem 1 + Corollary 1, Theorem 2 as a statement about structural LLM priors, the
campaign-stream protocol, and the empirical answer to the role-vs-similarity question on five tables.

---

## 4. Evaluation protocol

All runs use `scripts/mech_role/seq_eval.py`'s protocol (leave-one-campaign-out, `BUDGET`, `SEEDS`, `steps`,
campaign bootstrap `boot` with NB = 4000, Holm correction over the paired comparisons as in the current paper) and
write JSON in the `seq/<TABLE>.json` schema so `transfer_bo.py`'s pairing code is reused unchanged. Lower is better;
every claim is a paired delta with a 95 % campaign-bootstrap CI; non-significant results are marked as such.

### 4.1 Main table: leave-one-campaign-out on T1–T5

Arms: **ARC-GP** (full: all terms, NOP, LLM prior from each of the three backbones and from their pooled votes),
**ARC-GP (no LLM)** (ρ = 0), **ARC-GP (chemist roles)** (q = textbook roles, ρ fitted), and the baselines of 4.2.
Report: mean steps [CI] per table; paired deltas vs each baseline; share of campaigns faster / slower / tied; mean
relative yield of the first pick (the zero-shot quality, as in `transfer_bo.md`); per-table floor (mean number of
cells ≥ 0.95: ≈ 1.3 / 1.5 / 2 / 1.6 / 1.7) to show where the metric saturates.

Expected (from the pilots, to be replaced by measurements): T1 2.9–3.3 (RGPE 9.78, ICM 10.08, best heuristic
chem_role 2.92), T2 4.0–4.8 (RGPE 5.89, ICM 6.47, best heuristic dft 4.47 / chem_role = tanimoto 4.93),
T3 8.0–9.5 (RGPE 9.01, ICM 10.90, tanimoto 8.10), T4 2.3–2.6 (floor), T5 2.9–3.1 (floor).

### 4.2 Baselines

| Baseline | Status | Spec |
|---|---|---|
| RGPE | measured (`transfer_bo.json`) | as is |
| ICM / MTGP | measured | as is (rank-1 ICM, 5 most correlated sources) |
| Contextual GP (Krause & Ong) | **to implement (day 8)** | k = k_z ⊗ k_x on all (source ∪ target) observations; k_z = θ_0 + Σ_a θ_a G_a + θ_s G_s (θ ≥ 0, type-II ML), k_x = exponentiated Hamming (as the baselines); sources subsampled to ≤ 2000 cells if needed (T5: 63 × 24 fine; T1: 11 × 308 = 3388 → use Nyström or the 12 most central sources — state it); log-EI; first two picks from its own prior as the protocol requires. This is the strongest *fair* member of the shared-task-kernel family and the direct test of Corollary 1 |
| FSBO-style | **to implement (day 8), light** | deep-kernel GP: 2-layer MLP (32 units) on one-hot(x) ⊕ one-hot(attributes) ⊕ fingerprint bits, trained on the sources by multi-task marginal likelihood (CPU, Adam, 500 steps), then a GP in the learned feature space on the target's observations with 20 fine-tuning steps per acquisition; log-EI. Cite Wistuba & Grabocka 2021; state the deviation (no large task corpus) |
| Heuristic arms | measured (`seq/*.json`) | uniform, flat, data, chem_role, llm_role:{glm-4.7, gpt-6-luna, gpt-6.2-sol}, tanimoto, text, dft, hte3_rule, cold, random — all with the recorded transfer-form gate |
| Oracle (structure) | **new** | ARC-GP with each h_e fixed to the hypothesis of highest evidence when the *target's own table* is added to the sources (structure leaks, values do not): the ceiling of structure learning |
| Oracle (role) | measured | chem_role (textbook roles; post hoc on T1–T3, pre-registered on T4/T5) |

### 4.3 Campaign-stream protocol (the value of the LLM prior)

For each table and each of 20 random campaign orders: after k completed campaigns the (k+1)-th is the target,
k ∈ {2, 3, 4, 6, 8, 12, …, C − 1}; arms ARC-GP (no LLM), ARC-GP + LLM (each backbone), ARC-GP + chemist roles,
ARC-GP + *deliberately wrong* roles (roles permuted across factors), RGPE, uniform. Report steps to 95 % vs k
(mean over orders and targets, bootstrap over orders) and the posterior mass on the full-data-identified structure
vs k. Predictions from Theorem 2 and the probe: on T1 at k = 2–4, no-LLM ARC ≈ uniform (8–10 steps) while
ARC + LLM ≈ 4–6; curves merge by k ≈ log(1 + κ)/Δ ≈ 4–8; on T2 the wrong additive role is overturned by k ≈ 3 and
costs < 1 campaign; on T3 nothing is identified at any k and all ARC curves sit at the pool level. The LLM prior is
fixed before any data (the role files predate this analysis; T4/T5 roles are pre-registered). No baseline can enter
this protocol with the structural prior, which is the point.

### 4.4 Ablations (LOCO, all five tables unless marked)

(a) **shared structure across terms** (h_e ≡ h, "context-ICM") — the cleanest demonstration of Corollary 1; should
collapse towards ≈ 8–10 on T1; (b) **MAP** over π instead of the simplex integral (B's pilot regime); (c)
**vertices only** (hard routing / pure similarity: π_0 = π_I = 0) — isolates "soft, learned"; (d) **no private**
(ε_0 = ε_1 = 0) and **no floors after a planted outlier target** (synthetic); (e) **LLM prior**: ρ ∈ {0, .25, .5,
.75, 1}, each backbone, pooled, chemist, deliberately wrong; (f) **terms**: main only / + pairs / + remainder; (g)
**acquisition**: NOP / greedy / EI-BMA / TS / joint NOP; (h) **η ∈ {0, 0.5, 1}** (η = 0 = structure from sources only,
the current gate's regime); (i) **evidence vs LOO-source predictive score** as the hypothesis score (Bachoc 2013); (j)
**dictionary**: − G_s, + text, + substrate identity, + two-attribute supports; (k) **copula** (rank-Gaussianised
sources; T3/T4 zero-inflation); (l) **interaction-order shrinkage prior** s_e² ∝ γ^{|e|}, γ ∈ {0.5, 1}; (m) **scale**:
fixed β̄ vs integrated β; (n) pruning cap 512 vs 4096 (should be identical to within tie-breaks).

### 4.5 Synthetic planted-structure study (checks the theorems)

Generator: m = 3 factors with levels (L_1, L_2, L_3) ∈ {(4,3,2), (8,4,3), (11,7,4), (22,4,3)}; K = 3 attributes with
2–4 values, campaign contexts drawn uniformly (crossed) or confounded (attribute 1 a function of attribute 2);
C ∈ {4, 6, 8, 12, 16, 32}; planted h*_e per term (e.g. ligand → route(a_1), base → route(a_2), solvent → pool, pairs
private, remainder private) with π* on or off the grid; s*_e by a realistic energy profile (main 0.3–0.4, pairs
0.1–0.2, remainder 0.1); Gaussian or zero-inflated-Beta observations; an LLM proposal with accuracy a ∈ {0.25, 0.5,
0.75, 1} over M = 4 hypotheses. Checks: (T1-ii) P(wrong structure) vs d_e on a log scale — linear decay in d_e,
slope ∝ Δ_e(h); constant in C once (A3) holds; (Cor. 1) shared-structure ablation shows ≥ 3 steps loss on planted
two-role tables, ARC none; (T2) campaigns to posterior ≥ 0.9 vs ρ and a: saving within ±30 % of log(1 + κ)/Δ for
a = 1, cost ≤ log(1 + κ/(M−1))/Δ for a = 0; the LOTO-fitted ρ tracks ρ* = (aM−1)/(M−1); (T3a) cumulative regret of
UCB vs Σ_{e private} d_e; (T3b) planted outlier target (its terms independent of the sources): mixture log loss ≤
cold start + log(1/ε_0) at every n; steps ≤ cold start + 1; (P4) certificate false-positive rate ≤ α under the
adaptive design when h* = pool. One script (`arc_synth.py`), one figure with four panels, one appendix table.

### 4.6 The static RxnOptBench setting

**Decision: not part of the algorithmic evaluation.** The static questions have no completed campaigns, so the
latent transfer structure — the contribution — does not act. The existing static results (model-free design-centre
rule 0.604 / 0.387; + LLM prior as tie-breaker +2.5 to +5.9 points; solution memories about 10 points below) stay as
the *application-framework* section: the harness stores measurements (Prop. 1: self-verified memories carry no
information about outcomes) and the same ANOVA view motivates the design-centre rule (Prop. 4 of the old paper is
the max-overlap limit). Optional appendix row, only if days 13–14 are free: ARC-static = the zero-source model
(Σ_e s_e² P_e prior with per-term energy shares meta-learned from the five tables: main ≫ pair ≫ remainder) applied
to the 2–5 measured rows, candidates ranked by posterior mean, LLM prior as tie-breaker; expected +0–2 points over the
rule; no claim rests on it.

### 4.7 Figures and diagnostics that carry the paper

1. *Structure recovery (the scientific question).* Per (table, factor): posterior over {route(a) for each a, pool,
   sim, private} from the sources, next to the chemist's and the three LLMs' annotations and the permutation-test
   gaps of `summary.md` §1. Per pair / remainder: posterior over {private, pool, sim, route(a)} — the per-term
   transfer-form decision.
2. *Levels are replicates.* Posterior error vs d_e: synthetic + sub-sampling levels of the T1 ligand and T2 additive;
   concentration vs number of sources on T4/T5 (subsample 5 / 10 / 20 / all).
3. *Main table* with paired CIs and the context-ICM ablation row.
4. *Campaign stream:* steps vs k and posterior-on-structure vs k, with the Theorem-2 crossover marked.
5. *Calibration:* predicted v̄_e vs realised LOCO residual energy per term (T3 is where this matters).
6. *Certificates:* per factor, fraction of targets with "route ≻ pool" and "mix ≻ private" certified at α = 0.1,
   next to the end-of-budget posterior on the role member.
7. *Heuristics as corner cases:* the derived routing weights w̄ against the declared ones (uniform / role / tanimoto).

### 4.8 Go / no-go checkpoints

| When | Check | Go | No-go action |
|---|---|---|---|
| G1, day 2 | structure recovery reproduces the probe | posterior ≥ 0.9 on leaving_group (T1 ligand), boron_species (T1 base), halogen (T2 additive), aryl_bromide (T5); T3 mains: max non-private posterior ≤ 0.6; T4 base ∈ {degree, cyclic}; ≥ 5 of 6 | evidence or basis bug; fix before anything else |
| G2, day 4 | LOCO, main effects only, no LLM, pairs/remainder private, 5 seeds | T1 ≤ 3.5 (pilot 3.25), T2 ≤ 4.8 (pilot 4.00), T5 ≤ 3.1 | first failure: recalibrate (β prior, π_min, standardisation); second failure: stop and reconsider the project direction |
| G3, day 6 | full model with pairs + remainder; acquisition choice | T1 and T2 ≤ main-only + 0.3 (the pilot's over-transfer failure must not recur); T3 ≤ 9.5 (pilot 8.9); T4 ≤ 2.7; NOP ≥ greedy − 0.3 on T1 + T2 | over-transfer: switch the hypothesis score to the LOO-source predictive score (fallback 1), then add the order prior (fallback 2); acquisition: greedy becomes default |
| G4, day 8 | baselines | contextual GP and FSBO-lite run on all tables; ARC vs RGPE on T1: CI excludes 0 (expected ≈ −6.5); ARC vs contextual GP on T1 ≤ −2 | if the contextual GP reaches ≤ 4 on T1 the "shared kernel is biased" story needs the context-ICM ablation to carry it; re-examine |
| G5, day 10 | stream + LLM | T1, k = 3: ARC+LLM − ARC ≤ −1.5 steps, CI over 20 orders excludes 0; T2, all k: ARC+LLM − ARC ≤ +0.5 (bounded cost of the wrong 'ring'); curves merge by k ≤ 8 on T1 | if no gain at any k: the paper's LLM claim becomes "no harm, no help" and Theorem 2 is illustrated on synthetic data only |
| G6, day 12 | synthetic | d_e-rate, Cor. 1 gap ≥ 3 steps, Thm 2 saving within ±30 %, certificate FPR ≤ α | fix or scope the theorem text |
| Final | paper claims | ARC ≤ best heuristic + 0.3 on each of T1–T5; beats RGPE and ICM with CIs excluding 0 on T1; mean gain ≥ 1.0 on T2 (CI may include 0, say so); T3 within +1.0 of tanimoto; stream gain on T1 | if ARC loses to the best heuristic on ≥ 2 tables the headline is robustness + identification + stream + theory, and the abstract is rewritten accordingly |

### 4.9 Honest risk ledger: what makes it fail on T2 and T3

*T2 (BH, 15 × 264; levels 4/3/22).* Transfer is mostly universal (agreement r 0.64–0.74) and weak per attribute
(Δ ≈ 0.2 nats/campaign for ligand/base; the probe puts 0.82–0.93 on halogen for ligand/base, 1.00 for additive).
Risks: (i) the LLM's 'ring' for additive is wrong — Theorem 2(iii) bounds the cost and +23.6 nats of evidence
override it in LOCO, but in the stream at k ≤ 3 it costs up to one campaign; (ii) d = 2–3 for ligand/base leaves
their hypotheses diffuse — BMA keeps every source with reduced weight (the `data` arm's 7.27 came from hard-selecting
an attribute from noise; soft weights fix that; pilot B = 4.00); (iii) the optimum depends on base × additive
(22 % share): the d = 42 pair is predicted to transfer (r 0.76) — a gain if real, a wrong prior mean in the cells
that matter if not; the private option and NOP's variance term must rescue it; (iv) the target scale β is poorly
estimated below n = 4 — hence the log-normal prior; (v) within-target learning dominates (uniform 7.0 vs best 4.5),
so the acquisition choice matters most here; report NOP, greedy and EI.
*T3 (AMIDE, 10 × 96; interaction share 0.28–0.39).* Nothing transfers by any listed attribute (all |log BF| < 1.5;
interaction-only r 0.04–0.25; whole-condition r 0.17); the honest model answer is "pairs and remainder private" plus
weak pool/sim on the remainder, i.e. a cold-start-like additive-plus-interaction GP with a Tanimoto-weighted
whole-condition mean. Expected: 8.0–9.5, a tie with tanimoto-full (8.1, itself not significantly better than uniform
9.4), with a CI half-width ≈ 5 on 10 campaigns: no significant claim is possible either way. The paper says so and uses
T3 for calibration (Figure 5) and the no-harm statement. If the structure posterior on T3 is *not* diffuse, that is a
calibration bug, not a discovery.
*General.* Gaussianity is false for yields (copula ablation); the dictionary is ill-conditioned (report the posterior
over coarse hypotheses, never over individual kernels); T1's leaving_group ≡ electrophile identity confound bounds
what "role" can mean on T1 (state it; T5's 8 × 8 crossed design is the clean case); five tables support ≤ 2
meta-learned scalars (call it empirical Bayes, not meta-learning); identification ≠ gain (T4/T5 identify decisively
and sit at the floor).

---

## 5. Implementation plan (one engineer, 14 days, CPU, numpy/scipy only)

Reuse: `scripts/mech_role/tables.py` (`load`, `ATTRS`, `CHEM_ROLES`, `TCampaign.rel`, `levels`), `seq_eval.py`
(`BUDGET`, `SEEDS`, `steps`, `boot`, LOCO job layout, JSON schema), `kernel.py` (`tanimoto_matrices`, `text_matrix`,
`llm_routes`; add a `llm_votes()` returning the per-sample vote shares from `llm_roles/*.json`), `transfer_bo.py`
(`build_grid`, `hamming`, `HammingGP`, `log_ei`, `pick`, `standardise`, pairing and markdown writers), and the
pilot scripts (`pilot_fwc.py`: `grid_tensor`, `anova_project`, `components`, `dictionary`, `krige`; `bf_probe.py`:
`logml` — port, do not rewrite). New: `chemharness/arc.py` (≈ 600 lines: `AnovaBasis`, `Dictionary`,
`SourceEvidence`, `StructurePrior` (LLM votes, θ fit), `TargetModel`, `Acquisition`, `Certificates`),
`scripts/mech_role/arc_eval.py` (LOCO + stream drivers, same JSON schema), `arc_synth.py`, and the two new baselines
in `transfer_bo.py` (`run_cgp`, `run_fsbo`). Run with `.venv/bin/python -I`.

- **Day 1.** `AnovaBasis` (Helmert Kronecker; axis-mean projections; unit tests: Parseval Σ_e‖P_e y‖² = ‖y − ȳ‖²,
  P_e P_{e'} = 0, (P_e)_{xx} = d_e/N, Lemma-1 check on the Hamming kernel); imputation; standardisation;
  `Dictionary` with de-duplication and the (A3) rank report per table.
- **Day 2.** `SourceEvidence`: simplex grids, ℓ(e,h,π), node posteriors, mixture BLUPs, private hypothesis;
  reproduce `bf_probe.py`'s log Bayes factors and the pilot's LOO kriging r. **G1.**
- **Day 3.** `TargetModel`: m_S, K_S, β-grid likelihood, conditioning, pruned product set, S_⊥; NOP, greedy, EI-BMA,
  TS; a `StructureOracle` adapter (`weights` = posterior-mean BLUP weights) so ARC also runs as a drop-in structure in
  `seq_eval.build_arms` for a sanity check against the recorded arms.
- **Day 4.** `arc_eval.py` LOCO, main-only configuration, all five tables, protocol seeds; paired deltas vs recorded
  arms and `transfer_bo.json`. **G2.**
- **Day 5.** Pairs and remainder with the full hypothesis set; the per-term transfer-form posterior vs the gate
  forms in `summary.md` §4–5; T3 whole-condition behaviour.
- **Day 6.** Acquisition comparison (NOP / greedy / EI / TS) on T1–T5; **G3** and the pre-registered switches
  (LOO-score fallback is a 30-line alternative scorer: closed-form GP LOO residuals from T_π⁻¹).
- **Day 7.** `StructurePrior`: votes from the 15 role files, unanimity, θ fitted LOTO; ARC + LLM (3 backbones,
  pooled), + chemist, + wrong roles; LOCO.
- **Day 8.** Baselines: contextual GP and FSBO-lite in `transfer_bo.py`; align outputs for pairing. **G4.**
- **Day 9.** Campaign-stream driver (20 orders, k grid), run all tables on 8 cores overnight.
- **Day 10.** Stream analysis: steps vs k, posterior vs k, measured Δ per term vs predicted crossover. **G5.**
- **Day 11.** Ablations (a)–(n) as a job list; calibration figure (v̄_e vs realised).
- **Day 12.** `arc_synth.py` for the four theorem checks; `Certificates` (Prop. 4) and the certificate table. **G6.**
- **Day 13.** Figures 1–7; appendix tables (baseline deviations, hyperparameter sweeps, A3 rank report, the T1
  confound statement); theorem write-up with proofs in the appendix.
- **Day 14.** Buffer; optional ARC-static appendix row; repro script and seeds.

---

## 6. Paper

**Title.** *Which Past Campaign Informs Which Factor? Routed Coregionalisation with Language-Model Structural Priors
for Few-Shot Transfer Optimisation*
(alternative: *Levels Are Replicates: Identifying Factor-Level Transfer Structure for Transfer Bayesian Optimisation
over Factorial Designs*).

**Abstract (draft, five sentences).** When a new experimental campaign optimises a categorical factorial design with
about twenty evaluations and completed campaigns on related materials exist, the useful question is not which past
campaign resembles the new one but which past campaign is informative *for which factor*: whether a condition
factor's effect transfers along a mechanistic role attribute of the material or along overall similarity. We
propose ARC-GP, a multi-task Gaussian process in which every ANOVA term of the design has its own context-indexed task
covariance whose support — universal, routed by a named attribute, similarity-weighted, or private — is a latent
variable identified from the completed campaigns alone, tilted by a language model's structural hypotheses, and
averaged over in a hitting-time acquisition, with a no-transfer structure that bounds the harm of any wrong transfer.
We prove that the per-term structure is identifiable with the number of factor levels acting as replicates, that
any shared coregionalisation (ICM, RGPE, contextual GP) is inconsistent when roles differ across factors, that a
structural prior is worth log(1+κ)/Δ completed campaigns when right and costs at most log(1+κ/(M−1))/Δ when wrong,
and that regret is paid only by the terms that did not transfer. On five high-throughput reaction tables (10–64
campaigns, 20–308 conditions) ARC-GP matches the best hand-designed routing on every table without being told
which to use and needs [≈ 6] fewer experiments than RGPE and multi-task GPs on the table where roles differ across
factors, while a campaign-stream protocol shows that the language model's prior saves [≈ 2] completed campaigns when
fewer than five exist and costs less than one when wrong. The structure posterior answers the scientific question per
factor: role attributes govern transfer for the main factors of textbook cross-couplings, universal or
similarity-weighted transfer elsewhere, and interactions are mostly campaign-specific — the hypothesis "transfer by
role" is supported where the evidence says so and rejected where it does not, with anytime-valid certificates.

**Section outline (8 pages + appendix).**
1. Introduction — the factor-specific transfer question; why one task kernel cannot answer it (Prop. 3 → Cor. 1);
   contributions (model, Thm 1–3, protocol, answer).
2. Setting and related work — campaigns, contexts, terms, metric; ICM/LMC, RGPE, contextual GP, meta-BO, additive
   GPs, structure discovery, LLM-prior BO, ICP (Section 3's table in prose).
3. ARC-GP — Lemma 1; dictionary; latent per-term support; priors and the LLM trust; heuristics as corner cases.
4. Inference and acquisition — Stage 1 closed-form evidence; zero-shot target prior; online structure update; NOP;
   the private structure.
5. Theory — Thm 1 + Cor. 1 (identifiability, levels are replicates, shared coregionalisation fails); Thm 2 (value of
   the structural prior); Thm 3 (regret per non-transferred term; no-negative-transfer); proofs in Appendix B.
6. Experiments — 6.1 protocol and baselines; 6.2 main table; 6.3 structure recovery: the role-vs-similarity answer
   per factor (Figure 1) and the per-term transfer-form decisions; 6.4 campaign stream and the LLM prior (Figure 4);
   6.5 ablations (context-ICM, MAP, vertices, no private, acquisition, η); 6.6 synthetic checks of the theorems;
   6.7 calibration and certificates.
7. The application framework — the harness as the place ARC-GP runs: measurements stored, not self-verified
   solutions (Prop. 1); the static benchmark results as framework evidence; limitations of the published tables
   (the T1 confound; unreplicated factorials).
8. Limitations and conclusion — Gaussianity, five tables, identification ≠ gain at the floor, T3.
Appendix: A baselines and deviations (RGPE, ICM, contextual GP, FSBO-lite); B proofs; C hyperparameters and sweeps;
D the (A3) rank report and T1 confound; E certificates; F static benchmark; G compute and reproducibility.

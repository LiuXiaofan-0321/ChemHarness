# Which Past Campaign Should Inform Which Factor? Attribute-Routed Coregionalisation for Few-Shot Transfer Optimisation

*Draft v5 — 2026-12-02. Code: `chemharness/arcgp.py`; results: `runs/results/arcgp/`, `runs/results/mech_role/`.*

## Abstract

When a new experimental campaign must be optimised in a few evaluations and completed campaigns on related substrates exist, the useful question is which past campaign should inform which factor; for reaction conditions, whether a factor's effect transfers along a substrate attribute tied to its mechanistic role or along overall similarity. We propose ARC-GP, a multi-task Gaussian process that gives every ANOVA term of a factorial design its own task covariance over a lattice of additive supports of context kernels, weights these structures before any target data by a generalised-Bayes posterior on the decision loss of held-out completed campaigns, and lets a language model tilt, but never fix, the structure prior. We prove that per-term structure is identifiable from completed campaigns with factor levels acting as replicates, that coregionalisation shared across terms is biased when factors transfer along different attributes, and that a structural prior is worth a bounded number of campaigns whether right or wrong; our earlier agent's routing and gating heuristics are exact corners of the model. On five public reaction tables (development, post hoc) ARC-GP needs 7.1 fewer experiments than RGPE where factors transfer along different attributes; on two untouched tables run once under a frozen protocol it passes its pre-specified rule (−1.39 [−2.34, −0.52] experiments versus RGPE, Holm p = 0.015), although there its decision-focused weights add nothing over evidence weights. The recovered structure answers the scientific question in part: transfer follows additive combinations of substrate attributes, which similarity approximates per factor and a single textbook role only partly captures.

## 1. Introduction

**The problem.** Many experimental optimisation problems are small, categorical and repeated. A chemist optimising a new coupling (ligand × base × solvent, 20–300 combinations) has a few plates and often completed screens of the same grid on other substrates [@perera2018platform; @ahneman2018predicting; @wang2024bandit]. Transfer Bayesian optimisation [@swersky2013multitask; @feurer2018rgpe; @taylor2023mtbo] asks how related each source is to the target. A chemist asks something else: a ligand screen is reused because the ligand acts on oxidative addition, which depends on the leaving group, so it is reused for substrates with the same leaving group, whereas a base screen may follow the boron reagent. The informative source depends on the factor:

> *Which past campaign should inform which factor — and does condition knowledge transfer along mechanistic roles or along overall similarity?*

**Shared similarity fails, and hand-routing is not enough.** Methods that summarise relatedness by one task covariance or one weight per source (ICM [@bonilla2007multitask; @alvarez2012kernels], contextual GPs [@bonilla2007kernel; @krause2011contextual], RGPE) use the same source weights for every factor; when factors transfer along different attributes no weight vector is right for all, and more sources do not help (Corollary 1). On a Suzuki–Miyaura table whose 12 campaigns cross four electrophiles with three boron reagents [@perera2018platform; @shields2021edbo], RGPE and an ICM need 9.8 and 10.1 experiments to reach 95% of the best yield, while routing the ligand by leaving group and the base by boron reagent needs 2.9. But routing needs the right role, and roles are often wrong: in our earlier test, textbook roles (written by an LLM assistant) and roles proposed by three LLMs beat similarity only on that table and failed on amide coupling and on two internally pre-registered tables (Appendix G). The routing must be learned; a role hypothesis can at most be a prior.

**Approach.** ARC-GP makes "which source informs which factor" a latent structure. It splits the response surface of a categorical full factorial into orthogonal ANOVA terms and gives each term its own task covariance, a non-negative combination of context kernels whose support (pool, route by one or several attributes, similarity, or private) is latent. Because sources are fully measured, the $d_e$ contrast dimensions of a term are i.i.d. replicates of its task covariance, so the structure is identified before the first target experiment. Our first version, which chose structures by marginal likelihood, failed its pre-specified checkpoints (Appendix E) in two ways that the method now addresses: the evidence concentrated on the closest wrong member of a too-small class (hence an additive support lattice), and it transferred interaction terms that fit the bulk of the response surface but hurt its near-optimal region (hence structure weights that score the decision itself).

**Contributions.**
1. *Model* (§4): per-ANOVA-term task covariances over a lattice of additive context supports, with closed-form source evidence.
2. *Identifiability* (§5.1): per-term structure is identified at a rate exponential in $d_e$; shared coregionalisation is biased when factors transfer along different attributes.
3. *Decision-focused structure weights* (§4.4, §5.3): a generalised-Bayes posterior on the leave-one-source-out decision loss; the earlier agent's gates are its $\eta \to \infty$ limit.
4. *A priced LLM structural prior* (§4.6, §5.2): worth $\log(1+\kappa)/\Delta$ campaigns when right, costing about $\log(1+\kappa/(M-1))/\Delta$ when wrong.
5. *Heuristics as exact corners* (§4.7): all heuristic arms reproduce their recorded results on 2,588 development and 522 holdout campaign runs as presets of one code path.
6. *Results* (§6): 7.12 [4.05, 10.58] fewer experiments than RGPE on Suzuki (development, post hoc); a pass of the pre-specified rule on two frozen holdouts.
7. *The scientific answer* (§6.5): transfer follows additive combinations of substrate attributes; single textbook roles are incomplete.

The agent framework that motivated this work, ChemHarness, becomes the application layer (§7).

## 2. Related work

- **Multi-task and transfer BO.** ICM and LMC [@bonilla2007multitask; @alvarez2012kernels] and multi-task BO [@swersky2013multitask; @taylor2023mtbo] learn a free coregionalisation; RGPE [@feurer2018rgpe] weights source GPs by the target's ranking loss. Their target–source relatedness is not informed by the sources' likelihood (Theorem 1(iii)); in ARC-GP the target's row follows from its context, per term. Meta-learned priors and features (ABLR [@perrone2018ablr], FSBO [@wistuba2021fsbo], HyperBO [@wang2024hyperbo]) need many i.i.d. tasks and no descriptors; we have 9–65 tasks with categorical descriptors.
- **Contexts, categorical and additive GPs.** Task-feature kernels [@bonilla2007kernel] and contextual GP bandits [@krause2011contextual] multiply one context kernel with the input kernel, i.e. ARC-GP with the support tied across terms (Corollary 1). COMBO [@oh2019combo] and CoCaBO [@ru2020cocabo] use exchangeable categorical kernels for one task, which Lemma 1 places in our family; additive and ANOVA kernels [@duvenaud2011additive; @durrande2013anova; @kandasamy2015addbo; @lu2022oak] decompose one task, whereas ARC-GP gives each component its own coregionalisation.
- **Structure learning in GPs.** Compositional kernel search [@duvenaud2013structure] and BO with a posterior over additive input decompositions [@gardner2017additive] average over structures, the pattern we use; our structure lives on the task side, is identified from completed tasks before target data and is weighted by a decision loss through generalised Bayes [@bissiri2016general]. Linear covariance structures [@anderson1973covariance], multiplicity-corrected model priors [@scott2010multiplicity] and invariant causal prediction [@peters2016icp] are classical relatives.
- **LLM priors in BO.** LLAMBO [@liu2024llambo] uses the LLM as surrogate and sampler, $\pi$BO [@hvarfner2022pibo] injects beliefs about the optimum, ChemBOMAS [@han2025chembomas] partitions the search space, GOLLuM [@rankovic2026gollum] trains LLM embeddings within a campaign, and SciSelect-Gym [@tang2026sciselect] reuses completed campaigns to choose BO configurations. ARC-GP uses the LLM only for relatedness structure, and prices it.
- **Agent memory.** Self-improving agents store their own solutions or strategies [@ouyang2026reasoningbank; @zhang2026ace; @wang2025awm; @wei2025evomemory; @zhang2026memevolve; @suzgun2026cheatsheet; @liu2026trenchcoat], in chemistry ChemAgent [@tang2025chemagent] and a concurrent dual-stream memory [@anonymous2026chemharness] (unrelated work that shares our framework's name by coincidence); MEMIG [@jang2026memig] stores oracle-measured effects. Our framework stores measurements only (§7).
- **Design of experiments.** One-factor-at-a-time designs and main-effects models [@czitrom1999ofat; @montgomery2020design]; our kernels act on the classical ANOVA decomposition.

## 3. Problem setting and notation

A campaign $c$ measures a response $y_c(x)$ on a categorical full-factorial grid $\mathcal{X} = \prod_{f=1}^{m} [L_f]$ of $N$ cells and has a context $z_c$: categorical attributes $a_1(c), \ldots, a_K(c)$ (e.g. the leaving group and boron reagent of a substrate pair) and optionally a similarity kernel. We are given $C$ fully measured source campaigns and a target $t$ with known context. A policy picks target cells sequentially; the metric is the number of evaluations until a cell with $y_t(x) \geq 0.95 \max_{x'} y_t(x')$ is found (budget $B$, $B + 1$ if never), averaged over leave-one-campaign-out targets and seeds. Since it is decided in the first few picks, the zero-shot ranking matters most.

**ANOVA terms.** With orthonormal Helmert contrasts $H_f$, a term $e \subseteq [m]$ has basis $\Phi_e = \bigotimes_f (H_f \text{ if } f \in e, \text{ else } \mathbf{1}/\sqrt{L_f})$, $d_e = \prod_{f \in e}(L_f - 1)$ columns and projector $P_e = \Phi_e \Phi_e^\top$; the $P_e$ are orthogonal and sum to $I - \mathbf{1}\mathbf{1}^\top/N$. $B_e \in \mathbb{R}^{C \times d_e}$ holds the standardised sources' term-$e$ coordinates; $W_e = B_e B_e^\top$.

**Context kernels.** $G_0 = \mathbf{1}\mathbf{1}^\top$, one attribute-match kernel $G_a(c,c') = [a(c) = a(c')]$ per attribute, a similarity kernel $G_s$ (Morgan-fingerprint Tanimoto [@rogers2010ecfp; @landrum2026rdkit] averaged over substrate components, or an RBF on numeric descriptors) and $G_I = I$, on all $C + 1$ campaigns, with unit diagonal.

**Data.** T1 Suzuki–Miyaura, 12 campaigns × 308 conditions [@perera2018platform; @shields2021edbo]; T2 Buchwald–Hartwig, 15 × 264 [@ahneman2018predicting]; T3 amide coupling, 10 × 96 [@wang2024bandit]; T4 deoxyfluorination, 37 × 20 [@nielsen2018deoxyfluorination]; T5 imidazole C–H arylation, 64 × 24 [@wang2024bandit]; budgets 20 on T1–T3 and 8 on T4–T5. Three untouched tables are holdouts (§6.3).

## 4. ARC-GP

*Figure 1 (slot).* ARC-GP: the grid is split into ANOVA terms; each term picks a support from the additive lattice of context kernels; Gibbs weights on the leave-one-source-out decision loss weight the structures before any target data; target observations re-weight them, and EI is averaged over the mixture.

### 4.1 One task covariance per ANOVA term

By Lemma 1 (standard; Appendix A), every kernel on campaigns × cells that is invariant to relabelling levels within factors is $k((c,x),(c',x')) = \sum_e K^{(e)}(c,c') P_e(x,x')$ with PSD $K^{(e)}$; ICM is $K^{(e)} = \lambda_e B$ with one $B$ for all terms. ARC-GP gives each term its own task covariance

$K^{(e)} = s_e^2 \big( \pi_{e,0} G_0 + \sum_{b \in S_e} \pi_{e,b} G_b + \pi_{e,I} I \big)$,

with support $S_e$ a set of named kernels (attributes, similarity), $\pi_e$ on a simplex grid of step 0.1 with $\pi_{e,I}$ and every named weight at least 0.1, and a Jeffreys prior on $s_e^2$. The target's row of every $G_b$ is known from its context, so the transferred prior exists before the first experiment.

### 4.2 The additive support lattice

The hypotheses of term $e$ are private ($\{I\}$: learned from the target only), pool ($\{0, I\}$) and every additive support $\{0\} \cup S \cup \{I\}$ with $\emptyset \neq S \subseteq \mathcal{D}$, the named kernels (at most 32 supports per term here; the remainder term may use only pool, similarity or private). The prior is uniform over support sizes and within a size [@scott2010multiplicity], so larger supports pay $\log \binom{|\mathcal{D}|}{k}$ nats of prior odds. *Why additive:* on the Suzuki ligand, out of sample, routing by the leaving group gains +1.80 nats per held-out campaign over pooling, by the boron reagent +0.06, by both +5.66 (Table 4). Our first version allowed one named kernel per term and concentrated on its KL-closest wrong member, diluting the matched sources: the first near-optimal cell of the zero-shot ranking moved from position 3.42–3.50 (additive class, hard routing) to 4.17, at a likelihood cost of only 0.06 nats per campaign. Conjunctions $G_a \odot G_b$ add at most 0.017 nats and are off.

### 4.3 Source-side evidence in closed form

Given a structure, the $d_e$ columns of $B_e$ are i.i.d. $\mathcal{N}(0, K^{(e)}_{SS})$. Integrating the Jeffreys scale exactly, node $\pi$ of hypothesis $h$ has log evidence

$\ell(e,h,\pi) = -\tfrac{d_e}{2} \log\det T_\pi - \tfrac{C d_e}{2} \log \operatorname{tr}(T_\pi^{-1} W_e) + \mathrm{const}$, with $T_\pi = \sum_b \pi_b G_b[S,S]$.

Per node the target's kriging weights are $w_\pi = T_\pi^{-1} k_\pi$ ($k_\pi = \sum_b \pi_b G_b[S,t]$) and its residual variance per contrast is $v_\pi = \hat s_\pi^2 (1 - k_\pi^\top w_\pi)$ with $\hat s_\pi^2 = \operatorname{tr}(T_\pi^{-1} W_e)/(C d_e - 2)$; both are averaged over nodes with weights $\propto e^{\ell}$. A structure $\mathcal{S} = (h_e)_e$ gives the target the zero-shot prior $\mathcal{N}(m_{\mathcal{S}}, K_{\mathcal{S}})$, $m_{\mathcal{S}} = \sum_e P_e Y^\top \bar w_{h_e}$, $K_{\mathcal{S}} = \sum_e \bar v_{h_e} P_e$; nothing is fitted by optimisation.

### 4.4 Decision-focused structure weights

Evidence weights score whole source tables; the metric rewards only the top of the ranking. On T2, transferring the interaction terms raises the leave-one-source-out (LOSO) log score by +34.8 [+10.3, +53.9] nats per held-out campaign but lowers the censored-likelihood score [@diks2011tails] above two standard deviations by −6.4 [−17.1, −0.3]. Given this *bulk-versus-tail mismatch*, ARC-GP keeps the likelihood inside a structure and changes only how structures are weighted.

A structure $\mathcal{S}$ assigns every main term a lattice support and every interaction term a transfer form (private, or transferred with its evidence-averaged support). For each source $s$ we refit Stage 1 on the other sources, rank $s$'s cells by $\mathcal{S}$'s zero-shot mean, and let $\mathrm{walk}_s(\mathcal{S})$ be the expected position of the first cell with at least 95% of $s$'s maximum (ties random, capped at $B + 1$). With $L_{\mathrm{dec}}(\mathcal{S}) = \sum_s (\mathrm{walk}_s(\mathcal{S}) - 1)/B$, a sum of $n = C$ losses in $[0,1]$, the weights are the Gibbs posterior

$w(\mathcal{S}) \propto \pi(\mathcal{S}) \exp(-\eta \, L_{\mathrm{dec}}(\mathcal{S}))$, with $\eta = \sqrt{8 \log K / n}$,

where $\pi(\mathcal{S})$ multiplies the main terms' lattice priors and 1/2 per interaction term, and $K$ is the number of structures (33 on T5 to 78,608 on T2 and T3). This exponential-weights and PAC-Bayes rate [@cesabianchi2006prediction; @catoni2007pacbayes] was fixed before the development run, not tuned. Evidence weights are the case $L = -\log p(B \mid \mathcal{S})$, $\eta = 1$; the limit $\eta \to \infty$ on restricted structure sets, with the heuristics' own leave-one-out losses, is exactly the earlier agent's transfer-form and structure gates (Proposition 1(c), unit-tested).

### 4.5 Target-side update and acquisition

The 512 structures of highest weight are kept, and the all-private (cold-start) structure $\mathcal{S}_\perp$ gets fixed mass $\varepsilon_0 = 0.05$. The target is observed in raw units, $y = \mu_t + \beta f_t(x) + \epsilon$, with a vague intercept, a log-normal prior on $\beta$ around the sources' mean scale (21-point grid) and noise variance $\beta^2 s_t^2$, $s_t^2 = 0.05$. Every $(\mathcal{S}, \beta)$ has a closed-form evidence and Gaussian posterior, and structures are re-weighted by Bayes' rule. The first pick maximises the prior mixture mean, later picks the mixture's expected improvement [@jones1998ego], chosen on a planted-structure pilot (Appendix E), not on development steps.

### 4.6 LLM inclusion-tilt prior

A language model names, for each factor, the substrate attribute its mechanistic role depends on, or "none" (pooled majority votes of three samples each from GPT-6.2-Sol, GPT-6-Luna and GLM-4.7; prompts show the reaction class, factors, substrates and candidate attributes, never outcomes). With $q(S)$ the share of votes for attributes in $S$ ("none" goes to pool), the lattice prior becomes $p_\rho(S) \propto p_{\mathrm{size}}(S) \, [(1 - \rho) + \rho \, q(S) / \mathbb{E}_{p_{\mathrm{size}}} q]$. A vote for the leaving group thus supports every support containing it, including {leaving group, boron reagent}, and cannot remove private, pool or the cold-start mass. The trust $\rho$ is fitted by leave-one-table-out empirical Bayes (0.05–0.80 on T1–T5).

### 4.7 Every heuristic is a corner

Each heuristic arm of the earlier agent is ARC-GP restricted to a corner (Appendix B): hard attribute routing is the support $\{r(f)\}$ with $\pi_0, \pi_I \to 0$ (weights become the mean of the matched sources); flat-attribute and similarity weighting are supports in the nugget limit $\pi_I \to 1$; data-learned routing is a hard MAP; the gates are $\eta \to \infty$ selections; the ridge corrector is a GP posterior mean. Corners observe responses divided by the target's true maximum (oracle information); ARC-GP does not.

### 4.8 Algorithm and complexity

**Algorithm 1** (ARC-GP for one target).
1. Impute missing source cells by an additive fit, standardise sources, build $B_e$, $W_e$ and the dictionary.
2. Stage 1: for every term, lattice hypothesis and simplex node compute $\ell$, $w_\pi$, $v_\pi$; average within hypotheses.
3. Nested LOSO: repeat step 2 with each source held out.
4. Decision weights: $\log w(\mathcal{S}) = \log \pi_\rho(\mathcal{S}) - \eta L_{\mathrm{dec}}(\mathcal{S})$ for all structures; keep the top 512; add $\mathcal{S}_\perp$ with mass $\varepsilon_0$.
5. Stage 2: pick the argmax of the prior mixture mean; for $n = 1, \ldots, B$, observe $y_n$, update every $(\mathcal{S}, \beta)$ in closed form, and pick the unmeasured cell with the largest mixture EI.

Stage 1 costs $O(\sum_e \sum_h |\Pi_h| C^3)$, the nested LOSO $C$ times that, the decision loss $O(KnN)$, and a Stage-2 step $O(512 \cdot 21 \cdot (n^3 + N n^2))$. Per target (median, CPU, numpy and scipy only), the nested LOSO takes 0.2–3.3 s on T1–T4 and 23 s on T5 (62 sources); fitting and running five seeds takes 0.2–4.3 s.

## 5. Theory

Proofs are in Appendix A. Standard: Lemma 1, Theorem 1(i) [@anderson1973covariance], the concentration and PAC-Bayes tools, Proposition 2. New: the per-term, context-indexed class with the target's row as the identified object and its rate in $d_e$; Corollary 1 (elementary once stated); the pricing of a structural prior in campaigns (Theorem 2); the gates as $\eta \to \infty$ limits of a generalised-Bayes posterior (Proposition 1).

### 5.1 Identifiability: levels are replicates

**Theorem 1.** Fix a term with $d = d_e$ and $C$ sources whose columns are i.i.d. $\mathcal{N}_C(0, \Sigma^\star)$, $\Sigma^\star = s_\star^2 T_{\pi^\star}$ for a node $\pi^\star$ of hypothesis $h^\star$. Assume (A3): the source blocks of all lattice kernels are linearly independent.
- (i) $(h, s^2, \pi) \mapsto s^2 T_\pi$ is injective, so $h^\star$, $\pi^\star$ and, for every target context, the kriging weights $w_e = \Sigma^{\star -1} k_e(z_t)$ and the residual variance are determined by the sources' law, with no target observation.
- (ii) Let $\mathrm{KL}_{\mathrm{prof}}(A \Vert T) = \tfrac12 [C \log(\operatorname{tr}(T^{-1}A)/C) - \log\det(T^{-1}A)]$ and $\Delta_e = \min_{h \neq h^\star, \pi \in \Pi_h} \mathrm{KL}_{\mathrm{prof}}(T_{\pi^\star} \Vert T_\pi) > 0$. For an absolute constant $c$ and $d \geq d_0 = (2/\Delta_e) \log(|\Pi_{h^\star}| (1 - p(h^\star))/p(h^\star))$, $P(p(h^\star \mid B_e) < 1/2) \leq 2 |\Pi| \exp(-c \, d \min(\epsilon, \epsilon^2))$, where $\epsilon = \min(1/2, \Delta_e/(3C))$ and $|\Pi|$ is the number of grid nodes.
- (iii) Free target–source covariances (ICM, LMC, RGPE-type weights) do not enter the sources' likelihood, so before target data their posterior is their prior.

Evidence grows linearly in $d_e$, not in the number of campaigns: levels act as replicates. An 11-level ligand ($d = 10$) can be identified from 11 campaigns; a 3-level base ($d = 2$) cannot, and averaging is then right. (A3) holds on all five development tables (singular-value ratio 0.017–0.037). Under misspecification the posterior concentrates on the KL-closest node, the failure of §4.2.

**Corollary 1 (shared coregionalisation is biased when roles differ).** Let terms $e, e'$ have true kriging weights $w^\star_e \neq w^\star_{e'}$ (e.g. a ligand routed by leaving group, a base by boron reagent). ICM, a contextual GP with product kernel $k_z \otimes k_x$, and RGPE use one weight vector $w$ for both terms. For one of them $\Vert w - w^\star_e \Vert \geq \Vert w^\star_e - w^\star_{e'} \Vert / 2$, and the squared error of its transferred mean per contrast dimension, $(w - w^\star_e)^\top \Sigma^\star_{SS} (w - w^\star_e)$, does not vanish as $d_e$ or the number of sources grows. ARC-GP's per-term weights are consistent for both (Theorem 1).

### 5.2 The value of a structural prior

**Theorem 2.** Take one term with $M$ non-private hypotheses and truth $h^\star$; completed campaigns arrive one at a time with prequential log-likelihood ratios $\ell_{h,c}$ of $h^\star$ against $h$ satisfying (A1) $\mathbb{E}[\ell_{h,c} \mid \text{past}] \geq \Delta > 0$ and (A2) $\lvert \ell_{h,c} - \mathbb{E}[\ell_{h,c} \mid \text{past}] \rvert \leq b$. Let $p_\rho = \rho q + (1 - \rho) u$ ($u$ uniform, $q$ the LLM proposal), $\kappa = \rho M/(1 - \rho)$, and $\bar N_\delta(p)$ the number of campaigns after which the Azuma–Hoeffding bound guarantees $p(h^\star \mid \text{data}) \geq 1 - \delta$ with probability at least $1 - \delta$.
- (i) If $q$ names $h^\star$: $\bar N_\delta(p_\rho) \leq \bar N_\delta(u) - \log(1+\kappa)/\Delta + 1$.
- (ii) If $q$ names a wrong $h'$: $\bar N_\delta(p_\rho) \leq \bar N_\delta(u) + (1+\vartheta)\log(1 + \kappa/(M-1))/\Delta + 1$, with $\vartheta \in [0,1)$ vanishing when the drift dominates the noise.
- (iii) For $\rho < 1$, $p(h^\star \mid \text{data}) \to 1$ almost surely, whatever $q$.

The bound depends on the prior only through $\sum_{h \neq h^\star} p(h)/p(h^\star)$, so it covers the inclusion tilt; for proposals right with probability $a$ the log-loss-optimal trust is $\rho^\star = (aM - 1)/(M - 1)$ (Appendix A). A structural prior is worth a bounded number of campaigns either way and matters only when few are complete (§6.4). The data overrule it: on T1 the textbook vote "ligand ← leaving group" could force route(leaving group) only with prior odds $e^{16.6} \approx 1.6 \times 10^7$ against the similarity support or $e^{20.3} \approx 6 \times 10^8$ against {leaving group, boron reagent}; the inclusion tilt supports the latter.

### 5.3 Decision-focused weights and safety

**Proposition 1 (standard tools, new use).** Let $K$ structures have prior $\pi$ and decision losses $l_s \in [0,1]$ on held-out sources $s = 1, \ldots, n$; $R_n = \frac1n \sum_s l_s$, $R = \mathbb{E}\, l$.
- (a) $w_\eta \propto \pi e^{-\eta n R_n}$ minimises $\mathbb{E}_\rho[n R_n] + \eta^{-1} \mathrm{KL}(\rho \Vert \pi)$: the generalised-Bayes update [@bissiri2016general] targeting $\arg\min R$ (Bayes' rule: log loss, $\eta = 1$). If $\eta_n n \to \infty$ and $\eta_n \to 0$ it concentrates on $\arg\min R$ even when every structure is misspecified; evidence weights concentrate on the KL projection.
- (b) For i.i.d. held-out tasks and $\eta$ fixed in advance, with probability $1 - \delta$, $\mathbb{E}_{w_\eta} R \leq \min_{\mathcal{S}} [R_n(\mathcal{S}) + \log(1/\pi(\mathcal{S}))/(\eta n)] + \eta/8 + \log(1/\delta)/(\eta n)$ [@mcallester1999pacbayes; @catoni2007pacbayes]; for uniform $\pi$ and $\eta = \sqrt{8 \log K/n}$ the excess is $\sqrt{\log K/(2n)} + \log(1/\delta)/\sqrt{8 n \log K}$.
- (c) As $\eta \to \infty$, $w_\eta \to \pi$ restricted to $\arg\min R_n$; the transfer-form gate (main, hybrid, full; loss = minus the leave-one-out top-5 relative outcome) and the structure gate (proposal versus fallback; loss = minus the leave-one-out profile agreement) are such limits.

LOSO losses are exchangeable, not independent, so (b) is exact only for a held-out split; near-ties split the mass (effective sample sizes 10 to 5,049).

**Proposition 2 (no negative transfer; standard).** For any target sequence, the Stage-2 mixture's cumulative log loss exceeds cold start's by at most $\log(1/\varepsilon_0) \approx 3.0$ nats, whatever the source-side weights. A per-term bound $\gamma_T \leq \tfrac12 \sum_e d_e \log(1 + T v_e/(N s_t^2))$ (Appendix A) shows that GP-UCB regret [@srinivas2010gpucb] is paid only by terms that did not transfer.

## 6. Experiments

### 6.1 Protocol and baselines

Every campaign is the target once, the other non-constant campaigns are sources; 5 seeds; 95% campaign-bootstrap CIs (4,000 resamples) of paired differences, Holm-corrected per arm. Baselines: RGPE [@feurer2018rgpe]; a rank-1 ICM multi-task GP (MTGP) [@bonilla2007multitask; @swersky2013multitask] over the five sources most correlated with the target (Appendix F); cold start; random; and every heuristic as an ARC-GP corner. The contextual GP [@krause2011contextual], with a learned additive context kernel shared by all terms, is the most direct test of Corollary 1. TODO(contextual): its numbers are still running. If the shared-kernel bias operates, it should close part of RGPE's gap on T1 but stay behind ARC-GP; if it reaches 4 or fewer experiments on T1, the bias is not what separates ARC-GP from shared-kernel methods here, and we will say so.

Every design decision of ARC-GP was made after T1–T5 had been seen (Appendix E): all T1–T5 results are development results, post hoc. The evidence rests on the frozen holdouts (§6.3) and the studies in §6.4.

### 6.2 Development tables (post hoc)

Table: Development tables, post hoc: mean experiments to 95% of the campaign maximum (lower is better; budget 20, or 8 on tables marked *, whose textbook roles were pre-registered). Corners reproduce the recorded heuristic arms exactly (gated form); best heuristic: minimum over all 16–22 recorded arms. ARC-GP's 95% CIs: [1.75, 3.83], [2.00, 8.67], [4.70, 15.60], [1.59, 2.57], [2.30, 3.69].

| Arm | T1 Suzuki | T2 B–H | T3 Amide | T4 Deoxyfl.* | T5 C–H aryl.* |
|---|---|---|---|---|---|
| **ARC-GP** (decision weights, v3) | **2.67** | 4.87 | 10.20 | **2.03** | 2.97 |
| ARC-GP + LLM prior | 2.75 | 4.80 | 8.40 | 2.11 | 2.98 |
| ARC-GP, hard selection ($\eta = \infty$) | 2.67 | 4.87 | 9.60 | 2.59 | 2.95 |
| ARC-GP, evidence weights (v2) | 3.83 | 4.73 | 12.90 | 2.05 | 2.92 |
| corner: uniform / flat attributes | 10.08 / 8.17 | 7.00 / 5.07 | 9.40 / 11.10 | 2.68 / 2.57 | 3.34 / 3.25 |
| corner: data-learned routing | 3.42 | 7.27 | 8.40 | 2.81 | 3.14 |
| corner: textbook-role routing | 2.92 | 4.93 | 10.20 | 2.53 | 2.95 |
| corner: LLM-role routing (Sol / Luna / GLM) | 2.92 | 4.93 | 9.40 | 2.76 / 2.76 / 2.62 | 3.28 / 3.42 / 3.42 |
| corner: Tanimoto / DFT / text | 9.17 / 10.83 / 9.33 | 4.93 / 4.47 / 5.27 | 8.10 / — / 10.80 | 2.78 / — / 2.68 | 3.06 / — / 3.25 |
| best heuristic | 2.92 | 4.47 | 8.10 | 2.32 | 2.95 |
| RGPE / MTGP | 9.78 / 10.08 | 5.89 / 6.47 | 9.01 / 10.90 | 2.98 / 2.65 | 3.10 / 3.22 |
| contextual GP | TODO(contextual) | — | — | — | — |
| cold start / random | 14.72 / 15.15 | 12.24 / 16.20 | 15.91 / 16.70 | 4.86 / 6.06 | 6.16 / 5.75 |

Table: Development tables, post hoc: ARC-GP minus reference, mean [95% CI]; bold: Holm-adjusted p < 0.05 (family: every reference × 5 tables). Last row: difference of means to the best heuristic (target ≤ +0.3), optimistic for the heuristics, whose best-arm selection has an expected optimism of 0.13, 0.69, 1.40, 0.19 and 0.16 experiments.

| ARC-GP minus | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| RGPE | **−7.12 [−10.58, −4.05]** | −1.03 [−3.45, +1.09] | +1.19 [−1.94, +3.86] | **−0.95 [−1.50, −0.44]** | −0.13 [−0.63, +0.37] |
| MTGP | **−7.42 [−11.17, −4.00]** | −1.60 [−3.80, +0.93] | −0.70 [−2.60, +0.60] | −0.62 [−1.22, −0.05] | −0.25 [−0.77, +0.28] |
| Tanimoto corner | **−6.50 [−11.00, −2.83]** | −0.07 [−2.20, +2.27] | +2.10 [−3.50, +7.30] | **−0.76 [−1.30, −0.27]** | −0.09 [−0.41, +0.20] |
| textbook-role corner | −0.25 [−1.42, +0.92] | −0.07 [−1.20, +1.40] | +0.00 [−2.00, +1.70] | −0.50 [−1.07, +0.03] | +0.02 [−0.58, +0.62] |
| best heuristic (means) | −0.25 | +0.40 | +2.10 | −0.30 | +0.02 |

- *Versus transfer BO.* ARC-GP needs about 7 fewer experiments than RGPE and MTGP on T1, where factors transfer along different attributes and no source shares both with a target (Corollary 1's setting), and 0.95 fewer than RGPE on T4; other differences are not significant.
- *Versus heuristics.* ARC-GP is within 0.3 of the best heuristic on T1, T4 and T5 and misses on T2 (+0.40) and T3 (+2.10); with the LLM prior, on four tables. No difference to the textbook-role corner is significant, though ARC-GP is not told which attribute routes which factor.
- *Decision versus evidence weights.* Decision weights help where the bulk-versus-tail mismatch bites (T1 2.67 versus 3.83; T3 10.20 versus 12.90); hard selection ($\eta = \infty$) matches them on T1–T3 but overfits near-tied structures on T4 (2.59). On the holdouts the weightings do not differ (§6.3).
- *The weak table.* On T3 interactions carry 28–39% of the variance and whole-condition similarity transfer is best (8.10); ARC-GP trails by 2.1 (CI against the Tanimoto corner [−3.50, +7.30]).

### 6.3 Frozen holdout tables

Three multi-task factorial tables that no decision had used were found on disk (Appendix D): H1, a C–N coupling screen [@santanilla2015nanomole] (31 substrate pairs × 48 catalyst–base cells, bounded ion-count ratio, electrophile and nucleophile as attributes); H2, a Ni-catalysed borylation screen [@stevens2022nib] (66 substrate–solvent tasks × 23 ligands); H3 (secondary), a direct-arylation screen [@shields2021edbo] (9 tasks × 192 cells), loaded once before as a single task. Code, arms, budgets (10, 8, 20), seeds, metrics, comparator and pass rule were frozen under a sha256 manifest (internal, not an external registry) before a single run. The comparator $C^\star$, fixed beforehand by mean rank on T1–T5, is the gated data-learned routing. Rule: (R1) ARC-GP − RGPE < 0 with Holm p < 0.05 on H1 or H2 (family of 35); (R2) ARC-GP − $C^\star$ ≤ +0.3 on H1 and H2. No role votes exist for the holdouts, so LLM and role variants were not run.

Table: Frozen holdout tables, run once: mean experiments to 95% of the task maximum [95% CI] and paired differences [95% CI] (Holm-adjusted p). Floor: mean number of near-optimal cells per task.

| Arm | H1 (31 × 48, budget 10) | H2 (66 × 23, budget 8) | H3 (9 × 192, budget 20) |
|---|---|---|---|
| **ARC-GP** (v3) | **4.94** [3.71, 6.19] | **2.83** [2.23, 3.45] | **1.33** [1.00, 1.67] |
| ARC-GP, evidence weights (v2) | 4.97 | 2.83 | 1.67 |
| $C^\star$: data-learned corner | 4.90 | 2.95 | 1.56 |
| uniform / flat corner | 6.23 / 6.10 | 3.17 / 3.32 | 1.78 / 1.56 |
| RGPE / MTGP | 6.33 / 6.61 | 3.09 / 3.36 | 2.00 / 3.22 |
| cold start / random | 9.37 / 9.88 | 6.26 / 5.66 | 13.89 / 17.44 |
| ARC-GP − RGPE | **−1.39 [−2.34, −0.52] (0.015)** | −0.26 [−0.73, +0.22] (1.000) | −0.67 [−1.33, −0.11] (0.989) |
| ARC-GP − $C^\star$ | +0.03 [−1.07, +1.19] | −0.11 [−0.48, +0.27] | −0.22 [−0.78, +0.22] |
| ARC-GP − v2 | −0.03 [−0.39, +0.35] | +0.00 [−0.18, +0.20] | −0.33 [−0.67, +0.00] |
| floor | 1.2 | 2.4 | 3.6 |

ARC-GP passes. R1 holds on H1: 1.39 fewer experiments than RGPE and 1.29 fewer than uniform pooling (both Holm p = 0.015); on H2 all transfer arms lie within 0.53 of each other near the floor. R2 holds (+0.03, −0.11), but the CI excludes +0.5 only on H2, so "level with the heuristic" is a point estimate on H1. Secondary metrics agree (H1 mean simple regret 0.146 versus 0.237 for RGPE). The selected structures repeat the development pattern on untouched data: on H1 both factors are routed by {electrophile, nucleophile} on 25 of 31 targets, on H2 the ligand by {substrate, solvent} on all 66. v2 also passes: decision-focused and evidence weights differ by at most 0.33 experiments, every CI including 0. Every corner again reproduces the original harness code (522 of 522 runs).

### 6.4 Studies still running

- **Synthetic planted-structure study.** TODO(synthetic). Planted per-term supports and interaction patterns on crossed and partially crossed designs ($C \in \{6, 12, 32\}$); arms ARC-GP, v2, the first version, a context-ICM ablation (one support for all terms), hard routing with correct and permuted roles, RGPE, MTGP. Intended claims, each conditional on the outcome: if the support error falls log-linearly in $d_e$ at fixed $C$, Theorem 1(ii)'s rate is visible at realistic sizes; if the context-ICM ablation loses 3 or more experiments on two-role worlds while ARC-GP does not, Corollary 1 operates in practice; if an outlier target never costs more than one experiment over cold start, Proposition 2 carries over to steps. A 30-world pilot (Appendix E) shows the additive class matching an oracle that knows the supports (4.45 versus 4.58) and correct hard routing losing 2.08 [1.49, 2.68].
- **Task-stream study (value of the LLM prior).** TODO(stream). Over 20 random campaign orders, after $k$ completed campaigns the next is the target; arms ARC-GP with no prior, the LLM prior or permuted votes, RGPE, uniform. Theorem 2 predicts a saving at small $k$ that vanishes by about $k = 10$ and a bounded cost for permuted votes. If the steps follow this pattern, the language model is worth $\log(1+\kappa)/\Delta$ completed campaigns and no more; if no gain appears at any $k$, the claim reduces to "no harm". Source-side evidence so far is small: on T1 the prior adds +0.08 [+0.01, +0.16] nats of held-out predictive density per campaign at $k = 3$ and +0.02 at $k = 10$; on T2, where votes are partly wrong, it costs −0.15 [−0.38, +0.06] at $k = 3$. In the development runs (9–62 sources) it moves ARC-GP's means by less than 0.1 except on T3 (10.20 to 8.40; post hoc, untested).
- **Contextual GP.** TODO(contextual) (§6.1); development tables only, as it was not in the frozen protocol.

### 6.5 Structure recovered: the scientific answer

Table 4 asks the paper's question out of sample and without target steps: how well does each candidate structure for a main factor predict a held-out completed campaign?

Table: Structure recovered per main factor: LOSO zero-shot predictive log density of a held-out campaign, gain over pooling (nats per campaign). Textbook role: written by an LLM assistant (post hoc on T1–T2, pre-registered on T5). Similarity: composite fingerprint kernel.

| Main factor ($d_e$) | Textbook role | Best single attribute | Other attribute | Additive pair | Similarity |
|---|---|---|---|---|---|
| T1 ligand (10) | leaving group | +1.80 (leaving group) | +0.06 (boron reagent) | **+5.66** | +5.60 |
| T1 base (6) | boron reagent | +1.07 (boron reagent) | −0.27 (leaving group) | **+1.37** | +1.10 |
| T1 solvent (3) | boron reagent | +0.93 (boron reagent) | −0.22 (leaving group) | **+1.09** | +0.93 |
| T2 additive (21) | ring (wrong) | +1.76 (halogen) | +0.20 (arene) | +4.21 | **+4.88** |
| T2 base (2) | none | +0.25 (halogen) | +0.04 (arene) | **+0.73** | +0.44 |
| T5 ligand (23) | imidazole | +2.70 (aryl bromide) | +0.59 (imidazole) | +4.41 | **+4.44** |

*Figure 2 (slot).* Table 4 as bars per factor, with the textbook and LLM role annotations marked, beside ARC-GP's structure weights on development and holdout tables.

1. *Transfer is additive across substrate attributes.* The pair beats the better single attribute by 1.5–3.9 nats per held-out campaign on the T1 ligand, T2 additive and T5 ligand; conjunctions add nothing. The transfer-kernel analysis agrees: Suzuki ligand profiles agree more when campaigns share the electrophile (+0.44 [0.21, 0.68]) and, separately, the nucleophile (+0.19 [0.01, 0.42]).
2. *The textbook role is one term of the sum.* Where right it is the stronger single attribute (all three T1 factors), yet it carries about a third of the transferable signal on the T1 ligand (+1.80 of +5.66). Where wrong the data favour another attribute: the halogen, not the ring, for the T2 additive (all four annotators named the ring); the aryl bromide, not the imidazole, for the T5 ligand (GPT-6.2-Sol had pre-registered the aryl-bromide class).
3. *Overall similarity approximates the sum when applied per factor.* The composite fingerprint kernel comes within 0.06 nats of the pair on the T1 ligand and exceeds it on the T2 additive. Used as one weighting for all factors it is poor (Tanimoto corner 9.17 versus 2.67 on T1), as Corollary 1 predicts.

The answer to the title's question is therefore partial: condition knowledge transfers along substrate attributes tied to the factor rather than along one global similarity, but along additive combinations of attributes, of which the textbook role is one. A role-keyed memory is incomplete, and a similarity-keyed one is right only per factor. Appendix G gives the full role-versus-similarity analysis, including the pre-registered tests the textbook roles failed.

## 7. Application framework

ChemHarness, the agent framework in which ARC-GP runs, follows three principles from the algorithm: (P1) memory admits measurements only, because a memory of the model's own self-verified solutions carries no information about experimental outcomes (Proposition A.1); (P2) memory is keyed by design factor, so transfer can be routed per ANOVA term; (P3) model-supplied structure is a prior that data can overrule. Its sequential planner is ARC-GP. Two results test the framework where ARC-GP's transfer structure does not act (Appendix H).

**Static condition selection.** On RxnOptBench [@ge2026rxnoptbench] precedent questions (850 single-varying, 310 all-varying, each with 2–5 measured rows), design-structured decoding (DSD) transfers main effects from the best measured level or picks the design centre of the one-factor-at-a-time table (Proposition A.2), the LLM only breaking ties. It beats precedents in the prompt by 5.6–19.4 points on four LLMs (2.5 / 5.3 on the frontier GPT-6.2-Sol); most of the gain is the model-free rule, to which the LLM adds 2.5–5.9 points on single-varying questions. Against memories of the model's own solutions DSD wins by 9–13 points on GLM-4.5-Air (ChemAgent-style +12.0 [+7.1, +17.0], dual-stream +9.8 [+5.2, +14.3], gold-verified +9.5 [+4.9, +14.0]) and by 9.1–11.3 on GPT-6-Luna, but on GLM-4.7 it ties (lead 0.8–3.3 points, every CI including 0; the memories have higher utility): re-using past reasoning helps there, while admission quality still does not matter (gold-verified − ChemAgent-style +0.7 [−1.7, +3.2]).

**ChemAgent's benchmark.** On SciBench-chem [@wang2024scibench] (229 test items; design frozen on 43 disjoint items), executing the model's typed solution structure as a second view beside chain-of-thought reaches 81.7% on GPT-6-Luna with 2.3 calls per item: +3.8 [+0.9, +7.0] over ChemAgent-style memory, +2.6 [+0.3, +5.2] over self-consistency@3, +4.2 [+1.5, +7.1] over direct CoT. Elsewhere the margin is narrow: +1.7 [−1.3, +4.7] over dual-stream memory, +2.4 [−0.4, +5.5] over ChemAgent-style memory on GPT-6-Sol, and no gain on a quarter subset with GPT-6.2-Sol (83.9 versus 83.9, n = 56). None of this depends on ARC-GP.

## 8. Limitations

- **Small holdouts.** H1 and H2 have 23–48 cells per task and sit near the metric's floor; R1 rests on H1 alone, where R2 holds only as a point estimate. H3 has 9 tasks, sits near its floor and had been loaded once before.
- **v3 versus v2.** Decision-focused weights beat evidence weights only on the development tables, which shaped every design choice; on the holdouts they differ by at most 0.33 experiments, not significantly. We cannot yet claim that decision-focused weighting improves optimisation.
- **File-format peek.** Before the freeze, printing the first two lines of the H1, H2 (ethanol) and H3 files displayed one outcome value per file; no other outcome or statistic was seen.
- **Development choices.** The acquisition was chosen on a synthetic pilot; the study meant to choose between v2's two interaction gates was not run, so both are reported. T5 crashed the first development run (a shape error) and was re-run after a fix, with no modelling change.
- **Role annotations.** Textbook roles were written by an LLM assistant, not a bench chemist, and for T1–T3 after those tables had been analysed; the T4–T5 pre-registration is internal (time-stamped sha256 hashes). On T1 the leaving group coincides with electrophile identity, which limits what "role" can mean there.
- **Assumptions.** Yields are bounded and zero-inflated, not Gaussian; Theorems 1–2 assume well-specified Gaussian contrasts and Proposition 1(b) independent held-out tasks; the bounds are loose at budgets of 8–20. We ran no meta-learned deep-kernel baseline, and the LLM prior was not tested on the holdouts.
- **Model identities.** GPT models were reached through a third-party relay whose served identity we cannot verify; several GLM names on our provider return byte-identical output, so we use only models verified to be distinct.

## AI Use Statement

The LLMs studied in this paper (GLM, DeepSeek and GPT models) are experimental subjects: they supplied the role hypotheses of §4.6 and served as backbones in the application experiments of §7, called through provider APIs. In addition, Claude models (Anthropic) were used as research and coding assistants under the authors' direction: they proposed and critiqued candidate algorithm designs, including the ARC-GP specification and its diagnosis; wrote and ran experiment code, including the ARC-GP implementation, the corner presets and the holdout protocol; wrote the textbook role annotations (§6.5, Appendix G); drafted and edited text; and checked bibliography entries against primary records. The authors are responsible for all content.

## Impact Statement

This work proposes a transfer-optimisation method for small categorical experimental designs and studies how chemistry agents should store and reuse experimental knowledge. All experiments use public high-throughput datasets of common synthetic reactions (cross-couplings, C–N coupling, amide coupling, deoxyfluorination, borylation, C–H arylation) and a public textbook benchmark; no new hazardous capability is introduced. Because ARC-GP reports which past campaign informed which factor, and the framework admits only measurements and records the provenance of every decision, its recommendations are easier to audit. As with any reaction-optimisation tool, the methods could be applied to undesirable targets; we release code only, under the data licences of the benchmarks used.

## Appendix

## Proofs

### Lemma 1 (level-exchangeable kernels; classical)

*Statement.* Let the group $G = \prod_f \mathrm{Sym}(L_f)$ act on $\mathcal{X}$ by permuting levels within each factor. A PSD kernel $k$ on $[C] \times \mathcal{X}$ with $k((c, gx), (c', gx')) = k((c,x),(c',x'))$ for all $g \in G$ has the form $\sum_{e \subseteq [m]} K^{(e)} \otimes P_e$ with every $K^{(e)}$ PSD ($P_\emptyset = \mathbf{1}\mathbf{1}^\top/N$).

*Proof.* For fixed $(c, c')$ the matrix $k_{cc'} = [k((c,x),(c',x'))]_{x,x'}$ commutes with the permutation representation of $G$ on $\mathbb{R}^{\mathcal{X}} = \bigotimes_f \mathbb{R}^{L_f}$. Each $\mathbb{R}^{L_f}$ splits into the trivial module $\mathrm{span}(\mathbf{1})$ and the standard module $\mathbf{1}^\perp$, which are irreducible and non-isomorphic. The outer tensor products $V_e = \bigotimes_{f \in e} \mathbf{1}^\perp_f \otimes \bigotimes_{f \notin e} \mathrm{span}(\mathbf{1}_f)$ are therefore $2^m$ pairwise non-isomorphic irreducible $G$-modules, each of multiplicity one. By Schur's lemma $k_{cc'}$ acts on $V_e$ as a scalar $K^{(e)}_{cc'}$, i.e. $k_{cc'} = \sum_e K^{(e)}_{cc'} P_e$. Because the $P_e$ are orthogonal projectors, $k$ is PSD if and only if every $K^{(e)}$ is. The exponentiated Hamming kernel $\exp(-\sum_f \theta_f [x_f \neq x'_f])$ factorises over factors, and on each factor it is $\alpha_f \mathbf{1}\mathbf{1}^\top/L_f + \beta_f (I - \mathbf{1}\mathbf{1}^\top/L_f)$, so it has one eigenvalue per term. ICM with one matrix $B$ and a level-exchangeable input kernel is $\sum_e \lambda_e B \otimes P_e$. $\square$ (ANOVA kernels: [@durrande2013anova].)

### Proof of Theorem 1

*(i).* $s^2 T_\pi = \sum_b \theta_b G_b[S,S]$ with $\theta_b = s^2 \pi_b$. By (A3) the coefficients $\theta$ are unique. Since $\pi$ lies on the simplex, $s^2 = \sum_b \theta_b$ and $\pi = \theta / s^2$. Distinct hypotheses have distinct sets of named kernels, every named weight is at least $\pi_{\min} > 0$, and pool has $\pi_0 \geq \pi_{\min}$, so the support of $\theta$ determines $h$. The target's row $k_e(z_t) = \sum_b \theta_b G_b[S, t]$ is a function of $\theta$ and of the observed contexts, and so are $w_e$ and the residual variance [@anderson1973covariance].

*(ii).* Under the Jeffreys prior $p(s^2) \propto 1/s^2$,
$\int \prod_{j=1}^{d} \mathcal{N}(b_j; 0, s^2 T) \, s^{-2} \, ds^2 = \Gamma(Cd/2) (2\pi)^{-Cd/2} 2^{Cd/2} \det(T)^{-d/2} Q^{-Cd/2}$ with $Q = \operatorname{tr}(T^{-1} W)$,
so $\ell(\pi) = -\tfrac{d}{2} \log\det T_\pi - \tfrac{Cd}{2} \log Q_\pi$ up to a constant common to all nodes, exactly. Bounding the evidence of $h$ by its largest node and that of $h^\star$ by its true node divided by $|\Pi_{h^\star}|$, the posterior odds satisfy $p(h \mid B)/p(h^\star \mid B) \leq (p(h)/p(h^\star)) \, |\Pi_{h^\star}| \max_{\pi \in \Pi_h} e^{\ell(\pi) - \ell(\pi^\star)}$.

Each $Q_\pi = \sum_j b_j^\top T_\pi^{-1} b_j$ is a sum of $d$ i.i.d. Gaussian quadratic forms with mean $d \, s_\star^2 \operatorname{tr}(T_\pi^{-1} T_{\pi^\star})$. By the Hanson–Wright inequality [@rudelson2013hansonwright] applied to the block-diagonal form, $P(\lvert Q_\pi / \mathbb{E} Q_\pi - 1 \rvert > \epsilon) \leq 2 \exp(-c \, d \min(\epsilon, \epsilon^2))$ with an absolute constant $c$, because the Frobenius and operator norms of $\Sigma^{\star 1/2} T_\pi^{-1} \Sigma^{\star 1/2}$ are bounded by its trace. Take a union bound over all $|\Pi|$ nodes. On the complement, for $\pi \in \Pi_h$,

$\ell(\pi) - \ell(\pi^\star) \leq -d \, \mathrm{KL}_{\mathrm{prof}}(T_{\pi^\star} \Vert T_\pi) + \tfrac{Cd}{2} \log \tfrac{1+\epsilon}{1-\epsilon} \leq -d \Delta_e / 2$,

since $\log((1+\epsilon)/(1-\epsilon)) \leq 3\epsilon \leq \Delta_e / C$ for $\epsilon = \min(1/2, \Delta_e/(3C))$. Then $\sum_{h \neq h^\star} p(h \mid B)/p(h^\star \mid B) \leq |\Pi_{h^\star}| \, ((1 - p(h^\star))/p(h^\star)) \, e^{-d\Delta_e/2} \leq 1$ for $d \geq d_0$, so $p(h^\star \mid B) \geq 1/2$. $\Delta_e > 0$: $\mathrm{KL}_{\mathrm{prof}}(T_{\pi^\star} \Vert T_\pi) = 0$ iff $T_\pi \propto T_{\pi^\star}$; both have unit diagonal, so $T_\pi = T_{\pi^\star}$, and by (i) $\pi = \pi^\star$; the grid is finite.

*(iii).* The joint likelihood factorises as $p(B_{\mathrm{src}} \mid \theta_{\mathrm{src}}) \, p(y_t \mid B_{\mathrm{src}}, \theta)$, and the first factor depends only on the source block. With no target observation the second factor is absent. $\square$

*Misspecification.* If $\Sigma^\star$ is not in the class, replace $T_{\pi^\star}$ in the argument by the grid node $\tilde\pi$ minimising $\mathrm{KL}_{\mathrm{prof}}(\Sigma^\star \Vert T_\pi)$ and $\Delta_e$ by the gap to the second-best hypothesis. The posterior concentrates on the hypothesis of $\tilde\pi$, at the same rate in $d$. For an additive two-attribute truth and a single-attribute class this projection is the composite similarity support or a single route with an inflated universal weight, which is what the first version selected on T1, T2 and T5 (Appendix E).

### Proof of Corollary 1

Under ICM, $K^{(e)} = \lambda_e B$, so the kriging weights $(\lambda_e B_{SS})^{-1} \lambda_e B_{St} = B_{SS}^{-1} B_{St}$ do not depend on $e$. A product kernel $k_z \otimes k_x$ with level-exchangeable $k_x = \sum_e \lambda_e P_e$ (Lemma 1) gives $K^{(e)} = \lambda_e k_z$ and the same conclusion; RGPE combines source models with one weight per source for all inputs. If both terms use $w$, the triangle inequality gives $\max(\Vert w - w^\star_e \Vert, \Vert w - w^\star_{e'} \Vert) \geq \Vert w^\star_e - w^\star_{e'} \Vert / 2$. The transferred mean of term $e$ is $w^\top B_e$ and the oracle mean is $w^{\star\top}_e B_e$; their expected squared distance is $d_e (w - w^\star_e)^\top \Sigma^\star_{SS} (w - w^\star_e) \geq d_e \lambda_{\min}(\Sigma^\star_{SS}) \Vert w - w^\star_e \Vert^2$, which grows linearly in $d_e$. For ARC-GP, Theorem 1(ii) concentrates the posterior on $h^\star$ and, by the same argument over the nodes of $h^\star$, on $\pi^\star$, so its weights converge to $w^\star_e$ for every term. $\square$

This generalises the per-factor routing argument of our earlier draft: with campaign effects shared within a role attribute and independent otherwise, one weight vector for all factors keeps a bias of order $q_a(w)^2 \tau^2$, where $q_a(w)$ is the weight placed on sources with a different role attribute. On T1, adding sources (1 → 11) lowered unrouted transfer only from 12.5 to 10.5 experiments, while routing lowered it to 3.5.

### Proof of Theorem 2

Let $R(p) = \sum_{h \neq h^\star} p(h)/p(h^\star)$ and $L_{h,C} = \sum_{c \leq C} \ell_{h,c}$. The posterior odds are $p(h \mid \text{data}) / p(h^\star \mid \text{data}) = (p(h)/p(h^\star)) e^{-L_{h,C}}$. By Azuma–Hoeffding and a union bound over the $M - 1$ alternatives, with probability at least $1 - \delta$, $L_{h,C} \geq C\Delta - \beta \sqrt{C}$ for all $h$, where $\beta = b\sqrt{2 \log((M-1)/\delta)}$. On this event $\sum_h$ odds $\leq R(p) \, e^{-(C\Delta - \beta\sqrt{C})} \leq \delta$, hence $p(h^\star \mid \text{data}) \geq 1/(1+\delta) \geq 1 - \delta$, as soon as $C\Delta - \beta\sqrt{C} \geq A(p) = \log(R(p)/\delta)$. The smallest such $C$ is $C(A) = A/\Delta + [\beta^2 + \beta\sqrt{\beta^2 + 4\Delta A}]/(2\Delta^2)$, and $\bar N_\delta(p) = \lceil C(A(p)) \rceil$. From the formula, $C(A) - C(A - a) \geq a/\Delta$ and $C(A + a) - C(A) \leq (a/\Delta)(1 + \vartheta)$ with $\vartheta = \beta / \sqrt{\beta^2 + 4\Delta A}$, using $\sqrt{u + v} - \sqrt{u} \leq v/(2\sqrt{u})$.

For the uniform prior $R(u) = M - 1$. A right proposal gives $p_\rho(h^\star) = \rho + (1-\rho)/M$ and $p_\rho(h) = (1-\rho)/M$ otherwise, so $R = (M-1)/(1+\kappa)$ and $A$ falls by $\log(1+\kappa)$: (i). A wrong proposal $h'$ gives $R = (M - 1) + \kappa$, so $A$ rises by $\log(1 + \kappa/(M-1))$: (ii). Rounding adds at most 1. (iii) The martingale strong law gives $L_{h,C}/C \geq \Delta - o(1)$ almost surely, and $p_\rho(h^\star) > 0$ for $\rho < 1$. *Optimal trust.* If $q$ names $h^\star$ with probability $a$ and otherwise a uniformly random wrong hypothesis, $\mathbb{E}[-\log p_\rho(h^\star)] = -a \log(\rho + (1-\rho)/M) - (1-a)\log((1-\rho)/M)$; setting the derivative to zero gives $a(M-1)(1-\rho) = (1-a)(1 + (M-1)\rho)$, i.e. $\rho^\star = (aM-1)/(M-1)$. The expected change of $A$ is $-a \log(1+\kappa) + (1-a)\log(1+\kappa/(M-1))$, negative if and only if $a > \log(1+\kappa/(M-1)) / [\log(1+\kappa) + \log(1+\kappa/(M-1))]$; at $\rho = 1/2$ ($\kappa = M$) this threshold is 0.40 for $M = 3$ and 0.35 for $M = 4$. For any other prior, including the inclusion tilt, the same argument applies with $A$ shifted by $\log(R(p)/R(u))$. $\square$

### Proof of Proposition 1

(a) By the Gibbs variational principle (Donsker–Varadhan), $\min_\rho \{\mathbb{E}_\rho[L] + \eta^{-1}\mathrm{KL}(\rho \Vert \pi)\} = -\eta^{-1} \log \mathbb{E}_\pi e^{-\eta L}$, attained at $\rho \propto \pi e^{-\eta L}$ [@bissiri2016general]. (b) For a fixed $\lambda = \eta n$, Hoeffding's lemma gives $\mathbb{E}\, e^{\lambda(R - R_n)} \leq e^{\lambda^2/(8n)}$ for every structure; a change of measure and Markov's inequality give, with probability at least $1 - \delta$ and for all $\rho$ simultaneously, $\mathbb{E}_\rho R \leq \mathbb{E}_\rho R_n + [\mathrm{KL}(\rho \Vert \pi) + \log(1/\delta)]/\lambda + \lambda/(8n)$ [@mcallester1999pacbayes; @catoni2007pacbayes]. By (a), the Gibbs posterior minimises the first two terms, and comparing with point masses $\rho = \delta_{\mathcal{S}}$ gives the stated bound; with uniform $\pi$, $\log(1/\pi) = \log K$, and $\eta = \sqrt{8\log K/n}$ balances $\eta/8$ and $\log K/(\eta n)$, each equal to $\sqrt{\log K/(8n)}$. (c) $w_\eta(\mathcal{S}) \propto \pi(\mathcal{S}) e^{-\eta(L(\mathcal{S}) - L_{\min})}$, and every factor with $L > L_{\min}$ vanishes as $\eta \to \infty$. The gate correspondences are verified by unit tests (`test_gibbs_limits`, `test_structure_gate_and_data_corner_weights`, `test_corner_priors_equal_heuristic_priors`; 43 tests in `tests/test_arcgp.py` pass). (a, concentration) For $\mathcal{S} \notin \arg\min R$ and $\mathcal{S}^\star \in \arg\min R$ with gap $\gamma > 0$, $\log[w(\mathcal{S})/w(\mathcal{S}^\star)] = \log[\pi(\mathcal{S})/\pi(\mathcal{S}^\star)] - \eta_n n (\gamma + O_P(n^{-1/2})) \to -\infty$ since $\eta_n n \to \infty$ and $\eta_n \sqrt{n}$ stays bounded under the stated rule ($\eta_n n = \sqrt{8 n \log K}$). $\square$

### Proof of Proposition 2 and the per-term information gain

The Stage-2 mixture predictive is $p_{\mathrm{mix}}(y_t \mid \text{past}) = \sum_{\mathcal{S}} w_{t-1}(\mathcal{S}) \, p(y_t \mid \mathcal{S}, \text{past})$ with Bayesian weights ($\beta$ integrated within each structure). Telescoping, $\prod_t p_{\mathrm{mix}}(y_t \mid \text{past}) = \sum_{\mathcal{S}} w_0(\mathcal{S}) \prod_t p(y_t \mid \mathcal{S}, \text{past}) \geq \varepsilon_0 \prod_t p(y_t \mid \mathcal{S}_\perp, \text{past})$, and taking $-\log$ gives the claim. $\square$

*Remark (regret is paid per non-transferred term).* Condition on the sources and a structure with per-term variances $v_e$. For any multiset $A$ of $T$ cells, $K_A = \Phi_A V \Phi_A^\top$ with $V = \bigoplus_e v_e I_{d_e}$, and by Hadamard's inequality $\log\det(I + s_t^{-2} K_A) \leq \sum_j \log(1 + s_t^{-2} v_{e(j)} M_{jj})$ with $M = \Phi_A^\top \Phi_A$. Since $\sum_{j \in e} M_{jj} = \sum_{x \in A} (P_e)_{xx} = T d_e / N$, Jensen's inequality gives $\gamma_T \leq \tfrac12 \sum_e d_e \log(1 + T v_e/(N s_t^2))$. Plugged into the GP-UCB bound $R_T \leq \sqrt{C_1 T \beta_T \gamma_T}$ [@srinivas2010gpucb], terms transferred with small $v_e$ contribute almost nothing, and private terms contribute as in a cold-start additive GP. The bound is loose at $T = 20$; its content is structural.

### Framework propositions

Notation: a question $X$, its unknown outcome $Y$ (the best condition or a yield), and the model's sampling randomness $\xi$, independent of every $Y$. Every model output is a function of $(X, \xi)$.

**Proposition A.1 (self-verified memory carries no outcome information).** A memory $M_t$ admits past questions $X_1, \ldots, X_t$ with model outputs $S_i = f(X_i, \xi_i)$ whenever an admission signal $G_i = g(S_i)$ fires (self-judgement, or agreement of two streams). Then for any new question $X'$, $I(Y'; M_t \mid X', X_1, \ldots, X_t) = 0$, so no predictor that reads $M_t$ has lower Bayes risk for $Y'$ than the best predictor that reads $(X', X_1, \ldots, X_t)$. *Proof.* $M_t$ is a deterministic function of $(X_{1:t}, \xi_{1:t})$, and $\xi$ is independent of all outcomes given the questions; by the data-processing inequality $M_t$ is conditionally independent of $(Y_{1:t}, Y')$. $\square$ The proposition concerns information, not computation: under a finite budget a solution memory can still help by caching reasoning, so its gains should be compared with spending the same compute on fresh samples (Appendix H does so). A measured outcome $Y_i$, by contrast, carries information about $Y'$ whenever the two remain dependent given the questions.

**Proposition A.2 (the design centre of a one-factor-at-a-time table).** Let the candidates be a centre $c$ and one-factor deviations, $d_a$ on factor $a$, $D = \sum_a d_a$ in total, over $m$ factors. The centre shares $m - 1$ levels with every deviation, $D(m - 1)$ in total; a deviation on factor $a$ shares $D(m - 1) - (D - d_a)$. Whenever some other factor is varied ($D > d_a$), the centre is the unique maximiser, so a model-free rule recovers the standard condition. If the authors report that condition as the optimum, the rule answers correctly.

## Corner equivalences

Every heuristic arm is an ARC-GP preset (`arcgp.Corner`, `corner_spec`): source weights in a BLUP limit of one support, a transfer form for the interaction terms, the ridge corrector as Stage 2 in GP form, observations divided by the target maximum, and the harness's tie-break. "Reproduced" counts campaigns whose steps are identical to the recorded arm (maximum absolute difference 0.00 in every cell). Development: T1 12, T2 15, T3 10, T4 37, T5 64 campaigns per arm, 2,588 campaign runs over all arms and both transfer forms. Holdouts: H1 31, H2 66, H2a 33, H3 9 campaigns per arm, 522 campaign runs.

Table: Heuristic arms of the earlier agent as exact corners of ARC-GP, and their reproduction (gated and main-only transfer forms).

| Heuristic arm | ARC-GP corner | Reproduced |
|---|---|---|
| Uniform pooling | pool support, $\pi_I \to 0$: $T = \mathbf{1}\mathbf{1}^\top + \delta I$, weights $1/C$ | all, T1–T5 and H1–H3 |
| Attribute routing (textbook roles; GPT-6.2-Sol, GPT-6-Luna, GLM-4.7 roles; an earlier rule on T2–T3) | support $\{r(f)\}$ per main term, $\pi_0, \pi_I \to 0$, sources scaled by their maximum: weights $1/n_a$ on the $n_a$ sources sharing the target's attribute value; none → pool | all, T1–T5 |
| Flat attributes | all-attribute support, equal $\pi$, nugget limit $\pi_I \to 1$: $T^{-1}k \to k/\pi_I$, weights proportional to the share of matching attributes, floored at $\epsilon$ | all, T1–T5 and H1–H3 |
| Similarity weighting (Tanimoto, DFT, text) | support $\{s^{\circ\gamma}\}$ (Schur power, PSD), nugget limit: weights proportional to $\max(s, \epsilon)^\gamma$; $\gamma$ by hard argmax of the leave-one-out profile correlation | all, T1–T5 and H3 |
| Data-learned routing | hard MAP over {pool} ∪ {route(a)} by the same-minus-different profile-correlation statistic (a method-of-moments estimate of the same covariance model) | all, T1–T5 and H1–H3 |
| Structure gate | per factor $\{\text{proposal}, \text{fallback}\}$, $\eta \to \infty$ Gibbs selection with loss = minus leave-one-out agreement, ties to the proposal | unit test |
| Transfer-form gate | interaction forms main (all private), hybrid (factor-averaged source weights), full (one weight vector for every term, the context-ICM corner); $\eta \to \infty$ Gibbs selection with loss = minus leave-one-out top-5 relative outcome, first-in-order tie-break | forms agree on every campaign |
| Ridge corrector ($\alpha = 10$; one-hot, prior feature and intercept; starts after 2 observations) | Stage-2 GP posterior mean with kernel $\alpha^{-1}(\Phi\Phi^\top + m m^\top)$, unit noise, flat intercept: main-term variances $N/(\alpha L_f)$, interaction variances 0; equal up to an additive constant | all |
| Greedy planner | greedy posterior-mean acquisition | used by every corner |
| Observing $y/\max y_t$ | fixed scale $\beta = 1/\max y_t$ (oracle corner, not deployable) | — |

## Hyperparameters and implementation

Table: ARC-GP settings (v3 preset; frozen before the holdout run).

| Symbol | Meaning | Value |
|---|---|---|
| hypothesis class | additive support lattice over attribute and similarity kernels; remainder: pool, similarity, private | C1 |
| prior over supports | uniform over sizes, uniform within a size; interaction forms 1/2 each | C2 |
| simplex step, $\pi_{\min}$ | grid within a support; floor on $\pi_I$ and on named weights | 0.1, 0.1 |
| $\eta$ (structure) | Gibbs learning rate on the decision loss | $\sqrt{8 \log K / n}$ |
| $\varepsilon_0$ | mass of the cold-start structure | 0.05 |
| cap, prune | structures kept for Stage 2; per-term pruning (v2) | 512, $10^{-2}$ |
| $\beta$ grid | target scale: 21 points, $\log \bar\beta \pm 2.5$, log-normal prior with sd 1 | C4 |
| $\nu^2$, $s_t^2$ | intercept prior variance (raw units); target noise (standardised units) | $10^4$, 0.05 |
| $\eta$ (target) | tempering of the target likelihood | 1 |
| acquisition | EI over the structure × scale mixture; first pick = prior mixture mean | C5 |
| $\rho$ | LLM trust, leave-one-table-out empirical Bayes on a 20-point grid in [0, 0.95]; default 0.25 if degenerate | 0.05 / 0.80 / 0.25 / 0.30 / 0.50 |
| standardisation, imputation | per-campaign sd; additive fit, 10 rounds | — |
| v2 only | per-interaction tail gate: censored-likelihood score at $r = 1.645$; $\varepsilon_1 = 0.01$ | C3 |
| protocol | budgets 20 / 8 (T1–T3 / T4–T5), 10 / 8 / 20 (H1 / H2 / H3); 5 seeds; bootstrap 4,000 | — |

Effective structure counts and learning rates on T1–T5: $K$ = 11,664 / 78,608 / 78,608 / 578 / 33; mean $\eta$ = 2.61 / 2.54 / 3.17 / 1.19 / 0.67; effective sample size of the weights 584 / 5,049 / 2,503 / 164 / 10.3. The implementation is `chemharness/arcgp.py` (numpy and scipy only), with presets `spec`, `v2`, `v2-amls`, `v2-main` and `v3`.

## Holdout protocol and manifest

**Search.** Every folder of the raw and derived data directories and a disk-wide search for tabular files. Only design-level metadata (factor levels, task counts, crossing) of the candidates was inspected; while checking the design, overall outcome summaries (mean, sd, quantiles of the outcome column) of H1 and H2 were printed, with no per-task, per-factor or transfer statistic.

**Tables and preprocessing (frozen).** Constant tasks are dropped from a table for every arm, never targets or sources.
- H1 (`datasets_merck-cn.csv`): task = (electrophile, nucleophile); grid catalyst × base (6 × 8); outcome a bounded ion-count ratio; attributes the two identities; no similarity kernel; budget 10.
- H2 (`datasets_nib-etoh.csv` and `datasets_nib-meoh.csv`): task = (substrate, solvent); grid ligand (23); outcome yield clipped at 0; attributes substrate identity and solvent; budget 8. Leave-one-task-out keeps the sibling in the other solvent as a source.
- H2a: the same data re-cut as task = substrate, grid ligand × solvent, no attributes; budget 10; descriptive only, not in the test family.
- H3 (secondary; `experiment_index.csv` of the direct-arylation data): task = (concentration, temperature); grid base × ligand × solvent (4 × 12 × 4); outcome yield clipped at 0; attributes concentration and temperature (categorical); similarity an RBF on the standardised values with median-distance bandwidth; budget 20.

**Arms.** ARC-GP v3 (primary; no LLM prior, since no role votes exist), v2 (tail gate), v2 with the argmax-log-score gate, the uniform, flat and data-learned corners in gated and main-only forms (similarity corners on H3 only), each also run with the original harness code, RGPE and MTGP (unchanged settings), cold start and random. Route, structure-gate and LLM variants were skipped.

**Metric and rule.** Steps to the first relative response ≥ 0.95 (budget + 1 if never), per-campaign mean over 5 seeds; secondary (declared in advance): mean simple regret over the budget, relative response of the first pick, zero-shot walk. Comparator rule (written before the run): among the corners applicable to every holdout (uniform, flat, data-learned; gated or main-only), the one with the lowest mean rank over T1–T5, ties broken by the mean ratio to the best heuristic. Scores (mean rank / mean ratio): uniform 4.1 / 1.69, uniform main-only 5.3 / 1.88, flat 2.7 / 1.50, flat main-only 3.3 / 1.60, data-learned 2.7 / 1.22, data-learned main-only 2.9 / 1.32; chosen: data-learned (gated). Pass rule: R1 and R2 as in §6.3, Holm family of 35 per primary arm. An earlier diagnostic plan had proposed a stricter criterion, that the CI of the difference to the heuristic exclude +0.5; it holds on H2 but not on H1.

**Manifest.** `runs/results/arcgp/holdout_manifest.txt` lists sha256 hashes of 20 files: the seven `chemharness` modules used (including `arcgp.py`), the three ARC-GP scripts and four sequential-evaluation scripts, `tests/test_arcgp.py`, the development result `dev_v3.json` that fixed the comparator, and the four holdout data files. The development run finished at 22:57:27 and the manifest was written at 22:59:09 on 2026-12-02; the manifest verified after the single run.

**Deviations.** (1) Before the freeze, `head -2` of the H1, H2 (ethanol) and H3 files displayed one outcome value each. (2) The synthetic study that was to choose v2's primary gate was not run; v2 keeps the tail-score gate, and both gates are reported. (3) The LLM variant and the role and structure-gate corners were omitted because no annotations exist.

## Additional ARC-GP results

### The first version and its diagnosis

The first version (preset `spec`) used the hypothesis class {private, pool, route(a), sim}, evidence weights, a 9-point scale grid and a near-optimum-probability acquisition, with checkpoints fixed in advance. All three failed as specified, each after its pre-specified fallback.

Table: First version: checkpoint results (mean steps; lower is better), development tables.

| Configuration | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| main effects only, NOP | 4.67 | 4.40 | 14.60 | 2.41 | 2.92 |
| main effects only, fallback $\pi_{\min} = 0.05$ | 4.92 | 4.53 | 14.60 | 2.41 | 2.95 |
| full model, NOP | 7.00 | 5.80 | 9.70 | 2.38 | 2.92 |
| full model, fallback (LOO score, greedy) | 5.83 | 5.93 | 9.50 | 2.49 | 2.92 |
| textbook-role routing (recorded) | 2.92 | 4.93 | 10.20 | 2.53 | 2.95 |
| RGPE / MTGP | 9.78 / 10.08 | 5.89 / 6.47 | 9.01 / 10.90 | 2.98 / 2.65 | 3.10 / 3.22 |

- *Structure recovery (G1, 3 of 6 checks).* The composite similarity hypothesis out-scored single-attribute routing: log Bayes factors against pooling on the T1 ligand +28.4 (similarity) versus +11.8 (leaving group), T2 additive +28.3 versus +17.5 (halogen), T5 ligand +176.4 versus +112.9 (aryl bromide); the two-attribute support, not in the class, scored +32.2 on the T1 ligand. No bug was found: the evidence matches numerical quadrature to $10^{-6}$ and reproduces an earlier probe.
- *Main-effect transfer (G2).* T1 4.67 against a threshold of 3.5 (−5.12 [−7.4, −2.7] against RGPE, +1.75 [+0.4, +3.3] against textbook routing).
- *Full model (G3).* Interaction terms over-transferred (T1 +2.33, T2 +1.40 over main effects only).
- *Ranked causes* (paired differences on T1 and T2, diagnostic only): (1) the hypothesis class, i.e. one named kernel per term (+1.30 [0.00, +3.07] pooled over 27 targets when the pilot's target model was combined with the spec's source model; zero-shot walk 3.42 → 4.17 on T1); (2) target-side settings (9-point scale grid, NOP) interacting with near-threshold plateaus in 2–3 T1 targets (+0.85 [+0.15, +1.81], sign depending on the prior); quadrature versus MAP, floors, $\eta$, ties, imputation and scale-grid misses all ≈ 0. The scale grid missed the scale of 12 of 63 T5 targets, a coverage defect fixed by the wide grid.

Table: Bulk versus tail: transferring interaction terms (full) versus main effects only, LOSO on completed campaigns, nats per held-out campaign [95% CI]. Log score: Gaussian predictive density of all cells; CSL(r): censored-likelihood score of the region above r standard deviations [@diks2011tails].

| Table, class | Log score | CSL r = 1.0 | CSL r = 1.645 | CSL r = 2.0 |
|---|---|---|---|---|
| T1, single-attribute | +7.3 [−7.1, +18.7] | +2.2 [−3.6, +6.7] | −0.4 [−3.8, +2.2] | −0.6 [−3.6, +1.6] |
| T1, lattice | +6.6 [−13.7, +22.5] | +2.2 [−5.0, +8.1] | −1.1 [−5.3, +2.4] | −1.2 [−4.9, +1.5] |
| T2, single-attribute | **+34.8 [+10.3, +53.9]** | +0.3 [−13.3, +9.5] | −5.8 [−16.7, +0.3] | **−6.4 [−17.1, −0.3]** |
| T2, lattice | **+38.5 [+10.0, +61.2]** | −0.3 [−16.2, +10.6] | −6.5 [−18.5, +0.8] | **−7.1 [−19.0, −0.1]** |
| T3, lattice | +1.6 [−1.9, +4.5] | +0.1 [−2.1, +2.2] | −0.1 [−1.6, +1.2] | −0.1 [−1.3, +1.0] |
| T4, lattice | **+0.27 [+0.05, +0.49]** | +0.08 [−0.03, +0.20] | +0.06 [−0.05, +0.18] | +0.01 [−0.06, +0.09] |

**v2.** Four changes, each justified by a source-side score or the synthetic pilot: C1 the additive lattice (LOSO zero-shot density above the single-attribute class on 9 of 11 main terms, CI above 0 on 3, worst −0.04 nats); C2 the size prior; C3 a per-interaction-term gate $w_e = \sigma(\sum_s \Delta\mathrm{CSL}_e)$ from the tail score at $r = 1.645$; C4 the wide scale grid; and C5 EI. Run once on T1–T5 (development): 3.83 / 4.73 / 12.90 / 2.05 / 2.92. C3 under-transferred on T3 (whole-condition transfer forced on gave 7.70 in a diagnostic). An argmax-log-score gate (`v2-amls`: 3.42 / 5.27 / 9.60 / 2.24 / 2.92) was introduced after that run; because this is a forking path it was not adopted, and both gates are reported.

**Interaction transfer under v3** (posterior probability of transfer, development): T1 ligand × base 0.54, ligand × solvent 0.27, base × solvent 0.75, three-way 0.23; T2 ligand × base 0.53, ligand × additive 0.53, base × additive 0.38, three-way 0.27; T3 activator × base 0.53, activator × solvent 0.70, base × solvent 0.37, three-way 0.96; T4 fluoride × base 0.58. **Main-term structures under v3** (MAP of the Gibbs weights): T1 the support {leaving group, boron reagent, similarity} for the ligand and solvent, with the base private or on the same support; T2 all attributes and similarity for all three factors; T3 the activator pooled or private, base and solvent mostly on all attributes and similarity; T4 all attributes and similarity for both factors on 34 of 37 targets (with the interaction transferred on 31); T5 all attributes and similarity on 64 of 64. With $\eta = \infty$ the selected supports are smaller (T4 route(cyclic) for both factors on 30 of 37 targets; T5 {imidazole, aryl bromide} on 27 of 64).

### Synthetic planted-structure pilot

Table: Synthetic pilot (30 worlds × 12 targets, paired): T1-like crossed 4 × 3 task design plus a nuisance attribute, grid 11 × 7 × 4, main factor planted additive in two attributes, factors 2–3 routed by one attribute, interactions mostly private, budget 20. Differences to the v2 class with NOP, world-bootstrap 95% CI.

| Arm | Steps | Walk | Difference |
|---|---|---|---|
| single-attribute class, NOP | 4.67 | 5.46 | +0.22 [−0.02, +0.50] |
| v2 class (additive lattice, size prior), NOP | 4.45 | 5.26 | 0 |
| v2 class, greedy | 5.00 | 5.26 | +0.55 [+0.38, +0.74] |
| v2 class, EI | **4.13** | 5.26 | **−0.32 [−0.55, −0.07]** |
| oracle supports (weights still inferred), NOP | 4.58 | 5.38 | +0.13 [−0.02, +0.32] |
| hard routing by the correct dominant attributes + ridge corrector | 6.53 | 7.10 | +2.08 [+1.49, +2.68] |

### Source-side value of the LLM prior

Table: Held-out predictive log density gain of the inclusion-tilt prior over $\rho = 0$, summed over main terms, nats per held-out campaign, after $k$ random completed campaigns (40 draws).

| | k = 3 | k = 4 | k = 6 | k = 10 |
|---|---|---|---|---|
| T1, $\rho$ = 0.5 | +0.08 [+0.01, +0.16] | +0.11 [+0.02, +0.19] | +0.18 [+0.09, +0.26] | +0.02 |
| T1, votes moved to the wrong attribute | −0.04 | −0.03 | +0.17 | +0.08 |
| T2, $\rho$ = 0.5 | −0.15 [−0.38, +0.06] | −0.07 | −0.08 | −0.01 |
| T3, $\rho$ = 0.5 | +0.05 | +0.10 [+0.04, +0.16] | +0.12 [+0.06, +0.19] | — |
| T5, $\rho$ = 0.5 | −0.05 | −0.05 | +0.03 | 0.00 |

On T1 the wrong votes help almost as much, because both attributes matter there and any tilt away from pooling helps. Pooled votes (9 per factor): T1 ligand ← leaving group 9/9, base ← boron reagent 9/9, solvent ← boron reagent 8/9; T2 ligand ← halogen 9/9, base "none" 9/9, additive ← ring 7/9; T3 activator "none" 8/9, base ← electronic 8/9, solvent ← steric 6/9; T4 fluoride ← carbon degree 8/9, base split; T5 imidazole C2 5/9, aryl-bromide class 4/9.

### Full holdout results

Table: Holdouts, further arms (mean steps; difference to ARC-GP v3 with 95% CI). H2a re-cuts H2 and is descriptive only.

| Arm | H1 | H2 | H2a (33 × 46) | H3 |
|---|---|---|---|---|
| ARC-GP v3 | 4.94 | 2.83 | 4.73 | 1.33 |
| v2 with argmax-log-score gate | 4.81 (+0.13 [−0.19, +0.52]) | 2.83 | 4.70 | 1.67 |
| uniform, main-only | 5.84 (−0.90 [−1.52, −0.35]) | — | 4.79 | 1.67 |
| flat, main-only | 5.84 (−0.90 [−1.84, +0.00]) | — | — | 1.44 |
| data-learned, main-only | 5.48 (−0.55 [−1.87, +0.77]) | — | — | 1.44 |
| similarity (gated / main-only) | — | — | — | 1.22 / 1.56 |
| RGPE | 6.33 | 3.09 | 5.99 (−1.26 [−2.16, −0.39]) | 2.00 |
| MTGP | 6.61 (−1.68 [−2.90, −0.52]) | 3.36 (−0.53 [−1.05, +0.03]) | 5.55 | 3.22 (−1.89 [−4.11, −0.22]) |
| cold start / random | 9.37 / 9.88 | 6.26 / 5.66 | 8.13 / 8.27 | 13.89 / 17.44 |

Secondary metrics for ARC-GP v3 against RGPE: mean simple regret H1 0.146 / 0.237, H2 0.031 / 0.053, H3 0.009 / 0.015; relative response of the first pick H1 0.62 / 0.54, H2 0.90 / 0.81, H3 0.86 / 0.82. H2a structures: both factors pooled on 31 of 33 targets. H3 structures: all three main factors routed by {concentration, temperature, similarity}.

## Baseline implementations

**RGPE and MTGP.** Exponentiated Hamming kernel on the factor levels (one length-scale per factor), outputs standardised per task, MAP hyperparameters (top-hat 0.01–100 on length-scales, log-normal(0, 1) on signal variance, horseshoe(0.1) on noise), L-BFGS-B with 3 restarts; EI in log space; ties broken by a seeded random order. RGPE follows Feurer et al. [@feurer2018rgpe]: bootstrap over target observations (1,000), ranking loss on ordered pairs, uniform weights below 3 observations, randomised weight dilution (horizon = budget). MTGP is a rank-1 ICM over the target and the 5 sources most correlated with the target's observations (the 5 most central sources while there are fewer than 3 observations), input length-scales fixed per target at the median of the source GPs' MAP values, task covariance and noise re-fitted by MAP after every experiment. Both take their first two picks from the equal-weight mean of the standardised source-GP posterior means. BH had 5 missing source cells over 4 campaigns, imputed for the ICM.

Table: Transfer-BO sensitivity variants (mean steps). Primary settings were fixed before any result.

| Variant | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| RGPE (primary) | 9.78 | 5.89 | 9.01 | 2.98 | 3.10 |
| RGPE without weight dilution | 10.42 | 5.72 | 8.61 | 2.74 | 3.18 |
| MTGP (primary: rank 1, 5 sources) | 10.08 | 6.47 | 10.90 | 2.65 | 3.22 |
| MTGP rank 2 | 11.08 | 6.93 | 10.40 | 2.92 | 3.34 |
| MTGP with 10 sources | 7.83 | 8.73 | 11.90 | 2.62 | 3.23 |
| MTGP with all sources | 8.00 | 8.53 | 11.90 | 3.03 | 3.36 |

**Contextual GP.** TODO(contextual): kernel $k_z \otimes k_x$ on all source and target observations with $k_z = \theta_0 + \sum_a \theta_a G_a + \theta_s G_s$ ($\theta \geq 0$, type-II maximum likelihood) and $k_x$ the exponentiated Hamming kernel; log-EI; first two picks from its own prior.

**Solution-memory baselines (application framework).** *ChemAgent-style memory* keeps the original's admission rule (the same model judges its own answer; only answers judged correct are stored) and stores the question, the chosen option and a one-line rationale; it retrieves by online TF-IDF top-3 instead of Llama-3 embeddings, omits the planning and knowledge memories and the evaluate-and-refine loop, and writes memory online in date order instead of from a development set. *Dual-stream memory, asymmetric* keeps the original's asymmetry: the memory-reading answer stream is verified by a memory-free CoT stream, and an item is stored only if both choose the same option (the original uses a 5% numerical tolerance); it has no program-execution stream (the task has no computable quantity), judge, stopping signal or within-question episodic memory. On SciBench-chem both are run as in Appendix H.

## Transfer-kernel analysis and role annotations

**Hypothesis.** For a condition factor (ligand, base, solvent, additive, activator), the agreement between two substrates' effect profiles is predicted by whether they share the substrate feature tied to the factor's mechanistic role, and not by their overall structural or text similarity.

**Role annotations.** A *textbook role* assigns each factor the elementary step it mainly acts on and the substrate feature that step depends on (ligand → oxidative addition → leaving group). These annotations were written by the authors' LLM assistant from textbook mechanisms, not by a bench chemist. For T1–T3 they were written after those tables had been analysed (post hoc). For T4–T5, the role predictions and the analysis code were hashed (sha256) and time-stamped before any outcome statistic was computed; this pre-registration is internal, not an external registry. *LLM roles* were elicited (majority of 3 samples) from the reaction class, factor names, substrates and a list of candidate attributes, never outcomes: from GPT-6.2-Sol and GPT-6-Luna before the pre-registered analysis, and from GLM-4.7 after it.

**Transfer kernel.** For every factor and pair of campaigns, the outcome is the Pearson agreement of the factor's main-effect profiles. We regress it on (a) sharing the role feature, (b) Tanimoto similarity of Morgan fingerprints of the varying substrates and (c) text similarity of their descriptions, with a campaign bootstrap [@efron1979bootstrap] and a role-label permutation test. Of the nine role-feature tests, three survive a Holm correction: the Suzuki ligand, the Buchwald–Hartwig ligand and the deoxyfluorination base (whose bootstrap CI nevertheless reaches 0).
- **Suzuki.** The ligand's role feature is the electrophile a campaign uses. Ligand agreement rises with a shared leaving group: +0.68 [0.18, 1.19], permutation p = 0.001, with no positive partial association for Tanimoto similarity. For the base, the marginal same-nucleophile effect (+0.73 [0.20, 1.16]) shrinks to +0.38 [−0.47, 1.12] once similarities are controlled, because text similarity encodes the boron species (correlation 0.69); base transfer cannot be attributed to the role.
- **Buchwald–Hartwig.** Ligand follows the halogen (+0.21 [−0.01, 0.46], p = 0.005). The base, whose role feature (the amine) is constant in the table, transfers across all substrates (r = 0.74).
- **Amide coupling.** No similarity predicts single-factor transfer; interactions carry 28–39% of the variance.
- **Pre-registered tables.** The textbook roles fail: 0 of 5 hypotheses pass on C–H arylation and one sub-test on deoxyfluorination. On C–H arylation the ligand transfers along the aryl bromide (oxidative addition, +0.19 [0.13, 0.25]), not along the pre-registered imidazole; GPT-6.2-Sol had pre-registered the aryl-bromide class.

**Who assigns roles correctly?** We count annotated features whose attribute shows a significant marginal agreement gap (attribute permutation, p < 0.05; a test added after the pre-registration). On the nine post-hoc features, textbook roles are supported for 7, GPT-6.2-Sol for 6, GPT-6-Luna for 6 and GLM-4.7 for 6; the LLMs largely restate the textbook roles. On the three pre-registered features the counts are 3, 2, 1 and 1, but no annotator names the attribute with the largest gap. All fail on the Buchwald–Hartwig additive, which follows the halogen rather than the heteroarene.

**Routing under one planner.** On Suzuki, textbook-role routing beat Tanimoto routing by −6.25 [−10.0, −2.9] experiments and text routing by −6.4 [−10.3, −2.8], but not data-learned routing (−0.50 [−1.6, +0.4]); DFT similarity routed per factor reached 4.0 against 10.2 with one weight per source in an earlier run of the planner, so the win is over *global* similarity, not over per-factor routing as such. On Buchwald–Hartwig textbook routing tied with Tanimoto (0.0 [−1.8, +1.5]) and beat uniform transfer (−2.1 [−4.3, −0.4]). On amide coupling and the two pre-registered tables no routing differed from uniform or from Tanimoto (all CIs include 0). These arms are the corner rows of Table 1.

## Application-framework details

### Why memory must store measurements

RxnOptBench v0.2.6 [@ge2026rxnoptbench] has 1,587 multiple-choice questions (after removing biocatalysis tables) from 235 papers published 2025-01 to 2026-03; the task is to choose the highest-yield condition set. On a fixed subset of 503 questions (455 answered by every model), seven models whose identity we verified score GLM-4.5-Air 0.374, GLM-4.5 0.409 [@glm2025glm45], GLM-4.7 0.400, DeepSeek-V4-Pro 0.400 [@deepseek2026v4], GLM-5.3 (thinking) 0.398, GLM-5.3-Flash (thinking) 0.429 [@zhipu2026glmdocs] and DeepSeek-V4.1-Flash 0.411 [@deepseek2026apidocs] (random 0.303): 5.5 points over 15 months of releases, with per-model 95% CIs of about ±4.5 points. Four GPT models reached through a relay whose served identity we cannot verify [@openai2026gptrelay] score 0.431–0.470. Across all eleven, 22.6% of questions are wrong for every model (0.3% expected under independence), and two models that are both wrong choose the same wrong option 63% of the time (chance 41%). On the 549 all-varying questions a model-free design-centre rule (Proposition A.2) scores 0.337 with random tie-breaks against 0.362 for the best LLM (random 0.177); LLM accuracy is 0.50–0.59 when the model picks the centre and 0.15–0.27 otherwise, and across four LLMs the accuracy ranking equals the centre-recovery ranking. Shuffling options changes DeepSeek-V4.1-Flash's choice on 37% of questions [@zheng2024robust; @pezeshkpour2023order].

### Static condition selection

Table: RxnOptBench precedent subsets: accuracy on single-varying / all-varying questions (random 0.366 / 0.172; GPT rows use the 831 / 303 questions with parsed outputs), and DSD's gain over precedents in the prompt and over the model-free rule (points, paired paper-clustered 95% CIs). The model-free rule applies the level rule or the design centre with random tie-breaks and guesses uniformly where the rule is undefined (expected accuracy).

| Backbone | No precedents | In prompt | Model-free rule | **DSD** | DSD − in prompt | DSD − model-free rule |
|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | 0.455 / 0.403 | 0.592 / 0.371 | 0.604 / 0.387 | **0.649 / 0.426** | +5.8 [3.2, 8.2] / +5.5 [0.3, 10.4] | +4.5 [2.4, 6.9] / +3.8 [−0.2, 8.0] |
| GLM-4.7 | 0.434 / 0.323 | 0.573 / 0.316 | 0.604 / 0.387 | **0.629 / 0.397** | +5.6 [2.8, 8.6] / +8.1 [1.8, 14.5] | +2.5 [0.6, 4.7] / +0.9 [−3.7, 5.6] |
| GLM-4.5-Air | 0.446 / 0.310 | 0.439 / 0.248 | 0.604 / 0.387 | **0.633 / 0.394** | +19.4 [14.6, 24.6] / +14.5 [8.1, 21.3] | +2.9 [1.0, 4.7] / +0.6 [−3.7, 4.9] |
| GPT-6-Luna | 0.480 / 0.396 | 0.538 / 0.307 | 0.604 / 0.386 | **0.647 / 0.413** | +11.0 [7.2, 14.6] / +10.6 [4.5, 16.7] | +4.4 [2.7, 6.1] / +2.6 [−2.5, 7.7] |
| GPT-6.2-Sol (frontier) | 0.521 / 0.403 | 0.643 / 0.386 | 0.609 / 0.384 | **0.668 / 0.439** | +2.5 [−0.2, 5.2] / +5.3 [0.0, 10.1] | +5.9 [3.8, 8.1] / +5.5 [0.8, 10.3] |

The LLM's prior, which breaks the rule's ties and answers where it is undefined, adds 2.5–5.9 points on single-varying questions (significant on every backbone) and 0.6–5.5 on all-varying ones (significant only for GPT-6.2-Sol). Precedents in the prompt help only the stronger models and hurt GLM-4.5-Air, which anchors on the option nearest the best precedent. *Leakage control:* 112 questions contain a precedent row identical to a candidate; excluding them leaves every gain unchanged (Flash +4.7 / +7.3, GLM-4.5-Air +19.6 / +16.1). *Ablations:* raw strings instead of identity resolution lower the centre rule (first-option tie-breaks) from 0.357 to 0.337; an additive residual correction on precedents is neutral.

### Measurements in the prompt versus solution memories

Papers are streamed in publication order; solution memory is written after each question and retrieved by TF-IDF top-3. A cross-question memory of measurements does not help here because papers rarely share conditions (Appendix I).

Table: Solution memories versus DSD on the precedent stream (GLM-4.5-Air): accuracy on single- and all-varying questions and LLM calls per question.

| Arm | Single | All | Calls / q |
|---|---|---|---|
| precedents in prompt | 0.434 | 0.255 | 1 |
| self-consistency @3 | 0.444 | 0.252 | 3 |
| one CoT stream, no memory | 0.516 | 0.274 | 1 |
| ChemAgent-style memory (self-judged admission) | 0.514 | 0.271 | 2 |
| same pipeline, admit everything | 0.514 | 0.261 | 2 |
| dual-stream agreement memory (symmetric) | 0.509 | 0.242 | 3 |
| dual-stream memory, asymmetric (as in the original) | 0.532 | 0.303 | 2 |
| oracle solution memory (admits only correct answers) | 0.532 | 0.316 | 1.5 |
| **DSD** | **0.633** | **0.394** | 2 |

On GLM-4.5-Air the memory arms gain 5–6 points over the prompt baseline, but not from what they store: self-judged admission equals admitting everything (+0.3 [−1.7, +2.3]) although more than half of the admitted solutions are wrong; one CoT call without memory reproduces the gain (ChemAgent − CoT: −0.3 [−4.2, +3.7]); gold-verified admission adds only +2.8 [+0.3, +5.2]; and the learning curve is flat while the memory triples in size. On GPT-6-Luna over all 1,160 questions, DSD reaches 0.584; the five solution memories reach 0.471–0.493, one CoT call 0.510 and precedents in the prompt 0.482; DSD leads every memory by 9.1–11.3 points (asymmetric dual-stream: +9.7 [+6.0, +13.6]) with CIs excluding 0 on both subsets, and the memories raise utility by 2.4–3.7 points but not accuracy. On GLM-4.7, full stream, solution memory beats one CoT call (ChemAgent − CoT: +5.0 [+1.5, +8.5]), DSD's accuracy lead over the five memories shrinks to 0.8–3.3 points with every CI including 0, and the memories have higher utility (+2.4 to +2.7). Admission still does not matter (ChemAgent − admit everything: +0.7 [−1.0, +2.4]; oracle − ChemAgent: +0.7 [−1.7, +3.2]). DSD still beats precedents in the prompt (+6.3 [+3.4, +9.2]) and CoT (+6.5 [+3.3, +9.7]).

### SciBench-chem: verified structure as a second view

The LLM writes a typed, unit-annotated solution structure, executed in a sandbox with CODATA constants [@mohr2025codata], IUPAC atomic weights [@prohaska2022atomic], pint units [@grecco2026pint] and SciPy operators [@virtanen2020scipy], with exact checks of dimensions, a pV-work sign convention and magnitude. A direct CoT [@wei2022cot] answer is the second view: if the two agree within 5% the value is returned (2 calls); otherwise a second structure and a second CoT sample are drawn and a majority vote decides. All design choices were frozen on 43 disjoint development items, and every LLM call counts, cache hits included.

Table: SciBench-chem accuracy (%) on the 229-item version and LLM calls per item; mean of 3 runs on GPT-6-Luna (dual-stream: 2) and 2 runs on GPT-6-Sol.

| Method | GPT-6-Luna | GPT-6-Sol | Calls / item |
|---|---|---|---|
| direct CoT | 77.4 | 80.8 | 1 |
| self-consistency @3 | 79.0 | 80.3 | 3 |
| dual-stream memory | 79.9 | — | 2 |
| ChemAgent-style memory | 77.9 | 80.3 | 3 |
| ChemAgent, dev-seeded library | 77.3 | — | 3 |
| **structure as second view (ours)** | **81.7** | **82.8** | **2.3 / 2.2** |

On GPT-6-Luna the method beats direct CoT by +4.2 [+1.5, +7.1], SC@3 by +2.6 [+0.3, +5.2], ChemAgent-style memory by +3.8 [+0.9, +7.0] and the dev-seeded ChemAgent by +4.4 [+1.9, +7.0], and it is ahead in all 9 run pairs against each; against dual-stream memory, which uses 2 calls, the gain is +1.7 [−1.3, +4.7] (6/6 run pairs positive). On GPT-6-Sol it beats SC@3 by +2.4 [+0.2, +4.8], ChemAgent by +2.4 [−0.4, +5.5] and direct by +2.0 [+0.0, +4.1]. On a one-in-four subset with frontier GPT-6.2-Sol there is no gain (83.9 vs 83.9, n = 56). The gain comes from a second view that executes the model's own structure, with escalation on disagreement (sign errors fall from 5 to 1 per run), not from memory (a dev-verified equation-template memory adds nothing; ChemAgent's memory adds +0.4 over direct) and not from trusted values (values taken from the model give the same 78.3). About 12% of items are answered wrongly by both views in the same way (textbook conventions and gold-label noise), which no method that re-uses only the model's own knowledge can fix (Proposition A.1). Removing the LLM's structure leaves 1.7% accuracy.

### LLM structural roles tested on information-bound tasks

Table: Structural roles in which the LLM never states a yield, the setting, and the finding.

| Role | Setting | Finding |
|---|---|---|
| similarity between measured and candidate levels | 262 single-varying questions where the level rule is silent | LLM similarity correlates with fingerprints (Spearman 0.80 / 0.63); transferring measured yields along either one *hurts* (−8.0 points vs DSD on these questions) |
| which row is the standard condition | 310 all-varying precedent questions | agrees with the design centre on 75% of unique-centre questions; inside ties no better than the value prior (0.25–0.28 vs an oracle 0.67) |
| identity merging (abbreviations, synonyms) | all subsets | proposes merges on 54% of questions; merges that change a decision are mostly wrong (same reagent, different loading) |
| interacting factor pairs | 3 HTE tables, 1–4 source campaigns | −0.75 [−1.2, −0.3] experiments on Suzuki, but misjudges the interaction order on amide coupling; pooled: 0 |
| most important factor for a first batch | cold start | wrong on Buchwald–Hartwig (ligand vs additive); no better than a D-optimal batch |
| per-factor routing | 3 HTE tables, few sources | only DeepSeek-V4-Pro beats a flat-attribute prior, and its routing equals the textbook routing |
| per-condition values | Suzuki, sequential | 17.5–20.5 experiments to reach 95%, against 15.3 for random |

## Negative results

1. **Cross-paper residual memory of measurements.** Δacc between −1.3 and +1.4 points across 48 configurations; every CI includes 0.
2. **Alternative elicitation.** Pairwise HodgeRank [@jiang2011hodgerank] / Bradley–Terry [@bradley1952rank]: no gain at 7–10× the tokens; reference-anchored contrasts: −10.1 points; reasoning mode: no gain.
3. **Exact verification for structure elucidation.** On MolQuest [@han2026molquest] (70 real-data items, DeepSeek-V4.1-Flash), exact spectral constraints (formula, symmetry bounds on distinct carbon environments, ¹H integration packing) are sound on 95.7% of gold structures, and 62% of wrong answers violate one. Filtering 8 samples lifts accuracy from 24.3% to 38.6%, but LLM self-ranking of the same samples gives the same, and recall (the right structure appears among 8 samples only 51% of the time) bounds both.
4. **The first ARC-GP version** failed all three of its pre-specified checkpoints (Appendix E).
5. **Selection by leave-one-out log score** instead of the evidence (the first version's fallback) made T1 worse (6.08 versus 4.67 with main effects only).
6. **Decision-focused weights on the holdouts** did not differ from evidence weights (§6.3).

## Code and reports

Code (`chemharness/arcgp.py`, `tests/test_arcgp.py`, `scripts/arcgp/`), the per-experiment reports (`runs/results/arcgp/`, `runs/results/mech_role/`, `runs/results/baselines/`, `runs/results/scibench_harness/`), the role annotations, the pre-registration files with their hashes and the holdout manifest are provided as supplementary material.

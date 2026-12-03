# Similar in Description, Not in Effect: Why Language Models Fail at Reaction-Condition Selection, and Learning Relatedness in Effect Space

*Draft v8 — 2026-12-03. Code: `chemharness/arcgp.py`, `chemharness/arcgp_static.py`, `scripts/similarity/`, `scripts/test_L/`, `scripts/a3/`, `scripts/holdout_v2/`; results: `runs/results/similarity/`, `runs/results/test_L/`, `runs/results/a3/`, `runs/results/arcgp/`, `runs/results/holdout_v2/`, `runs/results/heldout_pooled/`.*

## Abstract

Language-model agents are increasingly asked to choose reaction conditions — catalyst, ligand, base, solvent — for new substrates. They reuse knowledge by similarity in description space: what the model has read, what a retriever finds near the question, how alike two systems look. We show that on condition selection this amounts to recall rather than inference. On 1,160 questions from 235 papers, three LLMs do well on questions that other LLMs also know. On questions that no other LLM answers without data, they score at chance (0.24 against 0.25) even when shown the measured rows that bear on the answer, while a structured reading of the same rows scores 0.43–0.45. We argue that the cause is a mismatch of spaces: whether two reactions are related for a condition depends on the few features that condition acts on. On five reaction tables, how alike two substrates look — by fingerprint, name or attributes — predicts only weakly how alike they respond to conditions (Spearman 0.23–0.27). We therefore learn relatedness in effect space. ARC-GP models the condition grid by its ANOVA terms and learns from measurements which substrate features each effect depends on. This structure is identifiable from completed campaigns, a single similarity provably pays a cost when effects depend on different features, and an LLM may propose structure but never supplies values. On questions built from five held-out tables, LLMs given the most similar cases copy them: they are right on 71–84% of questions where the nearest case carries over and on 3–8% of the two thirds where it does not, against 38% for ARC-GP (pre-registered; ARC-GP's overall lead of 6–9 points is not significant after correction). In sequential optimisation ARC-GP needs 0.9–1.6 fewer experiments than similarity-based transfer.

## 1. Introduction

Optimising a reaction for a new substrate means choosing among combinations of discrete conditions with a handful of experiments. Two kinds of prior knowledge are available: *completed campaigns* that screened the same condition grid on related substrates [@perera2018platform; @ahneman2018predicting; @wang2024bandit], and *published tables* that report measured rows of similar screens [@ge2026rxnoptbench]. Language-model agents are now routinely asked to make this choice [@bran2024chemcrow; @boiko2023coscientist; @tang2025chemagent], and benchmarks of such questions drawn from recent papers now exist [@ge2026rxnoptbench].

**Existing approaches reuse knowledge by similarity in description space.** An LLM answers from associations learned over text [@schwaller2021yields]; retrieval-augmented generation and agent memories add the documents or solved problems closest to the question in a text or embedding space [@lewis2020rag; @tang2025chemagent]; transfer Bayesian optimisation weights past campaigns by one task-level relatedness [@feurer2018rgpe; @swersky2013multitask]. In each case relatedness is a single number computed from how systems are *described* — their names, their text, their fingerprints — and every part of the description counts alike.

**The problem: in chemistry, relatedness lives in a different space.** Two substrates are related for a given condition when that condition acts on them in the same way, which is decided by the few features the condition's mechanistic step touches: in a Suzuki–Miyaura coupling the ligand acts mainly on oxidative addition and the base on transmetalation, so the ligand's effect follows the leaving group and the base's follows the boron reagent, whatever the rest of the molecule looks like. Description similarity weights these features no more than any other part of the name. We find that current models fail exactly where this matters (§3): LLMs are accurate on questions whose answer they already know, but when they do not, reading the measured rows leaves them at chance, while a reading of the same rows as separable condition effects recovers the answer on nearly half of these questions. Retrieving even oracle-correct solutions of similar questions does not close the gap, because the information lies in the question's own measurements.

**Our approach: learn relatedness in effect space.** We model a condition grid by the ANOVA terms of its factors and give each term a task covariance that mixes universal, attribute-match, description-similarity and campaign-specific kernels; the learned weights say which features decide how an effect transfers (§4). The structure is identifiable from completed campaigns before any target experiment, because the levels of a factor act as replicates of its covariance (Theorem 1), and any model that uses one similarity for every condition pays a provable cost when conditions depend on different features (Proposition 1). ARC-GP learns the structure with a generalised-Bayes posterior on decision loss (§5). What it stores is not cases but effects — which are universal and which features they depend on — admitted only from measurements and recalled by the features that matter, so the store stays correct and is used efficiently. An LLM may propose which feature an effect depends on, but never supplies values. With no completed campaigns ARC-GP reduces to the separable reading of the measured rows used in §3, and hand-designed transfer rules and the contextual GP are other special cases, so one model runs every task.

**Contributions.**
1. *A diagnosis* (§3): on RxnOptBench, LLM accuracy is governed by familiarity — whether other LLMs already know the answer — not by the information in the question; on unfamiliar questions three LLMs given the measurements perform at chance. Description similarity is a weak proxy for effect similarity (Spearman 0.23–0.27 on five tables), consistent with the failure of recall and retrieval; the relatedness ARC-GP learns from measurements does better.
2. *A model and its theory* (§4–5): an identifiable class of structured multi-task GPs that learns relatedness in effect space, and the proved cost of transferring with one similarity.
3. *Evidence beyond the benchmark* (§6), on five held-out tables built from public high-throughput data:
   - LLMs given retrieved similar cases fail where similarity misleads (3–8% against 38% for ARC-GP; their overall gap of 6–9 points is not significant after correction);
   - in sequential optimisation ARC-GP needs 0.9–1.6 fewer experiments than similarity-based transfer and pooling.

## 2. Related work

- **LLMs, retrieval and memory in chemistry.** Tool-using and autonomous agents [@bran2024chemcrow; @boiko2023coscientist], LLM surrogates and priors in BO [@liu2024llambo; @hvarfner2022pibo; @han2025chembomas; @rankovic2026gollum; @tang2026sciselect], retrieval-augmented generation [@lewis2020rag] and self-improving memories [@ouyang2026reasoningbank; @zhang2026ace; @wang2025awm; @wei2025evomemory; @zhang2026memevolve; @suzgun2026cheatsheet; @liu2026trenchcoat], in chemistry ChemAgent [@tang2025chemagent] and a dual-stream memory system [@anonymous2026chemharness], retrieve by proximity in text or embedding space; MEMIG [@jang2026memig] stores oracle-measured effects. We ask what such recall and retrieval can supply, and replace the retrieval metric by a learned one.
- **Transfer and multi-task BO.** ICM and LMC [@bonilla2007multitask; @alvarez2012kernels] and multi-task BO [@swersky2013multitask; @taylor2023mtbo] learn a free coregionalisation; RGPE [@feurer2018rgpe] weights source GPs by ranking loss; meta-learned priors [@perrone2018ablr; @wistuba2021fsbo; @wang2024hyperbo] need many i.i.d. tasks, whereas reaction tables have 9–66.
- **Contextual, categorical and additive GPs.** Task-feature kernels [@bonilla2007kernel] and contextual GP bandits [@krause2011contextual] use one context kernel for the whole response. Exchangeable categorical kernels [@oh2019combo; @ru2020cocabo] fall under Lemma 1; additive and ANOVA kernels [@duvenaud2011additive; @durrande2013anova; @kandasamy2015addbo; @lu2022oak] decompose one task, whereas we give each component its own coregionalisation. Structure search [@duvenaud2013structure; @gardner2017additive] averages input-side structures; ours are task-side and weighted by generalised Bayes [@bissiri2016general].

## 3. Diagnosis: language models recall, they do not read

**Setting.** RxnOptBench v0.2.6 [@ge2026rxnoptbench] asks, for a reaction from a 2025 condition-screening table, which of 2–10 candidate conditions gives the best outcome. We use its precedent questions: 850 single-factor questions (199 papers), in which the candidates differ in one condition, and 310 all-factor questions (182 papers). Each question shows 2–5 rows of the same table that were already measured. The rows carry information about the answer: comparing rows that differ in one condition gives that condition's effect, so the rows can be read as separable main effects. The *separable reading* does exactly this, with no LLM and no other data (§5, $C = 0$). We query three backbones, GLM-4.5-Air, GLM-4.7 and GPT-6-Luna, with the benchmark's prompt, with and without the rows.

**Familiarity, not information, decides LLM accuracy.** We ask whether an LLM answers a question by reading it or by recalling the answer. A question is *familiar* to a backbone if at least three of the four *other* LLMs among DeepSeek-Flash, GLM-4.5-Air, GLM-4.7, GPT-6.2-Sol and GPT-6-Luna answer it correctly without any rows, and *unfamiliar* if none does. The backbone's own answers never define its stratum. This test was pre-registered before any stratified number was computed (Appendix D).

@@FIG fig_familiarity.png|Figure 1. Accuracy on RxnOptBench questions that other LLMs answer correctly without data (familiar) or not at all (unfamiliar), for three LLMs shown the measured rows and for the separable reading of the same rows, which uses no LLM. Dashed: chance. Pre-registered strata; n = 381–413 familiar and 315–338 unfamiliar questions per backbone (Appendix D).@@

Figure 1 shows that accuracy depends on familiarity:
- **Familiar questions.** LLMs are right without any rows (0.67–0.83), as often as the separable reading or more. Adding the rows does not help, and lowers accuracy on GLM-4.5-Air and GPT-6-Luna (0.67 → 0.54 and 0.83 → 0.74).
- **Unfamiliar questions.** Shown the rows that decide the answer, all three LLMs score at chance (0.24 against 0.25). The separable reading of the same rows scores 0.43–0.45, a lead of 18–21 points with every CI excluding 0.
- **The familiarity gap.** The pre-registered test compares the LLM's gap between familiar and unfamiliar questions with the separable reading's gap. The LLM's gap is larger:
  - by +25.8 [+19.0, +32.9] points on GLM-4.7 and +25.4 [+18.1, +32.8] on GPT-6-Luna (Holm p < 0.001);
  - by +6.5 [−3.8, +16.9] on GLM-4.5-Air;
  - by 19–39 points on all three backbones on single-factor questions.

On these questions, therefore, an LLM is right when it already knows the answer and does not extract the answer from measurements when it does not.

**Retrieval of similar solved questions does not fix it.** Agent memories add the solved questions closest to the new one [@tang2025chemagent]. Table 1 adds them to the prompt: the top three by TF-IDF, either the model's own judged solutions or, as an upper bound, only correct ones.

Table: Static condition selection, accuracy on single-factor / all-factor questions. Last row: separable reading minus oracle retrieval, single-factor, points [95% paired paper-clustered CI].

| Arm (same LLM) | GLM-4.5-Air | GLM-4.7 | GPT-6-Luna |
|---|---|---|---|
| no measured rows | 0.446 / 0.310 | 0.436 / 0.326 | 0.486 / 0.390 |
| measured rows in the prompt | 0.434 / 0.255 | 0.580 / 0.300 | 0.545 / 0.310 |
| + own solutions retrieved (ChemAgent-style) | 0.514 / 0.271 | 0.615 / 0.384 | 0.560 / 0.271 |
| + correct solutions only (oracle retrieval) | 0.532 / 0.316 | 0.622 / 0.390 | 0.553 / 0.300 |
| **separable reading** (ARC-GP, $C = 0$) | **0.633 / 0.394** | **0.629 / 0.400** | **0.647 / 0.410** |
| separable − oracle retrieval | +10.1 [+5.5, +14.7] | +0.7 [−2.9, +4.1] | +9.4 [+5.9, +13.0] |

- Retrieval adds 1.5–8 points, and whether the stored answers are right barely matters: oracle minus self-judged admission is −0.7 to +1.8 points, with every CI including 0.
- When the retrieved neighbour's answer is among the options, the LLM picks it 79–93% of the time if it is right and 40–57% if it is wrong, against 29–40% by chance (Appendix D). Such neighbours are rare (5% of questions), because a similar question from another paper rarely shares the table that decides the answer.
- Even oracle retrieval stays 9–10 points behind the separable reading on two of three backbones.
- The frontier GPT-6.2-Sol trails the separable reading by 2.5 / 5.3 points (Appendix H).
- Four frozen LLMs miss 35% of questions together, against 13% if their errors were independent.

**Why: description similarity is not effect similarity.** Recall and retrieval rank knowledge by closeness in description space. Whether two reactions are related *for a condition* is a property of effect space: do they respond to the conditions in the same way?

On the five held-out tables of §6, we correlate, over pairs of substrates, each description similarity with the correlation of the two substrates' responses across the condition grid. This test was pre-registered (Appendix E).

Description similarity explains little:
- The mean Spearman correlation, per target substrate, is 0.23 for fingerprint Tanimoto, 0.27 for text similarity of the components and 0.27 for the number of matching attributes. These are above 0 but far from 1.
- On the Chan–Lam table, text similarity of the reactants is unrelated to effect similarity (0.03), while four substrate attributes reach 0.25.

The relatedness ARC-GP learns from completed campaigns does better on held-out substrates:
- 0.34 on average, and 0.36 for its shared-structure special case.
- The gain comes from the three tables that describe tasks by more than component identity (H3, K, C). On H1 and H2, whose only context is identity, it ties.

Where effects can be measured, they show the structure that description similarity ignores (Appendix E). Main terms carry 0.64 of the effect variance on six multi-factor tables and 0.75 of its reproducible part. Their dependence on the substrate is 0.27 universal, 0.33 tied to one to three attributes, 0.16 tied to fingerprint similarity and 0.24 specific to the campaign. In 10 of 15 main terms with a similarity kernel, a few attributes beat overall similarity. These are the regularities a model must learn in order to transfer by effect rather than by description.

## 4. Problem formulation

**Setting.** A *campaign* $c$ measures a response $y_c(x)$ (yield) on a categorical full-factorial grid $\mathcal{X} = \prod_{f=1}^{m} [L_f]$ of $N$ cells and has a context $z_c$: categorical substrate attributes (e.g. leaving group, boron reagent) and optionally a similarity, here a Morgan-fingerprint Tanimoto kernel [@rogers2010ecfp; @landrum2026rdkit] or an RBF on descriptors. In the *sequential* task, $C$ completed campaigns are given and cells of a new target campaign are chosen one at a time; the metric is the number of evaluations until a cell within 95% of the target's maximum is found (budget $B$; $B + 1$ if never). In the *static* task (§3), a question shows 2–5 measured rows of one published table and asks for the best of 2–10 candidate cells; no campaign of the table is complete.

**ANOVA terms.** With orthonormal Helmert contrasts, a term $e \subseteq [m]$ (a main effect, a pair, or the remainder) has basis $\Phi_e$, $d_e = \prod_{f \in e}(L_f - 1)$ columns and projector $P_e = \Phi_e \Phi_e^\top$; the $P_e$ are orthogonal and sum to $I - \mathbf{1}\mathbf{1}^\top/N$. A response is *separable* to the degree that its main terms carry its variance.

**Model class.** By Lemma 1 (standard; Appendix A), every kernel on campaigns × cells that is invariant to relabelling levels within factors is $k((c,x),(c',x')) = \sum_e K^{(e)}(c,c') P_e(x,x')$ with PSD $K^{(e)}$. With unit-diagonal context kernels — universal $G_0 = \mathbf{1}\mathbf{1}^\top$, attribute match $G_a(c,c') = [a(c) = a(c')]$, similarity $G_s$ and campaign-specific $G_I = I$ — we write

$K^{(e)} = s_e^2 \big( \pi_{e,0} G_0 + \sum_{b \in S_e} \pi_{e,b} G_b + \pi_{e,I} I \big)$,

with support $S_e$ and weights $\pi_e$ on a simplex grid (step 0.1, every weight in $S_e \cup \{I\}$ at least 0.1). The parameters answer the scientific question directly: separability is the share of variance in main terms; $\pi_e$ says how much of term $e$ is universal, tied to a few attributes, to overall similarity or specific to the campaign; and whether different terms have different supports says whether one similarity could serve all conditions. ICM is $K^{(e)} = \lambda_e B$ with one $B$ for all terms; a contextual GP ties one learned context kernel across all terms.

**Identifiability.** Let $B_e \in \mathbb{R}^{C \times d_e}$ hold the standardised campaigns' term-$e$ coordinates. Given a structure, its $d_e$ columns are i.i.d. $\mathcal{N}(0, K^{(e)}_{SS})$: the levels of a factor are replicates of its task covariance.

**Theorem 1.** Fix a term with $d = d_e$ and $C$ campaigns whose columns are i.i.d. $\mathcal{N}_C(0, s_\star^2 T_{\pi^\star})$, $T_\pi = \sum_b \pi_b G_b[S,S]$, for weights $\pi^\star$ of support $S^\star$ on a finite grid $\Pi$, and assume (A3): the source blocks of the dictionary kernels are linearly independent.
- (i) $(S, s^2, \pi) \mapsto s^2 T_\pi$ is injective, so $S^\star$, $\pi^\star$ and, for every new context, the kriging weights and residual variance are determined by the campaigns' law, with no target observation.
- (ii) Let $\Delta_e > 0$ be the smallest scale-profiled KL divergence from $T_{\pi^\star}$ to a node of another support. For an absolute constant $c$ and $d \geq d_0 = (2/\Delta_e) \log(|\Pi_{S^\star}| (1 - p(S^\star))/p(S^\star))$, $P(p(S^\star \mid B_e) < 1/2) \leq 2 |\Pi| \exp(-c \, d \min(\epsilon, \epsilon^2))$, $\epsilon = \min(1/2, \Delta_e/(3C))$.
- (iii) Free target–source covariances (ICM, LMC, RGPE-type weights) do not enter the sources' likelihood, so before target data their posterior is their prior.

Evidence grows linearly in $d_e$: an 11-level ligand ($d = 10$) can be identified from 11 campaigns, a 3-level base ($d = 2$) cannot; (i) is classical [@anderson1973covariance].

**Why one similarity fails.** Recall and similarity retrieval, RGPE, similarity weighting and a noiseless contextual GP all apply one weight vector over past campaigns to every term.

**Corollary 1 (one weight vector for two terms).** Let terms $e, e'$ have true kriging weights $w^\star_e \neq w^\star_{e'}$ and a model use one weight vector $w$ for both. For one of the two terms $\Vert w - w^\star_e \Vert \geq \Vert w^\star_e - w^\star_{e'} \Vert / 2$, so the expected squared error of its transferred mean is at least $d_e \lambda_{\min}(\Sigma^\star_{SS}) \Vert w^\star_e - w^\star_{e'} \Vert^2 / 4$; per-term evidence weights are consistent for both (Theorem 1).

**Definition 1 (heterogeneity).** Let each term's covariance be, up to scale, in $\mathcal{T} = \{\rho G_\phi + (1 - \rho) I\}$ with direction $G_\phi = \phi_0 G_0 + \sum_{b \in S} \phi_b G_b$; let $R_e(T)$ be the expected log-score deficit (per contrast column, scale profiled out) of predicting a held-out campaign's term-$e$ column from the others under $T$, and $\omega_e$ the variance shares. The shared class $\mathcal{S}$ uses one $\phi$ for all main terms, with any per-term share and scale: $\mathrm{Het} = \min_\phi \sum_e \omega_e \min_\rho R_e(\rho G_\phi + (1-\rho) I)$.

**Proposition 1 (when sharing must cost).** (a) Every model in $\mathcal{S}$ has excess zero-shot log-score risk over the per-term model of at least Het, and $\omega$-weighted excess squared error of its transferred means, in units of the Bayes risk, of at least $2\,\mathrm{Het}$. (b) Under (A3), $\mathrm{Het} > 0$ once two transferring terms differ in support or weights. (c) The contextual GP lies in $\mathcal{S}$.

The cost therefore has two parts with different remedies. Transferring by *whole-system* similarity instead of the features an effect depends on is a misspecified direction that more campaigns of the same kind do not correct when similarity is continuous (Appendix E, synthetic). Using *one* learned feature structure for all conditions costs only Het, which is zero when conditions share their features and must be estimated from the data. Finally, a memory of a model's own verified solutions has zero conditional mutual information with outcomes given the model (Proposition A.1), so retrieval of solutions can denoise a model but not supply the table's measurements.

## 5. Method: ARC-GP

@@FIG fig_arcgp.png|Figure 2. ARC-GP: the grid is split into ANOVA terms; each term picks a support from the additive lattice of context kernels; Gibbs weights on the leave-one-source-out decision loss weight the structures before any target data; target observations re-weight them, and EI is averaged over the mixture. Hand-designed transfer rules, the contextual GP and the static selector are special cases of the same model.@@

**Support lattice.** Term $e$'s hypotheses are private ($\{I\}$), pool ($\{0, I\}$) and every additive support $\{0\} \cup S \cup \{I\}$, $\emptyset \neq S \subseteq \mathcal{D}$ (at most 32), with a prior uniform over support sizes and within a size [@scott2010multiplicity].

**Source-side evidence in closed form.** Integrating the Jeffreys scale exactly, node $\pi$ of support $S$ has log evidence $\ell(e,S,\pi) = -\tfrac{d_e}{2} \log\det T_\pi - \tfrac{C d_e}{2} \log \operatorname{tr}(T_\pi^{-1} W_e) + \mathrm{const}$ with $W_e = B_e B_e^\top$. Per node the target's kriging weights are $w_\pi = T_\pi^{-1} k_\pi$ ($k_\pi = \sum_b \pi_b G_b[S,t]$, known from the target's context) and its residual variance per contrast is $v_\pi = \hat s_\pi^2 (1 - k_\pi^\top w_\pi)$, averaged over nodes with weights $\propto e^{\ell}$. A structure $\mathcal{S} = (S_e)_e$ gives the target the zero-shot prior $\mathcal{N}(\sum_e P_e Y^\top \bar w_{S_e}, \sum_e \bar v_{S_e} P_e)$; nothing is fitted by optimisation.

**Decision-focused weights.** Evidence scores whole tables, while the task rewards the top of the ranking, and the two can disagree: on T2, transferring the interaction terms raises the leave-one-source-out (LOSO) log score by +34.8 [+10.3, +53.9] nats per held-out campaign but lowers the censored-likelihood score [@diks2011tails] above two standard deviations by −6.4 [−17.1, −0.3]. A structure assigns every main term a support and every interaction term a transfer form (private or transferred). For each source $s$ we refit on the others, rank $s$'s cells by $\mathcal{S}$'s zero-shot mean and let $\mathrm{walk}_s(\mathcal{S})$ be the expected position of the first cell within 95% of $s$'s maximum (capped at $B + 1$). With $L_{\mathrm{dec}}(\mathcal{S}) = \sum_s (\mathrm{walk}_s(\mathcal{S}) - 1)/B$, a sum of $n = C$ losses in $[0, 1]$,

$w(\mathcal{S}) \propto \pi(\mathcal{S}) \exp(-\eta \, L_{\mathrm{dec}}(\mathcal{S}))$, with $\eta = \sqrt{8 \log K / n}$,

over $K$ structures [@cesabianchi2006prediction; @catoni2007pacbayes]; evidence weights are the case $L = -\log p(B \mid \mathcal{S})$, $\eta = 1$.

**Proposition 2** (Appendix A). (a) The Gibbs weights are the generalised-Bayes update targeting the structure of least decision risk [@bissiri2016general] and concentrate there even when every structure is misspecified, whereas evidence weights concentrate on the KL projection. (b) For i.i.d. held-out tasks the excess risk is $O_P(\sqrt{\log K/n})$ [@mcallester1999pacbayes; @catoni2007pacbayes]; with our $K$ and $n$ the leading term is 0.63–0.79 on three tables for a loss in $[0, 1]$, so the bound is only qualitative. (c) As $\eta \to \infty$ the weights select $\arg\min L_{\mathrm{dec}}$.

**Target side.** The 512 highest-weight structures are kept and the all-private (cold-start) structure gets mass $\varepsilon_0 = 0.05$, which bounds the mixture's cumulative log loss at $\log(1/\varepsilon_0) \approx 3.0$ nats above cold start (Proposition 3). The target is observed as $y = \mu_t + \beta f_t(x) + \epsilon$ with a vague intercept, a log-normal prior on $\beta$ and noise variance $0.05\beta^2$, all in closed form; the first pick maximises the prior mixture mean, later picks the mixture's expected improvement [@jones1998ego]. A target takes 0.2–23 s on a CPU (Algorithm 1, Appendix C).

**The LLM proposes, the data decide.** An LLM may name, per factor, the substrate attribute its mechanistic role depends on, or "none"; with $q(S)$ the vote share of attributes in $S$, the lattice prior becomes $p_\rho(S) \propto p_{\mathrm{size}}(S) [(1 - \rho) + \rho \, q(S) / \mathbb{E}_{p_{\mathrm{size}}} q]$, with $\rho$ by leave-one-table-out empirical Bayes (Theorem 2 in Appendix A prices such a prior in evidence). Prompts never show outcomes, and the LLM never supplies values.

**One model for every task.** Restricting the structure space gives the alternatives we compare against and the static selector:
- *Contextual GP*: one support and one weight vector tied across terms, fitted by type-II maximum likelihood.
- *Hand-designed transfer rules* of an agent framework (Appendix B): attribute routing is the support $\{r(f)\}$ with $\pi_0, \pi_I \to 0$; similarity weighting is a support in the nugget limit; data-learned routing is a hard MAP; gates are $\eta \to \infty$ selections.
- *Static selection* ($C = 0$): every term is private and ARC-GP is a GP over the ANOVA terms of one table with a prior mean. Its corners — vague prior (best measured level of the varied factor), $\beta \to \infty$ on a design-centre feature (Proposition 4: in a one-factor-at-a-time table [@czitrom1999ofat; @montgomery2020design], the centre is the unique candidate sharing most levels with the others) and a dominant LLM prior mean (the LLM's answer) — form the separable reading of the measured rows; ties between candidates are broken by the LLM.

## 6. Experiments

### 6.1 Setup

**Tables.** We use five development tables and five held-out tables.
- *Development tables* (used for design): T1 Suzuki–Miyaura, 12 campaigns × 308 conditions [@perera2018platform; @shields2021edbo]; T2 Buchwald–Hartwig, 15 × 264 [@ahneman2018predicting]; T3 amide coupling, 10 × 96, and T5 C–H arylation, 64 × 24 [@wang2024bandit]; T4 deoxyfluorination, 37 × 20 [@nielsen2018deoxyfluorination].
- *Held-out tables* (never used for a design decision):
  - H1 C–N coupling [@santanilla2015nanomole], H2 Ni-catalysed borylation [@stevens2022nib] and H3 direct arylation [@shields2021edbo], run under a frozen manifest;
  - K, an indazole Suzuki / Buchwald–Hartwig screen, and C, a Chan–Lam sulfonamide screen, both from the Open Reaction Database and pre-registered before download (Appendix D).

**Baselines.** RGPE [@feurer2018rgpe], a rank-1 ICM multi-task GP (MTGP) [@bonilla2007multitask; @swersky2013multitask], uniform pooling, Tanimoto and text-similarity weighting, cold start and random. As an ablation we also run ARC-GP restricted to one context structure shared by all terms, which is a contextual GP [@krause2011contextual] with ARC-GP's kernels.

ARC-GP was fixed on RxnOptBench and T1–T5, and nothing was tuned on a held-out table.

### 6.2 Beyond the benchmark: LLMs and ARC-GP on our own tables

We turn the five held-out tables into RxnOptBench-style questions under a pre-registered protocol (Appendix D).
- **The question.** For each target substrate, it offers 23–24 conditions of the target's grid and asks for one within 95% of the best. The table's other substrates are completed sources.
- **The LLMs.** They see the reaction and the target. In the retrieval arm they also see the outcomes of the three most similar sources on every offered condition, which is the information a retrieval-augmented agent would have.
- **ARC-GP.** It uses the settings fixed on RxnOptBench and T1–T5, sees all sources and uses no LLM output.
- **Strata.** We split the 178 questions by whether the most similar source's best condition is also right for the target (*similarity suffices*, 61 questions) or not (*similarity misleads*, 117).

Table: Questions built from the five held-out tables, with no target rows: accuracy (%) with equal weight per table; "copies" is the share of answers equal to the most similar source's best condition. Chance: 8.8 overall, 4.2 for copying.

| Arm | all (178) | similarity suffices (61) | similarity misleads (117) | copies |
|---|---|---|---|---|
| LLM, no data (Air / GLM-4.7 / Luna) | 5.4 / 6.8 / 14.8 | | | |
| LLM + 3 most similar cases, GLM-4.5-Air | 39.5 | 84.2 | 2.5 | 81.1 |
| LLM + 3 most similar cases, GLM-4.7 | 40.3 | 71.1 | 8.4 | 55.8 |
| LLM + 3 most similar cases, GPT-6-Luna | 42.4 | 80.1 | 6.9 | 55.9 |
| copy the most similar case | 42.8 | 100 | 0 | 100 |
| **ARC-GP** | **48.1** | 67.6 | **37.9** | 43.2 |

What test L shows:
- **No knowledge of these tables.** Without data, the LLMs are at chance (5–15% against 8.8%).
- **Copying.** Given the most similar cases, LLMs mostly copy them. They are right 71–84% of the time when the nearest case carries over, and 2.5–8% (at or below chance) on the two thirds of questions where it does not.
- **Pre-registered similarity test.** It asks whether LLMs depend on similarity more than ARC-GP does, and it holds on all three backbones: gap difference +52, +33 and +44 points, Holm p < 0.001.
- **ARC-GP where similarity misleads.** It answers 38% of these questions correctly, 4–15 times the LLMs' rate, and its chosen conditions have higher relative yield (+0.06 to +0.075, raw p ≤ 0.003).
- **Overall lead.** ARC-GP leads by +8.5 [+0.8, +17.4], +7.7 [+0.1, +15.8] and +5.7 [−1.5, +14.0] points, which is not significant after Holm correction (p 0.07–0.13). The pre-registered primary test therefore fails, and we do not claim that ARC-GP's static advantage transfers beyond the benchmark.
- **Four measured target rows.** Results are mixed. GLM-4.7 uses the rows (29% on misleading questions), and ARC-GP's lead holds only on GPT-6-Luna (Appendix D).

### 6.3 Sequential optimisation on held-out tables

**Protocol.**
- Leave one campaign out, with 5 seeds.
- Budget: 20 experiments on large grids and 8–10 on small ones.
- Metric: the number of experiments until a condition within 95% of the target's maximum is found.

Table 3 reports the five held-out tables.

**Learned structure beats similarity-based transfer.**
- Pooled over the five tables, ARC-GP needs fewer experiments than each baseline (stratified bootstrap; the pooling is exploratory):
  - 1.08 [0.58, 1.58] fewer than RGPE;
  - 1.34 [0.64, 2.07] fewer than MTGP;
  - 0.92 [0.51, 1.37] fewer than uniform pooling.
- The pre-registered tests agree where they had power. ARC-GP beats RGPE on H1 (−1.39 [−2.34, −0.52], Holm p = 0.015). On C the gap is −2.33 (Holm p = 0.084).
- On the development table T1, where no source shares both of the target's relevant attributes, the gap is largest. ARC-GP needs 2.67 experiments, against 9.17 for Tanimoto weighting, 9.78 for RGPE and 10.08 for MTGP.

Table: Held-out tables, each run once: mean experiments to 95% of the task maximum. Floor: mean number of near-optimal cells.

| Arm | H1 (31 × 48) | H2 (66 × 23) | H3 (9 × 192) | K (40 × 24) | C (32 × 96) | pooled vs RGPE |
|---|---|---|---|---|---|---|
| **ARC-GP** | 4.94 | 2.83 | 1.33 | 5.42 | 5.59 | −1.08 [−1.58, −0.58] |
| ARC-GP, shared structure (contextual GP) | 4.52 | 2.77 | 1.56 | 5.17 | 4.91 | −1.32 [−1.85, −0.80] |
| RGPE | 6.33 | 3.09 | 2.00 | 6.17 | 7.92 | 0 |
| MTGP | 6.61 | 3.36 | 3.22 | 5.67 | 7.97 | +0.26 (point) |
| uniform pooling | 6.23 | 3.17 | 1.78 | 6.10 | 7.47 | −0.16 (point) |
| cold start | 9.37 | 6.26 | 13.89 | 7.33 | 14.79 | |
| floor | 1.2 | 2.4 | 3.6 | 1.05 | 2.28 | |

### 6.4 What matters

- **Which features define relatedness matters; a separate structure per condition does not, at today's scale.**
  - One structure shared by all condition terms ties ARC-GP on the held-out tables (pooled +0.24 [−0.07, +0.56]), and is slightly better on K (+0.33 [+0.15, +0.55], pre-registered, opposite to our hypothesis).
  - Condition-specific structure pays only on T1, where ligand and base depend on different attributes (3.67 [1.75, 5.92] experiments). Its gain tracks the heterogeneity Het of Proposition 1 across ten tables (Spearman −0.72, exploratory).
- **Decision-focused weights** help where the bulk and the tail of the response disagree (T1; 1.5–2.5 experiments in synthetic regimes), but cost 0.52 [0.05, 1.02] experiments on C.
- **An LLM structure prior** gives no measurable benefit.
- **A continuously learned metric** failed its pre-registered checks (Appendix E).

What transfers is therefore a few-feature structure learned from measurements, with no LLM values. With tens of campaigns, one such structure shared across conditions is what the data identify.

## 7. Limitations

- **LLMs.** We show *when* LLMs are right, not *how* they compute.
  - Familiarity is defined by other LLMs, whose errors are correlated, and the familiarity test is not informative on all-factor questions.
  - On GLM-4.7 the separable reading ties oracle retrieval.
- **Static transfer beyond the benchmark is not established.**
  - On the held-out tables, ARC-GP's lead over LLMs given similar cases is not significant after correction, and with four target rows the picture is mixed.
  - Our pre-declared decision rule tied the paper's "LLMs answer by similarity" framing to that test. We keep the framing because its own pre-registered tests (familiarity on RxnOptBench, similarity dependence on the held-out tables) held, and we disclose this departure (Appendix D).
- **The method's specific components.** On held-out data, condition-specific structure, decision-focused weights and the LLM prior do not improve on ARC-GP's shared-structure special case. The static winner is ARC-GP's zero-source corner.
- **Data.**
  - Separability is partial: it fails on the amide coupling T3, and the atlas is post hoc.
  - H2, H3 and K sit near the metric's floor, and targets share sources, so CIs may be optimistic.
  - All held-out outcomes had been seen in sequential runs before test L, though nothing was tuned on them (Appendix D).
- **Models and access.** Yields are bounded and zero-inflated, not Gaussian. GPT models were reached through a relay whose served identity we cannot verify.

## 8. Conclusion

Language models and retrieval-based agents reuse chemical knowledge by similarity in description space. On condition selection this works for questions whose answers they already know and fails on those they do not, even when the measurements that decide the answer are in front of them. Our measurements point to a reason: relatedness in chemistry is set by the few features a condition acts on, and description similarity does not single them out.

Learning that relatedness from measurements turns the same data into decisions. It does so as a static reading of measured rows that does not hinge on whether the answer is already known, and as a transfer prior that beats similarity-based transfer on held-out tables. Unlike LLMs, it does not collapse where the most similar case misleads, although its overall static lead on new tables is not yet significant.

## AI Use Statement

The LLMs studied in this paper (GLM, DeepSeek and GPT models) are experimental subjects: they answered the static questions of §3 and §6.2, supplied the role hypotheses of §5 and served as backbones in Appendix H, called through provider APIs. In addition, Claude models (Anthropic) were used as research and coding assistants under the authors' direction: they proposed and critiqued candidate algorithm designs, including the ARC-GP and SEAM-GP specifications and the pre-registration of the prospective test; wrote and ran experiment code, including the ARC-GP implementation, the corner presets, the atlas, the synthetic and task-stream studies, the ORD decoder and the held-out protocols; wrote the textbook role annotations (Appendix G); drafted and edited text; and checked bibliography entries against primary records. The authors are responsible for all content.

## Impact Statement

This work examines why language-model agents and similarity-based transfer underperform on reaction-condition selection and proposes a transfer model that learns which features each condition's effect depends on. All experiments use public high-throughput datasets of common synthetic reactions (cross-couplings, C–N coupling, amide coupling, deoxyfluorination, borylation, C–H arylation, Chan–Lam coupling), a public condition-selection benchmark and synthetic Gaussian worlds; no new hazardous capability is introduced. Because the model reports which past campaigns informed which condition, and the framework admits only measurements and records the provenance of every decision, its recommendations are easier to audit. As with any reaction-optimisation tool, the methods could be applied to undesirable targets; we release code only, under the data licences of the datasets used.

## Appendix

## Proofs

### Lemma 1 (level-exchangeable kernels; classical)

*Statement.* Let the group $G = \prod_f \mathrm{Sym}(L_f)$ act on $\mathcal{X}$ by permuting levels within each factor. A PSD kernel $k$ on $[C] \times \mathcal{X}$ with $k((c, gx), (c', gx')) = k((c,x),(c',x'))$ for all $g \in G$ has the form $\sum_{e \subseteq [m]} K^{(e)} \otimes P_e$ with every $K^{(e)}$ PSD ($P_\emptyset = \mathbf{1}\mathbf{1}^\top/N$).

*Proof.* For fixed $(c, c')$ the matrix $k_{cc'} = [k((c,x),(c',x'))]_{x,x'}$ commutes with the permutation representation of $G$ on $\mathbb{R}^{\mathcal{X}} = \bigotimes_f \mathbb{R}^{L_f}$. Each $\mathbb{R}^{L_f}$ splits into the trivial module $\mathrm{span}(\mathbf{1})$ and the standard module $\mathbf{1}^\perp$, which are irreducible and non-isomorphic. The outer tensor products $V_e = \bigotimes_{f \in e} \mathbf{1}^\perp_f \otimes \bigotimes_{f \notin e} \mathrm{span}(\mathbf{1}_f)$ are therefore $2^m$ pairwise non-isomorphic irreducible $G$-modules, each of multiplicity one. By Schur's lemma $k_{cc'}$ acts on $V_e$ as a scalar $K^{(e)}_{cc'}$, i.e. $k_{cc'} = \sum_e K^{(e)}_{cc'} P_e$. Because the $P_e$ are orthogonal projectors, $k$ is PSD if and only if every $K^{(e)}$ is. The exponentiated Hamming kernel $\exp(-\sum_f \theta_f [x_f \neq x'_f])$ factorises over factors, and on each factor it is $\alpha_f \mathbf{1}\mathbf{1}^\top/L_f + \beta_f (I - \mathbf{1}\mathbf{1}^\top/L_f)$, so it has one eigenvalue per term. ICM with one matrix $B$ and a level-exchangeable input kernel is $\sum_e \lambda_e B \otimes P_e$. $\square$ (ANOVA kernels: [@durrande2013anova].)

### Proof of Theorem 1

*(i).* $s^2 T_\pi = \sum_b \theta_b G_b[S,S]$ with $\theta_b = s^2 \pi_b$. By (A3) the coefficients $\theta$ are unique. Since $\pi$ lies on the simplex, $s^2 = \sum_b \theta_b$ and $\pi = \theta / s^2$. Distinct hypotheses have distinct sets of named kernels, every named weight is at least $\pi_{\min} > 0$, and pool has $\pi_0 \geq \pi_{\min}$, so the support of $\theta$ determines $h$. The target's row $k_e(z_t) = \sum_b \theta_b G_b[S, t]$ is a function of $\theta$ and of the observed contexts, and so are $w_e$ and the residual variance [@anderson1973covariance].

*(ii).* Write $\mathrm{KL}_{\mathrm{prof}}(A \Vert T) = \tfrac12 [C \log(\operatorname{tr}(T^{-1}A)/C) - \log\det(T^{-1}A)]$, the KL divergence from $\mathcal{N}(0, A)$ to $\mathcal{N}(0, s^2 T)$ minimised over $s^2$, so that $\Delta_e = \min_{h \neq h^\star, \pi \in \Pi_h} \mathrm{KL}_{\mathrm{prof}}(T_{\pi^\star} \Vert T_\pi)$. Under the Jeffreys prior $p(s^2) \propto 1/s^2$,
$\int \prod_{j=1}^{d} \mathcal{N}(b_j; 0, s^2 T) \, s^{-2} \, ds^2 = \Gamma(Cd/2) (2\pi)^{-Cd/2} 2^{Cd/2} \det(T)^{-d/2} Q^{-Cd/2}$ with $Q = \operatorname{tr}(T^{-1} W)$,
so $\ell(\pi) = -\tfrac{d}{2} \log\det T_\pi - \tfrac{Cd}{2} \log Q_\pi$ up to a constant common to all nodes, exactly. Bounding the evidence of $h$ by its largest node and that of $h^\star$ by its true node divided by $|\Pi_{h^\star}|$, the posterior odds satisfy $p(h \mid B)/p(h^\star \mid B) \leq (p(h)/p(h^\star)) \, |\Pi_{h^\star}| \max_{\pi \in \Pi_h} e^{\ell(\pi) - \ell(\pi^\star)}$.

Each $Q_\pi = \sum_j b_j^\top T_\pi^{-1} b_j$ is a sum of $d$ i.i.d. Gaussian quadratic forms with mean $d \, s_\star^2 \operatorname{tr}(T_\pi^{-1} T_{\pi^\star})$. By the Hanson–Wright inequality [@rudelson2013hansonwright] applied to the block-diagonal form, $P(\lvert Q_\pi / \mathbb{E} Q_\pi - 1 \rvert > \epsilon) \leq 2 \exp(-c \, d \min(\epsilon, \epsilon^2))$ with an absolute constant $c$, because the Frobenius and operator norms of $\Sigma^{\star 1/2} T_\pi^{-1} \Sigma^{\star 1/2}$ are bounded by its trace. Take a union bound over all $|\Pi|$ nodes. On the complement, for $\pi \in \Pi_h$,

$\ell(\pi) - \ell(\pi^\star) \leq -d \, \mathrm{KL}_{\mathrm{prof}}(T_{\pi^\star} \Vert T_\pi) + \tfrac{Cd}{2} \log \tfrac{1+\epsilon}{1-\epsilon} \leq -d \Delta_e / 2$,

since $\log((1+\epsilon)/(1-\epsilon)) \leq 3\epsilon \leq \Delta_e / C$ for $\epsilon = \min(1/2, \Delta_e/(3C))$. Then $\sum_{h \neq h^\star} p(h \mid B)/p(h^\star \mid B) \leq |\Pi_{h^\star}| \, ((1 - p(h^\star))/p(h^\star)) \, e^{-d\Delta_e/2} \leq 1$ for $d \geq d_0$, so $p(h^\star \mid B) \geq 1/2$. $\Delta_e > 0$: $\mathrm{KL}_{\mathrm{prof}}(T_{\pi^\star} \Vert T_\pi) = 0$ iff $T_\pi \propto T_{\pi^\star}$; both have unit diagonal, so $T_\pi = T_{\pi^\star}$, and by (i) $\pi = \pi^\star$; the grid is finite.

*(iii).* The joint likelihood factorises as $p(B_{\mathrm{src}} \mid \theta_{\mathrm{src}}) \, p(y_t \mid B_{\mathrm{src}}, \theta)$, and the first factor depends only on the source block. With no target observation the second factor is absent. $\square$

*Misspecification.* If $\Sigma^\star$ is not in the class, replace $T_{\pi^\star}$ in the argument by the grid node $\tilde\pi$ minimising $\mathrm{KL}_{\mathrm{prof}}(\Sigma^\star \Vert T_\pi)$ and $\Delta_e$ by the gap to the second-best hypothesis. The posterior concentrates on the hypothesis of $\tilde\pi$, at the same rate in $d$. For an additive two-attribute truth and a single-attribute class this projection is the composite similarity support or a single route with an inflated universal weight, which is what the first version selected on T1, T2 and T5 (Appendix E).

### Proof of Corollary 1

The corollary is a direct consequence of the triangle inequality; the only model-specific step is that each of the named models uses one weight vector for every term. Under ICM, $K^{(e)} = \lambda_e B$, so the kriging weights $(\lambda_e B_{SS})^{-1} \lambda_e B_{St} = B_{SS}^{-1} B_{St}$ do not depend on $e$. A product kernel $k_z \otimes k_x$ with level-exchangeable $k_x = \sum_e \lambda_e P_e$ (Lemma 1) gives $K^{(e)} = \lambda_e k_z$ and the same conclusion; with observation noise, $K^{(e)} = \lambda_e k_z + \sigma^2 I$ and the weights move along a one-parameter path in $\lambda_e/\sigma^2$ with a shared direction, the case of Proposition 1; RGPE combines source models with one weight per source for all inputs. If both terms use $w$, the triangle inequality gives $\max(\Vert w - w^\star_e \Vert, \Vert w - w^\star_{e'} \Vert) \geq \Vert w^\star_e - w^\star_{e'} \Vert / 2$. The transferred mean of term $e$ is $w^\top B_e$ and the oracle mean is $w^{\star\top}_e B_e$; their expected squared distance is $d_e (w - w^\star_e)^\top \Sigma^\star_{SS} (w - w^\star_e) \geq d_e \lambda_{\min}(\Sigma^\star_{SS}) \Vert w - w^\star_e \Vert^2$, which grows linearly in $d_e$. For evidence-weighted ARC-GP (v2), Theorem 1(ii) concentrates the posterior on $h^\star$ and, by the same argument over the nodes of $h^\star$, on $\pi^\star$, so its weights converge to $w^\star_e$ for every term. The argument does not cover v3's decision-focused weights (§4). $\square$

*Dependence on the number of sources (argument, not a theorem).* The lower bound depends on $C$ only through $\Vert w^\star_e - w^\star_{e'} \Vert$. Suppose attributes take finitely many values and every value combination recurs with positive frequency. A term routed by attribute $a$ then spreads its kriging weight over the $n_a = \Theta(C)$ sources that share the target's value of $a$, and a term routed by $b$ over $n_b = \Theta(C)$ sources, so $\Vert w^\star_e - w^\star_{e'} \Vert^2 \approx 1/n_a + 1/n_b - 2 n_{ab}/(n_a n_b) = O(1/C)$. A shared kernel that matches on all attributes weights the $n_{ab} = \Theta(C)$ sources that share both values; each of them is a valid source for both terms, and its error vanishes as $n_{ab}$ grows. With a continuous similarity context no source shares the target's context exactly, the kriging vectors of a similarity-routed and an attribute-routed term need not converge, and the bias can persist. The synthetic study measures both cases (Appendix E): at $L = 16$ the shared model's excess zero-shot loss, averaged over the four non-private world kinds, falls from 0.20 at $C = 12$ to 0.04 at $C = 48$, while for the similarity-routed term alone it is still 0.13 at $C = 48$. An earlier version of this corollary claimed that the error does not vanish as the number of sources grows; we withdraw that claim. With campaign effects shared within a role attribute and independent otherwise, one weight vector for all factors keeps a bias of order $q_a(w)^2 \tau^2$, where $q_a(w)$ is the weight on sources with a different role attribute; on T1, adding sources (1 → 11) lowered unrouted transfer only from 12.5 to 10.5 experiments, while routing lowered it to 3.5.

### Proof of Proposition 1 and modification V1

*Setting.* By Lemma 1 the terms are independent, and for each term $e$ the $d_e$ contrast columns of $B_e$ are i.i.d. $\mathcal{N}(0, \Sigma^\star_e)$ over the $n$ tasks. A model with task covariance $s^2 T$ predicts task $j$'s column from the other tasks by the Gaussian conditional with mean $-\Lambda_{j,-j} b_{-j}/\Lambda_{jj}$ and variance $s^2/\Lambda_{jj}$, $\Lambda = T^{-1}$. Let $\delta_j(T)$ be the excess mean-squared error of this mean over the Bayes predictor and $v^\star_j = 1/(\Sigma^{\star -1})_{jj}$ the Bayes risk. Then

$D_j(\Sigma^\star \Vert T) = \min_{s^2} \mathbb{E}\, \mathrm{KL}(p^\star(b_j \mid b_{-j}) \Vert q_{s^2 T}(b_j \mid b_{-j})) = \tfrac12 \log(1 + \delta_j(T)/v^\star_j)$,

and $R_e(T)$ is the mean of $D_j(\Sigma^\star_e \Vert T)$ over tasks (or $D_t$ for one target). The shared class $\mathcal{S}$ assigns $T_e = \rho_e G_\phi + (1 - \rho_e) I$ with one $\phi$ for every main term. The contextual GP is in $\mathcal{S}$: its kernel $k_z \otimes k_x + \sigma^2 I$ with exponentiated-Hamming $k_x$ is $\sum_e (\lambda_e k_z + \sigma^2 I) \otimes P_e$ by Lemma 1, and with $k_z = \theta_0 \mathbf{1}\mathbf{1}^\top + \sum_b \theta_b G_b + \theta_I I$ the non-identity part of every term's task covariance has the direction $(\theta_0, \theta_b)$.

*Proof.* (1) The log score is a sum over terms and over the $d_e$ i.i.d. columns, and per column it depends on $T_e$ only. (2) For Gaussians, $\mathbb{E}\, \mathrm{KL}(\mathcal{N}(m^\star, v^\star) \Vert \mathcal{N}(m, v)) = \tfrac12 [(v^\star + \delta)/v - 1 + \log(v/v^\star)]$ with $\delta = \mathbb{E}(m - m^\star)^2$; minimising over $v$ gives $v = v^\star + \delta$ and the value $\tfrac12 \log(1 + \delta/v^\star)$. One scale per term cannot do better than the per-task minimum, so a model's excess log-score risk is at least $\sum_e \omega_e R_e(T_e)$; the same identity gives the squared-loss version $\delta_j = v^\star_j (e^{2 D_j} - 1) \geq 2 v^\star_j D_j$. (3) Over $\mathcal{S}$ the shares $\rho_e$ enter different terms, so $\min_{\mathcal{S}} \sum_e \omega_e R_e = \min_\phi \sum_e \omega_e \min_\rho R_e(T(\phi, \rho)) = \mathrm{Het}$, which is (a) for the log score by Definition 1; averaging $\delta_{e,j}/v^\star_{e,j} \geq 2 D_{e,j}$ over tasks and weighting by $\omega_e$ gives the squared-error part of (a). Neither step uses more than the definition and $e^{2x} - 1 \geq 2x$. (4) $\mathrm{Het} \geq 0$ because KL is non-negative. All $D_j$ vanish iff the conditional-mean coefficients $\Lambda_{jk}/\Lambda_{jj}$ match for every $j$; then $\Lambda = D \Lambda^\star$ with $D$ diagonal, and symmetry forces $D \propto I$ when the precision graph is connected ($\pi_0 > 0$ couples all tasks), so $R_e = 0$ iff $T \propto \Sigma^\star_e$, which gives the equality condition of (b). (5) Under (A3), different $(S, \phi)$ with $\rho > 0$ give non-proportional $T$, so no common $\phi$ zeroes both risks: the rest of (b). Part (c) is the decomposition of the contextual GP's kernel in the Setting paragraph. $\square$

*Finite grid and misspecification.* $\mathrm{Het}_{\mathcal{T}} = \min_\phi \sum_e \omega_e [\min_\rho R_e(T(\phi, \rho)) - \min_{T \in \mathcal{T}} R_e(T)]$ is the profiled-risk excess of the best shared member over the best per-term member of the grid; it reduces to Het when $\Sigma^\star_e$ is on the grid. This class-relative version is what the index H estimates.

*Modification V1.* Replace $\mathcal{S}$ by $\mathcal{S}_{\mathrm{full}} = \{T_e = T \text{ for every main term}\}$ (one normalised covariance, per-term scale only) and define $\mathrm{Het}_{\mathrm{full}} = \min_T \sum_e \omega_e R_e(T) - \sum_e \omega_e \min_{T' \in \mathcal{T}} R_e(T')$. Steps (1)–(4) hold with the minimum over a single node, so every member of $\mathcal{S}_{\mathrm{full}}$ has excess risk at least $\mathrm{Het}_{\mathrm{full}}$, and $\mathrm{Het}_{\mathrm{full}} \geq \mathrm{Het}$ because $\mathcal{S}_{\mathrm{full}} \subset \mathcal{S}$. $\mathrm{Het}_{\mathrm{full}} = 0$ iff one normalised covariance (same support, weights and share) attains every positively weighted term's optimum, so one private term next to one transferring term gives $\mathrm{Het}_{\mathrm{full}} > 0$ while $\mathrm{Het} = 0$ (the last claim of (b)). ICM-type models (one coregionalisation for every term, no term-specific nugget) and the synthetic shared arm lie in $\mathcal{S}_{\mathrm{full}}$; the contextual GP does not quite, because $K_e = \lambda_e k_z + \sigma^2 I$ lets the share vary with $\lambda_e$ along a one-parameter path, so for it $\mathrm{Het}_{\mathrm{full}}$ is only a heuristic.

*Estimation.* Replacing the expected KL by the LOSO empirical log score (the Student-t predictive with one scale per term integrated on the other tasks, which estimates minus entropy minus KL, so entropies cancel in differences) and optimising over the same finite grid gives the plug-in H of $\mathrm{Het}_{\mathcal{T}}$ and the plug-in V1. For fixed $n$, H converges to $\mathrm{Het}_{\mathcal{T}}$ as $d_e \to \infty$, as in Theorem 1(ii); the in-sample maximum adds an upward bias of order $\log |\mathrm{grid}| / d_e$, which the cross-validated version $H_{\mathrm{cv}}$ removes. The script checks that closed-form LOO equals direct refits, that one-term problems give exactly 0, that planted different routing gives a larger H than shared routing, and that the KL formula matches a Monte-Carlo log-score deficit.

### Proof of Theorem 2

*Statement.* Take one term with $M$ non-private hypotheses and truth $h^\star$; completed campaigns arrive one at a time with prequential log-likelihood ratios $\ell_{h,c}$ of $h^\star$ against $h$ satisfying (A1) $\mathbb{E}[\ell_{h,c} \mid \text{past}] \geq \Delta > 0$ and (A2) $\lvert \ell_{h,c} - \mathbb{E}[\ell_{h,c} \mid \text{past}] \rvert \leq b$. Let $p_\rho = \rho q + (1 - \rho) u$ ($u$ uniform, $q$ the LLM proposal), $\kappa = \rho M/(1 - \rho)$, and $\bar N_\delta(p)$ the number of campaigns after which the Azuma–Hoeffding bound guarantees $p(h^\star \mid \text{data}) \geq 1 - \delta$ with probability at least $1 - \delta$. (i) If $q$ names $h^\star$: $\bar N_\delta(p_\rho) \leq \bar N_\delta(u) - \log(1+\kappa)/\Delta + 1$. (ii) If $q$ names a wrong $h'$: $\bar N_\delta(p_\rho) \leq \bar N_\delta(u) + (1+\vartheta)\log(1 + \kappa/(M-1))/\Delta + 1$, with $\vartheta \in [0,1)$ vanishing when the drift dominates the noise. (iii) For $\rho < 1$, $p(h^\star \mid \text{data}) \to 1$ almost surely, whatever $q$. The bound depends on the prior only through $\sum_{h \neq h^\star} p(h)/p(h^\star)$, so it covers the inclusion tilt. It is a statement about evidence on structure; the task-stream study (Appendix E) found no step benefit.

*Proof.* Let $R(p) = \sum_{h \neq h^\star} p(h)/p(h^\star)$ and $L_{h,C} = \sum_{c \leq C} \ell_{h,c}$. The posterior odds are $p(h \mid \text{data}) / p(h^\star \mid \text{data}) = (p(h)/p(h^\star)) e^{-L_{h,C}}$. By Azuma–Hoeffding and a union bound over the $M - 1$ alternatives, with probability at least $1 - \delta$, $L_{h,C} \geq C\Delta - \beta \sqrt{C}$ for all $h$, where $\beta = b\sqrt{2 \log((M-1)/\delta)}$. On this event $\sum_h$ odds $\leq R(p) \, e^{-(C\Delta - \beta\sqrt{C})} \leq \delta$, hence $p(h^\star \mid \text{data}) \geq 1/(1+\delta) \geq 1 - \delta$, as soon as $C\Delta - \beta\sqrt{C} \geq A(p) = \log(R(p)/\delta)$. The smallest such $C$ is $C(A) = A/\Delta + [\beta^2 + \beta\sqrt{\beta^2 + 4\Delta A}]/(2\Delta^2)$, and $\bar N_\delta(p) = \lceil C(A(p)) \rceil$. From the formula, $C(A) - C(A - a) \geq a/\Delta$ and $C(A + a) - C(A) \leq (a/\Delta)(1 + \vartheta)$ with $\vartheta = \beta / \sqrt{\beta^2 + 4\Delta A}$, using $\sqrt{u + v} - \sqrt{u} \leq v/(2\sqrt{u})$.

For the uniform prior $R(u) = M - 1$. A right proposal gives $p_\rho(h^\star) = \rho + (1-\rho)/M$ and $p_\rho(h) = (1-\rho)/M$ otherwise, so $R = (M-1)/(1+\kappa)$ and $A$ falls by $\log(1+\kappa)$: (i). A wrong proposal $h'$ gives $R = (M - 1) + \kappa$, so $A$ rises by $\log(1 + \kappa/(M-1))$: (ii). Rounding adds at most 1. (iii) The martingale strong law gives $L_{h,C}/C \geq \Delta - o(1)$ almost surely, and $p_\rho(h^\star) > 0$ for $\rho < 1$. *Optimal trust.* If $q$ names $h^\star$ with probability $a$ and otherwise a uniformly random wrong hypothesis, $\mathbb{E}[-\log p_\rho(h^\star)] = -a \log(\rho + (1-\rho)/M) - (1-a)\log((1-\rho)/M)$; setting the derivative to zero gives $a(M-1)(1-\rho) = (1-a)(1 + (M-1)\rho)$, i.e. $\rho^\star = (aM-1)/(M-1)$. The expected change of $A$ is $-a \log(1+\kappa) + (1-a)\log(1+\kappa/(M-1))$, negative if and only if $a > \log(1+\kappa/(M-1)) / [\log(1+\kappa) + \log(1+\kappa/(M-1))]$; at $\rho = 1/2$ ($\kappa = M$) this threshold is 0.40 for $M = 3$ and 0.35 for $M = 4$. For any other prior, including the inclusion tilt, the same argument applies with $A$ shifted by $\log(R(p)/R(u))$. $\square$

### Proof of Proposition 2

*Statement.* Let $K$ structures have prior $\pi$ and decision losses $l_s \in [0,1]$ on held-out sources $s = 1, \ldots, n$; $R_n = \frac1n \sum_s l_s$, $R = \mathbb{E}\, l$. (a) $w_\eta \propto \pi e^{-\eta n R_n}$ minimises $\mathbb{E}_\rho[n R_n] + \eta^{-1} \mathrm{KL}(\rho \Vert \pi)$: the generalised-Bayes update targeting $\arg\min R$ (Bayes' rule: log loss, $\eta = 1$). If $\eta_n n \to \infty$ and $\eta_n \to 0$ it concentrates on $\arg\min R$ even when every structure is misspecified; evidence weights concentrate on the KL projection. (b) For i.i.d. held-out tasks and $\eta$ fixed in advance, with probability $1 - \delta$, $\mathbb{E}_{w_\eta} R \leq \min_{\mathcal{S}} [R_n(\mathcal{S}) + \log(1/\pi(\mathcal{S}))/(\eta n)] + \eta/8 + \log(1/\delta)/(\eta n)$; for uniform $\pi$ and $\eta = \sqrt{8 \log K/n}$ the excess is $\sqrt{\log K/(2n)} + \log(1/\delta)/\sqrt{8 n \log K}$. (c) As $\eta \to \infty$, $w_\eta \to \pi$ restricted to $\arg\min R_n$; the transfer-form gate (main, hybrid, full; loss = minus the leave-one-out top-5 relative outcome) and the structure gate (proposal versus fallback; loss = minus the leave-one-out profile agreement) are such limits. LOSO losses are exchangeable, not independent, so (b) is exact only for a held-out split; near-ties split the mass (effective sample sizes 10 to 5,049). *Numerical value of (b).* Under the stated rule $\sqrt{\log K/(2n)} = \eta/4$ and $\log(1/\delta)/\sqrt{8 n \log K} = \log(1/\delta)/(\eta n)$. With the mean $\eta$ of Appendix C and $n$ = 11, 14, 9, 36 and 62 sources, the leading term is 0.65, 0.63, 0.79, 0.30 and 0.17 on T1–T5, and the confidence term adds 0.07–0.11 at $\delta = 0.05$. For a loss in [0, 1] the bound is therefore vacuous on T1–T3 and weak on T4–T5; we use (b) only for the $\sqrt{\log K/n}$ rate that motivated $\eta$.

*Proof.* (a) By the Gibbs variational principle (Donsker–Varadhan), $\min_\rho \{\mathbb{E}_\rho[L] + \eta^{-1}\mathrm{KL}(\rho \Vert \pi)\} = -\eta^{-1} \log \mathbb{E}_\pi e^{-\eta L}$, attained at $\rho \propto \pi e^{-\eta L}$ [@bissiri2016general]. (b) For a fixed $\lambda = \eta n$, Hoeffding's lemma gives $\mathbb{E}\, e^{\lambda(R - R_n)} \leq e^{\lambda^2/(8n)}$ for every structure; a change of measure and Markov's inequality give, with probability at least $1 - \delta$ and for all $\rho$ simultaneously, $\mathbb{E}_\rho R \leq \mathbb{E}_\rho R_n + [\mathrm{KL}(\rho \Vert \pi) + \log(1/\delta)]/\lambda + \lambda/(8n)$ [@mcallester1999pacbayes; @catoni2007pacbayes]. By (a), the Gibbs posterior minimises the first two terms, and comparing with point masses $\rho = \delta_{\mathcal{S}}$ gives the stated bound; with uniform $\pi$, $\log(1/\pi) = \log K$, and $\eta = \sqrt{8\log K/n}$ balances $\eta/8$ and $\log K/(\eta n)$, each equal to $\sqrt{\log K/(8n)}$. (c) $w_\eta(\mathcal{S}) \propto \pi(\mathcal{S}) e^{-\eta(L(\mathcal{S}) - L_{\min})}$, and every factor with $L > L_{\min}$ vanishes as $\eta \to \infty$. The gate correspondences are verified by unit tests (`test_gibbs_limits`, `test_structure_gate_and_data_corner_weights`, `test_corner_priors_equal_heuristic_priors`; all 28 tests in `tests/test_arcgp.py`, 13 in `tests/test_arcgp_static.py` and 6 in `tests/test_arcgp_studies.py` pass). (a, concentration) For $\mathcal{S} \notin \arg\min R$ and $\mathcal{S}^\star \in \arg\min R$ with gap $\gamma > 0$, $\log[w(\mathcal{S})/w(\mathcal{S}^\star)] = \log[\pi(\mathcal{S})/\pi(\mathcal{S}^\star)] - \eta_n n (\gamma + O_P(n^{-1/2})) \to -\infty$ since $\eta_n n \to \infty$ and $\eta_n \sqrt{n}$ stays bounded under the stated rule ($\eta_n n = \sqrt{8 n \log K}$). $\square$

### Proof of Proposition 3 and the per-term information gain

The Stage-2 mixture predictive is $p_{\mathrm{mix}}(y_t \mid \text{past}) = \sum_{\mathcal{S}} w_{t-1}(\mathcal{S}) \, p(y_t \mid \mathcal{S}, \text{past})$ with Bayesian weights ($\beta$ integrated within each structure). Telescoping, $\prod_t p_{\mathrm{mix}}(y_t \mid \text{past}) = \sum_{\mathcal{S}} w_0(\mathcal{S}) \prod_t p(y_t \mid \mathcal{S}, \text{past}) \geq \varepsilon_0 \prod_t p(y_t \mid \mathcal{S}_\perp, \text{past})$, and taking $-\log$ gives the claim. $\square$

*Remark (information gain per non-transferred term; no regret guarantee for ARC-GP).* Condition on the sources and a structure with per-term variances $v_e$. For any multiset $A$ of $T$ cells, $K_A = \Phi_A V \Phi_A^\top$ with $V = \bigoplus_e v_e I_{d_e}$, and by Hadamard's inequality $\log\det(I + s_t^{-2} K_A) \leq \sum_j \log(1 + s_t^{-2} v_{e(j)} M_{jj})$ with $M = \Phi_A^\top \Phi_A$. Since $\sum_{j \in e} M_{jj} = \sum_{x \in A} (P_e)_{xx} = T d_e / N$, Jensen's inequality gives $\gamma_T \leq \tfrac12 \sum_e d_e \log(1 + T v_e/(N s_t^2))$: terms transferred with small $v_e$ add almost no information gain, and private terms add as much as in a cold-start additive GP. This bounds the information gain only. Through the GP-UCB bound $R_T \leq \sqrt{C_1 T \beta_T \gamma_T}$ [@srinivas2010gpucb] it would bound the regret of a GP-UCB variant of Stage 2 with one fixed structure, which is not what we run: ARC-GP acquires by expected improvement over a structure mixture, and we claim no regret bound for it. The bound is also loose at $T = 20$; its content is structural.

### Framework propositions

Notation: a question $X$, its unknown outcome $Y$ (the best condition or a yield), and the model's sampling randomness $\xi$, independent of every $Y$. Every model output is a function of $(X, \xi)$.

**Proposition A.1 (self-verified memory carries no outcome information).** A memory $M_t$ admits past questions $X_1, \ldots, X_t$ with model outputs $S_i = f(X_i, \xi_i)$ whenever an admission signal $G_i = g(S_i)$ fires (self-judgement, or agreement of two streams). Then for any new question $X'$, $I(Y'; M_t \mid X', X_1, \ldots, X_t) = 0$, so no predictor that reads $M_t$ has lower Bayes risk for $Y'$ than the best predictor that reads $(X', X_1, \ldots, X_t)$. *Proof.* $M_t$ is a deterministic function of $(X_{1:t}, \xi_{1:t})$, and $\xi$ is independent of all outcomes given the questions; by the data-processing inequality $M_t$ is conditionally independent of $(Y_{1:t}, Y')$. $\square$ The proposition concerns information, not computation: under a finite budget a solution memory can still help by caching reasoning, so its gains should be compared with spending the same compute on fresh samples (Appendix H does so). A measured outcome $Y_i$, by contrast, carries information about $Y'$ whenever the two remain dependent given the questions.

**Proposition 4 (the design centre of a one-factor-at-a-time table; §5).** Let the candidates be a centre $c$ and one-factor deviations, $d_a$ on factor $a$, $D = \sum_a d_a$ in total, over $m$ factors. The centre shares $m - 1$ levels with every deviation, $D(m - 1)$ in total; a deviation on factor $a$ shares $D(m - 1) - (D - d_a)$. Whenever some other factor is varied ($D > d_a$), the centre is the unique maximiser, so a model-free rule recovers the standard condition. If the authors report that condition as the optimum, the rule answers correctly. In ARC-GP-static the centre score enters the prior mean as $\beta c(x)$, so the centre rule is the corner $\beta \to \infty$ with uninformative observations.

## Corner equivalences

Every heuristic arm is an ARC-GP preset (`arcgp.Corner`, `corner_spec`): source weights in a BLUP limit of one support, a transfer form for the interaction terms, the ridge corrector as Stage 2 in GP form, observations divided by the target maximum, and the framework's tie-break. "Reproduced" counts campaigns whose steps are identical to the recorded arm (maximum absolute difference 0.00 in every cell). Development: T1 12, T2 15, T3 10, T4 37, T5 64 campaigns per arm, 2,588 campaign runs over all arms and both transfer forms. Holdouts: H1 31, H2 66, H2a 33, H3 9 campaigns per arm, 522 campaign runs.

Table: Hand-designed heuristic arms of the agent framework as exact corners of ARC-GP, and their reproduction (gated and main-only transfer forms).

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

**Static corners (zero-source limit, §5).** ARC-GP-static (`arcgp_static.py`) is ARC-GP with $C = 0$: every term is private, Stage 1 is empty, and the target model is $y(x) = \mu + m(x) + \sum_e f_e(x) + \varepsilon$ with flat $\mu$, $f_e \sim \mathrm{GP}(0, s^2 (N/d_e) P_e)$ on the levels that occur in the question (pair terms with variance $g s^2$, $g = 0$ meaning main effects only) and prior mean $m(x) = \alpha z_{\mathrm{llm}}(x) + \beta c(x)$ (optionally $+ \alpha_r z_{\mathrm{refs}}(x)$, the LLM's output with precedents in the prompt). $c$ is the design-centre score of Proposition 4, over the candidates (DSD's centre) or, since the second version, over the whole compiled table. The decision is the candidate with the highest posterior probability of being best (the posterior mean is an ablation). DSD's rules are the following corners; agreement counts are over all precedent questions (GPT-6.2-Sol: the questions with parsed outputs, in parentheses), identical on every backbone except where stated.

Table: DSD's rules as corners of ARC-GP-static, with unit tests (`tests/test_arcgp_static.py`) and agreement on the real questions.

| DSD rule | ARC-GP-static corner | Unit test | Identical choices |
|---|---|---|---|
| design centre (all-varying) | $\beta \to \infty$, uninformative observations, $\alpha \to 0^+$ (LLM breaks ties) | `test_centre_corner_equals_design_centre` | 310 / 310 (303 / 303) |
| all-varying override (centre unless the relative prior prefers another option by more than $\tau$) | indicator feature $c = [x = \text{centre}]$, relative prior as LLM feature, $\beta/\alpha = \tau$, ties to the centre | `test_dsd_all_varying_is_an_exact_corner` | 310 / 310 (303 / 303) |
| LLM fallback; precedents-in-prompt output | $\alpha$ dominant; $\alpha_r$ dominant | `test_llm_and_refs_corners_equal_llm_argmax` | 850 / 850 each (831 / 831) |
| level rule (single-varying) | vague prior $\sigma^2/s^2 \to 0$, posterior mean, then table centre and LLM as lexicographic tie-breaks | `test_level_corner_equals_dsd_level_rule` | 608 / 608 where they must agree (595 / 595) |

The level corner differs from DSD's rule by design in three documented cases, where the GP uses information DSD ignores: the best measured row is not at a candidate level while another candidate level was measured (28–42 of 63–66 questions agree, by backbone), rows of the best level disagree while other levels were measured (GP: level mean; DSD: best row; 123–125 of 156–159 agree), and the best value is tied across levels (DSD: row order; 9–12 of 17 agree).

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

Effective structure counts and learning rates on T1–T5: $K$ = 11,664 / 78,608 / 78,608 / 578 / 33; mean $\eta$ = 2.61 / 2.54 / 3.17 / 1.19 / 0.67; effective sample size of the weights 584 / 5,049 / 2,503 / 164 / 10.3. The implementation is `arcgp.py` (numpy and scipy only), with presets `spec`, `v2`, `v2-amls`, `v2-main` and `v3`. (A3) holds on all five development tables (singular-value ratio 0.017–0.037). Conjunction kernels $G_a \odot G_b$ add at most 0.017 nats per held-out campaign and are off. In the walk loss of §5 ties are broken at random (expected position). The all-private (cold-start) structure $\mathcal{S}_\perp$ keeps mass $\varepsilon_0$ in Stage 2; the target noise variance is $\beta^2 s_t^2$.

**Algorithm 1** (ARC-GP for one target).
1. Impute missing source cells by an additive fit, standardise sources, build $B_e$, $W_e$ and the dictionary.
2. Stage 1: for every term, lattice hypothesis and simplex node compute $\ell$, $w_\pi$, $v_\pi$; average within hypotheses.
3. Nested LOSO: repeat step 2 with each source held out.
4. Decision weights: $\log w(\mathcal{S}) = \log \pi_\rho(\mathcal{S}) - \eta L_{\mathrm{dec}}(\mathcal{S})$ for all structures; keep the top 512; add $\mathcal{S}_\perp$ with mass $\varepsilon_0$.
5. Stage 2: pick the argmax of the prior mixture mean; for $n = 1, \ldots, B$, observe $y_n$, update every $(\mathcal{S}, \beta)$ in closed form, and pick the unmeasured cell with the largest mixture EI.

Stage 1 costs $O(\sum_e \sum_h |\Pi_h| C^3)$, the nested LOSO $C$ times that, the decision loss $O(KnN)$, and a Stage-2 step $O(512 \cdot 21 \cdot (n^3 + N n^2))$. Per target (median, CPU), the nested LOSO takes 0.2–3.3 s on T1–T4 and 23 s on T5 (62 sources); fitting and running five seeds takes 0.2–4.3 s.

## Holdout protocol and manifest

**Search.** Every folder of the raw and derived data directories and a disk-wide search for tabular files. Only design-level metadata (factor levels, task counts, crossing) of the candidates was inspected; while checking the design, overall outcome summaries (mean, sd, quantiles of the outcome column) of H1 and H2 were printed, with no per-task, per-factor or transfer statistic.

**Tables and preprocessing (frozen).** Constant tasks are dropped from a table for every arm, never targets or sources.
- H1 (`datasets_merck-cn.csv`): task = (electrophile, nucleophile); grid catalyst × base (6 × 8); outcome a bounded ion-count ratio; attributes the two identities; no similarity kernel; budget 10.
- H2 (`datasets_nib-etoh.csv` and `datasets_nib-meoh.csv`): task = (substrate, solvent); grid ligand (23); outcome yield clipped at 0; attributes substrate identity and solvent; budget 8. Leave-one-task-out keeps the sibling in the other solvent as a source.
- H2a: the same data re-cut as task = substrate, grid ligand × solvent, no attributes; budget 10; descriptive only, not in the test family.
- H3 (secondary; `experiment_index.csv` of the direct-arylation data): task = (concentration, temperature); grid base × ligand × solvent (4 × 12 × 4); outcome yield clipped at 0; attributes concentration and temperature (categorical); similarity an RBF on the standardised values with median-distance bandwidth; budget 20.

**Arms.** ARC-GP v3 (primary; no LLM prior, since no role votes exist), v2 (tail gate), v2 with the argmax-log-score gate, the uniform, flat and data-learned corners in gated and main-only forms (similarity corners on H3 only), each also run with the framework's original code, RGPE and MTGP (unchanged settings), cold start and random. Route, structure-gate and LLM variants were skipped.

**Metric and rule.** Steps to the first relative response ≥ 0.95 (budget + 1 if never), per-campaign mean over 5 seeds; secondary (declared in advance): mean simple regret over the budget, relative response of the first pick, zero-shot walk. Comparator rule (written before the run): among the corners applicable to every holdout (uniform, flat, data-learned; gated or main-only), the one with the lowest mean rank over T1–T5, ties broken by the mean ratio to the best heuristic. Scores (mean rank / mean ratio): uniform 4.1 / 1.69, uniform main-only 5.3 / 1.88, flat 2.7 / 1.50, flat main-only 3.3 / 1.60, data-learned 2.7 / 1.22, data-learned main-only 2.9 / 1.32; chosen: data-learned (gated). Pass rule: R1 and R2 as in §6.3, Holm family of 35 per primary arm. An earlier diagnostic plan had proposed a stricter criterion, that the CI of the difference to the heuristic exclude +0.5; it holds on H2 but not on H1.

**Manifest.** `runs/results/arcgp/holdout_manifest.txt` lists sha256 hashes of 20 files: the seven framework modules used (including `arcgp.py`), the three ARC-GP scripts and four sequential-evaluation scripts, `tests/test_arcgp.py`, the development result `dev_v3.json` that fixed the comparator, and the four holdout data files. The development run finished at 22:57:27 and the manifest was written at 22:59:09 on 2026-12-02; the manifest verified after the single run.

**Deviations.** (1) Before the freeze, `head -2` of the H1, H2 (ethanol) and H3 files displayed one outcome value each, and the dataset search printed overall outcome summaries (mean, sd, quantiles) of H1 and H2 (see Search above). (2) The synthetic study that was to choose v2's primary gate was not run before the holdouts; v2 keeps the tail-score gate, and both gates are reported. The study was run afterwards (Appendix E): it would have chosen the argmax-log-score gate, which on the holdouts was indistinguishable from the tail-score gate. (3) The LLM variant and the role and structure-gate corners were omitted because no annotations exist.

**Contextual GP (added after the run).** The contextual-GP baseline was implemented and run on T1–T5 after the ARC-GP holdout run. Its holdout protocol (`runs/results/arcgp/contextual_manifest.txt`, written 2026-12-02 23:25:11) fixes the code exactly as run on T1–T5, the same tables, loaders, budgets, seeds and metric, and the pairing with the stored ARC-GP v3 results; `holdout_manifest.txt` was left unchanged. Its single holdout run is its first; its Holm family is H1–H3.

### Prospective tables K and C (pre-registered)

**Protocol.** `research/prereg/holdout_v2_prereg.md` was pushed to the public repository before the two Open Reaction Database files were downloaded. It fixes, in advance:
- the hypotheses, the arms and the budget rule;
- the attribute rules (RDKit substructure tests on the varying substrate);
- a heterogeneity-based prediction;
- a decision rule for the paper's framing.

It was carried out in this order, each step pushed before the next:
1. data hashes;
2. outcome-blind metadata and an addendum fixing grid, tasks and attributes;
3. V1 and its prediction;
4. a sha256 manifest;
5. a single run of every arm.

The ORD records are serialised protocol buffers, which were read with a pure-Python decoder driven by the published schema (`scripts/holdout_v2/`).

**Tables.**
- *K, Koch indazole screen* (ORD `ord_dataset-ac635aec…`, CC-BY-SA):
  - 40 coupling partners (21 amines, 20 boronates; one amine with a constant outcome dropped);
  - catalyst position (6) × base (2) × solvent (2) = 24 cells; budget 8;
  - attributes: reaction type, partner carbon class, ring heteroatom, ortho substituent, and Tanimoto similarity.
- *C, Chan–Lam sulfonamide screen* (ORD `ord_dataset-5c9a1032…`, CC-BY-SA):
  - 32 (sulfonamide, boronic acid) tasks;
  - copper source (4) × base (6) × solvent (4) = 96 cells, the largest complete factorial by the pre-registered rule, replicates averaged; budget 20;
  - attributes: boronic acid, sulfonamide carbon class, heteroaromatic ring, ortho substituent, and similarity.

**Pre-registered results** (paired bootstrap, Holm over the primary family of four).

| Test | K | C |
|---|---|---|
| P1: ARC-GP − contextual GP | +0.25 [−0.15, +0.70], p 0.52 | +0.69 [−0.09, +1.66], p 0.34 |
| P2: ARC-GP − shared support | **+0.33 [+0.15, +0.55], p < 0.001** | +0.03 [−0.34, +0.41], p 0.93 |
| ARC-GP − RGPE (secondary) | −0.75, p 0.30 | −2.33, p 0.084 |
| ARC-GP − MTGP (secondary) | −0.25, p 0.65 | −2.38, p 0.12 |

- Neither hypothesis holds. P2 on K is significant in the opposite direction: one shared support is never worse than per-term supports on any K task.
- The decision rule therefore selects the conservative framing used in this paper.

**V1 and its prediction.**
- V1 = 0.0073 [0.0046, 0.0205] on K and 0.0041 [0.0010, 0.0118] on C. Both fall in the band (V1 ≤ 0.010) for which a tie (|ARC-GP − contextual GP| ≤ 0.5) was predicted.
- The prediction held on K and failed narrowly on C (+0.69, with a CI that includes 0).

**MAP supports on K.**
- Base and solvent use the full support (all attributes and similarity) on every target.
- Catalyst uses it on 24 of 40 targets and reaction type alone on 10.
- This is not the a priori pattern (base by reaction type, catalyst by partner).

**Deviations.**
1. *K catalyst factor.* K uses 11 catalysts, 6 per reaction type with 3 shared. The catalyst factor was therefore coded as six positions per reaction type: shared catalysts keep their identity, and type-specific ones are paired alphabetically. This was fixed before any outcome was read.
2. *C coverage.* C has 22 sulfonamides (not 44), and 480 screening reactions outside the grid are unused.
3. *Constant-outcome rule.* It needs outcomes, so it was applied at the V1 step.
4. *Extra arm.* An evidence-weighted shared arm was added for the Shapley split.
5. *Blinding.* No outcome value was read before the V1 step.

### All five held-out tables pooled (exploratory)

The per-table numbers come from the frozen runs. Only the pooling is new: an equal-weight mean over H1, H2, H3, K and C, with a stratified bootstrap over targets (`runs/results/heldout_pooled/`).

Table: Held-out tables: paired differences, left minus right [95% target-bootstrap CI]; pooled = equal-weight mean over tables. Lower is better.

| Pair | H1 | H2 | H3 | K | C | Pooled |
|---|---|---|---|---|---|---|
| ARC-GP − contextual GP | +0.42 [−0.74, +1.55] | +0.06 [−0.09, +0.21] | −0.22 [−0.56, +0.00] | +0.25 [−0.17, +0.68] | +0.69 [−0.12, +1.69] | +0.24 [−0.07, +0.56] |
| ARC-GP − RGPE | −1.39 [−2.36, −0.55] | −0.26 [−0.72, +0.21] | −0.67 [−1.22, +0.00] | −0.75 [−1.77, +0.33] | −2.33 [−4.33, −0.38] | −1.08 [−1.58, −0.58] |
| ARC-GP − MTGP | −1.68 [−2.94, −0.55] | −0.53 [−1.09, +0.00] | −1.89 [−4.33, −0.22] | −0.25 [−1.25, +0.80] | −2.38 [−4.69, +0.03] | −1.34 [−2.07, −0.64] |
| ARC-GP − uniform | −1.29 [−2.13, −0.52] | −0.33 [−0.83, +0.15] | −0.44 [−1.00, +0.11] | −0.68 [−1.85, +0.50] | −1.88 [−3.41, −0.56] | −0.92 [−1.37, −0.51] |
| contextual GP − RGPE | −1.81 [−3.12, −0.60] | −0.32 [−0.81, +0.19] | −0.44 [−1.11, +0.22] | −1.00 [−2.08, +0.06] | −3.01 [−5.02, −1.25] | −1.32 [−1.85, −0.80] |
| contextual GP − MTGP | −2.10 [−3.61, −0.68] | −0.59 [−1.17, −0.02] | −1.67 [−4.11, +0.11] | −0.50 [−1.55, +0.55] | −3.06 [−5.16, −1.16] | −1.58 [−2.32, −0.94] |
| contextual GP − uniform | −1.71 [−3.06, −0.55] | −0.39 [−0.94, +0.14] | −0.22 [−0.67, +0.33] | −0.93 [−2.20, +0.28] | −2.56 [−4.06, −1.25] | −1.16 [−1.66, −0.71] |

### Recall versus reading: pre-registered strata on RxnOptBench (§3)

**Protocol.** `research/prereg/similarity_vs_structure_prereg.md` §A was pushed before any stratified number was computed. It uses only existing per-question records, so no new LLM call was made. Statistics are a paper-clustered bootstrap (4,000 resamples), with Holm correction over three backbones. Script: `scripts/similarity/a1_a2.py`.

**A2, familiarity.**
- A question is *familiar* to backbone b if at least 3 of the 4 other backbones (DeepSeek-Flash, GLM-4.5-Air, GLM-4.7, GPT-6.2-Sol, GPT-6-Luna, minus b) answer it correctly with no data. It is *unfamiliar* if none does. Backbone b's own answers never define its stratum.
- The primary test compares familiarity gaps. A gap is the accuracy on familiar questions minus that on unfamiliar ones, and the test is whether b's gap when shown the rows exceeds the gap of the separable reading with no LLM.

Table: Accuracy by familiarity stratum (single-factor and all-factor questions pooled). "Separable" uses no LLM.

| Backbone | Stratum | n | LLM, no data | LLM + rows | separable | chance |
|---|---|---|---|---|---|---|
| GLM-4.5-Air | familiar | 404 | 0.668 | 0.535 | 0.681 | 0.362 |
| | unfamiliar | 338 | 0.166 | 0.237 | 0.448 | 0.255 |
| GLM-4.7 | familiar | 413 | 0.702 | 0.736 | 0.662 | 0.369 |
| | unfamiliar | 315 | 0.105 | 0.248 | 0.432 | 0.256 |
| GPT-6-Luna | familiar | 381 | 0.827 | 0.738 | 0.676 | 0.378 |
| | unfamiliar | 315 | 0.105 | 0.241 | 0.433 | 0.252 |

**Primary test: gap difference (LLM + rows minus separable).**

| Backbone | Pooled | Holm p | Single-factor only | All-factor only |
|---|---|---|---|---|
| GLM-4.5-Air | +6.5 [−3.8, +16.9] | 0.22 | +18.7 | −25.4 |
| GLM-4.7 | +25.8 [+19.0, +32.9] | < 0.001 | +32.8 | +4.5, n.s. |
| GPT-6-Luna | +25.4 [+18.1, +32.8] | < 0.001 | +38.8 | −13.3, n.s. |

- Single-factor only: every Holm p ≤ 0.001.
- **Unfamiliar questions.** The separable reading beats the LLM with rows by +21.1, +18.4 and +19.2 points, every CI excluding 0.
- **All-factor questions.** The separable reading's own familiarity gap is large (0.67 vs 0.25), so the comparison there is not informative.
- **Caveat.** Familiarity is defined by other LLMs, whose errors are correlated with b's (Appendix H), so b's own no-data accuracy on unfamiliar questions (0.10–0.17) is below chance by construction. The test therefore relies on b *with rows* and on the LLM-free separable reading.

**A1, neighbour copying.**
- For each question, the top-1 solved question retrieved by TF-IDF supplies its stored answer.
- The *transfers* stratum holds questions where that answer is among the options and correct. The *misleads* stratum holds questions where it is among the options but wrong.
- The stored answer is an option on only 51–59 of about 1,158 questions, so the primary test is underpowered. Memory minus no memory in the misleads stratum is −7.1, +9.5 and −3.3 points; every CI includes 0 and every Holm p is 1.
- **Descriptive.** When the neighbour's answer is offered, the LLM picks it 79–93% of the time if it is right and 40–57% if it is wrong, against 29–40% by chance. In the transfers stratum memory adds 14–23 points.

### Test L: LLMs and ARC-GP on questions built from the held-out tables (pre-registered)

**Protocol.**
- §L of `research/prereg/similarity_vs_structure_prereg.md` was pushed before any LLM call.
- An outcome-blind addendum (`research/prereg/test_L_addendum.md`) fixed the exact rules per table.
- A sha256 manifest of code, questions and protocol was pushed before any arm ran, and every arm ran once (`scripts/test_L/`).

**Questions.**
- One question per retained task, leave-one-task-out: H1 31, H2 66, H3 9, K 40, C 32.
- Options are the full grid if N ≤ 24 (H2, K). Otherwise they are 24 cells: every near-optimal cell (at most 6), plus random fill.
- The correct answer is any option within 95% of the target's maximum.

**Retrieval.** The top three sources by the table's similarity:
- Tanimoto on K and C;
- the RBF on (concentration, temperature) on H3;
- shared components on H1 and H2, whose files hold only anonymised codes. On H1, ties therefore fall to loader order and decide the top source in 30 of 31 questions. On H2, the same substrate in the other solvent always ranks first.

**Settings.**
- Z: no target rows.
- R: four random target cells shown with outcomes and removed from the options. 12 questions are dropped from R because no near-optimal option remained.

**LLMs.** GLM-4.5-Air, GLM-4.7 and GPT-6-Luna with the RxnOptBench elicitation, thinking off, temperature 0. DeepSeek-Flash, which was descriptive only, could not be run because the provider account had no balance.

Table: Test L, setting Z: accuracy (%) per table. Chance: H1 5.1, H2 10.3, H3 14.8, K 4.4, C 9.5.

| Arm | H1 | H2 | H3 | K | C | pooled [95% CI] |
|---|---|---|---|---|---|---|
| copy the most similar source | 25.8 | 36.4 | 88.9 | 10.0 | 53.1 | 42.8 [35.4, 49.4] |
| mean of the 3 most similar | 35.5 | 40.9 | 88.9 | 15.0 | 37.5 | 43.6 |
| ARC-GP (all sources) | 35.5 | 45.5 | 100 | 12.5 | 46.9 | 48.1 [42.2, 54.0] |
| ARC-GP (3 retrieved sources) | 35.5 | 42.4 | 100 | 12.5 | 40.6 | 46.2 |
| ARC-GP, shared structure (contextual GP) | 54.8 | 39.4 | 88.9 | 12.5 | 56.2 | 50.4 [42.7, 57.3] |
| LLM + 3 most similar, GLM-4.5-Air | 19.4 | 34.8 | 77.8 | 12.5 | 53.1 | 39.5 |
| LLM + 3 most similar, GLM-4.7 | 22.6 | 33.3 | 88.9 | 10.0 | 46.9 | 40.3 |
| LLM + 3 most similar, GPT-6-Luna | 29.0 | 33.3 | 88.9 | 7.5 | 53.1 | 42.4 |

**Primary tests.** Equal-weight pooling over tables, a stratified target bootstrap, and Holm correction over three backbones.

| Test | GLM-4.5-Air | GLM-4.7 | GPT-6-Luna |
|---|---|---|---|
| L-P1 (Z): ARC-GP − LLM-retrieval | +8.5 [+0.8, +17.4], Holm 0.069 | +7.7 [+0.1, +15.8], Holm 0.095 | +5.7 [−1.5, +14.0], Holm 0.133 |
| L-P2 (Z): similarity gap, LLM − ARC-GP | +51.9 [+37.3, +66.0], Holm < 0.001 | +33.1 [+18.1, +48.7], Holm < 0.001 | +43.6 [+29.7, +59.2], Holm < 0.001 |
| L-P1 (R) | +5.9, Holm 0.24 | +2.0, Holm 0.55 | +7.8 [+1.7, +13.7], Holm 0.036 |
| L-P2 (R) | +17.4 [+3.2, +30.7], Holm 0.031 | −20.7 [−37.5, −4.5], Holm 0.024 (reversed) | +12.8 [−0.2, +24.9], Holm 0.055 |

L-P1 fails on every backbone in Z, and L-P2 holds on every backbone in Z.

**Secondary results.**
- ARC-GP using only the 3 retrieved sources minus LLM-retrieval is +3.8 to +6.7 (Z), with no Holm p below 0.25.
- The copy rate of LLM-retrieval minus that of ARC-GP is +12.6 to +37.9 points (raw p ≤ 0.03).
- The relative response of the chosen option, ARC-GP minus LLM, is +0.06 to +0.075 (raw p ≤ 0.003).
- ARC-GP minus copying the most similar source is +5.2 [−1.9, +13.3].

**Exploratory.** The contextual GP has the best overall accuracy (50.4% in Z, 53.7% in R). Where similarity misleads, however, it scores 17.8% in Z against 37.9% for ARC-GP. In R, ARC-GP falls to 17.0% on these questions and the contextual GP reaches 23.1%.

**Decision rule.**
- The pre-declared rule made the "LLMs answer by similarity" diagnosis conditional on A1 or A2 holding on two backbones *and* on L-P1.
- If L-P1 failed, the rule required reporting that the remedy's static advantage does not transfer.
- A2 and L-P2 held, but L-P1 failed. We report the static result as not established (§6.2, §7) and keep the diagnosis framing on the strength of A2 and L-P2. This is a departure from the rule as written.

**Deviations** (logged in the addendum before any LLM call unless noted).
1. Similarity ties on H1 and H2, as above.
2. H3's "substrate" is the (concentration, temperature) setting.
3. Setting R draws the target rows from all cells.
4. On K, sources of the other reaction type ran a different catalyst at the same position, and their rows are annotated with it.
5. A smoke test of the non-LLM arms on 10 questions showed their stratum counts before the freeze.
6. Post-run: DeepSeek-Flash was not run.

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

**Interaction transfer under v3** (posterior probability of transfer, development): T1 ligand × base 0.54, ligand × solvent 0.27, base × solvent 0.75, three-way 0.23; T2 ligand × base 0.53, ligand × additive 0.53, base × additive 0.38, three-way 0.27; T3 activator × base 0.53, activator × solvent 0.70, base × solvent 0.37, three-way 0.96; T4 fluoride × base 0.58. **Main-term structures under v3** (MAP of the Gibbs weights): T1 the support {leaving group, boron reagent, similarity} for the ligand and solvent, with the base private or on the same support; T2 all attributes and similarity for all three factors; T3 the activator pooled or private, base and solvent mostly on all attributes and similarity; T4 all attributes and similarity for both factors on 34 of 37 targets (with the interaction transferred on 31); T5 all attributes and similarity on 64 of 64. With $\eta = \infty$ the selected supports are smaller (T4 route(cyclic) for both factors on 30 of 37 targets; T5 {imidazole, aryl bromide} on 27 of 64). Hard selection ($\eta = \infty$) reaches 2.67 / 4.87 / 9.60 / 2.59 / 2.95 on T1–T5: it matches the Gibbs weights on T1–T3 but overfits near-tied structures on T4. Corners not shown in the development table of §6.3: flat attributes 8.17 / 5.07 / 11.10 / 2.57 / 3.25; DFT similarity 10.83 / 4.47 / — on T1–T3; text similarity 9.33 / 5.27 / 10.80 / 2.68 / 3.25; LLM-role routing (GPT-6.2-Sol / GPT-6-Luna / GLM-4.7) 2.92 / 4.93 / 9.40 on T1–T3 for all three, 2.76 / 2.76 / 2.62 on T4 and 3.28 / 3.42 / 3.42 on T5. ARC-GP's 95% CIs on T1–T5: [1.75, 3.83], [2.00, 8.67], [4.70, 15.60], [1.59, 2.57], [2.30, 3.69]; the best-arm selection of the heuristics has an expected optimism of 0.13, 0.69, 1.40, 0.19 and 0.16 experiments. ARC-GP minus the Tanimoto corner: −6.50 [−11.00, −2.83] on T1 and −0.76 [−1.30, −0.27] on T4 (Holm p < 0.05); −0.07 [−2.20, +2.27], +2.10 [−3.50, +7.30] and −0.09 [−0.41, +0.20] on T2, T3 and T5.

### Development tables: paired differences

Table: Development tables, post hoc: mean experiments to 95% of the campaign maximum (budget 20; 8 on T4–T5). Best rule: minimum over 16–22 hand-designed arms.

| Arm | T1 Suzuki | T2 B–H | T3 Amide | T4 Deoxyfl. | T5 C–H aryl. |
|---|---|---|---|---|---|
| **ARC-GP** | **2.67** | 4.87 | 10.20 | **2.03** | 2.97 |
| contextual GP | 6.33 | 5.33 | 10.60 | 2.46 | 2.92 |
| Tanimoto / text similarity weighting | 9.17 / 9.33 | 4.93 / 5.27 | 8.10 / 10.80 | 2.78 / 2.68 | 3.06 / 3.25 |
| RGPE / MTGP | 9.78 / 10.08 | 5.89 / 6.47 | 9.01 / 10.90 | 2.98 / 2.65 | 3.10 / 3.22 |
| best hand-designed rule | 2.92 | 4.47 | 8.10 | 2.32 | 2.95 |
| cold start / random | 14.72 / 15.15 | 12.24 / 16.20 | 15.91 / 16.70 | 4.86 / 6.06 | 6.16 / 5.75 |

Table: Development tables (§6.3), post hoc: ARC-GP minus reference, mean [95% CI]; bold: Holm p < 0.05 (family: every reference × 5 tables; the later contextual GP forms its own family). Last row: difference of means to the best of the 16–22 recorded heuristic arms.

| ARC-GP minus | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| RGPE | **−7.12 [−10.58, −4.05]** | −1.03 [−3.45, +1.09] | +1.19 [−1.94, +3.86] | **−0.95 [−1.50, −0.44]** | −0.13 [−0.63, +0.37] |
| MTGP | **−7.42 [−11.17, −4.00]** | −1.60 [−3.80, +0.93] | −0.70 [−2.60, +0.60] | −0.62 [−1.22, −0.05] | −0.25 [−0.77, +0.28] |
| contextual GP | **−3.67 [−5.92, −1.75]** | −0.47 [−2.00, +0.67] | −0.40 [−4.00, +2.80] | −0.43 [−0.92, +0.00] | +0.05 [−0.05, +0.17] |
| textbook-role corner | −0.25 [−1.42, +0.92] | −0.07 [−1.20, +1.40] | +0.00 [−2.00, +1.70] | −0.50 [−1.07, +0.03] | +0.02 [−0.58, +0.62] |
| best heuristic (means) | −0.25 | +0.40 | +2.10 | −0.30 | +0.02 |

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

### Synthetic planted-structure study

@@FIG synthetic_main.png|Figure 3. Synthetic study. (a) Log posterior mass off the planted support against $d_e \times C$. (b) Excess zero-shot loss ($1 - \cos^2$ against an oracle with the true per-term weights) of per-term supports, one shared task kernel and uniform pooling, against $L$ ($C = 12$) and $C$ ($L = 16$). (c) Steps to 95% against $C$ and $L$, all arms. (d) Steps in four interaction regimes.@@

*Generator* (`scripts/arcgp/synthetic.py`; the model code is unchanged, and the oracle, shared and forced-transfer arms are assembled from its public objects). A world is $C$ source tasks and one target on an $L \times L$ grid (factors f0, f1; terms f0, f1, f0 × f1). Attributes a and b are drawn uniformly from three values per task (crossed in expectation); a fingerprint $\phi \sim \mathcal{N}(0, I_3)$ gives the similarity $\exp(-\Vert \phi - \phi' \Vert^2/6)$; the dictionary is ARC-GP's $\{0, a, b, s, I\}$. Per term, the columns of $B_e$ are drawn from $\mathcal{N}(0, s_e^2 K^\star_e)$ over all $C + 1$ tasks, with a planted support whose weights lie on ARC-GP's simplex grid and per-cell variance shares 0.4 / 0.3 / 0.3. Responses are $y_c = \mu_c + \beta_c (f_c + \text{noise} \cdot \varepsilon)$, clipped at 0, scored with the metric of §3. Planted (f0, f1, f0 × f1) supports: single (route a, route b, private); additive (route a+b, route b, private); similarity (sim, route a, private); private (private, route b, private); interaction (route a, route b, pool). Parts (a) and (b): 5 kinds × $C \in \{3, 6, 12, 24, 48\}$ × $L \in \{2, 4, 8, 16\}$ × noise $\{0.1, 0.5, 1.0\}$ × 200 replicates. Part (c): $C \leq 24$, noise $\{0.1, 0.5\}$, 50 replicates, one target per world, budgets 3 / 8 / 12 / 20 for $N$ = 4 / 16 / 64 / 256. Part (d): $L = 16$, $C \in \{6, 12\}$, noise 0.1, interaction share 0.5, 100 replicates in four regimes: I0, interaction private; I1, fully shared; I2, shared in the bulk plus a task-specific spike at the task's own best main-effect cell (the evidence says transfer, but transfer moves the top); I3, private in the bulk plus one shared spike near the top (the evidence says private, but transfer points at the optimum). The spike parameters were fixed by a zero-shot calibration (24 worlds per setting, no campaign outcome).

*Further results.* (a) With $C = 3$ the planted attribute kernel is identifiable on the sources in only 21–70% of worlds; otherwise the planted support is not in the class and counts as an error. The interaction world concentrates more slowly per unit of $d_e \times C$ (slopes −0.003 to −0.008, against −0.012 to −0.021 for the other kinds) but with the same slope in $d_e \Delta_{\min}$ (1.00–1.08). The private kind has slope 1.45–1.49 in $d_e \Delta_{\min}$. (b) Excess zero-shot loss of the shared model at $C = 48$, $L = 16$ by kind: single 0.020, additive 0.028, similarity 0.075 (0.13 on the similarity-routed term alone), interaction 0.023, private 0.001. (c) The two cells where v3 is more than 0.3 from the oracle-structure corner are $C = 3$, $L = 16$ (+0.40 [−0.09, +0.91]) and $C = 6$, $L = 16$ (+0.63 [+0.20, +1.06]; v3 − v2 +0.48 [+0.16, +0.79]). The decision weights do not identify structure: v3's Gibbs mass on the planted main supports is 0.07–0.19 at $L = 16$, while the Stage-1 evidence posterior reaches 0.21 / 0.50 / 0.81 / 0.98 for $C$ = 3 / 6 / 12 / 24 (walk losses nearly tie across nested supports); steps are unaffected. (d) In I2, v3 mostly blocks the interaction (P(transfer) 0.17–0.26) but stays behind keeping it private (v3 − main effects only: +1.01 [+0.00, +2.05] at $C = 6$, +0.81 [−0.11, +1.77] at $C = 12$). In I3, v3 transfers it (P(transfer) 0.81–0.87) and comes close to forced transfer (−0.29 [−0.78, +0.15], −0.33 [−1.01, +0.27]); a likelihood-based gate cannot do this, because a gate only moves mass towards private. In I0 the Gibbs weights stay near 50/50 on a private interaction, costing +0.51 [−0.19, +1.27] and +0.62 [−0.02, +1.28]. I1: no difference.

*v2's gate, the comparison that should have preceded the holdouts.* Both gates pass the pre-stated criteria, but the tail-score gate passes vacuously: its weight is 1.00 in I2, so it never blocks the harmful transfer (8.1–8.2 steps, as without a gate). The argmax-log-score gate blocks it (weight 0.20–0.25; −1.75 [−2.93, −0.62] and −2.79 [−4.07, −1.49] against no gate) at no cost in I1. Had this study preceded the holdouts it would have chosen the argmax-log-score gate; on the holdouts the two gates were indistinguishable.

*Caveats.* Worlds are Gaussian and inside ARC-GP's class (noise moves $\pi_I$ off the grid); one target per world; the zero-shot metric of (b) is degenerate for planted-private terms and for $L = 2$ ($d = 1$), which are excluded.

### Task-stream study (value of the LLM prior)

*Protocol* (`scripts/arcgp/stream.py`). For each table, 20 fixed random task orders; for $k \in \{1, 2, 3, 4, 6, 8\}$ the first $k$ tasks are sources and task $k + 1$ is the target. Arms: v3 without prior; v3 with the inclusion-tilt prior from the pooled votes (no new LLM calls) and $\rho$ from leave-one-table-out empirical Bayes (T1 0.05, T2 0.80, T3 0.25, T4 0.30, T5 0.50); the uniform, flat, data-learned and Tanimoto corners; RGPE; MTGP. At $k = 1$ the decision weights need at least two held-out sources, so both v3 arms use the evidence model, whose posterior with one source equals the prior. The evidence-preferred support of a main term is the MAP support of the Stage-1 evidence posterior fitted on all tasks of the table, without the LLM.

@@FIG stream_curve.png|Figure 4. Task stream, pooled over T1–T5 (100 orders). Left: steps to 95% on the next task against the number $k$ of completed tasks, all arms, with 95% bands for v3 with and without the prior. Middle: LLM prior minus no prior (steps; below 0 means the prior helps), pooled with 95% CI and per table. Right: Stage-1 posterior mass on the evidence-preferred support with and without the prior, and the share of main terms whose evidence-preferred support is identifiable from $k$ sources. Source: `runs/results/arcgp/stream_curve.png`.@@

Table: Task stream, pooled over T1–T5 (100 orders): mean steps, the LLM prior's paired effect in steps and in log posterior mass on the evidence-preferred support (nats), the share of main terms whose evidence-preferred support is identifiable, and the mean number of identifiable attribute kernels.

| $k$ | v3 | v3 + LLM prior | difference (steps) | difference (log mass) | identifiable | attribute kernels |
|---|---|---|---|---|---|---|
| 1 | 8.24 | 7.78 | −0.46 [−1.06, +0.03] | +0.00 | 0.07 | 0.0 |
| 2 | 7.99 | 7.80 | −0.19 [−0.63, +0.19] | −0.03 [−0.05, −0.02] | 0.13 | 0.0 |
| 3 | 9.09 | 9.47 | +0.38 [−0.10, +0.92] | −0.22 [−0.36, −0.11] | 0.34 | 1.4 |
| 4 | 6.00 | 6.25 | +0.25 [−0.02, +0.58] | −0.32 [−0.46, −0.20] | 0.68 | 2.2 |
| 6 | 6.77 | 6.55 | −0.22 [−0.58, +0.04] | −0.18 [−0.25, −0.12] | 0.97 | 2.9 |
| 8 | 6.60 | 6.58 | −0.02 [−0.26, +0.24] | −0.16 [−0.22, −0.11] | 1.00 | 3.0 |

The $k \leq 2$ trend is carried by T2 (−2.05 [−4.80, +0.30] at $k = 1$) through its "none" votes, which tilt pool against private; no attribute kernel is identifiable on two sources. The tilt raises the mass on the evidence-preferred support slightly where the votes agree with the data (T1 +0.01 to +0.02 nats with $\rho = 0.05$; T4 +0.03 to +0.09) and lowers it where they do not (T2 −0.4 to −1.2 with $\rho = 0.8$, where the base vote is "none" 9/9 against the data's full support; T5 −0.3 to −0.4 for $k \geq 4$). Theorem 2's premise, that the votes name the true support, holds only on T1 and T4: the data prefer multi-attribute supports with similarity, whereas the votes name one attribute or "none". Against the baselines in the stream, v3 is better than the uniform and data-learned corners at $k = 4$ (−1.08 [−2.16, −0.07], −1.59 [−2.73, −0.49]) and than MTGP at $k = 8$ (−1.50 [−2.59, −0.45]); against RGPE the differences (−0.85 to +0.00) have no CI excluding 0. Worst cell: T3 at $k = 3$ (v3 16.6 against 11–13 for the other arms).

### Structural heterogeneity: estimates and tests

*Status.* Post hoc: every gain below was seen before any index was defined. The indices use only completed source grids; no step count, optimisation run or ARC-GP output enters them. Order of definition: (1) a Bayesian LOSO pseudo-Bayes factor $H_{\mathrm{bayes}}$, whose table-level correlations were computed and seen (null); (2) the plug-in H of Definition 1's Het (primary) and a cross-validated $H_{\mathrm{cv}}$, fixed before their correlations were computed but after $H_{\mathrm{bayes}}$'s null had been seen; (3) after the primary result and the synthetic campaign result had been seen, V1 (the plug-in of $\mathrm{Het}_{\mathrm{full}}$) and V2 (the LOSO walk-loss gap in steps between the best single shared node and the best per-term nodes, found by coordinate descent from the shared node; main terms only; its CIs ignore selection uncertainty and the plug-in is biased upward). V1 and V2 give 6 table-level tests, reported without multiplicity correction.

@@FIG heterogeneity_scatter.png|Figure 5. ARC-GP's step gain against the primary index H (post hoc). Panels 1–3: the 8 tables (development: circles; holdouts: squares), gain over the contextual GP, RGPE and MTGP, with 95% campaign-bootstrap CIs and a weighted least-squares line. Panel 4: synthetic worlds ($L \geq 4$, 1,200 per kind), exact Het against the mean gain over the contextual GP, per world kind. The exploratory V1 is not plotted. Source: `runs/results/arcgp/heterogeneity_scatter.png`.@@

Table: Heterogeneity indices per table (H, $H_{\mathrm{cv}}$, V1 in nats per contrast column; V2 in steps; 95% campaign-bootstrap CIs) and ARC-GP's step gains (ARC-GP minus reference). All indices are 0 by construction on the one-factor tables T5 and H2.

| Table | H (primary) | $H_{\mathrm{cv}}$ | V1 | V2 | − contextual GP | − RGPE | − MTGP |
|---|---|---|---|---|---|---|---|
| T1 | +0.0062 [+0.0012, +0.0299] | +0.0034 [−0.0109, +0.0185] | +0.0183 [+0.0030, +0.0450] | +1.58 [+0.50, +2.92] | −3.67 | −7.12 | −7.42 |
| T2 | +0.0112 [+0.0012, +0.0273] | +0.0039 [−0.0152, +0.0247] | +0.0112 [+0.0018, +0.0299] | +0.60 [−0.33, +1.80] | −0.47 | −1.03 | −1.60 |
| T3 | +0.0101 [+0.0021, +0.0198] | +0.0110 [−0.0003, +0.0226] | +0.0101 [+0.0029, +0.0290] | +2.80 [−0.40, +6.60] | −0.40 | +1.19 | −0.70 |
| T4 | +0.0028 [+0.0003, +0.0201] | +0.0041 [−0.0113, +0.0190] | +0.0068 [+0.0006, +0.0267] | +0.16 [−0.32, +0.65] | −0.43 | −0.95 | −0.62 |
| T5 | 0 | 0 | 0 | 0 | +0.05 | −0.13 | −0.25 |
| H1 | +0.0044 [+0.0003, +0.0195] | −0.0006 [−0.0122, +0.0104] | +0.0044 [+0.0007, +0.0225] | +0.16 [−0.13, +0.45] | +0.42 | −1.39 | −1.68 |
| H2 | 0 | 0 | 0 | 0 | +0.06 | −0.26 | −0.53 |
| H3 | +0.0083 [+0.0030, +0.0193] | +0.0136 [−0.0014, +0.0310] | +0.0083 [+0.0031, +0.0200] | +0.11 [+0.00, +0.33] | −0.22 | −0.67 | −1.89 |

Table: Table-level Spearman correlation of each index with ARC-GP's gain (n = 8; exact permutation p over all 8! orderings; prediction: negative). After the semicolon: the six multi-factor tables.

| Index | − contextual GP | − RGPE | − MTGP |
|---|---|---|---|
| H (primary) | −0.54 (p 0.176); −0.20 (0.714) | −0.18 (0.672); +0.31 (0.564) | −0.61 (0.118); −0.09 (0.919) |
| $H_{\mathrm{cv}}$ | −0.51 (0.196) | +0.28 (0.508) | −0.25 (0.550) |
| $H_{\mathrm{bayes}}$ (first pass) | −0.06 (0.898) | +0.25 (0.549) | +0.13 (0.761) |
| V1 (exploratory) | −0.85 (0.012); −0.83 (0.058) | −0.44 (0.273); −0.20 (0.714) | −0.73 (0.049); −0.37 (0.497) |
| V2 (exploratory) | −0.71 (0.060); −0.60 (0.242) | −0.25 (0.547); +0.03 (1.000) | −0.49 (0.222); +0.20 (0.714) |

V1 ranks the tables T1, T2, T3, H3, T4, H1, T5, H2, the only index that puts T1 first. Over all indices, references and statistics of the primary analysis (7 indices × 3 references × Spearman, Pearson and weighted slope), four table-level tests reach permutation p < 0.05, three of them with the wrong sign, and none survives multiplicity; at the target level with table fixed effects, no slope reaches p < 0.05. In synthetic worlds (900 Stage-1 worlds with exact Het), H tracks the exact Het on the sources (Spearman +0.77; $H_{\mathrm{cv}}$ +0.63), and the exact target Het predicts the shared fit's excess zero-shot loss over the per-term fit (Spearman +0.35 [+0.30, +0.41]; within-cell +0.28 [+0.20, +0.34], p < 0.001). Over 8,000 campaign worlds, within-cell associations of exact Het with step gains are small (v3 − contextual GP −0.04, p = 0.005; v3 − shared −0.04; v3 − MTGP −0.03), H has none (|within-cell Spearman| ≤ 0.02), and the private kind (Het = 0) shows the largest mean gain over the contextual GP (−0.50 steps, against −0.18 to −0.45 for the other kinds). Over 2,400 worlds, exact V1 on the target has within-cell Spearman −0.07 (p = 0.002) with v3 − contextual GP and −0.05 (p = 0.005) with v3 − MTGP; only V2 computed on the target's own walk, an oracle that uses the target's grid, reaches −0.14. The candidate public tables for the planned prospective test of V1 are listed in `runs/results/arcgp/datasets_candidates.md`; none has been downloaded, and no unused local table meets the criterion of at least 6 tasks on one categorical grid of at least 12 cells with context attributes.

### Source-side value of the LLM prior

Table: Held-out predictive log density gain of the inclusion-tilt prior over $\rho = 0$, summed over main terms, nats per held-out campaign, after $k$ random completed campaigns (40 draws).

| | k = 3 | k = 4 | k = 6 | k = 10 |
|---|---|---|---|---|
| T1, $\rho$ = 0.5 | +0.08 [+0.01, +0.16] | +0.11 [+0.02, +0.19] | +0.18 [+0.09, +0.26] | +0.02 |
| T1, votes moved to the wrong attribute | −0.04 | −0.03 | +0.17 | +0.08 |
| T2, $\rho$ = 0.5 | −0.15 [−0.38, +0.06] | −0.07 | −0.08 | −0.01 |
| T3, $\rho$ = 0.5 | +0.05 | +0.10 [+0.04, +0.16] | +0.12 [+0.06, +0.19] | — |
| T5, $\rho$ = 0.5 | −0.05 | −0.05 | +0.03 | 0.00 |

On T1 the wrong votes help almost as much, because both attributes matter there and any tilt away from pooling helps. Pooled votes (9 per factor): T1 ligand ← leaving group 9/9, base ← boron reagent 9/9, solvent ← boron reagent 8/9; T2 ligand ← halogen 9/9, base "none" 9/9, additive ← ring 7/9; T3 activator "none" 8/9, base ← electronic 8/9, solvent ← steric 6/9; T4 fluoride ← carbon degree 8/9, base split; T5 imidazole C2 5/9, aryl-bromide class 4/9. The data overrule the votes: on T1 the textbook vote "ligand ← leaving group" could force route(leaving group) only with prior odds $e^{16.6} \approx 1.6 \times 10^7$ against the similarity support or $e^{20.3} \approx 6 \times 10^8$ against {leaving group, boron reagent}; the inclusion tilt supports the latter. On the full development tables (9–62 sources) the prior moves ARC-GP's means by less than 0.1 except on T3 (10.20 to 8.40; post hoc, untested). For proposals right with probability $a$, the log-loss-optimal trust is $\rho^\star = (aM - 1)/(M - 1)$ (Appendix A).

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
| contextual GP (added after the run) | 4.52 (+0.42 [−0.74, +1.61]) | 2.77 (+0.06 [−0.08, +0.21]) | 5.39 (−0.67 [−1.45, +0.15]) | 1.56 (−0.22 [−0.56, +0.00]) |
| cold start / random | 9.37 / 9.88 | 6.26 / 5.66 | 8.13 / 8.27 | 13.89 / 17.44 |

Secondary metrics for ARC-GP v3 against RGPE: mean simple regret H1 0.146 / 0.237, H2 0.031 / 0.053, H3 0.009 / 0.015; relative response of the first pick H1 0.62 / 0.54, H2 0.90 / 0.81, H3 0.86 / 0.82. H2a structures: both factors pooled on 31 of 33 targets. H3 structures: all three main factors routed by {concentration, temperature, similarity}.

### Description-space and effect-space similarity (§3)

**Protocol.** This analysis was pre-registered as Amendment 1 of `research/prereg/similarity_vs_structure_prereg.md`, before any computation. It is exploratory, with no Holm correction. Script: `scripts/a3/similarity_spaces.py`.

**Effect similarity.** For two tasks of a held-out table, effect similarity is the Pearson correlation of their outcome profiles over the full grid. Each profile is scaled by the task's maximum and centred.

**Description similarities.**
- (a) Morgan Tanimoto of the varying substrate. This exists only for K and C. H1 and H2 give anonymised component ids, and H3 varies concentration and temperature, not the substrate.
- (b) TF-IDF cosine of the component strings: reactant SMILES for K and C, component ids for H1 and H2, condition values for H3. For H1 and H2, (b) is therefore close to identity matching.
- (c) The number of matching attributes.

**Learned similarities.**
- (d) The task kernel ARC-GP fits between a held-out target and its sources, leave-one-task-out. It is the main terms' fitted kernel, combined by their share of the sources' effect variance and normalised to a correlation.
- (e) The same kernel for the contextual GP.

Refits reproduce every stored sequential run.

**Measure.** For each target, we take the Spearman correlation, across its sources, between a similarity and effect similarity, then average over targets. P-values come from a Mantel-style permutation test, one-sided, with 4,000 permutations.

Table: Per-target Spearman correlation between a similarity and effect similarity, averaged over targets.

| Table (targets) | (a) Tanimoto | (b) text | (c) attributes | (d) ARC-GP learned | (e) contextual GP learned |
|---|---|---|---|---|---|
| H1 (31) | – | 0.23 | 0.23 | 0.23 | 0.23 |
| H2 (66) | – | 0.12 | 0.10 | 0.12 | 0.12 |
| H3 (9) | – | 0.60 | 0.46 | 0.72 | 0.81 |
| K (40) | 0.25 | 0.36 | 0.33 | 0.38 | 0.36 |
| C (32) | 0.21 | 0.03 (p 0.36) | 0.25 | 0.26 | 0.29 |
| mean | 0.23 | 0.27 | 0.27 | **0.34** | **0.36** |

Every entry has p < 0.001 unless shown.

**Hypotheses.**
- **A3-1 holds.** Mean pair-level Spearman is 0.23 for (a) and 0.25 for (b), both below 0.3. Without H3, (b) is 0.18.
- **A3-2 holds on the point estimates.** The learned similarity (d) beats each description similarity:

  | Comparison | Difference [target-bootstrap CI] | Without H3 |
  |---|---|---|
  | d − a | +0.09 [+0.05, +0.14] | +0.09 |
  | d − b | +0.07 [+0.04, +0.10] | +0.06 |
  | d − c | +0.07 [+0.05, +0.08] | +0.02 [+0.01, +0.04] |

  - The CIs are optimistic, because targets share sources.
  - (d) ties on H1 and H2, whose context dictionaries hold only identity-match kernels.
  - The contextual GP's similarity (e) is level with (d): −0.00 without H3.

### Separability atlas (§3)

*Method* (`scripts/arcgp/atlas.py`; CPU only, no LLM calls; descriptive and post hoc).
- *Term shares.* Each campaign's grid is standardised. $S_e$ is the campaign mean of $\Vert P_e y \Vert^2 / N$, so $\sum_e S_e = 1$. Per factor: first-order share $S_f$, total share $S_{Tf}$ (all terms containing $f$), main fraction $\phi_f = S_f / S_{Tf}$. Interaction shares include measurement noise, because there are no replicates. The reproducible main fraction $\phi^{\mathrm{sh}}_f$ applies the same ratio to the part of each term outside $\pi_I$: noise is independent across campaigns, so under the model it sits in $\pi_I$.
- *Task-covariance shares* are posterior means of ARC-GP's Stage 1 fitted on all campaigns of a table.
- *Uncertainty.* CIs for the shares come from a campaign bootstrap (4,000 resamples). CIs for the covariance shares come from a delete-half jackknife (1,000 subsets; a with-replacement bootstrap would duplicate campaigns and push $\pi_I$ to its floor).
- *Flags.* Terms whose posterior is within 1 nat of the prior (T3 base and solvent) are flagged as not identified.

Table: Separability per factor (reproducible part where marked). Composition columns (main effect: universal, attribute-dependent, similarity-dependent, task-specific; interaction: shared across campaigns, task-specific) are fractions of the factor's total effect $S_{Tf}$ and sum to 1.

| Table | Factor | Levels | $\phi$ | $\phi^{\mathrm{sh}}$ | main univ. | main attr. | main sim. | main task | inter. shared | inter. task |
|---|---|---|---|---|---|---|---|---|---|---|
| T1 | ligand | 11 | 0.57 | 0.78 | 0.08 | 0.29 | 0.14 | 0.06 | 0.14 | 0.29 |
| T1 | base | 7 | 0.16 | 0.25 | 0.02 | 0.07 | 0.02 | 0.05 | 0.34 | 0.49 |
| T1 | solvent | 4 | 0.43 | 0.63 | 0.06 | 0.20 | 0.07 | 0.10 | 0.20 | 0.37 |
| T2 | ligand | 4 | 0.56 | 0.60 | 0.16 | 0.21 | 0.10 | 0.09 | 0.31 | 0.14 |
| T2 | base | 3 | 0.34 | 0.38 | 0.08 | 0.18 | 0.04 | 0.05 | 0.49 | 0.17 |
| T2 | additive | 22 | 0.61 | 0.67 | 0.30 | 0.10 | 0.14 | 0.07 | 0.27 | 0.12 |
| T3 | activator | 8 | 0.33 | 0.40 | 0.07 | 0.02 | 0.08 | 0.16 | 0.25 | 0.41 |
| T3 | base | 4 | 0.10 | 0.21 | 0.01 | 0.05 | 0.02 | 0.03 | 0.30 | 0.60 |
| T3 | solvent | 3 | 0.03 | 0.04 | 0.00 | 0.00 | 0.00 | 0.02 | 0.32 | 0.65 |
| T4 | fluoride | 5 | 0.84 | 0.89 | 0.07 | 0.38 | 0.27 | 0.12 | 0.09 | 0.07 |
| T4 | base | 4 | 0.76 | 0.82 | 0.08 | 0.37 | 0.17 | 0.15 | 0.14 | 0.10 |
| H1 | catalyst | 6 | 0.41 | 0.81 | 0.13 | 0.12 | 0.00 | 0.16 | 0.06 | 0.53 |
| H1 | base | 8 | 0.39 | 0.79 | 0.04 | 0.19 | 0.00 | 0.15 | 0.06 | 0.55 |
| H3 | base | 4 | 0.09 | 0.10 | 0.05 | 0.03 | 0.00 | 0.01 | 0.75 | 0.16 |
| H3 | ligand | 12 | 0.60 | 0.61 | 0.48 | 0.00 | 0.06 | 0.06 | 0.35 | 0.05 |
| H3 | solvent | 4 | 0.24 | 0.25 | 0.12 | 0.04 | 0.06 | 0.03 | 0.65 | 0.11 |

**Pooled results**
- Over the 16 factors, $\phi$ averages 0.40 [0.38, 0.42] and $\phi^{\mathrm{sh}}$ averages 0.51 [0.47, 0.56] (median 0.61). Weighted by variance, main terms carry 0.64 [0.62, 0.66] of the six multi-factor tables' effect variance and 0.75 [0.71, 0.79] of its reproducible part.
- Interactions are not only noise: on average 0.29 of a factor's total effect is interaction shared across campaigns.
- Among the 15 main terms with a similarity kernel, the best support of one to three attributes beats similarity alone in 10, by up to 12.3 nats. Similarity wins on five:
  - T5 ligand by −2.2 nats; this is the only identified term with a global descriptor where similarity alone wins.
  - T3 activator by −2.5 and T3 solvent by −1.0; every support there is within about 2.5 nats of pooling.
  - H3 ligand by −3.9 and H3 solvent by −1.7; here the similarity kernel is an RBF on the same two condition attributes, not a global descriptor.
- Adding similarity to the best attribute set changes the log evidence by −1.9 to +4.7 nats (median 0.6).
- On T1 the attribute share splits by condition:
  - ligand: leaving group 0.34 [0.14, 0.58], boron reagent 0.18 [0.03, 0.37];
  - base: boron reagent 0.36 [0.10, 0.72], leaving group 0.08 [0.00, 0.36];
  - solvent: boron reagent 0.38 [0.17, 0.62], leaving group 0.09 [0.03, 0.24].

**Static benchmark**
- Reconstructing tables from all questions' measured rows gives 4,222 rows in 417 tables, with no conflicting values.
- Only 52 tables (40 papers, 189 of 1,160 questions) contain a crossed sub-grid. The other 365 are one-factor-at-a-time designs, in which interactions cannot be identified.
- In the crossed tables:
  - $\phi = 0.61$ [0.56, 0.67] against 0.46 for white noise, and 69% of the tables have $\phi > 0.5$;
  - the leave-one-context-out main-effect pick is the best level 0.69 of the time (chance 0.52), with relative outcome 0.86 against 0.76 for a random level.
- Reaction classes with at least three crossed tables whose top-1 CI clears chance: cross-coupling, addition, substitution, carbonylation. Classes whose CI includes chance: rearrangement, oxidation, C–H functionalisation, cyclisation/annulation.

### Shared-support ablation (§6.4)

**Arms.** Every arm is the v3 code path restricted in its structure space or its loss:
- `shared_support`: every main term on one common support or private, with per-term kriging weights inside it;
- `shared_tied`: one support and one simplex posterior for every main term, which is a context ICM on the main effects;
- `shared_tied_evidence`: `shared_tied` weighted by evidence;
- `v3_evidence`: v3 weighted by evidence.

Interaction terms keep v3's transfer forms. On one-factor tables (T5, H2) every common-support arm equals v3 exactly (unit-tested). The development results are post hoc. On the holdouts the new arms were run once under their own manifest, after the v3 and contextual-GP holdout results were known.

Table: Shared-support ablation: mean experiments to 95%.

| Arm | T1 | T2 | T3 | T4 | T5 | H1 | H2 | H3 |
|---|---|---|---|---|---|---|---|---|
| v3 | 2.67 | 4.87 | 10.20 | 2.03 | 2.97 | 4.94 | 2.83 | 1.33 |
| shared_support | 3.33 | 5.00 | 9.00 | 2.03 | 2.97 | 4.90 | 2.83 | 1.44 |
| shared_tied | 4.42 | 5.07 | 8.20 | 2.03 | 2.97 | 5.03 | 2.83 | 1.33 |
| shared_tied_evidence | 6.42 | 6.67 | 8.40 | 2.00 | 2.92 | 5.19 | 2.83 | 1.33 |
| v3_evidence | 5.92 | 6.40 | 8.30 | 2.30 | 2.92 | 5.03 | 2.83 | 1.67 |
| contextual GP | 6.33 | 5.33 | 10.60 | 2.46 | 2.92 | 4.52 | 2.77 | 1.56 |

**Holdouts (pre-declared Holm family of 6).**
- v3 − shared_support: +0.03 [−0.13, +0.19] on H1, −0.11 [−0.33, +0.00] on H3, identical on H2.
- v3 − shared_tied: −0.10 [−0.48, +0.19] on H1, +0.00 [−0.33, +0.33] on H3.
- Every Holm p = 1.

**Development (Holm over 10 routing tests, none significant).**
- Nominal gains appear only on T1: v3 − shared_support −0.67 [−1.25, −0.08], v3 − shared_tied −1.75 [−3.83, −0.25].
- T3 goes the other way: +1.20 [+0.00, +3.40] and +2.00 [+0.20, +4.50].

**Order-free 2 × 2 Shapley split of v3 − contextual GP on T1 (−3.67).**
- Per-term main-term structure: −1.12 [−2.96, +0.17].
- Decision weights: −2.62 [−5.63, −0.62].
- Their interaction: −1.25 [−2.00, −0.50].
- Rest (fully shared, evidence-weighted ARC-GP minus contextual GP): +0.08 [−1.58, +1.83].

With evidence weights, per-term structure alone is worth −0.50 [−2.25, +0.75]. The structures v3 selects explain why:
- On T1 its MAP routes ligand and solvent by the same full support (leaving group + boron reagent + similarity).
- Its Gibbs weights are diffuse (ESS 584 of 11,664) and put 0.08 of their mass in the shared-support space (prior 0.11).
- On H1 and H3 the MAP routes every factor by the same support on 25 of 31 and 9 of 9 targets.

So per-term structure pays only when averaged under decision weights, not by identifying a different attribute per factor.

### SEAM-GP: a continuously learned task metric (§3, §6.4)

**Design** (`chemharness/seamgp.py`; specification and gates pre-registered in `config_log.jsonl` before the run).
- *Kernels.* Each term's task kernel is $T_e = \pi_0 \mathbf{1}\mathbf{1}^\top + \sum_q \pi_q \exp(-\sum_g w_{q,g} d_g) + \pi_I I$ over distance groups $d_g$: attribute Hamming distances, fingerprint principal coordinates (computed on development campaigns only) and descriptors.
- *Stage A.* A penalised-evidence Laplace ensemble, with a hierarchy that shares relevance across terms and tables.
- *Stage B.* A Gibbs posterior $\propto p_A(\mathcal{S})^{\lambda} \exp(-\eta n L_{\mathrm{dec}})$, with $\lambda \in \{0, \frac14, \frac12, 1\}$ chosen by nested LOSO.
- *Stage D.* An effect-heredity meta-prior fitted leave-one-table-out across the development tables and the 235 static papers.
- *Static setting.* The zero-source plan is shared with the static setting.
- *Corner checks.* The v3 corner reproduces the stored v3 runs seed for seed on 138 of 138 targets. The contextual-GP corner matches to $5 \times 10^{-14}$.

Table: SEAM-GP on the development tables (138 targets): SEAM-GP minus comparator, pooled over targets [table-cluster CI].

| Comparator | ARC-GP v3 | v3, evidence weights | contextual GP | RGPE | MTGP | best heuristic (post hoc) |
|---|---|---|---|---|---|---|
| SEAM-GP − comparator | +0.14 [−0.37, +0.60] | −0.22 [−1.22, +0.09] | −0.36 [−1.76, +0.07] | −0.82 [−3.04, −0.15] | −1.01 [−3.68, −0.29] | +0.24 [+0.06, +0.84] |

**Gates.**
- *G1* (gain over evidence-weighted SEAM-GP ≤ −1.0) failed at −0.21. The threshold was also out of reach for v3 itself (−0.36). Fallback A, the v3 member set with SEAM-GP's Stage B, scored −0.24.
- *G2* (gain over v3) failed. The v3 member set with SEAM-GP's Stage B ties v3 (0.00 [−0.09, +0.05]).
- *G3* (mixture beats MAP) failed: +0.05.
- *G4* was inconclusive: one shared relevance vector is worse by +3.83 on T1, but the per-term relevances are not identified.
- *G5* (calibration of the learned relevances) failed. No term reached $\Lambda \geq 10$, interval coverage was 0.80–0.86 and split-half agreement 0.45.
- *G6* (static) failed: −3.8 points against the level rule on 71 crossed test questions (one-sided p = 0.80).

**Shapley split of SEAM-GP − evidence-weighted v3 on T1** over decision weights W, continuous members A, hierarchy H and learned $\lambda$ L:
- W −2.07 [−3.34, −1.04];
- H −1.01 [−2.14, −0.19];
- A +0.46;
- L +0.29.

Pooled over all tables these are −0.19, −0.15, +0.10 and +0.02.

**Learnability.** The index is $\Lambda_e = d_e C \hat\nu_e / p_e$, where $\hat\nu_e$ is the smallest eigenvalue of the whitened Fisher information per campaign and $p_e$ is the number of parameters.
- $\Lambda_e \approx 0$ for every context mode on every term; restricted to active directions it is at most 0.36.
- The one-parameter pooling model has $\Lambda$ from 1 to 238.

Continuous relevance is therefore not identifiable from 9–63 campaigns, and $\lambda$ mostly selects 0. Following the pre-registered fallback, the paper's method stays ARC-GP v3, and SEAM-GP's holdouts were not run.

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

**Contextual GP** [@krause2011contextual] (`scripts/arcgp/contextual_gp.py`). Kernel $k_z \otimes k_x + \sigma^2 I$ on all source and target observations, with $k_z = \sum_b \theta_b G_b$ ($\theta \geq 0$) over ARC-GP's context dictionary (universal, attribute match, similarity if present, identity; kernels not identifiable on the sources dropped) and $k_x$ the exponentiated Hamming kernel, so one task kernel serves every input direction. Hyperparameters by type-II maximum likelihood on the standardised sources of each target (three deterministic starts); the zero-shot mean gives the first two picks, then the standardised target observations with a vague intercept ($\nu^2 = 10$) and log-EI; budgets, seeds, metric and tie-break as for ARC-GP. Unit tests check the likelihood and gradient and the zero-shot conditional against dense computations. It was implemented and run on T1–T5 after the ARC-GP holdout run, and on the holdouts once under its own manifest (Appendix D). Fitted context weights (median over targets): T1 universal 0.267, leaving group 0.194, boron reagent 0.249, similarity 0.0001, identity 0.356; T2 0.247, halogen 0.217, arene 0.201, ring 0.0001, similarity 0.0001, identity 0.234; T3 0.135, steric 0.0324, electronic 0.0145, ring 0.0001, similarity 0.348, identity 0.0001; T4 0.00432, degree 0.192, activation 0.0587, cyclic 0.124, similarity 0.464, identity 0.291; T5 0.361, imidazole 0.0001, imidazole C2 0.0001, aryl bromide 0.0521, aryl-bromide class 0.0424, similarity 0.227, identity 0.0305; H1 0.0758, electrophile 0.151, nucleophile 0.257, identity 0.413; H2 0.366, substrate 0.384, solvent 0.0296, identity 0.0469; H3 0.453, concentration 0.0001, temperature 0.0162, similarity 0.142, identity 0.0001. Per-target comparison with ARC-GP (faster / slower / tied): T1 9 / 0 / 3, T2 4 / 4 / 7, T3 3 / 2 / 5, T4 13 / 2 / 22, T5 2 / 3 / 59, H1 8 / 13 / 10, H2 7 / 8 / 51, H3 2 / 0 / 7. The contextual GP itself beats RGPE and MTGP on T1 (6.33 versus 9.78 and 10.08); on H2a (descriptive) ARC-GP − contextual GP is −0.67 [−1.45, +0.15].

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

**Which structure predicts a held-out campaign?** Out of sample and without target steps, how well does each candidate structure for a main factor predict a held-out completed campaign (§3)?

Table: LOSO zero-shot predictive log density of a held-out campaign per main factor, gain over pooling (nats per campaign). Textbook role: written by an LLM assistant (post hoc on T1–T2, pre-registered on T5). Similarity: composite fingerprint kernel.

| Main factor ($d_e$) | Textbook role | Best single attribute | Other attribute | Additive pair | Similarity |
|---|---|---|---|---|---|
| T1 ligand (10) | leaving group | +1.80 (leaving group) | +0.06 (boron reagent) | **+5.66** | +5.60 |
| T1 base (6) | boron reagent | +1.07 (boron reagent) | −0.27 (leaving group) | **+1.37** | +1.10 |
| T2 additive (21) | ring (wrong) | +1.76 (halogen) | +0.20 (arene) | +4.21 | **+4.88** |
| T5 ligand (23) | imidazole | +2.70 (aryl bromide) | +0.59 (imidazole) | +4.41 | **+4.44** |

Transfer is additive across substrate attributes: the pair beats the better single attribute by 1.5–3.9 nats on the T1 ligand, T2 additive and T5 ligand. The textbook role is one term of the sum: where right it is the stronger single attribute, yet carries about a third of the signal on the T1 ligand; where wrong the data favour another attribute. Similarity approximates the sum when applied per factor, but as one weighting for all factors it is poor (Tanimoto corner 9.17 versus 2.67 on T1). The answer to the paper's question is therefore partial: condition knowledge transfers along attributes tied to the factor, not along one global similarity, but along additive combinations of them, of which the textbook role is one (Appendix G).

**Routing under one planner.** On Suzuki, textbook-role routing beat Tanimoto routing by −6.25 [−10.0, −2.9] experiments and text routing by −6.4 [−10.3, −2.8], but not data-learned routing (−0.50 [−1.6, +0.4]); DFT similarity routed per factor reached 4.0 against 10.2 with one weight per source in an earlier run of the planner, so the win is over *global* similarity, not over per-factor routing as such. On Buchwald–Hartwig textbook routing tied with Tanimoto (0.0 [−1.8, +1.5]) and beat uniform transfer (−2.1 [−4.3, −0.4]). On amide coupling and the two pre-registered tables no routing differed from uniform or from Tanimoto (all CIs include 0). These arms are corners of ARC-GP (§6.3; further corners in Appendix E). The transfer-kernel analysis agrees with the table below: Suzuki ligand profiles agree more when campaigns share the electrophile (+0.44 [0.21, 0.68]) and, separately, the nucleophile (+0.19 [0.01, 0.42]). The table omits two rows: the T1 solvent (textbook role boron reagent; boron reagent +0.93, leaving group −0.22, additive pair +1.09, similarity +0.93 nats) and the T2 base (textbook role none; halogen +0.25, arene +0.04, pair +0.73, similarity +0.44). For the T2 additive all four annotators named the ring; for the T5 ligand GPT-6.2-Sol had pre-registered the aryl-bromide class, which the data favour. Conjunctions of attributes add nothing to the additive pair.

## Application-framework details

The agent framework in which ARC-GP runs follows three principles from the algorithm: (P1) memory admits measurements only, because a memory of the model's own self-verified solutions carries no information about experimental outcomes (Proposition A.1); (P2) memory is keyed by design factor, so transfer can be routed per ANOVA term; (P3) model-supplied structure is a prior that data can overrule. Its sequential planner is ARC-GP; its static selector is ARC-GP's zero-source limit (§5). The framework also contains hand-designed rules, all described in this paper: the sequential heuristics (attribute, flat-attribute and similarity routing, data-learned routing, two gates and a ridge corrector; Appendix B), which are corners of ARC-GP (§5), and the static selector design-structured decoding (DSD), which transfers the best measured level of a precedent table, picks the design centre (Proposition 4) or falls back to the LLM; its rules are corners of ARC-GP-static (§5, Appendix B). The experiments below test the framework where ARC-GP's transfer structure does not act.

### Why memory must store measurements

RxnOptBench v0.2.6 [@ge2026rxnoptbench] has 1,587 multiple-choice questions (after removing biocatalysis tables) from 235 papers published 2025-01 to 2026-03; the task is to choose the highest-yield condition set. On a fixed subset of 503 questions (455 answered by every model), seven models whose identity we verified score GLM-4.5-Air 0.374, GLM-4.5 0.409 [@glm2025glm45], GLM-4.7 0.400, DeepSeek-V4-Pro 0.400 [@deepseek2026v4], GLM-5.3 (thinking) 0.398, GLM-5.3-Flash (thinking) 0.429 [@zhipu2026glmdocs] and DeepSeek-V4.1-Flash 0.411 [@deepseek2026apidocs] (random 0.303): 5.5 points over 15 months of releases, with per-model 95% CIs of about ±4.5 points. Four GPT models reached through a relay whose served identity we cannot verify [@openai2026gptrelay] score 0.431–0.470. Across all eleven, 22.6% of questions are wrong for every model (0.3% expected under independence), and two models that are both wrong choose the same wrong option 63% of the time (chance 41%). On the 549 all-varying questions a model-free design-centre rule (Proposition 4) scores 0.337 with random tie-breaks against 0.362 for the best LLM (random 0.177); LLM accuracy is 0.50–0.59 when the model picks the centre and 0.15–0.27 otherwise, and across four LLMs the accuracy ranking equals the centre-recovery ranking. Shuffling options changes DeepSeek-V4.1-Flash's choice on 37% of questions [@zheng2024robust; @pezeshkpour2023order].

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

### ARC-GP-static: the zero-source model on RxnOptBench

*Model.* See Appendix B (static corners). Hyperparameters (scope of the design, definition of the centre score, $s$, $\sigma$, gate $g$, $\alpha$, $\alpha_r$, $\beta$) are chosen per backbone and subset on the development split, the earliest 30% of papers by publication date (63 papers; 247 single-varying and 96 all-varying questions), by expected accuracy; test accuracy is on the other 147 papers (603 / 214 questions). ARC-GP-static accuracies are expected accuracies over exact ties of the decision score; DSD and the LLM arms use their published deterministic tie-breaks. Paired paper-clustered bootstrap CIs (2,000 resamples). Cached LLM outputs only; no new calls.

*Post hoc change (disclosed).* The first run offered only the candidate-only centre score (DSD's centre), and its test numbers were seen. A diagnosis on the development split alone then showed that in 104 of 247 development single-varying questions every precedent row sits at one candidate level: DSD transfers that level (80% correct), while the vague GP gives it the same posterior mean as every unmeasured level (the GLS intercept), so the choice falls to the LLM (53%). The second version adds the centre of the whole compiled table (candidates and measured rows) as a second definition of $c$, chosen on the development split like every other hyperparameter. The first version is reproduced exactly as the restriction of the grid to the candidate centre. The test numbers of the second version therefore test its hyperparameters, not this design choice.

Table: ARC-GP-static on the RxnOptBench test split (147 papers): accuracy (%) on single- / all-varying questions, and paired differences in points [95% CI].

| Backbone | DSD | ARC-GP-static, LLM prior | no LLM | prior − DSD | no LLM − DSD | first version (prior) − DSD |
|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | 64.5 / 41.6 | 62.6 / 43.1 | 59.7 / 41.1 | −1.9 [−5.7, +1.9] / +1.5 [−2.7, +5.7] | −4.8 [−9.2, −0.6] / −0.4 [−5.8, +5.2] | −14.8 [−20.1, −9.6] / −1.8 [−5.9, +2.7] |
| GLM-4.7 | 63.2 / 36.9 | 59.7 / 40.3 | 59.7 / 41.1 | −3.4 [−7.5, +0.2] / +3.3 [−1.1, +8.4] | −3.4 [−7.5, +0.2] / +4.2 [−2.4, +11.1] | −17.5 [−23.7, −11.3] / +3.3 [−1.1, +8.4] |
| GLM-4.5-Air | 63.2 / 36.9 | 61.3 / 37.9 | 59.7 / 41.1 | −1.9 [−6.6, +2.8] / +0.9 [−4.0, +5.8] | −3.4 [−8.0, +0.8] / +4.2 [−2.1, +10.9] | −15.8 [−22.0, −9.9] / +0.9 [−4.0, +5.8] |
| GPT-6-Luna | 64.0 / 38.8 | 63.0 / 39.7 | 59.7 / 41.1 | −1.0 [−5.2, +3.0] / +0.9 [−3.4, +5.5] | −4.3 [−8.5, −0.2] / +2.4 [−4.6, +9.5] | −13.3 [−18.5, −7.7] / +0.0 [−4.5, +4.5] |
| GPT-6.2-Sol | 65.8 / 40.7 | 63.1 / 39.2 | 60.4 / 41.0 | −2.7 [−7.0, +1.1] / −1.4 [−4.7, +1.6] | −5.5 [−10.0, −1.4] / +0.3 [−5.8, +6.5] | −13.6 [−19.2, −8.3] / −1.4 [−4.7, +1.6] |

Adding the with-precedents output as a second prior feature gives 61.3–65.8 / 38.7–42.0 on the test split, again level with DSD (differences −1.9 to +0.0 / −1.0 to +3.5, every CI including 0). On the full question set, which contains the development questions, ARC-GP-static with the LLM prior minus DSD is −0.4 to −2.7 points on single-varying and +0.7 to +3.6 on all-varying questions. Ablations on the test split: the posterior-mean decision instead of the probability of being best gives 60.0–62.7 / 37.9–42.6; fixing the design scope to the question gives 62.3–64.7 / 37.9–43.1, and to the whole table 59.7–63.1 / 37.9–43.1. The no-LLM model reaches 59.7–60.4 on single-varying questions, 1.2–1.4 points below the model-free rule, and 41.0–41.1 on all-varying ones, 3.4–3.5 points above it (every CI includes 0).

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

### Frozen LLMs: shared errors that do not transfer across papers (§3)

**Data and models.** Four frozen LLMs (DeepSeek-V4.1-Flash, DeepSeek-V4-Pro, GLM-4.5-Air, GLM-4.5) answered 1,587 RxnOptBench questions without measured rows: 1,038 single-factor and 549 all-factor questions from 235 papers, with biocatalysis removed.

**Accuracy and explained variance.**
- Top-1 accuracy is 0.365–0.413, against 0.301 for random choice.
- The best single model explains 9.7% of the within-question yield variance.
- A cross-validated combination of the four explains 12.8% and reaches 0.427.

**The models fail together.**
- 34.9% of the questions are missed by all four models (31.2% single-factor, 41.9% all-factor). If the errors were independent, 13.3% would be expected.
- On 42% of those questions the four models pick the same wrong option.

**Corrections learned on other papers explain at most 2% of the error.** We fitted residual corrections on other papers (ten folds split by paper), keyed by reagent identity, reagent class, controls, temperature and time, or literature popularity. They explain 0.5–0.7% of the residual variance, and 2.5–2.7% without the model. The figures are the same for near transfer and for far transfer to other reaction types.

**Other components of the error.**
- *Near-ties.* On 31% of the questions the best and second-best yields differ by at most 5 points.
- *Option order.* GLM-4.5 picks the first option on 61% of the questions, although it is correct on only 31%. Re-ordering the options changes DeepSeek-V4.1-Flash's choice on 37% of the questions, and order accounts for 33% of the variance of its own scores.

**The popularity hypothesis fails.** We tested whether models favour common reagents with two popularity measures: frequency in the 235 papers, and an LLM rating of 1,655 reagents. The correlation between the model prior and popularity is −0.01 for the first and −0.08 [−0.12, −0.04] for the second, so models do not favour popular reagents.

**What helps is denoising, not chemistry.**
- At least four rows of the same table: +1 to +3 points.
- Averaging over two option orders: +1.4.
- Averaging over models: +1.7.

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
7. **The contextual GP on the holdouts** (added after the frozen run) was level with ARC-GP on every holdout and nominally ahead on H1 (ARC-GP − contextual GP +0.42 [−0.74, +1.61]; §6.3).
8. **The primary heterogeneity index** H did not track ARC-GP's step gains on the 8 tables (Spearman −0.54, p = 0.18, against the contextual GP), nor did the first-pass pseudo-Bayes factor (−0.06) (§6.3, Appendix E).
9. **The LLM structure prior** gave no step benefit at any number of completed campaigns in the task stream (no CI excludes 0); attribute votes cannot act before three campaigns are complete (§6.4).
10. **The zero-source soft model** (ARC-GP-static) did not beat the heuristic it contains (all CIs include 0; single-varying point estimates 1–3.4 points lower), and its first version, with DSD's candidate-only centre, was 13.3–17.5 points worse on single-varying questions (§5).
11. **Per-term routing on the holdouts** (shared-support ablation, run once under its own manifest): no gain on any holdout (all Holm p = 1; Appendix E).
12. **A continuously learned task metric** (SEAM-GP): all six pre-registered gates failed on the development tables; relevance weights are not identifiable at 9–63 campaigns (Appendix E). Holdouts were not run.
13. **LLMs favour popular reagents**: not supported by either popularity measure (Appendix H).
14. **Prospective tables (pre-registered)**: ARC-GP did not beat the contextual GP on K or C, and per-term supports were worse than one shared support on K (Appendix D).

## Code and reports

Code (`arcgp.py`, `arcgp_static.py`, `tests/test_arcgp.py`, `tests/test_arcgp_static.py`, `tests/test_arcgp_studies.py`, `scripts/arcgp/`, including `synthetic.py`, `stream.py`, `heterogeneity.py`, `contextual_gp.py` and `static.py`), the per-experiment reports (`runs/results/arcgp/`, `runs/results/mech_role/`, `runs/results/baselines/`, `runs/results/scibench_harness/`), the role annotations, the pre-registration files with their hashes, the holdout and contextual-GP manifests and the list of candidate holdout tables are provided as supplementary material.

# ARC-Plug: An Effect-Space Plug-in That Lets Language Models Choose Reaction Conditions from Data

*Draft v11 — 2026-12-06.*

## Abstract

Chemical discovery searches a space of molecules and reaction conditions far too large to test, so every new reaction must be made to work within a handful of experiments. At each step, discovery is a few-shot decision, and how well these decisions use what is already known sets its pace and cost. Language models have been called the future of chemistry, and chemists increasingly hand these decisions to LLM agents. Yet how a substrate responds to a condition depends on mechanism: a condition acts on one step of the reaction, and two substrates respond alike only if they share the features that step sees. A model that reuses past reactions by how alike they look captures correlation rather than mechanism, and should fail where the two part ways. We tested this on 1,160 condition-selection questions from 235 papers and on public reaction tables. How alike two substrates look predicts how alike they respond only weakly (Spearman 0.23–0.27). LLMs shown measured rows of the question's own table score 3–18 points below a structured reading of those rows, and where the most similar past case misleads, LLMs given the similar cases score 4–10%. We propose ARC-Plug, a plug-in that lets a frozen LLM decide from measurements. Its engine, an attribute-routed multi-task Gaussian process, splits the condition grid into ANOVA terms and learns from data which substrate features each condition's effect depends on. A three-parameter gate, trained with the engine's own decision loss, fuses the engine's evidence with the LLM's answer, and the LLM never supplies values. In pre-registered tests with Qwen3-8B and Llama-3.1-8B, ARC-Plug improves on the same LLMs given the measured rows by 4–9 points on benchmark papers held out from every design choice. On nine held-out reaction tables it improves on the LLMs given the most similar cases by 10–11 points, and where the nearest case misleads, accuracy rises from 6% to 30%.

## 1. Introduction

Chemical discovery is a search through a space too large to enumerate. A single transformation spans thousands of possible substrates, each to be paired with a catalyst, ligand, base and solvent drawn from tens of options, and every combination costs an experiment. Even automated high-throughput platforms measure only a small fraction of such a space [@santanilla2015nanomole; @perera2018platform]. A new substrate is therefore made to work within a handful of experiments, chosen with the help of what earlier reactions have shown. At each step, discovery is a few-shot decision under a tight experimental budget, and how well these decisions use prior knowledge determines how many experiments a discovery costs.

Large language models have been called the future of chemistry [@white2023future]. They answer chemistry questions in plain language, plan and run experiments as agents [@boiko2023coscientist; @bran2024chemcrow], and are now asked directly to choose reaction conditions; a benchmark of such questions, drawn from recent papers, measures how well they do [@ge2026rxnoptbench]. As chemists hand more of these decisions to LLMs, what knowledge a model brings to them, and how it decides which past reactions are relevant, determines whether it saves experiments or wastes them.

A chemist does not transfer conditions between substrates because the substrates look alike. A condition acts on a particular step of the mechanism, and a substrate's response to that condition is decided by the features that step sees, not by the substrate as a whole. In the Suzuki–Miyaura coupling of Figure 1a, the ligand acts mainly on oxidative addition, which sees the leaving group: aryl chlorides, whose oxidative addition is slow, need the bulky, electron-rich phosphines that many aryl bromides do not [@martin2008buchwald]. The base acts on transmetalation, which sees the boron reagent: boronic acids, pinacol esters and trifluoroborates differ in how they are activated for transmetalation, so a base that suits one may not suit another [@lennox2014boron]. To choose a ligand for a new aryl chloride, a chemist therefore looks to other aryl chlorides, and to choose its base, to substrates with the same boron reagent: two different sets of related substrates for two conditions of one reaction. Relatedness is a property of two substrates *and a condition*, not of the two substrates alone.

@@FIG fig_mechanism.png|Figure 1. Relatedness depends on the condition. (a) In the Suzuki–Miyaura cycle the ligand acts mainly on oxidative addition, which sees the leaving group, and the base on transmetalation, which sees the boron reagent. (b) Real data from a 12-substrate × 308-condition screen [@perera2018platform] (development table T1). For the target 6-chloroquinoline + indazole boronic acid, three past substrates with almost the same fingerprint similarity differ sharply in how well their ligand and base effects (main effects on relative yield) predict the target's.@@

Figure 1b shows the same structure in measured data. For one target, three past substrates are almost equally similar by fingerprint (Tanimoto 0.79–0.82). The one that shares the target's leaving group predicts its ligand effect almost perfectly (r = 0.98) but not its base effect (0.14). The one that shares its boron reagent does the reverse (0.83 for the base). The one most similar by fingerprint gets the base effect backwards (r = −0.56).

A model that knows only surface facts — which substrates resemble each other in description (names, text, fingerprints), and which conditions worked for them — inverts this causal story. Sharing the feature a step sees is what makes two substrates respond alike to the condition acting there, and it also tends to make them look alike. The model reads the resemblance itself as the reason, and transfers a condition wherever substrates look alike. Where resemblance and the relevant feature agree, the shortcut works, which makes it hard to notice. Where the resemblance comes from parts the condition never sees, such as the shared quinoline and indazole cores of Figure 1, it fails outright, as the reversed base effect shows. The same shortcut is built into the standard ways of giving an LLM data. Retrieval-augmented generation and agent memories add the documents or solved problems closest to a question in text or embedding space [@lewis2020rag; @tang2025chemagent], and how much a past system informs a new one is a single number computed from how the systems are described, the same for every condition.

We tested whether current LLMs behave as this account predicts, and whether the usual remedies repair it (§3). We gave LLMs the measured rows of the question's own table, then added their own solved similar questions from memory, as chemistry agents do [@tang2025chemagent], and finally only oracle-correct solutions. None of these brings them to a structured reading of the same rows, which uses no LLM at all: shown the rows, they score 3–18 points below it, and oracle retrieval closes the gap on only one of three LLMs. Their accuracy tracks familiarity instead: on questions that no other LLM answers without data, they score at chance even with the rows in front of them. Across five reaction tables, how alike two substrates look predicts how alike they respond to conditions only weakly (Spearman 0.23–0.27), and on held-out tables, where the most similar past case misleads, LLMs given the similar cases score 4–10%. More data in the prompt and better retrieval change what a model is shown, not how it decides what is related.

This is the failure that RxnOptBench [@ge2026rxnoptbench] exposes. Its questions come from 2025 screening papers and each shows a few measured rows of the question's own table; answering from those rows requires knowing which differences between them matter, and the LLMs' accuracy follows what they already know rather than the rows. We use RxnOptBench to diagnose the problem and develop a remedy, and then test the remedy on benchmark papers and reaction tables that played no part in its design (§5).

Our remedy keeps the LLM and changes what it decides from (§4). ARC-Plug attaches to a frozen LLM a plug-in that reads measurements the way the mechanistic account above does: separately for each condition. Its engine, ARC-GP (ANOVA-term, Attribute-Routed Coregionalisation), splits a condition grid into the ANOVA terms of its factors and routes each term's transfer through its own task covariance over universal, attribute and similarity kernels. The learned weights say which substrate features decide how each condition's effect transfers; on the Suzuki table of Figure 1 they lean the way the mechanism does. This structure is identifiable from completed campaigns, and a single similarity provably pays a cost when conditions depend on different features. The plug-in meets the LLM at its output: a three-parameter gate fuses the LLM's probabilities over the candidates with the engine's evidence and is trained with the engine's own decision loss, so it can fall back on either. For LLMs that expose no probabilities, the same evidence is handed over as a short card in the prompt. The LLM never supplies values, and with no completed campaigns the engine reduces to the structured reading of a table's measured rows.

Our contributions are:
1. a diagnosis, on a public benchmark and on reaction tables, of why LLMs given data the way current systems give it — measured rows, similar cases, solved questions — fall short where relatedness in effect differs from resemblance in description (§3);
2. ARC-Plug, to our knowledge the first plug-in that lets a frozen LLM choose reaction conditions through relatedness learned from measurements, separately for each condition, with an identifiable engine and a gate trained by the engine's own decision loss (§4);
3. pre-registered evidence with two open LLMs on held-out benchmark papers and nine held-out reaction tables: ARC-Plug beats the same LLMs given the data, most of all where the nearest case misleads, and its engine alone beats three larger LLMs given the same data; we also report where the LLM's own knowledge does and does not add (§5).

## 2. Related work

**LLMs, retrieval and memory in chemistry.** Tool-using and autonomous agents [@bran2024chemcrow; @boiko2023coscientist], LLM surrogates and priors in Bayesian optimisation [@liu2024llambo; @hvarfner2022pibo; @han2025chembomas; @rankovic2026gollum; @tang2026sciselect], retrieval-augmented generation [@lewis2020rag] and self-improving memories [@ouyang2026reasoningbank; @zhang2026ace; @wang2025awm; @wei2025evomemory; @zhang2026memevolve; @suzgun2026cheatsheet; @liu2026trenchcoat] retrieve by proximity in text or embedding space. In chemistry these include ChemAgent [@tang2025chemagent] and a dual-stream memory system [@anonymous2026chemharness]; MEMIG [@jang2026memig] stores oracle-measured effects. We ask what such retrieval can supply to an LLM, and replace its metric by a learned one.

**Plug-ins and output-level fusion.** kNN-LM [@khandelwal2020knnlm] interpolates a language model's next-token distribution with one built from retrieved neighbours, and retrieval-augmented generation conditions the model on retrieved text. In both, what is retrieved is decided by similarity in a representation or text space. ARC-Plug also fuses at the output, but its evidence comes from a model that has learned, for each condition, which features make two reactions related, and its gate is trained with a decision loss rather than set by hand.

**Transfer, multi-task and additive GPs.** ICM and LMC [@bonilla2007multitask; @alvarez2012kernels], multi-task BO [@swersky2013multitask; @taylor2023mtbo] and RGPE [@feurer2018rgpe] learn one relatedness between tasks; task-feature kernels [@bonilla2007kernel] and contextual GP bandits [@krause2011contextual] use one context kernel for the whole response; meta-learned priors [@perrone2018ablr; @wistuba2021fsbo; @wang2024hyperbo] need many i.i.d. tasks, whereas reaction tables have 9–66. Additive and ANOVA kernels [@duvenaud2011additive; @durrande2013anova; @kandasamy2015addbo; @lu2022oak] decompose one task; ARC-GP gives each component its own coregionalisation, and exchangeable categorical kernels [@oh2019combo; @ru2020cocabo] fall under its Lemma 1. Its structures are task-side and weighted by generalised Bayes [@bissiri2016general], unlike input-side structure search [@duvenaud2013structure; @gardner2017additive].

## 3. Where LLMs given data fall short

**Static selection.** RxnOptBench v0.2.6 [@ge2026rxnoptbench] asks which of 2–10 candidate conditions gives the best outcome for a reaction from a 2025 screening table. We use its 850 single-factor questions (199 papers), whose candidates differ in one condition, and its 310 all-factor questions (182 papers). Each question shows 2–5 rows of the same table that were already measured. Comparing rows that differ in one condition gives that condition's effect, so the rows can be read as separable main effects. The *separable reading*, the structured reading of §1, does exactly this, with no LLM and no other data; it is ARC-GP with no completed campaigns (§4).

**LLMs underuse the measurements, and retrieval does not help.** Table 1 gives three LLMs the same question with and without the rows, and with solved similar questions retrieved from memory, the top three by TF-IDF [@tang2025chemagent]. Shown the rows, GLM-4.5-Air does no better than without them, and every model stays 3–18 points below the separable reading of the same rows, which uses no LLM. Retrieving the model's own solutions adds 1.5–8 points, and whether those solutions are correct barely matters. Even oracle retrieval stays 6–8 points behind on single-factor questions for two of the three backbones and 3–12 points behind on all-factor questions for all three; only on GLM-4.7's single-factor questions is it ahead, by 1.3 points (not significant). The answer lies in the question's own table, which a similar question from another paper does not share.

Table: Static condition selection on RxnOptBench, accuracy on single-factor / all-factor questions. The separable reading uses no LLM, so it is the same for every backbone. Last row: separable reading minus oracle retrieval, single-factor, points [95% paired paper-clustered CI]. DSD, a variant that falls back on the LLM's own answer when the rows do not decide (Appendix G), scores 0.629–0.647 / 0.394–0.410.

| Arm (same LLM) | GLM-4.5-Air | GLM-4.7 | GPT-6-Luna |
|---|---|---|---|
| no measured rows | 0.446 / 0.310 | 0.436 / 0.326 | 0.486 / 0.390 |
| measured rows in the prompt | 0.434 / 0.255 | 0.580 / 0.300 | 0.545 / 0.310 |
| + own solutions retrieved (ChemAgent-style) | 0.514 / 0.271 | 0.615 / 0.384 | 0.560 / 0.271 |
| + correct solutions only (oracle retrieval) | 0.532 / 0.316 | 0.622 / 0.390 | 0.553 / 0.300 |
| **separable reading** (ARC-GP, $C = 0$; no LLM) | 0.610 / 0.423 | 0.610 / 0.423 | 0.610 / 0.423 |
| separable − oracle retrieval | +7.8 [+2.3, +13.1] | −1.3 [−5.6, +3.3] | +5.7 [+1.0, +10.5] |

**LLM accuracy tracks familiarity.** Which questions do LLMs get right? Before computing any stratified number, we pre-registered a split by familiarity (Appendix D). A question is *familiar* to a backbone if at least three of the four other LLMs we ran answer it correctly without any rows, and *unfamiliar* if none does. Figure 2 shows the result.
- On familiar questions, LLMs are right without the rows (0.67–0.83), as often as the separable reading or more.
- On unfamiliar questions, all three LLMs shown the rows score at chance (0.24 against 0.25). The separable reading of the same rows scores 0.43–0.45.
- The LLMs' gap between familiar and unfamiliar questions exceeds the separable reading's gap by 25 points on GLM-4.7 and GPT-6-Luna (Holm p < 0.001), and by 6.5 points (not significant) on GLM-4.5-Air.

LLMs, in other words, are right mainly when the answer is already known, and the measurements in front of them do not make up for it.

@@FIG fig_familiarity.png|Figure 2. Accuracy on RxnOptBench questions that other LLMs answer correctly without data (familiar) or not at all (unfamiliar). Bars compare three LLMs shown the measured rows with the separable reading of the same rows, which uses no LLM. Dashed: chance. Strata were pre-registered; n = 381–413 familiar and 315–338 unfamiliar questions per backbone.@@

**Description similarity is not effect similarity.** Recall and retrieval both rank knowledge by closeness in description space. Whether two reactions are related for a condition is instead a property of effect space: do they respond to the conditions in the same way? On five held-out reaction tables (§5) we correlated each description similarity with the correlation of two substrates' responses across the condition grid, in a pre-registered analysis (Appendix E). The mean Spearman correlation is 0.23 for fingerprint Tanimoto, 0.27 for text similarity of the components and 0.27 for the number of matching attributes. On the Chan–Lam table, text similarity of the reactants is unrelated to effect similarity (0.03). The relatedness that ARC-GP learns from completed campaigns does better on held-out substrates (0.34), with the gain on the three tables that describe tasks by more than component identity.

**The structure that description misses is simple.** Where effects can be measured, most of their variance is separable. Main effects carry 0.64 of the effect variance on six multi-factor tables, and 0.75 of its reproducible part. Their dependence on the substrate is 0.27 universal, 0.33 tied to one to three attributes, 0.16 tied to fingerprint similarity and 0.24 specific to the campaign, and in 10 of 15 main terms a few attributes beat overall similarity (Appendix E). These are the regularities a model needs in order to transfer by effect rather than by description.

## 4. ARC-Plug: an effect-space plug-in for language models

ARC-Plug has two parts: an engine that reads measurements by learning relatedness in effect space, and an interface that hands the engine's evidence to a frozen LLM.

**Setting.** A *campaign* $c$ measures a response $y_c(x)$, such as yield, on a grid of discrete conditions $x \in \mathcal{X} = \prod_f [L_f]$ — for example ligand × base × solvent. It has a context $z_c$: substrate attributes such as the leaving group and, optionally, a fingerprint similarity. A question asks which of $n$ candidate conditions is best for a target campaign, given $C$ completed campaigns, a few measured rows of the target, or both.

**Engine: relatedness in effect space.** The engine, ARC-GP, splits the response into ANOVA terms — one per condition factor, plus their interactions — with orthogonal projectors $P_e$, and lets each term transfer through its own task covariance:

$k((c,x),(c',x')) = \sum_e K^{(e)}(c,c')\,P_e(x,x')$, with $K^{(e)} = s_e^2 \big( \pi_{e,0}\,\mathbf{1}\mathbf{1}^\top + \sum_{b \in S_e} \pi_{e,b}\, G_b + \pi_{e,I}\, I \big)$.

Each $G_b$ is a context kernel: an attribute match $G_a(c,c') = [a(c) = a(c')]$, or fingerprint similarity. The weights $\pi_e$ say how much of term $e$ is universal, how much is determined by a few features $S_e$, and how much is specific to the campaign. On T1 (Figure 1), the fitted weights of the base term sit mainly on the boron reagent (0.8), and those of the ligand term on the leaving group more than on the boron reagent (0.4 against 0.2; Appendix E). Every kernel that treats the levels of each factor exchangeably has this form (Lemma 1), so the model gives up no generality. Similarity retrieval, RGPE-type weighting and multi-task GPs are restrictions that apply one weight vector over past campaigns to every term (Appendix B).

**What the data can identify.** The levels of a factor act as replicates of its term's task covariance. Theorem 1 (Appendix A) uses this to show that the supports $S_e$ and weights $\pi_e$ — and so how the target borrows from each past campaign — are identifiable from completed campaigns before any target experiment, with evidence growing linearly in the number of levels. Proposition 1 prices the alternative: when two condition terms depend on different features, any model with one similarity for all terms pays an irreducible excess risk, bounded below by a heterogeneity index that can be estimated from data.

**Decision-focused weighting.** For each term the engine scores a lattice of additive supports in closed form, integrating out the scale, and weights whole structures by a generalised-Bayes posterior on decision loss, $w(\mathcal{S}) \propto \pi(\mathcal{S}) \exp(-\eta\, L_{\mathrm{dec}}(\mathcal{S}))$. The decision loss is the *walk loss*: with one completed campaign left out, the position of its first condition within 95% of its best when its conditions are ranked by $\mathcal{S}$'s prediction. It targets the structure that ranks the best conditions highest rather than the one that fits the bulk of the response (Proposition 2). Measured target rows update the mixture in closed form. With no completed campaigns the engine is the separable reading of §3.

**Interface: plugging the engine into an LLM.** The LLM is shown the question with the candidates labelled by letters and asked for one letter. Its probabilities $p_{\mathrm{LLM}}(o)$ over the candidates are read from its next-token distribution and averaged over the original and the reversed candidate order, which removes most of its position bias. The engine supplies a score $z(o)$ for each candidate (its probability that $o$ is best, or its predicted outcome), standardised within the question. ARC-Plug answers $\arg\max_o s(o)$ with

$s(o) = \log p_{\mathrm{LLM}}(o) + w\, z(o)$, with $w = \exp(t_0 + t_1 g + t_2 c)$,

where $g$ is the gap between the engine's two best scores and $c = 1 - H(p_{\mathrm{LLM}})/\log n$ is the LLM's certainty. The gate $t$ has three parameters and two corners: *LLM only* ($w = 0$) and *engine only* (the LLM breaks the engine's ties). It is chosen with the engine's own decision loss — the walk loss over the candidates of completed questions — which is the $\eta \to \infty$ limit of the structure weighting above. Whether to trust the engine or the LLM is therefore learned, not set by hand. For LLMs that expose no probabilities, the same evidence is given as a short *evidence card* in the prompt: the engine's score for every candidate and its ranking. In both forms the LLM never supplies values to the engine.

## 5. Experiments

**Benchmarks.**
- *RxnOptBench* (§3). The engine's few hyperparameters were set on the earliest 30% of its papers, so we report the 817 questions from the other 70%.
- *Nine held-out reaction tables*, built from public data, never used for a design decision, and turned into questions of the same form under pre-registered protocols (Appendix D). They are H1, C–N coupling [@santanilla2015nanomole]; H2, Ni-catalysed borylation [@stevens2022nib]; H3, direct arylation [@shields2021edbo]; K and C, two Open Reaction Database screens; and four tables no one in this project had seen before the protocol was written: a Suzuki informer library, a reductive amination screen, late-stage borylation and amide coupling.
- *Held-out questions.* For each target substrate, the question offers up to 24 conditions and asks for one within 95% of the best; the table's other substrates are completed campaigns. In the main setting the target has no measured rows (420 questions). A question is *misleading* when the most similar substrate's best condition is wrong for the target (300 of 420).

**LLMs and baselines.** Every baseline is an LLM, given the data the way current systems give it:
- the LLM alone, with no data;
- the LLM with the data in the prompt. On RxnOptBench these are the measured rows, which is the benchmark's own prompt. On the held-out tables they are the outcomes of the three most similar substrates on every candidate, which is what a retrieval-augmented agent would see;
- on RxnOptBench, also the LLM with solved similar questions retrieved from memory, ChemAgent-style, including an oracle memory of correct solutions (§3, Table 1).

The primary LLMs are Qwen3-8B [@yang2025qwen3] (thinking disabled) and Llama-3.1-8B-Instruct [@grattafiori2024llama3], run in bf16 and scored by their next-token probabilities. The larger GLM-4.5-Air, GLM-4.7 and GPT-6-Luna are reached through APIs that expose no probabilities.

**Protocol.** The comparison of ARC-Plug with each LLM given the data was pre-registered before any output of the two open LLMs existed: arms, scoring, gate and tests (Appendix H). The gate is cross-fitted, with five folds by paper on RxnOptBench and leave-one-table-out on the held-out tables. Differences are paired, with paper-clustered (RxnOptBench) or table-stratified (held-out) bootstraps and Holm correction over the two LLMs.

### 5.1 ARC-Plug against the same LLM given the data

Table: ARC-Plug against the same LLM given the data, accuracy (%); each cell gives Qwen3-8B / Llama-3.1-8B-Instruct. RxnOptBench: 817 questions from papers held out from every design choice. Held-out: nine tables, equal weight per table, no target rows (420 questions, 300 of them misleading). 95% CIs are in Appendix H.

| Method | RxnOptBench | held-out tables | misleading |
|---|---|---|---|
| LLM alone | 42.6 / 41.0 | 13.6 / 12.4 | 11.4 / 9.2 |
| LLM + data in the prompt (rows; 3 most similar cases) | 50.6 / 46.8 | 29.3 / 28.5 | 6.1 / 6.5 |
| **LLM + ARC-Plug** | **54.5 / 56.1** | **38.8 / 39.2** | **29.6 / 29.6** |
| LLM + ARC-Plug as evidence card | 56.5 / 55.7 | 41.1 / 39.3 | 31.8 / 29.9 |
| ARC-Plug − LLM + data, points | +3.9 / +9.3 | +9.5 / +10.7 | +23.5 / +23.1 |
| Holm-adjusted p | 0.0495 / < 0.001 | 0.001 / < 0.001 | (not tested) |

Table 2 gives the pre-registered comparison, and both of its hypotheses hold. On RxnOptBench, ARC-Plug improves on the same LLM given the measured rows by 3.9 points for Qwen3-8B, just inside the threshold (Holm p = 0.0495), and by 9.3 points for Llama-3.1-8B (p < 0.001). On the held-out tables it improves on the LLM given the three most similar cases by 9.5 and 10.7 points (p ≤ 0.001).

The gain is largest where similarity misleads. There the LLMs given the similar cases score 6%, below the 9–11% they reach with no data at all, because they copy the nearest case; ARC-Plug scores 30%. The evidence card, which needs no access to probabilities, does about as well as the fused model. It adds 6.0 and 8.9 points over the rows on RxnOptBench, and 11.7 and 10.9 over the similar cases on the held-out tables. It also makes the LLMs' answers consistent: the share of questions on which the two candidate orders give the same answer rises from 15–43% to about 80% (Appendix H).

### 5.2 Larger LLMs

Table: Larger LLMs given the data (earlier pre-registered runs, Appendix D) against the ARC-Plug engine with no LLM, accuracy (%), on the same questions as Table 2.

| Setting | GLM-4.5-Air | GLM-4.7 | GPT-6-Luna | ARC-Plug engine |
|---|---|---|---|---|
| RxnOptBench, LLM + measured rows | 38.6 | 50.8 | 46.5 | **54.9** |
| held-out, LLM + 3 most similar cases | 30.3 | 32.0 | 34.2 | **39.2** |
| held-out, misleading | 3.9 | 10.0 | 9.1 | **29.6** |

The engine alone also beats three larger LLMs given the same data (Table 3). It leads by 4–16 points on RxnOptBench and by 5–9 points on the held-out tables, and by 20–26 points where similarity misleads. The held-out lead over these LLMs was tested in three pre-registered looks. At the final look's level ($\alpha = 0.01$) it is significant for GLM-4.5-Air (p = 0.003), but not for GLM-4.7 (0.019) or GPT-6-Luna (0.081) (Appendix D). These LLMs expose no probabilities, so they receive the engine's evidence as a card. In pre-registered secondary tests (uncorrected), the card raises GPT-6-Luna by 8.4 points on RxnOptBench (48.2% → 56.6%, p = 0.001) and by 4.7 points on the held-out tables (p = 0.045), and raises GLM-4.7 by 4.7 points on the held-out tables (p = 0.038). It changes GLM-4.7 little on RxnOptBench (+1.2, not significant), where that model already reads the rows well (Appendix H).

### 5.3 Does the LLM's own knowledge add?

The fused model could in principle beat the engine alone by letting the LLM decide where it knows the answer. We pre-registered this as well, and it does not hold (Appendix H).
- *Fused model against the engine alone.* The two differ by −0.4 and +1.2 points on RxnOptBench. On the held-out tables the learned gate chose "engine only" in most folds.
- *The knowledge exists but cannot be identified at test time.* On questions that other LLMs answer correctly without data, the fused model beats the engine by 5.0 and 8.0 points; on questions that none answers, it loses 2.8 and 4.5.
- *A second rule.* We then pre-registered a rule designed on development papers only: when five LLMs answering without data agree unanimously, take their answer. On new papers it did not help (−1.4 points, p = 0.17). Where the five agree, they are right 62% of the time and the engine 69%, because on unfamiliar questions LLMs share their errors (Appendix G).

On new data, then, the decision should rest on the measurements, and ARC-Plug is how an LLM gets to them.

### 5.4 What matters in the engine

The ablations point to one conclusion: what matters is *which features* define relatedness, learned from measurements.
- *One shared structure.* Restricting the engine to one feature structure shared by all condition terms gives a contextual GP with the engine's kernels [@krause2011contextual]. On the five tables of the first held-out test it scores 50.4% overall against ARC-GP's 48.1%, but 17.8% against 37.9% where similarity misleads (Appendix D). A separate structure per condition pays off where conditions depend on different features, as on T1, and its gain tracks the heterogeneity index of Proposition 1 (Spearman −0.72 across ten tables, exploratory).
- *Decision-focused weights.* They help where the bulk and the tail of the response disagree, and tie or cost slightly elsewhere.
- *Learned rather than proposed structure.* An LLM prior over which feature a condition depends on gives no measurable benefit. A continuously learned task metric is not identifiable at 9–63 campaigns.
- *The engine on its own.* Used sequentially, as a transfer prior for Bayesian optimisation, the engine needs 0.9–1.3 fewer experiments than RGPE, a multi-task GP and uniform pooling on the five tables of the first held-out test (Appendix E).

## 6. Limitations

- **The LLM's knowledge.** In two pre-registered tests, the LLM's own knowledge did not add to the engine on new papers (§5.3): ARC-Plug's gain over the LLM comes from the measurements. We show *when* LLMs are right, not *how* they compute. The causal account in §1 is an interpretation consistent with these measurements, not a measurement of the models' internals, and familiarity is defined by other LLMs, whose errors are correlated.
- **Scale and access.**
  - The fused model was tested with two 8B open LLMs; larger LLMs were compared without access to their probabilities.
  - The held-out lead over the larger LLMs is significant for one of three at the final pre-registered threshold (Appendix D).
  - For Qwen3-8B the RxnOptBench gain is only just significant (p = 0.0495).
  - Llama weights came from an ungated mirror whose files have the same sizes as the official release, and GPT models were reached through a relay whose served identity we cannot verify.
- **Learned structure.** The engine's fitted weights on T1 lean the way the mechanism does, but its posterior over structures is broad at 12 campaigns. Its gain there comes from averaging many per-condition structures rather than from singling out one feature per condition (Appendix E).
- **Data.**
  - Separability is partial: it fails on the amide coupling T3, and the atlas is post hoc.
  - Several held-out tables sit near the metric's floor, and targets share sources, so CIs may be optimistic.
  - The held-out outcomes had been seen in earlier tests before the plug-in experiment, although nothing was tuned on them.

## 7. Conclusion

Chemical discovery is a sequence of few-shot decisions, and language models are increasingly asked to make them. How a substrate responds to a condition is set by the mechanistic step the condition acts on, so relatedness belongs to a condition, not to a pair of descriptions. LLMs given data the way current systems give it — measured rows, the most similar cases, solved questions — reuse it by resemblance and fail where resemblance misleads. ARC-Plug gives a frozen LLM an engine that learns from measurements which substrate features each condition's effect depends on, and a gate trained with the engine's own decision loss. In pre-registered tests it beats the same LLMs on a public benchmark and on nine held-out reaction tables, most of all where the nearest case misleads, and its engine alone beats larger LLMs given the same data. Its gains come from the measurements: on new papers, the LLM's own knowledge, even when several LLMs agree, did not add to them.

## AI Use Statement

The LLMs studied in this paper are experimental subjects. Qwen3-8B and Llama-3.1-8B-Instruct were run locally in the plug-in experiment (§5). GLM, DeepSeek and GPT models answered the static questions of §3 and §5, supplied the role hypotheses of the LLM-prior study, and served as backbones in Appendix G, called through provider APIs. In addition, Claude models (Anthropic) were used as research and coding assistants under the authors' direction. They:
- proposed and critiqued candidate algorithm designs, including the ARC-GP and SEAM-GP specifications, the plug-in and its gate;
- wrote the pre-registrations of the prospective tests;
- wrote and ran experiment code, including the ARC-GP implementation, the corner presets, the atlas, the synthetic and task-stream studies, the ORD decoder, the held-out protocols and the plug-in experiment on the authors' GPU machines;
- wrote the textbook role annotations used by the LLM-prior study (released with the code);
- drafted and edited text, and checked bibliography entries against primary records.

The authors are responsible for all content.

## Impact Statement

This work examines why language models given data the way current systems give it underperform on reaction-condition selection, and proposes a plug-in that lets a frozen language model decide from measurements, through a model that learns which features each condition's effect depends on. All experiments use public high-throughput datasets of common synthetic reactions (cross-couplings, C–N coupling, amide coupling, deoxyfluorination, borylation, C–H arylation, Chan–Lam coupling), a public condition-selection benchmark and synthetic Gaussian worlds; no new hazardous capability is introduced. Because the model reports which past campaigns informed which condition, and the framework admits only measurements and records the provenance of every decision, its recommendations are easier to audit. As with any reaction-optimisation tool, the methods could be applied to undesirable targets; we release code only, under the data licences of the datasets used.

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

**Proposition A.1 (self-verified memory carries no outcome information).** A memory $M_t$ admits past questions $X_1, \ldots, X_t$ with model outputs $S_i = f(X_i, \xi_i)$ whenever an admission signal $G_i = g(S_i)$ fires (self-judgement, or agreement of two streams). Then for any new question $X'$, $I(Y'; M_t \mid X', X_1, \ldots, X_t) = 0$, so no predictor that reads $M_t$ has lower Bayes risk for $Y'$ than the best predictor that reads $(X', X_1, \ldots, X_t)$. *Proof.* $M_t$ is a deterministic function of $(X_{1:t}, \xi_{1:t})$, and $\xi$ is independent of all outcomes given the questions; by the data-processing inequality $M_t$ is conditionally independent of $(Y_{1:t}, Y')$. $\square$ The proposition concerns information, not computation: under a finite budget a solution memory can still help by caching reasoning, so its gains should be compared with spending the same compute on fresh samples (Appendix G does so). A measured outcome $Y_i$, by contrast, carries information about $Y'$ whenever the two remain dependent given the questions.

**Proposition 4 (the design centre of a one-factor-at-a-time table; §4).** Let the candidates be a centre $c$ and one-factor deviations, $d_a$ on factor $a$, $D = \sum_a d_a$ in total, over $m$ factors. The centre shares $m - 1$ levels with every deviation, $D(m - 1)$ in total; a deviation on factor $a$ shares $D(m - 1) - (D - d_a)$. Whenever some other factor is varied ($D > d_a$), the centre is the unique maximiser, so a model-free rule recovers the standard condition. If the authors report that condition as the optimum, the rule answers correctly. In ARC-GP-static the centre score enters the prior mean as $\beta c(x)$, so the centre rule is the corner $\beta \to \infty$ with uninformative observations.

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

**Static corners (zero-source limit, §4).** ARC-GP-static (`arcgp_static.py`) is ARC-GP with $C = 0$: every term is private, Stage 1 is empty, and the target model is $y(x) = \mu + m(x) + \sum_e f_e(x) + \varepsilon$ with flat $\mu$, $f_e \sim \mathrm{GP}(0, s^2 (N/d_e) P_e)$ on the levels that occur in the question (pair terms with variance $g s^2$, $g = 0$ meaning main effects only) and prior mean $m(x) = \alpha z_{\mathrm{llm}}(x) + \beta c(x)$ (optionally $+ \alpha_r z_{\mathrm{refs}}(x)$, the LLM's output with precedents in the prompt). $c$ is the design-centre score of Proposition 4, over the candidates (DSD's centre) or, since the second version, over the whole compiled table. The decision is the candidate with the highest posterior probability of being best (the posterior mean is an ablation). DSD's rules are the following corners; agreement counts are over all precedent questions (GPT-6.2-Sol: the questions with parsed outputs, in parentheses), identical on every backbone except where stated.

Table: DSD's rules as corners of ARC-GP-static, with unit tests (`tests/test_arcgp_static.py`) and agreement on the real questions.

| DSD rule | ARC-GP-static corner | Unit test | Identical choices |
|---|---|---|---|
| design centre (all-varying) | $\beta \to \infty$, uninformative observations, $\alpha \to 0^+$ (LLM breaks ties) | `test_centre_corner_equals_design_centre` | 310 / 310 (303 / 303) |
| all-varying override (centre unless the relative prior prefers another option by more than $\tau$) | indicator feature $c = [x = \text{centre}]$, relative prior as LLM feature, $\beta/\alpha = \tau$, ties to the centre | `test_dsd_all_varying_is_an_exact_corner` | 310 / 310 (303 / 303) |
| LLM fallback; precedents-in-prompt output | $\alpha$ dominant; $\alpha_r$ dominant | `test_llm_and_refs_corners_equal_llm_argmax` | 850 / 850 each (831 / 831) |
| level rule (single-varying) | vague prior $\sigma^2/s^2 \to 0$, posterior mean, then table centre and LLM as lexicographic tie-breaks | `test_level_corner_equals_dsd_level_rule` | 608 / 608 where they must agree (595 / 595) |

The level corner differs from DSD's rule by design in three documented cases, where the GP uses information DSD ignores: the best measured row is not at a candidate level while another candidate level was measured (28–42 of 63–66 questions agree, by backbone), rows of the best level disagree while other levels were measured (GP: level mean; DSD: best row; 123–125 of 156–159 agree), and the best value is tied across levels (DSD: row order; 9–12 of 17 agree).

## Hyperparameters and implementation

@@FIG fig_arcgp.png|Figure 3. ARC-GP: the grid is split into ANOVA terms; each term picks a support from the additive lattice of context kernels; Gibbs weights on the leave-one-source-out decision loss weight the structures before any target data; target observations re-weight them, and EI is averaged over the mixture. Hand-designed transfer rules, the contextual GP and the static selector are special cases of the same model.@@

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

Effective structure counts and learning rates on T1–T5: $K$ = 11,664 / 78,608 / 78,608 / 578 / 33; mean $\eta$ = 2.61 / 2.54 / 3.17 / 1.19 / 0.67; effective sample size of the weights 584 / 5,049 / 2,503 / 164 / 10.3. The implementation is `arcgp.py` (numpy and scipy only), with presets `spec`, `v2`, `v2-amls`, `v2-main` and `v3`. (A3) holds on all five development tables (singular-value ratio 0.017–0.037). Conjunction kernels $G_a \odot G_b$ add at most 0.017 nats per held-out campaign and are off. In the walk loss of §4 ties are broken at random (expected position). The all-private (cold-start) structure $\mathcal{S}_\perp$ keeps mass $\varepsilon_0$ in Stage 2; the target noise variance is $\beta^2 s_t^2$.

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

**Metric and rule.** Steps to the first relative response ≥ 0.95 (budget + 1 if never), per-campaign mean over 5 seeds; secondary (declared in advance): mean simple regret over the budget, relative response of the first pick, zero-shot walk. Comparator rule (written before the run): among the corners applicable to every holdout (uniform, flat, data-learned; gated or main-only), the one with the lowest mean rank over T1–T5, ties broken by the mean ratio to the best heuristic. Scores (mean rank / mean ratio): uniform 4.1 / 1.69, uniform main-only 5.3 / 1.88, flat 2.7 / 1.50, flat main-only 3.3 / 1.60, data-learned 2.7 / 1.22, data-learned main-only 2.9 / 1.32; chosen: data-learned (gated). Pass rule: R1 and R2 as in §5.2, Holm family of 35 per primary arm. An earlier diagnostic plan had proposed a stricter criterion, that the CI of the difference to the heuristic exclude +0.5; it holds on H2 but not on H1.

**Manifest.** `runs/results/arcgp/holdout_manifest.txt` lists sha256 hashes of 20 files: the seven framework modules used (including `arcgp.py`), the three ARC-GP scripts and four sequential-evaluation scripts, `tests/test_arcgp.py`, the development result `dev_v3.json` that fixed the comparator, and the four holdout data files. The development run finished at 22:57:27 and the manifest was written at 22:59:09 on 2026-12-02; the manifest verified after the single run.

**Deviations.** (1) Before the freeze, `head -2` of the H1, H2 (ethanol) and H3 files displayed one outcome value each, and the dataset search printed overall outcome summaries (mean, sd, quantiles) of H1 and H2 (see Search above). (2) The synthetic study that was to choose v2's primary gate was not run before the holdouts; v2 keeps the tail-score gate, and both gates are reported. The study was run afterwards (Appendix E): it would have chosen the argmax-log-score gate, which on the holdouts was indistinguishable from the tail-score gate. (3) The LLM variant and the role and structure-gate corners were omitted because no annotations exist.

**Contextual GP (added after the run).** The contextual-GP baseline was implemented and run on T1–T5 after the ARC-GP holdout run. Its holdout protocol (`runs/results/arcgp/contextual_manifest.txt`, written 2026-12-02 23:25:11) fixes the code exactly as run on T1–T5, the same tables, loaders, budgets, seeds and metric, and the pairing with the stored ARC-GP v3 results; `holdout_manifest.txt` was left unchanged. Its single holdout run is its first; its Holm family is H1–H3.

### Prospective tables K and C (pre-registered)

**Protocol.** `research/prereg/holdout_v2_prereg.md` was committed to the project repository (anonymised for review) before the two Open Reaction Database files were downloaded. It fixes, in advance:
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
- **Caveat.** Familiarity is defined by other LLMs, whose errors are correlated with b's (Appendix G), so b's own no-data accuracy on unfamiliar questions (0.10–0.17) is below chance by construction. The test therefore relies on b *with rows* and on the LLM-free separable reading.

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

**Decision rule.** The pre-declared rule made the "LLMs answer by similarity" framing conditional on A1 or A2 holding on two backbones *and* on L-P1. A2 and L-P2 held, but L-P1 failed. The rule's third branch therefore applies:
- the paper reports that the static advantage beyond the benchmark is not established;
- the familiarity and similarity-dependence results appear as findings, not as the thesis.

The replication L2 (next section) did not change this: its primary test held on one of three backbones.

**Deviations** (logged in the addendum before any LLM call unless noted).
1. Similarity ties on H1 and H2, as above.
2. H3's "substrate" is the (concentration, temperature) setting.
3. Setting R draws the target rows from all cells.
4. On K, sources of the other reaction type ran a different catalyst at the same position, and their rows are annotated with it.
5. A smoke test of the non-LLM arms on 10 questions showed their stratum counts before the freeze.
6. Post-run: DeepSeek-Flash was not run.

### Test L2: prospective replication on four unseen public tables (pre-registered)

**Protocol.**
- `research/prereg/test_L2_prereg.md` was pushed before any download.
- The four files were downloaded with the user's approval and their sha256 recorded. An outcome-blind loader and addendum (`research/prereg/test_L2_addendum.md`) fixed the grids, attributes and prompts.
- A manifest froze code, data and questions. The frozen test-L code ran every arm once (`scripts/test_L2/`).

**Tables.**

| Table | Source (licence) | Tasks × grid | Questions (Z) |
|---|---|---|---|
| S | Cernak Suzuki informer, ORD (CC-BY-SA) | 84 halide–boron pairs × 12 conditions | 84 |
| R | Cernak reductive amination, optimisation set, ORD (CC-BY-SA) | 16 carbonyls × 48 (solvent 2 × Ti(OiPr)$_4$ 4 × AcOH 3 × volume 2) | 16 |
| B | Nippa late-stage borylation, GitHub (MIT) | 22 substrates × 24 (ligand 6 × solvent 4) | 22 |
| A | AIChemEco amide coupling, ORD (CC-BY-SA) | 120 of 253 qualifying pairs (fixed seed) × 94 conditions | 120 |

The completeness and constant-outcome rules dropped 20 tasks from S and 17 from B.

**Results** (setting Z; accuracy %, per table S / R / B / A, then pooled).

| Arm | S | R | B | A | pooled [95% CI] |
|---|---|---|---|---|---|
| copy the most similar source | 20.2 | 6.2 | 13.6 | 31.7 | 17.9 [12.8, 23.9] |
| ARC-GP (all sources) | 29.8 | 18.8 | 22.7 | 40.8 | 28.0 [21.2, 35.8] |
| ARC-GP, shared structure (contextual GP) | 33.3 | 25.0 | 9.1 | 40.8 | 27.1 [20.5, 34.4] |
| LLM + 3 most similar, GLM-4.5-Air | 21.4 | 6.2 | 13.6 | 33.3 | 18.7 |
| LLM + 3 most similar, GLM-4.7 | 29.8 | 0.0 | 18.2 | 38.3 | 21.6 |
| LLM + 3 most similar, GPT-6-Luna | 25.0 | 18.8 | 13.6 | 38.3 | 23.9 |

**Tests** (Holm over three backbones).

| Test | GLM-4.5-Air | GLM-4.7 | GPT-6-Luna |
|---|---|---|---|
| L2-P1 (Z, primary): ARC-GP − LLM-retrieval | +9.4 [+2.5, +16.8], Holm 0.021 | +6.4 [−1.0, +14.3], Holm 0.19 | +4.1 [−4.3, +12.4], Holm 0.34 |
| L2-P2 (Z): similarity gap, LLM − ARC-GP | −4.3, Holm 0.70 | −20.9, Holm 0.054 | +8.6, Holm 0.70 |
| L2-P1 (R) | +11.9, Holm 0.0495 | +9.4, Holm 0.0495 | +10.3, Holm 0.0495 |
| nine tables, L-P1 (Z) | +8.9 [+3.5, +14.3], Holm 0.003 | +7.2 [+1.9, +12.6], Holm 0.018 | +5.0 [−0.6, +10.7], Holm 0.080 |
| nine tables, L-P2 (Z) | +26.9, Holm < 0.001 | +9.1, Holm 0.11 | +28.1, Holm < 0.001 |

**Decision.** L2-P1 holds on 1 of 3 backbones, so the pre-declared strict branch applies:
- the static advantage beyond the benchmark is reported as not established;
- the familiarity and similarity-dependence results stay findings, not the thesis.

**Implementation choices** (fixed in the addendum before any outcome was read).
- The S grid is not a full factorial, so it is used as one 12-level factor.
- Two duplicated condition IDs in A were merged.
- Missing A cells are imputed as on the development tables and marked "not measured" in prompts.
- "$\alpha$-branched" was applied literally.
- DeepSeek-Flash was not run because the provider account had no balance.

### Test L3: final combined look (pre-registered)

**Protocol.**
- `research/prereg/test_L3_prereg.md` was pushed before any download.
- It declared a third and final look at the L-P1 question:
  - the primary test combines all qualifying held-out tables at two-sided $\alpha = 0.01$ per backbone, with Holm correction over three backbones;
  - the test holds if it holds on at least 2 of 3 backbones;
  - no further look will be run.

**Candidates.** Seven public ORD screens were downloaded and judged outcome-blind.
- Six failed the pre-declared design rule of at least 8 tasks sharing at least 12 condition cells:
  - three hold a single condition;
  - two hold a single substrate pair;
  - one holds 5 pairs;
  - one holds at most 8 cells per reaction type.
- One photochemistry informer library (18 aryl halides × 96 cells) qualified. The protocol requires at least two qualifying tables, so it was not used and none of its outcomes were read.

**Result.** The primary test ran on the nine tables of L and L2. ARC-GP − LLM-retrieval (setting Z):

| Backbone | Difference [CI] | Holm p | Holds at 0.01? |
|---|---|---|---|
| GLM-4.5-Air | +8.9 [+3.4, +14.5] | 0.003 | yes |
| GLM-4.7 | +7.2 [+1.7, +12.7] | 0.019 | no |
| GPT-6-Luna | +5.0 [−0.6, +10.6] | 0.081 | no |

Only 1 of 3 backbones holds, so the paper keeps "consistent in direction, not established".

**Secondary results.**
- In setting R, the test holds at 0.01 on 2 of 3 backbones.
- In the similarity-misleads stratum (300 questions), accuracy is 29.6% for ARC-GP and 3.9–10.0% for LLM-retrieval.

## Additional ARC-GP results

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

Table: Development tables (§5.2), post hoc: ARC-GP minus reference, mean [95% CI]; bold: Holm p < 0.05 (family: every reference × 5 tables; the later contextual GP forms its own family). Last row: difference of means to the best of the 16–22 recorded heuristic arms.

| ARC-GP minus | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| RGPE | **−7.12 [−10.58, −4.05]** | −1.03 [−3.45, +1.09] | +1.19 [−1.94, +3.86] | **−0.95 [−1.50, −0.44]** | −0.13 [−0.63, +0.37] |
| MTGP | **−7.42 [−11.17, −4.00]** | −1.60 [−3.80, +0.93] | −0.70 [−2.60, +0.60] | −0.62 [−1.22, −0.05] | −0.25 [−0.77, +0.28] |
| contextual GP | **−3.67 [−5.92, −1.75]** | −0.47 [−2.00, +0.67] | −0.40 [−4.00, +2.80] | −0.43 [−0.92, +0.00] | +0.05 [−0.05, +0.17] |
| textbook-role corner | −0.25 [−1.42, +0.92] | −0.07 [−1.20, +1.40] | +0.00 [−2.00, +1.70] | −0.50 [−1.07, +0.03] | +0.02 [−0.58, +0.62] |
| best heuristic (means) | −0.25 | +0.40 | +2.10 | −0.30 | +0.02 |

### Synthetic planted-structure study

@@FIG synthetic_main.png|Figure 4. Synthetic study. (a) Log posterior mass off the planted support against $d_e \times C$. (b) Excess zero-shot loss ($1 - \cos^2$ against an oracle with the true per-term weights) of per-term supports, one shared task kernel and uniform pooling, against $L$ ($C = 12$) and $C$ ($L = 16$). (c) Steps to 95% against $C$ and $L$, all arms. (d) Steps in four interaction regimes.@@

*Generator* (`scripts/arcgp/synthetic.py`; the model code is unchanged, and the oracle, shared and forced-transfer arms are assembled from its public objects). A world is $C$ source tasks and one target on an $L \times L$ grid (factors f0, f1; terms f0, f1, f0 × f1). Attributes a and b are drawn uniformly from three values per task (crossed in expectation); a fingerprint $\phi \sim \mathcal{N}(0, I_3)$ gives the similarity $\exp(-\Vert \phi - \phi' \Vert^2/6)$; the dictionary is ARC-GP's $\{0, a, b, s, I\}$. Per term, the columns of $B_e$ are drawn from $\mathcal{N}(0, s_e^2 K^\star_e)$ over all $C + 1$ tasks, with a planted support whose weights lie on ARC-GP's simplex grid and per-cell variance shares 0.4 / 0.3 / 0.3. Responses are $y_c = \mu_c + \beta_c (f_c + \text{noise} \cdot \varepsilon)$, clipped at 0, scored with the metric of §3. Planted (f0, f1, f0 × f1) supports: single (route a, route b, private); additive (route a+b, route b, private); similarity (sim, route a, private); private (private, route b, private); interaction (route a, route b, pool). Parts (a) and (b): 5 kinds × $C \in \{3, 6, 12, 24, 48\}$ × $L \in \{2, 4, 8, 16\}$ × noise $\{0.1, 0.5, 1.0\}$ × 200 replicates. Part (c): $C \leq 24$, noise $\{0.1, 0.5\}$, 50 replicates, one target per world, budgets 3 / 8 / 12 / 20 for $N$ = 4 / 16 / 64 / 256. Part (d): $L = 16$, $C \in \{6, 12\}$, noise 0.1, interaction share 0.5, 100 replicates in four regimes: I0, interaction private; I1, fully shared; I2, shared in the bulk plus a task-specific spike at the task's own best main-effect cell (the evidence says transfer, but transfer moves the top); I3, private in the bulk plus one shared spike near the top (the evidence says private, but transfer points at the optimum). The spike parameters were fixed by a zero-shot calibration (24 worlds per setting, no campaign outcome).

*Further results.* (a) With $C = 3$ the planted attribute kernel is identifiable on the sources in only 21–70% of worlds; otherwise the planted support is not in the class and counts as an error. The interaction world concentrates more slowly per unit of $d_e \times C$ (slopes −0.003 to −0.008, against −0.012 to −0.021 for the other kinds) but with the same slope in $d_e \Delta_{\min}$ (1.00–1.08). The private kind has slope 1.45–1.49 in $d_e \Delta_{\min}$. (b) Excess zero-shot loss of the shared model at $C = 48$, $L = 16$ by kind: single 0.020, additive 0.028, similarity 0.075 (0.13 on the similarity-routed term alone), interaction 0.023, private 0.001. (c) The two cells where v3 is more than 0.3 from the oracle-structure corner are $C = 3$, $L = 16$ (+0.40 [−0.09, +0.91]) and $C = 6$, $L = 16$ (+0.63 [+0.20, +1.06]; v3 − v2 +0.48 [+0.16, +0.79]). The decision weights do not identify structure: v3's Gibbs mass on the planted main supports is 0.07–0.19 at $L = 16$, while the Stage-1 evidence posterior reaches 0.21 / 0.50 / 0.81 / 0.98 for $C$ = 3 / 6 / 12 / 24 (walk losses nearly tie across nested supports); steps are unaffected. (d) In I2, v3 mostly blocks the interaction (P(transfer) 0.17–0.26) but stays behind keeping it private (v3 − main effects only: +1.01 [+0.00, +2.05] at $C = 6$, +0.81 [−0.11, +1.77] at $C = 12$). In I3, v3 transfers it (P(transfer) 0.81–0.87) and comes close to forced transfer (−0.29 [−0.78, +0.15], −0.33 [−1.01, +0.27]); a likelihood-based gate cannot do this, because a gate only moves mass towards private. In I0 the Gibbs weights stay near 50/50 on a private interaction, costing +0.51 [−0.19, +1.27] and +0.62 [−0.02, +1.28]. I1: no difference.

*v2's gate, the comparison that should have preceded the holdouts.* Both gates pass the pre-stated criteria, but the tail-score gate passes vacuously: its weight is 1.00 in I2, so it never blocks the harmful transfer (8.1–8.2 steps, as without a gate). The argmax-log-score gate blocks it (weight 0.20–0.25; −1.75 [−2.93, −0.62] and −2.79 [−4.07, −1.49] against no gate) at no cost in I1. Had this study preceded the holdouts it would have chosen the argmax-log-score gate; on the holdouts the two gates were indistinguishable.

*Caveats.* Worlds are Gaussian and inside ARC-GP's class (noise moves $\pi_I$ off the grid); one target per world; the zero-shot metric of (b) is degenerate for planted-private terms and for $L = 2$ ($d = 1$), which are excluded.

### Task-stream study (value of the LLM prior)

*Protocol* (`scripts/arcgp/stream.py`). For each table, 20 fixed random task orders; for $k \in \{1, 2, 3, 4, 6, 8\}$ the first $k$ tasks are sources and task $k + 1$ is the target. Arms: v3 without prior; v3 with the inclusion-tilt prior from the pooled votes (no new LLM calls) and $\rho$ from leave-one-table-out empirical Bayes (T1 0.05, T2 0.80, T3 0.25, T4 0.30, T5 0.50); the uniform, flat, data-learned and Tanimoto corners; RGPE; MTGP. At $k = 1$ the decision weights need at least two held-out sources, so both v3 arms use the evidence model, whose posterior with one source equals the prior. The evidence-preferred support of a main term is the MAP support of the Stage-1 evidence posterior fitted on all tasks of the table, without the LLM.

@@FIG stream_curve.png|Figure 5. Task stream, pooled over T1–T5 (100 orders). Left: steps to 95% on the next task against the number $k$ of completed tasks, all arms, with 95% bands for v3 with and without the prior. Middle: LLM prior minus no prior (steps; below 0 means the prior helps), pooled with 95% CI and per table. Right: Stage-1 posterior mass on the evidence-preferred support with and without the prior, and the share of main terms whose evidence-preferred support is identifiable from $k$ sources. Source: `runs/results/arcgp/stream_curve.png`.@@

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

@@FIG heterogeneity_scatter.png|Figure 6. ARC-GP's step gain against the primary index H (post hoc). Panels 1–3: the 8 tables (development: circles; holdouts: squares), gain over the contextual GP, RGPE and MTGP, with 95% campaign-bootstrap CIs and a weighted least-squares line. Panel 4: synthetic worlds ($L \geq 4$, 1,200 per kind), exact Het against the mean gain over the contextual GP, per world kind. The exploratory V1 is not plotted. Source: `runs/results/arcgp/heterogeneity_scatter.png`.@@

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

*Fitted weights on T1 (interpretation only; §1, §4).* We fitted ARC-GP's per-term covariance family (the per-term class above) to all twelve T1 campaigns. The MAP direction of each main term's shared part, i.e. its weights over the universal, attribute and similarity kernels with the campaign-specific part excluded, is: ligand, universal 0.3, leaving group 0.4, boron reagent 0.2, similarity 0.1; base, universal 0.2, boron reagent 0.8; solvent, universal 0.1, boron reagent 0.9. The posterior over supports is broad. For every term the most probable support is the full one (leaving group + boron reagent + similarity), with posterior 0.76, 0.43 and 0.41. In the sequential runs, ARC-GP's MAP structure routes the ligand and solvent terms by this full support. Its gain on T1 comes from averaging many per-term structures under the decision weights, not from selecting a different attribute per factor (`runs/results/arcgp/heterogeneity.md`, `runs/results/arcgp/ablation_shared.md`).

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

### Shared-support ablation (§5.3)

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

### SEAM-GP: a continuously learned task metric (§3, §5.3)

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

**Solution-memory baselines (application framework).** *ChemAgent-style memory* keeps the original's admission rule (the same model judges its own answer; only answers judged correct are stored) and stores the question, the chosen option and a one-line rationale; it retrieves by online TF-IDF top-3 instead of Llama-3 embeddings, omits the planning and knowledge memories and the evaluate-and-refine loop, and writes memory online in date order instead of from a development set. *Dual-stream memory, asymmetric* keeps the original's asymmetry: the memory-reading answer stream is verified by a memory-free CoT stream, and an item is stored only if both choose the same option (the original uses a 5% numerical tolerance); it has no program-execution stream (the task has no computable quantity), judge, stopping signal or within-question episodic memory.

## Application-framework details

The agent framework in which ARC-GP runs follows three principles from the algorithm: (P1) memory admits measurements only, because a memory of the model's own self-verified solutions carries no information about experimental outcomes (Proposition A.1); (P2) memory is keyed by design factor, so transfer can be routed per ANOVA term; (P3) model-supplied structure is a prior that data can overrule. Its sequential planner is ARC-GP; its static selector is ARC-GP's zero-source limit (§4). The framework also contains hand-designed rules, all described in this paper: the sequential heuristics (attribute, flat-attribute and similarity routing, data-learned routing, two gates and a ridge corrector; Appendix B), which are corners of ARC-GP (§4), and the static selector design-structured decoding (DSD), which transfers the best measured level of a precedent table, picks the design centre (Proposition 4) or falls back to the LLM; its rules are corners of ARC-GP-static (§4, Appendix B). The experiments below test the framework where ARC-GP's transfer structure does not act.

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

## Plug-in experiment (pre-registered)

*Protocol.* `research/prereg/plugin_prereg.md`, pushed before any output of the two open LLMs existed; its amendment log records every execution change before the corresponding output existed.
- *Arms.* A0, the LLM alone; A1, the LLM with the data in the prompt; A2, A1's prompt on RxnOptBench or A0's on the held-out tables, plus the evidence card; P, the engine alone; A3, A0 fused with P (primary); A3r and A3c, A1 and A2 fused with P.
- *Scoring.* Each prompt asks for one letter. A letter's log-probability is the log-sum-exp over its variants ("A", " A"). Each prompt is scored in both candidate orders and the two are averaged.
- *Gate.* The grid is $t_0 \in \{-6, -5.5, \ldots, 4\}$, $t_1 \in \{-2,\ldots,2\}$, $t_2 \in \{-4,-2,0,2,4\}$, plus the two corners. It is chosen by the mean normalised walk loss, with ties going to the smaller $|t|$. It is cross-fitted: five paper folds on RxnOptBench, leave-one-table-out on the held-out tables.
- *Tests.* Paired bootstraps (4,000 resamples, seed 20261207), Holm over the two LLMs. A hypothesis holds if it is positive on both LLMs with adjusted p < 0.05.

*Execution.*
- *Hardware and software.* Two DGX Spark machines (NVIDIA GB10), bf16, PyTorch 2.13, transformers 5.17.
- *One prompt at a time.* In the self-test, batched left-padded scoring deviated from a plain forward pass by up to 0.5 nats, while single-prompt scoring matched it exactly. Every prompt was therefore scored alone.
- *Weights.* Qwen3-8B, revision b968826d. Llama-3.1-8B-Instruct from the ungated `unsloth` mirror (revision 4699cc75), because the official repository was gated for the authors' account; its four weight files have the official byte sizes.
- *Size and time.* 11,766 prompts per model, taking 75.5 and 66.2 minutes.

Table: Pre-registered hypotheses: difference in accuracy, points [95% CI] (Holm-adjusted p).

| Hypothesis | Qwen3-8B | Llama-3.1-8B-Instruct | Holds |
|---|---|---|---|
| H1: RxnOptBench test papers, A3 − A1 | +3.9 [+0.1, +7.8] (0.0495) | +9.3 [+4.3, +14.4] (< 0.001) | yes |
| H2: held-out tables (Z), A3 − A1 | +9.5 [+3.7, +15.6] (0.0010) | +10.7 [+5.3, +16.3] (< 0.001) | yes |
| H3: RxnOptBench test papers, A3 − P | −0.4 [−2.3, +1.6] (0.6450) | +1.2 [−0.9, +3.2] (0.4890) | no |

Table: Qwen3-8B: accuracy (%) by arm, and A3 − A1 and A3 − P (points [95% CI]).

| Population | n | A0 | A1 | A2 | P | A3 | A3r | A3c | A3 − A1 | A3 − P |
|---|---|---|---|---|---|---|---|---|---|---|
| RxnOptBench, test papers | 817 | 42.6 | 50.6 | 56.5 | 54.9 | 54.5 | 55.2 | 56.4 | +3.9 [+0.1, +7.8] | −0.4 [−2.3, +1.6] |
| RxnOptBench, all 1,160 | 1160 | 42.9 | 51.6 | 57.5 | 56.0 | 56.2 | 56.7 | 57.7 | +4.7 [+1.4, +8.0] | +0.2 [−1.5, +2.0] |
| single-factor, test | 603 | 45.9 | 57.2 | 61.5 | 59.7 | 58.7 | 60.2 | 61.4 | +1.5 [−3.4, +6.2] | −1.0 [−3.4, +1.3] |
| all-factor, test | 214 | 33.2 | 31.8 | 42.5 | 41.1 | 42.5 | 41.1 | 42.5 | +10.7 [+4.8, +16.6] | +1.4 [−1.7, +4.8] |
| familiar (all papers) | 336 | 74.4 | 72.6 | 69.3 | 68.2 | 73.2 | 72.0 | 69.0 | +0.6 [−4.9, +6.1] | +5.0 [+2.3, +8.1] |
| unfamiliar (all papers) | 286 | 17.8 | 32.2 | 42.7 | 42.3 | 39.5 | 40.2 | 43.4 | +7.3 [+1.4, +12.5] | −2.8 [−6.2, +1.0] |
| held-out Z | 420 | 13.6 | 29.3 | 41.1 | 39.2 | 38.8 | 38.6 | 39.2 | +9.5 [+3.7, +15.6] | −0.3 [−0.8, +0.0] |
| held-out Z, misleading | 300 | 11.4 | 6.1 | 31.8 | 29.6 | 29.6 | 28.5 | 29.6 | +23.5 [+18.7, +28.5] | +0.0 [+0.0, +0.0] |
| held-out Z, similarity suffices | 120 | 15.5 | 72.3 | 73.0 | 73.0 | 72.0 | 74.9 | 73.0 | −0.2 [−9.3, +8.9] | −0.9 [−2.3, +0.0] |
| held-out R (4 target rows) | 381 | 14.0 | 33.9 | 41.5 | 41.8 | 41.4 | 40.9 | 41.8 | +7.5 [+2.1, +13.2] | −0.4 [−0.9, +0.0] |
| held-out R, misleading | 264 | 22.0 | 10.6 | 21.0 | 21.3 | 20.6 | 20.3 | 21.3 | +10.0 [+4.5, +15.5] | −0.7 [−1.6, +0.0] |

The gate chose "engine only" in 8 of 9 held-out folds and a mixture in all 5 RxnOptBench folds. Letter probability mass: 0.96–0.98 on RxnOptBench, 0.37–0.82 on the held-out tables. Agreement of the two candidate orders: A0 0.38 / 0.15, A1 0.43 / 0.38, A2 0.81 / 0.79 (RxnOptBench / held-out).

Table: Llama-3.1-8B-Instruct: accuracy (%) by arm, and A3 − A1 and A3 − P (points [95% CI]).

| Population | n | A0 | A1 | A2 | P | A3 | A3r | A3c | A3 − A1 | A3 − P |
|---|---|---|---|---|---|---|---|---|---|---|
| RxnOptBench, test papers | 817 | 41.0 | 46.8 | 55.7 | 54.9 | 56.1 | 55.8 | 55.7 | +9.3 [+4.3, +14.4] | +1.2 [−0.9, +3.2] |
| RxnOptBench, all 1,160 | 1160 | 40.3 | 46.8 | 56.6 | 56.0 | 57.2 | 56.8 | 56.6 | +10.3 [+6.2, +14.6] | +1.2 [−0.7, +3.0] |
| single-factor, test | 603 | 45.9 | 51.6 | 60.0 | 59.7 | 61.0 | 60.0 | 60.0 | +9.5 [+3.3, +15.4] | +1.3 [−0.9, +3.6] |
| all-factor, test | 214 | 27.1 | 33.2 | 43.5 | 41.1 | 42.1 | 43.9 | 43.5 | +8.9 [+1.0, +16.3] | +0.9 [−2.9, +4.9] |
| familiar (all papers) | 336 | 69.9 | 67.3 | 67.6 | 68.2 | 76.2 | 71.4 | 67.6 | +8.9 [+2.9, +14.9] | +8.0 [+4.3, +12.2] |
| unfamiliar (all papers) | 286 | 14.7 | 25.9 | 43.4 | 42.3 | 37.8 | 40.6 | 43.4 | +11.9 [+5.2, +18.3] | −4.5 [−7.8, −1.3] |
| held-out Z | 420 | 12.4 | 28.5 | 39.3 | 39.2 | 39.2 | 39.2 | 39.2 | +10.7 [+5.3, +16.3] | +0.0 [+0.0, +0.0] |
| held-out Z, misleading | 300 | 9.2 | 6.5 | 29.9 | 29.6 | 29.6 | 29.6 | 29.6 | +23.1 [+19.1, +27.5] | +0.0 [+0.0, +0.0] |
| held-out Z, similarity suffices | 120 | 24.3 | 65.9 | 73.0 | 73.0 | 73.0 | 73.0 | 73.0 | +7.0 [−3.5, +17.6] | +0.0 [+0.0, +0.0] |
| held-out R (4 target rows) | 381 | 15.5 | 33.2 | 41.7 | 41.8 | 41.8 | 41.8 | 41.8 | +8.6 [+3.6, +13.8] | +0.0 [+0.0, +0.0] |
| held-out R, misleading | 264 | 12.1 | 10.8 | 21.2 | 21.3 | 21.3 | 21.3 | 21.3 | +10.5 [+5.7, +15.4] | +0.0 [+0.0, +0.0] |

The gate chose "engine only" in 9 of 9 held-out folds and a mixture in all 5 RxnOptBench folds. Letter probability mass: 0.97–0.97 on RxnOptBench, 0.97–1.00 on the held-out tables. Agreement of the two candidate orders: A0 0.30 / 0.20, A1 0.31 / 0.36, A2 0.82 / 0.73 (RxnOptBench / held-out).

*Second test of the LLM's knowledge (H3′, `research/prereg/plugin_h3prime_prereg.md`).*
- *Design, on the 343 development-paper questions only.*
  - The open LLM's agreement across the two candidate orders did not separate questions where it beats the engine; it trails the engine by 14–21 points either way.
  - Unanimity of the five API LLMs answering without data did: on those 75 questions they were right 66.7% of the time against 59.6% for the engine.
- *The rule (U5).* If the five agree on one candidate, answer it; otherwise follow the engine. It has no fitted parameter.
- *Result on the 817 test-paper questions.* U5 − P = −1.4 [−3.4, +0.6] (p 0.173); not established.
  - The rule switched on 19.3% of the questions. There the LLMs were right 62.0% of the time and the engine 69.3%.
  - By stratum: familiar +9.7 [+6.0, +13.7], unfamiliar −16.7 [−22.2, −11.4].
- *No third attempt.* As pre-declared, no third attempt at this question is presented as confirmatory.

*Evidence card on API LLMs* (secondary; generation, the letter parsed from the reply, accuracy averaged over the two candidate orders):

| LLM | Population | n | A1 | A2 (card) | A2 − A1 (p) |
|---|---|---|---|---|---|
| GLM-4.7 | RxnOptBench, test papers | 817 | 54.9 | 56.1 | +1.2 [−2.4, +4.9] (0.511) |
| GLM-4.7 | held-out Z | 420 | 34.0 | 38.6 | +4.7 [+0.2, +9.2] (0.038) |
| GPT-6-Luna | RxnOptBench, test papers | 817 | 48.2 | 56.6 | +8.4 [+3.4, +13.5] (0.001) |
| GPT-6-Luna | held-out Z | 420 | 34.4 | 39.2 | +4.7 [+0.2, +9.2] (0.045) |

Both LLMs were also probed directly for token log-probabilities (`logprobs` requested); neither API returned them, so the fused arm A3 cannot be run on them. A1 here uses the plug-in experiment's letter prompt, so it differs from the earlier runs' yield-estimate elicitation in Table 3 (GPT-6-Luna 48.2% here, 46.5% there).

## Negative results

1. **Cross-paper residual memory of measurements.** Δacc between −1.3 and +1.4 points across 48 configurations; every CI includes 0.
2. **Alternative elicitation.** Pairwise HodgeRank [@jiang2011hodgerank] / Bradley–Terry [@bradley1952rank]: no gain at 7–10× the tokens; reference-anchored contrasts: −10.1 points; reasoning mode: no gain.
3. **Exact verification for structure elucidation.** On MolQuest [@han2026molquest] (70 real-data items, DeepSeek-V4.1-Flash), exact spectral constraints (formula, symmetry bounds on distinct carbon environments, ¹H integration packing) are sound on 95.7% of gold structures, and 62% of wrong answers violate one. Filtering 8 samples lifts accuracy from 24.3% to 38.6%, but LLM self-ranking of the same samples gives the same, and recall (the right structure appears among 8 samples only 51% of the time) bounds both.
4. **The first ARC-GP version** failed all three of its pre-specified checkpoints (Appendix E).
5. **Selection by leave-one-out log score** instead of the evidence (the first version's fallback) made T1 worse (6.08 versus 4.67 with main effects only).
6. **Decision-focused weights on the holdouts** did not differ from evidence weights (§5.2).
7. **The contextual GP on the holdouts** (added after the frozen run) was level with ARC-GP on every holdout and nominally ahead on H1 (ARC-GP − contextual GP +0.42 [−0.74, +1.61]; §5.2).
8. **The primary heterogeneity index** H did not track ARC-GP's step gains on the 8 tables (Spearman −0.54, p = 0.18, against the contextual GP), nor did the first-pass pseudo-Bayes factor (−0.06) (§5.2, Appendix E).
9. **The LLM structure prior** gave no step benefit at any number of completed campaigns in the task stream (no CI excludes 0); attribute votes cannot act before three campaigns are complete (§5.3).
10. **The zero-source soft model** (ARC-GP-static) did not beat the heuristic it contains (all CIs include 0; single-varying point estimates 1–3.4 points lower), and its first version, with DSD's candidate-only centre, was 13.3–17.5 points worse on single-varying questions (§4).
11. **Per-term routing on the holdouts** (shared-support ablation, run once under its own manifest): no gain on any holdout (all Holm p = 1; Appendix E).
12. **A continuously learned task metric** (SEAM-GP): all six pre-registered gates failed on the development tables; relevance weights are not identifiable at 9–63 campaigns (Appendix E). Holdouts were not run.
13. **LLMs favour popular reagents**: not supported by either popularity measure (Appendix G).
14. **Prospective tables (pre-registered)**: ARC-GP did not beat the contextual GP on K or C, and per-term supports were worse than one shared support on K (Appendix D).

## Code and reports

Code (`arcgp.py`, `arcgp_static.py`, `tests/test_arcgp.py`, `tests/test_arcgp_static.py`, `tests/test_arcgp_studies.py`, `scripts/arcgp/`, including `synthetic.py`, `stream.py`, `heterogeneity.py`, `contextual_gp.py` and `static.py`), the per-experiment reports (`runs/results/arcgp/`, `runs/results/mech_role/`, `runs/results/baselines/`, `runs/results/scibench_harness/`), the role annotations, the pre-registration files with their hashes, the holdout and contextual-GP manifests and the list of candidate holdout tables are provided as supplementary material.

**Commit hashes.** Pre-registrations and reports cite commit hashes from before a 2026-12-03 history rewrite, which removed one early file that quoted benchmark problem text. `research/prereg/COMMIT_MAP_history_rewrite.md` maps every old hash to its new one. Commit dates and messages are unchanged, so the order of pre-registration, download and analysis can still be checked.

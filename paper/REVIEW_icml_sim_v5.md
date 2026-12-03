# Review: Which Past Campaign Should Inform Which Factor? (ARC-GP)

## 1. Summary
ARC-GP gives each ANOVA term of a categorical design its own task covariance, a mix of context kernels. It averages over supports with closed-form source evidence, then reweights them by a Gibbs posterior on a leave-one-source-out decision loss. The theory claims per-term identifiability and a heterogeneity lower bound on the cost of a shared coregionalisation. Experiments show large post hoc gains on one Suzuki table, a pre-registered win over RGPE on one holdout, and ties with a contextual GP on every holdout.

## 2. Strengths
- A clean model. Because the target's context row is known, the structure exists before any target data, and Stage 1 is closed form and runs in CPU seconds.
- An exemplary protocol: a hashed frozen holdout, a pre-registered rule, Holm correction, and candid negative results.
- "Levels are replicates" gives a crisp identifiability rate, and the synthetic worlds confirm it.
- The decision weights target a measured bulk-versus-tail mismatch.

## 3. Weaknesses (most costly first)
1. **No held-out advantage over the relevant baseline.**
   - ARC-GP ties the contextual GP (H1 +0.42 [−0.74, +1.61]; slower on 13 of 31 targets) and the pre-selected heuristic, and v3 equals v2.
   - The only significant holdout win is over RGPE on H1.
   - The development gains are post hoc and come mostly from one 12-campaign table.
2. **The titular mechanism does not drive the gains.**
   - H does not track the gains, and H_cv covers 0 on every table.
   - In synthetic worlds, private worlds (Het = 0) gain most over the contextual GP.
   - v3 puts 0.07–0.19 of its mass on the planted supports.
   - H1 routes both factors identically.
3. **The theory is mostly standard or tautological.**
   - Corollary 1 is a triangle inequality.
   - Proposition 3 defines Het as the quantity it bounds.
   - The term in Proposition 1(b) is 0.63–0.79 on a [0,1] loss, so the bound is vacuous.
   - Theorem 1 covers the evidence weights, not v3.
   - The regret remark uses the GP-UCB bound, but the acquisition is EI.
4. **A missing ablation.** There is no shared-support ARC-GP on the real tables, so the effect of per-term routing is never isolated. RGPE starts from uniform pooling and the MTGP is rank 1, which inflates the T1 margin.
5. **Scope and scaling.** The method needs fully measured sources and exchangeable levels. It enumerates all K = (2^|D|+1)^m · 2^(2^m−m−1) structures, about 1.7×10^8 at four factors.
6. **Focus.** §7 (RxnOptBench), the agent-memory material and the "corners" of the authors' unpublished heuristics crowd out the method, and the prose is dense with jargon.
7. **Statistics.** LOSO targets share sources but are bootstrapped as independent, and the metric saturates (H3 has n = 9).

## 4. Scores
Overall **4/10**; confidence **4/5**; **P(accept) ≈ 0.10**. The work is rigorous and honest, but the clean evidence shows parity with a contextual GP, and the theory is thin.

## 5. Claims the evidence does not support
- "where factors transfer along different attributes it needs 7.1 fewer experiments than RGPE and 3.7 fewer than a contextual GP": `heterogeneity.md`. T1 ranks 4th of 6 on H, and private worlds gain most.
- "Gains where factor-specific transfer exists: … 1.39 fewer than RGPE on holdout H1": `holdout.md`. Both H1 factors are routed by electrophile+nucleophile on 25 of 31 targets, and `contextual.md` puts the shared kernel ahead on H1.
- "our earlier agent's heuristics … are exact corners of this one model": `static.md`. The level rule disagrees outside the 608 "exact" questions (28–42/66, 123–125/159, 9–12/17), and Table 4 needs oracle y/max y_t and similarity Schur powers.
- "per-term structure is identifiable" together with the Impact claim "ARC-GP reports which past campaign informed which factor": `synthetic.md` (c) says "The decision weights do not identify structure".
- "Proposition 2 (no negative transfer)": this is a log-loss bound. `synthetic.md` (d) I0 shows +0.51/+0.62 steps, and `dev_v3.md` has T3 behind RGPE.
- "Decision weights help where the bulk-versus-tail mismatch bites": this rests on post hoc dev means. `holdout.md` gives v3 − v2 with every CI including 0.
- "nothing else was seen" (§8): Appendix D admits that H1/H2 outcome summaries were printed, and `holdout.md` repeats the stronger claim.

## 6. Fixes (no GPU, no new data)
1. Reframe the paper as parity without hand-picking, with routing as a hypothesis, and drop the first two claims in §5. (+0.5)
2. Cut §7 and the agent appendices, and add an algorithm box, the assumptions (full grids, exchangeable levels) and the scaling limits. (+0.5)
3. Correct the theory: rename Proposition 2, recast Proposition 3, state Proposition 1(b)'s numerical value, restrict Theorem 1 to v2, and number the results in order. (+0.3)
4. Run the shared-support arm on CPU (the arm is in `synthetic.py`) and decompose T1's gain with the existing arms. (+0.5 to +1)
5. Reconcile the holdout-peek disclosures and add win/tie/loss counts to Table 2. (+0.2)
6. Rename the framework and write the self-references in the third person. (+0.2)

Together these fixes would likely give about 5/10 (P ≈ 0.18).

## 7. Formatting and compliance
- "Our agent framework, ChemHarness" alongside the citation "Anonymous. ChemHarness … ICLR 2027", described as a coincidence, invites an anonymity query.
- "Our earlier agent/selector" refers to uncited prior work in the first person.
- The results are numbered out of order: Proposition 3 comes before Propositions 1–2.
- Figure 2 repeats the panel labels (b) and (c), its fonts are tiny, and the captions carry repository paths.
- Several references lack page numbers.
- The page limit, statements and fonts comply.

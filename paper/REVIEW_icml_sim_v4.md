# Simulated ICML 2027 review (v4)

## 1. Summary
The paper tests whether reaction-condition knowledge transfers along mechanistic roles or along similarity on five HTE tables, two pre-registered; roles win only on Suzuki. The authors then argue, from flat accuracy across 11 LLMs and a data-processing bound, that memory must store measurements; their decoder (DSD) beats solution memories on RxnOptBench for two of three backbones, and a separate method (H3) adds 2–4 points on SciBench-chem.

## 2. Strengths
- A sharp, falsifiable question, reported honestly, negative results included.
- Careful statistics: paired, clustered bootstrap CIs, permutation tests, a leakage control, checks for aliased model names.
- Informative memory ablations: self-judged admission equals admitting everything (+0.3 [−1.7, +2.3]); one CoT call reproduces the gain.
- The design-centre diagnosis (§4.2) is useful to RxnOptBench users.

## 3. Weaknesses (most costly first)
1. **The contribution is spread thin.** Eight pages hold a role study, a model-generation study, a benchmark artefact, a five-layer system, DSD, H3 and NMR verification, none at ICML depth. The "memory" of the title does not produce the static gains: cross-question measurement memory gives −1.3 to +1.4 (App. B).
2. **The one positive role result rests on little data and is confounded.** The 12 Suzuki campaigns are 4 leaving groups × 3 boron species, so "shares the role feature" means "shares the electrophile". The paper's own controls close most of the gap: per-factor similarity routing needs 4.0 experiments (Table 7) and data-learned routing 3.4, against 2.9 for roles (+0.50 [−0.4, +1.6]). Those roles were post hoc; 12 tests, no multiplicity correction.
3. **The static gains come from how the benchmark was built.** DSD copies the best precedent's level or picks the centre of a one-factor-at-a-time table, and the LLM adds at most about 3 points. That reflects how papers lay out screening tables, not a predictive method. On GLM-4.7, DSD ties the memories on accuracy and loses on utility (−2.4 to −2.7).
4. **Standard ML baselines are missing.** There is no multi-task or transfer BO (RGPE and MTBO are cited, not run) and no LLM optimiser.
5. **Model identity and reproducibility.** The GPT backbones come through a third-party relay whose served identity is unverified. An LLM assistant wrote the textbook roles and the internally hashed pre-registration.
6. **The theory is thin.** Props. 1–4 restate known results: the data-processing inequality, the Hedge bound, bias from pooling, and the medoid of a one-factor-at-a-time design.
7. **Name collision.** The system shares its name with the ICLR'27 baseline it is compared with, inviting dual-submission suspicion.

## 4. Scores
Overall **4/10**, confidence **4/5**, P(accept) ≈ **12%**. Careful and honest, but the main hypothesis is mostly refuted on little data, and the headline gains come from a benchmark artefact.

## 5. Unsupported or overstated claims
- **"Only on the Suzuki coupling does a role clearly beat similarity … 2.9 experiments versus 9.2."** Against data-learned routing the difference is −0.50 [−1.6, +0.4] (`mech_role/summary.md` §4), and the role feature is just the electrophile's identity (`scripts/mech_role/tables.py` l.54).
- **"a model-free design rule that the LLM improves by 0–3 points."** The rule breaks ties with the LLM prior (`chemharness/decode.py`: `prior[S]`, `tiebreak=prior`). That is why Table 3's rule column changes with the backbone (0.613–0.635).
- **"a model-free design-centre rule scores 0.357 versus 0.362 for the best LLM … (Fig. 2c)."** Fig. 2c's own rule line is 0.282 on 149 questions, where the best LLMs reach 0.362 (`gen/gen_axis.md`). The 0.357 figure comes from a different set of 549 questions and four models (`brainstorm_A/REPORT.md` §2.1).
- **"DSD beats … dual-stream memory by +13.1."** The paper does not disclose how this baseline was built: its stream 1 is the plain-prompt answer and stream 2 is text CoT, not a program. The closer `dualstream_asym` variant (0.532/0.303) would cut the margin by about 3 points (`baselines/REPORT.md`, note 2).
- **"beats every ChemAgent variant and self-consistency by 2.6–4.4 points (CIs exclude 0)."** This holds on GPT-6-Luna only. On GPT-6-Sol the margin over ChemAgent is +2.4 [−0.4, +5.5]; on GPT-6.2-Sol it is +0.0 (`scibench_harness/REPORT_H3.md` §4).
- **"whole-condition transfer needs 9.4 experiments versus 14.4."** The difference is −5.0 [−11.6, +1.1] (`mech_role/summary.md` §5). Likewise, "improves on naive transfer on all three large tables" fails on amide coupling: −5.3 [−12.3, +2.2] (`hte3/forms.md`).
- **"textbook … roles fail … on both pre-registered tables."** The textbook attributes are significant on 3/3 pre-registered features (`mech_role/summary.md` §3). What fails is the role-versus-similarity test.

## 6. Fixes (no GPU)
1. Refocus on role-versus-similarity transfer plus the memory ablations, move H3 and App. B out, and rename the system. **+0.5–1**
2. Put the fair controls (per-factor similarity, data-learned routing) in the main text with CIs, state that the Suzuki role is the electrophile's identity, and apply Holm correction over the 12 tests. **+0.5**
3. Add a multi-task GP or RGPE arm to Table 1. The tables have at most 308 conditions, so it runs on CPU. **+0.5–1**
4. Report a truly model-free rule (random tie-break, from cached records), relabel the current one, and recompute §4.2 and Fig. 2c on one question set. **+0.25–0.5**
5. Use `dualstream_asym` as the dual-stream baseline, disclose how both memory baselines were built, and limit the SciBench claims to GPT-6-Luna. **+0.25**
6. Clean up the numbers: use one planner run for Tables 1 and 6 and Prop. 3, mark non-significant results and remove their bold, update the stale "78.2 vs 77.9" (now 78.3 vs 78.3), and give the minimum detectable difference behind "flat". **+0.25**

## 7. Formatting and compliance
- Compliant: 8-page body, statement placement, single PDF, Type-1 fonts, caption placement.
- Figs. 1, 2 and 4 are raster images; ICML asks for vector plots. Fig. 2's labels are tiny and overlap, and 2(b) has no legend.
- The abstract (about 200 words) is dense with numbers.
- Some references lack page numbers (Wei 2022, Geifman 2017, Swersky 2013).
- Citing a same-named anonymous paper risks a dual-submission query.
- Table 3 omits that the GPT rows use 831/303 questions.
- Appendix E runs one line onto page 15.

# Simulated ICML 2027 review: "Does Reaction-Condition Knowledge Transfer Along Mechanistic Roles or Along Similarity?"

## 1. Summary

The paper asks whether reaction-condition knowledge transfers between substrates along a factor's mechanistic role rather than along structural or text similarity, tested by a transfer-kernel regression and sequential planning on five HTE tables, two "pre-registered". It argues (Prop. 1) that self-verified solution memories carry no outcome information, and presents ChemHarness, whose memory admits only measurements keyed by design factor and routed per factor, evaluated on RxnOptBench precedent subsets (Tables 2, 4), HTE campaigns (Table 3) and SciBench-chem (Table 5). Roles beat similarity on Suzuki, tie on Buchwald-Hartwig and fail on amide and both pre-registered tables; DSD beats solution memories by 9-13 points on two backbones; the SciBench gain is narrow.

## 2. Strengths

- A falsifiable, chemistry-literate question. The Suzuki ligand result (+0.68 [0.18, 1.19], permutation p = 0.001; 2.9 vs 9.2 experiments) is a clean positive.
- Honest reporting: pre-registered failures, "the gate behaves as a safety device", flat learning curves, n.s. frontier results.
- The section 6.3 dissection of solution memories (self-judged admission = admit everything; one CoT call reproduces the gain; oracle admission adds 2.8) is a useful negative result.
- Many baselines, paired and clustered CIs, equal-call comparisons, two vendors.

## 3. Weaknesses, ranked by cost

1. **The "chemist" roles were not written by a chemist.** `runs/results/mech_role/prereg_ch_arylation.md` l.8: "the author of these roles (an LLM agent, Claude)"; `roles_chemist.md` l.1-4 labels the three old-table roles "POST HOC ... not blind to the data". Section 3's "chemist and LLM role annotations", "the data support 10 for the chemist" and the abstract's "roles assigned by chemists ... are often wrong" misdescribe the annotation, and 9 of 12 "supported" features were written after those tables had been analysed. Reviewers will treat this as an integrity problem.
2. **The theory is not in the paper.** Props. 1-4 are invoked nine times (Table 1, sections 1, 4.2, 6.4) but never stated; Appendix E points to `research/THEORY.md`. Prop. 1 is a one-line data-processing inequality and Prop. 2 is textbook Hedge: modest when stated, unreviewable when not.
3. **The headline question is answered on one table.** Role beats similarity on Suzuki only; BH ties (4.5-4.9); amide fails; both pre-registered kernels fail H1, and the pre-registered sequential test sits at the floor by design (2.5-3.4 vs about 6; budget 8 on 20-24 conditions). The Suzuki base number in the text is the uncontrolled estimate (see section 5), and the report says roles explain at most about 25% of agreement variance.
4. **"Memory" does little work on the static benchmark.** DSD beats the model-free design rule by 1-3 points (Table 2: 0.649 vs 0.631, 0.633 vs 0.625, 0.668 vs 0.635); +19.4 is against a weak prompt baseline. Cross-question measurement memory is itself negative (App. B.1: -1.3 to +1.4, every CI covers 0), so section 6.3 compares a rule on in-prompt rows with a cross-question memory, not two memories. The final configuration is never named: Table 3 bolds the no-role "flat + hybrid" arm (5.9) while the abstract's 2.9 (rule/auto) is absent from the table.
5. **Gains vanish on stronger backbones.** GLM-4.7 n.s. (2.6-5.2), GPT-6.2-Sol single-varying +2.5 n.s., SciBench frontier 0.0. The section 4.1 "flat generation" argument rests on GPT models from an unnamed relay with unverified identity, the aliasing the authors caught for GLM.
6. **Pre-registration is thin.** Hashes written 02:39:27; `kernel/ARYL.json` produced 02:39:46 and `DEOXYF.json` 02:39:57 by the same agent, no external registry. Citing Nosek et al. for this invites pushback.
7. Scope sprawl: L5 verification, Audit and MolQuest (App. A, "no gain") add length without evidence.

## 4. Scores

- Overall **4 / 10** (borderline reject); confidence **4 / 5**.
- P(accept) **about 20%**: interesting question and honest data, but the central annotation is misdescribed, the theory is absent, and the positive evidence covers one of five tables.

## 5. Claims the evidence files do not support or overstate

- "roles assigned by chemists and frontier LLMs are often wrong" (Abstract); "chemist and LLM role annotations" (section 1); "the data support 10 for the chemist" (section 3). `mech_role/prereg_ch_arylation.md` l.8, `roles_chemist.md` l.1-4: written by Claude; three tables post hoc.
- "Base agreement rises with a shared boron species: +0.73 [0.20, 1.16]" (section 3). `mech_role/REPORT.md` l.28: +0.38 [-0.47, 1.12] with similarity controlled; +0.73 is the marginal "same nucleophile" value (l.45); l.48: text similarity encodes the same feature (corr 0.69).
- "beats ... by 9.1-14 points across two LLM vendors" (Abstract) vs "9.1-13" (section 1). `baselines/REPORT.md` pooled deltas: 12.0 / 13.1 (Air), 10.1 / 9.1 (Luna); 14 appears only on one subset; l.137 says the stronger-backbone advantage "cannot yet be written".
- "fixed subset of 499 questions ... GLM-4.5-Air 0.385, GLM-4.7 0.405, DeepSeek-V4-Pro 0.399, GLM-5.3 0.401, GLM-5.3-Flash 0.433, DeepSeek-V4.1-Flash 0.417" (section 4.1). `gen/gen_axis.json`: n_subset 503, n_common 455; 0.374, 0.400, 0.400, 0.398, 0.429, 0.411. Fig. 2 plots the file's values.
- "H3 therefore matches or exceeds the 3-call competitors with fewer calls" (section 6.4). Dual-stream is a 2-call arm at 79.9 vs H3 81.4 at 2.33 calls, one run, no CI (`REPORT_H3.md` l.26).
- "6-8 experiments versus 16.6 for random" (section 6.2). `hte3/forms.md` l.33: 16.37; Table 3 says 16.4.
- Table 1 P2 "stores 83% known and 17% wrong items" is SciBench (`e6/REPORT.md`); on the paper's own task admission precision is 0.48-0.49 (section 6.3).

## 6. Fixes that need no GPU (priority order)

1. Rename "chemist roles" to "textbook roles written by the authors' LLM assistant"; mark the nine old-table roles post hoc in section 3 and Fig. 1; count "supported" separately for post hoc (8/9) and pre-registered (2/3). Removes the integrity risk: +1.
2. State Props. 1-4 with proofs in an appendix (half a page from THEORY.md); soften Prop. 1 to "no outcome information; compare gains at equal compute": +0.5.
3. Replace +0.73 with +0.38 [-0.47, 1.12] and say plainly: role beats similarity on the Suzuki ligand, is confounded with text on the Suzuki base, ties on BH, fails elsewhere; adjust the abstract accordingly: +0.5 (prevents a -1).
4. Add rule/auto (2.9), Tanimoto (9.2) and text (9.3) rows to Table 3 and name one final ChemHarness configuration evaluated on all three tables: +0.5.
5. Reframe section 6.3 as "rule on in-prompt measurements vs solution memory", move App. B.1 into it, and report DSD minus design rule with CIs in Table 2: +0.5.
6. Reconcile section 4.1 with `gen_axis.json` (503/455, 0.374 ...); name the relay or drop the GPT models from the generation argument: +0.25.
7. Cut L5/Audit and App. A to one paragraph; spend the space on Fig. 1 (never cited) and the propositions: +0.25.
8. Cheap API rerun: finish the GLM-4.7 full-stream memory arms (about 20 CNY, 1,050/1,160 cached) so the stronger GLM backbone gets a CI: +0.25-0.5 either way.

## 7. Formatting and compliance (ICML 2027 kit)

- Main body ends on p. 8; statements spill to p. 9 (allowed). Fonts all Type 1C Times. Table captions above, figure captions below. OK.
- Figs. 2 and 3 carry titles inside the graphic, which the kit asks authors to omit. No `\label` anywhere; Fig. 1, Fig. 4 and Tables 1-3, 5-7 are never referenced in the text. Section 5.1 is an empty heading (Table 1 floats to p. 5).
- Anonymity: title page fine, but repository paths (`runs/results/...`, `docs/ARCHITECTURE.md`) are cited with no anonymous URL or supplementary upload, so reviewers cannot check Props. 1-4 or any report. The "concurrent ICLR 2027 submission ... shares our system's name by coincidence" with an OpenReview link will be read as a de-anonymisation or dual-submission flag; add a footnote or rename the system.
- References: "et al." inside author lists (GLM-4.5 Team, Grecco, Landrum); the OpenAI entry bundles four relay model pages; several entries lack page numbers.
- AI Use and Impact Statements present, specific, before References. OK.

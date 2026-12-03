# Commit hashes before and after the 2026-12-03 history rewrite

On 2026-12-03, with the user's approval, the `main` branch was rewritten to remove an early version of `runs/results/scibench_harness/h3_dev_summary.txt` that quoted SciBench problem text. The rewrite used `git filter-branch` and dropped that file only from the 13 commits that held that version (blob `65584c1b`).

**What did not change.**
- Every other file, commit message, author date and committer date is unchanged.
- The final tree is byte-identical.

**What changed.** The hash of every commit from the first rewritten one onward. Pre-registrations, reports and the paper cite pre-rewrite hashes. Use this table to find each commit on GitHub; the dates show the order of pre-registration, download and analysis.

60 of 112 commits changed hash.

| old | new | committer date | subject |
|---|---|---|---|
| a3b13e0 | 4f8f16a | 2026-12-02 08:21:38 | SciBench H3 (structure-level self-consistency with execution): beats ChemAgent-style memor |
| f66f780 | 397be39 | 2026-12-02 09:19:48 | Competitor memories, GPT-6-Luna full stream (1,160 q): DSD +9.1-11.3 over all solution mem |
| a653230 | ac87635 | 2026-12-02 09:21:24 | Draft v3: lead scientific question is whether condition transferability follows mechanisti |
| d83458a | 17d0d7a | 2026-12-02 09:21:37 | Paper build: render blockquotes; recompile |
| 2992b76 | 4970bb8 | 2026-12-02 09:35:12 | Paper: related work (MemEvolve, Dynamic Cheatsheet, RAG in a Trenchcoat, MEMIG, GOLLuM, Ch |
| c0fae03 | 2c05248 | 2026-12-02 09:38:39 | Paper on the official ICML 2027 style: AI Use and Impact statements, 5-sentence abstract,  |
| 81a58b0 | d3d3a18 | 2026-12-02 09:40:13 | ICML build: Type-1 Times (T1 fontenc) instead of OpenType, verified with pdffonts; trims k |
| b014b34 | de5e755 | 2026-12-02 09:41:13 | Paper: state that the concurrent ICLR'27 submission shares the system name by coincidence  |
| 5261671 | b72e0cc | 2026-12-02 09:41:39 | CITATIONS.md: note the switch to icml2027.bst and the settled reference notes |
| acaf32d | 8c338b4 | 2026-12-02 09:42:00 | Brainstorm B/C result files and logs from the mechanistic-role and elucidation runs |
| a1e5394 | 4d09225 | 2026-12-02 09:59:47 | Draft v4 after simulated ICML review: role annotations described as textbook roles written |
| dd25fbd | e0f70ae | 2026-12-02 10:03:16 | Mechanistic roles: GLM-4.7 role annotations (elicited after the analysis, no outcomes show |
| cba2e7e | 6a55e64 | 2026-12-02 10:38:05 | GLM-4.7 full stream (1,160 q): DSD ties the solution memories (+0.8 to +2.2, all CIs inclu |
| 48fade8 | e69f659 | 2026-12-02 11:37:31 | SciBench H3 with 3 runs per arm on GPT-6-Luna: beats every ChemAgent variant (incl. dev-se |
| a2c5c2f | 0e79d77 | 2026-12-02 11:39:22 | Paper: cite Table 5 in section 6.4 |
| be2a745 | 50a8443 | 2026-12-02 11:39:42 | Paper: Table 5 cited inline; main text back within 8 pages |
| 2235ca6 | fcf0add | 2026-12-02 11:59:20 | Paper after second simulated review: truly model-free rule (random tie-breaks; DSD adds 2. |
| a21f525 | 9ae4e93 | 2026-12-02 12:11:18 | Faithful asymmetric dual-stream baseline on all three backbones: DSD +9.8 (GLM-4.5-Air), + |
| cd9eb82 | 9e8a6b6 | 2026-12-02 12:44:43 | Transfer-BO baselines (RGPE, multi-task GP) on five HTE tables: on Suzuki both need about  |
| cac6deb | 77bead8 | 2026-12-02 13:01:22 | ARC-GP specification (synthesis of brainstorms A-D): per-ANOVA-term attribute-routed coreg |
| 7d693d8 | f37c86a | 2026-12-02 13:25:17 | ARC-GP phase 1: implementation, tests and honest G1-G3 results (all three checkpoints fail |
| e2542d9 | 2f3ef74 | 2026-12-02 22:22:34 | ARC-GP diagnosis: misspecified hypothesis class (main factor additive in two attributes),  |
| 9f2e6a0 | 582ca32 | 2026-12-02 22:26:45 | Diagnosis section 8: every heuristic arm is a corner of ARC-GP v2; LLM prior cannot (and s |
| b637c5a | 10fa0d5 | 2026-12-02 23:01:33 | ARC-GP v2/v3: every heuristic arm reproduced exactly as a preset (2,588 campaigns); v3 dec |
| bcff6b3 | 8f60136 | 2026-12-02 23:44:48 | Paper v5 draft centred on ARC-GP (placeholders for running studies); 29 verified reference |
| 1ccc927 | 57f3966 | 2026-12-03 00:27:56 | ARC-GP studies: synthetic planted-structure study (Theorem 1 rates confirmed; shared-kerne |
| f2fe7a2 | 54391ab | 2026-12-03 00:31:24 | Heterogeneity analysis: the proposition (shared-coregionalisation excess zero-shot risk >= |
| 3ff3fd6 | 29997f2 | 2026-12-03 00:32:56 | ARC-GP zero-source limit on RxnOptBench: DSD's design-centre, all-varying and LLM-fallback |
| 34dcd69 | a15282d | 2026-12-03 00:36:10 | Heterogeneity, exploratory (post hoc) indices: full-covariance heterogeneity V1 (direction |
| 8a11e4b | 1517493 | 2026-12-03 01:05:26 | Paper v5: ARC-GP is the contribution (title: Which Past Campaign Should Inform Which Facto |
| 173ca43 | 8ced887 | 2026-12-03 01:06:26 | ICML build: one-column appendix as in the official ICML 2027 example; no overfull boxes le |
| 3fe1879 | 86d473c | 2026-12-03 01:16:55 | Holdout report: correct the pre-freeze disclosure (overall outcome summaries of H1/H2 were |
| c4ae857 | 9e2febe | 2026-12-03 01:27:44 | Paper v5 after review: theory statements restricted to what is proven (vacuous bound marke |
| a63418a | eb72cf9 | 2026-12-03 01:37:22 | Shared-support ablation: per-factor routing gives no measurable gain on any holdout (all H |
| 8870033 | a4c11e1 | 2026-12-03 01:54:38 | Separability atlas: main effects carry 0.64 of effect variance (0.75 of the cross-task rep |
| 142daa6 | 063812e | 2026-12-03 02:02:57 | SEAM-GP specification: two-stage learning (bulk evidence ensemble, tail decision-focused G |
| c18aa17 | add4dbd | 2026-12-03 03:47:59 | SEAM-GP phase 1: negative (all six gates fail; holdouts not run) |
| c717ba5 | 0b7b54e | 2026-12-03 03:59:34 | Paper v6: "Separable, Not Similar" - failure, why, remedy |
| f7d1d8c | ddfd734 | 2026-12-03 04:24:46 | Pre-registration of test B: prospective ARC-GP vs contextual GP on two new ORD tables (Koc |
| 10716a7 | eb99863 | 2026-12-03 04:28:31 | Test B step 1: sha256 of the two downloaded ORD parquet files (outcomes not yet read) |
| c95724c | b1e8ccf | 2026-12-03 04:54:43 | Test B steps 2-3: ORD decoder, outcome-blind metadata of K and C, addendum (grid, tasks, a |
| 8e92fec | f18eb66 | 2026-12-03 04:55:47 | Test B step 4: V1 per table and the §6 predictions (no arm run) |
| a15a7cf | e301530 | 2026-12-03 05:01:12 | Test B step 5: freeze (sha256 manifest of code, data, prereg, addendum, metadata, V1) befo |
| f174c6d | 186c40a | 2026-12-03 05:20:24 | Test B step 6: every arm run once on K and C; §7 branch A (conservative framing) |
| c5d4491 | 379c044 | 2026-12-03 05:22:35 | Test B report; exploratory pooling over all five held-out tables: learned context structur |
| ca51a2c | 5e123d8 | 2026-12-03 05:27:00 | Paper v7: technical-paper structure; claims set by the pre-registered test B (branch A) |
| badf96c | 606587a | 2026-12-03 07:27:43 | Pre-registration: similarity-vs-structure diagnosis (RxnOptBench strata A1/A2) and test L  |
| e172d42 | c01f3b0 | 2026-12-03 07:28:22 | Prereg amendment 1: A3, description-space vs effect-space similarity (written before any a |
| c031f91 | 2b632e0 | 2026-12-03 07:30:52 | A1/A2 (pre-registered): familiarity gap holds on 2/3 backbones; on unfamiliar questions LL |
| 31d286d | 8504412 | 2026-12-03 07:43:53 | Test L step 1-2: question builder, arms and analysis scripts, outcome-blind addendum (coun |
| 2f95fd9 | e9841f0 | 2026-12-03 07:44:08 | Test L step 3: sha256 manifest of code, data, question file, pre-registration and addendum |
| 156a631 | a525549 | 2026-12-03 07:50:57 | A3 (prereg amendment 1): description-space vs effect-space task similarity on the five hel |
| c9d9daa | b86e605 | 2026-12-03 07:59:50 | Test L step 4-5: every arm run once; results (L-P1 Z: ARC-GP - LLM-retrieval +5.7 to +8.5  |
| 7bd377b | 8cd48ee | 2026-12-03 08:03:27 | Paper v8: diagnosis-first technical paper (description vs effect similarity) |
| 2a6a4a2 | b54ab6c | 2026-12-03 08:05:21 | Pre-registration: test L2, prospective replication of test L on four unseen public tables  |
| 1b01f71 | c5c5794 | 2026-12-03 08:07:00 | Paper v8.1: framing set strictly by the pre-declared rule (test L's L-P1 failed; L2 replic |
| 8853a1b | 613574b | 2026-12-03 09:07:34 | Test L2 step 1: four public tables downloaded (git-ignored under data/raw/l2/); sha256 rec |
| a7c1928 | 272e1f4 | 2026-12-03 09:23:20 | Test L2 step 2: outcome-blind metadata loader and addendum (grids, tasks, attributes, prom |
| f9a4d33 | 07f032f | 2026-12-03 09:23:57 | Test L2 step 3: questions built (counts only: S 84, R 16, B 22, A 120 tasks; 242 Z / 215 R |
| 733aa17 | ffa4d22 | 2026-12-03 09:26:47 | Paper v9: prose technical-paper rewrite; new Figure 1 (Suzuki mechanism + real data: equal |

# Citation map for `paper/draft.md` (v2, 2026-12-02)

Bibliography: `paper/refs.bib`, with 65 entries: the 55 described here plus 10 added on 2026-12-02 (see §7). Every entry has a title, authors (or editors), a year, and a venue, URL or DOI.
Checked 2026-12-02:
- 53 entries are verified field by field against a primary page.
- 2 entries carry `note = {unverified: ...}`: `montgomery2020design` (edition number) and `cohen2007greenbook` (one editor's spelling, and the edition number).

Delete those two `note` fields once the fields are settled, because ICML's `icml2026.bst` prints `note`.

*Update 2026-12-02.* The `montgomery2020design` note was removed (ISBN record settles the fields). `cohen2007greenbook` keeps its note but is not cited, so it does not appear in the PDF. The paper now uses the official `icml2027.bst`, which is identical to `icml2026.bst` apart from the year, so the compile checks below still apply; the final ICML build has no BibTeX warnings.

**Checks.** A scratch compile with tectonic and `icml2026.bst`, using `\nocite{*}`, produced 55 `\bibitem`s and no BibTeX warnings. Nothing under `paper/icml/` was changed.

**How entries were checked.** No author list was retyped by hand.
- **arXiv.** Authors, titles and dates come from the `citation_*` meta tags of the arXiv abstract page.
- **DOIs.** Records come from `api.crossref.org/works/<doi>`.
- **Conference venues.** These come from the proceedings pages (PMLR, proceedings.iclr.cc, papers.nips.cc, ACL Anthology).
- **Fallback.** OpenReview and DBLP blocked automated access today. Where they were the only source, the project research files, which record earlier first-hand checks, are cited instead.
- **Reproducibility.** The generator script and its cached pages are in the session scratchpad. It copies author lists from the cached records.

Abbreviations used below:
- **AX** = `https://arxiv.org/abs/<id>`
- **CR** = `https://api.crossref.org/works/<doi>`
- **E** = `research/03_synthesis/E_threats_and_bar.md`
- **VR** = `research/03_synthesis/V_bench_reaction_opt_campaigns.md`
- **VQ** = `research/03_synthesis/V_bench_quant_chem_calc.md`
- **VS** = `research/03_synthesis/V_bench_spectra.md`
- **VC** = `research/03_synthesis/V_bench_rxn_conditions.md`

---

## 1. Draft phrase / claim → key(s) → verification source

Line numbers refer to `paper/draft.md` as of commit e35454f plus the working tree.

### Abstract and §1 Introduction

| Line | Draft phrase / claim | Key(s) | Verification source |
|---|---|---|---|
| 10 | "SciBench-chem, used by ChemAgent and a concurrent ICLR 2027 submission" | `wang2024scibench`, `tang2025chemagent`, `anonymous2026chemharness` | see §2 rows for each key |
| 10, 261 | "direct chain-of-thought" | `wei2022cot` | AX 2201.11903; NeurIPS 2022 index https://papers.nips.cc/paper_files/paper/2022 (vol. 35) |
| 11, 63 | "choosing conditions for newly published reactions" / "RxnOptBench v0.2.6 (NeurIPS 2026)" | `ge2026rxnoptbench` | AX 2610.02242 (comment: "Accepted to NeurIPS 2026 (Evaluations & Datasets Track)"); OpenReview nRZPOomuFO per `research/02_digest/new_2026_accepted.rows.json`, `icml_bar.rows.json`; version `data/raw/rxnoptbench/VERSION` |
| 12, 45 | "ChemAgent-style, dual-stream and even gold-verified solution memories" | `tang2025chemagent`, `anonymous2026chemharness` | see §2 |
| 14, 34 | "Five public high-throughput tables, two of them pre-registered" | `perera2018platform`, `shields2021edbo`, `ahneman2018predicting`, `wang2024bandit`, `nielsen2018deoxyfluorination`; `nosek2018preregistration` (optional, for the pre-registration practice) | see §4 rows; CR 10.1073/pnas.1708274114 |
| 15, 98 | "Tanimoto and text similarity" | `rogers2010ecfp`, `landrum2026rdkit` | The code uses an RDKit Morgan generator with radius 2 and 2048 bits (`scripts/brainstorm_B/cast_eval.py`), so the ECFP paper is cited. Sources: CR 10.1021/ci100050t; Zenodo record |
| 23 | "ChemAgent (ICLR 2025) stores self-judged solutions" | `tang2025chemagent` | ICLR 2025 proceedings page; E §2 row 2 |
| 24 | "a concurrent ICLR 2027 submission stores solutions on which a natural-language stream and a program stream agree" | `anonymous2026chemharness` | E §1.1 (OpenReview 9Dl8rDNp33, Submission #22190, venue "ICLR 2027 Conference Submission", verified) |
| 26 | "an assumption from mathematics and coding: correctness can be verified by the model" | `cobbe2021verifiers`, `lightman2024verify`, `chen2023codet` | AX 2110.14168; ICLR 2024 proceedings index; https://iclr.cc/virtual/2023/poster/12011 |
| 30 | "memory keyed by reaction or text similarity — the default in every agent memory we know" | `ouyang2026reasoningbank`, `zhang2026ace`, `wang2025awm`, `wei2025evomemory`, `tang2025chemagent`, `anonymous2026chemharness`, `feng2026internagent`, `wang2026molmem` | MolMem keys on ECFP4 Tanimoto plus functional-group Jaccard (E §2 row 6), i.e. structural similarity, so it supports "reaction similarity". InternAgent-1.5 uses bge text keys (E §2 row 5) |

### §2 Related work

| Line | Draft phrase | Key(s) | Verification source |
|---|---|---|---|
| 52 | "ReasoningBank" | `ouyang2026reasoningbank` | AX 2509.25140; ICLR 2026 proceedings index https://proceedings.iclr.cc/paper_files/paper/2026 ; OpenReview jL7fwchScm (`research/02_digest/new_2026_accepted.rows.json`) |
| 52 | "ACE" | `zhang2026ace` | AX 2510.04618; ICLR 2026 proceedings index; OpenReview eC4ygDs02R (`icml_bar.rows.json`) |
| 52 | "AWM" | `wang2025awm` | https://proceedings.mlr.press/v267/wang25bx.html (PMLR 267:63897–63911) |
| 52 | "Evo-Memory" | `wei2025evomemory` | AX 2511.20857. Preprint; `bench_agentic.rows.json` says CoRR only and not in the 2026 accepted lists |
| 52 | "ChemAgent" | `tang2025chemagent` | as above |
| 52 | "the ICLR'27 dual-stream submission" | `anonymous2026chemharness` | as above |
| 52 | "InternAgent-1.5" | `feng2026internagent` | AX 2602.08990 (57 authors); preprint (`shlab_models_agents.rows.json`: no OpenReview record) |
| 52 | "MolMem" | `wang2026molmem` | https://aclanthology.org/2026.acl-long.2024/ (ACL 2026 Long, pp. 43694–43712, DOI 10.18653/v1/2026.acl-long.2024, Crossref 200); AX 2604.12237 |
| 52 | "CASCADE" | `huang2025cascade` | AX 2512.23880 (v1 2025-12-29, v2 2026-01-28); preprint (E §2 row 8) |
| 53 | "RxnOptBench" | `ge2026rxnoptbench` | as above |
| 53 | "EDBO" | `shields2021edbo` | CR 10.1038/s41586-021-03213-y; VR §3 |
| 53 | "multi-task and transfer BO (Swersky 2013 …)" | `swersky2013multitask` | NeurIPS 2013 index https://papers.nips.cc/paper_files/paper/2013 (vol. 26) |
| 53 | "RGPE, Feurer 2018" | `feurer2018rgpe` | AutoML@ICML 2018 accepted papers, paper 13: https://sites.google.com/site/automl2018icml/accepted-talks-and-papers ; arXiv v1 https://arxiv.org/abs/1802.02219v1 |
| 53 | "LLM-as-optimiser (LLAMBO)" | `liu2024llambo` | AX 2402.03921 (comment "Accepted as Poster at ICLR2024"); ICLR 2024 proceedings index |
| 53 | "Iron Mind" | `macknight2025ironmind` | AX 2509.00103 (v2 2025-10-27, no journal-ref); VR §9. Platform: https://gomes.andrew.cmu.edu/iron-mind |
| 54 | "One-factor-at-a-time designs, main-effects models" | `montgomery2020design`, `czitrom1999ofat` | Open Library ISBN 9781119722106; CR 10.1080/00031305.1999.10474445 |
| 55 | "Math and code verifiers" | `cobbe2021verifiers`, `lightman2024verify`, `chen2023codet` | as above |
| 55 | "NMR elucidation agents" | `morales2026nmr` | AX 2607.19406; ICML 2026 AI4Science workshop Spotlight per VS §7 (OpenReview hsfHzHRKyl). It is cited as an arXiv preprint because the workshop record was not re-opened today |

### §3 The information bottleneck

| Line | Draft phrase | Key(s) | Verification source |
|---|---|---|---|
| 63 | "RxnOptBench v0.2.6 … 1,587 multiple-choice questions from 235 papers" | `ge2026rxnoptbench` | **Check the number.** "235 papers" is the project's own count (`research/RESULTS.md`, `research/BRAINSTORM_BRIEF.md`). The benchmark paper reports 4,773 questions from 552 tables and **232** papers (VC lines 26 and 55, from arXiv 2610.02242 Table 1). Say that 235 is your own count after filtering, or reconcile the two |
| 64 | "GLM-4.5-Air … GLM-4.5" | `glm2025glm45` | AX 2508.06471. The abstract names both GLM-4.5 and GLM-4.5-Air. The paper has 171 authors, so the entry is truncated to "GLM-4.5 Team, Zeng, Lv, Zheng and others" |
| 64 | "DeepSeek-V4-Pro" | `deepseek2026v4` | AX 2606.19348. The abstract names DeepSeek-V4-Pro and V4-Flash; the paper has 319 authors, so the entry is truncated |
| 64–65 | GLM-4.7, GLM-5.3 (thinking), GLM-5.3-Flash, DeepSeek-V4.1-Flash, GPT-5.6-Luna, GPT-6-Luna, GPT-6.1-Sol, GPT-6.2-Sol | **missing** (§6) | — |
| 74 | "Screening tables … are one-factor-at-a-time designs" | `montgomery2020design`, `czitrom1999ofat` | as above |
| 81 | "Presentation order is the largest shared non-chemical error … swapping the order …" | `zheng2024robust`, `pezeshkpour2023order` | AX 2309.03882 (comment "ICLR 2024 Spotlight"; in the ICLR 2024 proceedings index); AX 2308.11483 (cited as an arXiv preprint; no venue checked) |

### §4 Mechanistic-role transfer

| Line | Draft phrase | Key(s) | Verification source |
|---|---|---|---|
| 88 | "Suzuki–Miyaura: 12 substrate pairs × 308 conditions" | `perera2018platform`, `shields2021edbo` | CR 10.1126/science.aap9112. The table is the EDBO repackaging: `data/raw/hte_suzuki/SOURCE_URL.txt` points to `b-shields/edbo`, and VR §1 describes the 3,696-row version as 12 pairs × 308 |
| 89 | "Buchwald–Hartwig: 15 aryl halides × 264" | `ahneman2018predicting` (+ `schwaller2021yields`, the data mirror actually used) | CR 10.1126/science.aar5169. `data/raw/hte/SOURCE_URL.txt` points to `rxn4chemistry/rxn_yields` (`Dreher_and_Doyle_input_data.xlsx`); CR 10.1088/2632-2153/abc81d |
| 90 | "amide coupling: 10 anilines × 96" | `wang2024bandit` | CR 10.1038/s41586-024-07021-y; `data/raw/hte3_bandit_opt/SOURCE.txt` (repo commit ae3e910) |
| 91 | "deoxyfluorination: 37 alcohols × 20" | `nielsen2018deoxyfluorination` | CR 10.1021/jacs.8b01523; `data/raw/deoxyf_nielsen2018/SOURCE.txt` |
| 92 | "imidazole C–H arylation: 64 substrate pairs × 24 ligands" | `wang2024bandit` | `data/raw/ch_arylation_wang2024/SOURCE.txt`. This is **not** the Shields 2021 direct-arylation table; do not cite `shields2021edbo` here |
| 94 | "pre-registration with sha256 hashes" | `nosek2018preregistration` (optional) | CR 10.1073/pnas.1708274114 |
| 98 | "(b) Tanimoto similarity of the varying substrates" | `rogers2010ecfp`, `landrum2026rdkit` | as above |
| 101 | "CIs come from a campaign bootstrap" | `efron1979bootstrap` (optional) | CR 10.1214/aos/1176344552 |
| 121 | "role, Tanimoto and DFT routing" | `shields2021edbo` for the DFT descriptors | `data/raw/edbo_desc/SOURCE_URL.txt` (`b-shields/edbo/experiments/data`) |

### §5 ChemHarness

| Line | Draft phrase | Key(s) | Verification source |
|---|---|---|---|
| 137, 147 | "Hedge/EXP3 regret bounds (Prop. 2)" / "Hedge/EXP3 over the correction strength" | `freund1997hedge`, `auer2002exp3` | CR 10.1006/jcss.1997.1504; CR 10.1137/S0097539701398375; also `research/THEORY.md` line 28 |
| 144 | "Identity resolution maps names and SMILES to InChIKey blocks" | `heller2015inchi`, `landrum2026rdkit` | CR 10.1186/s13321-015-0068-4 |
| 146 | "an online ridge correction" | `pedregosa2011sklearn` (optional) | https://jmlr.org/papers/v12/pedregosa11a.html. The code uses `sklearn.linear_model.Ridge` |
| 147 | "agreement-based selective prediction" | `geifman2017selective` | AX 1705.08500; NeurIPS 2017 index (vol. 30) |
| 148 | "Exact spectral constraints — formula, … ¹H integration" | `landrum2026rdkit` | — |

### §6 Experiments

| Line | Draft phrase | Key(s) | Verification source |
|---|---|---|---|
| 155 | "precedent subsets … 2–5 measured same-table rows" | `ge2026rxnoptbench` | VC (the `*_precs` subsets) |
| 184, 188 | "amide coupling (Wang et al., Nature 2024)" | `wang2024bandit` | as above |
| 202 | "single-task GP-BO (DFT descriptors)" | `snoek2012practical`, `shields2021edbo` | AX 1206.2944; NeurIPS 2012 index (vol. 25) |
| 203–204 | "DFT similarity (one weight per source)" vs "routed per factor" | `feurer2018rgpe` (one weight per source task is the RGPE pattern), `swersky2013multitask`, `taylor2023mtbo` | CR 10.1021/acscentsci.3c00050. VR §8 calls MTBO "the transfer baseline any cross-campaign memory claim must be compared against" |
| 222 | "retrieved by TF-IDF top-3 over question text" | `anonymous2026chemharness` (their retrieval rule, E §1.1), `pedregosa2011sklearn` | — |
| 227, 263–264 | "self-consistency @3 / @2" | `wang2023selfconsistency` | AX 2203.11171 (comment "Published at ICLR 2023"); ICLR 2023 has no proceedings site, so the venue rests on that comment |
| 229, 266 | "ChemAgent-style memory (self-judged admission)" / "ICLR'25 re-implementation" | `tang2025chemagent` | as above |
| 231, 265 | "dual-stream agreement memory" / "ICLR'27 re-implementation" | `anonymous2026chemharness` | as above |
| 255 | "SciBench-chem has 229 items (paper version; the 223-item release is also scored)" | `wang2024scibench`, `tang2025chemagent` | VQ lines 20–29: atkins 107, chemmc 39, quan 34, matter 49 (229, matching SciBench Table 3 and ChemAgent Table 6); repo commits in `data/raw/scibench/VERSION.txt` |
| 257 | "CODATA constants" | `mohr2025codata`, `virtanen2020scipy` | CR 10.1103/RevModPhys.97.025002. The code takes the values from `scipy.constants`, whose module docstring in the installed scipy 1.18.1 says "CODATA … 2022" |
| 257 | "IUPAC masses" | `prohaska2022atomic`, `kienzle2026periodictable` | CR 10.1515/pac-2019-0603. The code uses `periodictable` 2.1.0, which cites Prohaska 2022 in `periodictable/mass.py`; version is from PyPI |
| 257 | "unit conversion" | `grecco2026pint` | PyPI JSON for pint 0.26.2 (uploaded 2026-10-19; author H. E. Grecco; https://github.com/hgrecco/pint) |
| 257 | "sign convention" | `cohen2007greenbook` | CR 10.1039/9781847557889. `chemharness/quantities.py` line 211 names the IUPAC Green Book |
| 262 | "program-of-thought" | `chen2023pot` | AX 2211.12588 (comment "Published at TMLR 2023") |
| 280 | "MolQuest (70 real-data items …)" | `han2026molquest` | https://aclanthology.org/2026.findings-emnlp.196/ (Findings of EMNLP 2026, pp. 4147–4163; DOI 10.18653/2026.findings-emnlp.196 as given by the Anthology, which Crossref resolves); AX 2603.25253 |

### §7–§8

| Line | Draft phrase | Key(s) | Verification source |
|---|---|---|---|
| 300 | "No better than a D-optimal batch" | `montgomery2020design` | as above |
| 311 | "Pairwise HodgeRank / Bradley–Terry" | `jiang2011hodgerank`, `bradley1952rank` | CR 10.1007/s10107-010-0419-x. CR 10.1093/biomet/39.3-4.324 (OUP; the full title with subtitle is taken from the JSTOR record, CR 10.2307/2334029) |
| 321 | "RxnOptBench's licence allows releasing code only" | `ge2026rxnoptbench` | `data/raw/rxnoptbench/README.md` (noncommercial research licence; no unrestricted mirror) |

---

## 2. Benchmarks and agents: identity checks

| Key | What was checked | Source |
|---|---|---|
| `wang2024scibench` | 10 authors, title; ICML 2024 = PMLR 235:50622–50649 | AX 2307.10635; PMLR v235 index https://proceedings.mlr.press/v235/ ; OpenReview bq1JEgioLr (`research/03_synthesis/A_benchmark_catalog.json`) |
| `tang2025chemagent` | 12 authors; ICLR title "…Self-updating **Memories**…" (arXiv v1 says "…Self-updating **Library**…") | https://proceedings.iclr.cc/paper_files/paper/2025/hash/fa7f64b45970e6a7f8824781e7e01501-Abstract-Conference.html ; AX 2501.06590; OpenReview kuhIqeVg0e |
| `anonymous2026chemharness` | title, forum id, submission #22190, anonymous authors | E §1.1; `research/01_raw_nobio/memory_experience.md` line 9; `research/00_prev_session/workflow_batch1_result.json` (abstract read through the OpenReview API). OpenReview returned a bot challenge today, so this was not re-fetched. ICLR 2027 decisions are due 2026-12-16 (E, summary item 1): update the entry then |
| `ge2026rxnoptbench` | 12 authors, title, NeurIPS 2026 E&D | AX 2610.02242 |

---

## 3. Name and record discrepancies (resolved, but worth knowing)

- **ChemAgent.**
  - The ICLR proceedings record lists "Shao, Daniel"; arXiv lists "Shao, Yanjun". The bib follows the ICLR record.
  - The arXiv title says "Self-updating **Library**"; the ICLR title says "Self-updating **Memories**". The bib uses the ICLR title.
- **MolMem.** The ACL Anthology lists "Abhishek Pandey"; arXiv lists "Pandy". The bib follows the Anthology.
- **MolQuest.** The ACL Anthology lists 8 authors, adding Lin Qu; arXiv v1 lists 7. The bib follows the Anthology. The Anthology writes "Zhou Yuhao" and "HU Wei"; these are normalised to "Zhou, Yuhao" and "Hu, Wei".
- **RGPE.**
  - The workshop title is "…using Ranking-Weighted Gaussian Process Ensembles".
  - arXiv 1802.02219 v1 is "Scalable Meta-Learning for Bayesian Optimization" (Feurer, Letham, Bakshy).
  - From v2 (2021) on, the arXiv entry is "Practical Transfer Learning for Bayesian Optimization" and adds Hutter as an author.
  - The bib cites the workshop version and links to v1. If you mean the later journal-style version, use a separate entry.
- **Family/given name splits taken from the primary record.**
  - Crossref splits the EDBO author as "Alvarado, Jesus I. Martinez".
  - arXiv splits the NMR-agent first author as "Morales, Irina Espejo".
  - Both may be compound surnames ("Martinez Alvarado", "Espejo Morales"). Change them only if you confirm from the papers.
- **Bradley–Terry.** The OUP DOI record gives only the main title. The subtitle ": I. The Method of Paired Comparisons" comes from the JSTOR Crossref record for the same article.
- **Truncated author lists (deliberate).**
  - These use "and others": `glm2025glm45` (171 authors), `deepseek2026v4` (319), `landrum2026rdkit` (Zenodo creators list), `grecco2026pint`, `kienzle2026periodictable`.
  - All other entries list every author from the primary record. For example, SciPy 1.0 has 112 names including "SciPy 1.0 Contributors", and InternAgent-1.5 has 57.
- **Preprints with no confirmed venue.** These are cited as arXiv: `feng2026internagent`, `huang2025cascade`, `wei2025evomemory`, `macknight2025ironmind`, `morales2026nmr`, `cobbe2021verifiers`, `pezeshkpour2023order`, `glm2025glm45`, `deepseek2026v4`.

## 4. Entries with unverified fields

| Key | Unverified | What is verified |
|---|---|---|
| `montgomery2020design` | edition number (left out; retailer and library listings say 10th) | author, title, Wiley, 2020, ISBN 9781119722106 (Open Library) |
| `cohen2007greenbook` | spelling of the fourth editor ("Holström" as in Crossref); edition number (left out) | title, 13 editors, RSC, 2007, DOI (Crossref) |

## 5. Entries in `refs.bib` that the draft does not yet name

These are included because the draft relies on them or the brief asked for them:
- `guo2024molpuzzle`: MolPuzzle. The data is in `data/raw/molpuzzle/`, but the draft never mentions it. Cite it only if §6.5 uses it.
- Supporting references: `taylor2023mtbo`, `snoek2012practical`, `schwaller2021yields`, `efron1979bootstrap`, `nosek2018preregistration`, `czitrom1999ofat`, `pedregosa2011sklearn`, `geifman2017selective`, `rogers2010ecfp`, `heller2015inchi`, `cohen2007greenbook`, `zheng2024robust`, `pezeshkpour2023order`.

## 6. Claims that need a citation I could not find or verify

1. **Model identities (§3.1 lines 64–65, §6, §7).**
   - Found and verified:
     - GLM-4.5 and GLM-4.5-Air are covered by `glm2025glm45`.
     - DeepSeek-V4-Pro is covered by `deepseek2026v4`.
   - No primary technical report was found for:
     - **GLM-4.7**;
     - **GLM-5.3 / GLM-5.3-Flash**. The GLM-5 report, arXiv 2602.15763, covers GLM-5, not 5.3. Project memory also notes that "GLM-5" on the provider returns text byte-identical to GLM-4.5, so do not cite that report for 5.3;
     - **DeepSeek-V4.1-Flash**. The V4 report covers V4-Pro and V4-Flash only;
     - **GPT-5.6-Luna, GPT-6-Luna, GPT-6.1-Sol, GPT-6.2-Sol**.
   - Cite provider model pages or API documentation with access dates. The draft already says that GPT release dates are unverified (§8).
   - **Addressed in §7**: `zhipu2026glmdocs`, `deepseek2026apidocs`, `openai2026gptrelay`.
2. **"Release dates span 2025-07 to 2026-10" (line 66).** This needs per-model release sources, which are the same gap as item 1.
3. **"sandboxed arithmetic" (line 257).** The sandbox is not named. If it is a third-party tool, cite it.
4. **"the 223-item release is also scored" (line 255).** Cite the SciBench repository (https://github.com/mandyyyyii/scibench, main commit e14e0ca, per `data/raw/scibench/VERSION.txt`) in a footnote, or add it as a `@misc` entry.
5. **Adjacent work the research files say reviewers will expect.** The draft does not mention these yet; they were not added to `refs.bib`.
   - The memory baselines MemEvolve (ICML 2026), Dynamic Cheatsheet (EACL 2026) and "RAG in a Trenchcoat" (NeurIPS 2026), from E §2 "must be baselines".
   - The cross-campaign optimisers SciSelect-Gym (arXiv 2611.15154), MEMIG (arXiv 2610.41245), GOLLuM (Nat. Mach. Intell. 2026) and ChemBOMAS (arXiv 2509.08736), from `research/02_digest/bench_design_opt.md` and VR §10.
   - **Addressed in §7**: all seven are now in `refs.bib`. The one-sentence positioning for each is in `paper/related_additions.md`.
6. **RxnOptBench paper count (line 63).** The draft says 235; the benchmark paper says 232 (see §1 above). This is a factual check, not a missing citation.

---

## 7. Additions of 2026-12-02 (10 keys)

These were checked the same way as above. Author lists are copied by script from the cached records.
- **Generator.** `make_additions.py` in the session scratchpad (`refs2/`), with the cached pages beside it.
- **Compile check.** A scratch compile with tectonic and `icml2026.bst`, using `\nocite{*}`, gives 65 `\bibitem`s and no BibTeX warnings or errors.
- **No existing entry changed.** The first 55 entries are byte-identical: the sha256 of the original file prefix is unchanged.
- **New source.** OpenReview's `api2.openreview.net/notes/search?term=…` endpoint answered today. The `notes?id=` endpoint still returned a bot challenge.

### 7.1 Related work (positioning sentences in `paper/related_additions.md`)

| Key | Venue (verified) | Verification source |
|---|---|---|
| `zhang2026memevolve` | ICML 2026, PMLR 306:158215–158234 | https://proceedings.mlr.press/v306/zhang26fa.html (citation_* meta and PMLR BibTeX); OpenReview qpkG0eKx4v, venue "ICML 2026 regular" (search API); AX 2512.18746 |
| `suzgun2026cheatsheet` | EACL 2026 (Volume 1: Long Papers), pp. 7080–7106 | https://aclanthology.org/2026.eacl-long.333/ and its `.bib`; CR 10.18653/v1/2026.eacl-long.333; AX 2504.07952 |
| `liu2026trenchcoat` | NeurIPS 2026 poster (venueid `NeurIPS.cc/2026/Conference`, Submission32180) | OpenReview aUiKcKSG3t via the search API (title, authors, venue, `_bibtex`); AX 2611.22179 (comment "40th Conference on Neural Information Processing Systems (NeurIPS 2026), Main Conference"). The NeurIPS 2026 proceedings index returned 404, so there are no page numbers |
| `jang2026memig` | arXiv preprint | AX 2610.41245. OpenReview (search API): nt79mcXL8Y "ICLR 2027 Conference Withdrawn Submission"; HaRunC282X "NeurIPS 2026 Workshop AgenticLS Poster". Cited as arXiv |
| `tang2026sciselect` | arXiv preprint (comment "Under journal review") | AX 2611.15154. No OpenReview record found |
| `rankovic2026gollum` | Nature Machine Intelligence 8(9):1466–1477, 2026 | CR 10.1038/s42256-026-01283-z; https://www.nature.com/articles/s42256-026-01283-z (citation_* meta). Workshop precursor: OpenReview 2ORViHAUbf (ICLR 2025 Workshop World Models), not cited |
| `han2025chembomas` | arXiv preprint (v2, 2025-11-10) | AX 2509.08736. OpenReview XEkQu1ZWGN has venueid `ICLR.cc/2026/Conference/Rejected_Submission`, under a longer title, so it is not cited as a venue |

**Name and record discrepancies.** The bib follows the venue record when there is one, as with ChemAgent in §3.
- **MemEvolve.** arXiv lists 8 authors, adding Zhenhong Zhou. PMLR and OpenReview list 7. The bib follows PMLR.
- **RAG in a Trenchcoat.**
  - arXiv lists "Xu, Zach"; OpenReview lists "Zhen Xu". The bib follows OpenReview.
  - The title's apostrophe is straight ("Isn't"), as on arXiv.
- **MEMIG.**
  - The bib cites arXiv, so it uses the arXiv names: "Wang, Zach", "Chuang, Kangway", "Lisanza, Sidney".
  - OpenReview gives "Zichen Wang", "Kangway V. Chuang" and "Sidney L Lisanza".
- **SciSelect-Gym.** arXiv splits the fourth author as "Xiang, Ng Jing", which renders as "Xiang, N. J.". This may be "Ng, Jing Xiang". It is kept as recorded; change it only if confirmed from the paper.
- **ChemBOMAS.** The arXiv v2 title is used, "ChemBOMAS: Accelerated BO in Chemistry with LLM-Enhanced Multi-Agent System". The ICLR 2026 submission was titled "…Accelerated Bayesian Optimization for Scientific Discovery in Chemistry with…" and has a different author order.

### 7.2 Model provider pages (§6 item 1)

All URLs were fetched on 2026-12-02 and returned HTTP 200 directly, with no redirect.

| Key | Covers | URL and what it shows |
|---|---|---|
| `zhipu2026glmdocs` | GLM-4.7, GLM-5.3, GLM-5.3-Flash | https://docs.bigmodel.cn/cn/guide/start/model-overview, page title "模型概览 - 智谱AI开放文档". It lists GLM-5.3 and GLM-5.3-Flash under recommended models and GLM-4.7 under language models. Per-model pages for GLM-4.7 and GLM-5.3 also return 200; `/glm-5.3-flash` returns 404 |
| `deepseek2026apidocs` | DeepSeek-V4.1-Flash | https://api-docs.deepseek.com/quick_start/pricing/ ("Models & Pricing \| DeepSeek API Docs"). It states that API model name `deepseek-flash` is served by **DeepSeek-V4.1-Flash-1017**, and that the legacy names `deepseek-v4-flash` and `deepseek-v4-flash-vision-exp` are retired and now served by the same model. Footer: "Copyright © 2026 DeepSeek, Inc." |
| `openai2026gptrelay` | GPT-5.6-Luna, GPT-6-Luna, GPT-6-Sol, GPT-6.1-Sol, GPT-6.2-Sol | Official pages exist for each exact identifier: `https://developers.openai.com/api/docs/models/<id>`, with page titles such as "GPT-6 Luna Model \| OpenAI API". `platform.openai.com/docs/models/<id>` redirects there with a 301. The `note` keeps the requested relay statement verbatim. These pages show that the identifiers are official OpenAI models. They cannot show that the relay served those models |

**Notes on these three entries.**
- **Access date.** The `note` says "Accessed 2026-12-02", the date the pages were actually fetched, not 2026-12-01 as first requested. Change it if 2026-12-01 is meant to be the date of use.
- **Organization names.**
  - "Zhipu AI" romanizes the site name 智谱AI. The page has no English company name; the official SDK is `zhipuai`.
  - "DeepSeek" follows the page footer.
- **GPT-6-Sol.** It was not in the original request. It was added because the draft uses it (§6.4) and `runs/results/scibench_harness/h3_results.json` contains the identifier `gpt-6-sol`.
- **Release dates (§6 item 2).** The OpenAI pages give knowledge cutoffs, not release dates:
  - GPT-5.6-Luna: Feb 16, 2026;
  - GPT-6-Sol: Apr 20, 2026;
  - GPT-6.1-Sol: Apr 30, 2026;
  - GPT-6-Luna: May 18, 2026;
  - GPT-6.2-Sol: Jun 01, 2026.

  These are not release dates, so item 2 stays open.

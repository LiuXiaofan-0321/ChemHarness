# Multi-task factorial datasets: local inventory and public candidates (2026-12-03)

**Criterion.** At least 6 tasks share one categorical grid of at least 12 cells, all or nearly all cells measured per
task, and the tasks carry context attributes.

**How this was compiled.**
- Nothing was downloaded.
- The local inventory comes from `data/raw/`, `data/derived/` and a repo-wide search for tabular files.
- The online part comes from page and metadata reads only: GitHub API listings, the ORD dataset API, Hugging Face /
  Zenodo / Figshare record pages and paper landing pages.
- Tags: **V** = seen on a page or in an API response; **I** = inferred (arithmetic or memory); **S** = from a search
  summary of a page that was not opened.
- The ORD listing (94 datasets, metadata only) is in the session scratchpad:
  `/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/ord_datasets.json`.

## 1. Local (`data/raw/` and the rest of the repo)

**Verdict: no unused local dataset meets the criterion.** Every multi-task factorial table on disk is already one of
T1–T5 or H1–H3. The rest are duplicates, descriptor tables or non-tabular benchmarks.

| file | tasks × grid | factors (levels) | task attributes | licence | used? |
|---|---|---|---|---|---|
| `hte_suzuki/experiment_index.csv` (EDBO copy of Perera et al. 2018) | 12 × 308 | ligand 11 × base 7 × solvent 4 | leaving group (4) × boron species (3), crossed; Tanimoto | not recorded locally (only `SOURCE_URL.txt`, EDBO repo) | **T1** (dev) |
| `hte/Dreher_and_Doyle_input_data.xlsx` (Ahneman et al. 2018, via rxn_yields) | 15 × 264 (5 cells missing) | ligand 4 × base 3 × additive 22 | halogen, arene, ring | not recorded locally | **T2** (dev) |
| `hte3_bandit_opt/datasets_cn-processed.csv` | same experiments as T2 | — | — | GPL-3.0 | duplicate of T2; read by no script |
| `hte3_bandit_opt/datasets_amidation.csv` (Wang et al. 2024) | 10 × 96 | activator 8 × base 4 × solvent 3 | steric, electronic, ring | GPL-3.0 | **T3** (dev) |
| `deoxyf_nielsen2018/datasets_deoxyf.csv` (identical copy in `hte3_bandit_opt/`) | 37 × 20 | sulfonyl fluoride 5 × base 4 | degree, activation, cyclic | GPL-3.0 | **T4** (dev) |
| `ch_arylation_wang2024/datasets_aryl-scope-ligand.csv` (identical copy in `hte3_bandit_opt/`) | 64 × 24 | ligand 24 (one factor) | imidazole (8) × aryl bromide (8), crossed; 2 coarsenings | GPL-3.0 | **T5** (dev) |
| `hte3_bandit_opt/datasets_merck-cn.csv` (Santanilla et al. 2015) | 32 (31 non-constant) × 48 | catalyst 6 × base 8 | electrophile × nucleophile (32 of 66 combinations) | GPL-3.0 | **H1** (holdout) |
| `hte3_bandit_opt/datasets_nib-{etoh,meoh}.csv` (Stevens et al. 2022) | 66 × 23, or 33 × 46 | ligand 23 (× solvent 2) | substrate (33) × solvent (2), crossed | GPL-3.0 | **H2** / H2a (holdout) |
| `hte_arylation/experiment_index.csv` (EDBO, Shields et al. 2021) | 9 × 192 | base 4 × ligand 12 × solvent 4 | concentration (3) × temperature (3), crossed | not recorded locally | **H3** (holdout, secondary) |
| `edbo_desc/*` | — | — | — | — | descriptor tables only (no outcomes); used for kernels |
| `rxnoptbench/*` | 552 literature tables of 5–8 options | — | — | see `LICENSE-DATA.md` | question fragments, no shared grid |
| `data/derived/e1_hte/bh_yields.csv` | — | — | — | — | derived from T2 |
| `moleculariq`, `molpuzzle`, `molquest`, `scibench` | — | — | — | — | QA benchmarks, not outcome tables |

Same-data re-cuts (for example, BH with additives as tasks) are possible but are not independent datasets.

## 2. Public candidates (not downloaded)

The licence of every ORD copy is CC-BY-SA-4.0 (V, ord-data repository licence). It is share-alike, so derived data
that is redistributed must carry the same licence. ORD sizes are those of the Parquet files on the Hugging Face mirror
(V). Designs are from ORD's own descriptions (V) unless tagged otherwise.

| # | dataset | URL, file, size, licence | tasks × grid | task attributes | outcome | factor-specific structure plausible? | meets the bar? |
|---|---|---|---|---|---|---|---|
| 1 | **AIChemEco amide coupling** (Chem Sci 2025, 10.1039/d5sc03364k) | https://open-reaction-database.org/dataset/ord_dataset-47eaacc46c3a4487bbdf99adb1a15e41 (8.36 MB); https://github.com/aichemeco/amide_coupling `data/all_HTE_with_condition.csv` (17.7 MB, no data licence stated) | 632 amine–acid pairs × 95 conditions; 47,015 reactions, about 78 % filled (I). Factor layout of the 95 conditions **not verified** | amine (70) × acid (66), sparsely crossed | yield | yes: activator ↔ acid, base ↔ amine (I) | yes, if the 95 conditions form a factorial |
| 2 | **Cernak Suzuki 12×10 informer** (Nat Synth 2023, 10.1038/s44160-023-00351-1) | https://open-reaction-database.org/dataset/ord_dataset-3b8a2ef300e145468579027f206a3ac8 (189 KB) | 120 × 12; 1440 = complete (I). Grid = 5 precatalysts + 6 solvent/base combinations, **not a clean factorial** | aryl halide (12) × boron reagent (10), fully crossed | yield (I) | yes: precatalyst ↔ halide, base/solvent ↔ boron species (I) | just (12 cells) |
| 3 | **Koch indazole Suzuki / Buchwald–Hartwig** (Münster; paper DOI not yet listed) | https://open-reaction-database.org/dataset/ord_dataset-ac635aec48874e5baa28470ea59f0996 (100 KB) | 41 × 24 (catalyst 6 × base 2 × solvent 2); 984 = complete | coupling partner (20 boronic + 21 amines); reaction type | LC-MS relative product formation | yes: base ↔ reaction type, catalyst ↔ partner (I) | yes |
| 4 | **Chan–Lam coupling of primary sulfonamides** (Doyle / Janssen, ACS Catal 2025; 10.26434/chemrxiv-2024-22jrq) | https://open-reaction-database.org/dataset/ord_dataset-5c9a10329a8a48968d18879a48bb8ab2 (725 KB); https://github.com/doyle-lab-ucla/CL-sulfonamides `ChanLam_full_dataset.csv` (7.4 MB, no licence file) | sulfonamide 44 × boronic acid 2; Cu 4, bases 21, solvents 4, triplicates; 3,904 unique reactions (V). Main screen about 32 pairs × 96 cells (I), completeness **to check** | sulfonamide × boronic acid, crossed (only 2 boronic acids) | yield (UPLC-MS) | yes: base ↔ sulfonamide acidity, Cu/solvent ↔ boronic acid (I) | probably |
| 5 | **Nie et al., asymmetric photo-organocatalysis** (Nat Commun 2023) | https://open-reaction-database.org/dataset/ord_dataset-c5b00523487a4211a194160edf45e9ab (180 KB); Figshare 22826312 `Raw data of Figures.zip` (369 KB, CC BY 4.0) | 10 × 143 (photocatalyst 13 × organocatalyst 11); 1430 = complete | bromoacetophenone (one attribute, electron-withdrawing class) | ee (ion-mobility MS), relative MS yield | partly: photocatalyst ↔ reducibility; organocatalyst mainly sets ee (I) | yes |
| 6 | Nippa et al., late-stage borylation (Nat Chem 2024) | https://github.com/ETHmodlab/lsfml `lsfml/data/experimental_rxndata.csv` (240 KB, MIT); Zenodo 8118845 ("other-open") | 40 × 24 (ligand 6 × solvent 4); 956 of 960 | drug / fragment / literature substrate (not crossed) | binary success, LC-MS yield | weak | yes |
| 7 | Cernak 50,688 C–N couplings (JACS 2026) | https://open-reaction-database.org/dataset/ord_dataset-805ad863feef48579d95d86a728035f4 (5.16 MB) | 8 tasks; conditions are a union of screens (33 catalysts, 164 ligands, 17 bases, temperature; Pd/Ni/Cu), **not one factorial**; coverage per pair unknown | amine (2) × aryl halide (4), crossed | assay yield | yes | unclear |
| 8 | Cernak reductive amination (Nat Synth 2023) | https://open-reaction-database.org/dataset/ord_dataset-2be11f57f3304e678ea8469baf6dd1bc (115 KB) | 16 × 48 (I); the 48 conditions are not decoded | carbonyl compound (aldehyde / ketone) | yield (I) | unclear | yes |
| 9 | Zahrt et al., Science 2019 (chiral phosphoric acids) | Science SI only; size unknown; journal SI, no explicit licence | 25 × 43 catalysts; 1075 = complete (S) | imine (5) × thiol (5), fully crossed | ee | no: one-factor grid (like T5 / H2, H = 0 by construction) | partly |
| 10 | HW-NAS-Bench (non-chemistry, ICLR 2021) | https://github.com/GATECH-EIC/HW-NAS-Bench `HW-NAS-Bench-v1_0.pickle` (10.8 MB, MIT) | 18 × 15,625 (5⁶ architecture cells, I); complete | device (6) × dataset (3), crossed (V) | latency, energy | yes: the cost of each operation depends on the device | yes |
| 11 | Corn N-rate trials (non-chemistry; Ransom et al. 2021) | Zenodo 5156911 `8.Yield_Plant_Measurements.xlsx` (1.35 MB, CC0) | 49 site-years × about 16 N rate × timing treatments (I) | state (8) × year (3), plus soil and weather covariates | grain yield | yes: timing ↔ drainage (I) | grid is ordinal |

**Checked and failing.**
- **MALDI amine / bromide** (Lin et al. 2018): `maldi-amine.csv` (44.7 KB) and `maldi-bromide.csv` (44.2 KB) in
  https://github.com/doyle-lab-ucla/bandit-optimization `datasets/` (GPL-3.0). Identical-size copies are in
  https://github.com/doyle-lab-ucla/ochem-data `deebo/` (CC-BY-4.0). There are 192 substrates against 1 partner, each
  under 4 catalytic methods, so the grid has 4 cells (S).
- **`cn-raw.csv`** (764 KB): the raw Ahneman data, already on disk as T2.
- **Rest of ochem-data:** duplicates of T2, T4, H2 and the one-substrate C–H arylation. The `Vbur` table (about 5 pairs ×
  90 ligands, I) has too few tasks, and asym_epox and kraken are descriptors only.
- **Perera Suzuki (full):** ORD `68cb8b4b…` (480 KB) is 15 pairs × 384 cells and duplicates T1 apart from blank rows
  and 3 pairs.
- **Further ORD duplicates of local data:** `675eddca` (T5), `7acd6ad2` (T3), `7d8f5fd9` (H1), `46ff9a32` (T2).
- **Too few tasks, no shared grid, or too sparse:**
  - Pfizer 39k: mixed reaction classes, no shared grid.
  - Bernhard photodehalogenation: 1 task.
  - Ni Suzuki 450 (I) and Newman 2023 Heck: too few tasks.
  - Reizman (Summit / Olympus): continuous variables.
  - Kutchukian informers.
  - Shields arylation and EDBO+: one substrate each.
  - Rinehart et al. 2023: about 15 % filled (S); Zenodo 8185014 is about 25 GB.
  - Samha 2024: ligand-only grid, 720 / 1008 cells.
  - Prieto Kullmer 2022, Saebi 2023 (I) and Kariofillis 2022 (S): no shared grid.
- **Design not checked:** ORD "Nano CN informers 1728", "Golden 288", "imidazopyridines 384", "Pd BH 288".

## 3. Top 5 for testing factor-specific transfer

1. **AIChemEco amide coupling.**
   - Why: largest (632 tasks). Its tasks cross two attributes, and the activator ↔ acid / base ↔ amine split is
     exactly the per-term routing hypothesis.
   - Risks: the condition layout is unverified, the table is about 78 % filled, and the GitHub copy has no data
     licence (the ORD copy is CC-BY-SA-4.0).
2. **Cernak Suzuki 12×10.**
   - Why: complete, with the cleanest fully crossed task design (12 × 10).
   - Risks: the 12-cell grid is not a factorial, so the ANOVA basis needs a 5 + 6 encoding or one 12-level factor.
3. **Koch indazole.** A complete 6 × 2 × 2 factorial over 41 tasks. Its reaction-type attribute should change the base
   effect.
4. **Chan–Lam sulfonamides.** A 96-cell three-factor grid with crossed tasks. Completeness must be checked after
   download.
5. **Nie photo-organocatalysis.** Complete 13 × 11 grid, CC BY 4.0. It has only one task attribute and an ee outcome.

If downloads are approved, inspect only design-level metadata before any analysis (as was done for H1–H3), and freeze
a manifest before looking at outcomes.

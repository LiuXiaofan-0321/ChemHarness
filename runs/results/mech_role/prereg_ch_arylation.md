# Pre-registration: mechanistic roles for the ARYL table (Pd-catalysed direct C-H arylation of imidazoles with (hetero)aryl bromides (phosphine ligand screen))

Written 2026-12-02T02:39:27-05:00, BEFORE any outcome statistic (yield summary, main effect, correlation, search result) was computed on this table by this study.

## What had been seen when this was written
- The file's design columns: substrate SMILES/names and condition levels; grid completeness (row counts, no missing yields). No yield value was printed or summarised.
- The earlier hte3 agent (2026-12-01) recorded only the grid dimensions of this file (data/raw/hte3_bandit_opt/SOURCE.txt) and did not use it.
- Literature knowledge: the author of these roles (an LLM agent, Claude) knows the source papers in general terms (Nielsen 2018: optimal sulfonyl fluoride / base pairs depend on the alcohol class; Wang 2024: some ligands are generally good across substrate pairs). It does not recall per-substrate results. The roles are therefore pre-registered relative to the data analysis, not blind to the publication.
- Results on the three other tables (SUZUKI, BH, AMIDE) of this study had been computed (kernel analysis and sequential evaluation); the new tables had only been put through a code-path dry run with random synthetic yields (no real outcome used).

## Data
`data/raw/ch_arylation_wang2024/datasets_aryl-scope-ligand.csv` sha256 `c522309d47837fc8b01219d4a67672837608ae7ed08e1010305ffef1eb363f90`; 64 campaigns x 24 conditions; factors ['ligand'].

## Substrate attributes (computed from SMILES only; scripts/mech_role/tables.py)
- `imidazole`: which imidazole (C-H coupling partner) the campaign uses (8 imidazoles)
- `imid_c2`: whether the imidazole carries H or a substituent at C2 (C2-H / C2-substituted)
- `aryl_bromide`: which aryl bromide the campaign uses (8 aryl bromides)
- `arbr_class`: class of the aryl bromide (ortho-substituted phenyl / pyridyl / five-membered heteroaryl / benzo-fused bicyclic)

| campaign | imidazole | imid_c2 | aryl_bromide | arbr_class | substrate SMILES |
|---|---|---|---|---|---|
| e1|nA | nA | C2-H | e1 | five-membered heteroaryl | `CCOC(=O)c1cc(Br)cn1CC; Cn1ccnc1` |
| e1|nB | nB | C2-H | e1 | five-membered heteroaryl | `CCOC(=O)c1cc(Br)cn1CC; CC(C)n1ccnc1` |
| e1|nC | nC | C2-H | e1 | five-membered heteroaryl | `CCOC(=O)c1cc(Br)cn1CC; Cn1cnc(C#N)c1` |
| e1|nD | nD | C2-substituted | e1 | five-membered heteroaryl | `CCOC(=O)c1cc(Br)cn1CC; CC(C)c1nccn1C` |
| e1|nE | nE | C2-substituted | e1 | five-membered heteroaryl | `CCOC(=O)c1cc(Br)cn1CC; Cc1cn(Cc2ccccc2)c(C)n1` |
| e1|nF | nF | C2-substituted | e1 | five-membered heteroaryl | `CCOC(=O)c1cc(Br)cn1CC; FC(F)n1ccnc1-c1ccccc1` |
| e1|nG | nG | C2-H | e1 | five-membered heteroaryl | `CCOC(=O)c1cc(Br)cn1CC; N#Cc1ccc(-n2ccnc2)cc1` |
| e1|nI | nI | C2-substituted | e1 | five-membered heteroaryl | `CCOC(=O)c1cc(Br)cn1CC; O=[N+]([O-])c1ccc(-n2ccnc2-c2ccccc2)cc1` |
| e10|nA | nA | C2-H | e10 | pyridyl | `FC(F)(F)c1cncc(Br)c1; Cn1ccnc1` |
| e10|nB | nB | C2-H | e10 | pyridyl | `FC(F)(F)c1cncc(Br)c1; CC(C)n1ccnc1` |
| e10|nC | nC | C2-H | e10 | pyridyl | `FC(F)(F)c1cncc(Br)c1; Cn1cnc(C#N)c1` |
| e10|nD | nD | C2-substituted | e10 | pyridyl | `FC(F)(F)c1cncc(Br)c1; CC(C)c1nccn1C` |
| e10|nE | nE | C2-substituted | e10 | pyridyl | `FC(F)(F)c1cncc(Br)c1; Cc1cn(Cc2ccccc2)c(C)n1` |
| e10|nF | nF | C2-substituted | e10 | pyridyl | `FC(F)(F)c1cncc(Br)c1; FC(F)n1ccnc1-c1ccccc1` |
| e10|nG | nG | C2-H | e10 | pyridyl | `FC(F)(F)c1cncc(Br)c1; N#Cc1ccc(-n2ccnc2)cc1` |
| e10|nI | nI | C2-substituted | e10 | pyridyl | `FC(F)(F)c1cncc(Br)c1; O=[N+]([O-])c1ccc(-n2ccnc2-c2ccccc2)cc1` |
| e2|nA | nA | C2-H | e2 | five-membered heteroaryl | `CC(=O)c1ccc(Br)s1; Cn1ccnc1` |
| e2|nB | nB | C2-H | e2 | five-membered heteroaryl | `CC(=O)c1ccc(Br)s1; CC(C)n1ccnc1` |
| e2|nC | nC | C2-H | e2 | five-membered heteroaryl | `CC(=O)c1ccc(Br)s1; Cn1cnc(C#N)c1` |
| e2|nD | nD | C2-substituted | e2 | five-membered heteroaryl | `CC(=O)c1ccc(Br)s1; CC(C)c1nccn1C` |
| e2|nE | nE | C2-substituted | e2 | five-membered heteroaryl | `CC(=O)c1ccc(Br)s1; Cc1cn(Cc2ccccc2)c(C)n1` |
| e2|nF | nF | C2-substituted | e2 | five-membered heteroaryl | `CC(=O)c1ccc(Br)s1; FC(F)n1ccnc1-c1ccccc1` |
| e2|nG | nG | C2-H | e2 | five-membered heteroaryl | `CC(=O)c1ccc(Br)s1; N#Cc1ccc(-n2ccnc2)cc1` |
| e2|nI | nI | C2-substituted | e2 | five-membered heteroaryl | `CC(=O)c1ccc(Br)s1; O=[N+]([O-])c1ccc(-n2ccnc2-c2ccccc2)cc1` |
| e3|nA | nA | C2-H | e3 | benzo-fused bicyclic | `Brc1ccc2occc2c1; Cn1ccnc1` |
| e3|nB | nB | C2-H | e3 | benzo-fused bicyclic | `Brc1ccc2occc2c1; CC(C)n1ccnc1` |
| e3|nC | nC | C2-H | e3 | benzo-fused bicyclic | `Brc1ccc2occc2c1; Cn1cnc(C#N)c1` |
| e3|nD | nD | C2-substituted | e3 | benzo-fused bicyclic | `Brc1ccc2occc2c1; CC(C)c1nccn1C` |
| e3|nE | nE | C2-substituted | e3 | benzo-fused bicyclic | `Brc1ccc2occc2c1; Cc1cn(Cc2ccccc2)c(C)n1` |
| e3|nF | nF | C2-substituted | e3 | benzo-fused bicyclic | `Brc1ccc2occc2c1; FC(F)n1ccnc1-c1ccccc1` |
| e3|nG | nG | C2-H | e3 | benzo-fused bicyclic | `Brc1ccc2occc2c1; N#Cc1ccc(-n2ccnc2)cc1` |
| e3|nI | nI | C2-substituted | e3 | benzo-fused bicyclic | `Brc1ccc2occc2c1; O=[N+]([O-])c1ccc(-n2ccnc2-c2ccccc2)cc1` |
| e4|nA | nA | C2-H | e4 | ortho-substituted phenyl | `Brc1ccccc1-c1ccccc1; Cn1ccnc1` |
| e4|nB | nB | C2-H | e4 | ortho-substituted phenyl | `Brc1ccccc1-c1ccccc1; CC(C)n1ccnc1` |
| e4|nC | nC | C2-H | e4 | ortho-substituted phenyl | `Brc1ccccc1-c1ccccc1; Cn1cnc(C#N)c1` |
| e4|nD | nD | C2-substituted | e4 | ortho-substituted phenyl | `Brc1ccccc1-c1ccccc1; CC(C)c1nccn1C` |
| e4|nE | nE | C2-substituted | e4 | ortho-substituted phenyl | `Brc1ccccc1-c1ccccc1; Cc1cn(Cc2ccccc2)c(C)n1` |
| e4|nF | nF | C2-substituted | e4 | ortho-substituted phenyl | `Brc1ccccc1-c1ccccc1; FC(F)n1ccnc1-c1ccccc1` |
| e4|nG | nG | C2-H | e4 | ortho-substituted phenyl | `Brc1ccccc1-c1ccccc1; N#Cc1ccc(-n2ccnc2)cc1` |
| e4|nI | nI | C2-substituted | e4 | ortho-substituted phenyl | `Brc1ccccc1-c1ccccc1; O=[N+]([O-])c1ccc(-n2ccnc2-c2ccccc2)cc1` |
| e5|nA | nA | C2-H | e5 | pyridyl | `CC(C)(C)NS(=O)(=O)c1cncc(Br)c1; Cn1ccnc1` |
| e5|nB | nB | C2-H | e5 | pyridyl | `CC(C)(C)NS(=O)(=O)c1cncc(Br)c1; CC(C)n1ccnc1` |
| e5|nC | nC | C2-H | e5 | pyridyl | `CC(C)(C)NS(=O)(=O)c1cncc(Br)c1; Cn1cnc(C#N)c1` |
| e5|nD | nD | C2-substituted | e5 | pyridyl | `CC(C)(C)NS(=O)(=O)c1cncc(Br)c1; CC(C)c1nccn1C` |
| e5|nE | nE | C2-substituted | e5 | pyridyl | `CC(C)(C)NS(=O)(=O)c1cncc(Br)c1; Cc1cn(Cc2ccccc2)c(C)n1` |
| e5|nF | nF | C2-substituted | e5 | pyridyl | `CC(C)(C)NS(=O)(=O)c1cncc(Br)c1; FC(F)n1ccnc1-c1ccccc1` |
| e5|nG | nG | C2-H | e5 | pyridyl | `CC(C)(C)NS(=O)(=O)c1cncc(Br)c1; N#Cc1ccc(-n2ccnc2)cc1` |
| e5|nI | nI | C2-substituted | e5 | pyridyl | `CC(C)(C)NS(=O)(=O)c1cncc(Br)c1; O=[N+]([O-])c1ccc(-n2ccnc2-c2ccccc2)cc1` |
| e7|nA | nA | C2-H | e7 | ortho-substituted phenyl | `Fc1ccccc1Br; Cn1ccnc1` |
| e7|nB | nB | C2-H | e7 | ortho-substituted phenyl | `Fc1ccccc1Br; CC(C)n1ccnc1` |
| e7|nC | nC | C2-H | e7 | ortho-substituted phenyl | `Fc1ccccc1Br; Cn1cnc(C#N)c1` |
| e7|nD | nD | C2-substituted | e7 | ortho-substituted phenyl | `Fc1ccccc1Br; CC(C)c1nccn1C` |
| e7|nE | nE | C2-substituted | e7 | ortho-substituted phenyl | `Fc1ccccc1Br; Cc1cn(Cc2ccccc2)c(C)n1` |
| e7|nF | nF | C2-substituted | e7 | ortho-substituted phenyl | `Fc1ccccc1Br; FC(F)n1ccnc1-c1ccccc1` |
| e7|nG | nG | C2-H | e7 | ortho-substituted phenyl | `Fc1ccccc1Br; N#Cc1ccc(-n2ccnc2)cc1` |
| e7|nI | nI | C2-substituted | e7 | ortho-substituted phenyl | `Fc1ccccc1Br; O=[N+]([O-])c1ccc(-n2ccnc2-c2ccccc2)cc1` |
| e9|nA | nA | C2-H | e9 | benzo-fused bicyclic | `Brc1ccc2c(ccn2Cc2ccccc2)c1; Cn1ccnc1` |
| e9|nB | nB | C2-H | e9 | benzo-fused bicyclic | `Brc1ccc2c(ccn2Cc2ccccc2)c1; CC(C)n1ccnc1` |
| e9|nC | nC | C2-H | e9 | benzo-fused bicyclic | `Brc1ccc2c(ccn2Cc2ccccc2)c1; Cn1cnc(C#N)c1` |
| e9|nD | nD | C2-substituted | e9 | benzo-fused bicyclic | `Brc1ccc2c(ccn2Cc2ccccc2)c1; CC(C)c1nccn1C` |
| e9|nE | nE | C2-substituted | e9 | benzo-fused bicyclic | `Brc1ccc2c(ccn2Cc2ccccc2)c1; Cc1cn(Cc2ccccc2)c(C)n1` |
| e9|nF | nF | C2-substituted | e9 | benzo-fused bicyclic | `Brc1ccc2c(ccn2Cc2ccccc2)c1; FC(F)n1ccnc1-c1ccccc1` |
| e9|nG | nG | C2-H | e9 | benzo-fused bicyclic | `Brc1ccc2c(ccn2Cc2ccccc2)c1; N#Cc1ccc(-n2ccnc2)cc1` |
| e9|nI | nI | C2-substituted | e9 | benzo-fused bicyclic | `Brc1ccc2c(ccn2Cc2ccccc2)c1; O=[N+]([O-])c1ccc(-n2ccnc2-c2ccccc2)cc1` |

## Chemist roles (pre-registered)

| factor | elementary step | attribute | justification |
|---|---|---|---|
| ligand | C-H cleavage (CMD) at the imidazole / competitive imidazole N-coordination | `imidazole` | In Pd/phosphine direct arylation of azoles the C-H cleavage (concerted metalation-deprotonation) at the imidazole is usually turnover-relevant and the imidazole's N3 competes with the phosphine for Pd; both depend on the imidazole (its C2 substitution in particular). Oxidative addition of the aryl bromides (all activated or heteroaryl bromides) is expected to be secondary. |

## LLM roles (pre-registered; 3 samples at T = 0.7, majority)

Prompt: reaction class, factor names, substrate list (names/SMILES) and the attribute list above; no yields, no condition levels (scripts/mech_role/elicit_roles.py).

| model | factor | majority attribute | votes | step (first majority sample) | file sha256 |
|---|---|---|---|---|---|
| glm-4.7 | - | no valid answer | - | ['RateLimitError: Error code: 429 - 余额不足或无可用资源包,请充值。'] | `afd289101c0eddc5` |
| gpt-6-luna | ligand | `imid_c2` | {'imid_c2': 3} | C–H activation (cyclometalation) of the imidazole | `e62c32f1ae4109eb` |
| gpt-6.2-sol | ligand | `arbr_class` | {'arbr_class': 3} | Oxidative addition of the aryl C–Br bond to Pd(0) | `9d9f88de0034b78f` |

## Hypotheses and decision rules
**H1 (role beats similarity).** In agreement ~ 1 + a + z(Tanimoto) + z(text), the coefficient of a (sharing the
imidazole) is > 0 with a 95% campaign-bootstrap CI excluding 0. Supporting: attribute-label permutation p < 0.05.
**H2 (which substrate).** Pairs sharing the imidazole agree better than pairs sharing the aryl bromide (marginal gap of
`imidazole` > gap of `aryl_bromide`), and in agreement ~ z(T_imidazole) + z(T_aryl_bromide) the imidazole component
has the larger coefficient.
**H3 (similarity is not the carrier).** Partial correlations of Tanimoto and of text (given role) are smaller than the
partial correlation of the role attribute.
**H5 (sequential).** Leave-one-pair-out (63 sources), budget 8, 5 seeds: chem_role needs fewer steps to 95% than
flat, tanimoto, text and uniform (paired difference < 0; a CI excluding 0 counts as confirmation). The LLM role
arms (see below) are compared head-to-head with chem_role; where they disagree with the chemist (aryl bromide vs
imidazole), the data decide which role assignment is right.

## Analysis plan (code frozen; sha256 at registration)
- Kernel analysis: `scripts/mech_role/kernel.py --tables ARYL` exactly as run on SUZUKI/BH/AMIDE: Pearson agreement of main-effect profiles (Spearman and top-1 transfer as sensitivity), campaign bootstrap 2000, permutation 1000, leave-one-campaign-out R2, off-role and LLM-role variants, factor-pair and whole-condition profiles.
- Sequential evaluation: `scripts/mech_role/seq_eval.py --tables ARYL`: packaged ChemHarness.optimise, transfer-form gate, leave-one-campaign-out, budget 8, steps to >= 95% of the campaign maximum (9 = not reached); arms random, cold, uniform, flat, data (DataLearnedStructure), chem_role, llm_role:<model>, tanimoto, text (SimilarityStructure); campaign bootstrap 4000, paired deltas.
- Nothing in this plan will be changed after outcomes are seen; any later analysis is labelled exploratory.

| file | sha256 |
|---|---|
| `scripts/mech_role/tables.py` | `1ce536bb0184e559e2dc24382df8e6fd13337ede02791ea899eec54a26968155` |
| `scripts/mech_role/kernel.py` | `bebe46558f132e17076edb13d570033e51ffe790ce85bc35c377a71d534fbdca` |
| `scripts/mech_role/seq_eval.py` | `d49bd862c83fef5618e46591ae29f46bb07aa479a06d1837c6ca8f27b2228f88` |
| `chemharness/mechrole.py` | `63c86f8a0b76430458104289c6368382447f79794316955e6de44b49f5302d93` |
| `chemharness/harness.py` | `2d465b0c7056d10144529965d84ddabe45248086594f3c031bd823670df8885d` |
| `chemharness/structure.py` | `68d8270ebf6d423ea364df3107d4cbbdbd1199577ae6bcc41f2de22551c08238` |
| `chemharness/memory.py` | `4dd1ae6026309c0b13a8244836309d01415127f7f18ac493792f3f8bfe77666a` |
| `chemharness/acquire.py` | `81ae0578c671263985e751bd4dd4afc65cb6396df5d8b84fd624d6ac68e60f88` |

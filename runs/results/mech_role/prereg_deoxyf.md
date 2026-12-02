# Pre-registration: mechanistic roles for the DEOXYF table (deoxyfluorination of alcohols with sulfonyl fluorides and an amidine, guanidine or phosphazene base)

Written 2026-12-02T02:39:27-05:00, BEFORE any outcome statistic (yield summary, main effect, correlation, search result) was computed on this table by this study.

## What had been seen when this was written
- The file's design columns: substrate SMILES/names and condition levels; grid completeness (row counts, no missing yields). No yield value was printed or summarised.
- The earlier hte3 agent (2026-12-01) recorded only the grid dimensions of this file (data/raw/hte3_bandit_opt/SOURCE.txt) and did not use it.
- Literature knowledge: the author of these roles (an LLM agent, Claude) knows the source papers in general terms (Nielsen 2018: optimal sulfonyl fluoride / base pairs depend on the alcohol class; Wang 2024: some ligands are generally good across substrate pairs). It does not recall per-substrate results. The roles are therefore pre-registered relative to the data analysis, not blind to the publication.
- Results on the three other tables (SUZUKI, BH, AMIDE) of this study had been computed (kernel analysis and sequential evaluation); the new tables had only been put through a code-path dry run with random synthetic yields (no real outcome used).

## Data
`data/raw/deoxyf_nielsen2018/datasets_deoxyf.csv` sha256 `1c6b0f2401e2d945fc8f0fc0a905249eb2eb7e42fdc92782e85ab2cbb4c90e85`; 37 campaigns x 20 conditions; factors ['fluoride', 'base'].

## Substrate attributes (computed from SMILES only; scripts/mech_role/tables.py)
- `degree`: substitution of the carbinol carbon (primary / secondary / tertiary)
- `activation`: whether the carbinol carbon is activated: benzylic, allylic, alpha-carbonyl or alpha-heteroatom (activated / unactivated)
- `cyclic`: whether the carbinol carbon is in a ring (ring / acyclic)

| campaign | degree | activation | cyclic | substrate SMILES |
|---|---|---|---|---|
| s1 | primary | unactivated | acyclic | `OCCCCC1=CC=CC=C1` |
| s2 | secondary | unactivated | acyclic | `OC(C)CCC1=CC=CC=C1` |
| s3 | tertiary | unactivated | acyclic | `CC(C)(O)CCC1=CC=CC=C1` |
| s4 | primary | unactivated | acyclic | `OCCCC1=NC(C2=CC=CC=C2)=C(C3=CC=CC=C3)O1` |
| s5 | secondary | unactivated | acyclic | `O=C(N(C)C(N=CN1C)=C1C2=O)N2CCCCC(C)O` |
| s6 | primary | unactivated | acyclic | `OC[C@H]1O[C@@H](N(C=N2)C3=C2C(N(C(C4=CC=CC=C4)=O)C(C5=CC=CC=C5)=O)=NC=N3)[C@H](OC(C6=CC=CC=C6)=O)[C@@H]1OC(C7=CC=CC=C7)=O` |
| s7 | primary | unactivated | acyclic | `OCCN(CC)C(C=C1)=CC=C1/N=N/C2=CC=C([N+]([O-])=O)C=C2Cl` |
| s8 | primary | unactivated | acyclic | `OCC1CCCCN1CCCC2=CC=CC=C2` |
| s9 | secondary | unactivated | ring | `O[C@@H]1C[C@@H](C1)OCC2=CC=CC=C2` |
| s10 | secondary | unactivated | ring | `O=C(OC)[C@H]1N(C(OC(C)(C)C)=O)C[C@H](O)C1` |
| s11 | secondary | unactivated | ring | `O=C(OC)[C@H]1N(C(OC(C)(C)C)=O)C[C@@H](O)C1` |
| s12 | secondary | unactivated | ring | `O[C@H]1[C@@H](O2)[C@@H](OC2(C)C)O[C@@H]1[C@@H](CO3)OC3(C)C` |
| s13 | secondary | unactivated | ring | `O[C@H]1[C@@]([H])(OC[C@@H]2OC(C)=O)[C@]2([H])OC1` |
| s14 | secondary | unactivated | ring | `O=C1C2=C(C=CC=C2)C(N1[C@H]3CC[C@H](O)CC3)=O` |
| s15 | secondary | unactivated | ring | `O=C1C2=C(C=CC=C2)C(N1[C@H]3CC[C@@H](O)CC3)=O` |
| s16 | secondary | unactivated | ring | `[H][C@](C1)(O)C[C@H]2CC[C@@H]1N2C(OC(C)(C)C)=O` |
| s17 | primary | activated | acyclic | `OCC1=CC=C(C2=CC=CC=C2)C=C1` |
| s18 | primary | activated | acyclic | `OCC1=CC=C(S(N(CCC)CCC)(=O)=O)C=C1` |
| s19 | primary | activated | acyclic | `OCC1=C(N=C(N1CC2=CC=C(C3=C(C4=NN=NN4C(C5=CC=CC=C5)(C6=CC=CC=C6)C7=CC=CC=C7)C=CC=C3)C=C2)CCCC)Cl` |
| s20 | primary | activated | acyclic | `OCN1C(C)=CC(C)=N1` |
| s21 | secondary | activated | acyclic | `O=C(OC)CCCOC1=CC([N+]([O-])=O)=C(C(C)O)C=C1OC` |
| s22 | secondary | activated | acyclic | `O[C@@H]([C@H](C)N1CCCC1)C2=CC=CC=C2` |
| s23 | primary | activated | acyclic | `OC/C=C(CC/C=C(CC/C=C(C)\C)\C)\C` |
| s24 | secondary | activated | acyclic | `C=CC(O)CCCCCCC` |
| s25 | tertiary | activated | acyclic | `C=CC(O)(C)CC/C=C(C)\C` |
| s26 | primary | unactivated | acyclic | `OCCC(C1=C(N2C(C3=CC=C(Cl)C=C3)=O)C=CC(OC)=C1)=C2C` |
| s27 | primary | unactivated | acyclic | `OCCN1C(C)=NC=C1[N+]([O-])=O` |
| s28 | secondary | unactivated | ring | `[H][C@]12CC[C@]3(C)C(C4=CC=CN=C4)=CC[C@@]3([H])[C@@]1(CC=C5C[C@@H](O)CC[C@]25C)[H]` |
| s29 | secondary | activated | ring | `O=C1C(O)CCO1` |
| s30 | primary | activated | acyclic | `O=C(C=C1CC[C@@]2([H])[C@]3([H])CC[C@@](O)([C@]3(C4)C)C(CO)=O)C=C[C@]1(C)[C@@]2([H])C4=O` |
| s31 | primary | unactivated | acyclic | `O=C([C@@H](NC(C1=CC=CC=C1)(C2=CC=CC=C2)C3=CC=CC=C3)CO)OC` |
| s32 | secondary | activated | ring | `[H][C@@]1(O2)O[C@@](CC[C@]34[H])(OO[C@]13C([C@H]([C@H]2O)C)CC[C@H]4C)C` |
| s33 | primary | unactivated | acyclic | `OCCCC1=CN2C(N=C1)=NC=N2` |
| s34 | secondary | unactivated | ring | `OC1CC2=CC=CC=C2C1` |
| s35 | primary | activated | acyclic | `FC(C=C1)=CC=C1C2=CC(CO)=NO2` |
| s36 | secondary | unactivated | acyclic | `CC(O)COC1=CC=CC=C1` |
| s37 | secondary | activated | acyclic | `ClC(C=C1)=CC=C1/C=C2C3=C(C(C(CN(CCCC)CCCC)O)=CC(Cl)=C3)C4=CC=C(Cl)C=C4\2` |

## Chemist roles (pre-registered)

| factor | elementary step | attribute | justification |
|---|---|---|---|
| fluoride | O-sulfonylation and leaving group of the C-F forming SN2 step | `degree` | The sulfonyl fluoride is the electrophile in O-sulfonylation of the alcohol and its aryl/perfluoroalkyl group sets the leaving-group ability of the sulfonate displaced by fluoride (SN2); both steps are governed by steric access to the carbinol carbon, i.e. primary vs secondary vs tertiary. |
| base | proton transfer in sulfonylation; basicity of the fluoride ion pair (SN2 vs E2) | `degree` | The base mediates proton transfer in sulfonylation and becomes the counter-cation of the fluoride that performs the SN2; its strength sets the substitution / elimination balance, which again is decided mainly by the substitution of the carbinol carbon (alternative considered: activation, i.e. benzylic/allylic ionisation; not chosen). |

## LLM roles (pre-registered; 3 samples at T = 0.7, majority)

Prompt: reaction class, factor names, substrate list (names/SMILES) and the attribute list above; no yields, no condition levels (scripts/mech_role/elicit_roles.py).

| model | factor | majority attribute | votes | step (first majority sample) | file sha256 |
|---|---|---|---|---|---|
| glm-4.7 | - | no valid answer | - | ['RateLimitError: Error code: 429 - 余额不足或无可用资源包,请充值。'] | `c3743af504e02063` |
| gpt-6-luna | fluoride | `degree` | {'degree': 2, 'activation': 1} | Fluoride displacement of the activated alcohol at carbon | `82027a4867cb9eda` |
| gpt-6-luna | base | `none` | {'activation': 1, 'none': 2} | Deprotonation of the alcohol during sulfonate formation | `82027a4867cb9eda` |
| gpt-6.2-sol | fluoride | `degree` | {'degree': 3} | O-sulfonylation: attack of the alcohol oxygen at sulfur with loss of fluoride | `a3f12b49e1b0856f` |
| gpt-6.2-sol | base | `none` | {'activation': 1, 'none': 2} | Proton transfer from the alcohol to the base during sulfonylation | `a3f12b49e1b0856f` |

## Hypotheses and decision rules
**H1 (role beats similarity).** In the kernel model agreement ~ 1 + a + z(Tanimoto) + z(text), the coefficient of a
(sharing the role attribute `degree`) is > 0 with a 95% campaign-bootstrap CI excluding 0, for each factor
(fluoride, base). Supporting: attribute-label permutation p < 0.05.
**H2 (specificity).** For each factor, `degree` has a larger marginal gap (mean agreement shared - not shared) than
the off-role attributes `activation` and `cyclic`.
**H3 (similarity is not the carrier).** Partial correlations of Tanimoto and of text (given role) are smaller than the
partial correlation of the role attribute.
**H4 (combination).** The fluoride x base interaction share (median over alcohols) is >= 0.3, and the transfer-form gate
selects whole-condition (full) or hybrid transfer for the majority of held-out alcohols in the chem_role arm.
**H5 (sequential).** Leave-one-alcohol-out, budget 8, 10 seeds: chem_role needs fewer steps to 95% than flat,
tanimoto, text and uniform (paired difference < 0; a CI excluding 0 counts as confirmation, otherwise as
"direction only"). LLM-role arms are reported with the same contrasts.

## Analysis plan (code frozen; sha256 at registration)
- Kernel analysis: `scripts/mech_role/kernel.py --tables DEOXYF` exactly as run on SUZUKI/BH/AMIDE: Pearson agreement of main-effect profiles (Spearman and top-1 transfer as sensitivity), campaign bootstrap 2000, permutation 1000, leave-one-campaign-out R2, off-role and LLM-role variants, factor-pair and whole-condition profiles.
- Sequential evaluation: `scripts/mech_role/seq_eval.py --tables DEOXYF`: packaged ChemHarness.optimise, transfer-form gate, leave-one-campaign-out, budget 8, steps to >= 95% of the campaign maximum (9 = not reached); arms random, cold, uniform, flat, data (DataLearnedStructure), chem_role, llm_role:<model>, tanimoto, text (SimilarityStructure); campaign bootstrap 4000, paired deltas.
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

# Option feature build report

Generated 2026-12-01 04:01 by `python -m chemharness.features --build`. Subsets: single, all, single_ref, all_ref (2747 items, 14028 options). Labeller: deepseek-flash, prompt v3.

## Values

- unique (axis, content, SMILES) values: **3279** (in options 3034, in fixed/constant conditions 1158, in reference entries 2170; overlapping)
- label source: llm 3279

- out-of-vocabulary LLM labels (mapped to 'other'; non-metal element symbols in `metals`, e.g. Sb of SbF6, dropped), by field: metals 10, roles 3, gas 3

## SMILES and identity

- values with a SMILES: 1498 / 3279 (45.7%)
- parsed and sanitised by RDKit: 1439 (96.1% of those with SMILES); parsed without sanitisation: 39; unparseable: 20
- InChIKey available: 1450 (44.2% of all values); other values use the normalised name
- distinct identities (ignoring axis): 2555 for 3279 raw values

## Label distribution per field

Counts over unique values (a value with several roles counts once per role). Default labels omitted.

- **roles** (3809): metal_catalyst 445, salt 335, energy 334, quantity 305, light 301, solvent 295, ligand 260, electrolyte 212, base 200, acid 156, photocatalyst 148, atmosphere_gas 143, electrode 137, reactant 131, additive 122, oxidant 81, reductant 58, other 44, none_or_absent 38, organocatalyst 36, hydrogen_atom_transfer_agent 25, radical_initiator 3
- **solvent_class** (297): mixture 83, aromatic 42, polar_aprotic 29, polar_protic 27, ethereal 24, chlorinated 23, aqueous 14, nitrile 14, ester_or_ketone 12, aliphatic 10, other 9, fluorinated_alcohol 7, neat 3
- **base_class** (200): alkoxide 37, pyridine_type 30, tertiary_amine 23, amidine_or_guanidine 20, carboxylate 15, carbonate 14, hydride_or_amide 14, other 11, phosphate 10, organometallic 8, hydroxide 7, bicarbonate 6, fluoride 5
- **base_pKaH_bin** (200): 10-15 64, 5-10 47, 15-25 43, <5 23, >25 23
- **acid_class** (158): lewis_acid_metal 50, strong_bronsted 49, carboxylic_acid 24, phosphoric_acid 17, lewis_acid_main_group 15, weak_bronsted 2, other 1
- **metals** (927): Cu 116, Na 84, Ni 71, Pd 64, K 63, Fe 61, Li 60, Rh 49, Ir 46, Ag 42, Co 34, Zn 26, Zr 25, Mn 25, Ru 24, Mg 19, Pt 16, Al 14, Cs 11, Sn 11, Ce 8, Ti 7, Pb 6, In 5, Hf 5
- **ligand_class** (414): bidentate_phosphine 107, bipyridine_or_phenanthroline 92, other 64, triaryl_phosphine 34, NHC 33, trialkyl_phosphine 18, cyclopentadienyl 17, amino_acid 15, biaryl_monophosphine 13, oxazoline_type 10, diamine 9, phosphoramidite_or_phosphite 2
- **photocatalyst_class** (148): iridium 38, other_organic 28, acridinium 23, xanthene_dye 18, ruthenium 15, cyanoarene_carbazole 10, other_metal 9, semiconductor 7
- **oxidant_class** (81): metal_oxidant 30, other 17, hypervalent_iodine 9, quinone 9, peroxide 8, persulfate 5, N_F_reagent 2, oxygen 1
- **anion** (971): chloride 214, tetrafluoroborate 103, carboxylate 88, bromide 77, hexafluorophosphate 73, triflate 68, perchlorate 50, iodide 46, alkoxide 42, carbonate 27, nitrate 26, fluoride 26, sulfate 21, acetylacetonate 17, other 15, oxide 13, phosphate 12, hexafluoroantimonate 11, hydroxide 10, amide 10, hydride 7, cyanide 6, sulfonate 5, triflimide 4
- **electrode_material** (137): graphite 26, stainless_steel 19, other 16, Pt 13, Ni 12, glassy_carbon 12, carbon_felt 10, Zn 6, RVC 5, Cu 3, Sn 3, Fe 3, Mg 2, Al 2, BDD 2, Ti 1, Pb 1, Ag 1
- **light_band** (301): blue 149, violet 81, uv 36, white 16, green 12, red 7
- **gas** (151): air 34, N2 29, Ar 16, H2 15, inert 13, O2 13, CO 12, other 10, CO2 9
- **is_absent** (41): True 41
- **is_chiral** (109): True 109
- **n_components** (194): 2 186, 3 6, 6 2

## Numeric parsing

Per raw axis: share of unique non-absent values (and of option occurrences) that yield a number.

| axis | quantity | unique parsed | occurrences parsed |
|---|---|---|---|
| reaction_temperature | temperature, temperature_min | 149/149 (100%) | 3484/3484 (100%) |
| reaction_time | time | 184/186 (99%) | 2844/2856 (100%) |
| light_condition | light.intensity_pct, light.power_W, light.wavelength_nm | 286/299 (96%) | 1805/1849 (98%) |
| Constant_Current | electro.current_density, electro.current_mA | 35/35 (100%) | 306/306 (100%) |
| Current_Density | electro.current_density, electro.current_mA | 55/55 (100%) | 453/453 (100%) |
| Constant_Quantity | electro.charge_F | 45/45 (100%) | 376/376 (100%) |
| Constant_Cell_Voltage | electro.voltage_V | 16/16 (100%) | 33/33 (100%) |
| Constant_Potential | electro.potential_V | 11/11 (100%) | 14/14 (100%) |
| pressure | pressure | 50/50 (100%) | 437/437 (100%) |
| atmosphere | pressure (gas) | 18/125 (14%) | 134/1859 (7%) |
| speed | other.speed | 25/28 (89%) | 100/126 (79%) |
| PH | other.pH | 7/7 (100%) | 8/8 (100%) |
| reagents | reagent.conc_M | 2/750 (0%) | 9/9187 (0%) |
| catalysts | catalyst.equiv | 1/626 (0%) | 4/4523 (0%) |
| ligand |  | 0/216 (0%) | 0/1030 (0%) |
| solvents | solvent.conc_M | 1/278 (0%) | 0/6396 (0%) |
| Electrolyte | electro.electrolyte.conc_M, electro.electrolyte.equiv | 133/156 (85%) | 483/587 (82%) |

Atmosphere and the substance columns (reagents etc.) only yield a number when the value states a pressure or an amount, so a low share is expected there. Multi-stage temperatures use the maximum; `temperature_min` is added in items where the minimum differs between options.

Unparsed temperature/time/light values: CFL | LEDs (0.4 W/cm²) | LEDs (0.8 W/cm2) | LEDs (0.8 W/cm²) | White LEDs | hv | hv (white light irradiation) | hv (white light) | hv, white light irradiation | indicated time | irradiation with xenon lamp | light irradiation | sunlight | white LEDs | x h

## Per-option chemistry features

- options: 14028; chem_features for all of them: 0.2 s (labels already cached)
- average features per option: **13.4**
- distinct feature keys: **3086** (use this as `dim` for a same-size text baseline)

| group | avg per option | distinct keys |
|---|---|---|
| id | 2.68 | 2513 |
| cls | 5.66 | 388 |
| rd | 3.04 | 119 |
| num | 1.56 | 50 |
| absent | 0.13 | 11 |
| n_components | 0.29 | 5 |

Without identity keys: 573 distinct keys.

## Random examples (value -> labels)

- [solvents] **THF** `C1CCOC1` -> roles=solvent; solvent_class=ethereal
- [reaction_time] **48h total (24h initial + 24h after second TMG addition)** -> roles=quantity
- [catalysts] **copper(II) chloride** `[Cl-].[Cl-].[Cu+2]` -> roles=metal_catalyst; metals=Cu; anion=chloride
- [reaction_temperature] **–78 °C** -> roles=energy
- [Electrolyte] **NBu4PF6 (100 mol%)** -> roles=electrolyte,salt; anion=hexafluorophosphate
- [catalysts] **[RhCl(nbd)]2** `[Cl][Rh]1([Cl])[CH]2C3C=CC(C3)C2C2C3C=CC(C3)[CH]21` -> roles=metal_catalyst; metals=Rh; anion=chloride
- [light_condition] **light irradiation** -> roles=light; light_band=white
- [reagents] **TMAOTf** `C[N+](C)(C)C.O=S(=O)([O-])C(F)(F)F` -> roles=additive,salt; anion=triflate
- [reagents] **KOPh** `[K+].[O-]c1ccccc1` -> roles=base; base_class=alkoxide; base_pKaH_bin=10-15; metals=K; anion=alkoxide
- [reagents] **Yt(OTf)3** `O=S(=O)([O-])C(F)(F)F.O=S(=O)([O-])C(F)(F)F.O=S(=O)([O-])C(F` -> roles=metal_catalyst,acid; acid_class=lewis_acid_metal; metals=Y; anion=triflate

## Manual spot check of LLM labels

| prompt | sample (`--sample 30 --seed S --axes ...`) | clear errors | notes |
|---|---|---|---|
| v1 | seed 11 | 5/30 (17%) | Et3SiPh, EtNHBoc -> additive (reactants); MeSMe in catalysts -> additive; PPh2Me -> ligand_class other; DMAP-OED (electron donor) -> additive |
| v2 | seed 23 (fresh) | 3/30 (10%) | neopentyl alcohol (reagent) -> solvent; Et2NH -> tertiary_amine; BnBF3K -> anion fluoride; Bu4NSCN ambiguous |
| v2 | seed 11 (re-check) | 1/30 | Grubbs II lost NHC; the five v1 errors fixed or defensible |
| v3 (used) | seed 37 (fresh) | 1/30 (3%) | PhSMe (organocatalyst) given a spurious ligand_class=other; all v1/v2 errors above fixed |

v2 added the `reactant` role and stricter `additive`; v3 added amine-class, reagent-column, RBF3K and
Grubbs/PEPPSI guidance. Few-shot examples were not taken from the samples, but two sampled values
coincide with them (PhSH in seed 23, Xphos in seed 37); both were labelled correctly.

## Cost

- labelling calls in the LLM cache: 397, prompt tokens 2593943, completion tokens 260071, estimated cost US$0.5451

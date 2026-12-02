# Chemist mechanistic roles for the three existing HTE tables (POST HOC)

Label: **post hoc**. All three tables had been analysed in earlier work of this project (brainstorm B, hte3, ht_structure)
before these roles were written (2026-12-02), so these annotations are not blind to the data. They encode textbook
mechanisms; the role of a factor = the elementary step it mainly acts on, and the substrate feature that step depends on.
"none" = the feature that step depends on does not vary between the campaigns of the table (prediction: the factor's
effects transfer between all campaigns, independent of substrate similarity).
Machine-readable copy: `scripts/mech_role/tables.py` (`CHEM_ROLES`).

## SUZUKI (Perera 2018; 4 quinoline electrophiles x 3 indazole boron species; ligand x base x solvent)

| factor | elementary step | substrate feature (attribute) | one-line justification |
|---|---|---|---|
| ligand | oxidative addition | leaving group of the electrophile (`leaving_group`) | Ar-X oxidative addition to Pd(0) is the step most sensitive to the phosphine's donor strength and bulk, and its rate differs by orders of magnitude between Cl, Br, I and OTf. |
| base | transmetalation | boron species of the nucleophile (`boron_species`) | the base forms the boronate / Pd-OH species that transmetalates; B(OH)2, Bpin and BF3K need different activation (hydrolysis of BF3K and Bpin, boronate formation). |
| solvent | transmetalation | boron species (`boron_species`) | solvent (and its water/protic content) controls boronate formation, BF3K/Bpin hydrolysis and base solubility, i.e. the same step as the base. |

## BH (Ahneman 2018; 15 aryl halides with p-toluidine; ligand x base x additive)

| factor | elementary step | substrate feature (attribute) | one-line justification |
|---|---|---|---|
| ligand | oxidative addition / reductive elimination | halogen of the aryl halide (`halogen`) | biaryl phosphines tune oxidative addition, whose difficulty is set by the C-X bond (Cl >> Br > I); reductive elimination depends on the same Pd(Ar) fragment. |
| base | deprotonation of the Pd-bound amine | none (single amine, p-toluidine, in every campaign) | the base acts on the amine, which is constant, so no routing is expected: base effects should transfer between all aryl halides. |
| additive | catalyst inhibition (competitive coordination of the isoxazole / N-O oxidative addition) | heteroatom of the aryl halide ring (`ring`: phenyl vs pyridyl) | isoxazoles compete for Pd; with pyridyl halides the substrate itself is a competing N-donor, so the additive's harm/benefit should differ between benzenes and pyridines. |

## AMIDE (Wang 2024; 10 anilines + one fixed acid; activator x base x solvent)

| factor | elementary step | substrate feature (attribute) | one-line justification |
|---|---|---|---|
| activator | activation of the carboxylic acid (active ester / acyl fluoride / phosphinic anhydride formation) | none (one acid in every campaign) | the step the activator acts on involves only the acid, which is constant, so activator rankings should transfer between all anilines. |
| base | amine nucleophilicity / proton transfer in aminolysis | electron-poor vs neutral aniline (`elec`) | for weakly nucleophilic (electron-poor) anilines a nucleophilic base (e.g. N-methylimidazole) can act as an acyl-transfer catalyst, while for neutral anilines the base mainly scavenges acid. |
| solvent | medium (no specific step) | none | no specific substrate dependence expected (the authors also did not expect a notable solvent effect). |

Second chemist rule kept for comparison (written before the AMIDE data were analysed, `runs/results/hte3/prereg_chemist_rule.md`):
activator <- `steric` (ortho substitution of the aniline: size of the activated acyl species matters for hindered anilines),
base <- `elec`. It differs from the post-hoc roles above only for the activator (aminolysis step vs acid-activation step).
For BH the earlier rule (brainstorm B) was ligand, base <- `halogen` (no additive routing).

## Predictions these roles make (tested in `kernel/*.json`)
1. Factors with a role attribute: pairs that share the attribute agree better than pairs that do not, after
   controlling for overall Tanimoto and text similarity (positive partial coefficient of a).
2. Factors with role "none" (BH base, AMIDE activator and solvent): agreement does not depend on substrate similarity and
   should be high on average.
3. Off-role attributes do not predict agreement.

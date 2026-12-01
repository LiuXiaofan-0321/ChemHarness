# Pre-registration: chemist routing rule and substrate attributes for the amide-coupling table (AMIDE)

Written 2026-12-01, before any transfer/evaluation was run on this table. What had been seen at this time:
grid dimensions, per-aniline max yield and number of conditions within 95% of the max, and the paper's
statements (DPPCl-NMM best general condition; HATU-DIPEA better only for n10; DPPCl strong for n7).
No per-factor main effects, no cross-campaign correlations, no search results had been computed.

## Substrate attributes (assigned from structure; the NH2-bearing ring is "the ring")
| id | aniline | steric (ortho substituents flanking C-NH2) | elec (strong pi-acceptor on the ring, or azine) | ring |
|---|---|---|---|---|
| n1 | 4-amino-2-(trifluoromethyl)benzonitrile | none | poor (CN, CF3) | benzenoid |
| n2 | 1-(4-aminophenyl)-N-methylmethanesulfonamide | none | neutral (CH2-insulated) | benzenoid |
| n3 | 1,3-diphenyl-1H-pyrazol-5-amine | mono (N1-Ph) | neutral | heteroaryl |
| n4 | 2-bromo-4,6-dimethylaniline | di (Br, Me) | neutral | benzenoid |
| n5 | 3-amino-4-chlorobenzonitrile | mono (Cl) | poor (CN) | benzenoid |
| n6 | 2-methyl-4-nitroaniline | mono (Me) | poor (NO2) | benzenoid |
| n7 | 6-methylquinolin-5-amine | di (Me, ring fusion/peri H) | neutral | benzenoid |
| n8 | 2,6-diisopropylaniline | di (iPr, iPr) | neutral | benzenoid |
| n9 | 6-chloropyridazin-3-amine | none (ring N) | poor (azine) | heteroaryl |
| n10 | methyl 2-amino-4-chlorobenzoate | mono (CO2Me) | poor (CO2Me) | benzenoid |

## Chemist rule (AttributeRouting), fixed in advance
- activator <- steric: the size of the activated acyl species (OAt/OBt esters, acyl-uronium vs acyl fluoride / chloride /
  mixed phosphinic anhydride) matters most when the aniline nitrogen is flanked by ortho groups; anilines with the same
  ortho-substitution class should rank activators alike.
- base <- elec: with weakly nucleophilic (deactivated) anilines a nucleophilic base (N-methylimidazole) can act as an
  acyl-transfer catalyst, whereas for neutral anilines the base mainly scavenges acid; same electronic class -> same base ranking.
- solvent <- none: no substrate dependence expected (the authors also did not expect a notable solvent effect); uniform transfer.

## Holdouts
loco (9 sources); unseen attribute value: steric (sources with a different steric class), elec, ring.
2026-12-01T06:04:33-05:00

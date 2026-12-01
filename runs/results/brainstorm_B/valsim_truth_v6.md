
## SUZUKI: empirical value similarity (mean Spearman of axis profiles, campaigns differing only in that attribute)
| axis | attribute | value pair | empirical | glm-4.7 named | glm-4.7 masked | glm-4.5-air named | glm-4.5-air masked |
|---|---|---|---|---|---|---|---|
| ligand | leaving_group | Br ~ Cl | 0.12 | 0.83 | 0.57 | 0.63 | 0.90 |
| ligand | leaving_group | Br ~ I | 0.82 | 0.80 | 0.73 | 0.37 | 0.73 |
| ligand | leaving_group | Br ~ OTf | 0.46 | 0.55 | 0.43 | 0.23 | 0.30 |
| ligand | leaving_group | Cl ~ I | 0.05 | 0.77 | 0.50 | 0.47 | 0.80 |
| ligand | leaving_group | Cl ~ OTf | 0.53 | 0.53 | 0.38 | 0.23 | 0.27 |
| ligand | leaving_group | I ~ OTf | 0.61 | 0.52 | 0.43 | 0.20 | 0.33 |
| ligand | boron_species | B(OH)2 ~ BF3K | 0.66 | 0.47 | 0.27 | 0.77 | 0.53 |
| ligand | boron_species | B(OH)2 ~ Bpin | 0.88 | 0.72 | 0.58 | 0.37 | 0.47 |
| ligand | boron_species | BF3K ~ Bpin | 0.60 | 0.47 | 0.33 | 0.47 | 0.47 |
| base | leaving_group | Br ~ Cl | 0.64 | 0.85 | 0.72 | 0.73 | 0.90 |
| base | leaving_group | Br ~ I | 0.70 | 0.83 | 0.78 | 0.60 | 0.77 |
| base | leaving_group | Br ~ OTf | 0.42 | 0.55 | 0.47 | 0.27 | 0.30 |
| base | leaving_group | Cl ~ I | 0.69 | 0.82 | 0.68 | 0.63 | 0.87 |
| base | leaving_group | Cl ~ OTf | 0.40 | 0.55 | 0.43 | 0.33 | 0.27 |
| base | leaving_group | I ~ OTf | 0.74 | 0.53 | 0.45 | 0.23 | 0.33 |
| base | boron_species | B(OH)2 ~ BF3K | -0.45 | 0.45 | 0.38 | 0.83 | 0.53 |
| base | boron_species | B(OH)2 ~ Bpin | 0.64 | 0.67 | 0.52 | 0.37 | 0.37 |
| base | boron_species | BF3K ~ Bpin | -0.46 | 0.43 | 0.42 | 0.47 | 0.43 |
| solvent | leaving_group | Br ~ Cl | 0.67 | 0.82 | 0.70 | 0.50 | 0.90 |
| solvent | leaving_group | Br ~ I | 0.67 | 0.87 | 0.77 | 0.47 | 0.80 |
| solvent | leaving_group | Br ~ OTf | 0.67 | 0.52 | 0.48 | 0.20 | 0.30 |
| solvent | leaving_group | Cl ~ I | 0.20 | 0.80 | 0.68 | 0.50 | 0.87 |
| solvent | leaving_group | Cl ~ OTf | 0.07 | 0.52 | 0.47 | 0.20 | 0.30 |
| solvent | leaving_group | I ~ OTf | 0.87 | 0.52 | 0.47 | 0.13 | 0.30 |
| solvent | boron_species | B(OH)2 ~ BF3K | 0.20 | 0.40 | 0.40 | 0.77 | 0.47 |
| solvent | boron_species | B(OH)2 ~ Bpin | 0.55 | 0.62 | 0.60 | 0.33 | 0.30 |
| solvent | boron_species | BF3K ~ Bpin | -0.50 | 0.40 | 0.38 | 0.43 | 0.37 |

SUZUKI: Pearson / Spearman (LLM vs empirical) over 27 cells; and within each attribute
- glm-4.7 named: all: r=+0.39, rho=+0.40; leaving_group: r=-0.01, rho=+0.03; boron_species: r=+0.70, rho=+0.83
- glm-4.7 masked: all: r=+0.37, rho=+0.46; leaving_group: r=+0.27, rho=+0.28; boron_species: r=+0.32, rho=+0.10
- glm-4.5-air named: all: r=-0.29, rho=-0.19; leaving_group: r=-0.10, rho=-0.07; boron_species: r=-0.29, rho=-0.25
- glm-4.5-air masked: all: r=+0.05, rho=+0.09; leaving_group: r=-0.07, rho=+0.03; boron_species: r=-0.04, rho=+0.27

## BH: empirical value similarity (mean Spearman of axis profiles, campaigns differing only in that attribute)
| axis | attribute | value pair | empirical | glm-4.7 named | glm-4.7 masked | glm-4.5-air named | glm-4.5-air masked |
|---|---|---|---|---|---|---|---|
| ligand | halogen | Br ~ Cl | 0.60 | 0.65 | 0.40 | 0.63 | 0.83 |
| ligand | halogen | Br ~ I | 0.72 | 0.73 | 0.60 | 0.30 | 0.50 |
| ligand | halogen | Cl ~ I | 0.48 | 0.60 | 0.40 | 0.40 | 0.50 |
| ligand | arene | 2-pyridyl ~ 3-pyridyl | 0.87 | 0.38 | 0.68 | 0.80 | 0.77 |
| ligand | arene | 2-pyridyl ~ 4-CF3-phenyl | 0.73 | 0.18 | 0.20 | 0.20 | 0.30 |
| ligand | arene | 2-pyridyl ~ 4-Et-phenyl | 0.80 | 0.18 | 0.20 | 0.30 | 0.30 |
| ligand | arene | 2-pyridyl ~ 4-OMe-phenyl | 0.47 | 0.18 | 0.20 | 0.30 | 0.30 |
| ligand | arene | 3-pyridyl ~ 4-CF3-phenyl | 0.93 | 0.28 | 0.20 | 0.20 | 0.30 |
| ligand | arene | 3-pyridyl ~ 4-Et-phenyl | 0.73 | 0.28 | 0.20 | 0.30 | 0.30 |
| ligand | arene | 3-pyridyl ~ 4-OMe-phenyl | 0.60 | 0.28 | 0.20 | 0.30 | 0.30 |
| ligand | arene | 4-CF3-phenyl ~ 4-Et-phenyl | 0.60 | 0.72 | 0.63 | 0.70 | 0.77 |
| ligand | arene | 4-CF3-phenyl ~ 4-OMe-phenyl | 0.73 | 0.53 | 0.47 | 0.63 | 0.77 |
| ligand | arene | 4-Et-phenyl ~ 4-OMe-phenyl | 0.40 | 0.73 | 0.60 | 0.80 | 0.80 |
| base | halogen | Br ~ Cl | 0.60 | 0.75 | 0.53 | 0.53 | 0.80 |
| base | halogen | Br ~ I | 0.80 | 0.77 | 0.73 | 0.47 | 0.53 |
| base | halogen | Cl ~ I | 0.50 | 0.70 | 0.53 | 0.37 | 0.60 |
| base | arene | 2-pyridyl ~ 3-pyridyl | 1.00 | 0.37 | 0.80 | 0.77 | 0.43 |
| base | arene | 2-pyridyl ~ 4-CF3-phenyl | 0.83 | 0.15 | 0.25 | 0.20 | 0.30 |
| base | arene | 2-pyridyl ~ 4-Et-phenyl | 0.67 | 0.15 | 0.25 | 0.30 | 0.30 |
| base | arene | 2-pyridyl ~ 4-OMe-phenyl | 0.67 | 0.15 | 0.22 | 0.27 | 0.30 |
| base | arene | 3-pyridyl ~ 4-CF3-phenyl | 0.83 | 0.23 | 0.25 | 0.20 | 0.33 |
| base | arene | 3-pyridyl ~ 4-Et-phenyl | 0.67 | 0.23 | 0.25 | 0.30 | 0.33 |
| base | arene | 3-pyridyl ~ 4-OMe-phenyl | 0.67 | 0.23 | 0.22 | 0.27 | 0.33 |
| base | arene | 4-CF3-phenyl ~ 4-Et-phenyl | 0.33 | 0.72 | 0.70 | 0.67 | 0.77 |
| base | arene | 4-CF3-phenyl ~ 4-OMe-phenyl | 0.83 | 0.57 | 0.50 | 0.60 | 0.70 |
| base | arene | 4-Et-phenyl ~ 4-OMe-phenyl | 0.50 | 0.77 | 0.58 | 0.73 | 0.83 |
| additive | halogen | Br ~ Cl | 0.46 | 0.72 | 0.58 | 0.60 | 0.80 |
| additive | halogen | Br ~ I | 0.94 | 0.80 | 0.75 | 0.33 | 0.53 |
| additive | halogen | Cl ~ I | 0.40 | 0.68 | 0.58 | 0.37 | 0.57 |
| additive | arene | 2-pyridyl ~ 3-pyridyl | 0.71 | 0.38 | 0.85 | 0.77 | 0.67 |
| additive | arene | 2-pyridyl ~ 4-CF3-phenyl | 0.85 | 0.17 | 0.35 | 0.20 | 0.37 |
| additive | arene | 2-pyridyl ~ 4-Et-phenyl | 0.65 | 0.17 | 0.35 | 0.30 | 0.47 |
| additive | arene | 2-pyridyl ~ 4-OMe-phenyl | 0.65 | 0.17 | 0.30 | 0.27 | 0.50 |
| additive | arene | 3-pyridyl ~ 4-CF3-phenyl | 0.84 | 0.22 | 0.35 | 0.20 | 0.37 |
| additive | arene | 3-pyridyl ~ 4-Et-phenyl | 0.76 | 0.22 | 0.35 | 0.30 | 0.47 |
| additive | arene | 3-pyridyl ~ 4-OMe-phenyl | 0.74 | 0.22 | 0.30 | 0.27 | 0.50 |
| additive | arene | 4-CF3-phenyl ~ 4-Et-phenyl | 0.80 | 0.67 | 0.77 | 0.67 | 0.77 |
| additive | arene | 4-CF3-phenyl ~ 4-OMe-phenyl | 0.77 | 0.52 | 0.55 | 0.63 | 0.67 |
| additive | arene | 4-Et-phenyl ~ 4-OMe-phenyl | 0.92 | 0.73 | 0.58 | 0.70 | 0.87 |

BH: Pearson / Spearman (LLM vs empirical) over 39 cells; and within each attribute
- glm-4.7 named: all: r=-0.30, rho=-0.19; halogen: r=+0.73, rho=+0.73; arene: r=-0.27, rho=-0.05
- glm-4.7 masked: all: r=-0.00, rho=+0.02; halogen: r=+0.67, rho=+0.53; arene: r=-0.01, rho=+0.08
- glm-4.5-air named: all: r=-0.15, rho=-0.20; halogen: r=-0.26, rho=-0.26; arene: r=-0.14, rho=-0.19
- glm-4.5-air masked: all: r=-0.27, rho=-0.23; halogen: r=-0.30, rho=-0.27; arene: r=-0.19, rho=-0.06

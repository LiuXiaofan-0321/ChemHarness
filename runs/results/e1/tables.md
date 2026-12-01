## 1. Data and setup

- Source: https://raw.githubusercontent.com/rxn4chemistry/rxn_yields/master/data/Buchwald-Hartwig/Dreher_and_Doyle_input_data.xlsx (sheet `Plates1-3`), 3955 measured reactions, 15 campaigns (aryl halides: 5 arenes x Cl/Br/I), 4 ligands x 3 bases x 22 isoxazole additives (262-264 measured combinations per campaign). Relative utility = yield / campaign max.
- Ledger: `chemharness.ledger.Ledger`, scopes ['global', 'halogen', 'ring', 'arene'] with per-scope ridge penalties {'global': 1.0, 'halogen': 4.0, 'ring': 4.0, 'arene': 8.0}, within-campaign centring, ridge strength by the Ledger's own grouped CV on the write campaigns; kappa in [0.5, 1.0]. Primary features: `chem`.
- Ties in the prior are broken uniformly at random (64 shared permutations); CIs are percentile bootstraps over held-out campaigns (4000 resamples; a campaign held out in several rotations contributes its rotation average).
- Campaign-level ledger check (numpy vs chemharness Ledger): max |diff| = 4.7e-05.

| campaign | halogen | arene | n | max yield % | # within 95% of max | mean rel. utility |
| --- | --- | --- | --- | --- | --- | --- |
| 1-chloro-4-(trifluoromethyl)benzene | Cl | 4-CF3-phenyl | 264 | 45.0 | 2 | 0.278 |
| 1-bromo-4-(trifluoromethyl)benzene | Br | 4-CF3-phenyl | 263 | 54.2 | 7 | 0.496 |
| 1-iodo-4-(trifluoromethyl)benzene | I | 4-CF3-phenyl | 263 | 55.6 | 3 | 0.607 |
| 4-chloroanisole | Cl | 4-OMe-phenyl | 264 | 44.1 | 3 | 0.044 |
| 4-bromoanisole | Br | 4-OMe-phenyl | 264 | 67.8 | 5 | 0.382 |
| 4-iodoanisole | I | 4-OMe-phenyl | 264 | 68.2 | 3 | 0.477 |
| 1-chloro-4-ethylbenzene | Cl | 4-Et-phenyl | 262 | 16.2 | 2 | 0.238 |
| 1-bromo-4-ethylbenzene | Br | 4-Et-phenyl | 264 | 86.6 | 5 | 0.502 |
| 1-ethyl-4-iodobenzene | I | 4-Et-phenyl | 264 | 85.9 | 9 | 0.612 |
| 2-chloropyridine | Cl | 2-pyridyl | 264 | 91.4 | 6 | 0.476 |
| 2-bromopyridine | Br | 2-pyridyl | 264 | 97.3 | 9 | 0.539 |
| 2-iodopyridine | I | 2-pyridyl | 264 | 100.0 | 13 | 0.586 |
| 3-chloropyridine | Cl | 3-pyridyl | 264 | 68.8 | 4 | 0.201 |
| 3-bromopyridine | Br | 3-pyridyl | 264 | 98.7 | 4 | 0.436 |
| 3-iodopyridine | I | 3-pyridyl | 263 | 98.3 | 6 | 0.521 |

## 2. Prior quality (no learning)

| prior | Spearman(prior, yield) over candidates | Spearman over additives (additive score vs mean yield) | top-1 relative utility of the prior |
| --- | --- | --- | --- |
| DeepSeek-V4.1-Flash (named) | 0.178 [0.083, 0.278] | 0.166 [0.103, 0.225] | 0.510 [0.352, 0.675] |
| DeepSeek-V4.1-Flash (masked) | 0.181 [0.131, 0.229] | 0.083 [0.023, 0.138] | 0.630 [0.454, 0.791] |
| DeepSeek-V4-Pro (named) | 0.043 [-0.016, 0.105] | 0.101 [0.019, 0.180] | 0.305 [0.191, 0.438] |
| DeepSeek-V4-Pro (masked) | -0.151 [-0.250, -0.045] | -0.130 [-0.264, 0.009] | 0.469 [0.332, 0.604] |
| GLM-4.7-Flash (named) | 0.204 [0.125, 0.285] | 0.318 [0.216, 0.405] | 0.543 [0.407, 0.676] |
| GLM-4.7-Flash (masked) | -0.129 [-0.193, -0.057] | 0.076 [-0.030, 0.179] | 0.484 [0.364, 0.601] |
| GLM-4.5-Flash (named) | 0.234 [0.134, 0.318] | 0.209 [0.121, 0.293] | 0.646 [0.516, 0.760] |
| GLM-4.5-Flash (masked) | -0.098 [-0.208, 0.009] | -0.024 [-0.098, 0.048] | 0.431 [0.265, 0.614] |

Named-vs-masked agreement (mean per-campaign Spearman between the two priors): DeepSeek-V4.1-Flash 0.56, DeepSeek-V4-Pro 0.47, GLM-4.7-Flash 0.28, GLM-4.5-Flash -0.30

Correlation of within-campaign residuals between models: deepseek-flash named vs deepseek-v4-pro named: 0.99; deepseek-flash named vs glm-4.7-flash named: 0.98; deepseek-flash named vs glm-4.5-flash named: 0.98; deepseek-v4-pro named vs glm-4.7-flash named: 0.97; deepseek-v4-pro named vs glm-4.5-flash named: 0.97; glm-4.7-flash named vs glm-4.5-flash named: 0.99; deepseek-flash masked vs deepseek-v4-pro masked: 0.98; deepseek-flash masked vs glm-4.7-flash masked: 0.95; deepseek-flash masked vs glm-4.5-flash masked: 0.95; deepseek-v4-pro masked vs glm-4.7-flash masked: 0.96; deepseek-v4-pro masked vs glm-4.5-flash masked: 0.96; glm-4.7-flash masked vs glm-4.5-flash masked: 0.93. Caution: because the priors carry little within-campaign signal, every residual is close to the relative yield itself, so this 'shared error' is high almost by construction.

Correlation between the priors themselves (mean per-campaign Pearson): deepseek-flash named vs deepseek-v4-pro named: 0.61; deepseek-flash named vs glm-4.7-flash named: 0.19; deepseek-flash named vs glm-4.5-flash named: 0.03; deepseek-v4-pro named vs glm-4.7-flash named: 0.31; deepseek-v4-pro named vs glm-4.5-flash named: 0.07; glm-4.7-flash named vs glm-4.5-flash named: 0.51; deepseek-flash masked vs deepseek-v4-pro masked: 0.37; deepseek-flash masked vs glm-4.7-flash masked: 0.04; deepseek-flash masked vs glm-4.5-flash masked: -0.25; deepseek-v4-pro masked vs glm-4.7-flash masked: 0.25; deepseek-v4-pro masked vs glm-4.5-flash masked: 0.12; glm-4.7-flash masked vs glm-4.5-flash masked: -0.02

Within-campaign variance of the residual / variance of the relative yield (1 = prior explains nothing, >1 = prior adds variance): DeepSeek-V4.1-Flash (named) 0.98; DeepSeek-V4.1-Flash (masked) 0.98; DeepSeek-V4-Pro (named) 1.05; DeepSeek-V4-Pro (masked) 1.08; GLM-4.7-Flash (named) 0.96; GLM-4.7-Flash (masked) 1.14; GLM-4.5-Flash (named) 0.97; GLM-4.5-Flash (masked) 1.08

Cued-recall memorisation probe (paper cited explicitly, 5 campaigns x 30 combinations, asked for the reported yields): DeepSeek-V4.1-Flash: constant/null answers in 4/5 campaigns, Spearman on the rest 0.23 (uncued prior on the same rows 0.16), MAE 33 points; DeepSeek-V4-Pro: constant/null answers in 5/5 campaigns, Spearman on the rest nan (uncued prior on the same rows -0.05), MAE 34 points; GLM-4.7-Flash: constant/null answers in 5/5 campaigns, Spearman on the rest nan (uncued prior on the same rows 0.18), MAE 65 points; GLM-4.5-Flash: constant/null answers in 0/5 campaigns, Spearman on the rest 0.25 (uncued prior on the same rows 0.19), MAE 49 points.

## 3. rho: out-of-sample share of within-campaign residual variance explained

Pooled R^2 = 1 - SSE/SST over held-out campaigns, raw (can be negative) with 95% bootstrap CI; clip = max(0, R^2). For the constant prior the 'residual' is the relative yield itself.

| prior | features | near: held-out halogen (seen arenes) | far: held-out arenes | loco: one campaign held out (arene and halogen seen) | addcold: held-out halogen and unseen additives |
| --- | --- | --- | --- | --- | --- |
| DeepSeek-V4.1-Flash (named) | chem | 0.389 [0.16, 0.55] (clip 0.389; med 0.47) | 0.457 [0.34, 0.56] (clip 0.457; med 0.56) | 0.533 [0.41, 0.63] (clip 0.533; med 0.66) | 0.156 [-0.05, 0.31] (clip 0.156; med 0.24) |
| DeepSeek-V4.1-Flash (named) | chem_noid | 0.363 [0.14, 0.52] (clip 0.363; med 0.44) | 0.437 [0.32, 0.54] (clip 0.437; med 0.53) | – | 0.126 [-0.09, 0.28] (clip 0.126; med 0.21) |
| DeepSeek-V4.1-Flash (named) | identity | 0.359 [0.14, 0.51] (clip 0.359; med 0.44) | 0.444 [0.33, 0.54] (clip 0.444; med 0.51) | 0.519 [0.41, 0.61] (clip 0.519; med 0.62) | 0.186 [0.04, 0.30] (clip 0.186; med 0.23) |
| DeepSeek-V4.1-Flash (named) | text | 0.345 [0.13, 0.50] (clip 0.345; med 0.47) | 0.450 [0.34, 0.55] (clip 0.450; med 0.49) | – | 0.174 [-0.01, 0.31] (clip 0.174; med 0.20) |
| DeepSeek-V4.1-Flash (masked) | chem | 0.401 [0.18, 0.56] (clip 0.401; med 0.53) | 0.463 [0.35, 0.56] (clip 0.463; med 0.53) | 0.544 [0.43, 0.64] (clip 0.544; med 0.65) | 0.188 [0.01, 0.33] (clip 0.188; med 0.26) |
| DeepSeek-V4.1-Flash (masked) | chem_noid | 0.375 [0.16, 0.53] (clip 0.375; med 0.50) | 0.443 [0.33, 0.54] (clip 0.443; med 0.50) | – | 0.149 [-0.03, 0.29] (clip 0.149; med 0.24) |
| DeepSeek-V4.1-Flash (masked) | identity | 0.368 [0.16, 0.52] (clip 0.368; med 0.50) | 0.446 [0.33, 0.54] (clip 0.446; med 0.52) | 0.517 [0.40, 0.61] (clip 0.517; med 0.61) | 0.184 [0.06, 0.29] (clip 0.184; med 0.20) |
| DeepSeek-V4.1-Flash (masked) | text | 0.368 [0.16, 0.52] (clip 0.368; med 0.49) | 0.445 [0.34, 0.54] (clip 0.445; med 0.52) | – | 0.183 [0.03, 0.30] (clip 0.183; med 0.22) |
| DeepSeek-V4-Pro (named) | chem | 0.419 [0.20, 0.57] (clip 0.419; med 0.52) | 0.504 [0.40, 0.59] (clip 0.504; med 0.57) | 0.563 [0.45, 0.65] (clip 0.563; med 0.66) | 0.196 [0.01, 0.34] (clip 0.196; med 0.26) |
| DeepSeek-V4-Pro (named) | chem_noid | 0.391 [0.18, 0.54] (clip 0.391; med 0.48) | 0.484 [0.38, 0.57] (clip 0.484; med 0.54) | – | 0.163 [-0.02, 0.31] (clip 0.163; med 0.27) |
| DeepSeek-V4-Pro (named) | identity | 0.391 [0.19, 0.54] (clip 0.391; med 0.49) | 0.490 [0.39, 0.58] (clip 0.490; med 0.55) | 0.544 [0.44, 0.63] (clip 0.544; med 0.63) | 0.223 [0.09, 0.33] (clip 0.223; med 0.23) |
| DeepSeek-V4-Pro (named) | text | 0.377 [0.18, 0.52] (clip 0.377; med 0.48) | 0.480 [0.38, 0.57] (clip 0.480; med 0.54) | – | 0.212 [0.06, 0.33] (clip 0.212; med 0.24) |
| DeepSeek-V4-Pro (masked) | chem | 0.451 [0.25, 0.59] (clip 0.451; med 0.55) | 0.505 [0.40, 0.59] (clip 0.505; med 0.56) | 0.595 [0.49, 0.68] (clip 0.595; med 0.68) | 0.253 [0.08, 0.38] (clip 0.253; med 0.28) |
| DeepSeek-V4-Pro (masked) | chem_noid | 0.425 [0.24, 0.56] (clip 0.425; med 0.51) | 0.483 [0.38, 0.57] (clip 0.483; med 0.53) | – | 0.209 [0.04, 0.34] (clip 0.209; med 0.25) |
| DeepSeek-V4-Pro (masked) | identity | 0.433 [0.24, 0.57] (clip 0.433; med 0.53) | 0.493 [0.39, 0.58] (clip 0.493; med 0.53) | 0.573 [0.47, 0.65] (clip 0.573; med 0.65) | 0.256 [0.13, 0.35] (clip 0.256; med 0.23) |
| DeepSeek-V4-Pro (masked) | text | 0.426 [0.24, 0.56] (clip 0.426; med 0.51) | 0.491 [0.39, 0.58] (clip 0.491; med 0.51) | – | 0.253 [0.10, 0.37] (clip 0.253; med 0.24) |
| GLM-4.7-Flash (named) | chem | 0.385 [0.16, 0.55] (clip 0.385; med 0.51) | 0.468 [0.35, 0.57] (clip 0.468; med 0.52) | 0.532 [0.41, 0.63] (clip 0.532; med 0.65) | 0.172 [-0.02, 0.32] (clip 0.172; med 0.27) |
| GLM-4.7-Flash (named) | chem_noid | 0.358 [0.14, 0.51] (clip 0.358; med 0.47) | 0.445 [0.33, 0.54] (clip 0.445; med 0.49) | – | 0.128 [-0.07, 0.28] (clip 0.128; med 0.22) |
| GLM-4.7-Flash (named) | identity | 0.353 [0.14, 0.51] (clip 0.353; med 0.48) | 0.444 [0.33, 0.54] (clip 0.444; med 0.48) | 0.504 [0.39, 0.60] (clip 0.504; med 0.60) | 0.190 [0.06, 0.30] (clip 0.190; med 0.21) |
| GLM-4.7-Flash (named) | text | 0.337 [0.13, 0.49] (clip 0.337; med 0.44) | 0.442 [0.33, 0.54] (clip 0.442; med 0.47) | – | 0.175 [0.01, 0.30] (clip 0.175; med 0.21) |
| GLM-4.7-Flash (masked) | chem | 0.464 [0.28, 0.60] (clip 0.464; med 0.54) | 0.533 [0.43, 0.62] (clip 0.533; med 0.56) | 0.619 [0.51, 0.70] (clip 0.619; med 0.69) | 0.278 [0.11, 0.41] (clip 0.278; med 0.34) |
| GLM-4.7-Flash (masked) | chem_noid | 0.444 [0.27, 0.57] (clip 0.444; med 0.51) | 0.516 [0.42, 0.60] (clip 0.516; med 0.54) | – | 0.265 [0.11, 0.39] (clip 0.265; med 0.33) |
| GLM-4.7-Flash (masked) | identity | 0.459 [0.28, 0.59] (clip 0.459; med 0.53) | 0.526 [0.43, 0.61] (clip 0.526; med 0.57) | 0.591 [0.49, 0.67] (clip 0.591; med 0.66) | 0.318 [0.20, 0.41] (clip 0.318; med 0.33) |
| GLM-4.7-Flash (masked) | text | 0.463 [0.28, 0.59] (clip 0.463; med 0.54) | 0.527 [0.43, 0.61] (clip 0.527; med 0.55) | – | 0.315 [0.17, 0.43] (clip 0.315; med 0.35) |
| GLM-4.5-Flash (named) | chem | 0.386 [0.17, 0.55] (clip 0.386; med 0.52) | 0.478 [0.36, 0.58] (clip 0.478; med 0.54) | 0.553 [0.44, 0.65] (clip 0.553; med 0.66) | 0.151 [-0.04, 0.31] (clip 0.151; med 0.21) |
| GLM-4.5-Flash (named) | chem_noid | 0.361 [0.16, 0.51] (clip 0.361; med 0.48) | 0.455 [0.35, 0.55] (clip 0.455; med 0.51) | – | 0.116 [-0.08, 0.27] (clip 0.116; med 0.19) |
| GLM-4.5-Flash (named) | identity | 0.363 [0.15, 0.52] (clip 0.363; med 0.48) | 0.457 [0.35, 0.55] (clip 0.457; med 0.55) | 0.519 [0.41, 0.61] (clip 0.519; med 0.62) | 0.170 [0.04, 0.28] (clip 0.170; med 0.19) |
| GLM-4.5-Flash (named) | text | 0.354 [0.16, 0.50] (clip 0.354; med 0.46) | 0.447 [0.34, 0.54] (clip 0.447; med 0.53) | – | 0.160 [0.00, 0.29] (clip 0.160; med 0.17) |
| GLM-4.5-Flash (masked) | chem | 0.450 [0.24, 0.60] (clip 0.450; med 0.54) | 0.504 [0.39, 0.60] (clip 0.504; med 0.58) | 0.596 [0.49, 0.68] (clip 0.596; med 0.69) | 0.278 [0.09, 0.41] (clip 0.278; med 0.37) |
| GLM-4.5-Flash (masked) | chem_noid | 0.426 [0.23, 0.57] (clip 0.426; med 0.51) | 0.485 [0.38, 0.58] (clip 0.485; med 0.57) | – | 0.242 [0.06, 0.38] (clip 0.242; med 0.34) |
| GLM-4.5-Flash (masked) | identity | 0.434 [0.23, 0.58] (clip 0.434; med 0.53) | 0.496 [0.39, 0.59] (clip 0.496; med 0.54) | 0.576 [0.47, 0.66] (clip 0.576; med 0.65) | 0.274 [0.14, 0.38] (clip 0.274; med 0.22) |
| GLM-4.5-Flash (masked) | text | 0.430 [0.24, 0.57] (clip 0.430; med 0.51) | 0.500 [0.40, 0.59] (clip 0.500; med 0.54) | – | 0.265 [0.11, 0.39] (clip 0.265; med 0.25) |
| none (constant prior) | chem | 0.422 [0.19, 0.58] (clip 0.422; med 0.54) | 0.496 [0.38, 0.59] (clip 0.496; med 0.57) | 0.577 [0.46, 0.67] (clip 0.577; med 0.69) | 0.219 [0.02, 0.37] (clip 0.219; med 0.29) |
| none (constant prior) | chem_noid | 0.396 [0.18, 0.55] (clip 0.396; med 0.51) | 0.475 [0.36, 0.57] (clip 0.475; med 0.54) | – | 0.175 [-0.02, 0.32] (clip 0.175; med 0.26) |
| none (constant prior) | identity | 0.398 [0.18, 0.55] (clip 0.398; med 0.51) | 0.476 [0.36, 0.57] (clip 0.476; med 0.56) | 0.545 [0.43, 0.64] (clip 0.545; med 0.65) | 0.207 [0.07, 0.31] (clip 0.207; med 0.21) |
| none (constant prior) | text | 0.389 [0.18, 0.54] (clip 0.389; med 0.50) | 0.467 [0.35, 0.56] (clip 0.467; med 0.55) | – | 0.203 [0.04, 0.33] (clip 0.203; med 0.24) |

## 4. Decisions on held-out campaigns (primary features)

top-1 = relative utility of the single recommended combination; hit95 = top-1 within 95% of the campaign max; top-5 = best relative utility among the 5 highest-scored; top-5 hit95 = one of them within 95%. Delta = ledger - prior, paired by campaign. For the constant prior, 'prior' = random choice.


### near: held-out halogen (seen arenes)

| prior | method | top-1 [CI] | hit95 | top-5 | top-5 hit95 | Delta top-1 [CI] | Delta top-5 [CI] |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DeepSeek-V4.1-Flash (named) | prior | 0.510 [0.352, 0.675] | 0.067 | 0.660 | 0.117 |  |  |
| DeepSeek-V4.1-Flash (named) | ledger_k0.5 | 0.821 [0.718, 0.902] | 0.200 | 0.918 | 0.733 | 0.311 [0.154, 0.474] | 0.258 [0.111, 0.413] |
| DeepSeek-V4.1-Flash (named) | ledger_k1.0 | 0.821 [0.715, 0.905] | 0.333 | 0.918 | 0.733 | 0.312 [0.152, 0.478] | 0.258 [0.111, 0.413] |
| DeepSeek-V4.1-Flash (masked) | prior | 0.630 [0.454, 0.791] | 0.067 | 0.721 | 0.067 |  |  |
| DeepSeek-V4.1-Flash (masked) | ledger_k0.5 | 0.836 [0.732, 0.912] | 0.267 | 0.917 | 0.667 | 0.206 [0.073, 0.352] | 0.196 [0.081, 0.341] |
| DeepSeek-V4.1-Flash (masked) | ledger_k1.0 | 0.824 [0.719, 0.907] | 0.333 | 0.916 | 0.733 | 0.195 [0.054, 0.352] | 0.195 [0.080, 0.341] |
| DeepSeek-V4-Pro (named) | prior | 0.305 [0.191, 0.438] | 0.000 | 0.632 | 0.061 |  |  |
| DeepSeek-V4-Pro (named) | ledger_k0.5 | 0.783 [0.631, 0.912] | 0.333 | 0.916 | 0.667 | 0.477 [0.339, 0.624] | 0.284 [0.174, 0.417] |
| DeepSeek-V4-Pro (named) | ledger_k1.0 | 0.814 [0.710, 0.898] | 0.333 | 0.918 | 0.733 | 0.509 [0.354, 0.659] | 0.287 [0.172, 0.424] |
| DeepSeek-V4-Pro (masked) | prior | 0.469 [0.332, 0.604] | 0.000 | 0.579 | 0.000 |  |  |
| DeepSeek-V4-Pro (masked) | ledger_k0.5 | 0.758 [0.600, 0.894] | 0.267 | 0.909 | 0.533 | 0.289 [0.134, 0.453] | 0.330 [0.212, 0.469] |
| DeepSeek-V4-Pro (masked) | ledger_k1.0 | 0.805 [0.700, 0.894] | 0.267 | 0.903 | 0.667 | 0.337 [0.176, 0.501] | 0.324 [0.195, 0.474] |
| GLM-4.7-Flash (named) | prior | 0.543 [0.407, 0.676] | 0.000 | 0.738 | 0.067 |  |  |
| GLM-4.7-Flash (named) | ledger_k0.5 | 0.825 [0.720, 0.905] | 0.267 | 0.879 | 0.467 | 0.282 [0.139, 0.433] | 0.141 [0.030, 0.250] |
| GLM-4.7-Flash (named) | ledger_k1.0 | 0.804 [0.699, 0.889] | 0.267 | 0.901 | 0.667 | 0.261 [0.122, 0.409] | 0.163 [0.066, 0.260] |
| GLM-4.7-Flash (masked) | prior | 0.484 [0.364, 0.601] | 0.000 | 0.581 | 0.000 |  |  |
| GLM-4.7-Flash (masked) | ledger_k0.5 | 0.786 [0.685, 0.868] | 0.133 | 0.866 | 0.400 | 0.302 [0.117, 0.463] | 0.285 [0.122, 0.436] |
| GLM-4.7-Flash (masked) | ledger_k1.0 | 0.807 [0.707, 0.888] | 0.200 | 0.914 | 0.733 | 0.324 [0.142, 0.487] | 0.333 [0.201, 0.466] |
| GLM-4.5-Flash (named) | prior | 0.646 [0.516, 0.760] | 0.000 | 0.727 | 0.000 |  |  |
| GLM-4.5-Flash (named) | ledger_k0.5 | 0.828 [0.723, 0.908] | 0.200 | 0.898 | 0.467 | 0.182 [0.079, 0.323] | 0.172 [0.071, 0.310] |
| GLM-4.5-Flash (named) | ledger_k1.0 | 0.812 [0.706, 0.902] | 0.267 | 0.901 | 0.667 | 0.166 [0.062, 0.309] | 0.175 [0.073, 0.312] |
| GLM-4.5-Flash (masked) | prior | 0.431 [0.265, 0.614] | 0.133 | 0.689 | 0.322 |  |  |
| GLM-4.5-Flash (masked) | ledger_k0.5 | 0.807 [0.701, 0.898] | 0.200 | 0.892 | 0.667 | 0.376 [0.204, 0.561] | 0.202 [0.092, 0.327] |
| GLM-4.5-Flash (masked) | ledger_k1.0 | 0.816 [0.708, 0.904] | 0.200 | 0.916 | 0.733 | 0.385 [0.217, 0.564] | 0.227 [0.115, 0.346] |
| none (constant prior) | prior | 0.445 [0.357, 0.527] | 0.026 | 0.714 | 0.107 |  |  |
| none (constant prior) | ledger_k0.5 | 0.825 [0.718, 0.909] | 0.400 | 0.906 | 0.733 | 0.379 [0.280, 0.492] | 0.192 [0.100, 0.309] |
| none (constant prior) | ledger_k1.0 | 0.825 [0.718, 0.909] | 0.400 | 0.906 | 0.733 | 0.379 [0.280, 0.492] | 0.192 [0.100, 0.309] |

### far: held-out arenes

| prior | method | top-1 [CI] | hit95 | top-5 | top-5 hit95 | Delta top-1 [CI] | Delta top-5 [CI] |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DeepSeek-V4.1-Flash (named) | prior | 0.510 [0.352, 0.675] | 0.067 | 0.660 | 0.117 |  |  |
| DeepSeek-V4.1-Flash (named) | ledger_k0.5 | 0.718 [0.581, 0.831] | 0.167 | 0.897 | 0.517 | 0.209 [0.085, 0.337] | 0.236 [0.107, 0.377] |
| DeepSeek-V4.1-Flash (named) | ledger_k1.0 | 0.757 [0.649, 0.845] | 0.133 | 0.893 | 0.500 | 0.247 [0.124, 0.369] | 0.233 [0.108, 0.370] |
| DeepSeek-V4.1-Flash (masked) | prior | 0.630 [0.454, 0.791] | 0.067 | 0.721 | 0.067 |  |  |
| DeepSeek-V4.1-Flash (masked) | ledger_k0.5 | 0.747 [0.616, 0.850] | 0.133 | 0.882 | 0.467 | 0.118 [0.004, 0.238] | 0.161 [0.056, 0.280] |
| DeepSeek-V4.1-Flash (masked) | ledger_k1.0 | 0.746 [0.612, 0.847] | 0.067 | 0.899 | 0.517 | 0.116 [0.011, 0.229] | 0.178 [0.064, 0.317] |
| DeepSeek-V4-Pro (named) | prior | 0.305 [0.191, 0.438] | 0.000 | 0.632 | 0.061 |  |  |
| DeepSeek-V4-Pro (named) | ledger_k0.5 | 0.731 [0.597, 0.839] | 0.183 | 0.840 | 0.483 | 0.426 [0.297, 0.552] | 0.209 [0.117, 0.317] |
| DeepSeek-V4-Pro (named) | ledger_k1.0 | 0.751 [0.617, 0.854] | 0.100 | 0.905 | 0.583 | 0.446 [0.315, 0.571] | 0.274 [0.145, 0.417] |
| DeepSeek-V4-Pro (masked) | prior | 0.469 [0.332, 0.604] | 0.000 | 0.579 | 0.000 |  |  |
| DeepSeek-V4-Pro (masked) | ledger_k0.5 | 0.700 [0.556, 0.824] | 0.083 | 0.883 | 0.483 | 0.231 [0.123, 0.356] | 0.305 [0.185, 0.436] |
| DeepSeek-V4-Pro (masked) | ledger_k1.0 | 0.730 [0.599, 0.830] | 0.067 | 0.892 | 0.433 | 0.262 [0.131, 0.408] | 0.313 [0.177, 0.463] |
| GLM-4.7-Flash (named) | prior | 0.543 [0.407, 0.676] | 0.000 | 0.738 | 0.067 |  |  |
| GLM-4.7-Flash (named) | ledger_k0.5 | 0.802 [0.713, 0.870] | 0.150 | 0.899 | 0.400 | 0.259 [0.131, 0.395] | 0.161 [0.065, 0.263] |
| GLM-4.7-Flash (named) | ledger_k1.0 | 0.801 [0.714, 0.867] | 0.150 | 0.907 | 0.483 | 0.258 [0.130, 0.396] | 0.169 [0.072, 0.272] |
| GLM-4.7-Flash (masked) | prior | 0.484 [0.364, 0.601] | 0.000 | 0.581 | 0.000 |  |  |
| GLM-4.7-Flash (masked) | ledger_k0.5 | 0.763 [0.687, 0.828] | 0.117 | 0.868 | 0.367 | 0.280 [0.145, 0.401] | 0.287 [0.185, 0.406] |
| GLM-4.7-Flash (masked) | ledger_k1.0 | 0.778 [0.689, 0.851] | 0.150 | 0.897 | 0.517 | 0.294 [0.146, 0.420] | 0.316 [0.199, 0.445] |
| GLM-4.5-Flash (named) | prior | 0.646 [0.516, 0.760] | 0.000 | 0.727 | 0.000 |  |  |
| GLM-4.5-Flash (named) | ledger_k0.5 | 0.751 [0.617, 0.853] | 0.033 | 0.862 | 0.500 | 0.105 [0.053, 0.159] | 0.135 [0.060, 0.211] |
| GLM-4.5-Flash (named) | ledger_k1.0 | 0.807 [0.721, 0.873] | 0.167 | 0.924 | 0.617 | 0.161 [0.080, 0.261] | 0.198 [0.079, 0.339] |
| GLM-4.5-Flash (masked) | prior | 0.431 [0.265, 0.614] | 0.133 | 0.689 | 0.322 |  |  |
| GLM-4.5-Flash (masked) | ledger_k0.5 | 0.789 [0.696, 0.862] | 0.283 | 0.902 | 0.650 | 0.358 [0.198, 0.515] | 0.212 [0.089, 0.350] |
| GLM-4.5-Flash (masked) | ledger_k1.0 | 0.763 [0.655, 0.850] | 0.117 | 0.903 | 0.533 | 0.332 [0.153, 0.511] | 0.214 [0.070, 0.361] |
| none (constant prior) | prior | 0.445 [0.357, 0.527] | 0.026 | 0.714 | 0.107 |  |  |
| none (constant prior) | ledger_k0.5 | 0.760 [0.652, 0.846] | 0.100 | 0.897 | 0.533 | 0.315 [0.257, 0.382] | 0.183 [0.102, 0.293] |
| none (constant prior) | ledger_k1.0 | 0.760 [0.652, 0.846] | 0.100 | 0.897 | 0.533 | 0.315 [0.257, 0.382] | 0.183 [0.102, 0.293] |

### loco: one campaign held out (arene and halogen seen)

| prior | method | top-1 [CI] | hit95 | top-5 | top-5 hit95 | Delta top-1 [CI] | Delta top-5 [CI] |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DeepSeek-V4.1-Flash (named) | prior | 0.510 [0.352, 0.675] | 0.067 | 0.660 | 0.117 |  |  |
| DeepSeek-V4.1-Flash (named) | ledger_k0.5 | 0.829 [0.698, 0.937] | 0.400 | 0.934 | 0.733 | 0.319 [0.175, 0.459] | 0.274 [0.127, 0.425] |
| DeepSeek-V4.1-Flash (named) | ledger_k1.0 | 0.828 [0.697, 0.936] | 0.400 | 0.934 | 0.733 | 0.318 [0.175, 0.457] | 0.274 [0.127, 0.425] |
| DeepSeek-V4.1-Flash (masked) | prior | 0.630 [0.454, 0.791] | 0.067 | 0.721 | 0.067 |  |  |
| DeepSeek-V4.1-Flash (masked) | ledger_k0.5 | 0.843 [0.716, 0.937] | 0.267 | 0.942 | 0.800 | 0.213 [0.108, 0.328] | 0.220 [0.110, 0.355] |
| DeepSeek-V4.1-Flash (masked) | ledger_k1.0 | 0.868 [0.772, 0.940] | 0.400 | 0.958 | 0.800 | 0.239 [0.114, 0.380] | 0.236 [0.120, 0.372] |
| DeepSeek-V4-Pro (named) | prior | 0.305 [0.191, 0.438] | 0.000 | 0.632 | 0.061 |  |  |
| DeepSeek-V4-Pro (named) | ledger_k0.5 | 0.794 [0.664, 0.902] | 0.267 | 0.899 | 0.667 | 0.489 [0.365, 0.609] | 0.267 [0.167, 0.378] |
| DeepSeek-V4-Pro (named) | ledger_k1.0 | 0.825 [0.695, 0.932] | 0.400 | 0.950 | 0.733 | 0.519 [0.386, 0.646] | 0.318 [0.194, 0.454] |
| DeepSeek-V4-Pro (masked) | prior | 0.469 [0.332, 0.604] | 0.000 | 0.579 | 0.000 |  |  |
| DeepSeek-V4-Pro (masked) | ledger_k0.5 | 0.793 [0.664, 0.903] | 0.133 | 0.937 | 0.733 | 0.325 [0.202, 0.454] | 0.358 [0.241, 0.492] |
| DeepSeek-V4-Pro (masked) | ledger_k1.0 | 0.809 [0.683, 0.916] | 0.333 | 0.956 | 0.800 | 0.341 [0.217, 0.469] | 0.377 [0.246, 0.523] |
| GLM-4.7-Flash (named) | prior | 0.543 [0.407, 0.676] | 0.000 | 0.738 | 0.067 |  |  |
| GLM-4.7-Flash (named) | ledger_k0.5 | 0.785 [0.661, 0.890] | 0.133 | 0.928 | 0.600 | 0.242 [0.125, 0.370] | 0.190 [0.094, 0.292] |
| GLM-4.7-Flash (named) | ledger_k1.0 | 0.801 [0.673, 0.905] | 0.200 | 0.949 | 0.733 | 0.258 [0.154, 0.371] | 0.211 [0.114, 0.308] |
| GLM-4.7-Flash (masked) | prior | 0.484 [0.364, 0.601] | 0.000 | 0.581 | 0.000 |  |  |
| GLM-4.7-Flash (masked) | ledger_k0.5 | 0.809 [0.695, 0.907] | 0.200 | 0.928 | 0.533 | 0.326 [0.215, 0.423] | 0.347 [0.248, 0.458] |
| GLM-4.7-Flash (masked) | ledger_k1.0 | 0.825 [0.693, 0.932] | 0.333 | 0.942 | 0.800 | 0.341 [0.190, 0.467] | 0.361 [0.259, 0.475] |
| GLM-4.5-Flash (named) | prior | 0.646 [0.516, 0.760] | 0.000 | 0.727 | 0.000 |  |  |
| GLM-4.5-Flash (named) | ledger_k0.5 | 0.873 [0.786, 0.943] | 0.400 | 0.936 | 0.733 | 0.226 [0.135, 0.354] | 0.209 [0.108, 0.335] |
| GLM-4.5-Flash (named) | ledger_k1.0 | 0.813 [0.682, 0.921] | 0.400 | 0.951 | 0.733 | 0.167 [0.107, 0.231] | 0.224 [0.112, 0.357] |
| GLM-4.5-Flash (masked) | prior | 0.431 [0.265, 0.614] | 0.133 | 0.689 | 0.322 |  |  |
| GLM-4.5-Flash (masked) | ledger_k0.5 | 0.817 [0.686, 0.925] | 0.467 | 0.945 | 0.800 | 0.386 [0.222, 0.559] | 0.256 [0.138, 0.379] |
| GLM-4.5-Flash (masked) | ledger_k1.0 | 0.806 [0.680, 0.911] | 0.267 | 0.942 | 0.800 | 0.375 [0.212, 0.546] | 0.252 [0.133, 0.377] |
| none (constant prior) | prior | 0.445 [0.357, 0.527] | 0.026 | 0.714 | 0.107 |  |  |
| none (constant prior) | ledger_k0.5 | 0.873 [0.776, 0.943] | 0.467 | 0.951 | 0.733 | 0.428 [0.345, 0.518] | 0.237 [0.152, 0.340] |
| none (constant prior) | ledger_k1.0 | 0.873 [0.776, 0.943] | 0.467 | 0.951 | 0.733 | 0.428 [0.345, 0.518] | 0.237 [0.152, 0.340] |

## 5. Does the LLM prior add anything over the features-only ledger?

Paired difference in top-1 relative utility, ledger(LLM prior, kappa=1) - ledger(constant prior), per campaign.

| split | prior | Delta top-1 vs floor [CI] | Delta top-5 vs floor [CI] |
| --- | --- | --- | --- |
| near | DeepSeek-V4.1-Flash (named) | -0.003 [-0.022, 0.015] | 0.012 [0.000, 0.034] |
| near | DeepSeek-V4.1-Flash (masked) | -0.000 [-0.004, 0.003] | 0.010 [0.000, 0.030] |
| near | DeepSeek-V4-Pro (named) | -0.010 [-0.027, 0.000] | 0.012 [0.000, 0.034] |
| near | DeepSeek-V4-Pro (masked) | -0.019 [-0.059, 0.020] | -0.004 [-0.011, 0.000] |
| near | GLM-4.7-Flash (named) | -0.021 [-0.057, 0.017] | -0.005 [-0.016, 0.001] |
| near | GLM-4.7-Flash (masked) | -0.017 [-0.047, 0.004] | 0.007 [-0.008, 0.030] |
| near | GLM-4.5-Flash (named) | -0.013 [-0.054, 0.031] | -0.005 [-0.045, 0.030] |
| near | GLM-4.5-Flash (masked) | -0.009 [-0.054, 0.040] | 0.010 [0.000, 0.030] |
| far | DeepSeek-V4.1-Flash (named) | -0.003 [-0.017, 0.006] | -0.004 [-0.008, -0.000] |
| far | DeepSeek-V4.1-Flash (masked) | -0.014 [-0.049, 0.007] | 0.002 [-0.005, 0.010] |
| far | DeepSeek-V4-Pro (named) | -0.009 [-0.047, 0.017] | 0.008 [-0.005, 0.025] |
| far | DeepSeek-V4-Pro (masked) | -0.030 [-0.063, -0.010] | -0.006 [-0.017, 0.005] |
| far | GLM-4.7-Flash (named) | 0.041 [-0.022, 0.142] | 0.010 [-0.012, 0.038] |
| far | GLM-4.7-Flash (masked) | 0.018 [-0.009, 0.055] | -0.000 [-0.010, 0.009] |
| far | GLM-4.5-Flash (named) | 0.047 [0.002, 0.115] | 0.027 [-0.003, 0.067] |
| far | GLM-4.5-Flash (masked) | 0.002 [-0.007, 0.016] | 0.006 [-0.004, 0.017] |
| loco | DeepSeek-V4.1-Flash (named) | -0.045 [-0.153, 0.019] | -0.017 [-0.054, 0.006] |
| loco | DeepSeek-V4.1-Flash (masked) | -0.005 [-0.013, 0.000] | 0.007 [0.000, 0.019] |
| loco | DeepSeek-V4-Pro (named) | -0.048 [-0.156, 0.011] | -0.001 [-0.006, 0.002] |
| loco | DeepSeek-V4-Pro (masked) | -0.064 [-0.178, 0.007] | 0.005 [-0.001, 0.013] |
| loco | GLM-4.7-Flash (named) | -0.072 [-0.184, -0.003] | -0.002 [-0.006, 0.000] |
| loco | GLM-4.7-Flash (masked) | -0.048 [-0.162, 0.025] | -0.009 [-0.050, 0.020] |
| loco | GLM-4.5-Flash (named) | -0.060 [-0.173, 0.007] | -0.000 [-0.001, 0.000] |
| loco | GLM-4.5-Flash (masked) | -0.067 [-0.175, -0.005] | -0.009 [-0.051, 0.020] |

## 5b. Low-data regime: ledger written on only k random campaigns (10 draws per k), tested on the rest

Top-1 relative utility. 'ledger (LLM)' = p + ê with kappa = 1; 'ledger (no LLM)' = constant prior + ê; Delta = paired per-campaign difference LLM - no-LLM.

| k write campaigns | prior | prior alone | ledger (LLM) | ledger (no LLM) | Delta LLM - no LLM [CI] |
| --- | --- | --- | --- | --- | --- |
| 1 | DeepSeek-V4.1-Flash (named) | 0.510 | 0.739 | 0.751 | -0.012 [-0.032, 0.008] |
| 1 | DeepSeek-V4.1-Flash (masked) | 0.630 | 0.735 | 0.751 | -0.016 [-0.029, -0.003] |
| 1 | DeepSeek-V4-Pro (named) | 0.305 | 0.738 | 0.751 | -0.013 [-0.035, 0.005] |
| 1 | DeepSeek-V4-Pro (masked) | 0.469 | 0.717 | 0.751 | -0.034 [-0.066, -0.005] |
| 1 | GLM-4.7-Flash (named) | 0.543 | 0.740 | 0.751 | -0.011 [-0.051, 0.031] |
| 1 | GLM-4.7-Flash (masked) | 0.484 | 0.734 | 0.751 | -0.017 [-0.053, 0.025] |
| 1 | GLM-4.5-Flash (named) | 0.646 | 0.758 | 0.751 | 0.007 [-0.013, 0.032] |
| 1 | GLM-4.5-Flash (masked) | 0.431 | 0.759 | 0.751 | 0.008 [-0.048, 0.072] |
| 2 | DeepSeek-V4.1-Flash (named) | 0.510 | 0.748 | 0.761 | -0.013 [-0.029, 0.002] |
| 2 | DeepSeek-V4.1-Flash (masked) | 0.630 | 0.752 | 0.761 | -0.008 [-0.013, -0.003] |
| 2 | DeepSeek-V4-Pro (named) | 0.305 | 0.735 | 0.761 | -0.025 [-0.058, 0.000] |
| 2 | DeepSeek-V4-Pro (masked) | 0.469 | 0.737 | 0.761 | -0.024 [-0.047, -0.004] |
| 2 | GLM-4.7-Flash (named) | 0.543 | 0.753 | 0.761 | -0.007 [-0.031, 0.019] |
| 2 | GLM-4.7-Flash (masked) | 0.484 | 0.743 | 0.761 | -0.017 [-0.044, 0.009] |
| 2 | GLM-4.5-Flash (named) | 0.646 | 0.761 | 0.761 | 0.001 [-0.014, 0.019] |
| 2 | GLM-4.5-Flash (masked) | 0.431 | 0.745 | 0.761 | -0.016 [-0.033, 0.004] |
| 3 | DeepSeek-V4.1-Flash (named) | 0.510 | 0.769 | 0.781 | -0.012 [-0.049, 0.020] |
| 3 | DeepSeek-V4.1-Flash (masked) | 0.630 | 0.784 | 0.781 | 0.002 [-0.004, 0.009] |
| 3 | DeepSeek-V4-Pro (named) | 0.305 | 0.750 | 0.781 | -0.031 [-0.070, -0.001] |
| 3 | DeepSeek-V4-Pro (masked) | 0.469 | 0.754 | 0.781 | -0.027 [-0.056, -0.004] |
| 3 | GLM-4.7-Flash (named) | 0.543 | 0.785 | 0.781 | 0.003 [-0.035, 0.049] |
| 3 | GLM-4.7-Flash (masked) | 0.484 | 0.786 | 0.781 | 0.005 [-0.029, 0.050] |
| 3 | GLM-4.5-Flash (named) | 0.646 | 0.782 | 0.781 | 0.001 [-0.012, 0.014] |
| 3 | GLM-4.5-Flash (masked) | 0.431 | 0.776 | 0.781 | -0.005 [-0.029, 0.015] |
| 6 | DeepSeek-V4.1-Flash (named) | 0.510 | 0.776 | 0.779 | -0.002 [-0.021, 0.011] |
| 6 | DeepSeek-V4.1-Flash (masked) | 0.630 | 0.769 | 0.779 | -0.010 [-0.042, 0.016] |
| 6 | DeepSeek-V4-Pro (named) | 0.305 | 0.770 | 0.779 | -0.008 [-0.042, 0.015] |
| 6 | DeepSeek-V4-Pro (masked) | 0.469 | 0.762 | 0.779 | -0.016 [-0.037, 0.003] |
| 6 | GLM-4.7-Flash (named) | 0.543 | 0.813 | 0.779 | 0.035 [-0.010, 0.106] |
| 6 | GLM-4.7-Flash (masked) | 0.484 | 0.784 | 0.779 | 0.005 [-0.011, 0.023] |
| 6 | GLM-4.5-Flash (named) | 0.646 | 0.783 | 0.779 | 0.004 [-0.009, 0.017] |
| 6 | GLM-4.5-Flash (masked) | 0.431 | 0.770 | 0.779 | -0.009 [-0.025, 0.009] |

## 6. Budgeted search (20 sequential picks per held-out campaign)

steps = picks until the first combination within 95% of the campaign max (21 = not reached within 20); reached = fraction of campaigns where that happened; best@k = best relative utility after k picks. random: 20 seeds; adaptive methods refit a campaign-level ledger (ridge alpha = 10.0) on top of the score after every pick.


### near: held-out halogen (seen arenes)

| prior | method | steps to >=95% [CI] | reached | best@1 | best@5 | best@10 | best@20 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| – | random | 16.587 [15.480, 17.627] | 0.383 | 0.447 | 0.745 | 0.805 | 0.870 |
| DeepSeek-V4.1-Flash (named) | prior_static | 15.933 [12.300, 19.017] | 0.400 | 0.510 | 0.661 | 0.724 | 0.782 |
| DeepSeek-V4.1-Flash (named) | prior+campaign | 13.600 [10.267, 16.600] | 0.800 | 0.510 | 0.756 | 0.814 | 0.902 |
| DeepSeek-V4.1-Flash (named) | prior+write_static | 7.000 [3.000, 11.800] | 0.733 | 0.821 | 0.918 | 0.924 | 0.967 |
| DeepSeek-V4.1-Flash (named) | prior+write+campaign | 6.600 [2.867, 10.867] | 0.800 | 0.821 | 0.918 | 0.942 | 0.968 |
| DeepSeek-V4.1-Flash (masked) | prior_static | 19.067 [15.933, 21.000] | 0.133 | 0.630 | 0.722 | 0.752 | 0.789 |
| DeepSeek-V4.1-Flash (masked) | prior+campaign | 14.667 [11.267, 17.667] | 0.600 | 0.630 | 0.782 | 0.830 | 0.886 |
| DeepSeek-V4.1-Flash (masked) | prior+write_static | 6.667 [2.933, 10.867] | 0.800 | 0.824 | 0.916 | 0.923 | 0.970 |
| DeepSeek-V4.1-Flash (masked) | prior+write+campaign | 6.600 [3.000, 10.667] | 0.867 | 0.824 | 0.919 | 0.959 | 0.972 |
| DeepSeek-V4-Pro (named) | prior_static | 18.890 [15.867, 21.000] | 0.153 | 0.306 | 0.632 | 0.680 | 0.768 |
| DeepSeek-V4-Pro (named) | prior+campaign | 17.013 [13.986, 19.600] | 0.373 | 0.308 | 0.614 | 0.730 | 0.830 |
| DeepSeek-V4-Pro (named) | prior+write_static | 6.867 [2.867, 11.800] | 0.733 | 0.814 | 0.918 | 0.925 | 0.967 |
| DeepSeek-V4-Pro (named) | prior+write+campaign | 6.333 [2.667, 10.533] | 0.867 | 0.814 | 0.923 | 0.945 | 0.972 |
| DeepSeek-V4-Pro (masked) | prior_static | 20.977 [20.930, 21.000] | 0.017 | 0.467 | 0.576 | 0.623 | 0.683 |
| DeepSeek-V4-Pro (masked) | prior+campaign | 18.373 [16.040, 20.373] | 0.333 | 0.461 | 0.628 | 0.739 | 0.786 |
| DeepSeek-V4-Pro (masked) | prior+write_static | 7.200 [3.533, 11.400] | 0.867 | 0.805 | 0.903 | 0.922 | 0.971 |
| DeepSeek-V4-Pro (masked) | prior+write+campaign | 7.600 [3.933, 11.667] | 0.867 | 0.805 | 0.913 | 0.955 | 0.970 |
| GLM-4.7-Flash (named) | prior_static | 19.320 [16.440, 21.000] | 0.133 | 0.543 | 0.730 | 0.804 | 0.863 |
| GLM-4.7-Flash (named) | prior+campaign | 14.547 [11.386, 17.587] | 0.627 | 0.543 | 0.734 | 0.870 | 0.917 |
| GLM-4.7-Flash (named) | prior+write_static | 7.400 [3.533, 11.667] | 0.800 | 0.804 | 0.901 | 0.925 | 0.967 |
| GLM-4.7-Flash (named) | prior+write+campaign | 7.867 [4.000, 12.133] | 0.867 | 0.804 | 0.891 | 0.955 | 0.969 |
| GLM-4.7-Flash (masked) | prior_static | 21.000 [21.000, 21.000] | 0.000 | 0.484 | 0.578 | 0.635 | 0.786 |
| GLM-4.7-Flash (masked) | prior+campaign | 19.760 [18.493, 20.733] | 0.240 | 0.484 | 0.620 | 0.707 | 0.855 |
| GLM-4.7-Flash (masked) | prior+write_static | 7.133 [3.133, 11.868] | 0.733 | 0.807 | 0.914 | 0.923 | 0.964 |
| GLM-4.7-Flash (masked) | prior+write+campaign | 6.733 [3.067, 10.933] | 0.867 | 0.807 | 0.911 | 0.956 | 0.970 |
| GLM-4.5-Flash (named) | prior_static | 20.857 [20.607, 21.000] | 0.080 | 0.644 | 0.724 | 0.767 | 0.806 |
| GLM-4.5-Flash (named) | prior+campaign | 13.440 [10.627, 16.227] | 0.693 | 0.643 | 0.740 | 0.802 | 0.897 |
| GLM-4.5-Flash (named) | prior+write_static | 7.533 [3.600, 12.000] | 0.733 | 0.812 | 0.901 | 0.925 | 0.965 |
| GLM-4.5-Flash (named) | prior+write+campaign | 7.133 [3.600, 11.000] | 0.867 | 0.812 | 0.912 | 0.941 | 0.971 |
| GLM-4.5-Flash (masked) | prior_static | 12.537 [8.360, 16.400] | 0.590 | 0.435 | 0.692 | 0.797 | 0.873 |
| GLM-4.5-Flash (masked) | prior+campaign | 11.947 [8.000, 15.574] | 0.627 | 0.407 | 0.733 | 0.862 | 0.943 |
| GLM-4.5-Flash (masked) | prior+write_static | 6.600 [2.998, 10.800] | 0.867 | 0.816 | 0.916 | 0.926 | 0.971 |
| GLM-4.5-Flash (masked) | prior+write+campaign | 5.800 [2.533, 9.600] | 0.867 | 0.816 | 0.902 | 0.963 | 0.974 |
| – | random | 16.587 [15.480, 17.627] | 0.383 | 0.447 | 0.745 | 0.805 | 0.870 |
| none (constant prior) | campaign ledger only (cold start) | 14.840 [13.133, 16.547] | 0.520 | 0.565 | 0.738 | 0.828 | 0.931 |
| none (constant prior) | features-only write ledger (static) | 6.800 [2.733, 11.800] | 0.733 | 0.825 | 0.906 | 0.923 | 0.963 |
| none (constant prior) | features-only write + campaign ledger | 6.267 [2.600, 10.467] | 0.867 | 0.825 | 0.910 | 0.942 | 0.972 |

### far: held-out arenes

| prior | method | steps to >=95% [CI] | reached | best@1 | best@5 | best@10 | best@20 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| – | random | 16.587 [15.480, 17.627] | 0.383 | 0.447 | 0.745 | 0.805 | 0.870 |
| DeepSeek-V4.1-Flash (named) | prior_static | 15.933 [12.300, 19.017] | 0.400 | 0.510 | 0.661 | 0.724 | 0.782 |
| DeepSeek-V4.1-Flash (named) | prior+campaign | 13.600 [10.267, 16.600] | 0.800 | 0.510 | 0.756 | 0.814 | 0.902 |
| DeepSeek-V4.1-Flash (named) | prior+write_static | 8.083 [5.383, 11.017] | 0.917 | 0.757 | 0.893 | 0.932 | 0.982 |
| DeepSeek-V4.1-Flash (named) | prior+write+campaign | 7.517 [4.900, 10.350] | 0.900 | 0.757 | 0.893 | 0.947 | 0.979 |
| DeepSeek-V4.1-Flash (masked) | prior_static | 19.067 [15.933, 21.000] | 0.133 | 0.630 | 0.722 | 0.752 | 0.789 |
| DeepSeek-V4.1-Flash (masked) | prior+campaign | 14.667 [11.267, 17.667] | 0.600 | 0.630 | 0.782 | 0.830 | 0.886 |
| DeepSeek-V4.1-Flash (masked) | prior+write_static | 7.050 [4.700, 9.517] | 0.933 | 0.746 | 0.899 | 0.946 | 0.983 |
| DeepSeek-V4.1-Flash (masked) | prior+write+campaign | 7.283 [4.750, 10.067] | 0.900 | 0.746 | 0.906 | 0.954 | 0.980 |
| DeepSeek-V4-Pro (named) | prior_static | 18.890 [15.867, 21.000] | 0.153 | 0.306 | 0.632 | 0.680 | 0.768 |
| DeepSeek-V4-Pro (named) | prior+campaign | 17.013 [13.986, 19.600] | 0.373 | 0.308 | 0.614 | 0.730 | 0.830 |
| DeepSeek-V4-Pro (named) | prior+write_static | 6.900 [4.650, 9.383] | 0.950 | 0.751 | 0.905 | 0.954 | 0.982 |
| DeepSeek-V4-Pro (named) | prior+write+campaign | 7.517 [4.833, 10.600] | 0.867 | 0.751 | 0.892 | 0.943 | 0.973 |
| DeepSeek-V4-Pro (masked) | prior_static | 20.977 [20.930, 21.000] | 0.017 | 0.467 | 0.576 | 0.623 | 0.683 |
| DeepSeek-V4-Pro (masked) | prior+campaign | 18.373 [16.040, 20.373] | 0.333 | 0.461 | 0.628 | 0.739 | 0.786 |
| DeepSeek-V4-Pro (masked) | prior+write_static | 7.950 [5.850, 10.084] | 0.983 | 0.730 | 0.892 | 0.932 | 0.984 |
| DeepSeek-V4-Pro (masked) | prior+write+campaign | 7.750 [5.500, 10.150] | 0.883 | 0.730 | 0.909 | 0.952 | 0.981 |
| GLM-4.7-Flash (named) | prior_static | 19.320 [16.440, 21.000] | 0.133 | 0.543 | 0.730 | 0.804 | 0.863 |
| GLM-4.7-Flash (named) | prior+campaign | 14.547 [11.386, 17.587] | 0.627 | 0.543 | 0.734 | 0.870 | 0.917 |
| GLM-4.7-Flash (named) | prior+write_static | 7.283 [5.000, 9.850] | 0.917 | 0.801 | 0.907 | 0.945 | 0.978 |
| GLM-4.7-Flash (named) | prior+write+campaign | 8.333 [5.550, 11.483] | 0.833 | 0.801 | 0.906 | 0.943 | 0.964 |
| GLM-4.7-Flash (masked) | prior_static | 21.000 [21.000, 21.000] | 0.000 | 0.484 | 0.578 | 0.635 | 0.786 |
| GLM-4.7-Flash (masked) | prior+campaign | 19.760 [18.493, 20.733] | 0.240 | 0.484 | 0.620 | 0.707 | 0.855 |
| GLM-4.7-Flash (masked) | prior+write_static | 7.817 [5.150, 10.767] | 0.900 | 0.778 | 0.897 | 0.934 | 0.976 |
| GLM-4.7-Flash (masked) | prior+write+campaign | 7.867 [5.167, 10.934] | 0.867 | 0.778 | 0.901 | 0.944 | 0.972 |
| GLM-4.5-Flash (named) | prior_static | 20.857 [20.607, 21.000] | 0.080 | 0.644 | 0.724 | 0.767 | 0.806 |
| GLM-4.5-Flash (named) | prior+campaign | 13.440 [10.627, 16.227] | 0.693 | 0.643 | 0.740 | 0.802 | 0.897 |
| GLM-4.5-Flash (named) | prior+write_static | 6.717 [4.567, 9.150] | 0.950 | 0.807 | 0.924 | 0.957 | 0.985 |
| GLM-4.5-Flash (named) | prior+write+campaign | 6.567 [4.200, 9.300] | 0.900 | 0.807 | 0.929 | 0.966 | 0.978 |
| GLM-4.5-Flash (masked) | prior_static | 12.537 [8.360, 16.400] | 0.590 | 0.435 | 0.692 | 0.797 | 0.873 |
| GLM-4.5-Flash (masked) | prior+campaign | 11.947 [8.000, 15.574] | 0.627 | 0.407 | 0.733 | 0.862 | 0.943 |
| GLM-4.5-Flash (masked) | prior+write_static | 7.050 [4.633, 9.834] | 0.917 | 0.763 | 0.903 | 0.948 | 0.977 |
| GLM-4.5-Flash (masked) | prior+write+campaign | 6.933 [4.433, 9.967] | 0.883 | 0.763 | 0.911 | 0.958 | 0.980 |
| – | random | 16.587 [15.480, 17.627] | 0.383 | 0.447 | 0.745 | 0.805 | 0.870 |
| none (constant prior) | campaign ledger only (cold start) | 14.840 [13.133, 16.547] | 0.520 | 0.565 | 0.738 | 0.828 | 0.931 |
| none (constant prior) | features-only write ledger (static) | 6.900 [4.750, 9.283] | 0.950 | 0.760 | 0.897 | 0.950 | 0.984 |
| none (constant prior) | features-only write + campaign ledger | 7.033 [4.717, 9.600] | 0.900 | 0.760 | 0.899 | 0.960 | 0.979 |

## 7. K0 gate (pre-registered: rho_near >= 0.10 and the ledger beats the prior on held-out campaigns)

Operationalisation: rho_near = pooled raw R^2 on the near split with the primary features; 'beats' = paired Delta top-1 (kappa = 1, near split) > 0 with the 95% bootstrap CI excluding 0. Far split and the LOCO split are shown for context.

| prior | rho_near | rho_far | Delta top-1 near [CI] | Delta top-1 far [CI] | Delta top-1 loco [CI] | K0 |
| --- | --- | --- | --- | --- | --- | --- |
| DeepSeek-V4.1-Flash (named) | 0.389 | 0.457 | 0.312 [0.152, 0.478] | 0.247 [0.124, 0.369] | 0.318 [0.175, 0.457] | **PASS** |
| DeepSeek-V4.1-Flash (masked) | 0.401 | 0.463 | 0.195 [0.054, 0.352] | 0.116 [0.011, 0.229] | 0.239 [0.114, 0.380] | **PASS** |
| DeepSeek-V4-Pro (named) | 0.419 | 0.504 | 0.509 [0.354, 0.659] | 0.446 [0.315, 0.571] | 0.519 [0.386, 0.646] | **PASS** |
| DeepSeek-V4-Pro (masked) | 0.451 | 0.505 | 0.337 [0.176, 0.501] | 0.262 [0.131, 0.408] | 0.341 [0.217, 0.469] | **PASS** |
| GLM-4.7-Flash (named) | 0.385 | 0.468 | 0.261 [0.122, 0.409] | 0.258 [0.130, 0.396] | 0.258 [0.154, 0.371] | **PASS** |
| GLM-4.7-Flash (masked) | 0.464 | 0.533 | 0.324 [0.142, 0.487] | 0.294 [0.146, 0.420] | 0.341 [0.190, 0.467] | **PASS** |
| GLM-4.5-Flash (named) | 0.386 | 0.478 | 0.166 [0.062, 0.309] | 0.161 [0.080, 0.261] | 0.167 [0.107, 0.231] | **PASS** |
| GLM-4.5-Flash (masked) | 0.450 | 0.504 | 0.385 [0.217, 0.564] | 0.332 [0.153, 0.511] | 0.375 [0.212, 0.546] | **PASS** |

## 8. Largest learned residual effects (near split, DeepSeek-V4.1-Flash named prior, primary features)

Coefficients on the ledger's scaled design (sign: + = the prior under-rates this feature).

- halogen:Cl: `global=*::__prior__` -0.648; `ring=pyridyl::__prior__` -0.134; `halogen=I::__prior__` -0.093; `global=*::A=3-methylisoxazole` +0.071; `halogen=Br::__prior__` -0.069; `global=*::add_C3_fused` -0.068; `global=*::A=2,1-benzisoxazole` -0.068; `arene=3-pyridyl::__prior__` -0.066; `global=*::A=1,2-benzisoxazole` +0.063; `global=*::add_C5_fused` +0.063; `global=*::A=3-methyl-5-phenylisoxazole` -0.061; `arene=2-pyridyl::x_brett_c3h` -0.059
- halogen:Br: `global=*::A=2,1-benzisoxazole` -0.045; `global=*::add_C3_fused` -0.045; `global=*::A=1,2-benzisoxazole` +0.043; `global=*::add_C5_fused` +0.043; `global=*::LB=XPhos|MTBD` -0.035; `global=*::LB=t-BuXPhos|MTBD` +0.034; `global=*::add_C5_aryl` -0.031; `global=*::add_qC4_z` -0.030; `global=*::x_pkah_c3h` -0.028; `global=*::A=3-methylisoxazole` +0.026; `global=*::A=5-methylisoxazole` -0.025; `global=*::L=t-BuXPhos` +0.025
- halogen:I: `global=*::A=2,1-benzisoxazole` -0.054; `global=*::add_C3_fused` -0.054; `global=*::A=1,2-benzisoxazole` +0.049; `global=*::add_C5_fused` +0.049; `global=*::LB=XPhos|MTBD` -0.042; `global=*::LB=t-BuXPhos|MTBD` +0.038; `global=*::add_C5_aryl` -0.033; `global=*::L=t-BuXPhos` +0.031; `global=*::A=3-phenylisoxazole` +0.029; `global=*::add_C3_aryl` +0.029; `global=*::A=ethyl 5-methylisoxazole-3-carboxylate` +0.029; `global=*::add_qC4_z` -0.028

Selected ridge strengths (Ledger CV), near/far, primary features: DeepSeek-V4.1-Flash (named): near [0.3, 100.0, 100.0], far [0.3, 10.0, 30.0, 100.0]; DeepSeek-V4.1-Flash (masked): near [0.3, 100.0, 100.0], far [10.0, 30.0, 100.0]; DeepSeek-V4-Pro (named): near [0.3, 100.0, 100.0], far [0.3, 10.0, 30.0, 100.0]; DeepSeek-V4-Pro (masked): near [0.3, 100.0, 100.0], far [10.0, 30.0, 100.0]; GLM-4.7-Flash (named): near [0.3, 100.0, 100.0], far [0.3, 10.0, 30.0, 100.0]; GLM-4.7-Flash (masked): near [0.3, 100.0, 100.0], far [0.3, 1.0, 3.0, 30.0, 100.0]; GLM-4.5-Flash (named): near [0.3, 100.0, 100.0], far [10.0, 30.0, 100.0]; GLM-4.5-Flash (masked): near [0.3, 100.0, 100.0], far [0.3, 1.0, 30.0, 100.0]; none (constant prior): near [3.0, 100.0, 100.0], far [10.0, 30.0, 100.0]

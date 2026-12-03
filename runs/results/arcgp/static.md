# ARC-GP-static: the static benchmark as the zero-source limit of ARC-GP

RxnOptBench v0.2.6 precedent subsets. Development split = earliest 30 % of papers by publication date (63 papers; 247 / 96 questions); test = the remaining papers (147; 603 / 214 questions). All hyperparameters chosen on development questions only, per backbone and subset. Accuracy in %, single / all-varying; differences in points with paired paper-clustered bootstrap 95 % CIs (2,000 resamples). ARC-GP-static accuracies are expected accuracies over exact ties; DSD and the LLM arms use their published deterministic tie-breaks. Cached LLM outputs only.

**Protocol note (post hoc change).** The first run (v1) defined the design-centre score over the candidates only (DSD's centre). Its test numbers were seen. A diagnosis on the development split alone then showed that in 104 of 247 development single-varying questions every precedent row sits at one candidate level: DSD transfers that level (80 % correct) while the vague GP gives it the same posterior mean as every unmeasured level (the GLS intercept), so the choice falls to the LLM (53 %). v2 adds the centre of the whole compiled table (candidates and measured rows; Proposition A.2 applied to the table) as a second definition of c, chosen on the development split like every other hyperparameter. v1 is reproduced exactly as the restriction of the same grid to the candidate centre (rows 'v1' below). The v2 test numbers are therefore not a clean held-out test of the design choice, only of its hyperparameters.

## Test split (70 % of papers)

| Backbone | random | model-free rule | LLM prior | in prompt | DSD | ARC-GP-static, no LLM | ARC-GP-static (LLM prior) | ARC-GP-static (+ in-prompt output) |
|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | 36.5 / 16.6 | 61.1 / 37.7 | 45.3 / 40.2 | 59.4 / 36.9 | 64.5 / 41.6 | 59.7 / 41.1 | 62.6 / 43.1 | 63.3 / 42.0 |
| GLM-4.7 | 36.5 / 16.6 | 61.1 / 37.7 | 44.1 / 29.4 | 57.4 / 32.2 | 63.2 / 36.9 | 59.7 / 41.1 | 59.7 / 40.3 | 61.9 / 40.4 |
| GLM-4.5-Air | 36.5 / 16.6 | 61.1 / 37.7 | 44.3 / 31.3 | 43.8 / 23.8 | 63.2 / 36.9 | 59.7 / 41.1 | 61.3 / 37.9 | 61.3 / 38.7 |
| GPT-6-Luna | 36.5 / 16.6 | 61.1 / 37.7 | 49.6 / 36.9 | 52.2 / 30.4 | 64.0 / 38.8 | 59.7 / 41.1 | 63.0 / 39.7 | 62.6 / 39.7 |
| GPT-6.2-Sol | 36.5 / 16.6 | 61.6 / 37.5 | 53.6 / 34.9 | 62.4 / 35.4 | 65.8 / 40.7 | 60.4 / 41.0 | 63.1 / 39.2 | 65.8 / 39.7 |

Paired differences (test; points; single / all-varying):

| Backbone | prior − DSD | prior − model_free | refs − DSD | refs − model_free | nollm − DSD | nollm − model_free | prior − refs_prompt | DSD − model_free | prior v1 − DSD |
|---|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | -1.9 [-5.7, +1.9] / +1.5 [-2.7, +5.7] | +1.5 [-2.7, +5.3] / +5.4 [+1.3, +9.7] | -1.2 [-5.8, +2.6] / +0.4 [-3.2, +4.2] | +2.2 [-3.2, +6.4] / +4.2 [-0.5, +9.0] | -4.8 [-9.2, -0.6] / -0.4 [-5.8, +5.2] | -1.4 [-5.9, +2.3] / +3.4 [-0.3, +7.2] | +3.2 [-2.0, +8.8] / +6.2 [-0.4, +12.9] | +3.4 [+1.1, +6.0] / +3.9 [-0.8, +8.5] | -14.8 [-20.1, -9.6] / -1.8 [-5.9, +2.7] |
| GLM-4.7 | -3.4 [-7.5, +0.2] / +3.3 [-1.1, +8.4] | -1.4 [-5.9, +2.3] / +2.5 [-0.5, +5.8] | -1.3 [-5.5, +2.6] / +3.5 [-1.0, +8.5] | +0.8 [-4.1, +5.2] / +2.7 [-0.6, +6.4] | -3.4 [-7.5, +0.2] / +4.2 [-2.4, +11.1] | -1.4 [-5.9, +2.3] / +3.4 [-0.3, +7.2] | +2.4 [-2.4, +7.5] / +8.0 [+0.2, +16.9] | +2.1 [+0.1, +4.3] / -0.8 [-6.0, +4.7] | -17.5 [-23.7, -11.3] / +3.3 [-1.1, +8.4] |
| GLM-4.5-Air | -1.9 [-6.6, +2.8] / +0.9 [-4.0, +5.8] | +0.2 [-4.6, +4.4] / +0.1 [-4.8, +5.4] | -1.9 [-6.6, +2.8] / +1.8 [-4.0, +7.1] | +0.2 [-4.6, +4.4] / +1.0 [-3.2, +5.1] | -3.4 [-8.0, +0.8] / +4.2 [-2.1, +10.9] | -1.4 [-5.9, +2.3] / +3.4 [-0.3, +7.2] | +17.5 [+9.2, +26.2] / +14.0 [+5.5, +23.0] | +2.1 [+0.1, +4.3] / -0.8 [-6.0, +4.5] | -15.8 [-22.0, -9.9] / +0.9 [-4.0, +5.8] |
| GPT-6-Luna | -1.0 [-5.2, +3.0] / +0.9 [-3.4, +5.5] | +1.9 [-2.5, +6.0] / +2.0 [-2.9, +6.6] | -1.4 [-5.6, +2.4] / +0.9 [-3.4, +5.5] | +1.5 [-3.2, +5.8] / +2.0 [-2.9, +6.6] | -4.3 [-8.5, -0.2] / +2.4 [-4.6, +9.5] | -1.4 [-5.9, +2.3] / +3.4 [-0.3, +7.2] | +10.8 [+5.3, +16.8] / +9.3 [+1.2, +17.5] | +2.9 [+0.9, +5.1] / +1.1 [-5.2, +7.0] | -13.3 [-18.5, -7.7] / +0.0 [-4.5, +4.5] |
| GPT-6.2-Sol | -2.7 [-7.0, +1.1] / -1.4 [-4.7, +1.6] | +1.5 [-3.6, +5.6] / +1.8 [-3.3, +7.0] | +0.0 [-2.5, +2.8] / -1.0 [-4.7, +2.7] | +4.2 [+0.7, +7.9] / +2.3 [-2.8, +7.5] | -5.5 [-10.0, -1.4] / +0.3 [-5.8, +6.5] | -1.2 [-6.4, +2.7] / +3.5 [-0.4, +7.3] | +0.7 [-4.2, +6.0] / +3.8 [-2.6, +10.3] | +4.2 [+2.0, +6.8] / +3.2 [-1.6, +8.2] | -13.6 [-19.2, -8.3] / -1.4 [-4.7, +1.6] |

## Full set (includes the development questions)

| Backbone | random | model-free rule | LLM prior | in prompt | DSD | ARC-GP-static, no LLM | ARC-GP-static (LLM prior) | ARC-GP-static (+ in-prompt output) |
|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | 36.6 / 17.2 | 60.4 / 38.7 | 45.5 / 40.3 | 59.2 / 37.1 | 64.9 / 42.6 | 61.0 / 42.3 | 63.9 / 44.7 | 64.7 / 43.3 |
| GLM-4.7 | 36.6 / 17.2 | 60.4 / 38.7 | 43.4 / 32.3 | 57.3 / 31.6 | 62.9 / 39.7 | 61.0 / 42.3 | 61.0 / 43.3 | 63.0 / 43.5 |
| GLM-4.5-Air | 36.6 / 17.2 | 60.4 / 38.7 | 44.6 / 31.0 | 43.9 / 24.8 | 63.3 / 39.4 | 61.0 / 42.3 | 62.9 / 41.5 | 62.9 / 43.0 |
| GPT-6-Luna | 36.6 / 17.2 | 60.4 / 38.7 | 48.4 / 39.4 | 54.0 / 30.6 | 64.7 / 41.0 | 61.0 / 42.3 | 63.7 / 43.4 | 64.5 / 43.4 |
| GPT-6.2-Sol | 36.6 / 17.2 | 60.9 / 38.4 | 52.1 / 40.3 | 64.3 / 38.6 | 66.8 / 43.9 | 61.5 / 42.0 | 64.1 / 44.6 | 67.7 / 44.6 |

Paired differences (full; points; single / all-varying):

| Backbone | prior − DSD | prior − model_free | refs − DSD | refs − model_free | nollm − DSD | nollm − model_free | prior − refs_prompt | DSD − model_free | prior v1 − DSD |
|---|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | -1.0 [-4.3, +2.1] / +2.1 [-1.4, +5.8] | +3.5 [+0.1, +6.5] / +6.0 [+2.3, +9.9] | -0.2 [-3.8, +2.8] / +0.8 [-2.5, +3.9] | +4.3 [-0.1, +7.8] / +4.6 [+0.5, +8.8] | -4.0 [-7.5, -0.6] / -0.3 [-5.0, +4.6] | +0.5 [-3.1, +3.5] / +3.6 [+0.5, +6.8] | +4.7 [+0.3, +8.9] / +7.6 [+1.9, +13.2] | +4.5 [+2.4, +6.9] / +3.8 [-0.2, +8.0] | -15.2 [-20.0, -10.8] / -1.1 [-4.6, +2.6] |
| GLM-4.7 | -2.0 [-5.3, +1.2] / +3.6 [-0.0, +7.5] | +0.5 [-3.1, +3.5] / +4.5 [+1.3, +7.8] | +0.1 [-3.4, +3.2] / +3.9 [+0.3, +7.8] | +2.6 [-1.7, +6.0] / +4.8 [+1.5, +8.2] | -2.0 [-5.3, +1.2] / +2.6 [-2.7, +8.2] | +0.5 [-3.1, +3.5] / +3.6 [+0.5, +6.8] | +3.7 [-0.3, +7.8] / +11.7 [+4.8, +18.7] | +2.5 [+0.6, +4.7] / +0.9 [-3.7, +5.6] | -16.9 [-22.1, -12.0] / +3.6 [-0.0, +7.5] |
| GLM-4.5-Air | -0.4 [-4.6, +3.5] / +2.1 [-1.8, +6.1] | +2.4 [-1.5, +6.0] / +2.7 [-1.7, +7.1] | -0.4 [-4.6, +3.5] / +3.7 [-1.5, +8.6] | +2.4 [-1.5, +6.0] / +4.3 [+0.9, +7.7] | -2.3 [-6.0, +1.2] / +3.0 [-2.1, +8.2] | +0.5 [-3.1, +3.5] / +3.6 [+0.5, +6.8] | +19.0 [+12.2, +25.9] / +16.6 [+9.6, +23.7] | +2.9 [+1.0, +4.7] / +0.6 [-3.7, +4.9] | -15.3 [-20.7, -10.2] / +2.1 [-1.8, +6.1] |
| GPT-6-Luna | -1.0 [-4.3, +2.2] / +2.4 [-1.5, +6.1] | +3.3 [-0.4, +6.6] / +4.6 [+0.3, +9.0] | -0.2 [-3.5, +2.8] / +2.4 [-1.5, +6.1] | +4.1 [+0.1, +7.7] / +4.6 [+0.3, +9.0] | -3.7 [-7.2, -0.6] / +1.3 [-4.4, +7.4] | +0.5 [-3.1, +3.5] / +3.6 [+0.5, +6.8] | +9.7 [+5.2, +14.4] / +12.7 [+5.4, +19.5] | +4.3 [+2.5, +6.2] / +2.2 [-2.7, +7.3] | -14.7 [-19.3, -10.3] / +1.1 [-2.6, +4.5] |
| GPT-6.2-Sol | -2.7 [-6.2, +0.5] / +0.7 [-2.0, +3.5] | +3.2 [-1.0, +6.8] / +6.2 [+1.5, +11.4] | +1.0 [-1.1, +3.2] / +0.7 [-2.2, +3.5] | +6.9 [+3.8, +10.0] / +6.2 [+1.4, +11.0] | -5.3 [-8.9, -2.1] / -1.9 [-7.5, +3.6] | +0.6 [-3.5, +3.8] / +3.6 [+0.5, +7.0] | -0.2 [-4.4, +4.0] / +6.0 [+0.8, +10.9] | +5.9 [+3.8, +8.1] / +5.5 [+0.8, +10.3] | -14.6 [-19.0, -10.1] / +0.7 [-2.0, +3.5] |

## Ablations (test split; accuracy in %, single / all-varying)

| Backbone | v1 prior (candidate centre) | v1 +in-prompt | v1 no LLM | prior, posterior mean | +in-prompt, posterior mean | no LLM, posterior mean | prior, question scope | prior, table scope | prior, main effects only | DSD rule only, no margin | ARC-GP corner of that rule |
|---|---|---|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | 49.7 / 39.8 | 57.1 / 39.8 | 44.0 / 38.1 | 62.7 / 42.6 | 63.4 / 42.6 | 60.0 / 41.1 | 64.7 / 43.1 | 62.6 / 43.1 | 62.6 / 43.1 | 63.2 / 40.7 | 61.5 / 40.7 |
| GLM-4.7 | 45.7 / 40.3 | 55.0 / 40.4 | 44.0 / 38.1 | 60.0 / 39.8 | 61.8 / 40.4 | 60.0 / 41.1 | 62.3 / 40.3 | 59.7 / 40.3 | 59.7 / 40.3 | 62.5 / 40.2 | 60.4 / 40.2 |
| GLM-4.5-Air | 47.4 / 37.9 | 47.4 / 38.7 | 44.0 / 38.1 | 60.6 / 37.9 | 62.2 / 41.8 | 60.0 / 41.1 | 62.8 / 37.9 | 61.3 / 37.9 | 61.3 / 37.9 | 62.2 / 36.4 | 59.9 / 36.4 |
| GPT-6-Luna | 50.7 / 38.8 | 51.1 / 38.8 | 44.0 / 38.1 | 62.7 / 39.7 | 62.7 / 39.7 | 60.0 / 41.1 | 63.6 / 39.7 | 63.0 / 39.7 | 63.0 / 39.7 | 63.0 / 38.8 | 61.0 / 38.8 |
| GPT-6.2-Sol | 52.2 / 39.2 | 62.1 / 39.7 | 47.2 / 38.5 | 62.7 / 42.1 | 65.3 / 42.1 | 60.4 / 41.0 | 64.3 / 39.2 | 63.1 / 39.2 | 63.1 / 39.7 | 63.9 / 39.7 | 61.4 / 39.7 |

## Selected hyperparameters (development split)

| Backbone | subset | variant | scope | centre | s | sigma | gate | alpha | alpha_r | beta | dev acc | tied configs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | single_ref | prior|pbest | table | table | 20 | 3 | 0 | 1 | 0 | 100 | 66.7 | 1 |
| DeepSeek-V4.1-Flash | single_ref | refs|pbest | table | table | 20 | 3 | 0 | 1 | 3 | 100 | 69.0 | 1 |
| DeepSeek-V4.1-Flash | single_ref | nollm|pbest | table | table | 20 | 1 | 0 | 0 | 0 | 100 | 64.0 | 1 |
| DeepSeek-V4.1-Flash | single_ref | prior|mean | table | table | 5 | 1 | 0 | 1 | 0 | 100 | 66.7 | 6 |
| DeepSeek-V4.1-Flash | single_ref | prior|pbest|v1 | table | cand | 10 | 10 | 0.5 | 1 | 0 | 10 | 52.0 | 3 |
| DeepSeek-V4.1-Flash | all_ref | prior|pbest | question | table | 10 | 30 | 0 | 10 | 0 | 30 | 48.3 | 2 |
| DeepSeek-V4.1-Flash | all_ref | refs|pbest | question | table | 20 | 30 | 0 | 30 | 10 | 30 | 48.4 | 4 |
| DeepSeek-V4.1-Flash | all_ref | nollm|pbest | question | table | 5 | 10 | 0 | 0 | 0 | 100 | 44.9 | 2 |
| DeepSeek-V4.1-Flash | all_ref | prior|mean | question | table | 10 | 30 | 0 | 10 | 0 | 30 | 48.3 | 4 |
| DeepSeek-V4.1-Flash | all_ref | prior|pbest|v1 | question | cand | 5 | 30 | 0 | 1 | 0 | 30 | 47.2 | 4 |
| GLM-4.7 | single_ref | prior|pbest | table | table | 20 | 1 | 0 | 0 | 0 | 100 | 64.0 | 1 |
| GLM-4.7 | single_ref | refs|pbest | table | table | 20 | 3 | 0 | 1 | 3 | 100 | 66.8 | 1 |
| GLM-4.7 | single_ref | nollm|pbest | table | table | 20 | 1 | 0 | 0 | 0 | 100 | 64.0 | 1 |
| GLM-4.7 | single_ref | prior|mean | table | table | 20 | 1 | 0 | 0 | 0 | 100 | 64.4 | 3 |
| GLM-4.7 | single_ref | prior|pbest|v1 | table | cand | 5 | 10 | 1 | 1 | 0 | 0 | 49.8 | 3 |
| GLM-4.7 | all_ref | prior|pbest | question | cand | 10 | 30 | 0 | 30 | 0 | 100 | 51.0 | 2 |
| GLM-4.7 | all_ref | refs|pbest | question | cand | 10 | 30 | 0 | 30 | 1 | 100 | 51.6 | 4 |
| GLM-4.7 | all_ref | nollm|pbest | question | table | 5 | 10 | 0 | 0 | 0 | 100 | 44.9 | 2 |
| GLM-4.7 | all_ref | prior|mean | question | cand | 10 | 30 | 0 | 30 | 0 | 100 | 50.5 | 4 |
| GLM-4.7 | all_ref | prior|pbest|v1 | question | cand | 10 | 30 | 0 | 30 | 0 | 100 | 51.0 | 2 |
| GLM-4.5-Air | single_ref | prior|pbest | table | table | 10 | 1 | 0 | 3 | 0 | 100 | 67.2 | 2 |
| GLM-4.5-Air | single_ref | refs|pbest | table | table | 10 | 1 | 0 | 3 | 0 | 100 | 67.2 | 2 |
| GLM-4.5-Air | single_ref | nollm|pbest | table | table | 20 | 1 | 0 | 0 | 0 | 100 | 64.0 | 1 |
| GLM-4.5-Air | single_ref | prior|mean | table | table | 10 | 1 | 0 | 1 | 0 | 100 | 67.2 | 4 |
| GLM-4.5-Air | single_ref | prior|pbest|v1 | table | cand | 5 | 10 | 1 | 1 | 0 | 10 | 51.6 | 3 |
| GLM-4.5-Air | all_ref | prior|pbest | question | cand | 5 | 1 | 0 | 100 | 0 | 100 | 49.5 | 14 |
| GLM-4.5-Air | all_ref | refs|pbest | question | cand | 10 | 30 | 1 | 3 | 3 | 30 | 52.6 | 2 |
| GLM-4.5-Air | all_ref | nollm|pbest | question | table | 5 | 10 | 0 | 0 | 0 | 100 | 44.9 | 2 |
| GLM-4.5-Air | all_ref | prior|mean | question | cand | 5 | 1 | 0 | 100 | 0 | 100 | 49.5 | 16 |
| GLM-4.5-Air | all_ref | prior|pbest|v1 | question | cand | 5 | 1 | 0 | 100 | 0 | 100 | 49.5 | 14 |
| GPT-6-Luna | single_ref | prior|pbest | table | table | 20 | 3 | 0 | 3 | 0 | 100 | 66.8 | 1 |
| GPT-6-Luna | single_ref | refs|pbest | table | table | 5 | 1 | 0 | 1 | 3 | 100 | 69.2 | 4 |
| GPT-6-Luna | single_ref | nollm|pbest | table | table | 20 | 1 | 0 | 0 | 0 | 100 | 64.0 | 1 |
| GPT-6-Luna | single_ref | prior|mean | table | table | 5 | 1 | 0 | 3 | 0 | 100 | 66.0 | 11 |
| GPT-6-Luna | single_ref | prior|pbest|v1 | table | cand | 5 | 10 | 1 | 1 | 0 | 3 | 50.6 | 4 |
| GPT-6-Luna | all_ref | prior|pbest | question | table | 20 | 30 | 0 | 100 | 0 | 100 | 51.6 | 2 |
| GPT-6-Luna | all_ref | refs|pbest | question | table | 20 | 30 | 0 | 100 | 0 | 100 | 51.6 | 2 |
| GPT-6-Luna | all_ref | nollm|pbest | question | table | 5 | 10 | 0 | 0 | 0 | 100 | 44.9 | 2 |
| GPT-6-Luna | all_ref | prior|mean | question | table | 20 | 30 | 0 | 100 | 0 | 100 | 50.5 | 2 |
| GPT-6-Luna | all_ref | prior|pbest|v1 | question | cand | 5 | 3 | 0 | 100 | 0 | 100 | 50.5 | 8 |
| GPT-6.2-Sol | single_ref | prior|pbest | table | table | 5 | 1 | 0 | 3 | 0 | 100 | 66.5 | 4 |
| GPT-6.2-Sol | single_ref | refs|pbest | table | table | 10 | 10 | 1 | 0 | 10 | 10 | 72.8 | 1 |
| GPT-6.2-Sol | single_ref | nollm|pbest | table | table | 20 | 1 | 0 | 0 | 0 | 100 | 64.1 | 1 |
| GPT-6.2-Sol | single_ref | prior|mean | table | table | 10 | 1 | 0 | 1 | 0 | 100 | 66.9 | 4 |
| GPT-6.2-Sol | single_ref | prior|pbest|v1 | table | cand | 5 | 3 | 1 | 3 | 0 | 1 | 53.1 | 5 |
| GPT-6.2-Sol | all_ref | prior|pbest | question | cand | 5 | 30 | 1 | 100 | 0 | 30 | 56.6 | 4 |
| GPT-6.2-Sol | all_ref | refs|pbest | question | cand | 10 | 30 | 0 | 100 | 1 | 30 | 57.4 | 2 |
| GPT-6.2-Sol | all_ref | nollm|pbest | question | table | 5 | 10 | 0 | 0 | 0 | 100 | 44.5 | 2 |
| GPT-6.2-Sol | all_ref | prior|mean | question | cand | 10 | 1 | 0 | 100 | 0 | 100 | 56.6 | 14 |
| GPT-6.2-Sol | all_ref | prior|pbest|v1 | question | cand | 5 | 30 | 1 | 100 | 0 | 30 | 56.6 | 4 |

## Corner equivalences on the real questions (identical choices / questions)

level = vague main-effect GP, posterior mean, table-centre then LLM tie-break vs DSD's level rule (rule only, no margin), by stratum: 'exact' = where the corner must agree; the other strata are the documented exceptions (best row off-candidate while another candidate level was measured; best value tied across levels; rows of the best level disagree while other levels were measured: GP level mean vs DSD best row); centre = beta dominant vs the design centre (prior tie-break); llm / refs = alpha / alpha_r dominant vs the argmax of the prior / of the with-precedents output; dsd_all = indicator-centre corner with beta / alpha = 0.2 vs DSD on all-varying questions.

| Backbone | centre | dsd_all | level|best_row_off_candidate | level|exact | level|replicated_best_level | level|tied_best_rows | llm | refs |
|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | 310/310 | 310/310 | 33/66 | 608/608 | 125/159 | 11/17 | 850/850 | 850/850 |
| GLM-4.7 | 310/310 | 310/310 | 35/66 | 608/608 | 125/159 | 9/17 | 850/850 | 850/850 |
| GLM-4.5-Air | 310/310 | 310/310 | 42/66 | 608/608 | 125/159 | 10/17 | 850/850 | 850/850 |
| GPT-6-Luna | 310/310 | 310/310 | 31/66 | 608/608 | 125/159 | 11/17 | 850/850 | 850/850 |
| GPT-6.2-Sol | 303/303 | 303/303 | 28/63 | 595/595 | 123/156 | 12/17 | 831/831 | 831/831 |

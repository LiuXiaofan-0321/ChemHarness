# ARC-GP-static: the static benchmark as the zero-source limit of ARC-GP

RxnOptBench v0.2.6 precedent subsets. Development split = earliest 30 % of papers by publication date (63 papers; 247 / 96 questions); test = the remaining papers (147; 603 / 214 questions). All hyperparameters chosen on development questions only, per backbone and subset. Accuracy in %, single / all-varying; differences in points with paired paper-clustered bootstrap 95 % CIs (2,000 resamples). ARC-GP-static accuracies are expected accuracies over exact ties; DSD and the LLM arms use their published deterministic tie-breaks. Cached LLM outputs only.

## Test split (70 % of papers)

| Backbone | random | model-free rule | LLM prior | in prompt | DSD | ARC-GP-static, no LLM | ARC-GP-static (LLM prior) | ARC-GP-static (+ in-prompt output) |
|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | 36.5 / 16.6 | 61.1 / 37.7 | 45.3 / 40.2 | 59.4 / 36.9 | 64.5 / 41.6 | 44.0 / 38.1 | 49.7 / 39.8 | 57.1 / 39.8 |
| GLM-4.7 | 36.5 / 16.6 | 61.1 / 37.7 | 44.1 / 29.4 | 57.4 / 32.2 | 63.2 / 36.9 | 44.0 / 38.1 | 45.7 / 40.3 | 55.0 / 40.4 |
| GLM-4.5-Air | 36.5 / 16.6 | 61.1 / 37.7 | 44.3 / 31.3 | 43.8 / 23.8 | 63.2 / 36.9 | 44.0 / 38.1 | 47.4 / 37.9 | 47.4 / 38.7 |
| GPT-6-Luna | 36.5 / 16.6 | 61.1 / 37.7 | 49.6 / 36.9 | 52.2 / 30.4 | 64.0 / 38.8 | 44.0 / 38.1 | 50.7 / 38.8 | 51.1 / 38.8 |
| GPT-6.2-Sol | 36.5 / 16.6 | 61.6 / 37.5 | 53.6 / 34.9 | 62.4 / 35.4 | 65.8 / 40.7 | 47.2 / 38.5 | 52.2 / 39.2 | 62.1 / 39.7 |

Paired differences (test; points; single / all-varying):

| Backbone | prior − DSD | prior − model_free | refs − DSD | refs − model_free | nollm − DSD | nollm − model_free | prior − refs_prompt | DSD − model_free |
|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | -14.8 [-20.1, -9.6] / -1.8 [-5.9, +2.7] | -11.4 [-16.9, -5.7] / +2.1 [-0.8, +5.1] | -7.4 [-11.0, -4.1] / -1.8 [-5.9, +2.7] | -4.0 [-8.2, +0.3] / +2.1 [-0.8, +5.1] | -20.5 [-25.7, -15.7] / -3.5 [-8.3, +1.4] | -17.1 [-22.2, -12.3] / +0.4 [-0.9, +1.7] | -9.6 [-14.8, -3.9] / +2.9 [-4.0, +10.3] | +3.4 [+1.1, +6.0] / +3.9 [-0.8, +8.5] |
| GLM-4.7 | -17.5 [-23.7, -11.3] / +3.3 [-1.1, +8.4] | -15.4 [-21.4, -9.1] / +2.5 [-0.5, +5.8] | -8.2 [-12.0, -4.6] / +3.5 [-1.0, +8.5] | -6.1 [-9.9, -2.1] / +2.7 [-0.6, +6.4] | -19.2 [-24.9, -14.2] / +1.2 [-4.5, +6.9] | -17.1 [-22.2, -12.3] / +0.4 [-0.9, +1.7] | -11.7 [-17.4, -6.4] / +8.0 [+0.2, +16.9] | +2.1 [+0.1, +4.3] / -0.8 [-6.0, +4.7] |
| GLM-4.5-Air | -15.8 [-22.0, -9.9] / +0.9 [-4.0, +5.8] | -13.7 [-19.8, -7.8] / +0.1 [-4.8, +5.4] | -15.8 [-22.0, -9.9] / +1.8 [-4.0, +7.1] | -13.7 [-19.8, -7.8] / +1.0 [-3.2, +5.1] | -19.2 [-24.2, -14.4] / +1.2 [-4.3, +6.6] | -17.1 [-22.2, -12.3] / +0.4 [-0.9, +1.7] | +3.6 [-2.3, +9.9] / +14.0 [+5.5, +23.0] | +2.1 [+0.1, +4.3] / -0.8 [-6.0, +4.5] |
| GPT-6-Luna | -13.3 [-18.5, -7.7] / +0.0 [-4.5, +4.5] | -10.4 [-16.1, -4.2] / +1.1 [-3.6, +5.7] | -12.9 [-17.5, -8.3] / +0.0 [-4.5, +4.5] | -10.0 [-15.2, -4.7] / +1.1 [-3.6, +5.7] | -20.1 [-25.3, -15.0] / -0.7 [-6.6, +5.7] | -17.1 [-22.2, -12.3] / +0.4 [-0.9, +1.7] | -1.5 [-5.9, +2.9] / +8.4 [+0.4, +16.8] | +2.9 [+0.9, +5.1] / +1.1 [-5.2, +7.0] |
| GPT-6.2-Sol | -13.6 [-19.2, -8.3] / -1.4 [-4.7, +1.6] | -9.4 [-15.1, -3.7] / +1.8 [-3.3, +7.0] | -3.7 [-7.5, +0.1] / -1.0 [-4.7, +2.7] | +0.5 [-4.0, +5.1] / +2.3 [-2.8, +7.5] | -18.6 [-24.4, -13.3] / -2.1 [-7.6, +3.5] | -14.4 [-19.9, -9.6] / +1.1 [-0.3, +2.5] | -10.2 [-14.8, -6.1] / +3.8 [-2.6, +10.3] | +4.2 [+2.0, +6.8] / +3.2 [-1.6, +8.2] |

## Full set (includes the development questions)

| Backbone | random | model-free rule | LLM prior | in prompt | DSD | ARC-GP-static, no LLM | ARC-GP-static (LLM prior) | ARC-GP-static (+ in-prompt output) |
|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | 36.6 / 17.2 | 60.4 / 38.7 | 45.5 / 40.3 | 59.2 / 37.1 | 64.9 / 42.6 | 44.3 / 39.9 | 49.7 / 41.5 | 57.7 / 41.5 |
| GLM-4.7 | 36.6 / 17.2 | 60.4 / 38.7 | 43.4 / 32.3 | 57.3 / 31.6 | 62.9 / 39.7 | 44.3 / 39.9 | 46.0 / 43.3 | 56.1 / 43.5 |
| GLM-4.5-Air | 36.6 / 17.2 | 60.4 / 38.7 | 44.6 / 31.0 | 43.9 / 24.8 | 63.3 / 39.4 | 44.3 / 39.9 | 48.0 / 41.5 | 48.0 / 43.0 |
| GPT-6-Luna | 36.6 / 17.2 | 60.4 / 38.7 | 48.4 / 39.4 | 54.0 / 30.6 | 64.7 / 41.0 | 44.3 / 39.9 | 50.0 / 42.1 | 53.2 / 42.1 |
| GPT-6.2-Sol | 36.6 / 17.2 | 60.9 / 38.4 | 52.1 / 40.3 | 64.3 / 38.6 | 66.8 / 43.9 | 47.3 / 40.1 | 52.2 / 44.6 | 64.0 / 44.6 |

Paired differences (full; points; single / all-varying):

| Backbone | prior − DSD | prior − model_free | refs − DSD | refs − model_free | nollm − DSD | nollm − model_free | prior − refs_prompt | DSD − model_free |
|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | -15.2 [-20.0, -10.8] / -1.1 [-4.6, +2.6] | -10.7 [-15.6, -6.2] / +2.7 [-0.0, +5.6] | -7.2 [-10.0, -4.4] / -1.1 [-4.6, +2.6] | -2.7 [-6.4, +1.1] / +2.7 [-0.0, +5.6] | -20.7 [-25.5, -16.1] / -2.7 [-7.1, +1.5] | -16.2 [-20.7, -11.7] / +1.1 [-0.1, +2.4] | -9.4 [-14.2, -5.0] / +4.4 [-1.4, +9.7] | +4.5 [+2.4, +6.9] / +3.8 [-0.2, +8.0] |
| GLM-4.7 | -16.9 [-22.1, -12.0] / +3.6 [-0.0, +7.5] | -14.4 [-19.5, -9.6] / +4.5 [+1.3, +7.8] | -6.8 [-10.2, -3.6] / +3.9 [+0.3, +7.8] | -4.3 [-7.9, -0.8] / +4.8 [+1.5, +8.2] | -18.7 [-23.6, -13.9] / +0.2 [-4.5, +5.1] | -16.2 [-20.7, -11.7] / +1.1 [-0.1, +2.4] | -11.3 [-16.0, -6.8] / +11.7 [+4.8, +18.7] | +2.5 [+0.6, +4.7] / +0.9 [-3.7, +5.6] |
| GLM-4.5-Air | -15.3 [-20.7, -10.2] / +2.1 [-1.8, +6.1] | -12.4 [-17.6, -7.6] / +2.7 [-1.7, +7.1] | -15.3 [-20.7, -10.2] / +3.7 [-1.5, +8.6] | -12.4 [-17.6, -7.6] / +4.3 [+0.9, +7.7] | -19.0 [-23.6, -14.4] / +0.5 [-4.0, +5.0] | -16.2 [-20.7, -11.7] / +1.1 [-0.1, +2.4] | +4.1 [-0.7, +8.9] / +16.6 [+9.6, +23.7] | +2.9 [+1.0, +4.7] / +0.6 [-3.7, +4.9] |
| GPT-6-Luna | -14.7 [-19.3, -10.3] / +1.1 [-2.6, +4.5] | -10.5 [-15.4, -5.8] / +3.4 [-1.0, +7.5] | -11.5 [-15.5, -7.7] / +1.1 [-2.6, +4.5] | -7.2 [-11.9, -2.6] / +3.4 [-1.0, +7.5] | -20.4 [-24.8, -16.0] / -1.1 [-6.4, +4.2] | -16.2 [-20.7, -11.7] / +1.1 [-0.1, +2.4] | -4.0 [-7.8, -0.5] / +11.5 [+3.8, +18.3] | +4.3 [+2.5, +6.2] / +2.2 [-2.7, +7.3] |
| GPT-6.2-Sol | -14.6 [-19.0, -10.1] / +0.7 [-2.0, +3.5] | -8.7 [-13.3, -3.9] / +6.2 [+1.5, +11.4] | -2.8 [-5.8, +0.2] / +0.7 [-2.2, +3.5] | +3.1 [-0.7, +7.0] / +6.2 [+1.4, +11.0] | -19.5 [-24.1, -14.6] / -3.8 [-8.9, +1.1] | -13.6 [-18.0, -9.0] / +1.7 [+0.4, +3.0] | -12.1 [-15.8, -8.3] / +6.0 [+0.8, +10.9] | +5.9 [+3.8, +8.1] / +5.5 [+0.8, +10.3] |

## Ablations (test split; accuracy in %, single / all-varying)

| Backbone | prior, posterior mean | +in-prompt, posterior mean | no LLM, posterior mean | prior, question scope | prior, table scope | prior, main effects only | DSD rule only, no margin | ARC-GP corner of that rule |
|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | 48.8 / 40.3 | 55.5 / 40.3 | 47.1 / 38.5 | 48.8 / 39.8 | 49.7 / 39.8 | 48.5 / 39.8 | 63.2 / 40.7 | 49.6 / 40.7 |
| GLM-4.7 | 48.2 / 39.8 | 57.3 / 40.4 | 47.1 / 38.5 | 45.9 / 40.3 | 45.7 / 40.3 | 44.3 / 40.3 | 62.5 / 40.2 | 46.8 / 40.2 |
| GLM-4.5-Air | 45.4 / 37.9 | 45.4 / 37.6 | 47.1 / 38.5 | 45.0 / 37.9 | 47.4 / 37.9 | 45.7 / 37.9 | 62.2 / 36.4 | 45.9 / 36.4 |
| GPT-6-Luna | 50.9 / 38.8 | 51.5 / 38.8 | 47.1 / 38.5 | 45.9 / 38.8 | 50.7 / 38.8 | 44.3 / 38.8 | 63.0 / 38.8 | 49.8 / 38.8 |
| GPT-6.2-Sol | 53.2 / 42.1 | 62.8 / 42.1 | 47.5 / 38.2 | 52.5 / 39.2 | 52.2 / 39.2 | 53.3 / 39.7 | 63.9 / 39.7 | 52.7 / 39.7 |

## Selected hyperparameters (development split)

| Backbone | subset | variant | scope | s | sigma | gate | alpha | alpha_r | beta | dev acc | tied configs |
|---|---|---|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | single_ref | prior|pbest | table | 10 | 10 | 0.5 | 1 | 0 | 10 | 52.0 | 3 |
| DeepSeek-V4.1-Flash | single_ref | refs|pbest | table | 10 | 3 | 1 | 3 | 10 | 0 | 59.9 | 14 |
| DeepSeek-V4.1-Flash | single_ref | nollm|pbest | table | 40 | 3 | 0.5 | 0 | 0 | 1 | 48.5 | 4 |
| DeepSeek-V4.1-Flash | single_ref | prior|mean | table | 20 | 30 | 1 | 1 | 0 | 3 | 51.3 | 4 |
| DeepSeek-V4.1-Flash | all_ref | prior|pbest | question | 5 | 30 | 0 | 1 | 0 | 30 | 47.2 | 4 |
| DeepSeek-V4.1-Flash | all_ref | refs|pbest | question | 5 | 30 | 0 | 1 | 0 | 30 | 47.2 | 4 |
| DeepSeek-V4.1-Flash | all_ref | nollm|pbest | question | 5 | 30 | 1 | 0 | 0 | 30 | 43.9 | 2 |
| DeepSeek-V4.1-Flash | all_ref | prior|mean | question | 5 | 30 | 0.5 | 3 | 0 | 10 | 46.2 | 2 |
| GLM-4.7 | single_ref | prior|pbest | table | 5 | 10 | 1 | 1 | 0 | 0 | 49.8 | 3 |
| GLM-4.7 | single_ref | refs|pbest | question | 10 | 1 | 0 | 3 | 10 | 100 | 59.8 | 9 |
| GLM-4.7 | single_ref | nollm|pbest | table | 40 | 3 | 0.5 | 0 | 0 | 1 | 48.5 | 4 |
| GLM-4.7 | single_ref | prior|mean | table | 5 | 3 | 0.5 | 1 | 0 | 0 | 48.4 | 8 |
| GLM-4.7 | all_ref | prior|pbest | question | 10 | 30 | 0 | 30 | 0 | 100 | 51.0 | 2 |
| GLM-4.7 | all_ref | refs|pbest | question | 10 | 30 | 0 | 30 | 1 | 100 | 51.6 | 4 |
| GLM-4.7 | all_ref | nollm|pbest | question | 5 | 30 | 1 | 0 | 0 | 30 | 43.9 | 2 |
| GLM-4.7 | all_ref | prior|mean | question | 10 | 30 | 0 | 30 | 0 | 100 | 50.5 | 4 |
| GLM-4.5-Air | single_ref | prior|pbest | table | 5 | 10 | 1 | 1 | 0 | 10 | 51.6 | 3 |
| GLM-4.5-Air | single_ref | refs|pbest | table | 5 | 10 | 1 | 1 | 0 | 10 | 51.6 | 3 |
| GLM-4.5-Air | single_ref | nollm|pbest | table | 40 | 3 | 0.5 | 0 | 0 | 1 | 48.5 | 4 |
| GLM-4.5-Air | single_ref | prior|mean | table | 10 | 30 | 0.5 | 1 | 0 | 3 | 50.4 | 4 |
| GLM-4.5-Air | all_ref | prior|pbest | question | 5 | 1 | 0 | 100 | 0 | 100 | 49.5 | 14 |
| GLM-4.5-Air | all_ref | refs|pbest | question | 10 | 30 | 1 | 3 | 3 | 30 | 52.6 | 2 |
| GLM-4.5-Air | all_ref | nollm|pbest | question | 5 | 30 | 1 | 0 | 0 | 30 | 43.9 | 2 |
| GLM-4.5-Air | all_ref | prior|mean | question | 5 | 1 | 0 | 100 | 0 | 100 | 49.5 | 16 |
| GPT-6-Luna | single_ref | prior|pbest | table | 5 | 10 | 1 | 1 | 0 | 3 | 50.6 | 4 |
| GPT-6-Luna | single_ref | refs|pbest | table | 5 | 10 | 1 | 1 | 3 | 1 | 59.3 | 6 |
| GPT-6-Luna | single_ref | nollm|pbest | table | 40 | 3 | 0.5 | 0 | 0 | 1 | 48.5 | 4 |
| GPT-6-Luna | single_ref | prior|mean | table | 20 | 30 | 0.5 | 1 | 0 | 0 | 48.8 | 6 |
| GPT-6-Luna | all_ref | prior|pbest | question | 5 | 3 | 0 | 100 | 0 | 100 | 50.5 | 8 |
| GPT-6-Luna | all_ref | refs|pbest | question | 5 | 3 | 0 | 100 | 1 | 100 | 50.5 | 24 |
| GPT-6-Luna | all_ref | nollm|pbest | question | 5 | 30 | 1 | 0 | 0 | 30 | 43.9 | 2 |
| GPT-6-Luna | all_ref | prior|mean | question | 5 | 3 | 0 | 100 | 0 | 100 | 50.0 | 8 |
| GPT-6.2-Sol | single_ref | prior|pbest | table | 5 | 3 | 1 | 3 | 0 | 1 | 53.1 | 5 |
| GPT-6.2-Sol | single_ref | refs|pbest | table | 20 | 3 | 1 | 10 | 30 | 30 | 68.5 | 6 |
| GPT-6.2-Sol | single_ref | nollm|pbest | table | 5 | 1 | 0.5 | 0 | 0 | 0 | 50.1 | 2 |
| GPT-6.2-Sol | single_ref | prior|mean | table | 20 | 30 | 0.5 | 1 | 0 | 0 | 53.6 | 6 |
| GPT-6.2-Sol | all_ref | prior|pbest | question | 5 | 30 | 1 | 100 | 0 | 30 | 56.6 | 4 |
| GPT-6.2-Sol | all_ref | refs|pbest | question | 10 | 30 | 0 | 100 | 1 | 30 | 57.4 | 2 |
| GPT-6.2-Sol | all_ref | nollm|pbest | question | 5 | 30 | 1 | 0 | 0 | 30 | 43.4 | 2 |
| GPT-6.2-Sol | all_ref | prior|mean | question | 10 | 1 | 0 | 100 | 0 | 100 | 56.6 | 14 |

## Corner equivalences on the real questions (identical choices / questions)

level = vague main-effect GP, posterior mean, LLM tie-break vs DSD's level rule (rule only, no margin), by DSD case; centre = beta dominant vs the design centre (prior tie-break); llm / refs = alpha / alpha_r dominant vs the argmax of the prior / of the with-precedents output; dsd_all = indicator-centre corner with beta / alpha = 0.2 vs DSD on all-varying questions.

| Backbone | centre | dsd_all | level|best_row_off_candidate | level|exact | level|replicated_level | level|tied_best_rows | llm | refs |
|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | 310/310 | 310/310 | 35/66 | 215/215 | 319/524 | 31/45 | 850/850 | 850/850 |
| GLM-4.7 | 310/310 | 310/310 | 38/66 | 215/215 | 297/524 | 26/45 | 850/850 | 850/850 |
| GLM-4.5-Air | 310/310 | 310/310 | 44/66 | 215/215 | 282/524 | 29/45 | 850/850 | 850/850 |
| GPT-6-Luna | 310/310 | 310/310 | 35/66 | 215/215 | 301/524 | 30/45 | 850/850 | 850/850 |
| GPT-6.2-Sol | 303/303 | 303/303 | 31/63 | 210/210 | 308/514 | 34/44 | 831/831 | 831/831 |

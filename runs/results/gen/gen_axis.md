# Generation axis on a fixed 32% question subset

Questions in subset: 503; answered by every model: 494.

| model | vendor | release | thinking | acc [95% CI] | utility | within-q R² (one global slope) | picks option 1 | design-centre recovery | acc if centre / not | acc on all-varying |
|---|---|---|---|---|---|---|---|---|---|---|
| GLM-4.5 | GLM | 2025-07-28 | off | 0.409 [0.363, 0.455] | 0.721 | 0.075 | 0.60 | 0.59 | 0.52 / 0.38 | 0.350 |
| GLM-4.5-Air | GLM | 2025-07-28 | off | 0.383 [0.340, 0.424] | 0.693 | 0.079 | 0.32 | 0.28 | 0.55 / 0.25 | 0.263 |
| GLM-4.6 (= GLM-4.5 backend) | GLM | 2025-09-30 | off | 0.407 [0.361, 0.451] | 0.715 | 0.070 | 0.61 | 0.58 | 0.54 / 0.40 | 0.350 |
| GLM-4.7 | GLM | 2025-12-22 | off | 0.407 [0.363, 0.453] | 0.717 | 0.081 | 0.64 | 0.54 | 0.55 / 0.45 | 0.356 |
| GLM-5 (= GLM-4.5 backend) | GLM | 2026-02-12 | off | 0.405 [0.360, 0.448] | 0.714 | 0.074 | 0.61 | 0.58 | 0.54 / 0.40 | 0.344 |
| GLM-5.1 (= GLM-4.5 backend) | GLM | 2026-04-07 | off | 0.411 [0.365, 0.457] | 0.715 | 0.069 | 0.61 | 0.58 | 0.54 / 0.40 | 0.362 |
| GLM-5.2 (= GLM-4.5 backend) | GLM | 2026-06-16 | off | 0.407 [0.361, 0.452] | 0.714 | 0.069 | 0.61 | 0.58 | 0.54 / 0.40 | 0.350 |
| DeepSeek-V4-Pro | DeepSeek | 2026-08-13 | off | 0.397 [0.349, 0.444] | 0.705 | 0.100 | 0.48 | 0.39 | 0.61 / 0.33 | 0.331 |
| GLM-5.3 (think low) | GLM | 2026-08-19 | low | 0.403 [0.359, 0.449] | 0.712 | 0.104 | 0.47 | 0.51 | 0.56 / 0.40 | 0.338 |
| GLM-5.3-Flash (think low) | GLM | 2026-08-26 | low | 0.433 [0.389, 0.479] | 0.748 | 0.126 | 0.31 | 0.56 | 0.55 / 0.35 | 0.375 |
| DeepSeek-V4.1-Flash | DeepSeek | 2026-10-17 | off | 0.419 [0.372, 0.468] | 0.732 | 0.096 | 0.40 | 0.55 | 0.49 / 0.38 | 0.344 |
| DeepSeek-V4.1-Flash, 2 orders | DeepSeek | 2026-10-17 | off | 0.425 [0.377, 0.473] | 0.739 | 0.117 | 0.38 | 0.68 | 0.50 / 0.48 | 0.350 |
| GPT-5.6-Luna | OpenAI | — | default | 0.439 [0.397, 0.483] | 0.753 | 0.127 | 0.38 | 0.51 | 0.56 / 0.40 | 0.356 |

Random 0.304; always option 1 0.291 (answer is option 1 in 29% of questions).
No-LLM design-centre rule on the 160 all-varying questions: 0.294 [0.223, 0.364].

Shared-error statistics use distinct models only: glm-4.5-air, glm-4.5, glm-4.7, glm-5.3_low, glm-5.3-flash_low, deepseek-v4-pro, deepseek-flash, gpt-5.6-luna.
Wrong for every model: 24.3% (if errors were independent: 1.4%).
Wrong for every GLM generation: 30.4%.
When two models are both wrong they pick the same wrong option 0.61 of the time (range 0.51–0.83; chance 0.41).

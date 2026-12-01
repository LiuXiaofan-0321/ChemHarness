# Generation axis on a fixed 32% question subset

Questions in subset: 503; answered by every model: 499.

| model | vendor | release | thinking | acc [95% CI] | utility | within-q R² (one global slope) | picks option 1 | design-centre recovery | acc if centre / not | acc on all-varying |
|---|---|---|---|---|---|---|---|---|---|---|
| GLM-4.5 | GLM | 2025-07-28 | off | 0.409 [0.363, 0.456] | 0.720 | 0.075 | 0.59 | 0.60 | 0.51 / 0.38 | 0.352 |
| GLM-4.5-Air | GLM | 2025-07-28 | off | 0.385 [0.342, 0.427] | 0.694 | 0.078 | 0.32 | 0.28 | 0.55 / 0.25 | 0.265 |
| GLM-4.6 (= GLM-4.5 backend) | GLM | 2025-09-30 | off | 0.407 [0.360, 0.452] | 0.714 | 0.070 | 0.60 | 0.58 | 0.52 / 0.40 | 0.352 |
| GLM-4.7 | GLM | 2025-12-22 | off | 0.405 [0.360, 0.452] | 0.716 | 0.082 | 0.64 | 0.54 | 0.54 / 0.45 | 0.358 |
| GLM-5 (= GLM-4.5 backend) | GLM | 2026-02-12 | off | 0.405 [0.359, 0.449] | 0.714 | 0.074 | 0.61 | 0.58 | 0.52 / 0.40 | 0.346 |
| GLM-5.1 (= GLM-4.5 backend) | GLM | 2026-04-07 | off | 0.411 [0.364, 0.457] | 0.715 | 0.069 | 0.60 | 0.58 | 0.52 / 0.40 | 0.364 |
| GLM-5.2 (= GLM-4.5 backend) | GLM | 2026-06-16 | off | 0.407 [0.360, 0.453] | 0.714 | 0.069 | 0.60 | 0.58 | 0.52 / 0.40 | 0.352 |
| DeepSeek-V4-Pro | DeepSeek | 2026-08-13 | off | 0.399 [0.352, 0.446] | 0.707 | 0.102 | 0.48 | 0.40 | 0.59 / 0.33 | 0.333 |
| GLM-5.3 (think low) | GLM | 2026-08-19 | low | 0.401 [0.358, 0.446] | 0.711 | 0.105 | 0.46 | 0.51 | 0.54 / 0.40 | 0.333 |
| GLM-5.3-Flash (think low) | GLM | 2026-08-26 | low | 0.433 [0.388, 0.479] | 0.748 | 0.128 | 0.31 | 0.57 | 0.54 / 0.35 | 0.377 |
| DeepSeek-V4.1-Flash | DeepSeek | 2026-10-17 | off | 0.417 [0.371, 0.466] | 0.730 | 0.096 | 0.40 | 0.56 | 0.47 / 0.38 | 0.346 |
| DeepSeek-V4.1-Flash, 2 orders | DeepSeek | 2026-10-17 | off | 0.423 [0.375, 0.471] | 0.738 | 0.117 | 0.37 | 0.68 | 0.49 / 0.48 | 0.352 |

Random 0.303; always option 1 0.291 (answer is option 1 in 29% of questions).
No-LLM design-centre rule on the 162 all-varying questions: 0.290 [0.220, 0.360].

Shared-error statistics use distinct models only: glm-4.5-air, glm-4.5, glm-4.7, glm-5.3_low, glm-5.3-flash_low, deepseek-v4-pro, deepseek-flash.
Wrong for every model: 26.5% (if errors were independent: 2.6%).
Wrong for every GLM generation: 30.5%.
When two models are both wrong they pick the same wrong option 0.61 of the time (range 0.51–0.83; chance 0.41).

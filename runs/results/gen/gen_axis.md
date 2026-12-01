# Generation axis on a fixed 32% question subset

Questions in subset: 503; answered by every model: 482.

| model | vendor | release | thinking | acc [95% CI] | utility | within-q R² (one global slope) | picks option 1 | design-centre recovery | acc if centre / not | acc on all-varying |
|---|---|---|---|---|---|---|---|---|---|---|
| GLM-4.5 | GLM | 2025-07-28 | off | 0.407 [0.363, 0.451] | 0.722 | 0.076 | 0.60 | 0.59 | 0.52 / 0.38 | 0.346 |
| GLM-4.5-Air | GLM | 2025-07-28 | off | 0.380 [0.338, 0.421] | 0.691 | 0.078 | 0.33 | 0.28 | 0.55 / 0.25 | 0.258 |
| GLM-4.6 (= GLM-4.5 backend) | GLM | 2025-09-30 | off | 0.402 [0.359, 0.446] | 0.716 | 0.070 | 0.60 | 0.58 | 0.54 / 0.40 | 0.346 |
| GLM-4.7 | GLM | 2025-12-22 | off | 0.402 [0.359, 0.446] | 0.717 | 0.080 | 0.63 | 0.54 | 0.55 / 0.45 | 0.352 |
| GLM-5 (= GLM-4.5 backend) | GLM | 2026-02-12 | off | 0.400 [0.359, 0.443] | 0.716 | 0.074 | 0.61 | 0.58 | 0.54 / 0.40 | 0.340 |
| GLM-5.1 (= GLM-4.5 backend) | GLM | 2026-04-07 | off | 0.407 [0.363, 0.450] | 0.717 | 0.070 | 0.61 | 0.58 | 0.54 / 0.40 | 0.358 |
| GLM-5.2 (= GLM-4.5 backend) | GLM | 2026-06-16 | off | 0.402 [0.359, 0.445] | 0.716 | 0.069 | 0.61 | 0.58 | 0.54 / 0.40 | 0.346 |
| DeepSeek-V4-Pro | DeepSeek | 2026-08-13 | off | 0.400 [0.355, 0.445] | 0.709 | 0.104 | 0.48 | 0.39 | 0.61 / 0.33 | 0.333 |
| GLM-5.3 (think low) | GLM | 2026-08-19 | low | 0.398 [0.355, 0.442] | 0.712 | 0.105 | 0.46 | 0.51 | 0.56 / 0.40 | 0.333 |
| GLM-5.3-Flash (think low) | GLM | 2026-08-26 | low | 0.436 [0.390, 0.480] | 0.752 | 0.131 | 0.32 | 0.56 | 0.55 / 0.35 | 0.371 |
| DeepSeek-V4.1-Flash | DeepSeek | 2026-10-17 | off | 0.415 [0.369, 0.461] | 0.731 | 0.097 | 0.41 | 0.55 | 0.49 / 0.38 | 0.346 |
| DeepSeek-V4.1-Flash, 2 orders | DeepSeek | 2026-10-17 | off | 0.425 [0.381, 0.472] | 0.742 | 0.120 | 0.38 | 0.68 | 0.50 / 0.48 | 0.352 |
| GPT-5.6-Luna | OpenAI | — | default | 0.436 [0.395, 0.477] | 0.751 | 0.126 | 0.38 | 0.51 | 0.56 / 0.40 | 0.352 |
| GPT-6-Luna | OpenAI | — | default | 0.434 [0.387, 0.481] | 0.743 | 0.123 | 0.39 | 0.52 | 0.59 / 0.41 | 0.346 |

Random 0.302; always option 1 0.288 (answer is option 1 in 29% of questions).
No-LLM design-centre rule on the 159 all-varying questions: 0.296 [0.229, 0.365].

Shared-error statistics use distinct models only: glm-4.5-air, glm-4.5, glm-4.7, glm-5.3_low, glm-5.3-flash_low, deepseek-v4-pro, deepseek-flash, gpt-5.6-luna, gpt-6-luna.
Wrong for every model: 24.3% (if errors were independent: 0.8%).
Wrong for every GLM generation: 30.7%.
When two models are both wrong they pick the same wrong option 0.62 of the time (range 0.51–0.83; chance 0.41).

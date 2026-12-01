# Generation axis on a fixed 32% question subset

Questions in subset: 503; answered by every model: 455.

| model | vendor | release | thinking | acc [95% CI] | utility | within-q R² (one global slope) | picks option 1 | design-centre recovery | acc if centre / not | acc on all-varying |
|---|---|---|---|---|---|---|---|---|---|---|
| GLM-4.5 | GLM | 2025-07-28 | off | 0.409 [0.364, 0.454] | 0.722 | 0.076 | 0.59 | 0.58 | 0.53 / 0.39 | 0.349 |
| GLM-4.5-Air | GLM | 2025-07-28 | off | 0.374 [0.331, 0.415] | 0.683 | 0.073 | 0.33 | 0.27 | 0.50 / 0.23 | 0.242 |
| GLM-4.6 (= GLM-4.5 backend) | GLM | 2025-09-30 | off | 0.404 [0.359, 0.449] | 0.715 | 0.069 | 0.60 | 0.56 | 0.54 / 0.41 | 0.349 |
| GLM-4.7 | GLM | 2025-12-22 | off | 0.400 [0.354, 0.447] | 0.711 | 0.076 | 0.63 | 0.53 | 0.54 / 0.48 | 0.349 |
| GLM-5 (= GLM-4.5 backend) | GLM | 2026-02-12 | off | 0.402 [0.358, 0.446] | 0.714 | 0.074 | 0.60 | 0.56 | 0.54 / 0.41 | 0.342 |
| GLM-5.1 (= GLM-4.5 backend) | GLM | 2026-04-07 | off | 0.409 [0.364, 0.455] | 0.716 | 0.069 | 0.60 | 0.56 | 0.54 / 0.41 | 0.362 |
| GLM-5.2 (= GLM-4.5 backend) | GLM | 2026-06-16 | off | 0.404 [0.360, 0.450] | 0.715 | 0.068 | 0.60 | 0.56 | 0.54 / 0.41 | 0.349 |
| DeepSeek-V4-Pro | DeepSeek | 2026-08-13 | off | 0.400 [0.355, 0.448] | 0.707 | 0.104 | 0.48 | 0.39 | 0.58 / 0.33 | 0.329 |
| GLM-5.3 (think low) | GLM | 2026-08-19 | low | 0.398 [0.353, 0.444] | 0.706 | 0.099 | 0.46 | 0.52 | 0.53 / 0.38 | 0.322 |
| GLM-5.3-Flash (think low) | GLM | 2026-08-26 | low | 0.429 [0.384, 0.474] | 0.745 | 0.127 | 0.32 | 0.58 | 0.53 / 0.36 | 0.356 |
| DeepSeek-V4.1-Flash | DeepSeek | 2026-10-17 | off | 0.411 [0.364, 0.459] | 0.729 | 0.097 | 0.41 | 0.55 | 0.47 / 0.33 | 0.322 |
| DeepSeek-V4.1-Flash, 2 orders | DeepSeek | 2026-10-17 | off | 0.429 [0.383, 0.477] | 0.741 | 0.118 | 0.39 | 0.67 | 0.50 / 0.45 | 0.342 |
| GPT-5.6-Luna | OpenAI | — | default | 0.437 [0.394, 0.481] | 0.750 | 0.124 | 0.37 | 0.53 | 0.54 / 0.42 | 0.356 |
| GPT-6-Luna | OpenAI | — | default | 0.431 [0.383, 0.482] | 0.737 | 0.119 | 0.39 | 0.52 | 0.59 / 0.44 | 0.342 |
| GPT-6.1-Sol | OpenAI | — | default | 0.470 [0.422, 0.521] | 0.766 | 0.187 | 0.38 | 0.61 | 0.57 / 0.38 | 0.362 |
| GPT-6.2-Sol | OpenAI | — | default | 0.442 [0.390, 0.492] | 0.759 | 0.194 | 0.40 | 0.56 | 0.57 / 0.38 | 0.362 |

Random 0.303; always option 1 0.286 (answer is option 1 in 29% of questions).
No-LLM design-centre rule on the 149 all-varying questions: 0.282 [0.209, 0.361].

Shared-error statistics use distinct models only: glm-4.5-air, glm-4.5, glm-4.7, glm-5.3_low, glm-5.3-flash_low, deepseek-v4-pro, deepseek-flash, gpt-5.6-luna, gpt-6-luna, gpt-6.1-sol, gpt-6.2-sol.
Wrong for every model: 22.6% (if errors were independent: 0.3%).
Wrong for every GLM generation: 31.2%.
When two models are both wrong they pick the same wrong option 0.63 of the time (range 0.50–0.83; chance 0.41).

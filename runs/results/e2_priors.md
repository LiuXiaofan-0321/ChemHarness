# E2-A: stateless priors on RxnOptBench (MC single + all, biocatalysis removed)

Questions: 1587. Random-choice accuracy: 0.301. Mean pairwise residual correlation across models: 0.716. Questions that every model gets wrong: 0.352; that >=80% of models get wrong: 0.352. Within-question outcome variance explained by the best single model: 0.097; by a cross-validated combination of all models: 0.129. When two models are both wrong they pick the same wrong option 0.499 of the time (chance 0.234).

| Model | Release | Acc | Acc single | Acc all | Util | R2 within question | Shared share of residual var | Errors that are consensus errors | Acc on papers after release (n) | Acc on papers >=6 mo before release (n) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GLM-4.5-Air | 2025-07-28 | 0.364 | 0.429 | 0.240 | 0.690 | 0.066 | 0.78 | 0.55 | 0.359 (699) | 0.361 (166) |
| GLM-4.5 | 2025-07-28 | 0.400 | 0.435 | 0.333 | 0.709 | 0.073 | 0.61 | 0.59 | 0.383 (699) | 0.422 (166) |
| DeepSeek-V4-Pro | 2026-08-13 | 0.398 | 0.445 | 0.310 | 0.717 | 0.095 | 0.76 | 0.59 | – (0) | 0.396 (1559) |
| DeepSeek-V4.1-Flash | 2026-10-17 | 0.410 | 0.439 | 0.353 | 0.725 | 0.097 | 0.72 | 0.60 | – (0) | 0.410 (1587) |

# A1 / A2 verdicts (pre-registered; `research/prereg/similarity_vs_structure_prereg.md` §A)

Full tables: `a1a2.md` and `a1a2.json`. Paper-clustered bootstrap (4,000 resamples). Differences are in accuracy points.

## A2, familiarity: the primary test holds on 2 of 3 backbones

The test asks whether the LLM's familiarity gap, seen with the rows, is larger than the separable reading's gap. Pooled over single_ref and all_ref:

| Backbone | Gap difference | Holm p |
|---|---|---|
| GLM-4.5-Air | +6.5 [−3.8, +16.9] | 0.22 |
| GLM-4.7 | +25.8 [+19.0, +32.9] | < 0.001 |
| GPT-6-Luna | +25.4 [+18.1, +32.8] | < 0.001 |

- On single_ref alone, it holds on all three backbones: +18.7, +32.8 and +38.8, every Holm p ≤ 0.001.
- On all_ref alone, it does not hold. Air is reversed (−25.4) and the others are not significant.

**Unfamiliar questions.** These are the questions that none of the other four LLMs answers correctly without data: n = 315–338 per backbone.

| | GLM-4.5-Air | GLM-4.7 | GPT-6-Luna |
|---|---|---|---|
| LLM shown the measured rows | 0.237 | 0.248 | 0.241 |
| Chance | 0.255 | 0.256 | 0.252 |
| Separable reading of the same rows, no LLM | 0.448 | 0.432 | 0.433 |
| Separable reading minus LLM with rows | +21.1 [+13.8, +28.3] | +18.4 [+13.0, +23.7] | +19.2 [+13.6, +24.8] |

**Familiar questions.** The LLM without any data, 0.67–0.83, matches or beats the separable reading with no LLM, 0.66–0.68.

**Reading.** On questions LLMs already know, they are right without data. On questions they don't know, reading the measured rows leaves them at chance, while a structural reading of the same rows reaches about 0.44.

**Note.** The pre-registered secondary "[separable − no data] − [rows − no data]" is algebraically identical to "separable − rows", so it is reported once.

## A1, neighbour copying: the primary test is not supported (underpowered)

- The top-1 TF-IDF neighbour's stored answer is one of the options on only 51–59 of about 1,158 questions per backbone. The misleads stratum has n = 21–30.
- In that stratum, memory minus no memory is −7.1, +9.5 and −3.3 points; every CI includes 0, and every Holm p is 1.0.
- **Descriptive.** When the neighbour's answer is an option, the LLM picks it:
  - in the transfers stratum, 79–93% of the time against 38–40% by chance;
  - in the misleads stratum, 40–57% of the time against 29–32% by chance.
- In the transfers stratum, memory helps by +13.8 to +23.3 points (GLM-4.7: CI excludes 0).
- In the misleads stratum, the separable reading beats the memory arm by +28.6 on Air (CI excludes 0), +0.0 on GLM-4.7 and +20.0 on Luna.

## Status under the decision rule

- A2-P holds on 2 of 3 backbones.
- The diagnosis branch also requires L-P1 (test L), which is still running.

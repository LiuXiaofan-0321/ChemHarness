# SciBench chemistry: structure harness vs. baselines and competitor memories

Accuracy in % (mean ± sd over runs); in parentheses the paired item-level difference to direct CoT with a 95% bootstrap CI. Calls / tokens / cost are per item, averaged over runs. Prices: Zhipu list prices (CNY per 1M tokens).


## glm-4.7

| arm | runs | 229-item acc | 223-item acc | calls/item | tok in/out per item | CNY/item |
| --- | --- | --- | --- | --- | --- | --- |
| direct CoT (T=0) | 3 | 75.0 ± 1.3 (+0.0 [+0.0, +0.0]) | 77.3 ± 0.7 (+0.0 [+0.0, +0.0]) | 1.00 | 198 / 687 | 0.0102 |
| PoT (T=0, sandbox) | 3 | 70.0 ± 2.2 (-4.9 [-8.9, -1.2]) | 72.0 ± 1.4 (-5.2 [-9.3, -1.5]) | 1.00 | 237 / 273 | 0.0045 |
| self-consistency @2 (T=0.7; tie -> first sample) | 1 | 74.7 (-0.3 [-4.5, +4.1]) | 74.4 (-2.8 [-6.9, +1.2]) | 2.00 | 396 / 1368 | 0.0203 |
| self-consistency @3 (T=0.7) | 1 | 76.4 (+1.5 [-2.0, +5.0]) | 77.6 (+0.3 [-3.0, +3.6]) | 3.00 | 594 / 2050 | 0.0305 |
| dual-stream memory (ICLR'27 re-impl.) | 1 | 76.4 (-0.2 [-4.8, +4.6]) [174 items; direct on same 76.6] | 77.9 (-0.6 [-5.6, +4.1]) [154 items; direct on same 78.6] | 2.00 | 4871 / 885 | 0.0270 |
| H1 structure+checks+repair | 3 | 69.7 ± 1.1 (-5.2 [-9.5, -1.0]) | 71.9 ± 0.7 (-5.4 [-9.7, -1.0]) | 1.14 | 1682 / 524 | 0.0124 |
| H1 + fallback to CoT | 3 | 73.7 ± 0.3 (-1.3 [-4.9, +2.3]) | 75.9 ± 0.3 (-1.3 [-5.1, +2.5]) | 1.14 | 1682 / 524 | 0.0124 |
| H2 = H1 + CoT cross-check | 3 | 72.6 ± 0.5 (-2.3 [-6.1, +1.3]) | 74.0 ± 0.0 (-3.3 [-7.2, +0.6]) | 1.28 | 2025 / 591 | 0.0144 |
| H2 + fallback to CoT | 3 | 76.6 ± 0.5 (+1.6 [-1.5, +4.7]) | 78.0 ± 0.8 (+0.7 [-2.4, +4.2]) | 1.28 | 2025 / 591 | 0.0144 |
| abl: no repair (attempt0 only) | 3 | 68.1 ± 1.3 (-6.8 [-11.4, -2.5]) | 70.1 ± 1.3 (-7.2 [-11.8, -2.7]) | 1.00 | 1345 / 467 | 0.0106 |
| abl: no sign rule | 3 | 68.0 ± 1.4 (-7.0 [-11.2, -2.8]) | 70.1 ± 0.9 (-7.2 [-11.4, -2.8]) | 1.14 | 1682 / 524 | 0.0124 |
| abl: no magnitude check | 3 | 69.7 ± 1.1 (-5.2 [-9.5, -1.0]) | 71.9 ± 0.7 (-5.4 [-9.7, -1.0]) | 1.09 | 1581 / 509 | 0.0119 |
| abl: values from the model | 3 | 69.4 ± 0.9 (-5.5 [-9.8, -1.3]) | 71.6 ± 0.5 (-5.7 [-10.0, -1.3]) | 1.14 | 1682 / 524 | 0.0124 |
| abl: model's own estimate (no evaluation) | 3 | 54.1 ± 1.3 (-20.8 [-25.9, -15.7]) | 57.0 ± 1.6 (-20.3 [-25.7, -15.4]) | 1.14 | 1682 / 524 | 0.0124 |
| abl: no sign rule + values from model | 3 | 67.7 ± 1.2 (-7.3 [-11.5, -3.1]) | 69.8 ± 0.7 (-7.5 [-11.8, -3.1]) | 1.14 | 1682 / 524 | 0.0124 |
| abl: no LLM structure (last number in text) | 1 | 1.7 (-73.2 [-78.5, -67.4]) | 1.3 (-75.9 [-80.9, -70.7]) | 0.00 | 0 / 0 | 0.0000 |

### Error classes (229 items, wrong answers per run)

| arm | sign flip | power of ten | 5–15% off | genuine | no answer | total wrong |
| --- | --- | --- | --- | --- | --- | --- |
| direct CoT (T=0) | 2.0 | 5.3 | 12.0 | 36.3 | 1.7 | 57.3 |
| PoT (T=0, sandbox) | 7.7 | 5.0 | 9.7 | 36.3 | 10.0 | 68.7 |
| self-consistency @2 (T=0.7; tie -> first sample) | 6.0 | 8.0 | 10.0 | 34.0 | 0.0 | 58.0 |
| self-consistency @3 (T=0.7) | 7.0 | 8.0 | 12.0 | 27.0 | 0.0 | 54.0 |
| dual-stream memory (ICLR'27 re-impl.) | 3.0 | 5.0 | 10.0 | 23.0 | 0.0 | 41.0 |
| H1 structure+checks+repair | 2.3 | 4.7 | 11.3 | 39.3 | 11.7 | 69.3 |
| H1 + fallback to CoT | 2.3 | 5.0 | 11.3 | 41.7 | 0.0 | 60.3 |
| H2 = H1 + CoT cross-check | 2.0 | 3.7 | 11.7 | 33.7 | 11.7 | 62.7 |
| H2 + fallback to CoT | 2.0 | 4.0 | 11.7 | 36.0 | 0.0 | 53.7 |
| abl: no repair (attempt0 only) | 2.3 | 4.7 | 11.0 | 38.3 | 16.7 | 73.0 |
| abl: no sign rule | 6.3 | 4.7 | 10.3 | 40.3 | 11.7 | 73.3 |
| abl: no magnitude check | 2.3 | 4.7 | 11.3 | 39.3 | 11.7 | 69.3 |
| abl: values from the model | 2.3 | 4.7 | 11.3 | 39.3 | 12.3 | 70.0 |
| abl: model's own estimate (no evaluation) | 6.0 | 5.0 | 14.7 | 79.3 | 0.0 | 105.0 |
| abl: no sign rule + values from model | 6.3 | 4.7 | 10.3 | 40.3 | 12.3 | 74.0 |
| abl: no LLM structure (last number in text) | 1.0 | 9.0 | 4.0 | 201.0 | 10.0 | 225.0 |

### Harness diagnostics (229 items, all runs)

- records 672; attempt0 evaluates to a value: 92.6%; repair called: 13.1%; repair recovers a value: 60.2%; sign rule applied: 3.6%; structures using model-recalled tabulated data: 15.0%; constants auto-filled from the catalogue: 0.6%; dataset unit inconsistent with result (reported in declared unit): 3.4%
- attempt0 failure types per record: cross 16.2%, magnitude 5.2%, requested_unit_inconsistent 3.4%, dimension_mismatch 3.3%, dimension_in_step 1.2%, unknown_unit 0.9%, unknown_constant 0.9%, undefined_symbol 0.9%, eval_error 0.9%, internal 0.1%, bad_given 0.1%
- declared kinds: other 93.5%, heat_absorbed 1.3%, work_on_system 1.6%, work_by_system 3.6%
- ablation (prompt without derivation, v229, 350 paired item-runs): no-derivation structure 68.6% vs derivation-first 75.1%
- ablation (prompt without derivation, v223, 320 paired item-runs): no-derivation structure 71.6% vs derivation-first 79.7%

- dual-stream: admitted 79.9% of items, admitted precision 85.6%

## gpt-6-luna

| arm | runs | 229-item acc | 223-item acc | calls/item | tok in/out per item | CNY/item |
| --- | --- | --- | --- | --- | --- | --- |
| direct CoT (T=0) | 1 | 77.3 (+0.0 [+0.0, +0.0]) | 78.9 (+0.0 [+0.0, +0.0]) | 1.00 | 200 / 424 | 0.0000 |
| PoT (T=0, sandbox) | 1 | 77.3 (+0.0 [-2.6, +2.6]) | 78.9 (+0.0 [-3.1, +3.1]) | 1.00 | 238 / 385 | 0.0000 |
| self-consistency @2 (T=0.7; tie -> first sample) | 1 | 78.2 (+0.9 [-2.2, +3.9]) | 78.5 (-0.4 [-3.6, +2.2]) | 2.00 | 399 / 1030 | 0.0000 |
| self-consistency @3 (T=0.7) | 1 | 79.5 (+2.2 [-0.4, +5.2]) | 80.3 (+1.3 [-1.3, +4.0]) | 3.00 | 599 / 1531 | 0.0000 |
| dual-stream memory (ICLR'27 re-impl.) | 1 | 79.9 (+2.6 [-0.4, +6.1]) | 80.7 (+1.8 [-1.3, +4.9]) | 2.00 | 1873 / 732 | 0.0000 |
| ChemAgent-style memory (ICLR'25 re-impl.) | 1 | 79.5 (+2.2 [-0.9, +5.2]) | 81.2 (+2.2 [-0.9, +5.8]) | 3.00 | 2301 / 832 | 0.0000 |
| H1 structure+checks+repair | 1 | 76.9 (-0.4 [-4.4, +3.5]) | 78.0 (-0.9 [-5.4, +3.6]) | 1.07 | 1517 / 832 | 0.0000 |
| H1 + fallback to CoT | 1 | 77.3 (+0.0 [-3.9, +3.5]) | 78.5 (-0.4 [-4.9, +3.6]) | 1.07 | 1517 / 832 | 0.0000 |
| H2 = H1 + CoT cross-check | 1 | 79.0 (+1.7 [-1.3, +4.8]) | 80.7 (+1.8 [-1.8, +5.4]) | 1.18 | 1750 / 917 | 0.0000 |
| H2 + fallback to CoT | 1 | 79.5 (+2.2 [-0.9, +5.2]) | 81.2 (+2.2 [-0.9, +5.8]) | 1.18 | 1750 / 917 | 0.0000 |
| abl: no repair (attempt0 only) | 1 | 72.9 (-4.4 [-8.7, +0.0]) | 74.4 (-4.5 [-9.4, +0.0]) | 1.00 | 1338 / 779 | 0.0000 |
| abl: no sign rule | 1 | 74.7 (-2.6 [-6.1, +0.9]) | 75.8 (-3.1 [-7.2, +0.4]) | 1.07 | 1517 / 832 | 0.0000 |
| abl: no magnitude check | 1 | 76.4 (-0.9 [-4.8, +3.1]) | 77.6 (-1.3 [-5.8, +3.1]) | 1.06 | 1487 / 824 | 0.0000 |
| abl: values from the model | 1 | 77.3 (+0.0 [-3.9, +3.5]) | 78.5 (-0.4 [-4.9, +3.6]) | 1.07 | 1517 / 832 | 0.0000 |
| abl: model's own estimate (no evaluation) | 1 | 75.1 (-2.2 [-6.1, +1.7]) | 76.7 (-2.2 [-5.8, +1.3]) | 1.07 | 1517 / 832 | 0.0000 |
| abl: no sign rule + values from model | 1 | 75.1 (-2.2 [-5.7, +1.3]) | 76.2 (-2.7 [-6.3, +0.9]) | 1.07 | 1517 / 832 | 0.0000 |
| abl: no LLM structure (last number in text) | 1 | 1.7 (-75.5 [-80.8, -69.4]) | 1.3 (-77.6 [-83.0, -72.2]) | 0.00 | 0 / 0 | 0.0000 |

### Error classes (229 items, wrong answers per run)

| arm | sign flip | power of ten | 5–15% off | genuine | no answer | total wrong |
| --- | --- | --- | --- | --- | --- | --- |
| direct CoT (T=0) | 5.0 | 5.0 | 9.0 | 31.0 | 2.0 | 52.0 |
| PoT (T=0, sandbox) | 7.0 | 4.0 | 10.0 | 31.0 | 0.0 | 52.0 |
| self-consistency @2 (T=0.7; tie -> first sample) | 6.0 | 4.0 | 11.0 | 29.0 | 0.0 | 50.0 |
| self-consistency @3 (T=0.7) | 5.0 | 4.0 | 10.0 | 28.0 | 0.0 | 47.0 |
| dual-stream memory (ICLR'27 re-impl.) | 5.0 | 5.0 | 11.0 | 24.0 | 1.0 | 46.0 |
| ChemAgent-style memory (ICLR'25 re-impl.) | 5.0 | 3.0 | 9.0 | 28.0 | 2.0 | 47.0 |
| H1 structure+checks+repair | 1.0 | 5.0 | 10.0 | 36.0 | 1.0 | 53.0 |
| H1 + fallback to CoT | 1.0 | 5.0 | 10.0 | 36.0 | 0.0 | 52.0 |
| H2 = H1 + CoT cross-check | 1.0 | 4.0 | 7.0 | 35.0 | 1.0 | 48.0 |
| H2 + fallback to CoT | 1.0 | 4.0 | 7.0 | 35.0 | 0.0 | 47.0 |
| abl: no repair (attempt0 only) | 1.0 | 5.0 | 10.0 | 32.0 | 14.0 | 62.0 |
| abl: no sign rule | 6.0 | 5.0 | 10.0 | 36.0 | 1.0 | 58.0 |
| abl: no magnitude check | 1.0 | 5.0 | 10.0 | 37.0 | 1.0 | 54.0 |
| abl: values from the model | 1.0 | 5.0 | 10.0 | 35.0 | 1.0 | 52.0 |
| abl: model's own estimate (no evaluation) | 8.0 | 7.0 | 11.0 | 30.0 | 1.0 | 57.0 |
| abl: no sign rule + values from model | 6.0 | 5.0 | 10.0 | 35.0 | 1.0 | 57.0 |
| abl: no LLM structure (last number in text) | 1.0 | 9.0 | 4.0 | 201.0 | 10.0 | 225.0 |

### Harness diagnostics (229 items, all runs)

- records 224; attempt0 evaluates to a value: 93.8%; repair called: 7.1%; repair recovers a value: 93.8%; sign rule applied: 2.7%; structures using model-recalled tabulated data: 19.2%; constants auto-filled from the catalogue: 0.0%; dataset unit inconsistent with result (reported in declared unit): 0.4%
- attempt0 failure types per record: cross 11.6%, dimension_mismatch 1.8%, undefined_symbol 1.3%, eval_error 1.3%, magnitude 0.9%, unknown_unit 0.9%, requested_unit_inconsistent 0.4%, internal 0.4%, bad_formula 0.4%
- declared kinds: other 93.8%, heat_absorbed 0.9%, work_on_system 1.8%, work_by_system 3.6%

- dual-stream: admitted 88.6% of items, admitted precision 83.3%
- ChemAgent-style: self-admitted 94.8% of items, admitted precision 82.9%

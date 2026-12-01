# SciBench chemistry: structure harness vs. baselines and competitor memories

Accuracy in % (mean ± sd over runs); in parentheses the paired item-level difference to direct CoT with a 95% bootstrap CI. Calls / tokens / cost are per item, averaged over runs. Prices: Zhipu list prices (CNY per 1M tokens).


## glm-4.7

| arm | runs | 229-item acc | 223-item acc | calls/item | tok in/out per item | CNY/item |
| --- | --- | --- | --- | --- | --- | --- |
| direct CoT (T=0) | 3 | 75.0 ± 1.3 (+0.0 [+0.0, +0.0]) | 77.3 ± 0.7 (+0.0 [+0.0, +0.0]) | 1.00 | 198 / 687 | 0.0102 |
| PoT (T=0, sandbox) | 3 | 70.0 ± 2.2 (-4.9 [-8.9, -1.2]) | 72.0 ± 1.4 (-5.2 [-9.3, -1.5]) | 1.00 | 237 / 273 | 0.0045 |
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

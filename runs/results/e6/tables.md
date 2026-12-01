
### Accuracy, SciBench-chem 229-item version (%, mean ± std over 3 runs)

| Backbone | Method | runs | atkins | chemmc | quan | matter | **micro (all items)** | macro (4 subsets) |
|---|---|---|---|---|---|---|---|---|
| deepseek-flash | Direct CoT (T=0) | 3 | 75.4 ± 1.1 | 84.6 ± 0.0 | 86.3 ± 1.7 | 70.1 ± 1.2 | **77.4 ± 0.3** | 79.1 ± 0.1 |
| deepseek-flash | Program-of-thought (T=0) | 3 | 72.8 ± 1.0 | 83.6 ± 3.1 | 66.1 ± 5.2 | 69.3 ± 6.0 | **72.9 ± 2.2** | 73.0 ± 3.3 |
| deepseek-flash | Self-consistency 5 (T=0.7) | 0 | pending | pending | pending | pending | **pending** | pending |
| deepseek-flash | Direct CoT, 1 sample (T=0.7) | 0 | pending | pending | pending | pending | **pending** | pending |

n items: atkins 107, chemmc 39, quan 34, matter 49, total 229. PoT runs scored over the items whose API call succeeded (coverage 98.3%, 99.1%, 97.4%).

Partial second backbone, direct CoT T=0 only (paid GLM balance ran out after 91 items): glm-4.7 74.4 ± 2.3 vs deepseek-flash 78.4 ± 0.6 on the same 91 items (atkins 48, chemmc 14, quan 11, matter 18).

### Accuracy, SciBench-chem 223-item version (%, mean ± std over 3 runs)

| Backbone | Method | runs | atkins | chemmc | quan | matter | **micro (all items)** | macro (4 subsets) |
|---|---|---|---|---|---|---|---|---|
| deepseek-flash | Direct CoT (T=0) | 3 | 77.8 ± 1.1 | 89.5 ± 0.0 | 85.9 ± 1.7 | 71.6 ± 1.2 | **79.7 ± 0.3** | 81.2 ± 0.5 |
| deepseek-flash | Program-of-thought (T=0) | 3 | 75.3 ± 0.9 | 87.6 ± 1.6 | 65.1 ± 5.3 | 68.9 ± 4.1 | **74.5 ± 1.6** | 74.2 ± 2.5 |
| deepseek-flash | Self-consistency 5 (T=0.7) | 0 | pending | pending | pending | pending | **pending** | pending |
| deepseek-flash | Direct CoT, 1 sample (T=0.7) | 0 | pending | pending | pending | pending | **pending** | pending |

n items: atkins 105, chemmc 38, quan 33, matter 47, total 223. PoT runs scored over the items whose API call succeeded (coverage 98.7%, 99.1%, 98.2%).

Partial second backbone, direct CoT T=0 only (paid GLM balance ran out after 88 items): glm-4.7 78.8 ± 1.7 vs deepseek-flash 81.8 ± 1.1 on the same 88 items (atkins 47, chemmc 13, quan 11, matter 17).

### Admission gates, deepseek-flash, 229-item version (mean ± std over 3 runs)

| Gate | admitted (of n) | admission rate % | precision % (admitted and correct) |
|---|---|---|---|
| Dual-stream agreement (NL vs program within 5%) | 190.3 / 229 | 83.1 ± 0.9 | 83.4 ± 2.2 |
| Dual-stream agreement, program answer stored | 190.3 / 229 | 83.1 ± 0.9 | 83.9 ± 2.2 |
| Oracle: NL answer verified by gold | 177.3 / 229 | 77.4 ± 0.3 | 100.0 ± 0.0 |
| Oracle: NL or program answer verified by gold | 182.7 / 229 | 79.8 ± 0.5 | 100.0 ± 0.0 |

Stream accuracies: NL 77.4 ± 0.3, program 72.9 ± 2.2. Two-stream outcome per run (mean counts): nl_right_prog_right 158.7, nl_right_prog_wrong 15.7, nl_wrong_prog_right 5.3, nl_wrong_prog_wrong 45.3, both_wrong_but_agree 30.7, prog_missing 4.0. Agreed-but-wrong admissions per run, by how the NL answer misses the gold: sign flip 5.7, power-of-ten off 2.3, within 5-15% 8.0, other 15.7.

### Information accounting, deepseek-flash, 229-item version

| Gate | admitted | % of admitted that are prior-recoverable (T=0.7 probe) | same, greedy proxy | admitted, NOT prior-recoverable (greedy) | ... of which correct |
|---|---|---|---|---|---|
| Dual-stream agreement (NL vs program within 5%) | 190.3 | pending | **83.0 ± 2.0** | 32.3 | 1.0 |
| Oracle: NL answer verified by gold | 177.3 | pending | **98.9 ± 0.0** | 2.0 | 2.0 |
| Oracle: NL or program answer verified by gold | 182.7 | pending | **96.2 ± 0.5** | 7.0 | 7.0 |

Base rate over all 229 items: greedy proxy 76.9%, T=0.7 probe pending. Greedy runs correct per item (0/1/2/3 of 3): 47/6/2/174.

### Upper-bound gain proxy, deepseek-flash, 229-item version

| Gate | stateless-wrong items | with an admitted near-duplicate | ... with a correct admitted near-duplicate | upper-bound gain (pp of n) |
|---|---|---|---|---|
| Dual-stream agreement (NL vs program within 5%) | 51.7 | 15.3 | 7.3 | 3.2 ± 0.3 |
| Oracle: NL answer verified by gold | 51.7 | 11.3 | 11.3 | 4.9 ± 0.3 |
| Oracle: NL or program answer verified by gold | 51.7 | 12.3 | 12.3 | 5.4 ± 0.7 |

Near-duplicate graph: 89 of 229 items have at least one near-duplicate.

### Cost (all calls tagged e6_*, including pilots; DeepSeek at list price with cache-miss input, x2 for peak-hour calls)

| Model | successful calls | input tokens | output tokens | cost | calls at peak price |
|---|---|---|---|---|---|
| glm-4.7 | 300 | 58,563 | 203,021 | RMB 3.01 (≈ US$ 0.42) | – |
| deepseek-flash | 1535 | 313,957 | 696,520 | US$ 0.491 | 108 |
| glm-4.7-flash | 2 | 553 | 2,563 | RMB 0.00 (≈ US$ 0.00) | – |
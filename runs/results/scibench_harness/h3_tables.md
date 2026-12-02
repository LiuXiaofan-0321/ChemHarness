# SciBench chemistry: H3 (structure-level self-consistency with execution) vs. baselines and ChemAgent-style memory

Accuracy in % (mean ± sd over runs). In parentheses: paired item-level bootstrap differences (10,000 resamples, item accuracies averaged over runs) against direct CoT; SC@3; ChemAgent-style memory, each with its 95% CI. Calls / tokens per item count every LLM call an arm consumes (for the cross-check and H3 arms this includes the chain-of-thought call). Dev/test protocol: all H3 design choices were frozen on the 43 `*_sol.json` dev items (disjoint from both test versions).


## gpt-6-luna

| arm | runs | 229-item acc (Δ vs direct; SC@3; ChemAgent; ChemAgent+devlib; dual-stream) | 223-item acc (Δ vs direct) | calls/item | tok in/out per item |
| --- | --- | --- | --- | --- | --- |
| direct CoT (T=0) | 3 | 77.4 ± 0.3 (+0.0 [+0.0, +0.0]; -1.6 [-3.5, +0.1]; -0.4 [-3.5, +2.6]; +0.1 [-2.3, +2.8]; -2.5 [-5.2, -0.0]) | 78.9 ± 0.0 (+0.0 [+0.0, +0.0]) | 1.00 | 200 / 424 |
| PoT (T=0, sandbox) | 1 | 77.3 (-0.1 [-2.9, +2.8]; -1.7 [-4.4, +0.9]; -0.6 [-3.2, +2.0]; +0.0 [-2.9, +3.1]; -2.6 [-5.7, +0.2]) | 78.9 (+0.0 [-3.0, +3.0]) | 1.00 | 238 / 385 |
| self-consistency @2 (T=0.7) | 3 | 77.9 ± 0.5 (+0.4 [-1.5, +2.3]; -1.2 [-2.2, -0.3]; +0.0 [-2.8, +2.8]; +0.6 [-2.0, +3.2]; -2.0 [-4.7, +0.4]) | 79.4 ± 0.8 (+0.4 [-1.2, +2.1]) | 2.00 | 399 / 939 |
| self-consistency @3 (T=0.7) | 3 | 79.0 ± 0.4 (+1.6 [-0.1, +3.5]; +0.0 [+0.0, +0.0]; +1.2 [-1.6, +3.9]; +1.7 [-0.7, +4.4]; -0.9 [-3.4, +1.5]) | 80.4 ± 0.3 (+1.5 [+0.0, +3.1]) | 3.00 | 599 / 1393 |
| self-consistency @5 (T=0.7) | 1 | 79.0 (+1.6 [-0.4, +3.6]; +0.0 [-0.9, +1.0]; +1.2 [-1.7, +4.1]; +1.7 [-0.9, +4.5]; -0.9 [-3.5, +1.5]) | 80.3 (+1.3 [-0.4, +3.3]) | 5.00 | 999 / 2506 |
| dual-stream memory (ICLR'27 re-impl.) | 2 | 79.9 ± 0.6 (+2.5 [+0.0, +5.2]; +0.9 [-1.5, +3.4]; +2.0 [-0.7, +4.9]; +2.6 [-0.4, +5.8]; +0.0 [+0.0, +0.0]) | 81.2 ± 0.0 (+2.2 [-0.1, +4.9]) | 2.00 | 1850 / 612 |
| ChemAgent-style memory (ICLR'25 re-impl.) | 3 | 77.9 ± 0.7 (+0.4 [-2.6, +3.5]; -1.2 [-3.9, +1.6]; +0.0 [+0.0, +0.0]; +0.6 [-1.6, +3.1]; -2.0 [-4.9, +0.7]) | 79.4 ± 0.0 (+0.4 [-2.5, +3.6]) | 3.00 | 2332 / 851 |
| ChemAgent-style memory, library seeded from the 43 dev items | 3 | 77.3 ± 1.9 (-0.1 [-2.8, +2.3]; -1.7 [-4.4, +0.7]; -0.6 [-3.1, +1.6]; +0.0 [+0.0, +0.0]; -2.6 [-5.8, +0.4]) | 78.9 ± 2.0 (+0.0 [-2.5, +2.5]) | 3.00 | 2480 / 824 |
| H3 + verified dev-template memory (36/242 prompts retrieve a template) | 2 | 80.8 ± 0.0 (+3.3 [+0.5, +6.4]; +1.7 [-0.8, +4.4]; +2.9 [-0.1, +6.2]; +3.5 [+0.8, +6.3]; +0.9 [-2.2, +3.7]) | 83.0 ± 0.0 (+4.0 [+1.3, +7.0]) | 2.31 | 2474 / 1488 |
| H2 + fallback to CoT (v2 harness; direct call counted) | 1 | 79.5 (+2.0 [-1.3, +5.4]; +0.4 [-3.2, +3.9]; +1.6 [-2.2, +5.4]; +2.2 [-1.2, +5.5]; -0.4 [-4.1, +3.3]) | 81.2 (+2.2 [-1.0, +5.7]) | 2.18 | 1950 / 1340 |
| H1 + fallback to CoT (v2 harness; direct call counted) | 1 | 77.3 (-0.1 [-3.9, +3.6]; -1.7 [-5.5, +2.0]; -0.6 [-4.8, +3.6]; +0.0 [-3.6, +3.6]; -2.6 [-7.0, +1.5]) | 78.5 (-0.4 [-4.5, +3.6]) | 2.07 | 1716 / 1256 |
| **H3**: structure+CoT, escalate on disagreement (frozen policy) | 3 | 81.7 ± 0.4 (+4.2 [+1.5, +7.1]; +2.6 [+0.3, +5.2]; +3.8 [+0.9, +7.0]; +4.4 [+1.9, +7.0]; +1.7 [-1.3, +4.7]) | 83.6 ± 0.3 (+4.6 [+1.9, +7.6]) | 2.33 | 2467 / 1393 |
| H3-A: structure only (v3, repair) | 3 | 78.3 ± 0.7 (+0.9 [-2.3, +4.2]; -0.7 [-3.6, +2.3]; +0.4 [-2.9, +3.9]; +1.0 [-2.0, +4.2]; -1.6 [-5.0, +1.8]) | 80.0 ± 0.3 (+1.0 [-2.2, +4.5]) | 1.10 | 1910 / 763 |
| H3-A + fallback to CoT | 3 | 78.5 ± 0.7 (+1.0 [-2.2, +4.2]; -0.6 [-3.5, +2.5]; +0.6 [-2.8, +4.1]; +1.2 [-1.9, +4.2]; -1.5 [-4.9, +1.9]) | 80.1 ± 0.5 (+1.2 [-2.1, +4.6]) | 2.10 | 2110 / 1187 |
| H3-AB: agree -> structure, else CoT | 3 | 77.9 ± 0.3 (+0.4 [+0.0, +1.3]; -1.2 [-3.1, +0.7]; -0.0 [-3.1, +3.1]; +0.6 [-1.9, +3.2]; -2.0 [-4.9, +0.6]) | 79.2 ± 0.3 (+0.3 [-0.4, +1.3]) | 2.10 | 2110 / 1187 |
| H3-AB: agree -> structure, else clean structure else CoT | 3 | 79.3 ± 0.5 (+1.9 [-1.0, +4.9]; +0.3 [-2.5, +3.2]; +1.5 [-1.9, +4.9]; +2.0 [-0.9, +5.1]; -0.6 [-4.1, +2.8]) | 80.6 ± 0.9 (+1.6 [-1.5, +4.9]) | 2.10 | 2110 / 1187 |
| abl: H3-A no sign rule | 3 | 76.3 ± 0.5 (-1.2 [-3.9, +1.6]; -2.8 [-5.2, -0.3]; -1.6 [-4.7, +1.5]; -1.0 [-3.9, +1.9]; -3.6 [-6.7, -0.7]) | 77.9 ± 0.3 (-1.0 [-3.9, +1.8]) | 1.10 | 1910 / 763 |
| abl: H3-A values from the model | 3 | 78.3 ± 0.3 (+0.9 [-2.3, +4.1]; -0.7 [-3.6, +2.3]; +0.4 [-2.9, +3.9]; +1.0 [-2.2, +4.2]; -1.6 [-5.0, +1.8]) | 80.0 ± 0.5 (+1.0 [-2.2, +4.5]) | 1.10 | 1910 / 763 |
| abl: H3-A attempt0 only | 3 | 72.3 ± 0.7 (-5.1 [-9.0, -1.2]; -6.7 [-10.3, -3.1]; -5.5 [-9.6, -1.5]; -4.9 [-8.7, -1.3]; -7.6 [-11.7, -3.6]) | 74.9 ± 0.8 (-4.0 [-7.9, -0.1]) | 1.00 | 1910 / 763 |

### Error classes (229 items, wrong answers per run)

| arm | sign flip | power of ten | 5–15% off | genuine | no answer | total wrong |
| --- | --- | --- | --- | --- | --- | --- |
| direct CoT (T=0) | 5.0 | 7.7 | 10.3 | 26.7 | 2.0 | 51.7 |
| PoT (T=0, sandbox) | 7.0 | 4.0 | 10.0 | 31.0 | 0.0 | 52.0 |
| self-consistency @2 (T=0.7) | 6.0 | 5.0 | 11.0 | 28.0 | 0.7 | 50.7 |
| self-consistency @3 (T=0.7) | 5.0 | 4.3 | 10.0 | 28.0 | 0.7 | 48.0 |
| self-consistency @5 (T=0.7) | 5.0 | 4.0 | 10.0 | 29.0 | 0.0 | 48.0 |
| dual-stream memory (ICLR'27 re-impl.) | 5.0 | 4.5 | 10.0 | 25.5 | 1.0 | 46.0 |
| ChemAgent-style memory (ICLR'25 re-impl.) | 6.3 | 3.0 | 10.7 | 28.3 | 2.3 | 50.7 |
| ChemAgent-style memory, library seeded from the 43 dev items | 5.0 | 4.0 | 10.3 | 29.3 | 3.3 | 52.0 |
| H3 + verified dev-template memory (36/242 prompts retrieve a template) | 1.0 | 4.0 | 8.0 | 31.0 | 0.0 | 44.0 |
| H2 + fallback to CoT (v2 harness; direct call counted) | 1.0 | 4.0 | 7.0 | 35.0 | 0.0 | 47.0 |
| H1 + fallback to CoT (v2 harness; direct call counted) | 1.0 | 5.0 | 10.0 | 36.0 | 0.0 | 52.0 |
| **H3**: structure+CoT, escalate on disagreement (frozen policy) | 1.0 | 3.7 | 8.3 | 29.0 | 0.0 | 42.0 |
| H3-A: structure only (v3, repair) | 1.3 | 3.7 | 8.7 | 34.0 | 2.0 | 49.7 |
| H3-A + fallback to CoT | 1.3 | 4.0 | 9.0 | 34.0 | 1.0 | 49.3 |
| H3-AB: agree -> structure, else CoT | 5.0 | 7.7 | 9.3 | 26.7 | 2.0 | 50.7 |
| H3-AB: agree -> structure, else clean structure else CoT | 1.3 | 3.7 | 9.0 | 32.3 | 1.0 | 47.3 |
| abl: H3-A no sign rule | 6.0 | 3.7 | 8.7 | 34.0 | 2.0 | 54.3 |
| abl: H3-A values from the model | 1.3 | 3.7 | 8.7 | 34.0 | 2.0 | 49.7 |
| abl: H3-A attempt0 only | 1.0 | 4.0 | 7.7 | 31.3 | 19.3 | 63.3 |

### Subsets (229 items, mean over runs)

| arm | atkins (n=107) | chemmc (n=39) | quan (n=34) | matter (n=49) |
| --- | --- | --- | --- | --- |
| direct CoT (T=0) | 77.6 | 82.1 | 83.3 | 69.4 |
| PoT (T=0, sandbox) | 77.6 | 84.6 | 76.5 | 71.4 |
| self-consistency @2 (T=0.7) | 76.6 | 82.1 | 85.3 | 72.1 |
| self-consistency @3 (T=0.7) | 78.5 | 82.9 | 85.3 | 72.8 |
| self-consistency @5 (T=0.7) | 78.5 | 82.1 | 85.3 | 73.5 |
| dual-stream memory (ICLR'27 re-impl.) | 80.4 | 82.1 | 85.3 | 73.5 |
| ChemAgent-style memory (ICLR'25 re-impl.) | 79.1 | 76.1 | 84.3 | 72.1 |
| ChemAgent-style memory, library seeded from the 43 dev items | 76.6 | 77.8 | 86.3 | 72.1 |
| H3 + verified dev-template memory (36/242 prompts retrieve a template) | 80.4 | 82.1 | 88.2 | 75.5 |
| H2 + fallback to CoT (v2 harness; direct call counted) | 79.4 | 84.6 | 88.2 | 69.4 |
| H1 + fallback to CoT (v2 harness; direct call counted) | 78.5 | 84.6 | 76.5 | 69.4 |
| **H3**: structure+CoT, escalate on disagreement (frozen policy) | 81.9 | 82.9 | 88.2 | 75.5 |
| H3-A: structure only (v3, repair) | 80.4 | 80.3 | 80.4 | 70.7 |
| H3-A + fallback to CoT | 80.4 | 80.3 | 80.4 | 71.4 |
| H3-AB: agree -> structure, else CoT | 78.5 | 82.1 | 83.3 | 69.4 |
| H3-AB: agree -> structure, else clean structure else CoT | 81.6 | 82.1 | 80.4 | 71.4 |

### H3 routes (229 items, all runs)

- route frequency: agree 84.7%, vote3 11.9%, vote4 1.5%, fallback 1.9%
- route accuracy (n): agree 86.4% (582), fallback 7.7% (13), vote3 60.5% (81), vote4 72.7% (11)
- numeric operators used in structure A: nsolve( 15, nsum( 9, integrate( 16, deriv( 2

### Run-to-run variance (229 items): per-run accuracies and all run-pair differences H3_i − ref_j

- H3 per run: 81.2, 81.7, 82.1
- direct per run: 77.3, 77.7, 77.3; H3_i − ref_j over 9 run pairs: min +3.5, max +4.8, positive 9/9 (exact two-sided sign test p = 0.004; run pairs are not independent)
- SC@3 per run: 79.5, 78.6, 79.0; H3_i − ref_j over 9 run pairs: min +1.7, max +3.5, positive 9/9 (exact two-sided sign test p = 0.004; run pairs are not independent)
- ChemAgent per run: 78.6, 77.3, 77.7; H3_i − ref_j over 9 run pairs: min +2.6, max +4.8, positive 9/9 (exact two-sided sign test p = 0.004; run pairs are not independent)
- ChemAgent+devlib per run: 79.5, 76.4, 76.0; H3_i − ref_j over 9 run pairs: min +1.7, max +6.1, positive 9/9 (exact two-sided sign test p = 0.004; run pairs are not independent)
- dual-stream per run: 80.3, 79.5; H3_i − ref_j over 6 run pairs: min +0.9, max +2.6, positive 6/6 (exact two-sided sign test p = 0.031; run pairs are not independent)
- discordant items (229, run-averaged): vs direct: H3 better on 18 items (+12.0), direct better on 4 (+2.3); vs SC@3: H3 better on 12 items (+8.3), SC@3 better on 5 (+2.3); vs ChemAgent: H3 better on 20 items (+12.7), ChemAgent better on 6 (+4.0); vs ChemAgent+devlib: H3 better on 25 items (+13.0), ChemAgent+devlib better on 7 (+3.0); vs dual-stream: H3 better on 16 items (+9.8), dual-stream better on 7 (+5.8)

## gpt-6-sol

| arm | runs | 229-item acc (Δ vs direct; SC@3; ChemAgent) | 223-item acc (Δ vs direct) | calls/item | tok in/out per item |
| --- | --- | --- | --- | --- | --- |
| direct CoT (T=0) | 2 | 80.8 ± 0.6 (+0.0 [+0.0, +0.0]; +0.4 [-1.1, +2.0]; +0.4 [-2.0, +3.1]) | 81.6 ± 1.9 (+0.0 [+0.0, +0.0]) | 1.00 | 200 / 561 |
| PoT (T=0, sandbox) | 1 | 80.8 (+0.0 [-2.4, +2.2]; +0.4 [-2.4, +3.3]; +0.4 [-3.1, +3.9]) | 82.1 (+0.4 [-1.8, +2.7]) | 1.00 | 238 / 467 |
| self-consistency @2 (T=0.7) | 2 | 80.1 ± 0.3 (-0.7 [-2.4, +0.9]; -0.2 [-1.5, +1.1]; -0.2 [-3.1, +2.6]) | 81.4 ± 0.3 (-0.2 [-1.8, +1.1]) | 2.00 | 399 / 1109 |
| self-consistency @3 (T=0.7) | 2 | 80.3 ± 1.2 (-0.4 [-2.0, +1.1]; +0.0 [+0.0, +0.0]; +0.0 [-2.6, +2.6]) | 81.4 ± 1.0 (-0.2 [-1.3, +0.9]) | 3.00 | 599 / 1645 |
| self-consistency @5 (T=0.7) | 1 | 79.9 (-0.9 [-2.8, +0.9]; -0.4 [-1.5, +0.7]; -0.4 [-3.5, +2.6]) | 81.2 (-0.4 [-2.0, +0.9]) | 5.00 | 999 / 2731 |
| ChemAgent-style memory (ICLR'25 re-impl.) | 2 | 80.3 ± 0.6 (-0.4 [-3.1, +2.0]; +0.0 [-2.6, +2.6]; +0.0 [+0.0, +0.0]) | 81.8 ± 0.3 (+0.2 [-2.5, +2.7]) | 3.00 | 1949 / 636 |
| **H3**: structure+CoT, escalate on disagreement (frozen policy) | 2 | 82.8 ± 0.3 (+2.0 [+0.0, +4.1]; +2.4 [+0.2, +4.8]; +2.4 [-0.4, +5.5]) | 84.5 ± 0.3 (+2.9 [+0.9, +5.2]) | 2.17 | 2160 / 1635 |
| H3-A: structure only (v3, repair) | 2 | 79.9 ± 2.5 (-0.9 [-3.7, +2.0]; -0.4 [-3.5, +2.6]; -0.4 [-3.7, +2.8]) | 81.8 ± 2.2 (+0.2 [-2.7, +3.1]) | 1.05 | 1757 / 901 |
| H3-A + fallback to CoT | 2 | 79.9 ± 2.5 (-0.9 [-3.7, +2.0]; -0.4 [-3.5, +2.6]; -0.4 [-3.7, +2.8]) | 81.8 ± 2.2 (+0.2 [-2.7, +3.1]) | 2.05 | 1957 / 1462 |
| H3-AB: agree -> structure, else CoT | 2 | 81.4 ± 0.9 (+0.7 [+0.0, +1.7]; +1.1 [-0.7, +2.8]; +1.1 [-1.3, +3.7]) | 82.3 ± 2.2 (+0.7 [+0.0, +1.8]) | 2.05 | 1957 / 1462 |
| H3-AB: agree -> structure, else clean structure else CoT | 2 | 80.3 ± 2.5 (-0.4 [-3.3, +2.2]; +0.0 [-2.8, +2.8]; +0.0 [-3.3, +3.3]) | 82.1 ± 2.5 (+0.4 [-2.2, +3.1]) | 2.05 | 1957 / 1462 |
| abl: H3-A no sign rule | 2 | 78.2 ± 2.5 (-2.6 [-5.2, -0.2]; -2.2 [-4.6, +0.2]; -2.2 [-5.0, +0.7]) | 80.0 ± 2.2 (-1.6 [-4.0, +0.9]) | 1.05 | 1757 / 901 |
| abl: H3-A values from the model | 2 | 80.1 ± 2.2 (-0.7 [-3.5, +2.0]; -0.2 [-3.1, +2.8]; -0.2 [-3.5, +3.1]) | 82.1 ± 1.9 (+0.4 [-2.5, +3.1]) | 1.05 | 1757 / 901 |
| abl: H3-A attempt0 only | 2 | 78.4 ± 2.8 (-2.4 [-5.5, +0.4]; -2.0 [-5.0, +1.1]; -2.0 [-5.5, +1.5]) | 80.3 ± 2.5 (-1.3 [-4.5, +1.6]) | 1.00 | 1757 / 901 |

### Error classes (229 items, wrong answers per run)

| arm | sign flip | power of ten | 5–15% off | genuine | no answer | total wrong |
| --- | --- | --- | --- | --- | --- | --- |
| direct CoT (T=0) | 4.0 | 5.5 | 10.0 | 23.5 | 1.0 | 44.0 |
| PoT (T=0, sandbox) | 3.0 | 4.0 | 8.0 | 25.0 | 4.0 | 44.0 |
| self-consistency @2 (T=0.7) | 3.5 | 4.0 | 11.0 | 26.5 | 0.5 | 45.5 |
| self-consistency @3 (T=0.7) | 5.5 | 4.5 | 10.0 | 24.5 | 0.5 | 45.0 |
| self-consistency @5 (T=0.7) | 5.0 | 4.0 | 10.0 | 27.0 | 0.0 | 46.0 |
| ChemAgent-style memory (ICLR'25 re-impl.) | 5.0 | 4.0 | 11.5 | 23.0 | 1.5 | 45.0 |
| **H3**: structure+CoT, escalate on disagreement (frozen policy) | 1.0 | 4.5 | 8.5 | 25.0 | 0.5 | 39.5 |
| H3-A: structure only (v3, repair) | 1.0 | 5.0 | 9.0 | 30.0 | 1.0 | 46.0 |
| H3-A + fallback to CoT | 1.0 | 5.0 | 9.0 | 30.0 | 1.0 | 46.0 |
| H3-AB: agree -> structure, else CoT | 4.0 | 5.5 | 8.5 | 23.5 | 1.0 | 42.5 |
| H3-AB: agree -> structure, else clean structure else CoT | 1.0 | 6.0 | 9.0 | 28.0 | 1.0 | 45.0 |
| abl: H3-A no sign rule | 5.0 | 5.0 | 9.0 | 30.0 | 1.0 | 50.0 |
| abl: H3-A values from the model | 1.0 | 5.0 | 9.0 | 29.5 | 1.0 | 45.5 |
| abl: H3-A attempt0 only | 1.0 | 5.5 | 8.5 | 27.5 | 7.0 | 49.5 |

### Subsets (229 items, mean over runs)

| arm | atkins (n=107) | chemmc (n=39) | quan (n=34) | matter (n=49) |
| --- | --- | --- | --- | --- |
| direct CoT (T=0) | 79.9 | 82.1 | 91.2 | 74.5 |
| PoT (T=0, sandbox) | 80.4 | 82.1 | 88.2 | 75.5 |
| self-consistency @2 (T=0.7) | 80.4 | 84.6 | 91.2 | 68.4 |
| self-consistency @3 (T=0.7) | 79.4 | 84.6 | 91.2 | 71.4 |
| self-consistency @5 (T=0.7) | 79.4 | 84.6 | 91.2 | 69.4 |
| ChemAgent-style memory (ICLR'25 re-impl.) | 81.3 | 76.9 | 88.2 | 75.5 |
| **H3**: structure+CoT, escalate on disagreement (frozen policy) | 83.6 | 82.1 | 91.2 | 75.5 |
| H3-A: structure only (v3, repair) | 81.8 | 80.8 | 86.8 | 70.4 |
| H3-A + fallback to CoT | 81.8 | 80.8 | 86.8 | 70.4 |
| H3-AB: agree -> structure, else CoT | 81.3 | 82.1 | 91.2 | 74.5 |
| H3-AB: agree -> structure, else clean structure else CoT | 82.2 | 80.8 | 86.8 | 71.4 |

### H3 routes (229 items, all runs)

- route frequency: agree 90.8%, vote3 7.4%, fallback 0.7%, vote4 1.1%
- route accuracy (n): agree 85.1% (417), fallback 0.0% (3), vote3 60.6% (33), vote4 80.0% (5)
- numeric operators used in structure A: nsolve( 9, nsum( 9, integrate( 8, deriv( 4

### Run-to-run variance (229 items): per-run accuracies and all run-pair differences H3_i − ref_j

- H3 per run: 83.0, 82.5
- direct per run: 81.2, 80.3; H3_i − ref_j over 4 run pairs: min +1.3, max +2.6, positive 4/4 (exact two-sided sign test p = 0.125; run pairs are not independent)
- SC@3 per run: 79.5, 81.2; H3_i − ref_j over 4 run pairs: min +1.3, max +3.5, positive 4/4 (exact two-sided sign test p = 0.125; run pairs are not independent)
- ChemAgent per run: 80.8, 79.9; H3_i − ref_j over 4 run pairs: min +1.7, max +3.1, positive 4/4 (exact two-sided sign test p = 0.125; run pairs are not independent)
- discordant items (229, run-averaged): vs direct: H3 better on 10 items (+6.5), direct better on 4 (+2.0); vs SC@3: H3 better on 11 items (+8.0), SC@3 better on 5 (+2.5); vs ChemAgent: H3 better on 11 items (+10.0), ChemAgent better on 9 (+4.5)

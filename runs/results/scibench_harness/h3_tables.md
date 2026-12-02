# SciBench chemistry: H3 (structure-level self-consistency with execution) vs. baselines and ChemAgent-style memory

Accuracy in % (mean ± sd over runs). In parentheses: paired item-level bootstrap differences (10,000 resamples, item accuracies averaged over runs) against direct CoT; SC@3; ChemAgent-style memory, each with its 95% CI. Calls / tokens per item count every LLM call an arm consumes (for the cross-check and H3 arms this includes the chain-of-thought call). Dev/test protocol: all H3 design choices were frozen on the 43 `*_sol.json` dev items (disjoint from both test versions).


## gpt-6-luna

| arm | runs | 229-item acc (Δ vs direct; SC@3; ChemAgent; ChemAgent+devlib) | 223-item acc (Δ vs direct) | calls/item | tok in/out per item |
| --- | --- | --- | --- | --- | --- |
| direct CoT (T=0) | 2 | 77.5 ± 0.3 (+0.0 [+0.0, +0.0]; -1.5 [-3.5, +0.4]; -0.4 [-3.5, +2.8]; -2.0 [-5.2, +1.5]) | 78.9 ± 0.0 (+0.0 [+0.0, +0.0]) | 1.00 | 200 / 434 |
| PoT (T=0, sandbox) | 1 | 77.3 (-0.2 [-3.1, +2.6]; -1.7 [-4.6, +0.9]; -0.7 [-3.5, +2.2]; -2.2 [-5.7, +1.7]) | 78.9 (+0.0 [-3.1, +3.1]) | 1.00 | 238 / 385 |
| self-consistency @2 (T=0.7) | 2 | 78.2 ± 0.0 (+0.7 [-1.3, +2.6]; -0.9 [-1.7, -0.2]; +0.2 [-2.8, +3.3]; -1.3 [-4.8, +2.2]) | 79.1 ± 1.0 (+0.2 [-1.6, +2.0]) | 2.00 | 399 / 1003 |
| self-consistency @3 (T=0.7) | 2 | 79.0 ± 0.6 (+1.5 [-0.4, +3.5]; +0.0 [+0.0, +0.0]; +1.1 [-2.0, +4.1]; -0.4 [-3.9, +3.1]) | 80.3 ± 0.0 (+1.3 [-0.4, +3.1]) | 3.00 | 599 / 1477 |
| self-consistency @5 (T=0.7) | 1 | 79.0 (+1.5 [-0.7, +3.7]; +0.0 [-1.3, +1.3]; +1.1 [-2.0, +4.4]; -0.4 [-3.9, +3.1]) | 80.3 (+1.3 [-0.7, +3.4]) | 5.00 | 999 / 2506 |
| dual-stream memory (ICLR'27 re-impl.) | 1 | 79.9 (+2.4 [-0.9, +5.7]; +0.9 [-2.2, +3.9]; +2.0 [-1.1, +5.0]; +0.4 [-3.5, +4.4]) | 80.7 (+1.8 [-1.3, +4.9]) | 2.00 | 1873 / 732 |
| ChemAgent-style memory (ICLR'25 re-impl.) | 2 | 77.9 ± 0.9 (+0.4 [-2.8, +3.5]; -1.1 [-4.1, +2.0]; +0.0 [+0.0, +0.0]; -1.5 [-5.2, +2.2]) | 79.4 ± 0.0 (+0.4 [-2.9, +3.8]) | 3.00 | 2359 / 895 |
| ChemAgent-style memory, library seeded from the 43 dev items | 1 | 79.5 (+2.0 [-1.5, +5.2]; +0.4 [-3.1, +3.9]; +1.5 [-2.2, +5.2]; +0.0 [+0.0, +0.0]) | 81.2 (+2.2 [-1.1, +5.8]) | 3.00 | 2556 / 934 |
| H3 + verified dev-template memory (36/242 prompts retrieve a template) | 2 | 80.8 ± 0.0 (+3.3 [+0.7, +6.1]; +1.7 [-0.9, +4.6]; +2.8 [-0.4, +6.1]; +1.3 [-1.7, +4.6]) | 83.0 ± 0.0 (+4.0 [+1.3, +7.0]) | 2.31 | 2474 / 1488 |
| H2 + fallback to CoT (v2 harness; direct call counted) | 1 | 79.5 (+2.0 [-1.3, +5.0]; +0.4 [-3.3, +4.1]; +1.5 [-2.2, +5.5]; +0.0 [-3.5, +3.5]) | 81.2 (+2.2 [-1.1, +5.6]) | 2.18 | 1950 / 1340 |
| H1 + fallback to CoT (v2 harness; direct call counted) | 1 | 77.3 (-0.2 [-3.9, +3.5]; -1.7 [-5.7, +2.2]; -0.7 [-5.0, +3.7]; -2.2 [-6.1, +1.7]) | 78.5 (-0.4 [-4.5, +3.6]) | 2.07 | 1716 / 1256 |
| **H3**: structure+CoT, escalate on disagreement (frozen policy) | 2 | 81.4 ± 0.3 (+3.9 [+1.1, +7.0]; +2.4 [-0.2, +5.2]; +3.5 [+0.2, +6.8]; +2.0 [-1.3, +5.2]) | 83.6 ± 0.3 (+4.7 [+1.8, +7.8]) | 2.33 | 2474 / 1437 |
| H3-A: structure only (v3, repair) | 2 | 77.9 ± 0.3 (+0.4 [-2.8, +3.7]; -1.1 [-4.1, +2.2]; +0.0 [-3.9, +3.9]; -1.5 [-5.2, +2.2]) | 80.0 ± 0.3 (+1.1 [-2.2, +4.5]) | 1.11 | 1927 / 790 |
| H3-A + fallback to CoT | 2 | 78.2 ± 0.6 (+0.7 [-2.6, +3.9]; -0.9 [-3.9, +2.2]; +0.2 [-3.7, +4.1]; -1.3 [-5.0, +2.4]) | 80.3 ± 0.6 (+1.3 [-2.0, +4.7]) | 2.11 | 2126 / 1224 |
| H3-AB: agree -> structure, else CoT | 2 | 77.9 ± 0.3 (+0.4 [+0.0, +1.3]; -1.1 [-3.3, +1.1]; +0.0 [-3.1, +3.3]; -1.5 [-4.8, +2.0]) | 79.1 ± 0.3 (+0.2 [-0.7, +1.3]) | 2.11 | 2126 / 1224 |
| H3-AB: agree -> structure, else clean structure else CoT | 2 | 79.5 ± 0.6 (+2.0 [-0.9, +5.0]; +0.4 [-2.6, +3.5]; +1.5 [-2.0, +5.2]; +0.0 [-3.3, +3.5]) | 80.9 ± 1.0 (+2.0 [-1.3, +5.4]) | 2.11 | 2126 / 1224 |
| abl: H3-A no sign rule | 2 | 76.0 ± 0.0 (-1.5 [-4.4, +1.3]; -3.1 [-5.7, -0.4]; -2.0 [-5.7, +1.7]; -3.5 [-7.4, +0.4]) | 78.0 ± 0.0 (-0.9 [-4.0, +2.0]) | 1.11 | 1927 / 790 |
| abl: H3-A values from the model | 2 | 78.2 ± 0.0 (+0.7 [-2.6, +3.9]; -0.9 [-3.9, +2.2]; +0.2 [-3.7, +4.1]; -1.3 [-5.0, +2.4]) | 80.3 ± 0.0 (+1.3 [-2.0, +4.7]) | 1.11 | 1927 / 790 |
| abl: H3-A attempt0 only | 2 | 72.1 ± 0.6 (-5.5 [-9.6, -1.5]; -7.0 [-10.9, -3.1]; -5.9 [-10.5, -1.3]; -7.4 [-11.6, -3.3]) | 74.7 ± 1.0 (-4.3 [-8.5, +0.0]) | 1.00 | 1927 / 790 |

### Error classes (229 items, wrong answers per run)

| arm | sign flip | power of ten | 5–15% off | genuine | no answer | total wrong |
| --- | --- | --- | --- | --- | --- | --- |
| direct CoT (T=0) | 5.0 | 7.0 | 10.0 | 27.5 | 2.0 | 51.5 |
| PoT (T=0, sandbox) | 7.0 | 4.0 | 10.0 | 31.0 | 0.0 | 52.0 |
| self-consistency @2 (T=0.7) | 5.5 | 4.0 | 11.5 | 28.5 | 0.5 | 50.0 |
| self-consistency @3 (T=0.7) | 5.0 | 4.0 | 11.0 | 27.5 | 0.5 | 48.0 |
| self-consistency @5 (T=0.7) | 5.0 | 4.0 | 10.0 | 29.0 | 0.0 | 48.0 |
| dual-stream memory (ICLR'27 re-impl.) | 5.0 | 5.0 | 11.0 | 24.0 | 1.0 | 46.0 |
| ChemAgent-style memory (ICLR'25 re-impl.) | 6.0 | 3.0 | 10.5 | 28.5 | 2.5 | 50.5 |
| ChemAgent-style memory, library seeded from the 43 dev items | 3.0 | 3.0 | 10.0 | 28.0 | 3.0 | 47.0 |
| H3 + verified dev-template memory (36/242 prompts retrieve a template) | 1.0 | 4.0 | 8.0 | 31.0 | 0.0 | 44.0 |
| H2 + fallback to CoT (v2 harness; direct call counted) | 1.0 | 4.0 | 7.0 | 35.0 | 0.0 | 47.0 |
| H1 + fallback to CoT (v2 harness; direct call counted) | 1.0 | 5.0 | 10.0 | 36.0 | 0.0 | 52.0 |
| **H3**: structure+CoT, escalate on disagreement (frozen policy) | 1.0 | 4.0 | 8.0 | 29.5 | 0.0 | 42.5 |
| H3-A: structure only (v3, repair) | 1.5 | 4.0 | 9.5 | 33.0 | 2.5 | 50.5 |
| H3-A + fallback to CoT | 1.5 | 4.5 | 9.5 | 33.0 | 1.5 | 50.0 |
| H3-AB: agree -> structure, else CoT | 5.0 | 7.0 | 9.0 | 27.5 | 2.0 | 50.5 |
| H3-AB: agree -> structure, else clean structure else CoT | 1.5 | 4.0 | 9.0 | 31.0 | 1.5 | 47.0 |
| abl: H3-A no sign rule | 6.0 | 4.0 | 9.5 | 33.0 | 2.5 | 55.0 |
| abl: H3-A values from the model | 1.5 | 4.0 | 9.5 | 32.5 | 2.5 | 50.0 |
| abl: H3-A attempt0 only | 1.0 | 4.0 | 8.5 | 30.5 | 20.0 | 64.0 |

### Subsets (229 items, mean over runs)

| arm | atkins (n=107) | chemmc (n=39) | quan (n=34) | matter (n=49) |
| --- | --- | --- | --- | --- |
| direct CoT (T=0) | 77.1 | 82.1 | 85.3 | 69.4 |
| PoT (T=0, sandbox) | 77.6 | 84.6 | 76.5 | 71.4 |
| self-consistency @2 (T=0.7) | 77.1 | 83.3 | 85.3 | 71.4 |
| self-consistency @3 (T=0.7) | 78.5 | 83.3 | 85.3 | 72.4 |
| self-consistency @5 (T=0.7) | 78.5 | 82.1 | 85.3 | 73.5 |
| dual-stream memory (ICLR'27 re-impl.) | 81.3 | 84.6 | 88.2 | 67.3 |
| ChemAgent-style memory (ICLR'25 re-impl.) | 80.4 | 74.4 | 83.8 | 71.4 |
| ChemAgent-style memory, library seeded from the 43 dev items | 80.4 | 79.5 | 85.3 | 73.5 |
| H3 + verified dev-template memory (36/242 prompts retrieve a template) | 80.4 | 82.1 | 88.2 | 75.5 |
| H2 + fallback to CoT (v2 harness; direct call counted) | 79.4 | 84.6 | 88.2 | 69.4 |
| H1 + fallback to CoT (v2 harness; direct call counted) | 78.5 | 84.6 | 76.5 | 69.4 |
| **H3**: structure+CoT, escalate on disagreement (frozen policy) | 81.8 | 82.1 | 88.2 | 75.5 |
| H3-A: structure only (v3, repair) | 79.9 | 80.8 | 79.4 | 70.4 |
| H3-A + fallback to CoT | 79.9 | 80.8 | 79.4 | 71.4 |
| H3-AB: agree -> structure, else CoT | 78.0 | 82.1 | 85.3 | 69.4 |
| H3-AB: agree -> structure, else clean structure else CoT | 81.8 | 83.3 | 79.4 | 71.4 |

### H3 routes (229 items, all runs)

- route frequency: agree 85.0%, vote3 11.2%, vote4 1.8%, fallback 2.0%
- route accuracy (n): agree 86.2% (390), fallback 11.1% (9), vote3 58.0% (50), vote4 77.8% (9)
- numeric operators used in structure A: nsolve( 11, nsum( 5, integrate( 11, deriv( 1
- discordant items (229, run-averaged): vs direct: H3 better on 15 items (+11.5), direct better on 3 (+2.5); vs SC@3: H3 better on 11 items (+9.0), SC@3 better on 6 (+3.5); vs ChemAgent: H3 better on 18 items (+13.0), ChemAgent better on 6 (+5.0); vs ChemAgent+devlib: H3 better on 11 items (+10.0), ChemAgent+devlib better on 6 (+5.5)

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
- discordant items (229, run-averaged): vs direct: H3 better on 10 items (+6.5), direct better on 4 (+2.0); vs SC@3: H3 better on 11 items (+8.0), SC@3 better on 5 (+2.5); vs ChemAgent: H3 better on 11 items (+10.0), ChemAgent better on 9 (+4.5)

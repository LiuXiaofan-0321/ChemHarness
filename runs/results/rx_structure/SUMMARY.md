# Structural roles of the LLM on RxnOptBench — summary tables

Paired, paper-clustered bootstrap 95% CIs (chemharness.stream.paired_ci), in percentage points.


## Backbone glm-4.7

### Role S — similarity-structured transfer, single_ref (850). LLM called on the 262 fallback questions only.

Full subset (questions where the LLM structural call was parsed, plus the 588 rule-defined questions):

| arm | acc (n=850) | util | acc defined (n=588) | acc no_match (n=190) | acc margin (n=49) | acc all_match (n=23) | Δacc vs DSD (published: LLM-value fallback) | Δacc vs DSD + rule similarity transfer (LLM removed) | Δacc vs harness, no LLM structure (prior fallback) | Δutil vs DSD (published: LLM-value fallback) | Δutil vs DSD + rule similarity transfer (LLM removed) | Δutil vs harness, no LLM structure (prior fallback) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LLM value (precedents in prompt) | 0.574 | 0.819 | 0.639 | 0.432 | 0.347 | 0.565 | -5.5 [-8.4, -2.6] | -3.4 [-7.1, +0.1] | -4.6 [-8.0, -1.1] | -1.9 [-3.5, -0.3] | -0.1 [-2.4, +2.1] | -0.8 [-2.8, +1.3] |
| harness, no LLM structure (prior fallback) | 0.620 | 0.826 | 0.719 | 0.400 | 0.347 | 0.478 | -0.9 [-3.0, +0.9] | +1.2 [-0.6, +3.1] | — | -1.1 [-2.4, +0.1] | +0.7 [-0.7, +2.1] | — |
| DSD (published: LLM-value fallback) | 0.629 | 0.837 | 0.719 | 0.432 | 0.347 | 0.565 | — | +2.1 [+0.2, +4.1] | +0.9 [-0.9, +3.0] | — | +1.8 [+0.3, +3.2] | +1.1 [-0.1, +2.4] |
| DSD + rule similarity transfer (LLM removed) | 0.608 | 0.820 | 0.719 | 0.368 | 0.265 | 0.478 | -2.1 [-4.1, -0.2] | — | -1.2 [-3.1, +0.6] | -1.8 [-3.2, -0.3] | — | -0.7 [-2.1, +0.7] |
| DSD + LLM similarity transfer (2 orders avg) | 0.605 | 0.827 | 0.719 | 0.342 | 0.286 | 0.522 | -2.5 [-4.4, -0.6] | -0.4 [-1.8, +1.1] | -1.5 [-3.6, +0.5] | -1.0 [-2.5, +0.3] | +0.7 [-0.4, +1.8] | +0.1 [-1.5, +1.4] |
| DSD + LLM similarity (1 order) | 0.609 | 0.820 | 0.719 | 0.358 | 0.306 | 0.522 | -2.0 [-4.2, +0.1] | +0.1 [-1.3, +1.5] | -1.1 [-3.2, +0.9] | -1.7 [-3.3, -0.2] | +0.1 [-1.0, +1.1] | -0.6 [-2.1, +0.8] |
| DSD + LLM similarity, consistency-gated | 0.612 | 0.819 | 0.719 | 0.374 | 0.286 | 0.522 | -1.8 [-3.7, +0.1] | +0.4 [-1.1, +1.7] | -0.8 [-2.6, +0.8] | -1.8 [-3.3, -0.4] | -0.0 [-1.1, +1.0] | -0.7 [-2.0, +0.5] |
| DSD + LLM nearest-to-best | 0.626 | 0.842 | 0.719 | 0.432 | 0.265 | 0.609 | -0.4 [-2.1, +1.3] | +1.8 [-0.1, +3.6] | +0.6 [-1.7, +2.8] | +0.5 [-0.8, +1.8] | +2.3 [+0.9, +3.7] | +1.6 [+0.2, +3.1] |

Fallback strata only (n=262):

| arm | acc (n=262) | util | Δacc vs DSD (published: LLM-value fallback) | Δacc vs DSD + rule similarity transfer (LLM removed) | Δacc vs harness, no LLM structure (prior fallback) | Δutil vs DSD (published: LLM-value fallback) | Δutil vs DSD + rule similarity transfer (LLM removed) | Δutil vs harness, no LLM structure (prior fallback) |
|---|---|---|---|---|---|---|---|---|
| LLM value (precedents in prompt) | 0.427 | 0.704 | +0.0 [+0.0, +0.0] | +6.9 [+1.1, +13.2] | +3.1 [-3.1, +9.3] | +0.0 [+0.0, +0.0] | +5.7 [+1.3, +10.5] | +3.6 [-0.5, +7.7] |
| harness, no LLM structure (prior fallback) | 0.397 | 0.668 | -3.1 [-9.3, +3.1] | +3.8 [-1.9, +9.8] | — | -3.6 [-7.7, +0.5] | +2.1 [-2.4, +7.1] | — |
| DSD (published: LLM-value fallback) | 0.427 | 0.704 | — | +6.9 [+1.1, +13.2] | +3.1 [-3.1, +9.3] | — | +5.7 [+1.3, +10.5] | +3.6 [-0.5, +7.7] |
| DSD + rule similarity transfer (LLM removed) | 0.359 | 0.647 | -6.9 [-13.2, -1.1] | — | -3.8 [-9.8, +1.9] | -5.7 [-10.5, -1.3] | — | -2.1 [-7.1, +2.4] |
| DSD + LLM similarity transfer (2 orders avg) | 0.347 | 0.670 | -8.0 [-14.3, -2.4] | -1.1 [-5.8, +3.5] | -5.0 [-11.4, +1.3] | -3.4 [-8.1, +1.1] | +2.3 [-1.1, +6.0] | +0.2 [-4.7, +4.8] |
| DSD + LLM similarity (1 order) | 0.363 | 0.649 | -6.5 [-13.7, -0.4] | +0.4 [-4.1, +5.3] | -3.4 [-9.7, +2.9] | -5.4 [-10.4, -0.8] | +0.3 [-3.1, +3.7] | -1.9 [-6.9, +2.8] |
| DSD + LLM similarity, consistency-gated | 0.370 | 0.646 | -5.7 [-12.0, +0.0] | +1.1 [-3.6, +5.8] | -2.7 [-8.2, +2.8] | -5.8 [-10.4, -1.5] | -0.1 [-3.6, +3.5] | -2.2 [-6.5, +1.7] |
| DSD + LLM nearest-to-best | 0.416 | 0.720 | -1.1 [-6.8, +4.6] | +5.7 [+0.0, +12.1] | +1.9 [-5.4, +9.4] | +1.6 [-2.4, +6.0] | +7.3 [+3.0, +12.0] | +5.2 [+0.3, +10.1] |

Order invariance of the LLM similarity (n=262): argmax agreement 0.737, median Spearman of transferred predictions 0.700, of similarity matrices 0.866. LLM vs rule similarity: median Spearman 0.803, same choice 0.687.

### Role D — design parse, all_ref (310)

| arm | acc (n=310) | util | acc True (n=157) | acc False (n=153) | Δacc vs design centre, prior tiebreak (no LLM structure) | Δacc vs DSD (published) | Δutil vs design centre, prior tiebreak (no LLM structure) | Δutil vs DSD (published) |
|---|---|---|---|---|---|---|---|---|
| LLM value (no precedents) | 0.326 | 0.729 | 0.389 | 0.261 | -9.0 [-14.2, -3.6] | -7.4 [-11.2, -3.6] | -3.2 [-7.0, +0.4] | -3.0 [-5.6, -0.5] |
| LLM value (precedents in prompt) | 0.319 | 0.752 | 0.414 | 0.222 | -9.7 [-16.8, -2.4] | -8.1 [-14.7, -1.6] | -0.8 [-4.8, +3.2] | -0.6 [-4.7, +3.4] |
| design centre, prior tiebreak (no LLM structure) | 0.416 | 0.761 | 0.573 | 0.255 | — | +1.6 [-2.3, +5.6] | — | +0.2 [-2.4, +3.0] |
| DSD (published) | 0.400 | 0.759 | 0.522 | 0.275 | -1.6 [-5.6, +2.3] | — | -0.2 [-3.0, +2.4] | — |
| LLM base row (else centre) | 0.410 | 0.772 | 0.554 | 0.261 | -0.6 [-5.4, +4.2] | +1.0 [-4.1, +6.0] | +1.2 [-2.1, +4.5] | +1.4 [-2.0, +4.8] |
| LLM base row, 1 order | 0.416 | 0.776 | 0.567 | 0.261 | +0.0 [-4.5, +4.8] | +1.6 [-3.2, +6.6] | +1.5 [-1.7, +4.9] | +1.7 [-1.6, +5.2] |
| LLM base row, consistent across orders | 0.435 | 0.782 | 0.605 | 0.261 | +1.9 [-1.1, +5.3] | +3.5 [-0.3, +7.8] | +2.1 [+0.3, +4.2] | +2.3 [-0.1, +5.0] |
| centre; LLM base row breaks ties | 0.413 | 0.761 | 0.573 | 0.248 | -0.3 [-3.4, +2.6] | +1.3 [-3.6, +6.2] | +0.0 [-2.0, +2.2] | +0.2 [-3.2, +3.9] |
| centre; consistent LLM base row breaks ties | 0.426 | 0.769 | 0.573 | 0.275 | +1.0 [-1.2, +3.0] | +2.6 [-1.7, +6.9] | +0.8 [-0.0, +1.8] | +1.0 [-1.9, +3.9] |
| centre over non-control rows (LLM controls) | 0.416 | 0.763 | 0.580 | 0.248 | +0.0 [-1.3, +1.3] | +1.6 [-2.0, +5.2] | +0.2 [-0.1, +0.7] | +0.5 [-2.2, +3.1] |
| oracle among tied centre candidates | 0.619 | 0.882 | 0.573 | 0.667 | +20.3 [+15.8, +25.2] | +21.9 [+15.8, +28.0] | +12.1 [+8.9, +15.4] | +12.3 [+8.5, +16.4] |

LLM gives a base row on 0.894 of questions; on unique-centre questions it equals the design centre 0.764 (n=157); on non-unique questions it falls in the tied set 0.758. Order invariance of the base row: 0.610 (n=310).

### Role D — design parse, all (549) (stateless prior available for 162 questions; elsewhere ties break by lowest index for every arm)

| arm | acc (n=549) | util | acc True (n=247) | acc False (n=302) | Δacc vs design centre, prior tiebreak (no LLM structure) | Δacc vs DSD (published) | Δutil vs design centre, prior tiebreak (no LLM structure) | Δutil vs DSD (published) |
|---|---|---|---|---|---|---|---|---|
| LLM value (no precedents) | 0.257 | 0.608 | 0.279 | 0.238 | -8.9 [-13.1, -4.7] | -9.7 [-13.7, -5.7] | -6.8 [-9.7, -3.9] | -7.5 [-10.2, -4.8] |
| design centre, prior tiebreak (no LLM structure) | 0.346 | 0.676 | 0.474 | 0.242 | — | -0.7 [-2.3, +0.7] | — | -0.7 [-1.9, +0.4] |
| DSD (published) | 0.353 | 0.683 | 0.486 | 0.245 | +0.7 [-0.7, +2.3] | — | +0.7 [-0.4, +1.9] | — |
| LLM base row (else centre) | 0.361 | 0.711 | 0.498 | 0.248 | +1.5 [-1.8, +4.5] | +0.7 [-2.3, +3.7] | +3.5 [+1.2, +5.7] | +2.8 [+0.7, +4.9] |
| LLM base row, 1 order | 0.359 | 0.701 | 0.490 | 0.252 | +1.3 [-1.7, +4.1] | +0.5 [-2.4, +3.3] | +2.4 [+0.4, +4.5] | +1.7 [-0.3, +3.7] |
| LLM base row, consistent across orders | 0.364 | 0.691 | 0.502 | 0.252 | +1.8 [-0.2, +3.8] | +1.1 [-1.5, +3.5] | +1.4 [+0.1, +2.8] | +0.7 [-0.9, +2.3] |
| centre; LLM base row breaks ties | 0.350 | 0.691 | 0.474 | 0.248 | +0.4 [-1.5, +2.2] | -0.4 [-2.8, +2.0] | +1.5 [+0.3, +2.8] | +0.8 [-0.9, +2.5] |
| centre; consistent LLM base row breaks ties | 0.346 | 0.680 | 0.474 | 0.242 | +0.0 [-1.3, +1.2] | -0.7 [-2.7, +1.1] | +0.3 [-0.3, +1.1] | -0.4 [-1.7, +1.0] |
| centre over non-control rows (LLM controls) | 0.355 | 0.683 | 0.490 | 0.245 | +0.9 [-0.4, +2.2] | +0.2 [-1.7, +2.0] | +0.6 [-0.3, +1.6] | -0.1 [-1.5, +1.4] |
| oracle among tied centre candidates | 0.608 | 0.845 | 0.474 | 0.719 | +26.2 [+22.1, +30.3] | +25.5 [+21.1, +29.6] | +16.9 [+13.9, +19.6] | +16.2 [+13.1, +19.1] |

LLM gives a base row on 0.871 of questions; on unique-centre questions it equals the design centre 0.751 (n=237); on non-unique questions it falls in the tied set 0.763. Order invariance of the base row: 0.608 (n=549).

### Role I — identity resolution, single_ref (850 parsed)

questions with a proposed merge: 144; with a changed candidate cell after the InChIKey gate: 50; rule decision changed: 17; DSD decision changed: 13

| arm | acc (n=850) | util | Δacc vs rule, parser identities | Δacc vs DSD, parser | Δutil vs rule, parser identities | Δutil vs DSD, parser |
|---|---|---|---|---|---|---|
| LLM value | 0.436 | 0.722 | -18.4 [-22.8, -13.9] | -19.3 [-24.2, -14.4] | -10.4 [-13.2, -7.5] | -11.5 [-14.6, -8.3] |
| rule, raw strings | 0.627 | 0.828 | +0.7 [-0.2, +1.7] | -0.2 [-2.4, +1.7] | +0.2 [-0.1, +0.5] | -0.9 [-2.2, +0.3] |
| rule, parser identities | 0.620 | 0.826 | — | -0.9 [-3.0, +0.9] | — | -1.1 [-2.4, +0.1] |
| rule, parser + LLM merges (gated) | 0.620 | 0.826 | +0.0 [-1.0, +0.9] | -0.9 [-3.1, +1.1] | +0.0 [-0.5, +0.4] | -1.1 [-2.4, +0.2] |
| rule, parser + LLM merges (no gate) | 0.611 | 0.820 | -0.9 [-2.1, +0.1] | -1.9 [-4.0, +0.1] | -0.6 [-1.5, +0.2] | -1.7 [-3.1, -0.4] |
| DSD, raw strings | 0.636 | 0.838 | +1.6 [-0.4, +3.9] | +0.7 [+0.0, +1.5] | +1.2 [-0.0, +2.5] | +0.1 [-0.2, +0.3] |
| DSD, parser | 0.629 | 0.837 | +0.9 [-0.9, +3.0] | — | +1.1 [-0.1, +2.4] | — |
| DSD, parser + LLM merges (gated) | 0.629 | 0.837 | +0.9 [-1.0, +3.2] | +0.0 [-0.8, +0.8] | +1.1 [-0.2, +2.5] | +0.0 [-0.3, +0.4] |
| DSD, parser + LLM merges (no gate) | 0.626 | 0.836 | +0.6 [-1.4, +2.9] | -0.4 [-1.3, +0.5] | +1.0 [-0.3, +2.4] | -0.1 [-0.5, +0.4] |

### Role I — identity resolution, all_ref (310 parsed)

questions with a proposed merge: 185; with a changed candidate cell after the InChIKey gate: 119; rule decision changed: 23; DSD decision changed: 14

| arm | acc (n=310) | util | Δacc vs rule, parser identities | Δacc vs DSD, parser | Δutil vs rule, parser identities | Δutil vs DSD, parser |
|---|---|---|---|---|---|---|
| LLM value | 0.326 | 0.729 | -9.0 [-14.2, -3.6] | -7.4 [-11.2, -3.6] | -3.2 [-7.0, +0.4] | -3.0 [-5.6, -0.5] |
| rule, raw strings | 0.413 | 0.754 | -0.3 [-2.2, +1.5] | +1.3 [-2.9, +5.6] | -0.6 [-2.5, +1.2] | -0.4 [-3.4, +2.7] |
| rule, parser identities | 0.416 | 0.761 | — | +1.6 [-2.3, +5.6] | — | +0.2 [-2.4, +3.0] |
| rule, parser + LLM merges (gated) | 0.397 | 0.761 | -1.9 [-3.9, +0.0] | -0.3 [-4.2, +3.7] | +0.0 [-1.6, +1.7] | +0.2 [-2.4, +2.7] |
| rule, parser + LLM merges (no gate) | 0.394 | 0.760 | -2.3 [-4.6, +0.0] | -0.6 [-5.0, +3.3] | -0.0 [-2.1, +2.0] | +0.2 [-2.6, +2.8] |
| DSD, raw strings | 0.406 | 0.760 | -1.0 [-5.2, +3.2] | +0.6 [-0.9, +2.2] | -0.0 [-2.9, +2.9] | +0.2 [-0.7, +1.1] |
| DSD, parser | 0.400 | 0.759 | -1.6 [-5.6, +2.3] | — | -0.2 [-3.0, +2.4] | — |
| DSD, parser + LLM merges (gated) | 0.384 | 0.757 | -3.2 [-7.5, +1.0] | -1.6 [-3.3, +0.0] | -0.4 [-3.3, +2.4] | -0.1 [-1.0, +0.8] |
| DSD, parser + LLM merges (no gate) | 0.387 | 0.759 | -2.9 [-7.2, +1.3] | -1.3 [-3.1, +0.3] | -0.2 [-3.2, +2.6] | +0.0 [-1.0, +1.1] |

### Role I — identity resolution, all (549 parsed)

questions with a proposed merge: 296; with a changed candidate cell after the InChIKey gate: 177; rule decision changed: 48; DSD decision changed: 42

| arm | acc (n=549) | util | Δacc vs rule, parser identities | Δacc vs DSD, parser | Δutil vs rule, parser identities | Δutil vs DSD, parser |
|---|---|---|---|---|---|---|
| LLM value | 0.257 | 0.608 | -8.9 [-13.1, -4.7] | -9.7 [-13.7, -5.7] | -6.8 [-9.7, -3.9] | -7.5 [-10.2, -4.8] |
| rule, raw strings | 0.339 | 0.674 | -0.7 [-2.1, +0.5] | -1.5 [-3.5, +0.4] | -0.2 [-1.3, +0.8] | -0.9 [-2.5, +0.5] |
| rule, parser identities | 0.346 | 0.676 | — | -0.7 [-2.3, +0.7] | — | -0.7 [-1.9, +0.4] |
| rule, parser + LLM merges (gated) | 0.341 | 0.675 | -0.5 [-2.2, +0.9] | -1.3 [-3.6, +0.9] | -0.1 [-1.3, +1.1] | -0.8 [-2.4, +0.6] |
| rule, parser + LLM merges (no gate) | 0.341 | 0.679 | -0.5 [-2.4, +1.1] | -1.3 [-3.8, +1.1] | +0.2 [-1.2, +1.6] | -0.5 [-2.2, +1.1] |
| DSD, raw strings | 0.346 | 0.681 | +0.0 [-1.9, +2.0] | -0.7 [-2.0, +0.4] | +0.5 [-1.1, +2.1] | -0.2 [-1.2, +0.7] |
| DSD, parser | 0.353 | 0.683 | +0.7 [-0.7, +2.3] | — | +0.7 [-0.4, +1.9] | — |
| DSD, parser + LLM merges (gated) | 0.348 | 0.683 | +0.2 [-1.8, +2.1] | -0.5 [-2.2, +1.0] | +0.7 [-0.8, +2.3] | -0.0 [-1.1, +1.1] |
| DSD, parser + LLM merges (no gate) | 0.346 | 0.685 | +0.0 [-2.1, +2.1] | -0.7 [-2.6, +0.9] | +0.8 [-0.8, +2.5] | +0.1 [-1.1, +1.4] |

## Backbone glm-4.5-air

### Role S — similarity-structured transfer, single_ref (850). LLM called on the 262 fallback questions only.

Full subset (questions where the LLM structural call was parsed, plus the 588 rule-defined questions):

| arm | acc (n=823) | util | acc defined (n=588) | acc no_match (n=170) | acc margin (n=48) | acc all_match (n=17) | Δacc vs DSD (published: LLM-value fallback) | Δacc vs DSD + rule similarity transfer (LLM removed) | Δacc vs harness, no LLM structure (prior fallback) | Δutil vs DSD (published: LLM-value fallback) | Δutil vs DSD + rule similarity transfer (LLM removed) | Δutil vs harness, no LLM structure (prior fallback) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LLM value (precedents in prompt) | 0.439 | 0.728 | 0.439 | 0.429 | 0.417 | 0.588 | -20.0 [-25.3, -15.3] | -19.4 [-24.7, -14.5] | -20.5 [-25.9, -15.5] | -10.9 [-14.1, -7.9] | -10.8 [-14.1, -7.5] | -11.1 [-14.4, -7.7] |
| harness, no LLM structure (prior fallback) | 0.644 | 0.839 | 0.719 | 0.424 | 0.542 | 0.529 | +0.5 [-1.6, +2.6] | +1.1 [-0.9, +3.0] | — | +0.2 [-1.2, +1.6] | +0.3 [-1.0, +1.6] | — |
| DSD (published: LLM-value fallback) | 0.639 | 0.837 | 0.719 | 0.429 | 0.417 | 0.588 | — | +0.6 [-1.4, +2.8] | -0.5 [-2.6, +1.6] | — | +0.1 [-1.2, +1.5] | -0.2 [-1.6, +1.2] |
| DSD + rule similarity transfer (LLM removed) | 0.633 | 0.836 | 0.719 | 0.412 | 0.396 | 0.529 | -0.6 [-2.8, +1.4] | — | -1.1 [-3.0, +0.9] | -0.1 [-1.5, +1.2] | — | -0.3 [-1.6, +1.0] |
| DSD + LLM similarity transfer (2 orders avg) | 0.620 | 0.832 | 0.719 | 0.341 | 0.417 | 0.529 | -1.9 [-4.0, +0.1] | -1.3 [-3.0, +0.3] | -2.4 [-4.2, -0.7] | -0.5 [-1.9, +0.9] | -0.4 [-1.8, +0.9] | -0.7 [-1.9, +0.6] |
| DSD + LLM similarity (1 order) | 0.623 | 0.835 | 0.719 | 0.341 | 0.479 | 0.529 | -1.6 [-3.7, +0.4] | -1.0 [-2.7, +0.8] | -2.1 [-3.8, -0.4] | -0.2 [-1.6, +1.2] | -0.1 [-1.4, +1.3] | -0.4 [-1.6, +0.9] |
| DSD + LLM similarity, consistency-gated | 0.635 | 0.834 | 0.719 | 0.406 | 0.479 | 0.471 | -0.4 [-2.3, +1.7] | +0.2 [-1.7, +2.2] | -0.9 [-2.1, +0.3] | -0.3 [-1.7, +1.1] | -0.1 [-1.5, +1.2] | -0.4 [-1.2, +0.4] |
| DSD + LLM nearest-to-best | 0.633 | 0.847 | 0.719 | 0.424 | 0.333 | 0.588 | -0.6 [-2.6, +1.4] | +0.0 [-1.9, +2.1] | -1.1 [-2.9, +0.8] | +1.0 [-0.5, +2.4] | +1.1 [-0.3, +2.6] | +0.8 [-0.5, +2.1] |

Fallback strata only (n=262):

| arm | acc (n=235) | util | Δacc vs DSD (published: LLM-value fallback) | Δacc vs DSD + rule similarity transfer (LLM removed) | Δacc vs harness, no LLM structure (prior fallback) | Δutil vs DSD (published: LLM-value fallback) | Δutil vs DSD + rule similarity transfer (LLM removed) | Δutil vs harness, no LLM structure (prior fallback) |
|---|---|---|---|---|---|---|---|---|
| LLM value (precedents in prompt) | 0.438 | 0.688 | +0.0 [+0.0, +0.0] | +2.1 [-4.9, +10.0] | -1.7 [-9.2, +5.8] | +0.0 [+0.0, +0.0] | +0.4 [-4.3, +5.5] | -0.7 [-5.9, +4.5] |
| harness, no LLM structure (prior fallback) | 0.455 | 0.695 | +1.7 [-5.8, +9.2] | +3.8 [-2.8, +11.0] | — | +0.7 [-4.5, +5.9] | +1.0 [-3.5, +5.9] | — |
| DSD (published: LLM-value fallback) | 0.438 | 0.688 | — | +2.1 [-4.9, +10.0] | -1.7 [-9.2, +5.8] | — | +0.4 [-4.3, +5.5] | -0.7 [-5.9, +4.5] |
| DSD + rule similarity transfer (LLM removed) | 0.417 | 0.684 | -2.1 [-10.0, +4.9] | — | -3.8 [-11.0, +2.8] | -0.4 [-5.5, +4.3] | — | -1.0 [-5.9, +3.5] |
| DSD + LLM similarity transfer (2 orders avg) | 0.370 | 0.670 | -6.8 [-14.0, +0.8] | -4.7 [-10.4, +1.8] | -8.5 [-15.0, -2.1] | -1.8 [-6.5, +3.2] | -1.4 [-6.3, +3.7] | -2.5 [-7.0, +2.1] |
| DSD + LLM similarity (1 order) | 0.383 | 0.681 | -5.5 [-12.9, +1.8] | -3.4 [-9.8, +3.8] | -7.2 [-13.5, -1.2] | -0.7 [-5.6, +4.4] | -0.4 [-5.3, +4.8] | -1.4 [-6.2, +3.2] |
| DSD + LLM similarity, consistency-gated | 0.426 | 0.679 | -1.3 [-8.4, +6.0] | +0.9 [-5.5, +8.1] | -3.0 [-7.1, +1.0] | -0.9 [-6.0, +4.0] | -0.5 [-5.2, +4.2] | -1.6 [-4.3, +1.5] |
| DSD + LLM nearest-to-best | 0.417 | 0.722 | -2.1 [-9.8, +4.8] | +0.0 [-7.1, +7.7] | -3.8 [-10.4, +2.7] | +3.4 [-1.9, +8.5] | +3.7 [-1.2, +9.4] | +2.7 [-1.7, +7.5] |

Order invariance of the LLM similarity (n=235): argmax agreement 0.634, median Spearman of transferred predictions 0.069, of similarity matrices 0.627. LLM vs rule similarity: median Spearman 0.634, same choice 0.630.

## Spend on rx_* calls (from the cache's cost column)

- glm-4.5-air: 444 calls, $0.051 ≈ ¥0.37
- glm-4.7: 3895 calls, $1.416 ≈ ¥10.19

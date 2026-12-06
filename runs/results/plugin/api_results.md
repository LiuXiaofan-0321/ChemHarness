# Plug-in experiment, secondary API arms (A1 vs A2 by generation)

| backbone | population | n | A1 % | A2 % | A2 - A1 points [95% CI] (p) |
|---|---|---|---|---|---|
| glm-4.7 | rxnopt_test | 817 | 54.9 | 56.1 | +1.2 [-2.4, +4.9] (0.511) |
| glm-4.7 | heldout_Z | 420 | 34.0 | 38.6 | +4.7 [+0.2, +9.2] (0.038) |
| gpt-6-luna | rxnopt_test | 817 | 48.2 | 56.6 | +8.4 [+3.4, +13.5] (0.001) |
| gpt-6-luna | heldout_Z | 420 | 34.4 | 39.2 | +4.7 [+0.2, +9.2] (0.045) |

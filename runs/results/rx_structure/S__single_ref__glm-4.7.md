### S__single_ref__glm-4.7: questions with a parsed structural answer  (n=262)

| arm | all_match (n=23) | margin (n=49) | no_match (n=190) | full acc | full util |
|---|---|---|---|---|---|
| prior | 0.478 | 0.347 | 0.400 | 0.397 | 0.668 |
| refs | 0.565 | 0.347 | 0.432 | 0.427 | 0.704 |
| rule_only | 0.478 | 0.347 | 0.400 | 0.397 | 0.668 |
| dsd | 0.565 | 0.347 | 0.432 | 0.427 | 0.704 |
| dsd_srule | 0.478 | 0.265 | 0.368 | 0.359 | 0.647 |
| dsd_s | 0.522 | 0.286 | 0.342 | 0.347 | 0.670 |
| dsd_s0 | 0.522 | 0.306 | 0.358 | 0.363 | 0.649 |
| dsd_scons | 0.522 | 0.286 | 0.374 | 0.370 | 0.646 |
| dsd_nb | 0.609 | 0.265 | 0.432 | 0.416 | 0.720 |
| srule_all | 0.478 | 0.265 | 0.368 | 0.359 | 0.647 |
| s_all | 0.522 | 0.286 | 0.342 | 0.347 | 0.670 |

parsed: 262/850 questions; orders parsed per q: 0.62

Paired paper-clustered 95% CI, accuracy points (full, n=262):
  dsd_s - dsd: acc -8.0 [-14.3, -2.4]   util -3.4 [-8.1, +1.1]
  dsd_s - rule_only: acc -5.0 [-11.4, +1.3]   util +0.2 [-4.7, +4.8]
  dsd_s - dsd_srule: acc -1.1 [-5.8, +3.5]   util +2.3 [-1.1, +6.0]
  dsd_s - refs: acc -8.0 [-14.3, -2.4]   util -3.4 [-8.1, +1.1]
  dsd_srule - rule_only: acc -3.8 [-9.8, +1.9]   util -2.1 [-7.1, +2.4]
  dsd_scons - dsd: acc -5.7 [-12.0, +0.0]   util -5.8 [-10.4, -1.5]
  dsd_nb - dsd: acc -1.1 [-6.8, +4.6]   util +1.6 [-2.4, +6.0]
  s_all - dsd: acc -8.0 [-14.3, -2.4]   util -3.4 [-8.1, +1.1]
  dsd_s0 - dsd: acc -6.5 [-13.7, -0.4]   util -5.4 [-10.4, -0.8]

Paired paper-clustered 95% CI, accuracy points (no_match, n=190):
  dsd_s - dsd: acc -8.9 [-16.8, -1.1]   util -3.6 [-9.7, +2.5]
  dsd_s - rule_only: acc -5.8 [-13.6, +2.1]   util +0.4 [-5.6, +6.6]
  dsd_s - dsd_srule: acc -2.6 [-8.4, +3.4]   util +2.8 [-1.8, +7.3]
  dsd_s - refs: acc -8.9 [-16.8, -1.1]   util -3.6 [-9.7, +2.5]
  dsd_srule - rule_only: acc -3.2 [-10.5, +4.0]   util -2.3 [-8.3, +3.6]
  dsd_scons - dsd: acc -5.8 [-13.9, +2.0]   util -6.5 [-12.6, -0.9]
  dsd_nb - dsd: acc +0.0 [-7.0, +6.8]   util +3.6 [-1.4, +8.8]
  s_all - dsd: acc -8.9 [-16.8, -1.1]   util -3.6 [-9.7, +2.5]
  dsd_s0 - dsd: acc -7.4 [-16.2, +1.0]   util -6.0 [-12.6, +0.1]

Order invariance (n=262): argmax agreement 0.737; median rho of predictions 0.700; median rho of similarity matrices 0.866
LLM vs rule similarity: median rho 0.803; argmax agreement 0.687

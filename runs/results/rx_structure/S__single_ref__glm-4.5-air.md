### S__single_ref__glm-4.5-air: questions with a parsed structural answer  (n=235)

| arm | all_match (n=17) | margin (n=48) | no_match (n=170) | full acc | full util |
|---|---|---|---|---|---|
| prior | 0.529 | 0.542 | 0.424 | 0.455 | 0.695 |
| refs | 0.588 | 0.417 | 0.429 | 0.438 | 0.688 |
| rule_only | 0.529 | 0.542 | 0.424 | 0.455 | 0.695 |
| dsd | 0.588 | 0.417 | 0.429 | 0.438 | 0.688 |
| dsd_srule | 0.529 | 0.396 | 0.412 | 0.417 | 0.684 |
| dsd_s | 0.529 | 0.417 | 0.341 | 0.370 | 0.670 |
| dsd_s0 | 0.529 | 0.479 | 0.341 | 0.383 | 0.681 |
| dsd_scons | 0.471 | 0.479 | 0.406 | 0.426 | 0.679 |
| dsd_nb | 0.588 | 0.333 | 0.424 | 0.417 | 0.722 |
| srule_all | 0.529 | 0.396 | 0.412 | 0.417 | 0.684 |
| s_all | 0.529 | 0.417 | 0.341 | 0.370 | 0.670 |

parsed: 235/850 questions; orders parsed per q: 0.55

Paired paper-clustered 95% CI, accuracy points (full, n=235):
  dsd_s - dsd: acc -6.8 [-14.0, +0.8]   util -1.8 [-6.5, +3.2]
  dsd_s - rule_only: acc -8.5 [-15.0, -2.1]   util -2.5 [-7.0, +2.1]
  dsd_s - dsd_srule: acc -4.7 [-10.4, +1.8]   util -1.4 [-6.3, +3.7]
  dsd_s - refs: acc -6.8 [-14.0, +0.8]   util -1.8 [-6.5, +3.2]
  dsd_srule - rule_only: acc -3.8 [-11.0, +2.8]   util -1.0 [-5.9, +3.5]
  dsd_scons - dsd: acc -1.3 [-8.4, +6.0]   util -0.9 [-6.0, +4.0]
  dsd_nb - dsd: acc -2.1 [-9.8, +4.8]   util +3.4 [-1.9, +8.5]
  s_all - dsd: acc -6.8 [-14.0, +0.8]   util -1.8 [-6.5, +3.2]
  dsd_s0 - dsd: acc -5.5 [-12.9, +1.8]   util -0.7 [-5.6, +4.4]

Paired paper-clustered 95% CI, accuracy points (no_match, n=170):
  dsd_s - dsd: acc -8.8 [-17.6, +0.6]   util -4.0 [-10.4, +2.4]
  dsd_s - rule_only: acc -8.2 [-15.6, -0.6]   util -2.4 [-8.0, +3.8]
  dsd_s - dsd_srule: acc -7.1 [-13.8, +0.0]   util -2.5 [-9.3, +3.8]
  dsd_s - refs: acc -8.8 [-17.6, +0.6]   util -4.0 [-10.4, +2.4]
  dsd_srule - rule_only: acc -1.2 [-9.0, +6.5]   util +0.1 [-5.8, +6.1]
  dsd_scons - dsd: acc -2.4 [-10.7, +6.0]   util -2.7 [-8.9, +3.2]
  dsd_nb - dsd: acc -0.6 [-9.9, +8.3]   util +5.3 [-1.6, +11.8]
  s_all - dsd: acc -8.8 [-17.6, +0.6]   util -4.0 [-10.4, +2.4]
  dsd_s0 - dsd: acc -8.8 [-16.8, -0.6]   util -3.5 [-9.2, +2.6]

Order invariance (n=235): argmax agreement 0.634; median rho of predictions 0.069; median rho of similarity matrices 0.627
LLM vs rule similarity: median rho 0.634; argmax agreement 0.630

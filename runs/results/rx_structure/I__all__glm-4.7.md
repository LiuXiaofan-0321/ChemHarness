### I__all__glm-4.7: LLM identity merges on top of the parser (n=549, parsed 549)

questions with >=1 proposed merge group: 296; with a changed candidate cell (gated): 177; rule decision changed: 48; DSD decision changed: 42

| arm | acc | util |
|---|---|---|
| prior | 0.257 | 0.608 |
| rule_raw | 0.339 | 0.674 |
| rule | 0.346 | 0.676 |
| rule_llm | 0.341 | 0.675 |
| rule_llm_nogate | 0.341 | 0.679 |
| dsd_raw | 0.346 | 0.681 |
| dsd | 0.353 | 0.683 |
| dsd_llm | 0.348 | 0.683 |
| dsd_llm_nogate | 0.346 | 0.685 |

Paired paper-clustered 95% CI (accuracy points / utility points):
  rule_llm - rule: acc -0.5 [-2.2, +0.9]  util -0.1 [-1.3, +1.1]
  dsd_llm - dsd: acc -0.5 [-2.2, +1.0]  util -0.0 [-1.1, +1.1]
  rule_llm_nogate - rule: acc -0.5 [-2.4, +1.1]  util +0.2 [-1.2, +1.6]
  dsd_llm_nogate - dsd: acc -0.7 [-2.6, +0.9]  util +0.1 [-1.1, +1.4]
  rule - rule_raw: acc +0.7 [-0.5, +2.1]  util +0.2 [-0.8, +1.3]
  dsd - dsd_raw: acc +0.7 [-0.4, +2.0]  util +0.2 [-0.7, +1.2]

On the 42 questions where the DSD decision changed: dsd 0.333 -> dsd_llm 0.262; rule 0.310 -> rule_llm 0.262

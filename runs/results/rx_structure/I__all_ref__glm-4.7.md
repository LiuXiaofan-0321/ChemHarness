### I__all_ref__glm-4.7: LLM identity merges on top of the parser (n=310, parsed 310)

questions with >=1 proposed merge group: 185; with a changed candidate cell (gated): 119; rule decision changed: 23; DSD decision changed: 14

| arm | acc | util |
|---|---|---|
| prior | 0.326 | 0.729 |
| rule_raw | 0.413 | 0.754 |
| rule | 0.416 | 0.761 |
| rule_llm | 0.397 | 0.761 |
| rule_llm_nogate | 0.394 | 0.760 |
| dsd_raw | 0.406 | 0.760 |
| dsd | 0.400 | 0.759 |
| dsd_llm | 0.384 | 0.757 |
| dsd_llm_nogate | 0.387 | 0.759 |

Paired paper-clustered 95% CI (accuracy points / utility points):
  rule_llm - rule: acc -1.9 [-3.9, +0.0]  util +0.0 [-1.6, +1.7]
  dsd_llm - dsd: acc -1.6 [-3.3, +0.0]  util -0.1 [-1.0, +0.8]
  rule_llm_nogate - rule: acc -2.3 [-4.6, +0.0]  util -0.0 [-2.1, +2.0]
  dsd_llm_nogate - dsd: acc -1.3 [-3.1, +0.3]  util +0.0 [-1.0, +1.1]
  rule - rule_raw: acc +0.3 [-1.5, +2.2]  util +0.6 [-1.2, +2.5]
  dsd - dsd_raw: acc -0.6 [-2.2, +0.9]  util -0.2 [-1.1, +0.7]

On the 14 questions where the DSD decision changed: dsd 0.500 -> dsd_llm 0.143; rule 0.500 -> rule_llm 0.143

### I__single_ref__glm-4.7: LLM identity merges on top of the parser (n=850, parsed 850)

questions with >=1 proposed merge group: 144; with a changed candidate cell (gated): 50; rule decision changed: 17; DSD decision changed: 13

| arm | acc | util |
|---|---|---|
| prior | 0.436 | 0.722 |
| rule_raw | 0.627 | 0.828 |
| rule | 0.620 | 0.826 |
| rule_llm | 0.620 | 0.826 |
| rule_llm_nogate | 0.611 | 0.820 |
| dsd_raw | 0.636 | 0.838 |
| dsd | 0.629 | 0.837 |
| dsd_llm | 0.629 | 0.837 |
| dsd_llm_nogate | 0.626 | 0.836 |

Paired paper-clustered 95% CI (accuracy points / utility points):
  rule_llm - rule: acc +0.0 [-1.0, +0.9]  util +0.0 [-0.5, +0.4]
  dsd_llm - dsd: acc +0.0 [-0.8, +0.8]  util +0.0 [-0.3, +0.4]
  rule_llm_nogate - rule: acc -0.9 [-2.1, +0.1]  util -0.6 [-1.5, +0.2]
  dsd_llm_nogate - dsd: acc -0.4 [-1.3, +0.5]  util -0.1 [-0.5, +0.4]
  rule - rule_raw: acc -0.7 [-1.7, +0.2]  util -0.2 [-0.5, +0.1]
  dsd - dsd_raw: acc -0.7 [-1.5, +0.0]  util -0.1 [-0.3, +0.2]

On the 13 questions where the DSD decision changed: dsd 0.462 -> dsd_llm 0.462; rule 0.462 -> rule_llm 0.462
rule status parser: Counter({'level_transfer': 588, 'fallback': 262}); with LLM merges: Counter({'level_transfer': 568, 'fallback': 282})

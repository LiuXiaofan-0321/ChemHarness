### D__all_ref__glm-4.7: questions with a parsed structural answer  (n=310)

| arm | False (n=153) | True (n=157) | full acc | full util |
|---|---|---|---|---|
| prior | 0.261 | 0.389 | 0.326 | 0.729 |
| refs | 0.222 | 0.414 | 0.319 | 0.752 |
| centre | 0.255 | 0.573 | 0.416 | 0.761 |
| dsd | 0.275 | 0.522 | 0.400 | 0.759 |
| base | 0.261 | 0.554 | 0.410 | 0.772 |
| base0 | 0.261 | 0.567 | 0.416 | 0.776 |
| cons | 0.261 | 0.605 | 0.435 | 0.782 |
| tie | 0.248 | 0.573 | 0.413 | 0.761 |
| tiecons | 0.275 | 0.573 | 0.426 | 0.769 |
| noctrl | 0.248 | 0.580 | 0.416 | 0.763 |
| oracle_tied | 0.667 | 0.573 | 0.619 | 0.882 |

parsed: 310/310 questions; orders parsed per q: 2.00
  base - centre (full, n=310): acc -0.6 [-5.4, +4.2]  util +1.2 [-2.1, +4.5]
  base - centre (non-unique, n=153): acc +0.7 [-6.3, +7.5]  util +2.4 [-3.4, +7.9]
  base - dsd (full, n=310): acc +1.0 [-4.1, +6.0]  util +1.4 [-2.0, +4.8]
  base - dsd (non-unique, n=153): acc -1.3 [-8.4, +6.4]  util +1.1 [-4.5, +6.4]
  base - prior (full, n=310): acc +8.4 [+3.1, +13.7]  util +4.3 [+0.7, +8.0]
  base - prior (non-unique, n=153): acc +0.0 [-7.0, +7.4]  util +1.9 [-3.8, +7.4]
  cons - centre (full, n=310): acc +1.9 [-1.1, +5.3]  util +2.1 [+0.3, +4.2]
  cons - centre (non-unique, n=153): acc +0.7 [-4.7, +5.8]  util +1.9 [-1.3, +5.1]
  tie - centre (full, n=310): acc -0.3 [-3.4, +2.6]  util +0.0 [-2.0, +2.2]
  tie - centre (non-unique, n=153): acc -0.7 [-6.6, +5.0]  util +0.0 [-4.3, +4.1]
  tiecons - centre (full, n=310): acc +1.0 [-1.2, +3.0]  util +0.8 [-0.0, +1.8]
  tiecons - centre (non-unique, n=153): acc +2.0 [-2.2, +6.2]  util +1.6 [+0.1, +3.4]
  noctrl - centre (full, n=310): acc +0.0 [-1.3, +1.3]  util +0.2 [-0.1, +0.7]
  noctrl - centre (non-unique, n=153): acc -0.7 [-2.1, +0.0]  util +0.1 [-0.1, +0.3]
  base0 - centre (full, n=310): acc +0.0 [-4.5, +4.8]  util +1.5 [-1.7, +4.9]
  base0 - centre (non-unique, n=153): acc +0.7 [-6.3, +7.4]  util +2.2 [-3.6, +7.9]
  base - refs (full, n=310): acc +9.0 [+2.7, +15.5]  util +2.0 [-1.7, +5.8]
  base - refs (non-unique, n=153): acc +3.9 [-4.1, +12.8]  util -1.8 [-7.0, +3.8]

LLM base row given: 0.894; on unique-centre questions it equals the centre: 0.764 (n=157)
Order invariance of base row (n=310): 0.610; consistent non-null base: 0.503

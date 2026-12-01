### D__all__glm-4.7: questions with a parsed structural answer  (n=549)

| arm | False (n=302) | True (n=247) | full acc | full util |
|---|---|---|---|---|
| prior | 0.238 | 0.279 | 0.257 | 0.608 |
| refs | 0.238 | 0.279 | 0.257 | 0.608 |
| centre | 0.242 | 0.474 | 0.346 | 0.676 |
| dsd | 0.245 | 0.486 | 0.353 | 0.683 |
| base | 0.248 | 0.498 | 0.361 | 0.711 |
| base0 | 0.252 | 0.490 | 0.359 | 0.701 |
| cons | 0.252 | 0.502 | 0.364 | 0.691 |
| tie | 0.248 | 0.474 | 0.350 | 0.691 |
| tiecons | 0.242 | 0.474 | 0.346 | 0.680 |
| noctrl | 0.245 | 0.490 | 0.355 | 0.683 |
| oracle_tied | 0.719 | 0.474 | 0.608 | 0.845 |

parsed: 549/549 questions; orders parsed per q: 2.00
  base - centre (full, n=549): acc +1.5 [-1.8, +4.5]  util +3.5 [+1.2, +5.7]
  base - centre (non-unique, n=302): acc +0.7 [-3.5, +4.9]  util +4.0 [+0.7, +7.5]
  base - dsd (full, n=549): acc +0.7 [-2.3, +3.7]  util +2.8 [+0.7, +4.9]
  base - dsd (non-unique, n=302): acc +0.3 [-4.0, +4.8]  util +4.1 [+0.8, +7.6]
  base - prior (full, n=549): acc +10.4 [+5.9, +15.0]  util +10.3 [+7.2, +13.5]
  base - prior (non-unique, n=302): acc +1.0 [-3.3, +5.3]  util +5.4 [+2.1, +9.1]
  cons - centre (full, n=549): acc +1.8 [-0.2, +3.8]  util +1.4 [+0.1, +2.8]
  cons - centre (non-unique, n=302): acc +1.0 [-1.8, +3.7]  util +1.1 [-0.7, +2.9]
  tie - centre (full, n=549): acc +0.4 [-1.5, +2.2]  util +1.5 [+0.3, +2.8]
  tie - centre (non-unique, n=302): acc +0.7 [-2.6, +4.1]  util +2.7 [+0.5, +5.2]
  tiecons - centre (full, n=549): acc +0.0 [-1.3, +1.2]  util +0.3 [-0.3, +1.1]
  tiecons - centre (non-unique, n=302): acc +0.0 [-2.4, +2.1]  util +0.6 [-0.6, +2.0]
  noctrl - centre (full, n=549): acc +0.9 [-0.4, +2.2]  util +0.6 [-0.3, +1.6]
  noctrl - centre (non-unique, n=302): acc +0.3 [-1.3, +2.0]  util +0.7 [-0.5, +2.2]
  base0 - centre (full, n=549): acc +1.3 [-1.7, +4.1]  util +2.4 [+0.4, +4.5]
  base0 - centre (non-unique, n=302): acc +1.0 [-3.0, +5.2]  util +2.7 [-0.2, +5.9]
  base - refs (full, n=549): acc +10.4 [+5.9, +15.0]  util +10.3 [+7.2, +13.5]
  base - refs (non-unique, n=302): acc +1.0 [-3.3, +5.3]  util +5.4 [+2.1, +9.1]

LLM base row given: 0.871; on unique-centre questions it equals the centre: 0.751 (n=237)
Order invariance of base row (n=549): 0.608; consistent non-null base: 0.479

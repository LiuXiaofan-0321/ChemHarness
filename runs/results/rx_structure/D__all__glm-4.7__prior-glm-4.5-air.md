### D__all__glm-4.7__prior-glm-4.5-air: questions with a parsed structural answer  (n=549)

| arm | False (n=302) | True (n=247) | full acc | full util |
|---|---|---|---|---|
| prior | 0.235 | 0.259 | 0.246 | 0.623 |
| refs | 0.235 | 0.259 | 0.246 | 0.623 |
| centre | 0.278 | 0.474 | 0.366 | 0.702 |
| dsd | 0.281 | 0.397 | 0.333 | 0.690 |
| base | 0.242 | 0.498 | 0.357 | 0.713 |
| base0 | 0.258 | 0.490 | 0.362 | 0.710 |
| cons | 0.275 | 0.502 | 0.377 | 0.716 |
| tie | 0.258 | 0.474 | 0.355 | 0.700 |
| tiecons | 0.272 | 0.474 | 0.362 | 0.707 |
| noctrl | 0.281 | 0.490 | 0.375 | 0.707 |
| oracle_tied | 0.719 | 0.474 | 0.608 | 0.845 |

parsed: 549/549 questions; orders parsed per q: 2.00
  base - centre (full, n=549): acc -0.9 [-4.6, +2.9]  util +1.1 [-1.5, +3.8]
  base - centre (non-unique, n=302): acc -3.6 [-9.2, +2.4]  util -0.4 [-4.4, +4.1]
  base - dsd (full, n=549): acc +2.4 [-2.0, +6.8]  util +2.3 [-0.7, +5.1]
  base - dsd (non-unique, n=302): acc -4.0 [-9.5, +2.1]  util -1.2 [-5.1, +3.0]
  base - prior (full, n=549): acc +11.1 [+6.0, +16.3]  util +9.0 [+5.2, +12.6]
  base - prior (non-unique, n=302): acc +0.7 [-4.9, +6.7]  util +2.3 [-1.9, +6.9]
  cons - centre (full, n=549): acc +1.1 [-1.2, +3.3]  util +1.4 [+0.1, +2.9]
  cons - centre (non-unique, n=302): acc -0.3 [-3.5, +2.8]  util +1.1 [-0.7, +3.0]
  tie - centre (full, n=549): acc -1.1 [-4.0, +1.8]  util -0.2 [-2.2, +1.8]
  tie - centre (non-unique, n=302): acc -2.0 [-7.0, +3.2]  util -0.4 [-4.0, +3.4]
  tiecons - centre (full, n=549): acc -0.4 [-1.7, +1.0]  util +0.5 [-0.3, +1.4]
  tiecons - centre (non-unique, n=302): acc -0.7 [-3.2, +2.0]  util +0.9 [-0.5, +2.5]
  noctrl - centre (full, n=549): acc +0.9 [-0.2, +1.9]  util +0.5 [-0.2, +1.2]
  noctrl - centre (non-unique, n=302): acc +0.3 [-1.1, +1.9]  util +0.4 [-0.4, +1.3]
  base0 - centre (full, n=549): acc -0.4 [-3.9, +3.1]  util +0.8 [-1.7, +3.3]
  base0 - centre (non-unique, n=302): acc -2.0 [-7.2, +3.5]  util -0.3 [-4.0, +3.7]
  base - refs (full, n=549): acc +11.1 [+6.0, +16.3]  util +9.0 [+5.2, +12.6]
  base - refs (non-unique, n=302): acc +0.7 [-4.9, +6.7]  util +2.3 [-1.9, +6.9]

LLM base row given: 0.871; on unique-centre questions it equals the centre: 0.751 (n=237)
Order invariance of base row (n=549): 0.608; consistent non-null base: 0.479

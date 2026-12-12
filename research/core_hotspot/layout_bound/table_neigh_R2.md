# 이웃 표: tile 9 (가운데 tile), layout `R2.json`

밀도 = 블록 평균 전력 / 면적(W/mm², corr r 0.14 base 8앱 평균). 이웃 = 변을 맞댄 블록, 괄호는 맞댄 길이 mm.

| 블록 | 크기 mm (w×h) | 밀도 | 이웃 (맞댄 길이 mm, 밀도) |
| --- | --- | --- | --- |
| core9_exu_s0 | 1.81×0.69 | 0.77 | llc9 (1.81, 0.19), core9_rest (1.81, 0.21), core9_lsu_s1 (0.69, 0.69), core9_ren (0.69, 0.62) |
| core9_exu_s1 | 2.01×0.62 | 0.77 | llc9 (2.01, 0.19), core5_l2 (1.57, 0.17), core9_lsu_s0 (0.62, 0.69), core10_lsu_s0 (0.62, 0.68), core5_ifu (0.28, 0.45), router5 (0.16, 0.74) |
| core9_ifu | 1.98×0.91 | 0.45 | core9_rest (1.98, 0.21), core13_lsu_s0 (1.70, 0.68), router8 (0.91, 0.71), core9_l2 (0.91, 0.18), core13_exu_s1 (0.28, 0.75) |
| core9_l2 | 1.57×0.91 | 0.18 | core9_rest (1.57, 0.21), core13_exu_s1 (1.57, 0.75), core9_ifu (0.91, 0.45), router9 (0.91, 0.74) |
| core9_lsu_s0 | 1.70×0.62 | 0.69 | core5_ifu (1.70, 0.45), llc9 (1.70, 0.19), core8_exu_s1 (0.62, 0.76), core9_exu_s1 (0.62, 0.77) |
| core9_lsu_s1 | 1.53×0.69 | 0.69 | llc9 (1.53, 0.19), core9_rest (1.53, 0.21), core8_mmu (0.69, 0.93), core9_exu_s0 (0.69, 0.77) |
| core9_mmu | 0.14×0.69 | 0.95 | core9_ren (0.69, 0.62), core10_lsu_s1 (0.69, 0.68), llc9 (0.14, 0.19), core9_rest (0.14, 0.21) |
| core9_ren | 0.23×0.69 | 0.62 | core9_exu_s0 (0.69, 0.77), core9_mmu (0.69, 0.95), llc9 (0.23, 0.19), core9_rest (0.23, 0.21) |
| core9_rest | 3.71×0.66 | 0.21 | core9_ifu (1.98, 0.45), core9_exu_s0 (1.81, 0.77), core9_l2 (1.57, 0.18), core9_lsu_s1 (1.53, 0.69), core8_rest (0.66, 0.20), core10_rest (0.66, 0.20), core9_ren (0.23, 0.62), router9 (0.16, 0.74), core9_mmu (0.14, 0.95) |
| llc9 | 3.71×0.82 | 0.19 | core9_exu_s1 (2.01, 0.77), core9_exu_s0 (1.81, 0.77), core9_lsu_s0 (1.70, 0.69), core9_lsu_s1 (1.53, 0.69), llc8 (0.82, 0.18), llc10 (0.82, 0.19), core9_ren (0.23, 0.62), core9_mmu (0.14, 0.95) |
| router9 | 0.16×0.91 | 0.74 | core9_l2 (0.91, 0.18), core10_ifu (0.91, 0.45), core9_rest (0.16, 0.21), core13_exu_s1 (0.16, 0.75) |

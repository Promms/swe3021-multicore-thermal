# lsu / router hotspot apps

freqmine (lsu hotspot after corrected DCL) and canneal (router hotspot). lsu = core<t>_lsu dynamic x (1-x) on all 16 tiles; router = NoC dynamic x (1-x) (all routers). d = steady / transient peak change (K).

| app | baseline | baseline sp C (blk) | lsu 25 | lsu 50 | router 25 | router 50 |
| --- | --- | --- | --- | --- | --- | --- |
| freqmine | base | 79.03 (c10_lsu) | -3.39 / -3.56 (c10_mmu) | -5.92 / -6.11 (c10_mmu) | -0.00 / +0.00 (c10_lsu) | -0.00 / +0.00 (c10_lsu) |
| freqmine | acc | 76.71 (c10_lsu) | -3.23 / -3.40 (c6_mmu) | -5.69 / -5.87 (c10_mmu) | -0.00 / -0.01 (c10_lsu) | -0.00 / -0.01 (c10_lsu) |
| canneal | base | 60.96 (rt9) | -0.34 / -0.34 (rt9) | -0.68 / -0.68 (rt9) | -0.26 / -0.29 (rt9) | -0.53 / -0.58 (rt9) |
| canneal | acc | 60.55 (rt9) | -0.34 / -0.34 (rt9) | -0.68 / -0.68 (rt9) | -0.26 / -0.29 (rt9) | -0.53 / -0.59 (rt9) |

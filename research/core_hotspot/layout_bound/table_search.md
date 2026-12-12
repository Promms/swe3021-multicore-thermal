# 면적 배분 탐색 (greedy, screening)

한 단계마다 tile당 0.1 mm²를 목적함수(8앱 평균 Δpeak, base 정책)를 가장 많이 낮추는 블록 종류에 준다. 칸: 누적 면적(mm²/tile, tile 면적 13.77 mm² 대비 %)에서의 목적함수 K.

| 탐색 | 0.2 | 0.4 | 0.6 | 0.8 | 1.0 | 1.2 | 1.4 | 1.6 | 1.8 | 2.0 | 2.0에서 배분 (mm²) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| corr r0.14 grow | -0.42 | -0.62 | -0.81 | -0.98 | -1.15 | -1.31 | -1.46 | -1.61 | -1.77 | -1.91 | exu 0.9, lsu 0.6, mmu 0.2, ren 0.1, router 0.2 |
| corr r0.10 grow | -0.33 | -0.52 | -0.68 | -0.85 | -1.00 | -1.15 | -1.28 | -1.41 | -1.54 | -1.68 | exu 0.9, lsu 0.6, mmu 0.2, ren 0.1, router 0.2 |
| corr r0.14 l2+llc에서 | -0.37 | -0.51 | -0.64 | -0.76 | -0.87 | -0.98 | -1.08 | -1.16 | -1.25 | -1.32 | exu 0.9, lsu 0.6, mmu 0.2, ren 0.1, router 0.2 |
| corr r0.14 llc에서 | -0.37 | -0.51 | -0.63 | -0.75 | -0.86 | -0.96 | -1.05 | -1.13 | -1.19 | -1.25 | exu 0.8, lsu 0.7, mmu 0.2, ren 0.2, router 0.1 |
| stock r0.14 grow | -2.51 | -2.90 | -3.19 | -3.53 | -3.81 | -4.05 | -4.27 | -4.47 | -4.65 | -4.85 | exu 1.0, lsu 0.3, mmu 0.3, ren 0.2, router 0.2 |

+1.0 mm² = tile +7.3%, +2.0 mm² = +14.5%. +1.0에서 배분: exu 0.5, lsu 0.3, mmu 0.1, router 0.1 (corr grow).

# 배치 탐색 (screening, corr r0.14 base 정책)

| 탐색 | 나눈 블록 | 최선 목적함수 K | 행(아래→위) |
| --- | --- | --- | --- |
| rows_corr | - | -0.31 | [['lsu', 'l2'], ['llc', 'router'], ['exu', 'mmu', 'ren'], ['ifu', 'rest']] |
| rows_corr_s2 | - | -0.68 | [['lsu', 'ifu'], ['llc'], ['exu'], ['ren', 'l2', 'mmu', 'router'], ['rest']] |
| rows_split_corr | exu,lsu | -0.70 | [['lsu:0', 'lsu:1', 'mmu'], ['llc'], ['exu:0', 'exu:1', 'ren'], ['rest'], ['ifu', 'router', 'l2']] |
| rows_split_corr_s2 | exu,lsu | -0.76 | [['ifu', 'router', 'l2'], ['rest'], ['exu:1', 'exu:0'], ['llc'], ['lsu:0', 'lsu:1', 'mmu', 'ren']] |
| rows_split_corr_s3 | exu,lsu | -0.83 | [['lsu:0', 'exu:1'], ['llc'], ['lsu:1', 'exu:0', 'ren', 'mmu'], ['rest'], ['ifu', 'l2', 'router']] |
| rows_split3_corr | exu,lsu,ifu | -0.83 | [['exu:0', 'lsu:1'], ['llc'], ['router', 'ifu:1', 'exu:1', 'ifu:0'], ['rest'], ['ren', 'mmu', 'l2', 'lsu:0']] |
| rows_stock | - | -2.42 | [['exu'], ['router', 'llc'], ['ren', 'l2', 'ifu'], ['rest'], ['mmu', 'lsu']] |

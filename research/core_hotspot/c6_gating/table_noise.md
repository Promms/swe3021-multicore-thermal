# 잡음 바닥: 같은 앱의 gem5 run 사이 차이

## A. base vs WaFFLe, 활동(이벤트) 전력만

FG-DVFS scale과 way 누설을 뺀 두 run의 활동 차이(waffle − base). ΔT = R x ΔP(기준 열점, open loop).

| 앱 | Δ활동 W | Δ칩 W (전체) | ΔT 열점 K | ΔT 최대 core 블록 K | cycles % | FG 낮은 시간 % |
| --- | --- | --- | --- | --- | --- | --- |
| blackscholes | -0.93 | -4.89 | -0.20 | 0.34 | -0.01 | 0.0 |
| bodytrack | -1.02 | -5.19 | -0.26 | 0.39 | +0.08 | 0.1 |
| canneal | -2.63 | -8.07 | -0.69 | 0.89 | +15.46 | 28.0 |
| dedup | -2.09 | -2.68 | -1.01 | 1.19 | -2.23 | 1.7 |
| fluidanimate | -2.96 | -3.98 | -3.87 | 3.87 | +5.84 | 2.5 |
| freqmine | -1.87 | -4.39 | -0.41 | 0.67 | +0.05 | 0.7 |
| streamcluster | -6.88 | -17.32 | -1.76 | 2.15 | +8.42 | 7.2 |
| swaptions | -0.48 | -4.26 | -0.11 | 0.17 | -0.00 | 0.0 |

## B. 폭 설정만 바꾼 run (이벤트당 에너지 고정, r 0.14, stock)

| run | cycles % | Δpeak K | Δ칩 W |
| --- | --- | --- | --- |
| blackscholes_I4 | +0.00 | +0.05 | +0.22 |
| blackscholes_w6 | +0.00 | +0.03 | +0.13 |
| blackscholes_w4 | +0.35 | -0.02 | +0.01 |
| blackscholes_RI4 | +0.35 | -0.03 | -0.03 |
| bodytrack_I4 | +1.39 | -0.27 | -0.91 |
| bodytrack_w6 | +2.78 | -0.56 | -1.83 |
| bodytrack_w4 | +6.53 | -1.31 | -3.99 |
| bodytrack_RI4 | +6.67 | -1.38 | -4.10 |
| fluidanimate_w6 | -11.79 | +0.36 | +6.81 |
| fluidanimate_w4 | -24.75 | +3.11 | +18.13 |
| fluidanimate_w8 | +0.00 | +0.00 | +0.00 |
| freqmine_I4 | +0.00 | -0.02 | -0.08 |
| freqmine_w6 | +2.45 | -1.22 | -4.19 |
| freqmine_w4 | +7.01 | -2.85 | -9.56 |
| freqmine_RI4 | +7.01 | -2.85 | -9.55 |
| swaptions_I4 | +0.00 | +0.00 | +0.02 |
| swaptions_w6 | +0.61 | -0.33 | -1.14 |
| swaptions_w4 | +2.44 | -1.02 | -3.40 |
| swaptions_RI4 | +2.56 | -1.06 | -3.56 |

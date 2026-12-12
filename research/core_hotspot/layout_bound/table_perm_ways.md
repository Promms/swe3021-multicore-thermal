# 후보 4: thread 배치 (R 행렬 선형 모델, 정상 상태)

static = 평균 core 동적 전력이 큰 thread → 같은 전력일 때 차가운 tile. search = 쌍 교환 국소 탐색(시작 4개, 앱별 oracle, run 전체 고정). loo = 나머지 7앱 평균을 최소화한 고정 배치를 그 앱에 적용(앱과 무관한 고정 규칙). Δ K, 팀 기준선 대비.

| 정책 | 회계 | r | static 평균 | search 평균 (최선) | loo 평균 |
| --- | --- | --- | --- | --- | --- |
| base | corr | 0.10 | -0.17 | -0.21 (-0.56) | +0.13 |
| base | corr | 0.14 | -0.16 | -0.21 (-0.58) | +0.14 |
| base | corr | 0.15 | -0.17 | -0.23 (-0.58) | +0.12 |
| base | stock | 0.10 | -0.37 | -0.60 (-2.53) | +0.02 |
| base | stock | 0.14 | -0.40 | -0.64 (-2.55) | -0.01 |
| base | stock | 0.15 | -0.43 | -0.75 (-2.55) | +0.12 |
| waffle | corr | 0.10 | -0.28 | -0.33 (-1.12) | -0.09 |
| waffle | corr | 0.14 | -0.29 | -0.35 (-1.16) | -0.14 |
| waffle | corr | 0.15 | -0.30 | -0.35 (-1.18) | -0.15 |
| waffle | stock | 0.10 | -0.36 | -0.57 (-1.94) | -0.11 |
| waffle | stock | 0.14 | -0.40 | -0.62 (-2.12) | -0.03 |
| waffle | stock | 0.15 | -0.40 | -0.71 (-2.14) | -0.08 |

## 앱별, base 정책, corr r0.14

| 앱 | thread core W 최대−최소 | static | search | search 뒤 열점 | loo |
| --- | --- | --- | --- | --- | --- |
| blackscholes | 3.50 | -0.09 | -0.10 | core9_exu | -0.02 |
| bodytrack | 3.00 | -0.19 | -0.26 | core9_exu | -0.07 |
| canneal | 0.11 | -0.01 | -0.02 | router9 | -0.01 |
| dedup | 2.61 | -0.47 | -0.58 | core9_exu | +0.14 |
| fluidanimate | 3.67 | -0.04 | -0.18 | core0_exu | +1.05 |
| freqmine | 0.66 | -0.37 | -0.38 | core5_lsu | -0.00 |
| streamcluster | 0.18 | -0.06 | -0.06 | router9 | -0.00 |
| swaptions | 3.26 | -0.08 | -0.08 | core10_mmu | +0.01 |

## tile 위치 효과: 모든 tile이 그 앱의 평균 thread를 돌릴 때 tile 최고 블록 °C (base 정책, r0.14)

| 앱 | 회계 | 모서리 4 | 가장자리 8 | 가운데 4 | 가운데−모서리 K | 최대−최소 K |
| --- | --- | --- | --- | --- | --- | --- |
| blackscholes | stock | 76.88 | 77.32 | 78.01 | 1.13 | 1.53 |
| blackscholes | corr | 70.22 | 70.82 | 71.55 | 1.33 | 1.48 |
| bodytrack | stock | 73.45 | 73.79 | 74.30 | 0.86 | 1.30 |
| bodytrack | corr | 67.67 | 68.22 | 68.89 | 1.22 | 1.31 |
| canneal | stock | 59.75 | 60.07 | 60.49 | 0.74 | 0.86 |
| canneal | corr | 58.99 | 59.29 | 59.70 | 0.71 | 0.84 |
| dedup | stock | 66.56 | 66.89 | 67.37 | 0.81 | 1.00 |
| dedup | corr | 63.59 | 64.01 | 64.51 | 0.92 | 1.07 |
| fluidanimate | stock | 68.62 | 68.99 | 69.52 | 0.91 | 1.08 |
| fluidanimate | corr | 65.28 | 65.75 | 66.36 | 1.08 | 1.16 |
| freqmine | stock | 81.70 | 82.32 | 83.24 | 1.53 | 1.97 |
| freqmine | corr | 74.87 | 75.53 | 76.47 | 1.60 | 2.02 |
| streamcluster | stock | 78.40 | 78.97 | 79.82 | 1.42 | 1.82 |
| streamcluster | corr | 72.98 | 73.64 | 74.46 | 1.48 | 1.88 |
| swaptions | stock | 81.88 | 82.43 | 83.31 | 1.43 | 1.88 |
| swaptions | corr | 73.90 | 74.53 | 75.29 | 1.39 | 1.71 |

# 후보 5: core를 보는 WaFFLe (꺼진 way를 가장 뜨거운 블록에 가까운 bank부터, 기록마다 개수 유지, bank당 최대 8)

Δ K = WaFFLe run의 정상 상태 peak 변화(R 행렬, 선형 누설). way 하나 = 그 bank 누설의 (1−0.6128)/8.

| 앱 | 회계 | r | 꺼진 way 평균 (16 bank 합) | Δpeak | Δ열점 블록 |
| --- | --- | --- | --- | --- | --- |
| blackscholes | stock | 0.10 | 85.5 | -0.034 | -0.034 |
| blackscholes | stock | 0.14 | 85.5 | -0.058 | -0.058 |
| blackscholes | stock | 0.15 | 85.5 | -0.064 | -0.064 |
| blackscholes | corr | 0.10 | 85.5 | -0.033 | -0.033 |
| blackscholes | corr | 0.14 | 85.5 | -0.042 | -0.042 |
| blackscholes | corr | 0.15 | 85.5 | -0.052 | -0.052 |
| bodytrack | stock | 0.10 | 108.9 | -0.008 | -0.008 |
| bodytrack | stock | 0.14 | 108.9 | -0.012 | -0.012 |
| bodytrack | stock | 0.15 | 108.9 | -0.014 | -0.014 |
| bodytrack | corr | 0.10 | 108.9 | -0.009 | -0.009 |
| bodytrack | corr | 0.14 | 108.9 | -0.010 | -0.010 |
| bodytrack | corr | 0.15 | 108.9 | -0.011 | -0.011 |
| canneal | stock | 0.10 | 0.0 | +0.000 | +0.000 |
| canneal | stock | 0.14 | 0.0 | +0.000 | +0.000 |
| canneal | stock | 0.15 | 0.0 | +0.000 | +0.000 |
| canneal | corr | 0.10 | 0.0 | +0.000 | +0.000 |
| canneal | corr | 0.14 | 0.0 | +0.000 | +0.000 |
| canneal | corr | 0.15 | 0.0 | +0.000 | +0.000 |
| dedup | stock | 0.10 | 0.0 | +0.000 | +0.000 |
| dedup | stock | 0.14 | 0.0 | +0.000 | +0.000 |
| dedup | stock | 0.15 | 0.0 | +0.000 | +0.000 |
| dedup | corr | 0.10 | 0.0 | +0.000 | +0.000 |
| dedup | corr | 0.14 | 0.0 | +0.000 | +0.000 |
| dedup | corr | 0.15 | 0.0 | +0.000 | +0.000 |
| fluidanimate | stock | 0.10 | 0.0 | -0.000 | -0.000 |
| fluidanimate | stock | 0.14 | 0.0 | -0.000 | -0.000 |
| fluidanimate | stock | 0.15 | 0.0 | -0.000 | -0.000 |
| fluidanimate | corr | 0.10 | 0.0 | -0.000 | -0.000 |
| fluidanimate | corr | 0.14 | 0.0 | -0.000 | -0.000 |
| fluidanimate | corr | 0.15 | 0.0 | -0.000 | -0.000 |
| freqmine | stock | 0.10 | 0.6 | -0.001 | -0.001 |
| freqmine | stock | 0.14 | 0.6 | -0.002 | -0.002 |
| freqmine | corr | 0.10 | 0.6 | -0.005 | -0.005 |
| freqmine | corr | 0.14 | 0.6 | -0.006 | -0.006 |
| freqmine | corr | 0.15 | 0.6 | -0.006 | -0.007 |
| streamcluster | stock | 0.10 | 94.1 | -0.029 | -0.029 |
| streamcluster | stock | 0.14 | 94.1 | -0.044 | -0.044 |
| streamcluster | stock | 0.15 | 94.1 | -0.050 | -0.050 |
| streamcluster | corr | 0.10 | 94.1 | -0.054 | -0.056 |
| streamcluster | corr | 0.14 | 94.1 | -0.070 | -0.070 |
| streamcluster | corr | 0.15 | 94.1 | -0.081 | -0.081 |
| swaptions | stock | 0.10 | 51.6 | -0.049 | -0.049 |
| swaptions | stock | 0.14 | 51.6 | -0.094 | -0.094 |
| swaptions | corr | 0.10 | 51.6 | -0.041 | -0.041 |
| swaptions | corr | 0.14 | 51.6 | -0.064 | -0.064 |
| swaptions | corr | 0.15 | 51.6 | -0.069 | -0.069 |

# c6_gating: 쉬는 core 전원 끄기 (C6)

owner 연구 노트(팀 보고서 문장 아님). 1단계는 gem5 실행 없이 HF 팀 run(8앱, base/waffle, revision 49df514)과 HotSpot 재실행(571 run, 그중 4개 수렴 안 함)만 썼다. 2단계(설계 B)는 gem5 16 run이다.

## 결론 (8앱 평균 Δpeak, K, base 대비)

| 항목 | r 0.10 (stock / corr) | r 0.14 | r 0.15 (팀 설정) |
| --- | --- | --- | --- |
| C6 oracle ≥400 µs (chip_bound 상한, tick 기준) | −0.67 / −0.71 | −1.01 / −0.96 | −1.19* / −1.05 |
| **C6 causal T_th 50 µs** | −0.46 / −0.49 | −0.72 / −0.67 | −0.84* / −0.73 |
| **C6 causal T_th 100 µs** | −0.43 / −0.45 | **−0.66 / −0.61** | **−0.78* / −0.67** |
| C6 causal T_th 200 µs | −0.35 / −0.37 | −0.55 / −0.50 | −0.64* / −0.55 |
| C6 causal T_th 400 µs | −0.21 / −0.22 | −0.34 / −0.31 | −0.40* / −0.34 |
| T_th 100, C1 core 위의 추가분 (누설만) | −0.30 / −0.31 | −0.46 / −0.42 | −0.54* / −0.46 |
| vf90 (전 core f −10%) | −4.24 / −3.20 | −5.99 / −4.37 | −5.56** / −4.78 |
| T_th 100, 33 ms 창 시간 평균 | −0.03 / −0.03 | −0.03 / −0.03 | −0.04* / −0.03 |

지표는 자기 정상 상태(누설-온도 되먹임 포함), 마지막 줄만 창 지표. `*` 7앱 평균(swaptions base가 수렴 안 함), `**` 6앱 평균(freqmine, swaptions). 시간 비용(T_th 100, wake-up 133 µs, worst core): 평균 2.0%, dedup 12.8%, 나머지 0–1.5%.

- **설계 B(GDVFS 아래의 C6): 성능 회수 없음.** 회수 % blackscholes −9, bodytrack −65, swaptions 0, 나머지 앱은 회수할 것이 없다. C6의 시간 비용은 dedup +16.7%, bodytrack +1.9%, blackscholes +0.7%다(gem5 실측, 2단계 절).
- **접는 기준(0.5 K): 통과. 단, 여유가 작고 조건이 붙는다.** T_th 50/100 µs는 r 0.14·0.15에서 0.61–0.84 K로 넘는다. r 0.10에서는 0.43–0.49 K로 못 넘는다. T_th 200은 경계(0.50–0.64), 400은 미달이다.
- 이 이득의 약 1/3은 C6 고유의 것이 아니다. 팀 모델이 잠든 core에도 P0(0.525 W)를 매기기 때문에 생긴다. 실제 `hlt`(C1)는 clock을 끄므로, C1 core를 기준으로 하면 C6 추가분은 0.42–0.54 K(r 0.14·0.15)로 기준선 근처다.
- 이득은 idle이 많은 앱에만 있다(T_th 100, r 0.14, corr): bodytrack −1.50, fluidanimate −1.48, dedup −1.00, blackscholes −0.32, swaptions −0.30, canneal −0.29, freqmine·streamcluster 0 K.
- 팀 보고서의 33 ms 창 지표로는 보이지 않는다(−0.03 K, 앱별 최대 −0.13). 방열판 시간 상수가 약 14 s라서다.
- gem5 run 두 개를 비교해서는 이 크기를 가려낼 수 없다(아래 4절). 같은 run에 후처리로 얹은 비교만 유효하다.

## 1. 전력 모델 이중 계산: 없음
- `model.json`의 `core*/busy_cycles` 계수는 7개 블록 모두 0.0이다. P0(core당 0.525 W, 전부 exu)는 `predict`가 기록 시간 전체에 매긴다. `interval_power`의 누설은 온도와 V에만 의존한다. 그래서 쉬는 core에서 저절로 없어지는 것은 이벤트 전력뿐이고, P0와 누설은 깎이지 않는다.
- `numCycles`는 McPAT `busy/idle_cycles`로 들어가지만 전력에는 영향이 없다.
- C6이 뺄 수 있는 전력(core당, 350 K): 누설 1.767 W(core 6블록) + 0.325 W(L2) + P0 0.525 W = 2.62 W. 340 K에서는 1.251 + 0.230 + 0.525 = 2.01 W. 잔류 5%를 남긴다(AgileWatts Table 1: C6 약 0.1 W/core).
- P0는 C1로도 없어지는 몫이다. `c1` 행(P0만 제거)은 r 0.14에서 −0.36 K다.

## 2. causal 규칙 (`scripts/sleeps.py`, `table_rule.md`)
- idle은 HF `stats.txt.gz`의 core `power_state`(CLK_GATED residency, tick)에서 구했다. core clock과 무관하다. base에서는 numCycles 기준과 같고(8앱 모두), FG-DVFS run에서는 다르다: canneal waffle 23.9% (numCycles로는 40.7%), streamcluster waffle 0.4% (4.8%).
- 잠든 구간은 기록별 residency, 전환 수, `quiesceCycles`로 복원했다(parity 오류 0).
- 규칙: T_th 동안 잠들어 있으면 진입 시작 → 87 µs 뒤 꺼짐 → 깨면 133 µs 동안 전체 누설로 복귀. 전이 에너지는 진입+복귀 14.6 µJ(L2 4096줄을 LLC로 내보내고 다시 채우는 상한).
- 쉬는 core도 guest의 1 ms timer tick마다 깬다. 그래서 1 ms 이상 이어지는 잠은 거의 없고, tick마다 T_th + 220 µs를 잃는다(T_th 100이면 idle의 약 2/3만 꺼진다). 상한 −0.96 → −0.61 K의 대부분이 이 차이다.

| base 정책 8앱 평균 | 꺼진 % | 비용 % worst core, wake-up 56 / 133 / 340 µs | serial 상한 133 µs |
| --- | --- | --- | --- |
| T_th 50 | 9.8 | 1.5 / 3.5 / 8.9 | 7.5 |
| T_th 100 | 9.0 | 0.9 / 2.0 / 5.2 | 4.9 |
| T_th 200 | 7.4 | 0.4 / 1.0 / 2.6 | 2.9 |
| T_th 400 | 4.5 | 0.3 / 0.6 / 1.6 | 1.7 |

- 비용은 깬 뒤 10 µs 이상 일하는 wake-up만 센다. dedup이 대부분이다(T_th 100: 12.8%, T_th 200: 5.2%). chip_bound의 "≤ 1.2%"는 기록 단위로 센 하한이었고, causal 규칙에서는 맞지 않는다.
- 지연 출처: 진입 87 µs·전이 133 µs·C6 0.1 W는 AgileWatts ([arXiv 2203.02550](https://arxiv.org/html/2203.02550v3)) 본문에서 확인. 56 µs(Haswell)·340 µs(Skylake)는 [Sleep Well](https://fis.tu-dresden.de/portal/files/38627367/SleepWell-author.pdf)의 가장 깊은 idle 상태 wake-up 값(검색 요약으로만 확인, core C6 값이 아닐 수 있다).

## 3. 방열 조건과 지표 (`table_metric.md`, `table_apps.md`)
| knob, corr | r | own open loop | own loop | 창 open | 창 loop |
| --- | --- | --- | --- | --- | --- |
| C6 T_th 100 | 0.10 | −0.42 | −0.45 | −0.03 | −0.03 |
| | 0.14 | −0.54 | −0.61 | −0.03 | −0.03 |
| | 0.15 | −0.57 | −0.67 | −0.03 | −0.03 |
| vf90 | 0.10 | −2.97 | −3.20 | −0.89 | −0.91 |
| | 0.14 | −3.62 | −4.37 | −0.89 | −0.92 |
| | 0.15 | −3.80 | −4.78 | −0.90 | −0.94 |

- 누설 되먹임의 몫은 C6 7–15%, vf90 7–21%(corr)다. stock은 r 0.15에서 C6 21%(−0.62 → −0.78)다.
- 창 = base 정상 상태에서 시작한 앞 1000 기록(33.3 ms; bodytrack 24.0, swaptions 27.3, streamcluster 28.6, freqmine 19.0 ms는 run 전체), 기록별 최고 블록 온도의 시간 평균.
- r 0.15 stock에서 freqmine·swaptions의 base와 waffle은 수렴하지 않는다(rconv_sweep과 같은 결과).
- 검산: oracle400 corr r 0.14 −0.96 K(chip_bound −0.97), vf90 −4.37 K(chip_bound와 같음).

## 4. 잡음 바닥 (`table_noise.md`, `scripts/noise.py`)
- **같은 설정을 다시 돌리면 차이가 0이다.** fluidanimate w8 재실행은 cycle까지 같다. 잡음은 무작위가 아니라 타이밍이 조금 바뀔 때 스레드 배치가 달라지는 민감도다.
- 활동(이벤트) 전력만 비교한 base vs WaFFLe(FG scale과 way 누설 제외):

| 앱 | Δ활동 W | ΔT 열점 (최대 core 블록) K, open | cycles % | 두 run으로 구분 가능한 최소 ΔK |
| --- | --- | --- | --- | --- |
| swaptions | −0.48 | −0.11 (0.17) | 0.00 | 0.2 |
| blackscholes | −0.93 | −0.20 (0.34) | −0.01 | 0.4 |
| bodytrack | −1.02 | −0.26 (0.39) | +0.08 | 0.5 |
| freqmine | −1.87 | −0.41 (0.67) | +0.05 | 0.8 |
| canneal | −2.63 | −0.69 (0.89) | +15.5 | 1.1 (FG 28%가 섞임) |
| dedup | −2.09 | −1.01 (1.19) | −2.2 | 1.4 |
| streamcluster | −6.88 | −1.76 (2.15) | +8.4 | 2.6 (FG 7%가 섞임) |
| fluidanimate | −2.96 | −3.87 (3.87) | +5.8 | 4.6 |

- 최소 ΔK = 최대 core 블록 차이 × 1.2(누설 되먹임). 앱당 표본이 하나뿐이라 분포가 아니라 관찰된 크기다. 8앱 평균은 앱별 값이 서로 독립이라고 보면 약 0.7 K다.
- freqmine "설명 안 되는 ~4 W": 칩 −4.39 W 중 활동 차이가 −1.87 W이고, 나머지는 way 누설(−0.35 W)과 온도를 따라 준 누설이다. cycle과 명령어 수는 0.05% 안에서 같다.
- 폭만 바꾼 run: cycle이 그대로면 ≤ 0.05 K. fluidanimate는 w6 −11.8% / +0.36 K, w4 −24.8% / +3.11 K로 폭과 무관한 쪽으로 움직인다.
- **causal C6(평균 0.61–0.78 K)은 이 바닥과 같은 크기다.** 앱별로 바닥을 넘는 것은 bodytrack(1.5 vs 0.5)과 근소하게 swaptions(0.30 vs 0.2)뿐이다.

## 5. 설계 A: base / WaFFLe 위의 C6 (`table_designA.md`)
T_th 100, 자기 정상 상태, 8앱 평균(괄호 6앱).

| | base+C6 | WaFFLe | WaFFLe+C6 | 합과의 차 |
| --- | --- | --- | --- | --- |
| stock r 0.14 | −0.66 | −1.50 | −2.27 | −0.11 |
| corr r 0.14 | −0.61 | −1.16 | −1.88 | −0.11 |
| stock r 0.15 (6앱) | −0.91 | −1.96 | −3.02 | −0.16 |
| corr r 0.15 | −0.67 | −1.29 | −2.07 | −0.10 |
| corr r 0.14, 33 ms 창 | −0.03 | −0.10 | −0.13 | |

- **더해진다.** WaFFLe 위의 C6 이득(corr r 0.14 −0.72 K)이 base 위(−0.61)보다 조금 크다. 앱별 합과의 차는 r 0.14에서 −0.43 ~ +0.26 K다.
- WaFFLe에서 조금 더 큰 것은 기법의 시너지가 아니라 그 run의 idle이 더 많아서다(canneal 11.6 → 23.9%, dedup 44.7 → 48.8%, fluidanimate 38.9 → 41.9%). idle이 같은 blackscholes·swaptions에서는 차가 +0.01 ~ +0.05 K다.
- WaFFLe는 LLC 누설과 FG-DVFS, C6은 core·L2 누설과 P0라 대상이 겹치지 않는다.

## 2단계 (설계 B: GDVFS 74.5 °C + causal C6, gem5 16 run)

**결론: C6은 GDVFS가 잃은 성능을 되찾아 주지 못한다.** 회수 %는 blackscholes −9, bodytrack −65, swaptions 0(음수 = 더 느려짐)이고, 나머지 앱은 되찾을 것이 없다(GDVFS가 걸리지 않거나 C6이 없음). C6 자체의 시간 비용은 dedup에서 +16.7%다.

조건: GDVFS-only와 GDVFS+C6을 앱마다 하나씩 돌렸다. 같은 gem5-c6 바이너리, LP checkpoint·마커, LRU, r_convec 0.15, stock 에너지 모델, 같은 시작 상태이고, 명령의 차이는 `--c6 100`뿐이다(`scripts/run_B.sh`, `run_B0.sh`). 16 run 모두 rc=0, panic·fatal 0. 온라인 온도와 사후 replay의 차이는 0.0 K다.

| 앱 | cycles vs HF base %: GDVFS / +C6 | +C6 vs GDVFS % | 회수 % | 낮은 동작점 %: GDVFS / +C6 | 예측, 같은 시작 상태 | peak 시간 평균 °C: GDVFS / +C6 | peak 최고 °C | 정상 상태 peak °C: GDVFS / +C6 | 잡음 바닥 K | 온도 차 유의? (창 / 정상 상태) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blackscholes | +8.79 / +9.59 | +0.74 | −9 | 27.6 / 27.4 | 27.6 / 27.5 | 74.58 / 74.58 | 74.67 / 74.68 | 74.54 / 74.17 | 0.4 | 아니오 / 아니오 (−0.37) |
| bodytrack | +3.07 / +5.05 | +1.92 | −65 | 12.6 / 11.9 | 12.1 / 11.9 | 73.94 / 73.70 | 74.67 / 74.67 | 73.65 / 72.02 | 0.5 | 아니오 (−0.24) / **예 (−1.63)** |
| canneal | 0.00 / −0.12 | −0.12 | – | 0 / 0 | 0 / 0 | 61.45 / 61.40 | 61.60 / 61.58 | 61.70 / 61.40 | 1.1 | 아니오 / 아니오 |
| dedup | 0.00 / +16.72 | **+16.72** | – | 0 / 0 | 0 / 0 | 70.11 / 69.63 | 72.46 / 72.94 | 69.16 / 64.78 | 1.4 | 아니오 / **예 (−4.38)**, 단 16.7% 느려진 몫 포함 |
| fluidanimate | 0.00 / −13.16 | −13.16 | – | 0 / 0 | 0 / 0 | 71.96 / 71.36 | 72.59 / 72.57 | 73.07 / 72.03 | 4.6 | 아니오 / 아니오 |
| freqmine | +8.57 / +8.57 | 0.00 | 0 | 61.7 / 61.7 | 48.8 / 48.8 | 74.68 / 74.68 | 74.84 / 74.84 | 74.21 / 74.21 | 0.8 | C6 동작 없음 |
| streamcluster | +10.29 / +10.29 | 0.00 | 0 | 37.3 / 37.3 | 42.8 / 42.8 | 74.59 / 74.59 | 75.10 / 75.10 | 74.43 / 74.43 | 2.6 | C6 동작 없음 |
| swaptions | +7.12 / +7.12 | 0.00 | 0 | 61.2 / 60.9 | 48.1 / 47.7 | 74.69 / 74.70 | 74.92 / 74.92 | 74.56 / 74.41 | 0.2 | 아니오 / 아니오 (−0.15) |

회수 % = (GDVFS cycles − +C6 cycles) / (GDVFS cycles − base cycles). 정상 상태 = 그 run의 평균 전력이 계속될 때(누설은 run의 값, 추가 되먹임 없음). 칩 W, 꺼진 비율, C6 전력만 되돌린 replay는 `table_B.md`, 원본 값은 `B.json`.

- **dedup +16.7%는 C6의 비용이다.** dedup은 GDVFS가 걸리지 않고, GDVFS-only run의 전력 기록이 HF base와 완전히 같다. 1단계 후처리 추정 12.8%(worst core)보다 크다. 이 앱의 cycle 차이로 관찰된 범위(±2%)를 크게 넘는다. 커밋 명령어는 4.6% 적다(1.103 → 1.053 G; HF waffle run에서도 4.8% 적었다).
- **fluidanimate −13.2%는 C6 이득으로 읽지 않는다.** GDVFS가 걸리지 않으므로 되찾을 성능이 없다. 폭만 바꿔도 −12 ~ −25% 움직이는 앱이라(4절) 스레드 배치가 달라진 것으로 본다(원인을 따로 확인하지는 않음).
- canneal, dedup, fluidanimate의 GDVFS-only 전력 기록은 HF base와 같다(압축을 푼 내용의 md5). 패치한 바이너리가 옵션을 끄면 팀 바이너리와 같게 동작한다는 확인이다.
- **예측 대조:** 낮은 동작점 비율은 blackscholes·bodytrack에서 0.5 %p 안, streamcluster는 5.5 %p 크게, freqmine·swaptions는 13 %p 작게 예측했다. GDVFS의 감속은 예측(깨어 있는 core 평균)의 0.43–0.91배이거나(blackscholes, bodytrack, swaptions) 더 크다(streamcluster: 예측 3.9%, 실제 10.3%).

### 시작 상태가 같아서 이득이 가려졌는가
- C6 이득은 방열판(약 14 s)을 거쳐 온다. 두 정책이 같은 시작 온도에서 출발하면 19–158 ms 안에는 그 차이가 생기지 않는다. GDVFS-only에게는 실제보다 차가운 시작 상태다.
- 각자 자기 정상 상태에서 시작할 때의 GDVFS-only를 추정했다: 예측 감속(자기 시작 상태) × (실제/예측 비, 같은 시작 상태). bodytrack +4.8%, blackscholes +9.4%, swaptions +7.3%다. GDVFS+C6 실측(이미 자기 정상 상태에서 시작)은 +5.05, +9.59, +7.12%다.
- **이렇게 봐도 회수는 −6, −2, +2%로 0에 가깝다.** 줄어든 낮은 동작점 시간을 wake-up 지연이 상쇄한다. 이 값은 추정이며 gem5 run으로 확인하지 않았다.

### 구현
- gem5에 원래 있는 `power_gating_on_idle`로 T_th + 87 µs 뒤 core `power_state`를 OFF로 보낸다. wake-up 지연은 gem5에 없어서 C++ 패치를 넣었다(`pwr_gating_exit_latency`, O3 `activateContext`에서 첫 tick을 133 µs 늦춤).
- 꺼진 비율은 기록마다 OFF residency로 읽어 온라인 Stepper가 누설·P0·전이 에너지에 반영한다(`c6.json`). smoke run에서 잠든 뒤 약 187 µs에 OFF, 깬 뒤 약 133 µs에 첫 명령이 나오는 것을 확인했다.
- 시작 상태는 `scripts/start_B.sh`: `emu_gdvfs.py`의 GDVFS+C6 자기 정상 상태(canneal·dedup은 1단계 T_th 100의 정상 상태).

## 한계
- 설계 B는 앱마다 run이 하나씩이고, GDVFS-only를 자기 정상 상태에서 시작한 run은 없다. 진입 중(87 µs)에 깨면 진입을 바로 취소하는 것으로 두었다(실제보다 유리). 낮은 동작점에서 잠들면 T_th + 87 µs가 cycle 기준이라 4/3배 길다.
- L2를 끌 때의 성능 영향(비운 L2를 다시 채우는 miss)은 에너지만 넣고 시간에는 넣지 않았다.
- 후처리는 wake-up 지연이 스레드 배치를 바꾸는 효과를 모른다. 비용 %는 worst core가 critical path라는 가정이다.
- corr 회계를 waffle run에 쓴 것은 근사다(chip_bound V3와 같음). 온도·전력은 모델 값이다.

## 파일
- `table_metric.md`, `table_apps.md`, `table_rule.md`, `table_designA.md`, `table_noise.md`, `summary.json`, `sleeps_summary.json`, `noise.json`, `emu_gdvfs.json`(`|startB` = 같은 시작 상태), `table_B.md`, `B.json`, `jobs_*.txt`, `logs/`
- `scripts/`: `get_idle*.sh`(HF stats에서 power_state 줄만 스트리밍), `sleeps.py`, `bound_c6.py`(chip_bound `bound_chip.py` + gate·open loop·창), `runs.sh`, `gen_jobs.py`, `all.sh`, `noise.py`, `make_tables.py`, `emu_gdvfs.py`, `emu_all.sh`, 설계 B `start_B.sh`·`run_B.sh`·`run_B0.sh`(GDVFS-only)·`queue_B.sh`·`queue_B0.sh`·`post_B.py`
- 팀 코드 변경(이 브랜치만, 옵션을 안 주면 동작 같음): `problem2/p2_thermal.py`(`interval_power(gated=)`, `gate_p0`, `Stepper.step(gated=, entries=)`, replay의 `c6.json`), `problem2/gem5/p2_fs.py`(`--c6`), `power_trace.py`, `patches/p2-c6-exit-latency.patch`
- PC1 원본(커밋 안 함), `~/projects/swe3021-toolchain/p2check/c6_gating/`: `work/`(HotSpot run), `idle/`, `gate/`, `emu/`, `runs_B/`, `startB/`. gem5 트리는 `~/projects/swe3021-toolchain/gem5-c6`(gem5-p2 사본 + 패치, md5 bd9c7c48). 팀 바이너리(42d4d02d)는 그대로다.

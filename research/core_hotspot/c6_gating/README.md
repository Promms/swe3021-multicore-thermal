# c6_gating: 쉬는 core 전원 끄기 (C6)

owner 연구 노트(팀 보고서 문장 아님). 1단계는 gem5 실행 없이 HF 팀 run(8앱, base/waffle, revision 49df514)과 HotSpot 재실행(571 run, 그중 4개 수렴 안 함)만 썼다. 2단계(설계 B)는 아래 별도 절이다.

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

## 2단계 (설계 B: GDVFS + C6)
gem5 실행 중. 결과는 끝난 뒤 이 절에 넣는다. 실행 전 예측(`emu_gdvfs.json`, `scripts/emu_gdvfs.py`: 팀 Stepper와 74.5 °C 규칙을 HF base 기록 위에서 돌림, r 0.15, stock, 시작 상태 = 자기 평균 전력의 정상 상태):

| 앱 | 낮은 동작점 % GDVFS → +C6 | 감속 % (깨어 있는 core 평균) GDVFS → +C6 |
| --- | --- | --- |
| bodytrack | 18.8 → 11.9 | 5.8 → 3.6 |
| blackscholes | 29.5 → 27.5 | 10.3 → 9.7 |
| swaptions | 49.3 → 47.7 | 17.0 → 16.5 |
| freqmine / streamcluster | 48.8 / 42.8 (C6 없음) | 16.1 / 3.9 |
| fluidanimate, dedup, canneal | 0 (74.5 °C에 닿지 않음) | 0 |

**GDVFS-only 비교 run이 없다.** HF(49df514)와 PC1 어디에도 LP checkpoint + APIC 수정 이후의 GDVFS run이 없다. 있는 것은 EXPERIMENTS 4절의 이전 구성(ROI 시작 창, TreePLRU, APIC 수정 전) bodytrack·fluidanimate 요약뿐이다.

## 한계
- L2를 끌 때의 성능 영향(비운 L2를 다시 채우는 miss)은 에너지만 넣고 시간에는 넣지 않았다.
- 후처리는 wake-up 지연이 스레드 배치를 바꾸는 효과를 모른다. 비용 %는 worst core가 critical path라는 가정이다.
- corr 회계를 waffle run에 쓴 것은 근사다(chip_bound V3와 같음). 온도·전력은 모델 값이다.

## 파일
- `table_metric.md`, `table_apps.md`, `table_rule.md`, `table_designA.md`, `table_noise.md`, `summary.json`, `sleeps_summary.json`, `noise.json`, `emu_gdvfs.json`, `jobs_*.txt`, `logs/`
- `scripts/`: `get_idle*.sh`(HF stats에서 power_state 줄만 스트리밍), `sleeps.py`, `bound_c6.py`(chip_bound `bound_chip.py` + gate·open loop·창), `runs.sh`, `gen_jobs.py`, `all.sh`, `noise.py`, `make_tables.py`, `emu_gdvfs.py`, `emu_all.sh`, 설계 B `start_B.sh`·`run_B.sh`·`queue_B.sh`
- 팀 코드 변경(이 브랜치만, 옵션을 안 주면 동작 같음): `problem2/p2_thermal.py`(`interval_power(gated=)`, `gate_p0`, `Stepper.step(gated=, entries=)`, replay의 `c6.json`), `problem2/gem5/p2_fs.py`(`--c6`), `power_trace.py`, `patches/p2-c6-exit-latency.patch`
- PC1 원본(커밋 안 함), `~/projects/swe3021-toolchain/p2check/c6_gating/`: `work/`(HotSpot run), `idle/`, `gate/`, `emu/`, `runs_B/`, `startB/`. gem5 트리는 `~/projects/swe3021-toolchain/gem5-c6`(gem5-p2 사본 + 패치, md5 bd9c7c48). 팀 바이너리(42d4d02d)는 그대로다.

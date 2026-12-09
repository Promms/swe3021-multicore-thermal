# chip_bound: 칩·코어 단위 knob의 온도 상한 (gem5 없음)

owner 연구 노트(팀 보고서 문장 아님). gem5 실행·빌드 없음. HF 팀 run(8앱, 22 nm, base/waffle)의 per-record McPAT 입력, 팀 에너지 모델·누설 표, HotSpot 재실행만 썼다. 열 루프는 `bound_hotspot`·`synergy_check`·`exu_bound`와 같다(r_convec 0.14, records 0..n-2, 자기 전력 정상 상태 + transient, leakage loop를 0.02 K 규칙까지). thermal run 384개(+ 검증용 10개) 모두 수렴했다(`logs/runs.log`; 그 안의 non-zero 15줄은 아래 C-state 버그 수정 전 시도이고 모두 다시 돌렸다).

**기준선**
- `stock`: 팀 McPAT 회계 그대로(= `bound_hotspot` base, 예: freqmine 356.696 K 재현).
- `corr`: synergy_check corrected DCL + exu_bound `acc`(bus 0.5, 앱별 FPU class weight, ROB factor). `exu_bound` acc 값과 같은 입력이다.
- `waffle`: 팀 WaFFLe 정책 run(stock)에 knob 일부를 한 줄씩 얹었다.

## 맨 위 표 (base 정책, 8앱 평균; 괄호는 앱별 최소, Δ steady peak)

| knob | Δpeak stock (K) | Δpeak corr (K) | ΔW stock / corr | 추정 비용 % (lo–hi) | K/% corr (lo / hi 비용) | K/W 칩 (corr) |
| --- | --- | --- | --- | --- | --- | --- |
| global V/f f−10% (1.06 V) | −5.99 (−8.99) | −4.37 (−6.44) | −21.3 / −17.3 | 8.8–11.1 | 0.50 / 0.39 | 0.252 |
| global V/f f−20% (1.00 V) | −10.35 (−14.91) | −7.70 (−11.01) | −36.5 / −30.4 | 19.8–25.0 | 0.39 / 0.31 | 0.252 |
| global V/f f−30% (0.94 V) | −13.79 (−19.51) | −10.41 (−14.76) | −48.8 / −41.4 | 34.0–42.9 | 0.31 / 0.24 | 0.250 |
| hottest-1 tile f−20% | −1.05 (−2.70) | −0.59 (−0.87) | −3.2 / −2.3 | 19.3–25.0 | 0.03 / 0.02 | 0.254 |
| hottest-2 tiles f−20% | −1.83 (−3.50) | −1.19 (−1.65) | −6.0 / −4.6 | 19.3–25.0 | 0.06 / 0.05 | 0.263 |
| hottest-4 tiles f−20% | −3.14 (−4.40) | −2.47 (−3.57) | −11.2 / −8.9 | 19.3–25.0 | 0.13 / 0.10 | 0.278 |
| C-state 이상치(모든 idle, core) | −1.16 (−2.64) | −1.14 (−3.01) | −5.7 / −5.3 | 0–10.8 | – / 0.11 | 0.213 |
| C-state 이상치(모든 idle, core+L2) | −1.29 (−2.94) | −1.27 (−3.35) | −6.3 / −5.9 | 0–10.8 | – / 0.12 | 0.212 |
| C6 규칙(idle ≥ 400 µs, core) | −0.92 (−2.22) | −0.87 (−2.08) | −4.5 / −4.1 | 0.3 | 2.8 | 0.210 |
| C6 규칙(idle ≥ 400 µs, core+L2) | −1.02 (−2.44) | −0.97 (−2.30) | −5.0 / −4.6 | 0.3 | 3.2 | 0.208 |
| NoC router+link −25% | −0.22 (−0.68) | −0.22 (−0.71) | −0.7 / −0.5 | 기법에 따름 | – | 0.392 |
| NoC router+link −50% | −0.36 (−0.78) | −0.35 (−1.01) | −1.3 / −1.0 | 기법에 따름 | – | 0.326 |
| lsu 동적 −25% | −1.63 (−3.41) | −1.45 (−3.23) | −7.0 / −6.1 | 기법에 따름 | – | 0.230 |
| lsu 동적 −50% | −3.05 (−6.13) | −2.77 (−5.69) | −13.3 / −12.0 | 기법에 따름 | – | 0.226 |
| mmu 동적 −25% | −0.25 (−0.52) | −0.13 (−0.50) | −0.5 / −0.4 | 기법에 따름 | – | 0.334 |
| mmu 동적 −50% | −0.46 (−1.03) | −0.21 (−0.63) | −0.9 / −0.7 | 기법에 따름 | – | 0.281 |
| 조합 vf90 + C-state(core+L2) | −6.93 (−9.33) | −5.36 (−6.46) | −26.0 / −21.9 | ≈ vf90 | ≈ 0.48 / 0.38 | 0.242 |
| 조합 vf80 + C-state(core+L2) | −11.09 (−15.12) | −8.47 (−11.01) | −40.2 / −34.1 | ≈ vf80 | ≈ 0.34 / 0.28 | 0.246 |
| 조합 vf90 + C-state + lsu −25% | −7.91 (−10.76) | −6.35 (−8.69) | −30.4 / −26.0 | ≥ vf90 | – | 0.241 |
| 조합 C-state + lsu −25% + NoC −50% (감속 없음) | −3.16 (−3.83) | −3.05 (−4.26) | −14.1 / −12.9 | 기법에 따름 | – | 0.248 |

- K/% = |Δpeak corr| / 비용 %. lo 비용은 memory 몫(MLP = 1)을 뺀 값, hi는 완전 core-bound(1/f)다. **대략값이다**(방법 2절).
- C-state 이상치 비용 0–10.8%: 0은 wake-up 비용을 무시한 경우, 10.8은 record 단위로 센 "일로 이어지는 wake-up"마다 C6 exit 133 µs를 물린 worst core 값(앱별 0–49%, streamcluster 최대)이다. C6 규칙 행은 같은 계산으로 0–1.2%(dedup)다.
- 참고: 팀 숫자(`core_hotspot/README.md`, stock): width 4 약 1.0–1.2 K/%, cb2l2d 0.31 K/%(fluidanimate −2.4 K, cycles +7.72%).
- WaFFLe 정책(stock) 위: vf80 −9.59 K(−33.4 W), NoC −50% −0.34 K, lsu −50% −2.62 K. base stock의 −10.35 / −0.36 / −3.05 K와 비슷하다(`table_top.md`). waffle C-state는 뺐다(FG-DVFS 중 `numCycles`가 느린 clock으로 세어져 idle 비율이 부풀려진다).

## 상위 후보와 근거

**1. global V/f (f −10%, 1.06 V).** corr −4.37 K(앱별 −1.64 ~ −6.44), stock −5.99 K, 비용 8.8–11.1%, 0.39–0.50 K/%.
- 근거: K/%가 지금까지 본 knob 중 감속 있는 것 가운데 가장 높다(cb2l2d 0.31, hottest-k ≤ 0.13). 블록 하나를 겨냥한 기법의 1–2 K 한계를 넘는다.
- 열 경로: R 행렬로 hot block의 ΔT를 나누면(8앱 평균, vf80 corr) 자기 블록 −1.25 K, 같은 tile −0.71 K, **다른 tile −5.75 K(75%)**다. 즉 칩 전체 W를 줄이는 공통 heatsink 경로가 대부분이다. K/W 칩은 0.25로, 모든 knob에서 0.21–0.28이다.
- memory-bound 앱(canneal, streamcluster; memory 몫 0.73–0.77)은 비용 lo가 2.7–4.1%까지 내려간다. 다만 이 앱들에서 ΔW는 과대일 수 있다(동적 ∝ V²f 가정, 3절).
- gem5 구현에 필요한 것: 각 core에 고정 동작점 `P2ClockDomain`(팀 patch)을 주는 옵션(`--gdvfs`와 같은 생성 코드에 점 하나: 2.7 GHz / 1.06 V). 실행 중 전환은 필요 없다. 전력 쪽은 `p2_thermal.scale_for`(P0 f·V², 이벤트 V²)와 `build_leakage(core_vdd=1.06)` 누설 표가 이미 있는 방식으로 된다. checkpoint restore에서 core clock만 바꾸는 경로는 팀 GDVFS/WaFFLe run이 이미 쓴다(5절).

**2. idle core power gating, C6 규칙(idle 구간 ≥ 400 µs, core + L2 누설).** corr −0.97 K(앱별 0 ~ −2.30), stock −1.02 K, 비용 ≤ 1.2%(worst core), K/% 약 3.
- 근거: 비용이 거의 없다. 다만 효과는 idle이 많은 앱에만 있다: dedup −1.77, fluidanimate −2.23, bodytrack −2.30, canneal −0.50 K. freqmine·streamcluster는 0이다.
- "가장 뜨거운 core가 가장 덜 쉰다" 확인: corr 이상치(cs_all_l2)에서 hot block ΔT 중 **다른 tile 몫이 −1.11 / −1.27 K(87%)**다. 자기 블록은 −0.09 K다. 예외는 bodytrack뿐이다(hottest core idle 24%, 자기 블록 −0.49 K). 효과는 거의 전부 공통 heatsink 경로로 온다.
- 모든 idle을 C6로 재우면(이상치) −1.27 K지만, 짧은 idle이 잦은 앱에서는 wake-up 비용이 커진다(streamcluster 49%, dedup 26%, worst core). 그런 구간은 C1/C1E(exit 2 / 10 µs, 누설은 그대로)여야 한다.
- gem5 구현에 필요한 것: `BaseCPU`에는 `power_gating_on_idle`·`pwr_gating_latency`(`BaseCPU.py:103-112`, `base.cc:597-604`)로 OFF 상태 진입은 있다. wake-up 지연은 없다(`activateContext`가 바로 ON, `base.cc:571`, `o3/cpu.cc:524-558`). 따라서 (a) exit latency만큼 tick 재개를 미루는 patch, (b) 전력 쪽은 지금처럼 idle_cycles 또는 power state residency로 누설·P0를 빼는 후처리, (c) L2까지 끄려면 Ruby MESI three-level의 사설 L2 flush(또는 retention 가정)가 필요하다. 거버너(목표 residency 400 µs)는 guest Linux `intel_idle`이 아니라 시뮬레이터 쪽에서 흉내 내야 한다.

**3. lsu(LSQ + L1D) 동적 에너지 감소.** lsu −25%: corr −1.45 K(−0.34 ~ −3.23), stock −1.63 K. −50%: corr −2.77 K.
- 근거: freqmine만의 현상이 아니다. stock lsu25는 freqmine −3.41, swaptions −2.69, streamcluster −2.32, blackscholes −1.52, bodytrack −1.15, fluidanimate −0.80, dedup −0.78, canneal −0.34 K다. 3앱에서 −2 K를 넘는다. 에너지 모델에서 lsu는 load/store 명령과 dcache read/write 이벤트를 받는다(L1D 포함). 그래서 블록 W가 크다(lsu25 ΔW 6–14 W). 효과의 75%는 역시 다른 tile 몫이다(평균 own −0.22, tile −0.15, rest −1.13 K).
- 감속이 없는 조합(C-state + lsu −25% + NoC −50%)은 corr −3.05 K다.
- gem5 구현에 필요한 것: 어떤 기법으로 lsu 이벤트당 에너지를 줄일지 정해야 한다(예: L1D way prediction, LSQ 검색 축소). 이 표는 그 상한일 뿐이다. counter(예측 적중 등)와 McPAT dcache/LSQ 분리가 필요하다. 비용은 기법에 달려 있고 여기서 평가하지 않았다.

**하위권 근거**
- hottest-k: hot1은 자기 블록에서 −1.14 K가 나지만 peak은 −0.59 K만 준다. 다음 tile이 0.02–0.2 K 차이로 바로 열점이 된다(corr에서 2위 tile과의 차이 0–0.19 K, `table_base.md`). 비용은 그 core의 감속(19–25%)이 barrier로 전체에 걸린다고 두었다. slack을 고려해도 dedup(8.4%)과 canneal·streamcluster(5–9%)를 빼면 20–25%다.
- NoC: router 열점 앱만 의미가 있다. canneal(router9) −0.71 / −1.01 K(25/50%, corr), streamcluster(corr에서 router9) −0.47 / −0.70 K. 다른 앱은 ≤ −0.25 K다.
- mmu: ≤ −1.03 K(stock), corr 평균 −0.21 K.

## 기존 실행 결과로 검증 (gem5 실행 없음)

### V1. 후처리 상한의 신뢰도: static width gem5 run과 대조 (`table_validate_width.md`, `validate/width_check.json`, `scripts/validate_width.py`)
같은 루프로 두 값을 비교했다. 예측은 폭 8 HF run의 ren/exu 동적 전력에 비율을 곱한 값이다(`issue_width/bound`, cycle·이벤트 변화 없음). 측정은 그 폭으로 돌린 gem5 run을 같은 에너지 모델, 같은 비율 case, 같은 열 루프에 넣은 값이다(`issue_width/summary_runs.json`). 4앱, LP=1, base, stock 회계다.

| config | case | 예측 K | 측정 K | 오차(측정−예측) 평균 (앱 범위) | 측정의 이벤트 변화 몫 | cycles |
| --- | --- | --- | --- | --- | --- | --- |
| I4 | McPAT exu ×0.8 | −2.75 | −2.79 | −0.04 (−0.19 ~ +0.05) | −0.06 | +0.36% |
| I4 | full (+누설·면적) | −2.96 | −3.00 | −0.04 (−0.19 ~ +0.04) | −0.06 | +0.36% |
| R4 | cons (ren ×0.610) | −2.91 | −4.00 | −1.09 (−2.37 ~ −0.01) | −1.30 | +4.09% |
| RI4 | McPAT ren ×0.418, exu ×0.8 | −6.65 | −7.43 | −0.78 (−1.62 ~ −0.01) | −1.33 | +4.14% |
| RI4 | full | −5.36 | −6.22 | −0.87 (−1.82 ~ −0.01) | −1.33 | +4.14% |

- **cycle이 안 바뀌면 오차는 앱별 ±0.2 K(평균 1%)다**(I4).
- **cycle이 늘면 gem5 쪽이 더 식는다.** 같은 일을 더 긴 시간에 하므로 이벤트 전력이 준다. 후처리는 이 몫을 넣지 않는다. 오차는 cycle 증가에 비례한다: freqmine +7.05% → −2.37 K, bodytrack +6.51% → −1.10 K, swaptions +2.48% → −0.86 K, blackscholes +0.31% → −0.01 K. 대략 −0.3 K / cycle %다.
- 이벤트 변화 몫을 빼면 남는 차이는 +0.01 ~ +0.48 K다(예측이 약간 큼, 비가산성).
- **이번 knob에 쓰는 신뢰 범위:**
  - cycle을 바꾸지 않는 컷(lsu, mmu, NoC, C-state의 전력 부분): ±0.2 K, 그리고 컷 크기의 약 10%(비가산성, 0.5 K 이하).
  - 감속이 따르는 knob(V/f): 동적 ∝ V²f로 이미 시간 연장을 전력에 넣었다. 그래서 위의 "놓친 이벤트 몫"은 V/f에는 해당하지 않는다. V/f 자체의 오차는 V2의 실제 DVFS 대조(10–28%)로 잡는다.
  - 비율 기법(ren/exu 회계 같은 것)은 회계 가정 쪽 불확실성이 이 오차보다 크다(exu_bound acc −2.09 K).

### V2. V/f knob과 실제 DVFS 실행 대조
**찾은 데이터**
- HF `seunghaLee/swe3021-p2-inputs`(현재 revision 49df514, 2026-12-06)에는 `results/<app>/{base,waffle}`만 있다. GDVFS·GDP 실행은 없다.
- PC1(`~`, depth 7)에도 GDVFS·GDP 실행 폴더는 없다. 논문 PDF만 있다.
- 실제 DVFS 결과는 두 가지다.
  - (a) 저장소 `results/EXPERIMENTS.md` 4절의 GDVFS·GDP1·GDP2 실행(bodytrack, fluidanimate). 2.25 GHz / 0.97 V, 임계 74.5 °C, 1000 기록이다. 이전 구성(TreePLRU, 바닐라 기준)이고, 커밋 93309ba(APIC 타이머 수정) 이전 실행이다. 그 커밋 메시지는 `--gdvfs` 실행을 재실행 대상으로 적었다.
  - (b) HF waffle 8앱. FG-DVFS 1.2 GHz / 0.76 V이고, 수정된 gem5로 돌았다(HF README 12-04/05).
- **팀 main의 수정 이후 GDVFS 실행 결과는 찾지 못했다.**

**(a) GDVFS 대조.** 후처리 예측은 이렇게 만들었다. 이 폴더 vf80·vf70의 평균(= 전 core f −25%, 0.97 V)에 실행의 낮은 동작점 비율(bodytrack 53.9%, fluidanimate 9.2%)을 곱했다(선형). 비용은 memory 몫 모델(2절)이다.

| 앱 | 지표 | 후처리 예측 (stock HF 기준) | 실제 GDVFS (EXPERIMENTS 4절, 바닐라 대비) |
| --- | --- | --- | --- |
| bodytrack | 칩 전력 | −21.8% | −19.4% |
| bodytrack | 정상 상태 최고 블록 | −6.33 K (corr −4.78) | −7.07 K |
| bodytrack | 성능 | 시간 +14.7 ~ +18.0% (처리량 −12.8 ~ −15.3%) | 창 전체 명령어 −5.1%, 병렬 구간 T당 명령어 −17% |
| fluidanimate | 칩 전력 | −3.5% | −4.3% |
| fluidanimate | 정상 상태 최고 블록 | −0.95 K (corr −0.71) | −1.32 K |
| fluidanimate | 성능 | 시간 +2.8 ~ +3.1% | 명령어 −2.6% |

- 전력은 2.4 / 0.8 %p 안에서 맞는다. 온도는 예측이 10% / 28% 작다. GDVFS는 뜨거운 core부터 낮추므로 같은 W에 K가 더 나는 쪽이다. 즉 예측은 보수적이다.
- 비용은 fluidanimate가 모델 범위 안이고, bodytrack 병렬 구간(−17%)이 모델(−13 ~ −15%)보다 조금 크다.
- 주의: 구성·시점이 다르다(APIC 수정 전, TreePLRU). 그래서 크기의 대조로만 쓴다.

**(b) WaFFLe FG-DVFS 대조 (HF, 수정 후 gem5).** 낮은 clock 시간 비율(low + ramp, waffle.json)과 실제 기록 수 변화(100k cycle 단위)를 2절 모델과 비교했다(`validate/waffle_fg_share.jsonl`).

| 앱 | 낮은 clock 비율 | way off (뱅크 평균) | 실제 시간 변화 | 모델 lo ~ hi |
| --- | --- | --- | --- | --- |
| canneal | 28.0% | 0 | +15.5% | +9.6 ~ +42.0% |
| streamcluster | 7.2% | 5.9 | +8.5% | +2.9 ~ +10.8% |
| fluidanimate | 2.5% | 0 | +5.9% | +3.4 ~ +3.8% |
| dedup | 1.7% | 0 | −2.3% | +2.3 ~ +2.6% |
| 나머지 4앱 | ≤ 0.7% | 0–6.8 | 0 ~ +0.14% | ≤ +1.1% |

- 순수 FG-DVFS인 canneal은 모델 범위 안이다.
- fluidanimate(+5.9%)와 dedup(−2.3%)은 모델로 설명되지 않는 ±3–6%의 실행 간 차이(스레드 위상, EXPERIMENTS 5.3절의 위상 차이와 같은 종류)를 보인다. 비용 추정의 바닥 잡음으로 본다.
- 온도는 waffle run 자체의 후처리 값만 있다(아래 V3). FG 점(f −60%)은 이 폴더 V/f 점 밖이라 예측과 직접 비교하지 않았다.

### V3. cb2l2d, WaFFLe/GDP와 같은 표 (K/%)
| 기법 | 출처 | Δpeak stock | Δpeak corr | 비용 % | K/% stock | K/% corr |
| --- | --- | --- | --- | --- | --- | --- |
| 팀 cb2l2d (fluidanimate) | 팀 실행 | −2.4 | −1.8 ~ −2.4 (추정) | +7.72 cycles | 0.31 | 0.23 ~ 0.31 |
| WaFFLe (HF 8앱 평균) | HF run, 이 루프 | −1.50 | −1.16 | +3.45 (기록 수) | 0.43 | 0.33 |
| WaFFLe canneal / streamcluster | 〃 | −1.87 / −4.31 | −1.77 / −3.87 | +15.5 / +8.5 | 0.12 / 0.51 | 0.11 / 0.46 |
| GDVFS bodytrack | EXPERIMENTS 4절 | −7.07 | ≈ −5.3 (×0.75) | 5.1 (창) / 17 (병렬) | 1.39 / 0.42 | 1.04 / 0.31 |
| GDVFS / GDP1 / GDP2 fluidanimate | 〃 | −1.32 / −1.21 / −1.36 | ≈ −0.99 / −0.91 / −1.02 | 2.6 / 1.9 / 2.5 | 0.51 / 0.64 / 0.54 | 0.38 / 0.48 / 0.41 |
| static rename 4 (R4, gate) | width_static gem5 | −4.84 | −0.93 (synergy_check) | +4.09 | 1.18 | 0.23 |
| **이 폴더: global V/f f−10%** | 후처리 | −5.99 | −4.37 | 8.8 ~ 11.1 | 0.54 ~ 0.68 | 0.39 ~ 0.50 |
| **이 폴더: C6 규칙 idle gating** | 후처리 | −1.02 | −0.97 | ≤ 0.3 (최대 1.2) | > 3 | > 3 |

- **cb2l2d의 보정 회계 값:**
  - L2 누설만 줄이는 knob(fluidanimate L2 누설 −50%, `--leak l2=0.5`)은 stock −0.378 K, corr −0.383 K다(비 1.01). 그래서 cb2l2d 이득이 cache 누설에서 온다면 보정 회계에서도 −2.4 K 그대로다.
  - +7.7% 감속이 이벤트 전력을 줄여서 생긴 몫이라면, V/f의 corr/stock 비(fluidanimate 0.75)를 따라 −1.8 K가 된다. 그래서 범위로 적었다. cb2l2d의 전력 기록이 없어 둘을 나누지 못했다.
- **WaFFLe corr:** waffle run에 `--acct`를 허용해 돌렸다(`--allow-fg-acct`). FG 낮은 구간의 exu 이벤트 에너지를 1.12 V 값으로 빼는 근사이며, 낮은 비율은 canneal 말고는 ≤ 7%다. fluidanimate corr은 +0.18 K로 이득이 사라진다(열점이 core9_exu, 위상 차이로 그 core 일이 늘었다).
- GDVFS corr 값은 이 폴더 V/f의 corr/stock 비(bodytrack·fluidanimate 0.75)를 곱한 추정이다.
- 비용 기준이 기법마다 다르다(cycle, 기록 수, 고정 창 명령어). 그래서 K/%는 크기 비교로만 쓴다.

### V4. 상위 후보 판정
| 후보 | 판정 | 근거 |
| --- | --- | --- |
| global V/f f−10% | **유지** | V2(a): 실제 GDVFS의 칩 전력이 예측과 2.4 %p 안, 온도는 예측보다 10–28% 더 내려간다(예측이 보수적). 비용도 fluidanimate는 범위 안, bodytrack 병렬 구간은 약간 크다. 반증된 가정은 없다. "동적 ∝ V²f"는 R4 run(감속이 이벤트 전력을 줄인다)과 같은 방향이다. 단, 수정 후 gem5의 GDVFS 실행이 없어서 확인은 이전 구성 2앱뿐이다. K/%(corr 0.39–0.50)는 cb2l2d corr(0.23–0.31)와 WaFFLe corr(0.33)보다 높다 |
| C6 규칙 idle gating | **수정** | "가장 뜨거운 core가 가장 덜 쉰다"(synergy_check 3절: 5앱에서 hottest core idle 0–24%)는 반증되지 않았다. 이 폴더 결과도 효과의 87%가 다른 tile 몫이라 그 사실과 맞다. 그래서 "열점 core를 직접 식힌다"는 근거로는 쓸 수 없다. 칩 W 경로의 작은 이득(평균 −0.97 K, idle 많은 4앱만 −0.5 ~ −2.3 K)으로 범위를 줄인다. 또 V3(b)에서 확인했듯이 DVFS가 있는 run에서는 numCycles 기반 idle이 틀린다(waffle에서 부풀려짐). V/f와 조합하려면 idle을 시간(tick) 기준으로 재야 한다 |
| lsu 동적 감소 | **수정** | 기존 결과와 모순은 없다(WaFFLe corr에서도 freqmine 열점은 core10_lsu, 전 앱에서 효과가 있다). 하지만 lsu 회계는 감사하지 않았다. exu_bound에서 McPAT bus·FPU·ROB가 과대 회계(acc로 −2.09 K)였던 것처럼 dcache/LSQ 회계에도 같은 위험이 있다. 그래서 상한은 corr 값(−1.45 K @25%)으로만 쓰고, 기법(way prediction 등)과 McPAT lsu 하위 항목 감사가 먼저다 |
| hottest-k V/f | **탈락** | peak이 다음 tile로 옮겨 간다(corr에서 2위 tile이 0–0.19 K, 4위가 0.05–0.45 K 차이). 실제 GDVFS도 시작 시점에 16 core 중 14개가 임계를 넘었다. 낮은 동작점 54%로 사실상 전 core DVFS처럼 동작했다(EXPERIMENTS 4.4). 기존 결과와 같은 결론이다 |
| NoC | **탈락 (canneal·streamcluster만 조건부)** | router 열점 앱에서만 −0.7 ~ −1.0 K다. WaFFLe corr에서도 canneal·streamcluster 열점이 router9라 이 판단과 맞다 |

## 방법

### 1. V/f 점과 전력 scale (`scripts/bound_chip.py --vf-*`)
- 전압: 팀이 쓰는 [WF] Table 1 동작점 3.0 GHz / 1.12 V, 1.2 GHz / 0.76 V를 잇는 직선 V = 0.52 + 0.2·f[GHz](기울기 0.2 V/GHz)를 썼다. 팀 GDP 점 2.25 GHz / 0.97 V도 이 직선 위에 있다(`p2_thermal.POINTS`, `README.md` 구성 표). 그래서 f −10/−20/−30%는 2.7 / 2.4 / 2.1 GHz, 1.06 / 1.00 / 0.94 V다.
- McPAT 22 nm 공칭: `cacti/technology.cc:1365` HP vdd 0.8 V다. 팀 입력은 `vdd` 1.12 V를 직접 준다(mcpat.xml). McPAT은 I_off ∝ (V/V_nom)²(`technology.cc:1386-1396`)이라 subthreshold 누설 전력은 ∝ V³다. 팀 누설 표의 비가 이를 따른다: 0.97 V에서 0.650(= (0.97/1.12)³), 0.76 V에서 0.31.
- 누설: 1.12 / 0.97 / 0.76 V 팀 표(`hf/pw/energy/leakage{,_low,_fg}`) 사이를 블록·온도별 log-log로 보간했다(McPAT 재실행 없음). 1.00 V에서 0.712다. 팀 표처럼 core<t>_l2 누설도 core V를 따른다.
- 동적: 해당 tile의 core 블록(l2 제외)에 f·(V/1.12)²를 곱했다(P0와 이벤트 모두). L2·LLC·NoC·mc 동적은 그대로 두었다(같은 일을 더 긴 시간에 하면 W가 줄 텐데, 넣지 않았다: 보수적).

### 2. wall-time 비용 (`scripts/mem_share.py`, `scripts/miss_lat.sh`) — 대략값
- core별 busy = Σ numCycles(3 GHz, records 0..n−2). L1 miss = Dcache + Icache demand misses(power.txt.gz).
- 평균 L1 miss 지연은 HF `results/<app>/base/stats.txt.gz`(revision 49df514)를 저장하지 않고 스트리밍해 Ruby `m_missLatencyHistSeqr` samples·mean만 뽑았다. 앱별 9–152 cycle이다(Ruby = board clock 3 GHz).
- memory 몫 m = min(1, miss × 지연 / busy), MLP = 1(겹침 없음이라 memory 몫의 상한). 시간 비율 = (1−m)/r + m (memory 시간은 ns로 고정, Ruby는 board clock).
- global V/f: critical core(가장 busy) 기준. lo = 위 m, hi = m 0.
- hottest-k: 느려진 core 중 가장 느린 것이 wall-time을 정한다고 두었다(barrier). `table_cost.md`에 slack 고려값(max busy×stretch / max busy)도 적었다.
- C-state: wake-up 비용 = C6 exit latency 133 µs × "일로 이어지는 wake-up" 수 / 실행 시간, worst core. wake-up 수는 record(33.3 µs) 단위로 센 하한이다(idle 구간 뒤 idle < 50% record가 오는 경우). 문헌값: Linux `drivers/idle/intel_idle.c` `hsw_cstates` C1 2/2, C1E 10/20, C3 33/100, C6 133/400 µs(exit / target residency); `skx_cstates` C6 133/600 µs.

### 3. C-state (`--cstate all|res12`, `--cstate-l2`)
- record·core별 idle 비율 s = idle_cycles / total_cycles(McPAT 입력, 1 − numCycles/100k). 앱 평균 idle: blackscholes 6.2, bodytrack 30.7, canneal 11.6, dedup 44.7, fluidanimate 38.9, freqmine 0.0, streamcluster 0.5, swaptions 4.9%.
- s만큼 core 블록 누설(옵션으로 l2 누설)과 P0(exu FU base 0.525 W)를 뺐다. 이 에너지 모델에서 core의 cycle당 항은 P0뿐이다(McPAT core에 별도 clock network 항 없음). 그래서 "clock 전력"은 P0로 대신했다.
- res12: s ≥ 0.99인 record가 12개(400 µs) 이상 이어진 구간만 끈다.
- 버그 수정: 완전 idle core의 core_rest 동적이 모델 P0 반올림으로 −3e-8 W라, 누설을 빼면 음수가 됐다. 0으로 잘랐다(15 run 재실행).

### 4. NoC, lsu, mmu
- NoC: `--cut-noc x --noc-leak-cut x`. NoC 동적(router별 crossbar 활동 비례)과 router 누설을 같이 줄였다(exu_bound의 router 컷은 동적만).
- lsu, mmu: `--cut-part` 동적만(exu_bound와 같음).

### 5. x86 FS에서 per-core clock domain (코드만 읽음, 실행 안 함)
- **된다.** 팀 gem5(gem5-p2, v25.1.0.1 + patch)는 `P2ClockDomain`(SrcClockDomain + `setPerfLevel`, `problem2/gem5/patches/p2-clock-domain.patch`)을 core마다 하나씩 만든다(`p2_fs.py:150-178`, `--gdvfs`/`--fg-dvfs`). Ruby L1/L2는 board clock에 남는다. LAPIC timer는 board clock으로 고정한다(`mesi_three_level_mesh.py:102`, 커밋 93309ba). WaFFLe run이 x86 FS restore에서 이것을 쓰고 있다.
- gem5 본체: `SrcClockDomain::perfLevel`(`src/sim/clock_domain.cc:139-155`)이 `signalPerfLevelUpdate`로 소속 ClockedObject의 주기를 바꾼다. `DVFSHandler`(`src/sim/dvfs_handler.cc`)는 domain ID별 전환을 `transition_latency`(기본 100 µs) 뒤에 하는 장치인데, 팀 config에서는 `enable=false`, `domains=`(빈 목록)이다(config.ini). 정적 V/f에는 필요 없다(`init_perf_level` 또는 점 하나짜리 domain).
- base run config는 모든 core가 `board.clk_domain`(333 ps)을 쓴다. 정적 global V/f를 board clock으로 하면 Ruby·메모리까지 느려지므로 core별 domain이 맞다.

### 6. 조합과 cb2l2d
- 조합은 거의 더해진다(corr 평균): vf90 + C-state −5.36 K(단독 합 −5.64), C-state + lsu25 + NoC50 −3.05 K(합 −3.07), vf90 + C-state + lsu25 −6.35 K(합 −7.09; lsu는 V/f 뒤라 W가 줄어든 상태에서 깎인다).
- **팀 cb2l2d 전력 데이터는 없다.** PC1(`~/projects` 전체 검색)과 저장소에는 fluidanimate 요약 숫자(cycles +7.72%, peak −2.4 K)만 있고 per-record 전력·L2 상태 기록은 없다. 그래서 직접 조합 run은 못 했다. fluidanimate stock 단독 값으로 더하면: vf90(−4.68 K, 10.0–11.1%) + cb2l2d ≈ −7.1 K / 18–19%; C6 규칙 core만(−2.05 K) + cb2l2d ≈ −4.5 K / 약 8%. cb2l2d가 L2 누설을 줄이므로 C-state의 L2 몫(−0.2 K)과는 겹친다.

### 7. Δpeak 분해 (`summ.py decomp`)
HotSpot이 P에 선형이라 정상 상태 ΔT(hot block) = Σ_j R[hot][j]·ΔP_j(R은 `bound_hotspot/work/R/R.json`, ΔP는 수렴한 평균 전력 차, 누설 loop 포함)다. 이 합은 기준선 hot block 자체의 ΔT다. 열점이 그대로면 run의 Δpeak과 0.01 K 안에서 맞고, 열점이 옮겨 가면(hot-k, NoC) Δpeak이 더 작다. corr 8앱 평균 (자기 블록 / 같은 tile / 다른 tile):

| knob | own | tile | rest | 합 | 실제 Δpeak |
| --- | --- | --- | --- | --- | --- |
| vf80 | −1.25 | −0.71 | −5.75 | −7.71 | −7.70 |
| hot1 | −1.14 | −0.61 | −0.12 | −1.87 | −0.59 (열점 이동) |
| hot4 | −1.17 | −0.67 | −1.69 | −3.54 | −2.47 |
| C-state core+L2 | −0.09 | −0.08 | −1.11 | −1.27 | −1.27 |
| C6 규칙 core+L2 | −0.07 | −0.05 | −0.86 | −0.97 | −0.97 |
| lsu25 | −0.22 | −0.15 | −1.13 | −1.51 | −1.45 |
| NoC50 | −0.45 | −0.02 | −0.19 | −0.66 | −0.35 |

칩 단위 knob의 K/W는 0.21–0.28(위 표)로, 앞선 "~0.3 K/W × ΔP(칩)" 관찰과 맞는다.

## 한계
- 상한식: knob이 다른 블록 활동, IPC, 실행 시간에 주는 영향은 넣지 않았다. V/f에서 이벤트 동적 전력도 f에 비례한다고 두었다. memory-bound 앱은 실제로 이벤트율이 f보다 덜 줄어 ΔW·Δpeak이 과대일 수 있다.
- wall-time: MLP = 1과 core-bound 두 끝만 준다. miss 지연은 칩 전체 평균이다. hottest-k의 barrier 가정은 비관적이다.
- C-state: record(100k cycle) 단위라 그보다 짧은 idle 구조는 모른다. wake-up 수는 하한, 비용은 worst core가 critical path에 있다는 가정이다. L2 끄기의 flush·재적재 비용은 넣지 않았다. waffle 정책에서는 평가하지 않았다.
- 누설 보간은 팀 표 3점 사이 log-log다(McPAT 식 V³와 0.1% 안).
- corr 기준선은 synergy_check·exu_bound의 보정 가정을 그대로 물려받는다.

## 파일
- 검증: `table_validate_width.md`, `validate/width_check.json`(V1), `validate/waffle_fg_share.jsonl`(V2b), `validate/waffle_vs_base.json`(V3: waffle stock/corr, L2 누설 knob), `jobs_validate.txt`(waffle corr 8 + L2 누설 2 run), `scripts/validate_width.py`
- `README.md`, `table_top.md`(knob 요약, waffle 줄), `table_apps.md`(앱×knob Δpeak / ΔW / 새 열점), `table_cost.md`(miss 지연, memory 몫, 비용, idle, wake-up), `table_base.md`(기준선 peak, hottest tile)
- `summary.json`: knob별 평균. `summary_runs.json`: run별 peak·블록·W와 행(Δ, 비용, 분해).
- `mem_share.json`, `idle.json`, `hot_tiles.json`
- `jobs_knob.txt`(기준선 + knob, 272), `jobs_hot.txt`(48), `jobs_combo.txt`(64)
- `logs/runs.log`(384 run + 실패 15줄), `logs/mem_share.log`, `logs/misslat.log`, `logs/jobs_test.txt`
- `scripts/`: `bound_chip.py`(exu_bound `bound_exu.py` + `--vf-*`, `--cstate*`, `--noc-leak-cut`), `runs.sh`(NJ ≤ 5), `launch.sh`, `chain.sh`, `gen_hot.py`, `miss_lat.sh`, `misslat_all.sh`, `mem_share.py`, `summ.py`, `make_table.py`

PC1 원본(1 MB 초과, 커밋 안 함, `~/projects/swe3021-toolchain/p2check/chip_bound/` 아래):

| 경로 | 내용 |
| --- | --- |
| `work/<app>_<pol>/<bl>/<tag>/` | bound 출력(`bound_<tag>.json`, run.log, ptrace 등), 1.5 GB |
| `summary_all.json` | summ.py 전체 출력(블록 온도·평균 전력 포함), 3.5 MB |
| `misslat/<app>.txt` | HF stats에서 뽑은 Ruby 지연 줄(0.3–1 MB) |
| `R.json` | `bound_hotspot/work/R/R.json` 사본 |

# 후보별 시너지 구조 검토 (코어 열점)

`next_directions.md`의 네 후보 각각에 같은 방향의 구조 변경을 덧붙여 시너지를 낼 수 있는지 검토했다. 문헌 조사는 세 갈래로 나눠 했다: rename 쪽, exu·mmu·lsu 쪽, 동적 제어(width·DVFS·분할) 쪽. 그 결과를 `bound_hotspot`의 상한 결과와 맞춰 봤다. owner 연구 노트이며 팀 보고서 문장이 아니다.

**결론: 가장 큰 시너지는 rename이 이미 알고 있는 의존성 정보를 exu에서 재사용하는 것이다.** 1위 후보(RAT bypass)에 IQ wakeup gating과 RF read skip을 붙이면 ren과 exu를 함께 낮출 수 있다. 셋 다 gem5에서 timing 변경 없이 counter만으로 평가할 수 있다. 다만 그 전에 McPAT이 ren 비교기 전력을 과대 회계하는지부터 확인해야 한다. 그렇다면 "열점이 ren"이라는 전제 자체가 흔들린다.

## 1. 출발점: ren만 줄이면 막힌다 (bound_hotspot, 8앱 평균, base, 정상 상태 peak)

| 조작 | 줄어든 W (칩) | Δpeak |
|---|---|---|
| ren 동적 −50% | 1.95 | −2.91 K. ren이 열점인 7앱 중 6앱에서 열점이 exu·mmu로 이동 |
| exu 동적 −50% | 14.9 | −4.75 K. 열점은 ren에 그대로 있지만 칩 전체가 식음 |
| ren·exu 동시 −50% | 16.9 | −7.60 K. 위 두 값의 합(−7.66)과 거의 같고, 한계를 넘음 |
| ren과 같은 W를 코어 전체에 분산(V/f 흉내) | 1.95 | −0.92 K |

- **해석:** peak ΔT는 대략 R_vert×ΔP(블록) + ~0.3 K/W×ΔP(칩)으로 볼 수 있다(추정). 그래서 exu를 줄이면 두 번 이득이다. 칩 전체 W가 줄어 ren 열점도 내려가고, 열점이 옮겨갈 자리(exu)의 온도도 낮아진다.
- **선형 추정:** exu 동적 전력 1% 감소당 약 −0.095 K, ren 1% 감소당 약 −0.06 K. 단 ren은 약 40%를 넘게 줄이면 한계에 막힌다.
- **함의:** 어느 후보든 exu 쪽 짝이 있어야 −3 K 근처의 한계를 넘는다.

## 2. 먼저 확인할 위험: ren 열점이 McPAT 회계 때문일 수 있다

- **McPAT 1.0의 비교기(DCL) 회계:** rename read 한 번마다 비교기 배열 전체의 에너지를 매긴다. 8-wide에서 3(W²−W) = 168개이고, 각 비교기 폭은 phy_reg 폭+32 bit다(gem5 `ext/mcpat` core.cc·logic.cc 기준, 조사 에이전트가 읽은 것이다). 실제 하드웨어는 8명령 group당 약 84개의 좁은(논리 레지스터 번호 폭) 비교를 한다. read 한 번에 약 5개 꼴이다.
- **문헌과의 차이:** Moshovos의 레이아웃에서는 DCL과 출력 mux가 rename 전력의 약 9%다. 우리 McPAT 결과는 68%다.
- **width 4 결과와 맞물림:** McPAT DCL 에너지는 (W²−W)에 비례해 56에서 12로 줄어든다. static width 4의 −4 ~ −5 K 대부분이 이것으로 설명된다. 폭 입력이 없는 per-event 모델에서 −1.3 K만 나온 것과도 맞는다.
- **의미:** 비교기 회계를 고치면 ren 전력이 크게 줄어, 처음부터 열점이 exu 등일 수 있다. 심사에서 "ren 열점은 McPAT artifact"라는 반론이 나올 수 있으므로 stock과 corrected 두 숫자를 같이 보고해야 한다.
- **bypass 구현 시 이중 계산 주의:** bypass된 read를 `rename_reads`에서 빼면 McPAT이 그 DCL 에너지까지 같이 뺀다. DCL은 모든 lookup에, RAT 배열은 bypass되지 않은 read에만 매기도록 고쳐야 한다. 포트 수(12R/6W)와 checkpoint 수도 stock McPAT에서는 입력으로 표현할 수 없다(코드 수정 필요).
- **상태:** 우리 McPAT 사본에서 아직 확인하지 않음.

## 3. 후보별로 덧붙일 구조

### 후보 1. power-aware rename (RAT bypass + 포트 축소)

| 덧붙일 구조 | 작용 | 문헌 수치 | gem5 | 시너지 이유 |
|---|---|---|---|---|
| **IQ wakeup gating** (rename이 dispatch 때 ready 여부를 넘김) | exu (instruction scheduler) | wakeup 에너지 −90.7%, wakeup은 전체 에너지의 14.9%, 성능 영향 미미 ([Folegnani & González, ISCA'01](https://upcommons.upc.edu/entities/publication/8d344523-6bdd-4d91-a41a-042742a4db7a)) | counter (IQ 안 not-ready source slot 수 × broadcast) | rename의 정보로 exu를 낮춰 한계를 올림 |
| **RF read skip** (intra-group 의존 = bypass로 받을 operand) | exu (register file) | 6R 포트로 16R/8W 대비 ED 9% 개선 ([Park, Powell & Vijaykumar, MICRO'02](https://microarch.org/micro35/abstracts/ReducingRegister_abstract.html)) | counter (producer가 bypass 창 안에 writeback한 operand 수) | RAT bypass가 찾은 의존이 그대로 힌트가 됨. 예측기 불필요 |
| **near-first DCL gating** | ren (비교기) | 인접 명령 의존 55%, 거리 3 이내 87% (Moshovos TR). 게이팅 자체는 미평가 | counter (source마다 실제 비교 수) | 68% 쪽을 줄이는 유일한 방법. bypass와 같은 비교기 출력을 씀. 단 2절의 회계 보정과 분리해서 보고해야 함 |
| **wrong-path fetch gating** (low-confidence branch) | ren 이벤트 자체 제거 | wrong-path −38%, 성능 ~1% ([Manne, ISCA'98](https://www-old.cs.utah.edu/~rajeev/cs7810/papers/manne98.pdf)); squashed 작업이 전력의 ~28% ([Aragón, HPCA'03](https://www.cs.ucr.edu/~gupta/hpca9/HPCA-PDFs/10-aragon.pdf)) | fetch.cc 수정 ~1주 | 이벤트를 없애므로 McPAT과 per-event 모델이 같은 결론. PARSEC squash 비율이 낮으면 효과 작음 |
| RAT translation latch | ren (RAT 배열) | RAT 에너지 −30%, slowdown 없음 ([Kucuk et al.](https://www.research.ed.ac.uk/en/publications/energy-efficient-register-renaming/), 요약문 수치) | counter | RAT 몫(32%)만 줄어 작음 |

- **역시너지:** width 축소와 같이 쓰면 bypass 비율이 떨어진다. 거리 1 의존이 group 안에 있을 확률이 87.5%에서 75%로 준다(추정). 그러니 "width 4 + bypass" 조합은 피한다. load-op fusion도 bypass와 같은 임시 레지스터 의존을 먹으므로 겹친다.

### 후보 2. 적응형 rename width

- **memory-phase 신호는 버린다:** LLC miss 동안 ROB가 차서 rename이 이미 멈춰 있다([Karkhanis & Smith, ISCA'04](https://sites.coecis.cornell.edu/isca50retrospective/files/2023/06/KARKHANIS_2004_FIRST.pdf)). 줄일 활동이 거의 없다. 기존 stats(ROBFullEvents, stall 구간의 renamed/cycle)로 확인할 수 있다.
- **대체 신호:** ILP나 IQ 점유율이다. 예로 pipeline balancing(IQ 전력 −23%, exu 전력 −13%, 1–2% 손실, 요약문 수치)과 IQ 점유율 기반 fetch gating(IQ 에너지 −54%, [Buyuktosunoglu et al., ISCA'03](https://dblp.org/rec/conf/isca/BuyuktosunogluKAB03))이 있다.
- **반드시 붙일 구조:** 포트 절반을 실제로 power-gate하는 분할 RAT. 이것이 없으면 동적 throttle은 접근당 에너지를 줄이지 못한다(Safi et al.). 평가는 "width 4 모드 시간 비율 × McPAT 4-port 에너지"로만 주장한다.
- **exu 짝:** IQ/ROB/LSQ resizing. 합쳐서 전력 −53%, 5% 손실([Ponomarev et al., MICRO'01](https://www.microarch.org/micro34/abstracts/ponomarev.html)).

### 후보 3. hottest-k core DVFS

- **x86 FS 제약:** OS가 쓰는 EnergyCtrl 장치와 cpufreq 드라이버는 ARM 전용이다. 그래서 x86에서는 run마다 core clock을 고정하거나, 작은 C++ controller로 clock domain을 직접 바꾸는 방법만 된다. core별 voltage domain도 따로 만들어야 한다.
- **criticality 시너지:** 뜨거운 core가 barrier에서 기다리는 core라면 거의 공짜로 늦출 수 있다(TCP 에너지 −15%, slowdown 미미: [Bhattacharjee & Martonosi, ISCA'09](https://mrmgroup.cs.princeton.edu/papers/abhattac-isca2009.pdf); thrifty barrier −17%, ~2%: [Li et al., HPCA'04](https://sites.rochester.edu/michaelhuang/wp-content/uploads/2023/03/hpca04.pdf)).
- **하지만:** futex barrier면 기다리는 core는 halt한다. 그러면 가장 뜨거운 core = 가장 바쁜 core = critical core라서, "뜨겁지만 안 중요한" core가 없을 수 있다. 기존 stats로 core별 peak 온도와 idle/quiesce cycle의 상관부터 봐야 한다.
- **hybrid:** DVS + fetch gating은 DVS 단독보다 DTM overhead가 약 25% 적다([Skadron et al., TACO'04](https://www.cs.virginia.edu/~skadron/Papers/thermal_taco04.pdf)).

### 후보 4. ren 분할

- **정정:** 앞 보고서의 "ren 상승분 최대 ~50% 감소"는 이 열 모델에서 틀렸다. 반 면적 두 블록이 각자 반 전력이면 전력 밀도가 같아 온도도 같다(ΔT ≈ R_vert × 블록 자체 전력).
- **효과가 나는 경우:** (a) ren을 복제해 면적을 더하고 번갈아 쓰는 경우([Heo et al.](https://groups.csail.mit.edu/cag/pub/scale/papers/actmigration-islped2003.pdf), −12.4 °C, 면적 증가). (b) 논리 레지스터 기준 banking으로 접근당 에너지를 줄이는 경우(bank 충돌 stall 모델 필요, 수치 있는 문헌 못 찾음).
- **판단:** (a)는 floorplan 변경 반론이 더 커지고, (b)는 후보 1의 포트 축소와 같은 비용을 겨냥해 더할 게 적다. 보류.

## 4. 새 순위

| 순위 | 조합 | 겨냥 | slowdown | 평가 방법 |
|---|---|---|---|---|
| 1 | **rename-informed gating**: RAT bypass + IQ wakeup gating + RF read skip (+ near-first DCL) | ren + exu 동시 (−7.6 K bound 방향) | ~0.5% (포트 축소 stall만) | counter run 한 번 + 후처리 |
| 2 | 1위 + wrong-path fetch gating | ren·exu 이벤트 자체 | +~1% | squash 비율 확인 뒤 |
| 3 | ILP 신호 adaptive width + 포트 gating + IQ resizing | ren + exu | 2–5% | 2–3일 구현 + run |
| 4 | hottest-k DVFS (+criticality) | core 전체 | 미정 | 온도-idle 상관 확인 뒤 |
| 5 | ren 복제/banking | ren | – | 보류 |

- **1위 예상치:** exu 안에서 IQ wakeup과 RF read가 차지하는 비율에 달려 있다. 1절의 선형 추정(exu 1%당 −0.095 K)에 McPAT exu 분해를 대입해야 숫자가 나온다. 지금은 범위를 말할 근거가 없다.

## 5. gem5 없이 먼저 할 일

1. 우리 McPAT 사본에서 DCL 회계(비교기 수, 폭, read당 매기는 방식)를 확인한다. 고친 DCL로 baseline을 다시 계산해 열점이 여전히 ren인지 본다.
2. McPAT exu 분해(print_level 5)에서 instruction scheduler, register file, ALU, result bus 비율을 본다.
3. 기존 stats에서 세 가지를 본다: squash 비율(renamed − committed), ROB-full 구간의 rename 활동, core별 온도와 idle cycle의 상관.
4. `bound.py`로 ren × exu 격자(ren 10–40%, exu 5–20%)를 돌려 조합 상한표를 만든다.

이 결과로 1위 조합의 go/no-go를 정한다. 그다음 단계인 counter run은 gem5 실행이다.

수치 중 일부(Bahar & Manne, Kucuk 30%, Aragón 14%)는 논문 본문이 아닌 검색 요약에서 나왔다. 인용 전에 원문을 확인해야 한다.

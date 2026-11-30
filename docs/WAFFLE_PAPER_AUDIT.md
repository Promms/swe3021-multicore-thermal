# WaFFLe 구현의 논문 정합성 점검

- 대상 논문: [WF] S. Chakraborty, M. Själander, "WaFFLe: Gated Cache-Ways with Per-Core Fine-Grained DVFS for Reduced On-Chip Temperature and Leakage Consumption", ACM TACO 18(4), Article 55, 2021
- 대상 코드: `main` `d2f5348` + 이 브랜치(`waffle-paper-audit`)
- 방법: 논문의 Algorithm 1·2와 3·4·5절 문장을 코드(패치·정책·전력 모델)와 한 줄씩 대조했다. 실행 결과가 필요한 항목은 `results/EXPERIMENTS.md`의 확정 결과를 근거로 썼다. 이 점검을 위해 새로 돌린 시뮬레이션은 없다.

판정 표기:

| 표기 | 뜻 |
|---|---|
| ✅ 일치 | 논문과 같다 |
| 🔁 의도된 차이 | 다르지만 근거가 코드나 문서에 있다 |
| ⚠️ 차이 → 수정 | 이 브랜치에서 고쳤거나 논문 그대로 쓰는 옵션을 추가했다 |
| ❓ 논문 모호 | 논문 안에서 서로 다르거나 값이 없다. 해석을 적었다 |
| ✖ 불일치 | 결과가 논문과 다르다. 원인은 추정이다 |

## A. Way 끄기 ([WF] 3.1, Algorithm 1)

| # | 논문 | 구현 위치 | 판정 |
|---|---|---|---|
| A1 | 구간(Interval)마다 뱅크별로 따로 판단 (L3–4) | `p2_fs.py` `waffle_record`: 2M cycle(`way_steps`)마다 16개 뱅크 각각 `waffle_policy.decide` | ✅ |
| A2 | Interval = 2M cycle (4절) | `way_steps = 2_000_000 // args.trace` | ✅ |
| A3 | ratio = #misses(B)/#accesses(B) (L5) | 분모는 LLC `m_demand_accesses`. 분자는 기본값이 **메모리에서 가져온 횟수**(LLC가 NP 상태에서 시작한 fetch = 1차 미스만) | ⚠️ → `--way-miss demand` 추가 |
| A4 | POWER_DOWN 0.025, POWER_UP 0.04 (4절) | `waffle_policy.py` | ✅ |
| A5 | ratio < POWER_DOWN이고 꺼진 way < WayLimit이면 한 way 끄기, ratio > POWER_UP이고 꺼진 way가 있으면 한 way 켜기 (L6, L20) | `decide()` | ✅ |
| A6 | WayLimit 값 | 논문에 값이 없다. 구현은 뱅크당 8(16-way의 절반) | ❓ (`waffle_policy.py`에 "Ours" 명시) |
| A7 | `#Off_ways`가 칩 전체인지 뱅크별인지 | Algorithm 1은 카운터 하나지만 "For each bank" 안에서 쓴다. 구현은 뱅크별 | ❓ 뱅크별 해석이 자연스럽다 |
| A8 | 접근이 0인 뱅크 | 논문에 없음(비율이 정의되지 않음). 구현은 그대로 둔다 | 🔁 |
| A9 | victim way는 뱅크 가장자리(edge)에서 고른다 (L7) | `wayOff`: 가장 높은 번호의 켜진 way. 물리 위치는 전력·열 모델에서 정한다(D3) | ✅ (번호 = 가장자리로 약속) |
| A10 | 끄는 동안에도 뱅크는 요청을 처리하고, 미스로 인한 교체는 victim way를 고르지 않는다 | `setWayEnabled(way,false)` 직후부터 새 블록을 받지 않고(`cacheProbe`), 한 cycle에 한 set씩 비운다(`wayWalk`) | ✅ |
| A11 | 경우 ① CN(clean, 비MRU) → 무효화 | `waySet`: `cn(victim)` → evict | ✅ |
| A12 | 경우 ② dirty 또는 MRU이고 CN이 있으면 CN 자리에 옮긴다 | CN 중 LRU를 골라 교환하고 그 CN을 내보낸다. 빈 way가 있으면 그쪽을 먼저 쓴다(내보내기 없음) | ✅ (빈 way 우선은 논문에 없는 무해한 보완) |
| A13 | 경우 ③ clean MRU, CN 없음 → 무효화 | `wayMruEvicted` | ✅ |
| A14 | 경우 ④ dirty, CN 없음 → write-back | `wayDirtyEvicted` (+ L1이 exclusive로 가진 clean 블록은 `wayExclusiveEvicted`로 따로 셈) | ✅ |
| A15 | MRU 정의 | set 안에서 `getLastAccess()`가 가장 큰 블록 | ✅ |
| A16 | 모든 set을 비운 뒤 way를 끈다 (L17) | `wayCheck`: 대기 중인 내보내기가 0이고, 끝까지 돌았을 때 남은 블록이 없으면 gated | ✅ |
| A17 | 켤 때 | 가장 최근에 끈 way를 빈 상태로 켠다 | ✅ |
| A18 | 교체 정책 LRU (Table 1) | `--lru` (`mesi_three_level_mesh.py`, 사설 L2와 LLC) | ✅ |
| A19 | 본문 3.1은 "미스율의 (상대) 변화"가 임계보다 작거나 크면 끄고 켠다고 쓴다. Algorithm 1은 미스율 자체를 임계와 비교한다 | 구현은 Algorithm 1(미스율 자체)을 따른다 | ❓ 논문 안의 불일치. Algorithm 1과 4절의 임계값 설명(miss ratio 1–9%, 평균 2.75%)이 미스율 자체 해석과 맞는다 |

**A3 상세 (이번 수정):**
- **Ruby 소스로 확인한 사실:** `MESI_Two_Level-L2cache.sm`(3단계 구성의 LLC도 이 파일)에서 `uu_profileMiss`가 불리는 곳은 두 종류다. (a) NP에서 GETS/GET_INSTR/GETX가 와서 fetch를 시작하는 1차 미스, (b) IS/ISS 상태(fetch 진행 중)에 GETS/GET_INSTR가 합류하는 2차 미스. IM 상태나 IS 상태에서 GETX가 오면 stall하므로 미스로 세지 않는다.
- **차이:** 기존 분자(fetch 수)는 (a)만 센다. 논문의 #misses(B)는 LLC 미스이므로 (a)+(b)이고, 이는 Ruby의 `m_demand_misses`와 같다. 분모 `m_demand_accesses`도 같은 카운터 묶음이라 짝이 맞는다.
- **영향 크기:** `EXPERIMENTS.md` 6.3절에 따르면 메모리 요청의 98% 이상이 첫 요청이다. 그래서 두 정의의 차이는 미스 수 기준 수 % 이내일 것으로 본다(추정). 그래도 임계 근처에서 끄기·켜기 결정이 바뀔 수 있다.
- **수정:**
  - `p2_fs.py --way-miss demand`를 추가했다. 기본값은 기존과 같은 `fetch`라서, 확정된 결과와 비교할 수 있다.
  - `waffle.json`에 `miss_source`를 기록하고, `waffle_replay.py`가 같은 정의로 다시 계산한다.
  - 미스 단위 DVFS가 쓰는 fetch 카운터는 바꾸지 않았다(C2 참고).

## B. 포함형 계층 처리 ([WF] 3.1.3)

| # | 논문 | 구현 | 판정 |
|---|---|---|---|
| B1 | clean 블록을 LLC에서 무효화하기 전에 공유자(L1) 사본을 무효화한다 | 내보내기를 프로토콜의 replacement 경로(`L2_Replacement*`)로 보낸다. 이 경로가 공유자 무효화를 한다 | ✅ |
| B2 | 경우 ④는 local 사본을 먼저 LLC로 write-back한 뒤 내보낸다 | 같은 replacement 경로(MT 상태에서는 L1 데이터 회수 후 write-back) | ✅ |
| B3 | 블록이 transient 상태이면? (논문에 없음) | power queue가 기다렸다가 다시 시도한다(`wayBusy`) | 🔁 보완 |

## C. 미스 단위 DVFS ([WF] 3.2, Algorithm 2)

| # | 논문 | 구현 위치 | 판정 |
|---|---|---|---|
| C1 | LLC 디렉터리에 그 주소의 엔트리가 없을 때만(global isolated miss) 적용 (L6–12) | `fm_noteFetch`: LLC가 NP 상태에서 메모리 fetch를 시작하는 세 전이(GETS/GET_INSTR/GETX)에서만 호출. IS/ISS 합류(2차 미스)에서는 부르지 않는다 | ✅ |
| C2 | local isolated(코어 MSHR 미할당) 조건 | 같은 블록에 대한 코어의 두 번째 요청은 사설 캐시 MSHR/TBE에서 합쳐져 LLC에 오지 않는다. 그래서 C1이 이 조건까지 포함한다 | ✅ |
| C3 | I-miss와 D-miss 모두 (그림 8: "L1 (D/I) miss") | GET_INSTR 포함 | ✅ |
| C4 | 요청 코어 (bit vector의 요청자) | `machineIDToNodeID(Requestor)`. 한 코어만 읽게 한 시험에서 65,551 vs 기대 65,536 (`EXPERIMENTS.md` 5.1) | ✅ |
| C5 | 통지 지연 hop당 1 cycle, 4×4 최악 6 cycle (3.2.2) | `hop = 333ps`, XY 거리 | ✅ |
| C6 | 낮출 때는 주파수를 먼저 내리고 전압을 내린다. 올릴 때는 전압을 먼저 올리고 주파수를 올린다 | 주파수는 통지 시점에 1.2 GHz로 낮춘다. fetch 시작 후 57 ns에 전압 상승(13 ns)을 시작하고, 70 ns에 3 GHz로 돌아간다 | ✅ |
| C7 | 동작점 1.12 V/3.0 GHz, 0.76 V/1.2 GHz, VR 20 mV/ns → t_vr ≈ 13 ns, 메모리 70 ns 고정 | `FG_POINT`, `ramp=13ns`, `period=57ns`, off-chip 70 ns | ✅ |
| C8 | DVFS_PERIOD 동안 낮추고, 새 isolated miss가 오면 카운터를 갱신한다 (L20) | `miss()`: NOTICE/LOW 상태에서 `upStart = max(upStart, now+period)`. 상승 중이었으면 다시 내린다(추가 ramp 계산) | ✅ |
| C9 | 전압 전환 에너지: 2×t_vr 동안 총 44 nJ (VR + 전환 중 코어) | 전환 중 코어 전력은 V² 평균으로 따로 계산하고, VR 손실은 down/up 한 쌍당 8 nJ(`FG_SWITCH_J`)로 둔다 | 🔁 대략 맞음: 논문 기준 코어 337 nJ/70 ns ≈ 4.8 W에 전환 중 f·V² 비율을 곱하면 약 35 nJ, 44 − 35 ≈ 9 nJ (손계산, 추정) |
| C10 | VR 자체 소비 0.106 W(0.76 V) / 0.168 W(1.12 V) (4절) | 모델에 없음 | 🔁 논문도 "marginal"이라 함. 모든 실행에 같은 크기라면 비교에는 거의 영향이 없다 |

## D. 전력·온도 모델 ([WF] 4절, 5.2절)

| # | 논문 | 구현 | 판정 |
|---|---|---|---|
| D1 | 누설은 각 블록의 직전 구간 온도로 계산 (McPAT 균일 온도 한계 보완) | `p2_thermal.Stepper`: 기록 k의 누설을 기록 k−1 끝 온도로 계산 | ✅ |
| D2 | 꺼진 way는 누설 없음 (power gating) | 뱅크 누설을 꺼진 way 하나당 `WAY_LEAK=(1−0.6128)/8`만큼 줄인다(태그·주변 회로는 남김) | 🔁 근거 `p2_thermal.py` 주석(McPAT 비교) |
| D3 | 가장자리 way를 꺼서 코어 옆에 thermal buffer를 만든다 | floorplan은 뱅크를 블록 하나로 두고 누설을 균일하게 줄인다. 공간 효과는 따로 시험했고 차이 0.017 K였다(`EXPERIMENTS.md` 6.1) | 🔁 모델 단순화. 근거 있음 |
| D4 | 열 계산 간격 0.33 µs | 0.1M cycle = 33.3 µs | 🔁 McPAT 비용. 실리콘 시상수(ms)보다 충분히 짧다 |
| D5 | floorplan: HotFloorplan, McPAT 면적 | 직접 만든 4×4 타일 145블록, McPAT 면적 | 🔁 |
| D6 | HotSpot 6.0, 32 nm | HotSpot 7(uvahotspot), 22 nm | 🔁 32 nm는 이 모델에서 열 폭주(`EXPERIMENTS.md` 2.4) |
| D7 | (재현성) FG-DVFS 코어의 누설 표 `energy/leakage_fg` | 코드는 읽는데 만드는 명령이 없었다 | ⚠️ → `p2_thermal leakage-fg` 추가 |

## E. 플랫폼 ([WF] Table 1)과 실행 방식

| 항목 | 논문 | 구현 | 판정 |
|---|---|---|---|
| ISA·코어 | Alpha 21364 OoO, issue 8, ROB 200, 물리 레지스터 80/72 | x86 O3, 폭 8, ROB 200, 레지스터 168/168 | 🔁 gem5에 Alpha가 없다. x86에서 80/72는 rename할 레지스터가 거의 남지 않는다(`p2_core.py`) |
| 실행 유닛 | 2 int/br, 1 mul, 1 fp, 1 ld/st | Haswell FU pool(정수 ALU 4 등) | 🔁 문서화가 없었음 → 이 문서에 기록 |
| V/f | 1.12 V/3.0 GHz, 0.76 V/1.2 GHz | 같음 | ✅ |
| L1 | I/D 64 KB 4-way, L1-D 3 cycle, MSHR 8 | 같음(측정 3 cycle, `number_of_TBEs=8`) | ✅ |
| LLC | 공유 L2, 타일당 1 MB 16-way, 12 cycle, LRU, SNUCA, 64 B | 공유 L3, 뱅크당 1 MB 16-way, LRU, 정적 인터리빙 | ✅ 용량·연관도 |
| 캐시 단계 | 2단계 (사설 L1 + 공유 L2) | **3단계** (사설 L2 256 KB 추가) | 🔁 의도된 차이지만 **way 정책 동작에 직접 영향**: 사설 L2가 LLC 접근 수(미스율의 분모)를 8.6배 줄인다(`EXPERIMENTS.md` 3.4). 논문 구성(2단계) WaFFLe 실행은 남은 작업 |
| LLC 총용량 | Table 1은 타일당 1 MB(16 MB). 5.1절과 Table 3은 기준이 "8 MB LLC" | 16 MB | ❓ 논문 안의 불일치. 5.4절에서 4 MB·16 MB를 "작은/큰 LLC"로 비교하므로 기준은 8 MB로 읽는 것이 맞아 보인다 |
| NoC | 4×4 mesh, 타일당 라우터 | Garnet 4×4 mesh, XY | ✅ |
| DRAM | 고정 70 ns | 같음 | ✅ |
| 공정·주위 온도 | 32 nm, 47 °C | 22 nm, 47 °C | 🔁 (D6) |
| 워크로드 | PARSEC 9개(Black, Body, Can, Ded, Fluid, Freq, Stream, Swap, X264; Table 2), large 입력, 16 스레드, ROI | PARSEC simlarge, 16 스레드, ROI. bodytrack·fluidanimate 2개 | 🔁 부분집합. 9개 체크포인트는 `team_p2.sh ckpt`로 만든다 |
| 측정 구간 | RoI 안의 연속 구간 80M cycle (4절, 그림 15, 각주 4 "epochs are contiguous within the RoI"). 3.2.2절 사전 분석만 "80M instructions". SimPoint 등 샘플링은 쓰지 않았고, 워밍업과 RoI 안 시작 위치는 적혀 있지 않다 | ROI 시작 체크포인트 → O3 워밍업 50M → 측정 100M cycle | 🔁 방식은 같다(RoI 연속 구간). 길이만 100M vs 80M, 워밍업은 빈 캐시 보정용 추가 |

## F. 논문 주장과 현재 판정 상태

`EXPERIMENTS.md` 5.4의 WC1–WC5에, 논문에 있으나 아직 정리되지 않은 주장을 더했다. 숫자는 모두 확정 결과(fluidanimate) 기준이다.

| 주장 | 논문 값 | 현재 판정 | 근거 / 남은 일 |
|---|---|---|---|
| way를 끌 때 옮길 곳 없이 내보내는 블록(③④)이 드물다 | 2% 미만 | 통과 | 0.24% |
| **경우 ②(이동)가 약 60%, 경우 ①(무효화)가 약 40% (3.1.2)** | 60% (47–88%) / 40% | **통과 (새 판정)** | 7,168개 중 ② 5,007 = 69.9%, ① 2,144 = 29.9% (`EXPERIMENTS.md` 5.3 수치로 계산) |
| 성능 손해가 GDP보다 작다 | IPS −2.5% vs GDP −6~−7% | 통과 | waffle −0.83%, GDP1 −2.9%, GDP2 −3.7% |
| NoC 트래픽·메모리 쓰기 증가가 GDP보다 작다 | | 통과 | NoC +0.96% vs +10.1/+16.6%, 메모리 쓰기 −2.7% vs +18.6/+55.3% |
| 최고 온도를 GDP보다 더 내린다 | −8.4 °C vs −6.1/−6.7 | 실패 | −0.11 K vs −1.24/−1.26 K |
| **평균 칩 온도 감소 (5.1)** | 5.0–6.2 °C | **미판정 → 판정 가능** | 기존 thermal.json의 면적 평균으로 계산 가능(이번 데이터 없음) |
| **공간 온도 편차(최고−최저) 감소 (Table 2)** | 평균 4.5 °C | **미판정** | 같은 데이터로 계산 가능 |
| **누설 에너지 감소 (5.2)** | 코어 28%, LLC 38% | **미판정** | 블록별 누설 기록으로 계산 가능 |
| **EDP 개선 (5.3)** | 25.2% | **미판정** | 같은 창 비교의 위상 문제(2.3) 때문에 PARSEC 끝까지 실행이 필요 |
| ws와 fgdvfs를 합치면 각각보다 낫다 (synergy) | | 판정 불가 | 두 워크로드 모두 한 기구만 동작 |
| **global isolated miss가 전체 LLC 미스의 19–50% (3.2.2)** | 19–50% | **불일치 추정** | 메모리 요청의 98% 이상이 첫 요청. 정의를 맞추려면 fetch 수 ÷ `m_demand_misses`를 계산해야 한다(`--way-miss demand` 실행 또는 기존 stats로 계산 가능) |
| **WS_WaFFLe vs WS_WB 성능 3% vs 5.5% (3.1.2)** | | 미판정 | WS_WB(이동 없이 write-back만 하는 비교 정책)가 구현되어 있지 않음 |

## G. 이 브랜치의 변경과 남은 작업

변경 (실행 검증 전, 코드만 수정):
1. `problem2/gem5/p2_fs.py`: `--way-miss {fetch,demand}`. 기본값 `fetch`는 기존 동작과 같다. `waffle.json`에 `miss_source`를 기록한다.
2. `problem2/gem5/waffle_replay.py`: `miss_source`에 따라 fetch 수 또는 `m_demand_misses`로 다시 계산한다. 이전 실행처럼 `miss_source`가 없으면 `fetch`로 본다.
3. `problem2/p2_thermal.py`: `leakage-fg` 모드 (`energy/leakage_fg/leakage.json` 생성).

남은 작업 (실행 필요):
- bodytrack waffle 재실행 (`EXPERIMENTS.md` 5.2)
- `--way-miss demand`로 한 번 돌려 결정 차이 확인 (A3)
- 기존 결과에서 평균 온도·공간 편차·누설 감소를 계산해 F표 채우기
- 논문 구성(2단계 캐시) WaFFLe 실행 경로: 현재 `p2_fs.py`가 WaFFLe을 3단계로 제한하고, 전력 모델(`p2_mcpat`/`p2_energy`)의 2단계 지원 여부를 확인해야 한다
- WS_WB 비교 정책 (논문 그림 6·7)

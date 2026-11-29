# Haswell 기준 코어 대응표 (초안, 2026-11-10)

gem5와 McPAT에 같은 코어를 쓰기 위해, Haswell(Core i7-4770) 사양을 하나의 출처 묶음에서 가져와 두 도구의 값으로 옮긴다. 아직 코드에는 반영하지 않았다.

## 출처

| 약칭 | 자료 |
| --- | --- |
| HC25 | P. Hammarlund (Intel), "4th Generation Intel Core Processor, codenamed Haswell", Hot Chips 25, 2013 |
| QCon | R. Rajwar (Intel), "Going Under the Hood with Intel's Next Generation Microarchitecture Codename Haswell", QCon SF 2012 |
| IOM | Intel 64 and IA-32 Optimization Reference Manual, 문서 356477 (Haswell 장) |
| RWT | D. Kanter, "Intel's Haswell CPU Microarchitecture", RealWorldTech, 2012 |
| Agner | A. Fog, The microarchitecture of Intel, AMD and VIA CPUs (Haswell 장) |
| Akram | A. Akram, L. Sawalha, "Validation of the gem5 Simulator for x86 Architectures", SC19 PMBS. 구성 커밋 `f86d8bc0` (base_config), `7c78409c` (calib_config), [aakahlow/gem5Valid_Haswell](https://github.com/aakahlow/gem5Valid_Haswell) |
| SKU | Intel 제품 사양: i7-4770 3.4 GHz, 4코어, L3 8 MB, DDR3-1600 2채널, TDP 84 W, 22 nm, die 177 mm²(4C+GT2) |

Akram의 calib_config는 그들이 함께 고친 gem5 소스(이번 프로젝트에는 없음)에 맞춰 보정한 값이라 쓰지 않는다. 문서 기반인 base_config만 참고한다.

## 1. 코어

| 항목 | Haswell | 출처 | gem5 v25.1 (지금 → 바꿀 값) | McPAT |
| --- | --- | --- | --- | --- |
| Clock | 3.4 GHz | SKU | 3 GHz → 3.4 GHz | `clock_rate`, `target_core_clockrate` |
| ROB | 192 | HC25, IOM | `numROBEntries` 192 (같음) | `ROB_size` |
| Scheduler | 60 (통합) | HC25 | `IQUnit.numEntries` 64 → 60 | `instruction_window_size` + `fp_…` (int·FP 분할 필요) |
| Load / store buffer | 72 / 42 | HC25 | `LQEntries` / `SQEntries` 32/32 → 72/42 | `load_buffer_size` / `store_buffer_size` |
| Physical register | int 168, FP·vector 168 | HC25 | `numPhysIntRegs` / `numPhysFloatRegs` 256/256 → 168/168 | `phy_Regs_IRF_size` / `FRF_size` |
| Allocation queue | 56 | HC25 | `fetchQueueSize` 32 → 56 | `instruction_buffer_size` |
| Fetch buffer | 16 B/cycle (legacy decode 경로) | RWT, Agner | `fetchBufferSize` 64 → 16 | (해당 없음) |
| Pipeline 단계 | 14~19 (uop cache hit/miss), 분기 예측 실패 15~20 cycle | Agner, Akram | 단계 지연을 Akram base_config로: fetch→decode 2, decode→rename 3, rename→IEW 4, issue→execute 2, IEW→commit 4 | `pipeline_depth` 19 (gem5에 uop cache가 없어 늘 legacy 경로) |
| 분기 예측기 | 비공개 | — | Tournament (Akram: global 4096, choice 4096, local 2048), BTB 4096, RAS 16 | predictor 표, BTB, RAS |
| Memory dependence 예측 | 있음, 세부 비공개 | RWT | gem5 기본 Store Sets 유지 | (모델 없음) |

### 실행 유닛

Haswell은 port 8개다(HC25, IOM). gem5는 op class별로 유닛을 정하므로 port 표를 유닛으로 옮긴다. 아래 개수는 port 표에서 유도한 것이고 Akram base_config와 일부 다르다(Akram은 SIMD 4, FP 덧셈 4로 둠).

| 기능 | Haswell port | gem5 유닛 (지금 → 바꿀 값) | latency (Akram base_config, Agner 기반) | McPAT |
| --- | --- | --- | --- | --- |
| 정수 ALU | p0, p1, p5, p6 | IntALU 6 → 4 | 1 | `ALU_per_core` 4 |
| 정수 곱셈 | p1 | IntMultDiv 2 → IntMult 1 | 4 | `MUL_per_core` 1 |
| 정수 나눗셈 | p0 | → IntDiv 1 | x86은 microcode 반복이라 gem5 관례대로 1 | (MUL에 포함) |
| FP·SIMD FMA/곱셈 | p0, p1 | FP_MultDiv 2 + SIMD 일부 → FP·SIMD 곱셈 2 | 5 | `FPU_per_core` 2 |
| FP·SIMD 덧셈 | p1 | FP_ALU 4 + SIMD 일부 → FP·SIMD 덧셈 1 | 3 | (FPU 2에 포함으로 근사) |
| FP 나눗셈·제곱근 | p0, 비파이프라인 | → FP 나눗셈 1 | 15 / 10~15 | (FPU에 포함) |
| 정수 SIMD | p0, p1, p5 | SIMD 4 → 정수 SIMD 3 | 1 (shift 2, 곱셈 5) | 모델 없음 |
| Load | p2, p3 | RdWrPort 4 → ReadPort 2 | — | `memory_ports` (아래) |
| Store | 주소 p2/p3/p7, 데이터 p4 | → WritePort 1 | — | |

x86 SSE 연산은 gem5에서 `Simd*` op class로 분류되므로, FP 덧셈·곱셈 유닛에 `SimdFloatAdd`, `SimdFloatMult` 등을 함께 넣어야 Haswell port 구성이 반영된다. 지금 gem5 기본 SIMD 유닛은 50종 연산을 모두 1 cycle에 처리한다.

### Cache port

| 항목 | Haswell | gem5 | McPAT |
| --- | --- | --- | --- |
| L1D 접근 | cycle당 load 2 + store 1, bank conflict 없음 | `cacheLoadPorts` 200 → 2, `cacheStorePorts` 200 → 1 | `memory_ports`는 read/write 겸용 port 수 하나만 받음. gem5와 같은 처리량을 내려면 3 |

## 2. Cache와 메모리

| 항목 | Haswell | 출처 | gem5 (지금 → 바꿀 값) | McPAT |
| --- | --- | --- | --- | --- |
| L1I | 32 KB 8-way | HC25 | 같음, latency 1 → 4 | `icache_config` |
| L1D | 32 KB 8-way, load-to-use 4 cycle | HC25 | 같음, latency 1 → 4 | `dcache_config` |
| L2 | 코어당 256 KB 8-way, 11 cycle (Akram 12) | HC25 | 공유 2 MiB 16-way 10 cycle → 코어별 256 KiB 8-way, tag·data 8 cycle (Akram base_config. L1 경로를 더하면 약 12 cycle) | `Private_L2` = 1, `L2_config` × 코어 수 |
| L3 | 공유 8 MB 16-way, 약 34~36 cycle | SKU, IOM, Akram | 없음 → 공유 L3, tag·data 22 cycle (Akram base_config) | `number_of_L3s` 1, `L3_config` (Xeon.xml에 틀 있음) |
| 메모리 | DDR3-1600 2채널 | SKU | DDR4-2400 2채널 → `DualChannelDDR3_1600` | MC 800 MHz, 채널당 12.8 GB/s |
| TLB | ITLB 128 4-way, DTLB 64 4-way, L2 TLB 1024 8-way | HC25 | ITLB 64 → 128, DTLB 64. gem5 x86에는 L2 TLB가 없음 | `itlb`, `dtlb` |
| 연결망 | ring | RWT | crossbar | McPAT NoC는 bus 또는 mesh만 지원. 근사 필요 |

gem5 stdlib의 classic cache에는 L1·전용 L2·공유 L3 구성이 없다. `PrivateL1PrivateL2CacheHierarchy`에 공유 L3를 더한 계층을 직접 만든다(classic cache 부품 재사용, gem5 재빌드 불필요).

## 3. 공정과 전압 (McPAT 전용)

| 항목 | Haswell | McPAT 1.3 | 비고 |
| --- | --- | --- | --- |
| 공정 | 22 nm tri-gate | 22 nm 지원. ITRS 예측치 기반 double-gate 소자 (`cacti/technology.cc:1362`) | 실제 공정과 다른 소자 모델 |
| 전압 | 비공개 | 22 nm HP 기본 0.8 V. XML `vdd`를 주면 그 값으로 덮어씀 (`core.cc:4424`) | 결정 필요 (아래) |
| `longer_channel_device` | 비공개 | 0 또는 1 | 영향 큼 (45 nm에서 −31%) |
| leakage 계산 온도 | — | XML `temperature` | HotSpot 결과에 맞춰 정함 |

## 4. 바꾸면 따라오는 코드 수정

- **gem5 실행 설정**: 코어 파라미터, 유닛 pool, 단계 지연, cache port, 3단 cache 계층, DDR3-1600, 3.4 GHz.
- **Adapter A**: 전용 L2와 L3, `memory_ports` 3, `FPU_per_core` 2, `pipeline_depth` 19, 22 nm, 전압.
- **Adapter A의 clock 검사**: 3.4 GHz는 gem5에서 294 ps 주기(3401.36 MHz)가 되고, McPAT은 MHz 정수만 받아 3401이 된다. 오차가 약 106 ppm이라 지금의 2 ppm 허용치에 걸린다. 허용치를 조정하거나 clock을 다시 정해야 한다.
- **Adapter B**: L3 블록 추가, 전용 L2를 코어 블록에 포함할지 결정.

## 5. 결정 사항 (2026-11-10)

| 항목 | 결정 | 이유와 영향 |
| --- | --- | --- |
| decode·rename·dispatch·writeback width | 8 고정 | Haswell의 rename은 fused uop 4개라 4로 두면 width 스윕의 8-wide가 rename에서 막힌다. 스윕을 살리기 위해 지금처럼 8로 고정하고, Haswell과 다르다는 점을 보고서에 적는다 |
| 공유 L3 크기 | 8 MB 고정 (1/4/8코어 모두) | 교수님 지시("다른 것은 고정")를 따른다. 실제 Haswell은 코어당 2 MB slice라 코어 수에 비례한다 |
| Cache prefetcher | 끔 | gem5 prefetcher는 Haswell의 것과 다르므로, Gutierrez et al.처럼 꺼서 모델 차이를 줄인다. gem5 stdlib cache에 기본으로 붙은 prefetcher를 명시적으로 제거해야 한다 |
| 전압 | McPAT 22 nm 기본 0.8 V, gem5 voltage domain도 0.8 V | Intel이 동작 전압을 공개하지 않는다. McPAT 22 nm 소자 모델의 기준 전압을 쓴다 |

## 6. 구현 (2026-11-10)

- 값은 [configs/core_haswell.json](../configs/core_haswell.json)에 있고, gem5 실행 설정과 adapter가 이 파일을 읽는다. 코드에는 구성 값을 두지 않는다.
- McPAT `FPU_per_core`는 FP 곱셈을 실행하는 유닛 수(FMA 2), `memory_ports`는 load·store 유닛 수(3)로 센다.
- McPAT은 prefetcher가 없어도 prefetch buffer를 만들고, 0이나 1 entry면 "no valid data array organizations found"로 실패한다. prefetcher를 끈 cache에는 McPAT이 받는 최소값 2를 넣는다(`power_thermal.json`의 `absent_prefetch_buffer_entries`). 2와 4의 차이는 칩 면적 0.6%였다.

## 7. 시범 실행 (blackscholes, 4코어, 4-wide)

`results/haswell-pilot/blackscholes_c4_w4`, 통합 결과 `results/haswell-pilot/integrated-v2-blackscholes_c4_w4`. 같은 구성의 예전 gem5 기본 코어 결과와 비교한다.

| 항목 | 예전 (gem5 기본, 45 nm) | Haswell 기준 (22 nm) | 공개 Haswell 수치 |
| --- | --- | --- | --- |
| ROI 시간 | 17.76 ms | 38.99 ms | — |
| 코어당 IPC (ISA 명령) | — | 0.26 | — |
| 모델 칩 면적 | 442.1 mm² | 112.7 mm² (코어 4 × 15.5, L3 41.4, uncore 9.2) | 4코어 die 177 mm² (GPU·I/O 포함) |
| 평균 전력 | 94.6 W | 12.5 W (dynamic 5.0, leakage 7.5) | TDP 84 W (GPU 포함, 최대 부하 기준) |
| 최고 정상상태 온도 | 40.26 °C | 28.56 °C | — |

- blackscholes 출력(가격 4096개)은 예전 실행과 같다.
- 시뮬레이션 시간은 29분(부팅 20.6분, ROI 8.2분)으로 예전 25분보다 조금 길다.
- 면적은 공개 die와 같은 크기 단위로 들어왔다. GPU·I/O를 뺀 CPU 부분 면적은 공개 자료로 확인하지 못했다.
- 위 표는 leakage를 350 K에서 한 번만 계산한 값이다. 아래 8절의 온도 반복 계산을 넣은 뒤에는 값이 바뀐다.
- 전력은 TDP보다 훨씬 낮다. 0.8 V 가정, ROI 동안 코어 활성 비율 23~70%, blackscholes simsmall의 짧은 ROI가 함께 작용한 것으로 보이며, 원인별 크기는 재지 않았다. TDP는 GPU를 포함한 최대 부하 기준이라 직접 비교 대상이 아니다.

## 8. Leakage 온도 반복 계산 (2026-11-10)

McPAT은 입력 온도(XML `temperature`)에서 leakage를 계산하는데, 처음 가정한 350 K(77 °C)와 HotSpot 결과(약 29 °C)가 맞지 않았다. `integrate_pilot.py`가 HotSpot의 최고 블록 온도를 McPAT에 다시 넣고, 그 온도가 바뀌지 않을 때까지 McPAT부터 다시 돌린다. gem5는 다시 돌리지 않는다.

- McPAT은 300~400 K, 10 K 단위만 받는다(`cacti/io.cc:1547`, 각 모듈이 `round(T/10)*10`). HotSpot 온도를 이 격자로 반올림하고, 범위를 벗어나면 끝값을 쓴다.
- McPAT은 칩 전체에 온도 하나만 받으므로 가장 뜨거운 블록의 온도를 쓴다. 나머지 블록의 leakage는 조금 크게 잡힌다.
- 조건은 `power_thermal.json`의 `leakage_feedback`에 있고 model_id를 `haswell-like-22nm-v2`로 올렸다.

시범 실행(blackscholes 4코어 4-wide) 재통합 결과, `results/haswell-pilot/integrated-v3-blackscholes_c4_w4`:

| 회차 | McPAT 온도 | 전체 전력 | leakage | HotSpot 최고 온도 |
| --- | --- | --- | --- | --- |
| 1 | 350 K | 12.47 W | 7.47 W | 301.71 K (28.56 °C) |
| 2 | 300 K | 9.24 W | 4.25 W | 300.93 K (27.78 °C) |

2회차에서 다음 온도도 300 K라 멈췄다. Leakage가 43% 줄어 전체 전력이 26% 줄었고, dynamic(4.99 W)과 면적(112.7 mm²)은 그대로다.

## 9. 주변 온도를 HotSpot 기본값 45 °C로 (2026-11-10)

`power_thermal.json`의 주변 온도가 25 °C(298.15 K)였는데, 이는 HotSpot `example1` 설정의 기본값 45 °C(318.15 K, 케이스 내부 공기 가정, `examples/example1/example.config:82`)를 근거 없이 바꾼 값이었다. 기본값으로 되돌리고 model_id를 `haswell-like-22nm-v3`으로 올렸다. HotSpot package 상수는 이제 example1과 모두 같다.

시범 실행 재통합 결과, `results/haswell-pilot/integrated-v4-blackscholes_c4_w4`:

| 회차 | McPAT 온도 | 전체 전력 | leakage | HotSpot 최고 온도 |
| --- | --- | --- | --- | --- |
| 1 | 350 K | 12.47 W | 7.47 W | 321.71 K (48.56 °C) |
| 2 | 320 K | 9.44 W | 4.44 W | 320.98 K (47.83 °C) |

주변 대비 상승폭(약 2.8 °C)은 그대로이고 절대 온도만 20 °C 올라갔다. Leakage 계산 온도가 300 K에서 320 K가 되어 leakage가 0.19 W 늘었다. 온도 상승폭이 작은 것은 칩 전력(9.4 W)이 작기 때문이다.

## 10. 단계 지연 두 개를 Akram & Sawalha calib_config 방식으로 보정 (2026-11-10)

참고한 논문의 base_config는 논문 스스로 IPC 오차가 크다고 보고한 설정이다(원본 gem5에서 microbenchmark 평균 오차 136%). 논문이 원인으로 든 것 중 gem5 O3의 구현 방식에서 생기는 두 가지를 설정값으로만 보정했다(gem5 코드는 그대로).

| 값 | 이전 (사양) | 지금 | 이유 (논문 설명) |
| --- | --- | --- | --- |
| `issueToExecuteDelay` | 2 | 1 | 2 이상이면 의존하는 두 명령을 연달아 실행하지 못한다 |
| L1I `tag_latency`/`data_latency` | 4 | 1 | gem5 O3 fetch는 I-cache 응답을 기다리는 동안 다음 요청을 보내지 않아, latency가 길면 fetch 처리량이 떨어진다 |
| `fetchToDecodeDelay` | 2 | 5 | I-cache에서 줄인 3 cycle을 앞단 지연으로 옮긴다 |

calib_config(commit `7c78409c`)의 나머지 값(ROB 220, IQ 69, L2 MSHR 4, L3 latency 18 등)은 Haswell 사양과 다르고 저자들이 고친 gem5에 맞춰 조정한 숫자라 쓰지 않았다. 논문의 gem5 소스 수정(commit `684dc51`, `48af1f0`)도 적용하지 않았다.

이전 설정으로 시작한 기준 실행 4개는 중단해 `results/sweep/20261110-haswell-base_config-stopped`에 두었고, 새 설정으로 `results/sweep/20261110-haswell-calib2`에서 다시 시작했다.

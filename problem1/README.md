# Problem 1 glue code

gem5(성능) → McPAT(전력·면적) → HotSpot(온도)을 이어 붙이는 코드다. gem5와 HotSpot 소스는 그대로 쓰고 McPAT에는 한 줄 패치만 적용한다. 도구 사이의 **파일 형식 변환**과 **실행 순서**를 이 코드가 맡는다. 경로는 모두 프로젝트 루트 기준이다.

## 입력 설정 파일

시뮬레이션할 시스템과 실험 범위는 코드가 아니라 세 설정 파일로 정한다. 코드는 이 파일을 읽어서 실행하고, 값이 범위를 벗어나면 멈춘다.

| 파일 | 정하는 것 | 읽는 곳 |
| --- | --- | --- |
| `configs/experiments.json` | workload, 입력 크기, 코어 수·width 스윕 값, 바꾸는 width와 고정 width, 사용할 core config 파일 | `run_parsec.py`, `parsec_run.py`, `run_sweep.py`, `collect_sweep.py`, `power_breakdown.py` |
| `configs/core_haswell.json` | 코어 하나의 구성: clock·전압, O3 파라미터, 실행 유닛 pool(op class별 latency), 분기 예측기, TLB, cache 계층(전용·공유 단계, 크기, latency, prefetcher), 메모리, ISA 주소 폭 | `parsec_run.py`(gem5 구성), Adapter A(cache 배치와 ISA 값) |
| `configs/power_thermal.json` | 전력·온도 모델: 공정, 전압, leakage 계산 온도, 주변 온도, pipeline depth, gem5에 대응 값이 없는 McPAT 상수(`mcpat` 항목) | Adapter A·B, `integrate_pilot.py` |

값의 근거는 `docs/HASWELL_BASE.md`에 있다. 예전 스윕(`results/sweep/20261025-threewidth`)의 구성은 `configs/core_gem5_default.json`과 `configs/power_thermal_generic45.json`으로 남겨 두었고, 테스트가 이 두 파일로 예전 결과를 다시 변환한다.

실행할 때 `run_parsec.py`는 `experiments.json`과 core config를 결과 폴더에 복사해 두고, gem5와 adapter는 그 복사본을 읽는다. 그래서 결과 폴더만 있으면 어떤 구성으로 돌렸는지 알 수 있다.

## 전체 흐름

```
 configs/experiments.json ─┐
 configs/core_haswell.json ┤
                           ▼
 scripts/run_sweep.py            experiments.json의 모든 구성을 차례로 실행
        │
        ▼
 scripts/run_parsec.py           구성 1개: 설정 파일을 결과 폴더에 복사하고 gem5 실행
        │  gem5.opt problem1/parsec_run.py --workload W --cores C --width N
        │                                  --core-config … --experiments …
        ▼
 ┌─ gem5 ────────────────────────────────────────────────────────┐
 │ gem5/config.json     하드웨어 구조 (코어 수, width, cache 크기 …) │
 │ gem5/roi-stats.txt   ROI 동안의 활동량 counter                   │
 │ gem5/phases.json     ROI 시작·끝 tick                            │
 └───────────────────────────────────────────────────────────────┘
        │
        ▼  scripts/integrate_pilot.py 가 아래 ①~④를 순서대로 실행
 ① problem1/gem5_to_mcpat.py   (Adapter A)  →  mcpat.xml
 ② mcpat -infile mcpat.xml -print_level 5   →  mcpat.log
 ③ problem1/mcpat_to_hotspot.py (Adapter B) →  chip.flp, roi-average.ptrace, thermal.config
 ④ hotspot … -steady_file steady.k          →  steady.k
        │
        ▼
 metrics.json                    ROI 시간, 평균 전력, 블록별·최고 정상상태 온도
        │
        ▼
 scripts/collect_sweep.py        모든 metrics.json → 비교표(speedup 계산), 그래프
 scripts/power_breakdown.py      mcpat.log → 부분별 전력 내역, 그래프
```

gem5 실행(수십 분)과 전력·온도 계산(수 초)은 분리되어 있다. `integrate_pilot.py`는 저장된 gem5 결과만 읽으므로, 전력·온도 모델을 바꿔도 gem5를 다시 돌리지 않는다.

## 파일별 역할

| 파일 | 역할 |
| --- | --- |
| `problem1/parsec_run.py` | gem5가 읽는 실행 설정. core config대로 코어·실행 유닛·cache 계층·메모리를 만들고, Linux를 Atomic CPU로 부팅한 뒤 PARSEC의 ROI 시작(`WORKBEGIN`)에서 O3 CPU로 전환하며, ROI 끝(`WORKEND`)에서 통계를 `roi-stats.txt`로 저장한다. |
| `problem1/gem5_to_mcpat.py` | **Adapter A.** gem5 결과를 McPAT 입력 XML로 변환한다. |
| `problem1/mcpat_to_hotspot.py` | **Adapter B.** McPAT 출력을 HotSpot 입력(floorplan, power trace, 설정)으로 변환하고, HotSpot 온도 결과를 읽는다. |
| `scripts/integrate_pilot.py` | Adapter A → McPAT → Adapter B → HotSpot을 한 번에 실행하고 `metrics.json`을 만든다. |
| `scripts/run_parsec.py` | 구성 1개에 대해 gem5를 실행하고 결과가 온전한지 확인한다. |
| `scripts/run_sweep.py` | `experiments.json`의 모든 구성을 실행한다. 구성마다 `run_parsec.py` → `integrate_pilot.py`를 호출한다. |
| `scripts/collect_sweep.py` | 구성별 결과를 모아 speedup을 계산하고 비교표와 그래프를 만든다. |
| `scripts/power_breakdown.py` | 저장된 `mcpat.log`에서 전력을 core logic / L1 / 각 cache 단계 / bus / memory controller와 dynamic / static으로 나눠 `power-breakdown.csv`와 그래프를 만든다. 합이 전체 전력과 다르면 중단한다. |
| `scripts/experiment_matrix.py` | `experiments.json`을 읽어 비교 행(스윕, workload, 코어 수, width) 목록을 만든다. 실행·집계 스크립트가 함께 쓴다. |
| `configs/tools.lock.json` | gem5·McPAT·HotSpot의 고정 commit. `integrate_pilot.py`가 실행 전에 대조한다. |
| `patches/mcpat-return-value.patch` | McPAT 1.3의 반환값 누락 한 줄 수정. 계산식은 바꾸지 않는다. |
| `tests/test_pipeline.py`, `tests/test_sweep.py` | 두 adapter와 스윕 집계의 검증 테스트. |
| `problem1/smoke_o3.py` | 설치 확인용 gem5 설정. `scripts/smoke.py`가 실행한다. |

## Adapter A: gem5 → McPAT (`gem5_to_mcpat.py`)

McPAT의 입력 XML은 component마다 두 종류의 값을 받는다. `param`은 하드웨어 구조이고 `stat`은 실행 중 활동량이다. Adapter A는 `param`을 `config.json`에서, `stat`을 `roi-stats.txt`에서 채운다.

**입력**: `gem5/config.json`, `gem5/roi-stats.txt`, `gem5/phases.json`, `metadata.json`, `summary.json`, 결과 폴더의 `core_config.json`, `configs/power_thermal.json`, McPAT의 `Xeon.xml`(XML 뼈대로만 사용)

**출력**: `mcpat.xml`, `normalized-roi.json`(ROI 시간·cycle·코어별 요약), `mapping-audit.json`(모든 XML 값의 출처)

동작 순서:

1. **입력 검증.** ROI 통계 블록이 정확히 1개인지, `simTicks`가 `phases.json`의 ROI 구간 길이와 같은지, 코어별 instruction 합이 `simInsts`와 같은지, 실제 width가 metadata에 기록된 정책(바꾼 width, 고정 width)과 같은지 확인한다. 하나라도 어긋나면 변환을 중단한다.
2. **XML 뼈대 구성.** `Xeon.xml`의 component를 모두 떼어 낸 뒤 core config의 cache 계층대로 다시 붙인다.

   | gem5 | McPAT component |
   | --- | --- |
   | O3 코어 N개 (L1I/L1D, TLB, branch predictor 포함) | `core0` … `core{N-1}` |
   | 전용 L2 (코어마다 하나) | `L20` … `L2{N-1}`, `Private_L2` = 1 |
   | 공유 cache (첫 공유 단계가 전용 L2 아래면 L3) | `L30` (전용 L2가 없으면 공유 L2가 `L20`) |
   | 공유 단계의 bus, memory bus | `noc0`, `noc1` … (bus로 근사) |
   | memory controller (채널 수만큼) | `mc` |
   | NIU, PCIe, flash | 개수 0으로 비활성화 |

3. **값 채우기.** 값마다 네 가지 방식 중 하나를 쓴다.

   | 방식 | 의미 | 예 |
   | --- | --- | --- |
   | direct | gem5 값을 그대로 복사 | `ROB_size` ← `numROBEntries`, `branch_mispredictions` ← `branchPred.mispredicted_0::total`, `ROB_reads` ← `rob.reads` |
   | derived | gem5 값 여러 개로 계산 | `total_cycles` = `simTicks` ÷ clock 주기, `idle_cycles` = ROI cycle − `numCycles`, cache `read_accesses` = read 계열 명령(`ReadReq`, `ReadExReq` …)의 합 |
   | unit rule | gem5 실행 유닛의 op class로 McPAT 유닛 수를 셈 | `ALU_per_core` = `IntAlu` 유닛 수, `MUL_per_core` = `IntMult` 유닛 수, `FPU_per_core` = FP 곱셈(`FloatMult`, `SimdFloatMult`) 유닛 수, `memory_ports` = load·store 유닛 수 |
   | model | gem5에 대응 값이 없어 `power_thermal.json`에서 읽음 | 공정, 전압, pipeline depth, cache bank 수, NoC 구성, `duty_cycle` |

4. **누락 검사.** 뼈대에 있던 `stat` 중 위 방식으로 채우지 않은 것이 하나라도 남으면 오류를 낸다. `Xeon.xml` 예제의 활동량이 결과에 섞이지 않게 하는 장치다. 채운 값은 출처·규칙과 함께 `mapping-audit.json`에 기록한다.

McPAT은 clock을 MHz 정수로 받기 때문에 gem5의 ROI 시간과 McPAT이 계산하는 시간이 조금 어긋난다. 오차가 반올림 한계(0.5 MHz ÷ clock)를 넘으면 중단한다.

## Adapter B: McPAT → HotSpot (`mcpat_to_hotspot.py`)

HotSpot은 블록의 위치·크기(floorplan)와 블록별 전력(power trace)을 받는다. Adapter B는 McPAT 출력에서 블록별 면적과 전력을 꺼내 이 두 파일을 만든다.

**입력**: `mcpat.log`(`-print_level 5` 출력), 코어 수, `configs/power_thermal.json`, HotSpot `examples/example1`의 설정·재료 파일

**출력**: `chip.flp`, `roi-average.ptrace`, `thermal.config`, `materials.config`, `components.json`

동작 순서:

1. **전력 추출 (`parse_power`).** `mcpat.log`에서 `Core:` N개, 공유 cache 단계(`Total L2s:`, `Total L3s:` 중 있는 것), `Total NoCs`, `Total MCs` 구역의 Area, Runtime Dynamic, Subthreshold Leakage, Gate Leakage를 읽는다. 전용 L2는 McPAT이 각 `Core:` 안에 포함해 보고하므로 코어 블록에 들어간다. 블록은 `core0` … `core{N-1}`, 공유 cache 단계(`L2` 또는 `L3`), `uncore`(= bus + memory controller)로 나눈다. 블록 전력 = runtime dynamic + leakage.
2. **합계 대조.** 블록의 면적·전력 합이 McPAT의 `Processor:` 합계와 일치하는지 확인한다(상대 오차 3e-5 이내). 블록을 빠뜨리거나 두 번 세면 여기서 걸린다.
3. **Floorplan 생성 (`convert`).** 한 변이 √(전체 면적)인 정사각형 die를 만든다. 코어는 코어 수의 약수 중 √N 이하에서 가장 큰 값을 열 수로 하는 격자(1코어 1열, 4·8코어 2열)로 놓고, 그 위에 공유 cache와 uncore를 die 폭 전체의 띠로 쌓는다. 각 블록의 면적은 McPAT 값과 같게 유지한다. 블록이 겹치지 않고 빈틈없이 die를 채우는지 검사한다.

   ```
   ┌───────────────┐
   │    uncore     │
   ├───────────────┤
   │      L3       │
   ├───────┬───────┤
   │ core2 │ core3 │      core 블록에 전용 L1·L2 포함
   ├───────┼───────┤
   │ core0 │ core1 │      4코어일 때
   └───────┴───────┘
   ```

4. **Power trace 생성.** 블록 이름 한 줄과 ROI 평균 전력 한 줄을 쓴다. 정상상태 온도만 구하므로 시간에 따른 trace는 만들지 않는다.
5. **HotSpot 설정.** `example1`의 설정에서 `ambient`와 `init_temp`만 `power_thermal.json`의 주변 온도로 바꾸고 나머지 package 상수는 그대로 둔다.

HotSpot 실행 뒤에는 `read_temperatures`가 `steady.k`에서 블록별 온도를 읽는다.

## 연결 스크립트 (`scripts/integrate_pilot.py`)

두 adapter와 두 도구를 순서대로 실행하고, 결과를 믿어도 되는지 스스로 검사한다.

1. 입력 파일(core config 포함)의 SHA-256을 기록하고, 도구 commit이 `configs/tools.lock.json`과 같은지 확인한다.
2. Adapter A → `mcpat` → Adapter B → `hotspot`을 실행한다. HotSpot은 block model의 정상상태(`-steady_file`)로 돌린다.
   McPAT의 leakage는 입력 온도에 따라 달라지므로, `power_thermal.json`의 `leakage_feedback`이 있으면 HotSpot의 최고 블록 온도를 McPAT이 받는 값(300~400 K, 10 K 단위)으로 맞춰 McPAT부터 다시 실행한다. 그 온도가 더 바뀌지 않을 때까지 반복하고, 각 회차를 `metrics.json`의 `leakage_iterations`에 남긴다.
3. HotSpot을 세 번 더 돌려 연결이 맞는지 확인한다.
   - 전력을 모두 0으로 주면 온도가 주변 온도로 돌아오는가
   - 전력을 2배로 주면 온도 상승폭도 2배가 되는가
   - power trace의 열 순서를 뒤집어도 블록별 온도가 같은가 (이름으로 대응되는지 확인)
4. `metrics.json`(결과), `verification.json`(검사 결과), `manifest.json`(실행 명령과 파일 해시)을 저장한다.

## 실행

WSL Ubuntu(또는 Linux)에서 프로젝트 루트를 연 뒤 실행한다.

### 환경 구성 (처음 한 번)

glue code는 gem5·McPAT·HotSpot을 직접 담고 있지 않고, 따로 설치한 도구를 불러 실행한다. 아래 명령이 도구 폴더(기본값 `~/projects/swe3021-toolchain`)를 만든다.

| 도구 폴더 안 | 내용 | 만드는 명령 |
| --- | --- | --- |
| `gem5/`, `mcpat/`, `hotspot/` | `configs/tools.lock.json`에 고정한 commit의 소스와 빌드 결과. McPAT에는 `patches/mcpat-return-value.patch` 적용 | `scripts/setup.sh` |
| `venv/` | `requirements.txt`의 Python 패키지 | `scripts/setup.sh` |
| `resources/` | gem5가 부팅할 Linux 커널과 PARSEC 디스크 이미지. `configs/resources.lock.json`의 MD5로 확인 | `scripts/fetch_parsec.py` |

```bash
sudo bash scripts/install_dependencies.sh      # 빌드에 필요한 Ubuntu 패키지
bash scripts/setup.sh                          # 도구 받기, McPAT 패치, 빌드, Python 환경 (gem5 빌드가 수십 분~수 시간)
python3 scripts/fetch_parsec.py                # 커널과 PARSEC 이미지 (압축 파일만 약 8.1 GB)
```

다른 폴더에 설치하려면 `TOOL_ROOT=<폴더>`를 앞에 붙여 위 명령을 실행하고, 아래 스크립트에는 `--toolchain <폴더>`를 준다.
gem5 빌드 중 메모리가 부족하면 `setup.sh`의 `-j4`를 `-j2`로 줄인다.

### 실행

```bash
source ~/projects/swe3021-toolchain/venv/bin/activate   # setup.sh가 만든 Python 환경

# 구성 1개를 gem5로 실행 (설정 파일은 기본값이 experiments.json과 그 안의 core_config)
python scripts/run_parsec.py --workload blackscholes --cores 4 --width 4 --output <새 결과 폴더>

# 저장된 gem5 결과 하나를 전력·온도까지 계산
python scripts/integrate_pilot.py --pilot <gem5 결과 폴더> --output <새 출력 폴더>

# 전체 스윕 (gem5 포함)
python scripts/run_sweep.py --output results/sweep/<이름> --jobs 4
#   --order <파일>: 먼저 시작할 구성을 한 줄에 하나씩 적은 파일 (예: streamcluster_c8_w4). 적지 않은 구성은 그 뒤에 기본 순서로 실행
python scripts/collect_sweep.py --input results/sweep/<이름>
python scripts/power_breakdown.py --input results/sweep/<이름>

# 테스트
python -m unittest discover -s tests -v
```

## 모델의 한계

- 전력·온도는 근사 모델 값이며 실제 칩의 측정값이 아니다. McPAT 22 nm 소자는 ITRS 예측치이고 Intel 22 nm tri-gate 공정이 아니다.
- McPAT은 칩 전체에 온도 하나만 받는다. 가장 뜨거운 블록의 온도를 쓰므로 나머지 블록의 leakage는 조금 크게 잡힌다. 또 300 K보다 낮은 온도는 받지 않아, HotSpot 결과가 그보다 낮으면 300 K에서 계산한다(`leakage_kelvin_clamped`).
- McPAT에는 dispatch·writeback width 입력이 없어서, width 스윕에서 고정한 이 값들은 전력에 따로 반영되지 않는다.
- McPAT의 FPU는 덧셈·곱셈·나눗셈을 모두 갖춘 유닛 하나뿐이고 SIMD 유닛 모델이 없다. 덧셈 전용 FP 유닛과 정수 SIMD 유닛은 따로 표현되지 않는다.
- McPAT은 D-cache port를 read/write 겸용 수 하나로만 받아, load 2 + store 1 구조를 3-port로 표현한다.
- gem5의 bus와 memory controller는 McPAT의 일반 bus·DDR controller 모델로 근사한다. 칩 밖의 DRAM 전력은 포함하지 않는다.
- Floorplan은 면적만 맞춘 생성 배치이며 실제 layout이 아니다.

가정 전체는 `configs/power_thermal.json`의 `assumptions`에 있다.

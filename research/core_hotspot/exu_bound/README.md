# exu_bound: corrected-DCL baseline에서 exu 하위 항목의 상한 (gem5 없음)

owner 연구 노트(팀 보고서 문장 아님). gem5 실행·빌드 없음. HF 팀 run(8앱, 22 nm, base 정책)의 per-record McPAT 입력, 팀 에너지 모델, McPAT 소스(print-only 디버그 사본)와 HotSpot 재실행만 썼다. 열 루프는 `bound_hotspot`·`synergy_check`와 같다(r_convec 0.14, records 0..n-2, 자기 전력 정상 상태 + transient, 0.02 K 규칙). thermal run 312개 모두 수렴했다(`logs/runs.log`).

**기준선**
- `base`: corrected DCL(synergy_check `dcl_base`). `bound_exu.py`를 옵션 없이 돌리면 dcl_base 값과 정확히 같다(예: blackscholes 348.348 K).
- `acc`: base에 exu 회계 보정을 더한 것이다(1절).
- `acclo`: acc에서 bus 계수를 더 낮게 잡은 민감도 run이다.
- stock DCL 값은 `table_acct.md`에 비교용으로만 적었다.

## 맨 위: 상위 후보와 go/no-go

| 순위 | 후보 | Δpeak 8앱 평균 base / acc (K) | 앱별 최대 (K) | 기존 stats로 근사 가능한가 | 문헌 slowdown | 판단 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | FP 비활성 FPU gating (record×core 단위, ≤0.001 FP op/cycle) | −0.55 / −0.46 | freqmine −1.58 / −1.33, dedup −1.32 / −0.99. FP 앱은 −0.07 ~ −0.46 | 된다(직접 run). record보다 짧은 idle 구간은 counter가 필요하다 | Hu et al. ISLPED'04: 실행 cycle의 최대 28% 동안 FPU sleep, 성능 손실 2% (2차 출처) | 조건부 go. 정수 앱 2개에서만 의미가 있다. 이득은 모두 McPAT FPU base 전력(0.263 W/core, Wattch 상수)에서 나온다. 실제 FPU가 이미 clock gating되어 있으면 이득은 0이다 |
| 2 | narrow-width operand gating, int ALU | −0.48 / −0.38 | swaptions −0.95, freqmine −0.83 | 안 된다. operand 폭 counter가 필요하다 | Brooks & Martonosi HPCA'99: int unit 전력 >50% 감소, slowdown 0(packing 시 +4–6% 속도) | go(작음). bus·ROB 회계 보정의 영향을 받지 않는다 |
| 3 | result bus significance compression | −0.76 / −0.32 | swaptions −1.36 / −0.46 | 안 된다. 결과값 유효 byte counter가 필요하다 | Canal et al. MICRO'00: stage당 활동 30–40% 감소, gated full-width 구성에서 CPI +2–6% | 회계에 따라 결과가 갈린다. McPAT bus는 과대 회계로 판단했고, acc에서는 이득이 −0.32 K로 준다 |
| 조합 | 1+2 (직접 run) | −0.99 / −0.83 | freqmine −2.29 / −1.99, dedup −1.63 / −1.29 | | | 단일 추정 합(−1.03 / −0.84)과 앱별 0.12 K 안에서 맞는다 |
| 조합 | 1+2+3 (직접 run) | −1.68 / −1.13 | freqmine −2.98 / −2.33 | | | 합(−1.79 / −1.16)보다 최대 0.29 K 작다. 열점이 mmu·lsu·router로 넘어간 앱에서 차이가 난다 |

**go/no-go 근거**
- **목표 대비:** synergy_review의 목표 한계는 −3 K 근처다. exu 기법만으로는 조합해도 평균 −1.1 ~ −1.7 K다. 그래서 exu만으로 −3 K는 no-go다.
- **acc에서 exu 여유가 거의 없다:** 8앱 모두 가장 뜨거운 exu 블록이 가장 뜨거운 비exu 블록보다 많아야 +0.47 K 높다. acc 열점은 exu 3앱(blackscholes, bodytrack, fluidanimate), mmu 2앱(dedup, swaptions), router 2앱(canneal, streamcluster), lsu 1앱(freqmine)이다. exu 3앱에서도 다음 후보는 mmu다(`table_dominant.md`).
- **회계 보정의 크기:** 회계 보정(acc) 하나만으로 peak가 평균 −2.09 K 바뀐다. 이 값은 어떤 기법의 이득보다 크다. 따라서 exu 숫자는 McPAT 회계를 어떻게 잡느냐에 크게 의존한다.

## 1. McPAT exu 회계 (`table_mcpat.md`에 코드 줄 인용)

| 하위 항목 | 판단 | 보정 (acc) |
| --- | --- | --- |
| result bus (exu의 9.9–23.3%) | **과대.** 접근 한 번마다 64 b data + 8 b tag 전 비트에 (C_wire+C_rep)·Vdd²를 매긴다. 활동 계수가 없다(cacti/wire.cc:598,615). 선 길이는 블록 높이를 쌓은 합으로 2.09–4.23 mm다. EXU 면적은 2.51 mm²로 한 변이 1.58 mm다. 비트·mm당 0.57 pJ로, Keckler MICRO'11 값(0.12 pJ/bit/mm, 40 nm)의 4.7배다. 입력은 issue된 op 수다(ialu·fpu·mul과 같은 값, gem5_to_mcpat.py:218-219). 소비자가 없는 결과도 broadcast로 센다 | ×0.5(Wattch 버스 관례). acclo는 ×0.175(활동 1/4 × 길이를 1.58 mm로 자름) |
| FPU (exu의 13.0–36.2%) | **과대.** 정수 SIMD·이동·misc op도 FPU 접근 1회(ALU의 3배)로 매긴다(gem5_to_mcpat.py:217, logic.cc:522). 그런 op의 비율은 canneal 72%, dedup 64%, blackscholes 30%다. 또 FPU 전력의 38–100%는 base 0.263 W/core다(logic.cc:520). base는 활동과 무관하고 idle core에도 붙는다 | 정수류 class를 ALU 접근(1/3)으로 매긴다. FPU 이벤트 ×0.52–1.00(`fpu_class_weight.json`). base는 그대로 둔다 |
| ROB (exu의 9.3–18.7%) | **gem5 stat이 과대다.** rob.writes는 insert(rob.cc:197)와 retire(232)에서 각각 증가한다. rob.reads는 isHeadReady를 poll할 때마다(266) 증가한다. 그래서 decoded op당 write가 1.87–1.99, commit당 read가 1.41–4.07이다. McPAT 모델은 write 1회, read 1회다(core.cc:628). ROB에는 이미 값 필드가 없다(core.cc:632) | write = decoded, read = committed. ROB ×0.40–0.55(`rob_factor.json`) |
| int ALU / complex ALU | 접근당 값은 Wattch 상수다(logic.cc:533,545). 절대값은 높을 가능성이 있다(Horowitz ISSCC'14 45 nm, 32 b add 0.1 pJ). 모든 FU에 같은 척도를 쓰므로 보정하지 않았다. complex ALU 전력은 거의 전부 base(0.175 W)다. 이벤트 몫은 exu의 0.1%다 | 없음 |
| IQ, RF | gem5 counter의 의미가 McPAT 입력과 맞는다. 포트 수는 issue width에서 유도된다 | 없음 |

- **exu 상수 P0:** exu 상수 P0 0.5255 W/core(exu의 31.5%)는 FPU + MUL + ALU base 전력(0.263 + 0.175 + 0.088 W)과 같다. `bound_exu.py`에서 1e-3 W 정밀도로 확인했다.
- **synergy_check bus 파서 버그:** 여기서 쓴 bus 값은 텍스트 파서를 거치지 않은 에너지 모델 `cdb_*` 항이다. swaptions dump400에서 McPAT이 출력한 "Results Broadcast Bus"와 3e-5 이내로 맞고, 뒤에 나오는 "L2" 값은 bus의 0.3% 이하다(`logs/bus_check.log`). 버그는 이 숫자에 남아 있지 않다.
- **보정의 열 효과(`table_acct.md`):** acc는 peak를 평균 −2.09 K, acclo는 −2.76 K 바꾼다. 열점은 다음처럼 바뀐다.

| 앱 | 열점 (base → acc) |
| --- | --- |
| blackscholes | exu 유지 (acclo에서 mmu) |
| bodytrack | exu 유지 (acclo에서 mmu) |
| dedup | exu → mmu |
| swaptions | exu → mmu |
| streamcluster | exu → router |
| fluidanimate | exu 유지 |
| freqmine | lsu 유지 |
| canneal | router 유지 |

## 2. 하위 항목별 상한 (`table_cut.md`, `table_dominant.md`)

전 16 tile에서 하위 항목 전력(이벤트 + FU base)을 25/50% 줄였다. 8앱 평균 Δ steady peak(K)은 다음과 같다.

| 기준선 | FPU | result bus | ROB | int ALU | complex ALU | IQ | RF |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base 25 / 50 | −0.70 / −1.38 | −0.65 / −1.26 | −0.45 / −0.88 | −0.38 / −0.75 | −0.28 / −0.54 | −0.27 / −0.53 | −0.27 / −0.52 |
| acc 25 / 50 | −0.56 / −1.08 | −0.27 / −0.52 | −0.20 / −0.40 | −0.31 / −0.60 | −0.23 / −0.45 | −0.22 / −0.43 | −0.22 / −0.42 |

- **선형성:** Δpeak은 컷에 거의 선형이다(50%가 25%의 1.8–2.0배).
- **지배 항목(50% 컷 기준 1위):**

| 앱 그룹 | base | acc |
| --- | --- | --- |
| FP 앱 (blackscholes, bodytrack, fluidanimate, streamcluster; fp/issued 0.25–0.45) | FPU | FPU |
| swaptions | result bus | FPU |
| dedup (정수, fp/issued 0.000) | result bus | FPU (base 0.263 W) |
| freqmine (정수, fp/issued 0.000) | result bus | int ALU |
| canneal | FPU | FPU (거의 base). 열점은 router라 효과는 ≤ 0.57 K |

- **base 기준선에서는 bus와 ROB가 2·3위다.** acc 기준선에서는 bus와 ROB가 뒤로 밀리고 int ALU가 올라온다.
- **열점 이동:** 50% 컷에서 열점이 exu 밖으로 옮겨 가는 경우가 있다. swaptions는 FPU·bus 컷에서 mmu로 간다. streamcluster는 router, freqmine은 lsu다.

## 3. 기법 대응표 (`table_tech.md`)

기대 Δpeak은 2절의 25/50% 결과를 선형 보간한 값이다. FPU gating과 조합은 직접 run이다. 8앱 평균이고, 괄호 안은 앱별 최소다.

| 하위 항목 | 기법 (문헌) | 컷 몫 가정 | stats / counter | Δpeak base | Δpeak acc | 문헌 slowdown |
| --- | --- | --- | --- | --- | --- | --- |
| int ALU | narrow-width operand gating (Brooks & Martonosi HPCA'99) | int ALU 이벤트의 50%, 단위 전력의 0.29 | counter 필요 (operand 폭) | −0.48 (−0.95) | −0.38 (−0.66) | 0 |
| result bus | 소비자 있는 tag만 broadcast (Huang/Renau/Torrellas ISLPED'02 hybrid wakeup: 96-entry에서 완료 명령당 비교 0.8회) | tag 전부 제거 상한 = bus의 0.156 (tag는 int 15/102 pJ, fp 22/130 pJ) | counter 필요 (결과당 소비자 수) | −0.41 (−0.73) | −0.17 (−0.26) | 확인 못함 |
| result bus | significance compression (Canal et al. MICRO'00) | data의 35% = bus의 0.30 | counter 필요 (유효 byte) | −0.76 (−1.36) | −0.32 (−0.46) | CPI +2–6% |
| result bus | segmented bus | bus의 50% (기하 상한, 문헌 수치 없음) | floorplan 필요 | −1.26 (−2.16) | −0.52 (−0.77) | – |
| FPU | FP 비활성 gating (Hu et al. ISLPED'04) | record×core 단위 직접 run. gated 비율은 dedup 92%, freqmine 100%, FP 앱 5–39% | 기존 stats | −0.55 (−1.58) | −0.46 (−1.33) | 2% (28% sleep) |
| ROB | 포트 축소 / 값 없는 ROB (Kucuk et al. ISLPED'03, TC'04: source read port 제거, ROB 전력 −20–30%) | 25% (가정) | – | −0.45 (−0.80) | −0.20 (−0.29) | "very little" |
| IQ | wakeup gating (Folegnani & González ISCA'01: wakeup 에너지 −90%) | wakeup × 0.9 = IQ의 0.15 | 이벤트 수는 있다. gating 비율은 counter 필요 | −0.17 (−0.31) | −0.14 (−0.26) | "hardly affected" |
| RF | bypass read skip (Park/Powell/Vijaykumar MICRO'02 bypass hint: 프로세서 ED −9%) | read의 50% = RF의 0.21 | counter 필요 (bypass hit) | −0.22 (−0.40) | −0.18 (−0.27) | 확인 못함 (ED 개선) |
| FU 배치 | 뜨거운 ALU 대신 다른 ALU에 issue (Heo/Barr/Asanović ISLPED'03 activity migration) | 평가 불가 | floorplan에서 exu가 core당 한 블록이라 FU 단위 위치가 없다 | – | – | – |

- **ROB 기법의 적용성:** 값 없는 ROB는 이미 McPAT 모델이 그렇게 되어 있다. read port도 commit width뿐이다(core.cc:696). 그래서 Kucuk 기법(source-operand read port 제거)은 그대로 적용되지 않는다. 25%는 가정값이다.

## 4. lsu·router 열점 앱 (`table_lsu_router.md`)

전 tile에 적용했다. 값은 Δ steady / transient(K)이고, 괄호 안은 새 열점이다.

| 앱 (열점) | 기준선 | lsu 25% | lsu 50% | router 25% | router 50% |
| --- | --- | --- | --- | --- | --- |
| freqmine (c10_lsu) | base | −3.39 / −3.56 (c10_mmu) | −5.92 / −6.11 (c10_mmu) | −0.00 / +0.00 | −0.00 / +0.00 |
| freqmine | acc | −3.23 / −3.40 (c6_mmu) | −5.69 / −5.87 (c10_mmu) | −0.00 / −0.01 | −0.00 / −0.01 |
| canneal (router9) | base | −0.34 / −0.34 (rt9) | −0.68 / −0.68 (rt9) | −0.26 / −0.29 (rt9) | −0.53 / −0.58 (rt9) |
| canneal | acc | −0.34 / −0.34 (rt9) | −0.68 / −0.68 (rt9) | −0.26 / −0.29 (rt9) | −0.53 / −0.59 (rt9) |

## 방법

- **스크립트:** `scripts/bound_exu.py`는 synergy_check `bound_dcl.py`에 다음 옵션을 더한 것이다.
  - `--acct u=f`: 기준선 회계 보정
  - `--ucut u=x`: 하위 항목 컷
  - `--ucut-file`: record×core 단위 컷. `--ucut`과 합쳐 적용한다
  - `--cut-part`, `--cut-noc`
- **하위 항목 정의:** 하위 항목 전력은 에너지 모델의 해당 이벤트 항(core<i>_exu 계수 × stat)에 McPAT FU base(FPU·ALU·MUL)를 더한 것이다. McPAT print_level 5의 하위 항목 runtime 정의와 같다.
- **적용 시점:** 변경은 leakage를 더하기 전의 동적 전력에 적용한다. 다른 블록의 활동, IPC, 실행 시간은 바꾸지 않는다(bound와 같은 상한식).
- **회계 보정 입력:**
  - `scripts/exu_acct.py`: 앱별 이벤트 에너지, op class(power.txt.gz issuedInstType), FP 활동
  - `scripts/rob_factor.py`
  - `scripts/gen_jobs.py`: class weight, job
- **FPU gating:** `scripts/fpgate.py`로 record×core별 ucut 파일을 만든다(fpu=1.0, 즉 FPU 이벤트 + base 제거).
- **McPAT 기하:** `scripts/dbg_patch.py`로 mcpat_p2 사본에 stderr print만 넣고 빌드했다(-m32 제거). swaptions dump400에서 출력이 mcpat_p2와 동일한 것을 확인했다(`logs/mcpat_exudbg.log`).
- **표 생성:** `scripts/summ.py` → `summary.json`, `table_acct.md`, `table_cut.md`, `table_dominant.md`, `table_tech.md`, `table_lsu_router.md`. `scripts/gen_combo.py` → `jobs_combo.txt`. 드라이버는 `scripts/runs.sh`(NJ=5)다.

## 한계

- **상한식:** 컷은 동적 전력만 줄인다. 기법의 IPC 영향, 실행 시간 변화, 다른 블록의 활동 변화는 넣지 않았다. 문헌 slowdown은 참고로만 적었다.
- **counter가 없는 기법:** narrow-width, significance compression, 소비자 tag, bypass hit에는 gem5 counter가 없다. 컷 몫은 문헌 비율 가정이다.
- **문헌 수치의 출처:** 초록이나 2차 출처에서 가져왔다(Hu 2%/28%는 2차 목록).
- **FPU base 0.263 W/core:** Wattch에서 온 상수다(89 mW×3, 773 MHz 기준 값을 Vdd²로만 환산). FPU gating 이득은 전부 이 값에 달려 있다. FPU gating 단위는 100k-cycle record이고, 그보다 짧은 idle 구간은 보지 않았다.
- **보정 계수:** bus 계수(0.5 / 0.175)와 FPU class weight(정수류 op = ALU 접근)는 근거 있는 가정이지 측정값이 아니다. ROB 계수는 gem5 코드에서 유도했다(decoded ≈ dispatched라고 둠).
- **열점 경쟁:** acc에서는 mmu·router·lsu가 exu와 0.5 K 이내로 경쟁한다. 조합 run(직접)은 이 상호작용을 포함하지만, 보간 추정은 포함하지 않는다.
- **FU 단위 평가 불가:** floorplan이 core당 exu 한 블록이라 FU 단위 배치는 평가할 수 없다.

## 파일

- `README.md`, `table_mcpat.md`, `table_acct.md`, `table_cut.md`, `table_dominant.md`, `table_tech.md`, `table_lsu_router.md`
- `summary.json`: 모든 run의 peak, 블록, 하위 항목 W, 기법 추정, 조합
- 보정 입력: `fpu_class_weight.json`, `rob_factor.json`, `acct/<app>.json`(exu_acct 출력)
- `jobs_{base,cut,lsr,tech,combo}.txt`
- `logs/runs.log`: 312 run, 앞에 이전 시도의 9줄이 있다(그 run 결과는 다시 돌렸다)
- `logs/bus_check.log`, `logs/mcpat_exudbg.log`, `logs/fpgate_share.log`
- `scripts/`

PC1 원본(1 MB 초과, 커밋 안 함, `~/projects/swe3021-toolchain/p2check/exu_bound/` 아래):

| 경로 | 내용 | 크기 |
| --- | --- | --- |
| `work/<app>/<tag>/` | bound 출력 (`bound_<tag>.json`, run.log, ptrace 등) | 1.2 GB |
| `fpgate/<app>.json` | record×core gating 파일 | 1.1 MB |
| `mcpat_dbg/` | 디버그 McPAT 사본 | |
| `dbg_run/` | swaptions dump400 McPAT 출력 | |

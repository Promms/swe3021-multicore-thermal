# synergy_check: `synergy_review.md` 5절의 gem5 없는 확인 네 가지

owner 연구 노트(팀 보고서 문장 아님). gem5 실행·빌드 없음. 기존 HF 팀 run(8앱, 22 nm, base 정책)의 per-record McPAT 입력과 stats, McPAT·HotSpot 재실행만 썼다. 열 루프는 `bound_hotspot`과 같다(r_convec 0.14, records 0..n-2, 자기 전력 정상 상태 + transient, 0.02 K 규칙). thermal run 279개 모두 수렴했다(`logs/runs.log`).

## go/no-go 근거: "RAT bypass + IQ wakeup gating + RF read skip"

| 질문 | 답 (숫자) |
| --- | --- |
| corrected DCL에서도 ren이 열점인가 | **아니다.** 8앱 중 ren 열점 0개다. 열점은 exu 6앱, lsu 1앱(freqmine), router 1앱(canneal, 원래 router)이다. peak은 평균 −3.27 K(정상 상태), −3.77 K(transient)다. 최대 ren 블록은 최대 exu 블록보다 0.08–1.29 K 낮다(stock에서는 canneal을 뺀 7앱에서 1.7–3.5 K 높았다). static width 4 이득은 −4.84 K(stock, gate)에서 −0.93 K(corrected)로 줄어든다. |
| exu 분해로 본 조합의 기대 Δpeak | IQ wakeup은 exu 동적 전력의 1.4%, RF read는 3.3%다. wakeup −90%와 RF read 25–50% skip을 합치면 **exu −2.1 ~ −2.9%**다. RAT bypass(읽기 30–50% 가정)는 corrected ren을 −5 ~ −8% 줄인다. 이 둘을 더한 **기대 Δpeak은 −0.25 ~ −0.36 K(corrected DCL)**다. stock DCL에서 DCL을 모든 lookup에 매기면 −0.31 ~ −0.46 K다. bypass된 read에서 DCL까지 같이 빼면(이중 계산) −1.6 ~ −2.5 K다. IQ 전체와 RF read 전체를 다 없앤다고 가정해도 상한은 −1.25 K다. |
| squash 비율로 본 fetch gating의 가치 | renamed 중 commit되지 않는 비율은 HF 8앱에서 4–22%다(평균 12.1%, proxy). 앱별로는 blackscholes·bodytrack·streamcluster·swaptions가 4–6%, canneal·dedup·fluidanimate·freqmine이 16–22%다. wrong-path 감소율로 Manne의 −38%를 쓰면 rename 이벤트가 평균 −4.6% 준다. 이것을 ren 기울기에 대입하면 Δpeak은 stock −0.28 K, corrected −0.02 K다. exu 이벤트도 같은 비율로 준다고 하면 추가로 약 −0.5 K다(4.6% × 0.104–0.113 K/%, 추정). |

- **기울기(8앱 평균, 전 tile):** stock에서 exu 동적 전력 1%당 −0.104 K, ren 1%당 −0.061 K다. corrected에서는 exu 1%당 −0.113 K, ren 1%당 −0.0044 K다.
- **비교 기준:** `synergy_review`의 목표 한계는 −3 K 근처다. 이 조합의 기대치는 corrected에서 그 값의 약 1/10이다.

## 1. McPAT DCL 회계 (`table_dcl.md`)

팀 McPAT 사본은 PC1 `~/projects/swe3021-toolchain/mcpat_p2`다. McPAT 1.3(git 74d4759)에 p2 로컬 수정(`core.cc`, `cacti/powergating.cc`)이 들어 있다. md5는 core.cc e62b5288…, logic.cc 9bf6fb5c…, binary ef27a297…다. 줄 번호는 이 working copy 기준이다.

- **비교기 수:** `logic.cc:162`의 `num_comparators = 3*(decodeW^2 - decodeW)`다. decode_width 8이면 168개다. fp DCL도 decodeW를 쓴다.
- **read당 회계:** `core.cc:2601-2606`(RAM RAT, PhysicalRegFile)에서 `iFRAT->stats_t.readAc.access * (RAT read 에너지 + idcl->power.readOp.dynamic)`로 계산한다. 그래서 RAT read 한 번마다 168개 비교기 전체의 에너지가 붙는다. fp도 같은 방식이다(fFRAT, fdcl, `fp_rename_reads`). `core.cc:2575-2576`의 idcl stats(3W²×reads)는 OOO 경로에서 쓰이지 않는다.
- **비교기 폭:** `core.cc:1595-1596`에서 idcl/fdcl을 phy_ireg_width/phy_freg_width로 만든다. 이 값은 `core.cc:4390-4391`에서 ceil(log2(phy regs 168)) = 8로 정해진다. 여기에 `logic.cc:145-148`에서 `compare_bits += 16 + 8 + 8`이 더해져 **40 bit**가 된다. +32는 하드코딩이다.
- **RAT 포트·entry:** 포트 수와 entry 폭은 입력에서 유도된다. int FRAT은 `2*decodeW` read, `decodeW` write, RW 1개다(GC용, 하드코딩, `core.cc:1385-1387`). fp FRAT은 `fp_decodeW` = fp_issue_width로 정해진다(`core.cc:4298`). entry 수는 archi_Regs_IRF_size(16)이고, entry 폭은 ceil(phy_ireg_width×(1+checkpoint)/8) byte다(`core.cc:1368,1374`). checkpoint_depth 입력은 0이다.
- **크기:** `scripts/dcl_mcpat.sh`, `scripts/dcl_fit.py`로 쟀다. swaptions dump400을 width_power의 `MCPAT_DCL_W` 빌드(DCL 비교기 수만 바꿈)에 넣었다. DCL_W는 8과 2, phy_Regs는 32–65536(비교 폭 37–48 bit)으로 바꿨다. 결과는 E_DCL = 2.70e-11 J/RAT read였다. 에너지 모델의 rename_reads 계수 2.910e-11 J 중 92.8%에 해당한다. 앱별로 DCL은 ren 동적 전력의 66–71%다. 비교기 에너지는 폭에 대해 선형이다(잔차 0.11%). 이를 4 bit와 5 bit로 외삽하면 40 bit 대비 0.114와 0.139다.
- **corrected DCL:** `scripts/bound_dcl.py`로 계산했다. width_power `bound2.py`에 `--dcl-*`를 더한 것이다. record와 core마다 ren 동적 전력에서 E_DCL×(int + fp RAT reads)를 빼고, decoded 명령당 10.5회 비교(3W(W−1)/2 ÷ W)를 4 bit(int) / 5 bit(fp, read 비율로 섞음) 폭으로 더한다. corrected DCL 에너지는 stock의 0.5–0.7%가 된다. McPAT 소스는 고치지 않았다. ren chip 동적 전력은 예컨대 swaptions에서 5.56 W에서 1.80 W로 준다.
- **width 4:** width_static w4 run에 같은 보정을 했다. gate는 group당 4.5회 비교, mcpR은 비DCL ren ×0.855다(R4 = 0.418에서 DCL 몫을 뺀 값). 4앱 평균 Δpeak은 아래와 같다.

| 경우 | stock | corrected |
| --- | --- | --- |
| gate | −4.84 K | −0.93 K |
| mcpR | −4.96 K | −1.01 K |
| model (이벤트만) | −1.30 K | – |

## 2. exu 분해 (`table_exu.md`)

- **McPAT print_level 5:** 앱당 10 record, 16 core 합이다. 하위 항목 합은 exu runtime의 97–99%다. 8앱 평균 비율은 아래와 같다. wakeup과 select는 McPAT 출력에서 나뉘지 않는다.

| 하위 항목 | exu 동적 전력 중 비율 |
| --- | --- |
| scheduler | 22.0% (int IQ 4.0, fp IQ 4.0, ROB 14.0) |
| RF | 7.9% (int 5.1, fp 2.8) |
| int ALU | 12.9% |
| FPU | 24.4% |
| complex ALU | 10.6% |
| result bus | 19.8% |

- **에너지 모델 이벤트별(bound.py가 쓰는 전력):** IQ는 wakeup 1.4%, read(issue) 4.9%, write(dispatch) 1.8%다. IQ 합 8.1%는 McPAT의 8.0%와 맞는다. RF는 read 3.3%, write 4.7%다.
  - 모델에서 ALU와 bus는 같은 입력값(`gem5_to_mcpat.py:218-219`)이라 둘의 분리가 식별되지 않는다.
  - 상수 P0(exu의 31.5%)에 FPU·complex ALU 기본 전력이 들어간다. 그래서 하위 항목 비율은 McPAT 출력을 기준으로 삼는다.
- **환산:**
  - IQ wakeup −90%는 exu 1.2%다(McPAT IQ 전체를 상한으로 쓰면 7.2%).
  - RF read skip 25–50%는 exu 0.8–1.6%다.
  - 둘을 합친 2.1–2.9%는 격자의 exu 0–5% 칸 사이다. stock r0e5는 −0.57 K, corrected 기울기로는 −0.24 ~ −0.32 K다.
- **기존 스크립트 문제:** 이 parser(width_power `mcpat_vars.py`와 같은 것)는 원래 bus 값을 L2 값으로 덮어썼다. bus 다음 "L2" 제목에 콜론이 없어서다. 여기서는 고쳤다(`scripts/mcpat_parse.py`). width_power의 bus 비율 1.000도 같은 영향을 받았을 수 있다(확인 안 함).

## 3. 기존 stats (`table_stats.md`)

- **HF stats의 한계:** `power.txt.gz`에는 renamedInsts, squashedInsts, full events가 없다. 그래서 squash는 proxy 두 개로 봤다: (decoded − committed ops)/decoded와 undoneMaps/(committed + undone).
- **paper 설정(cmp_paper16c, 5앱)과 w8 fluidanimate 전체 stats로 proxy 검증:** 정확한 값 (renamed − committed)/renamed는 5.3–18.3%다. decoded proxy는 이보다 0.6–2.1 pt 높고, undone proxy는 −1.1 ~ +0.3 pt 차이다. rename.squashedInsts/renamed는 0.3–1.3%뿐이다(rename 단계에서 버려진 것만 센다).
- **full event(ticking cycle당):**
  - ROB full은 모든 run에서 1.3% 이하다.
  - IQ full은 paper 설정에서 4.5–45%다(FU pool 2/1/1/1). team 설정 fluidanimate에서는 1.9%다.
  - LQ full은 0이고, SQ full은 1.0% 이하다.
- **stall 구간의 rename 활동:** 100k-cycle record×core 단위로, stall 비율 사분위(cycle 기준)별 renamed/cycle을 봤다.
  - 전체 stall 기준 Q4/Q1은 0.87–1.09다.
  - ROB full 기준 Q4/Q1은 0.98–1.04다.
  - 즉 stall이 많은 구간에서도 rename 활동은 많아야 13% 낮다.
  - 이 단위에서는 ROB-full 구간 자체가 드물다(Q4 평균 ROB full ≤ 1.7%). 100k cycle보다 짧은 memory phase는 보이지 않는다(한계).
- **core peak 온도와 idle의 상관(HF, 16 core, Pearson r):**
  - idle 차이가 있는 5앱(blackscholes, bodytrack, dedup, fluidanimate, swaptions)에서 r = −0.74 ~ −0.94다. 다만 idle ≥ 90% core 1–2개가 r을 끌어올린다. 그 core를 빼면 −0.11 ~ −0.90이다.
  - 이 5앱에서 가장 뜨거운 core는 모두 idle이 가장 적은 core다(idle 0–24%).
  - freqmine은 idle 0%(r 정의 불가에 가까움, +0.41), streamcluster는 0.3–0.9%(−0.09), canneal은 10–22%(−0.17)다. 이 셋은 idle 편차가 거의 없다.
  - 즉 "뜨겁지만 기다리는" core는 이 데이터에서 보이지 않는다.

## 4. ren × exu 격자 (`table_grid.md`)

`bound.py`(bound_hotspot와 동일 사본)를 썼다. base 정책, 전 16 tile, 8앱 평균 Δ steady peak(K)다. [ ]는 열점이 ren/exu/기타인 앱 수다.

| ren \ exu (stock) | 0 % | 5 % | 10 % | 15 % | 20 % |
| --- | --- | --- | --- | --- | --- |
| 0 % | 0 [7/0/1] | −0.57 | −1.10 | −1.60 | −2.08 |
| 10 % | −0.62 | −1.18 | −1.71 | −2.21 | −2.69 |
| 20 % | −1.23 | −1.78 | −2.30 | −2.79 | −3.27 |
| 30 % | −1.83 | −2.37 | −2.88 | −3.37 | −3.84 |
| 40 % | −2.43 | −2.96 | −3.46 | −3.95 | −4.42 [7/0/1] |

- **stock 격자:** 모든 칸에서 열점은 ren 7앱, router 1앱이다. 효과는 거의 더해진다. r40e20은 −4.42 K로, 단독 값의 합 −4.51 K와 비슷하다.

corrected DCL baseline 위의 격자다.

| ren \ exu (corrected) | 0 % | 10 % | 20 % |
| --- | --- | --- | --- |
| 0 % | 0 [0/6/2] | −1.19 [0/4/4] | −2.25 [0/3/5] |
| 20 % | −0.09 | −1.27 | −2.37 |
| 40 % | −0.17 | −1.35 | −2.46 [0/5/3] |

- **corrected 격자:** ren을 줄여도 거의 변화가 없다. exu를 줄이면 열점이 lsu·router로 옮겨간다.
- **조합의 위치:** 조합은 exu −2.1 ~ −2.9%, ren −5 ~ −8%다. 위 표에서는 r0e0와 r0e5(stock) 사이, 또는 corrected 표의 0/0과 0/10 사이의 1/4쯤이다.

## 한계

- **corrected DCL의 가정:**
  - 비교 수는 full 8-group 가정이라 실제 비교 수의 상한이다.
  - 폭 4/5 bit는 McPAT 입력 archi_Regs(16/32) 기준이다. gem5 x86은 microcode 임시 레지스터를 포함하면 더 많다. 6 bit로 잡으면 r = 0.163이고, corrected DCL은 stock의 약 1%다.
  - 37–48 bit 범위의 선형 fit을 4–5 bit로 외삽했다.
- **에너지 모델:** 1/5 pipeline-register 몫이 corrected ren의 약 57%를 차지한다. 이 비율 배분은 팀 에너지 모델이 정한 것이다.
- **이벤트 변화 미반영:** 조합 기대치는 이벤트 비율 가정에서 나왔다(bypass 30–50%, RF skip 25–50%, wakeup −90%는 Folegnani). gem5 counter run이 없다. IPC, 실행 시간, 다른 블록 활동의 변화도 넣지 않았다(bound와 같은 상한식).
- **stats 범위:** stall과 squash의 정확한 값은 paper 설정 5앱과 team 설정 fluidanimate 1앱뿐이다. HF 8앱은 proxy다. 분석 단위는 100k-cycle 구간이다.
- **McPAT exu 분해:** 앱당 10 record 표본이다. 에너지 모델 분해는 모든 record를 썼다.

## 파일

- `README.md`, `table_dcl.md`, `table_exu.md`, `table_stats.md`, `table_grid.md`
- `summary.json`: go/no-go 숫자, 기울기, 환산
- `summary_thermal.json`: 모든 thermal run의 peak·블록
- `exu_summary.json`, `stats_summary.json`
- `measured/dcl_fit.json`: DCL McPAT 측정과 fit
- `measured/model_split/*.json`: 앱별 에너지 모델 그룹 합
- `logs/runs.log`: thermal run 279개
- `logs/stats_analysis.log`
- `jobs_*.txt`, `launch*.sh`
- `scripts/`
  - `bound.py`: bound_hotspot 사본
  - `bound_dcl.py`
  - `runs.sh`
  - `dcl_mcpat.sh`, `dcl_fit.py`
  - `mcpat_exu.sh`, `mcpat_parse.py`, `model_split.py`, `exu_table.py`
  - `stats_extract.py`, `stats_all.sh`, `stats_analysis.py`, `stats_table.py`
  - `summ.py`, `final.py`
  - 보조: `peek.sh`, `chk.py`, `q*.sh`

PC1 원본(1 MB 초과, 커밋 안 함, 모두 `~/projects/swe3021-toolchain/p2check/synergy_check/` 아래):

- `work/<app>[_w4]/<tag>/`: bound 출력. `bound_<tag>.json`, run.log, ptrace 등
- `dcl/swaptions_400/`: McPAT 출력 10개
- `exu/<app>/dump*/out.txt`: McPAT 출력 80개
- `stats/{hf,paper,w8}_*.json`: per-record per-core stats 추출, 2–18 MB
- `split/`

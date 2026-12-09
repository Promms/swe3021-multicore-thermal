# core_hotspot: 코어 열점 낮추기 (rename / issue 폭 줄이기)

owner 개인 개선안 연구 노트. 팀 보고서 문장 아님. 하위 폴더 README가 방법과 숫자의 원본이다.

## 목적

P2 팀 구성(3단계 캐시, 16 O3 코어, 22 nm, HotSpot)에서 가장 뜨거운 블록은 거의 항상 `core<i>_ren`이다
(8앱 중 7앱, canneal만 router9; `bound_hotspot/table.md` Reference). 이 열점을 낮추는 두 후보를 비교했다.

- 후보 1: 스레드-타일 매핑 바꾸기 (`bound_hotspot`, 후처리만)
- 후보 2: rename / issue 폭 줄이기 (`bound_hotspot` 상한 → `width_static` gem5 rename 6/4 →
  `width_power` 전력 모델 근거 → `issue_width` gem5 I4 / RI4)

공통 조건: HF 팀 base 실행이 폭 8 기준, r_convec 0.14, 자기 정상상태 + 그로부터의 과도해석, 기록 0..n-2.

## 후보 1을 접은 이유 (`bound_hotspot/table.md`)

| 매핑 | policy | d 정상 peak 평균 K | 최선 K | d 과도 peak 평균 K |
| --- | --- | --- | --- | --- |
| static | base | -0.39 | -1.21 | -0.19 |
| search (선형 모델 local search) | base | -0.63 | -2.53 (fluidanimate) | -0.00 |
| win50 (5M cycle마다 재매핑) | base | -0.42 | -1.30 | -0.27 |
| win10 (1M cycle마다) | base | -0.28 | -1.22 | -0.51 |

- 이동 비용 0, 창 안의 미래 전력을 아는 oracle로 고른 상한인데도 8앱 평균 -0.6 K 이하.
- blackscholes, swaptions, streamcluster, freqmine은 어느 매핑이든 -0.1 ~ -0.6 K. search의 과도 peak 평균은 -0.00 K.
- 같은 데이터에서 ren 동적 전력 -50 % (모든 코어) 상한은 -2.91 K (8앱 평균). 그래서 후보 2로 갔다.

## 후보 2 결과 (`issue_width/table_runs.md`, 4앱 평균: swaptions, bodytrack, blackscholes, freqmine)

R4 = renameWidth 4 (`width_static`), I4 = issueWidth 4, RI4 = 둘 다 4. 다른 폭은 8. 명령어 수는 폭 8과 0.01 % 이내
(freqmine R4/RI4 -0.087 %).

| config | cycles % | model K | cons K | gate K | McPAT dyn K | McPAT full K | 1 K당 cycle % (cons / gate / McPAT dyn) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R4 | +4.09 | -1.30 | -4.00 | -4.84 | -4.96 | -3.64 | 1.02 / 0.85 / 0.82 |
| I4 | +0.36 | -0.06 | -0.06 | -0.06 | -2.79 | -3.00 | - / - / 0.13 |
| RI4 | +4.14 | -1.33 | -4.02 | -4.85 | -7.43 | -6.22 | 1.03 / 0.85 / 0.56 |
| RI4 - R4 | +0.05 | -0.03 | -0.03 | -0.02 | -2.47 | -2.58 | |
| 팀 cb2l2d (fluidanimate) | +7.72 | -2.4 | | | | | 3.22 |

- 앱별 cycle % (R4 / I4 / RI4): swaptions +2.48 / -0.00 / +2.52, bodytrack +6.51 / +1.29 / +6.56,
  blackscholes +0.31 / -0.02 / +0.35, freqmine +7.05 / +0.16 / +7.13.
- R4 cons 정상 peak 앱별 범위 -2.65 ~ -5.50 K. chip 전력 -7.25 W, 에너지 -2.19 %.
- I4는 gem5 이벤트 수를 거의 바꾸지 않아 게이팅 칩(cons/gate)에서는 ~0 K. I4의 -2.8 ~ -3.0 K는 4-wide로 *설계한* 칩의
  McPAT exu 비율(0.800)에서만 나온다.
- rename 6 (`width_static/table.md`): cycles +0.00 (blackscholes) ~ +2.79 % (bodytrack), model d peak -0.33 ~ -1.22 K
  (blackscholes +0.03 K).
- fluidanimate는 평균에서 뺐다: 폭을 바꾸면 게스트 OS의 스레드 배치가 바뀌어 cycle이 -11.8 % (폭 6) / -24.8 % (폭 4),
  전력 +6.8 / +18.1 W. 폭 8 재실행은 HF base와 cycle 단위까지 같다(111,194,858). 팀 cb2l2d 숫자도 같은 민감도를 가질 수 있으나
  확인하지 않았다.

## 전력 모델 근거 (`width_power/README.md`)

- 팀 per-event 모델(`p2_energy`, 폭 8에서 fit)에는 폭 입력이 없다. 폭은 이벤트 수와 실행 시간으로만 들어간다 = `model` 행.
- McPAT(`gem5_to_mcpat.py`)는 renameWidth 입력이 없다. Renaming unit은 decode_width로, exu는 issue_width / peak_issue_width /
  fp_issue_width로 크기를 정한다.
- McPAT 비율 (HF base 기록 5개, 기록 간 차 < 0.01):

| 경우 | ren dyn | exu dyn | 뜻 |
| --- | --- | --- | --- |
| gphys 6 / 4 | 0.805 / 0.610 | 1 | 고정 8-wide 칩, 비교기만 게이팅, 물리적 DCL 수 (k-1)/7 (cons) |
| G 6 / 4 | 0.683 / 0.464 | 1 | 고정 칩, McPAT DCL 회계 (gate) |
| R 6 / 4 | 0.661 / 0.418 | - | rename 폭 설계 (int + fp RAT / free list) |
| I 6 / 4 | - | 0.900 / 0.800 | issue 폭 설계 (exu 누설 0.937 / 0.884, 면적 0.819 / 0.685) |

- 폭 8에서 McPAT DCL이 ren 동적의 68 %. DCL은 W^2 - W로 커지므로 rename은 게이팅해도 대부분 줄어든다(G가 R 절감의 93~95 %).
- exu에는 폭의 제곱 항이 없고 전부 포트 수 배열 스케일링이다. 고정 크기 칩에서 포트만 게이팅하면 접근당 에너지는 8-포트 값
  그대로(Safi et al., TVLSI 2010). 그래서 issue 쪽 보수 경우는 exu x 1.
- 문헌: Kucuk et al. PATMOS 2003 (RAT 에너지 -30 %), Brooks & Martonosi HPCA 2001 (decode throttling), Bahar & Manne ISCA 2001.

### 후처리 수정: pipeline_duty_cycle ÷ issueWidth (저장소 밖)

`problem1/gem5_to_mcpat.py:227`은 `pipeline_duty_cycle = 발행 op / (cycles x issueWidth)`. per-event 모델은 폭 8 파이프라인
레지스터 에너지를 duty x cycle로 ifu/ren/lsu/mmu/exu에 매기므로 issueWidth 4이면 이 항이 2배가 된다(freqmine RI4 첫 계산:
이벤트 수 1 % 이내인데 R4 대비 chip +8.5 W; `issue_width/post_dutyartifact.log`).
수정은 저장소 코드가 아니라 `issue_width/scripts/post.sh`의 staging 단계에 있다: 전력 입력용 config.json 사본에서 issueWidth를
8로 바꾼다(실행 원본 config.json은 그대로). `gem5_to_mcpat.py`는 바꾸지 않았다. 좁은 issue의 gem5 실행을 `p2_energy`에 넣는
사람은 같은 문제를 만난다.

## 한계

- 열점 블록 크기와 floorplan은 그대로(`full`만 ren/exu 면적 축소, 남는 면적은 core rest로).
- McPAT 비율은 McPAT의 포트 수 스케일링이지 측정 회로가 아니다. gphys는 DCL만 줄인다는 가정.
- IPC 비용은 gem5 O3 폭 고정 실행. 동적으로 폭을 바꾸는 정책(전환 비용, 트리거)은 돌리지 않았다.
- base policy만 (WaFFLe와 함께는 bound_hotspot 상한만 있음). 4앱, LP=1 구간 하나씩.
- 후보 1은 이동 비용 0, oracle 상한.
- I6 / RI6 gem5 실행은 하지 않았다(`issue_width/README.md` B2 계획만).

## 재현

코드: 이 브랜치의 `p2_fs.py --rename-width N --issue-width N`, `run_compare.sh` env `RENAME_WIDTH`, `ISSUE_WIDTH`,
`CMP_DIR`, `SKIP_POST`. gem5 `toolchain/gem5/build/X86_P2/gem5.opt` md5 42d4d02d1c45c5b2fd5a29e44a21f1b0.

```sh
# gem5 (LP=1 checkpoint + markers, base policy). R4: RENAME_WIDTH=4, I4: ISSUE_WIDTH=4, RI4: 둘 다
LP=1 RENAME_WIDTH=4 ISSUE_WIDTH=4 SKIP_POST=1 CMP_DIR=$P/issue_width/runs_RI4 \
  bash problem2/gem5/run_compare.sh swaptions:base
# 후처리 (stage, per-record McPAT 입력, bound2.py 경우별). post.sh는 $P/issue_width 아래 실행 결과를 기다리는 watcher
bash research/core_hotspot/issue_width/scripts/post.sh      # width_static: width_static/scripts/post.sh
python3 research/core_hotspot/issue_width/scripts/table_runs.py
```

`$P` = `~/projects/swe3021-toolchain/p2check`. 스크립트 안 경로는 PC1 WSL(`Ubuntu-24.04`) 기준이고, 입력은
`$P/rconv_sweep`(stage, inputs, `hf/pw/energy`)를 쓴다. 각 폴더 `scripts/`와 README에 전체 흐름이 있다.

## 여기 넣지 않은 것 (PC1 WSL `~/projects/swe3021-toolchain/p2check/` 아래)

파일당 1 MB 넘는 것과 gem5 출력, 재생성 가능한 중간물은 넣지 않았다.

| 경로 | 크기 | 내용 |
| --- | --- | --- |
| `bound_hotspot/work/` (R/R.json, hotspot.log 제외) | 1.5 GB | bound.py 실행별 출력, ptrace/ttrace |
| `bound_hotspot/perms/*_win*.json` | 2.6 MB | 창별 매핑 (static / search는 넣음) |
| `width_static/runs_w4/`, `runs_w6/`, `runs_w8/` | 1.9 GB | gem5 출력 (stats.txt.gz, power.txt.gz, config.ini/json, log) |
| `width_static/inputs/`, `stage/`, `work/`, `cache/` | 6.5 GB | per-record McPAT 입력, staging, bound.py 출력 |
| `width_static/mcpat_width/ref*/` | 1.8 MB | McPAT 입력 XML / 출력 (요약 `mcpat_width.json`은 넣음) |
| `width_power/mcpat_src/` | 14 MB | 패치한 McPAT 소스와 바이너리 (패치는 `width_power/mcpat_src/mcpat_p2_dclw.patch`, McPAT 1.3 대비: l1d-ports + return-value + MCPAT_DCL_W) |
| `width_power/mcpat_vars/<app>/` | 27 MB | McPAT 90회 입력 / 출력 (요약 `mcpat_vars.json`은 넣음) |
| `width_power/work/` | 102 MB | bound2.py 경우별 출력 |
| `issue_width/runs_I4/`, `runs_RI4/` | 1.3 GB | gem5 출력 |
| `issue_width/inputs/`, `stage/`, `work/`, `cache/`, `bound/work/` | 5.3 GB | 중간물 |
| `*.out` | 0 B | 빈 nohup 출력 |

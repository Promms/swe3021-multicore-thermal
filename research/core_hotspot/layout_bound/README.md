# layout_bound: 전력은 그대로, 열이 빠지는 길을 바꾸는 후보 (floorplan, 배치)

owner 연구 노트(팀 보고서 문장 아님). HF 팀 run(8앱, 22 nm, base/WaFFLe, revision 49df514)의 기록별 전력, HotSpot 재실행, 그리고 gem5 8 run(5절, GDVFS 확인)을 썼다. 기준선은 `c6_gating/work`의 base run(팀 floorplan, stock/corr, r_convec 0.10/0.14/0.15)이고, 그 가운데 수렴한 92개(r 0.15 stock freqmine·swaptions 4개 제외)를 썼다.

## 결론 표

8앱 평균 Δ 자기 정상 상태 peak(K), 팀 floorplan 대비. 판정 기준: corr r0.14 ≤ −1.0 K, 추정 성능 비용 ≤ 2%, r0.10에서도 절반 이상 남을 것.

| 후보 | 대표 변형 | corr r0.14 | corr r0.10 | stock r0.14 | WaFFLe 위 corr r0.14 | 비용 | 팀과 겹침 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1a 열점 블록 면적 확대, tile이 커짐 | A10g: exu +0.5, lsu +0.3, mmu +0.1, router +0.1 mm²/tile (tile +7.3%) | **−1.15** (−0.75 ~ −1.64) | −1.00 | −1.35 | −1.10 | 다이 면적 +7.3%. 블록 안 배선 길이 exu ×1.10, lsu ×1.07(면적 √비); 성능은 측정 안 함 | 없음 | **조건부 유지** (면적 비용, 아래 근거) |
| 1a 같은 방식, 두 배 | A20g: +2.0 mm²/tile (tile +14.5%) | −1.90 | −1.66 | −4.03 | −1.80 | 다이 +14.5% | 없음 | 1a와 같은 판정, 면적 비용 두 배 |
| 1c 같은 방식, exu 하위 유닛 해상도 (screening만) | +0.2 mm²/tile을 int ALU 0.10, complex ALU 0.05, IQ 0.05에 (tile +1.5%) | −1.06 (S 대비; 순서·bus 배분에 따라 −1.03 ~ −1.54) | −1.03 ~ −1.49 | −1.04 ~ −1.92 | – | 다이 +1.5%. 하지만 int ALU 묶음 면적 ×1.65(bypass 배선 ×1.28) | 없음 | **조건부 유지, 단 기준이 다르다**: S는 팀 block 모델보다 +1.7 ~ +3.0 K 뜨겁다. 팀 block 모델 대비로는 +0.5 mm²에서 −0.2 ~ +0.6 K다(`table_subsearch.md`) |
| 1b 면적을 L2·LLC에서 가져옴 (다이 고정) | A10d / A20d | −0.87 / −1.33 | −0.79 / −1.25 | −1.11 / −3.40 | −0.84 / −1.30 | L2·LLC 용량 −22% / −45% | 없음 | 접기 (A10d는 1 K 미달, A20d는 용량 절반이라 성능 비용 2% 이하로 보기 어렵다) |
| 1 대조: 같은 면적을 모든 블록에 고르게 | uniform_eq (+7.3 / +14.6%) | −0.56 / −1.06 | −0.48 / −0.91 | −0.90 / −1.69 | – | 다이 면적 | – | 1a의 "겨냥" 몫은 −0.59 / −0.85 K |
| 1 대조: 늘린 면적을 블록 옆 빈 공간(0 W)으로 | A10w / A20w | −0.53 / −0.73 | −0.41 / −0.56 | −2.92 / −3.21 | – | 다이 면적 | – | 블록 자체 밀도를 낮춰야 한다(빈 공간만 붙이면 고른 확대와 같다) |
| 2 tile 안 재배치 (블록 순서·행) | R1 (탐색, 블록 쪼개지 않음) | −0.68 (−0.45 ~ −1.06) | −0.64 | −1.79 | −0.66 | lsu와 exu 사이에 LLC 띠(0.8 mm)가 들어간다: load-use 경로가 길어진다 | 없음 (팀 floorplan은 팀의 가정, EXPERIMENTS 3.2) | 접기 |
| 2 exu·lsu를 반씩 쪼개 떼어 놓음 | R2 (탐색) | −0.83 | −0.76 | −1.72 | – | 실행 유닛을 두 cluster로 나누는 것과 같다 | 없음 | 접기 |
| 3 tile 뒤집기 | checker_xy (가장 나은 패턴) | −0.13 | −0.09 | +0.06 | – | 0 | 없음 | 접기 |
| 4 thread 배치 | 앱별 oracle 탐색 / 고정 규칙(loo) | −0.21 / +0.14 | −0.21 / +0.13 | −0.64 / −0.01 | −0.35 / −0.14 | 이동 비용 0 가정 | owner bound_hotspot(stock)과 같은 결과 | 접기 |
| 5 core를 보는 WaFFLe bank 선택 | 꺼진 way를 열점 가까운 bank로 | ≥ −0.07 (앱별) | ≥ −0.09 | ≥ −0.09 | (WaFFLe만) | miss 영향 평가 안 함 | 팀 EXPERIMENTS 6.1(bank 안 way 위치 0.017 K)과 같은 원인 | 접기 |

- 후보 1·2·3은 screening(`table_screen_*.md`)과 전체 loop(`table_full.md`)가 corr에서 0.01 K 안, stock에서 0.2 K 안으로 맞는다.
- 33 ms 창 지표도 정상 상태 값과 거의 같다(A10g corr r0.14: own −1.15, 창 −1.16 K). 블록 밀도를 바꾸는 효과는 방열판(약 14 s)을 거치지 않고 die·spreader(ms 단위)에서 나기 때문이다. C6(창 −0.03 K)과 다른 점이다.

### 유지 후보 1a의 근거와 한계
- **열점 이동이 없다.** 8앱 모두 줄고, 가장 작은 앱은 dedup −0.75 K다(corr r0.14). 열점은 같은 블록에 남거나(5앱) 다음 블록(exu, lsu)으로 옮겨 간다(dedup mmu→exu, streamcluster router→lsu, swaptions mmu→lsu). 탐색이 면적을 exu와 lsu에 많이 준 이유다(`table_full_apps.md`, `table_search.md`).
- **r_convec 의존이 작다.** r0.10에서 −1.00 K로 87%가 남는다. 블록 위쪽 수직 저항을 줄이는 효과라 heatsink 저항에 덜 민감하다. vf90(r0.10에서 73%)이나 C6 T_th 100(74%)보다 덜 줄어든다.
- **WaFFLe와 더해진다.** WaFFLe 위에서 −1.10 K로, base 위(−1.15)와 거의 같다. WaFFLe는 LLC 누설, 1a는 core 블록 밀도를 다루므로 겹치지 않는다.
- **비용은 성능이 아니라 면적이다.** +7.3% 면적의 절반 남짓(−0.56 K)은 다이가 커져서 생기는 몫이다. 겨냥해서 생기는 몫은 −0.59 K다. 빈 공간을 블록 옆에 붙이기만 하면 −0.53 K로 고른 확대와 같다. 그래서 이득을 얻으려면 블록 자체의 밀도를 낮춰야 한다(셀 사용률을 낮추거나 블록을 늘려 놓기). 그러면 블록 안 배선이 exu ×1.10, lsu ×1.07 길어진다. 이 배선이 bypass·LSQ 검색 같은 임계 loop에 있으면 주파수나 cycle 비용이 생긴다. HotSpot·gem5는 배선 지연을 모델하지 않으므로 이 비용은 여기서 재지 않았다. 문헌은 방향만 확인했다. thermal-aware floorplanning이 임계 단계 사이 배선을 늘려 성능을 깎을 수 있다는 것이다(Sankaranarayanan et al., JILP 2005; Chakravorty, Ranjan, Balasubramonian, Utah TR). 숫자는 확인하지 못했다.
- **McPAT 면적 타당성:** 1a는 McPAT 면적을 그대로 두고 블록만 늘린다(같은 회로, 같은 누설). 1b가 쓰는 L2·LLC 축소는 SRAM 면적 ∝ 용량 가정에서 용량을 직접 줄인다. A10d는 L2 1.43 → 1.11 mm², LLC bank 3.06 → 2.38 mm²(약 16 way 중 3.6 way)다. 팀 WaFFLe run의 평균 꺼진 way는 bodytrack·streamcluster 6–7, blackscholes 5.3, swaptions 3.2, canneal·dedup·fluidanimate·freqmine 0이다(`table_perm_ways.md`, `ways_now`). 용량이 필요한 앱이 있으므로 1b는 접었다.
- **block 모델 한계 → 하위 블록으로 확인 (`table_subblock.md`, `scripts/subblock.py`):** HotSpot block 모델은 블록 안 전력을 고르게 둔다. 그래서 exu를 McPAT 하위 유닛 6조각으로 나눠 다시 쟀다. 면적은 McPAT 값이고, 전력은 그 회계의 하위 유닛 전력이다. 조각 순서는 모르므로 두 가지로 했다.
  - 나누기만 해도 corr peak이 평균 +1.68 ~ +1.82 K 오른다. int ALU, IQ, complex ALU 조각이 1.2–1.8 W/mm²로 열점이 된다(exu 평균 0.77, FPU 0.4–0.8, RF 0.2–0.8). block 모델이 exu 열점을 낮게 보는 것이다.
  - 그 위에서 A10g(exu 조각을 모두 같은 비율로 키움)는 −1.34 / −1.46 K다. block 모델 값 −1.15 K보다 크다. 하위 블록 해상도에서도 1a는 남는다.
  - 예외는 canneal이다. 나누면 열점이 router에서 exu 조각으로 옮겨 가고, A10g 효과가 −1.01에서 −0.68 K로 준다.
  - 이 확인도 r0.14 base screening이다. 전체 loop와 다른 r은 하지 않았다.
- 팀 floorplan(tile 안 행 배치)도 팀이 정한 가정이다(`p2_thermal.ROWS`, EXPERIMENTS 3.2).
- **GDVFS와 함께 쓰면(5절):** 온도 대신 성능으로 돌려받는다. 에뮬레이션에서 A10g는 GDVFS 낮은 동작점 시간을 19–43% 줄인다(core 평균 늘어남: blackscholes 10.4 → 7.1%, bodytrack 5.8 → 3.3%, freqmine 16.1 → 13.0%, streamcluster 3.9 → 2.9%, swaptions 17.0 → 13.8%). 단, 가장 느린 core 기준(barrier)으로는 거의 그대로다(32.7 → 32.2%). gem5 확인은 5절.

## 1. 방법

### screening (`scripts/lin.py`, `screen.py`)
- 기준선 run의 블록 평균 전력 P̄과 정상 상태 T0를 쓴다. 블록 b의 전력은 P_b(T) = P̄_b + f_b·dLeak_b/dT(T0_b)·(T_b − T0_b)로 선형화했다. f_b = 그 run의 평균 누설 / 누설 표 값(core 블록), P̄/누설 표(LLC), 1(router, mc)이다.
- 정상 상태는 새 floorplan으로 HotSpot block 모델 steady를 반복해서 푼다(고정점, 0.005 K). HotSpot 한 번이 27 ms다.
- 팀 floorplan에서는 92개 기준선 전부를 정확히 재현한다(차 0).
- 기준선 92개 × 변형 약 140개를 이렇게 풀었다(`table_screen_area.md`, `table_screen_layout.md`).

### layout 생성기 (`scripts/layout.py`)
- 팀 `p2_thermal.floorplan`을 일반화했다. tile 행(아래→위), 블록 면적 배율, 면적 가져올 블록(donor), 블록 쪼개기(split, 전력 몫 지정 가능), tile별 뒤집기, tile 순서를 정할 수 있다.
- 기본값은 팀 floorplan과 같다(LLC+router 띠가 맨 아래 행).
- 바꾼 .flp는 `flp/`(team, A10g, A20g, R1, R2, mirror_checker_xy), spec은 `layouts/*.json`이다.

### 전체 loop (`scripts/bound_layout.py`, `runs.sh`)
- c6_gating `bound_c6.py`에 `--layout`을 더했다. 쪼갠 블록은 전력을 조각으로 나누고, 누설용 온도는 조각 평균이다. `--ways-map`(후보 5용)도 있지만 쓰지 않았다.
- `--layout team`은 기준선과 0.000 K 같다.
- 5 layout × 92 기준선(+r0.15 stock freqmine·swaptions는 기준선이 수렴하지 않아 뺐다)이다. 기록 loop, 누설 되먹임, 0.02 K 규칙은 기준선과 같다.
- 창 지표: base 정책은 자기 정상 상태에서 시작한 앞 1000 기록이다. WaFFLe는 같은 layout의 base 정책 정상 상태에서 시작한다(팀 기준선은 c6_gating과 같다).

### 탐색 (`scripts/search_layout.py`)
- **면적 greedy:** 한 단계마다 0.1 mm²/tile을 목적함수(corr r0.14 base 8앱 평균)를 가장 많이 낮추는 블록 종류에 준다.
  - corr grow: +1.0 → −1.15 K, +2.0 → −1.91 K.
  - r0.10: −1.00 / −1.68 K.
  - l2+llc donor: −0.87 / −1.32 K.
  - llc donor: −0.86 / −1.25 K.
  - stock grow: −3.81 / −4.85 K. stock은 ren 밀도가 큰 회계라 크다.
- **행 배치 국소 탐색:** 교환, 이동, 새 행 만들기, 행 교환을 썼다. 시작은 팀 배치와 손 배치 H2이고 2000회까지 돌렸다. 블록 가로세로비는 ≤ 6이다(팀 floorplan 최대 5.6).
  - 쪼개지 않으면 최선 −0.68 K(R1)다.
  - exu·lsu를 쪼개면 −0.83 K(R2)다.
  - exu·lsu·ifu를 쪼개면 −0.83 K다.
  - stock 목적함수로는 −2.42 K(ren을 떼어 놓음)다.

### thread 배치, bank 선택 (`scripts/perm_bound.py`)
- R 행렬(145×145, r별 HotSpot steady 145번)에 선형 누설을 넣어 ΔT = (I − R S)⁻¹ R ΔP로 계산했다. R P̄ + T_amb는 기준선을 1e-8 K로 재현한다.
- **tile 위치:** 모든 tile이 같은 평균 thread를 돌리면 가운데 4 tile이 모서리 4 tile보다 0.7–1.6 K 뜨겁다(corr r0.14, 앱별). thread 16개가 tile 16개를 다 채우므로 이 차이를 피할 곳이 없다. 그래서 배치 이득은 thread 사이 전력 차이(core W 최대−최소 0.1–3.7 W)에서만 나온다.
- **후보 5:** WaFFLe의 꺼진 way는 bodytrack·streamcluster에서 이미 bank마다 6–7개(최대 8)다. 나머지 앱은 0–5개다. way 하나는 bank 누설의 4.8%(약 0.03 W)이고 bank와 옆 core 사이 옆 방향 저항이 크다(lateral/vertical ≈ 47). 그래서 bank를 골라도 ≤ 0.09 K다.

## 2. 현재 floorplan의 이웃 (`table_neigh_team.md`, `table_neigh_R1.md`, `table_neigh_R2.md`)
- 팀 tile 9 기준이다. exu(0.77 W/mm²)는 lsu(0.69)와 2.0 mm를 맞대고, 작은 mmu(0.95)와 ren(0.62)이 exu 양 끝에 붙어 있다.
- tile 경계에서는 tile i의 ren과 tile i+1의 mmu가 0.75 mm를 맞댄다.
- 차가운 L2(0.18)와 LLC(0.19)는 exu와 1.4 mm, lsu와 2.0 mm만 닿는다.
- corr 회계에서 tile 안 core 블록 온도 차는 1–2 K뿐이다(예: blackscholes exu 71.9, mmu 71.8, ren 71.6, lsu 70.9, ifu 70.0 °C). 그래서 배치만 바꾸는 후보(2·3·4)의 여유는 이 1–2 K 안이다. 블록 밀도를 낮추면(1) 이 상한을 넘을 수 있다.

## 3. 잡음과 신뢰 범위
- 모두 같은 기록 전력에 후처리로 얹은 비교라 gem5 run 사이 잡음(8앱 평균 약 0.7 K)이 없다.
- screening과 전체 loop 차: corr 0.000–0.03 K, stock 0.004–0.21 K(A20g stock r0.14, 열점 이동이 큰 경우).

## 4. 버린 것과 이유
- mirror 패턴: checker_x·cols_x·rows_y는 오히려 +0.1 ~ +0.6 K다. 이웃 tile의 ren·mmu나 router끼리 맞닿게 된다.
- 손 배치 H1–H5: −0.18 ~ +0.12 K(corr)다. H5(ren을 가운데로)는 stock에서 −1.20 K로, stock의 ren 열점에만 맞는 배치다.
- thread 고정 규칙(loo): 앱마다 뜨거운 thread가 달라 오히려 +0.14 K다.

## 5. gem5 확인: A10g floorplan에서 GDVFS가 덜 걸리는가 (진행 중)

조건:
- 앱 4개(swaptions, blackscholes, freqmine, bodytrack) × {team, A10g}, 8 run(동시 4)이다.
- 같은 gem5-c6 바이너리를 쓴다(`--c6` 없이는 팀 바이너리와 같다, c6_gating). checkpoint·마커, LRU, r_convec 0.15, stock 회계도 같다.
- 차이는 `--layout`(p2_fs.py, 옵션을 안 주면 동작 같음)과 시작 상태다. 시작 상태는 각 floorplan의 자기 일관 GDVFS 상태다(emu `start.steady`). c6_gating 설계 B에서 같은 시작 상태가 이득을 가린 문제를 피하려고 이렇게 했다.
- 스크립트는 `scripts/run_L.sh`, `queue_L.sh`이고, 에뮬레이션 예측은 `table_emu_gdvfs.md`에 있다.
- 확인: A10g run의 `thermal/chip.flp`는 A10g 형상이다(tile 폭 3.84 mm, lsu 2.42 mm).

결과는 run이 끝나면 여기에 채운다.

## 6. 남은 방향 (후보 1a 다음)
1. **1a의 배선 비용 측정:** 블록을 늘려 생기는 지연을 gem5 파라미터로 근사한다(예: load-to-use +1 cycle, bypass +1 cycle). 그 성능 비용이 ≤ 2%인지 본다. 이 값이 1a 판정의 남은 조건이다.
2. **1a + GDVFS(5절):** 온도 대신 성능을 돌려받는 쪽이다. gem5 결과가 에뮬레이션(평균 core 늘어남 19–43% 감소)을 따르면 "같은 온도 한계에서 더 빠름"으로 비교할 수 있다.
3. **하위 블록 해상도의 기준선부터 정하기 (1c):** `table_subsearch.md`의 탐색 결과는 다음과 같다. int ALU·complex ALU·IQ 조각에 +0.2 mm²/tile만 주어도 S 대비 −1.0 ~ −1.5 K다. +0.5 mm²면 −1.8 ~ −2.4 K다(corr, 두 순서, 두 bus 배분, r0.10/0.14 모두).
   - 다만 이 기준(S)은 팀 block floorplan보다 1.7–3.0 K 뜨겁다. 그래서 이 숫자는 "block 모델이 보지 못하던 열점을 지운다"는 뜻이다.
   - 팀 보고서 기준(block 모델)과 비교하려면 먼저 하위 블록 floorplan을 기준선으로 쓸지 정해야 한다. 근거는 McPAT 하위 면적, bus 위치, 조각 순서다.
   - int ALU 묶음을 키우는 것은 bypass loop를 직접 늘린다. 그래서 1a보다 cycle 비용 위험이 크다. 1번의 gem5 지연 민감도가 여기에도 필요하다.

## 파일
- 표: `table_full.md`(전체 loop 요약), `table_full_apps.md`(앱별, 열점 이동), `table_screen_area.md`, `table_screen_layout.md`, `table_search.md`, `table_perm_ways.md`, `table_emu_gdvfs.md`, `table_neigh_*.md`, `table_subblock.md`, `table_subsearch.md`
- 요약 json: `subblock.json`(하위 블록 확인), `sub_grow_corr.json`·`subrobust.json`(하위 블록 탐색·민감도), `summary.json`(전체 loop run별·평균), `screen_summary.json`(screening 평균·앱별, 탐색 경로, 배치, bank)
- `layouts/*.json`(spec), `flp/*.flp`, `variants/*.json`(screening 변형 목록), `jobs_full_*.txt`
- `scripts/`: `layout.py`, `lin.py`, `screen.py`, `summ_screen.py`, `search_layout.py`, `perm_bound.py`, `neigh_table.py`, `bound_layout.py`, `runs.sh`, `launch.sh`, `make_tables.py`, `make_screen_tables.py`, `emu_layout.py`, `subblock.py`, `subsearch.py`, `subrobust.py`, `run_L.sh`, `queue_L.sh`
- 팀 코드 변경(이 브랜치만, 옵션을 안 주면 동작 같음): `problem2/gem5/p2_fs.py --layout`

PC1 원본(커밋 안 함, `~/projects/swe3021-toolchain/p2check/layout_bound/`):

| 경로 | 내용 |
| --- | --- |
| `work/<app>_<pol>/<bl>_r<r>/<layout>/` | 전체 loop 출력(bound json, ptrace, ttrace) |
| `screen/*.jsonl` | screening 원본(3.4 MB) |
| `search/` | 탐색 기록 |
| `R/R_<r>.json` | R 행렬 |
| `emu/`, `emu.log` | GDVFS 에뮬레이션 |
| `runs_L/` | gem5 run |
| `repo/` | gem5 run이 쓰는 이 브랜치 사본(82d2e40 + layouts) |
| `runs.log` | 전체 loop 기록 |

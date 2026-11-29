# Problem 2

GDP와 WaFFLe 구현. 빌드와 실행 방법은 [저장소 README](../README.md)에 있다.

| 파일 | 내용 |
| --- | --- |
| `gdp_policy.py` | GDP P1·P2 뱅크 정책 ([GDP] Algorithm 1·2) |
| `waffle_policy.py` | WaFFLe way 끄기 정책 ([WF] Algorithm 1) |
| `p2_mcpat.py` | gem5 통계 → McPAT 입력 |
| `p2_energy.py` | McPAT로 만든 이벤트당 에너지 모델과 선형성 확인 |
| `p2_thermal.py` | 구간별 블록 전력, 온도별 누설, floorplan, HotSpot transient 계산 |
| `gem5/p2_fs.py` | 체크포인트·복원 실행, 구간마다 정책 호출, 전력 기록 |
| `gem5/p2_core.py` | O3 코어 구성 |
| `gem5/mesi_two_level_mesh.py`, `gem5/mesi_three_level_mesh.py`, `gem5/garnet_mesh.py` | 2·3단계 캐시와 4×4 Garnet mesh |
| `gem5/power_trace.py` | 0.1M cycle마다 전력에 필요한 카운터 기록 |
| `gem5/run_compare.sh` | 비교 실행과 후처리 |
| `gem5/policy_replay.py`, `gem5/waffle_replay.py`, `gem5/waffle_checks.py` | 실행 기록으로 정책 결정과 기구 동작을 다시 계산해 확인 |
| `gem5/*_toggle_test.py`, `gem5/stale_check.py`, `gem5/se_check.py` (+ `array_walk.c`) | Ruby random tester와 SE 실행으로 하는 기구 검증 |
| `gem5/pchase.c` | 캐시 단계별 지연을 재는 pointer chase |
| `gem5/c1.py`, `gem5/bank_dist.py` | 실행 통계에서 LLC 뱅크별 접근 분포 보기 |
| `gem5/patches/` | gem5 패치 (적용 순서는 저장소 README) |

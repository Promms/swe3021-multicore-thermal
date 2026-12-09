# 열점은 rename의 에너지/op에서 깎아라

**결론: 다음 방향은 width를 더 줄이는 것이 아닙니다. rename의 *에너지/op*를 줄이는 power-aware rename이 맞습니다.** 구현 내용은 intra-group RAW/WAW RAT bypass와 reduced-port RAT(8-wide 기준 24R/8W → 12R/6W)입니다. 문헌 수치는 RAT power −48%, rename 전체 power −42%, 평균 slowdown 0.5%입니다 ([Moshovos](https://www.eecg.toronto.edu/~moshovos/research/renaming.pdf)). 이 기법이 width 4보다 나은 이유는 세 가지입니다. 첫째, cycle 비용이 width 4(+4.1%)의 약 1/8입니다. 둘째, 팀의 per-event power model에도 그대로 반영됩니다. 이 모델은 width 입력이 없어 width 4가 −1.3 K로만 나왔지만, RAT access 횟수를 줄이는 방식은 이벤트 수 감소이므로 그대로 잡힙니다. 셋째, gem5 counter 추가와 rename loop의 포트 예산 stall 정도면 되므로 하루에서 이틀이면 구현됩니다. 다만 lateral R(~27 K/W)이 vertical R(~0.58 K/W)보다 훨씬 커서, 열점 온도는 거의 그 block 자체의 power density로 결정됩니다. 따라서 ren만 겨냥한 기법은 ren 온도가 다음으로 뜨거운 block(exu/mmu/lsu) 수준까지 내려가면 더 이상 효과가 없습니다. 이 한계 때문에 ren 쪽에서 얻을 수 있는 K는 static width 4의 McPAT 결과(−4 ~ −5 K) 근처에서 막힐 가능성이 큽니다. 결국 이번 주의 목표는 더 많은 K가 아니라 같은 K를 더 적은 %로 얻는 것(K/% 개선)입니다. 마지막 데이터 포인트는 이 기법을 teammate의 cb2l2d와 쌓은 조합입니다. 둘은 작용하는 block도, 줄이는 power 종류(core dynamic vs cache leakage)도 달라서 대체로 더해질 것으로 예상합니다.

## 약한 lateral spreading이 판을 정한다: ΔT ≈ R_vert × ΔP_block

R_lat/R_vert ≈ 47이면 HotSpot에서 block 온도 상승은 거의 자기 power에 R_vert를 곱한 값입니다. 옆으로 빠지는 열은 몇 % 수준입니다. 이는 Heo et al.이 worst case로 둔 "infinite lateral thermal resistance" 가정과 사실상 같은 regime입니다 ([Heo et al., ISLPED'03](https://scale.eecs.berkeley.edu/papers/actmigration-islped2003.pdf)). 지금까지의 결과도 이 물리로 설명됩니다. thread mapping(−0.6 K)과 LLC 쪽 WaFFLe/GDP(0.1–1 K)는 이웃이나 다른 tile이 열을 흡수해 주길 기대하는 기법이라 효과가 작습니다. cb2l2d(−2.4 K)는 cache leakage를 chip 전체에서 줄입니다. 그 결과 공통 heatsink node(r_convec 0.14)를 통해 모든 core 온도가 함께 내려간 것으로 보입니다. leakage-temperature loop가 runaway 근처에서 이득을 증폭한다는 것은 이론적으로 알려져 있습니다 ([arXiv 1806.06180](https://arxiv.org/pdf/1806.06180)). static issue width 4가 ~0 K인 것도 같은 맥락입니다. 열점은 ren인데 issue 쪽을 줄였기 때문입니다. Chaparro et al.도 rename table 온도 감소가 power density와 access당 에너지 감소에서 나왔다고 밝혔습니다. 같은 면적의 bulk silicon을 끼워 넣는 것으로는 같은 효과가 나지 않았습니다 ([Chaparro et al., HPCA'05](https://upcommons.upc.edu/bitstreams/c95c2336-ef25-4e13-b4fe-0720ad14b86f/download)).

이 regime에서 효과가 있는 것은 세 갈래뿐입니다. (1) 열점 block의 에너지/event를 줄이는 것, (2) 그 activity를 물리적으로 다른 block에 나누는 것, (3) voltage를 내리는 것입니다. 효율도 정리해 두겠습니다. width 4는 McPAT 기준 약 1.0–1.2 K/%, cb2l2d는 약 0.31 K/%입니다. 동적인 width throttle은 이 static 결과를 넘을 수 없습니다. 켜져 있는 시간이 일부뿐이므로 ΔT ≤ static이고, 얻을 수 있는 것은 cycle 비용 회수뿐입니다. Skadron TACO'04도 같은 결론입니다. duty cycle이 약 1/3을 넘으면 slowdown이 duty에 비례하고, local toggling은 global gating보다 오히려 나빴습니다 ([Skadron et al., TACO'04](https://www.cs.virginia.edu/~skadron/Papers/thermal_taco04.pdf)).

## 네 후보의 순위: K/% 효율과 일주일 구현 가능성

| 순위 | 후보 | Mechanism | 문헌 수치 | 이 setup 예상치 (추정) | 구현 (gem5 / McPAT / HotSpot) | Runs | 주요 risk |
|---|---|---|---|---|---|---|---|
| **1** | **Power-aware rename** (intra-group RAW/WAW RAT bypass + 12R/6W) | 같은 rename group 안에서 RAW 관계인 source와 WAW 관계인 dest는 dependency-check 결과로 mapping을 얻으므로 RAT를 건너뜀. 남는 access로 RAT 포트 수 축소 | RAT −48%, rename −42% power, 0.5% avg (worst 2.2%), rename stage 추가 시 1.2–1.7% ([Moshovos](https://www.eecg.toronto.edu/~moshovos/research/renaming.pdf)); intra-group check만으로 RAT 에너지 ~30% ([Energy Efficient Register Renaming](https://www.researchgate.net/publication/269464675_Energy_Efficient_Register_Renaming)) | −3 ~ −5 K (열점 이동 ceiling까지), +0.5–2% cycles | `rename.cc` loop에 counter와 포트 예산 stall 추가 (~100줄). McPAT/per-event model에 rename access count를 줄여 입력. HotSpot 변경 없음 | 1–2 config | 온도(K)로 보고한 문헌 없음 (power만 있음). McPAT이 RAT 포트 수를 어디서 유도하는지 미확인 |
| 2 | Memory-phase adaptive rename width | stall-time 비율(ROB head가 LLC miss load인 commit-idle cycle의 비율)이 높을 때만 width 4, compute phase에서는 8 | stall-time predictor가 가능한 절감 7.1%p 중 5.1%p 달성 ([Miftakhutdinov et al., MICRO'12](https://utw10235.utweb.utexas.edu/pub/rustam_micro12.pdf)); ILP 추종 width/window 적응 slowdown 11.68% vs PI-DVS 24.4% ([Jayaseelan & Mitra, DAC'09](https://www.comp.nus.edu.sg/~tulika/DAC09-jayaseelan.pdf)) | static width 4보다 K는 약간 적고 cycle은 +1–2% | `effRenameWidth` 변수와 10–100K cycle 주기 event (50–150줄). skid buffer는 최대 width 기준 유지. phase별 McPAT과 HotSpot transient ptrace 필요 | 2–3 | per-event model에서는 여전히 작게 나옴. steady-state 평균이 transient peak를 가림 |
| 3 | Selective per-core DVFS (+ width hybrid) | 가장 뜨거운 k개 core만 V/f 한 단계 낮춤. 모든 block의 dynamic power와 leakage가 같이 내려가므로 열점이 다른 block으로 옮겨가도 대응됨 | distributed DVFS 2.51x vs global 2.07x throughput ([Donald & Martonosi, ISCA'06](https://mrmgroup.cs.princeton.edu/papers/jdonald-isca2006.pdf)); hybrid(gating+DVS)는 DVS 단독 대비 DTM overhead −25% ([Skadron et al., TACO'04](https://www.cs.virginia.edu/~skadron/Papers/thermal_taco04.pdf)) | ceiling을 넘는 유일한 core-side knob. cost는 wall-time 기준으로 측정해야 함 | core별 `SrcClockDomain`(정적 설정). McPAT은 core별 V/f로 후처리 ([gem5 DVFS doc](https://gem5.org/documentation/learning_gem5/part2/arm_dvfs_support)) | 2–3 | x86 FS에서 per-core clock domain 동작 미검증. barrier 때문에 slowdown이 증폭될 수 있음. 22 nm V/f 점은 가정값 |
| 4 | Rename activity spreading (distributed RAT / ping-pong spare) | ren을 ren_a/ren_b 두 block으로 나눔. 시간 또는 공간에서 50% duty로 번갈아 사용 | peak −12.4 °C, IPC −2%, 면적 +6–30% ([Heo et al.](https://scale.eecs.berkeley.edu/papers/actmigration-islped2003.pdf)); rename table 온도 상승분 −34%, slowdown 2%, 면적 +3% ([Chaparro et al.](https://upcommons.upc.edu/bitstreams/c95c2336-ef25-4e13-b4fe-0720ad14b86f/download)) | ren 상승분 최대 ~50% 감소. 실제로는 ceiling에 막힘 | gem5는 +1 cycle 민감도 확인 run 정도. .flp에서 block 분할, power 50/50 분배 | 0–1 | "floorplan을 바꾼 것 아니냐"는 반론. die 면적을 고정하려면 rest에서 면적을 떼어 와야 함 |

1위를 고른 근거는 구조적입니다. width 4가 per-event model에서 −1.3 K에 그친 이유는 그 모델에서 rename 에너지/op가 고정이기 때문입니다. width를 줄여도 초당 이벤트 수가 cycle 증가분만큼만 줄어듭니다. RAT bypass는 이벤트(RAT read/write) 수 자체를 줄입니다. 그래서 두 power model이 같은 방향의 결론을 내고, McPAT과 팀 모델 사이의 불일치라는 약점이 사라집니다. Moshovos는 source register의 평균 42%가 같은 rename group 안에 producer를 둔다고 보고했습니다. 이 비율은 gem5에서 passive counter로 바로 측정할 수 있습니다.

2위는 "static width 4의 비용 회수"라는 이야기로는 좋습니다. 하지만 K는 늘지 않고, 검증하려면 transient ptrace가 필요해 run 대비 정보량이 적습니다. 3위는 ren을 줄인 뒤 열점이 exu/mmu/lsu로 옮겨가는 문제에 대한 유일한 core-side 해법입니다. voltage를 내리므로 leakage도 직접 줄어 loop 증폭까지 받습니다 ([Skadron et al., TACO'04](https://www.cs.virginia.edu/~skadron/Papers/thermal_taco04.pdf)). 다만 x86 FS에서 per-core DVFS가 제대로 도는지 이번 조사에서 확인하지 못했고, gem5 cycle을 wall-time으로 환산해야 하는 등 plumbing이 가장 많습니다. 4위는 문헌상 ΔT가 가장 크지만, block 단위 HotSpot에서는 사실상 "ren 면적을 두 배로 늘린 것"과 같습니다. 그래서 심사에서 DTM이 아니라 floorplan 변경으로 읽힐 위험이 큽니다.

순위에서 뺀 후보도 있습니다. exu로 열점이 옮겨갈 때 쓰는 O2C(temp −6.6%, throughput −11%)와 RF bank switching(−3.4 °C, 0.75%)은 survey 경유 수치라 보조 옵션으로만 둡니다 ([Kong et al. survey](https://www.cs.virginia.edu/~skadron/Papers/kong_dtmsurvey_csur.pdf)). ThermalHerd식 NoC routing은 canneal의 router 열점에만 해당하는 add-on입니다 ([Shang et al., MICRO'04](https://cse.sc.edu/~jbakos/713/papers/micro04-01.pdf)).

## WaFFLe/GDP, cb2l2d와는 작용 block과 power 종류가 다르다

WaFFLe/GDP와 cb2l2d는 모두 cache 쪽 leakage 기법입니다. 열점이 core 안의 ren에 있으므로, 이들의 peak 감소는 lateral 경로나 package를 통한 간접 효과일 수밖에 없습니다. 1위 후보는 열점 block의 dynamic 에너지/op를 직접 줄이는 core-internal 기법입니다. 그래서 차별점을 "작용 위치(core ren vs LLC/L2)", "power 종류(dynamic vs leakage)", "열 경로(R_vert 직접 vs heatsink 공유 node)"의 세 축으로 명확하게 쓸 수 있습니다. cache 쪽 기법을 조합한 연구에서는 이득이 sub-additive였습니다. DVFS 단독 15%, cache partitioning 단독 7%, 조합 20%였습니다 ([Nejat et al., IPDPS'19](https://research.chalmers.se/en/publication/513566)). 다만 그 이유는 cache를 뺏긴 core가 V/f를 올려야 했기 때문이고, 여기서는 그런 상충 채널이 약합니다. 남는 간섭은 cycle 쪽입니다. 그런데 1위 후보의 비용은 약 0.5%이므로, cb2l2d의 +7.7%에 거의 얹히지 않을 것으로 예상합니다. 역방향 이득도 있습니다. core가 식으면 인접 L2/LLC의 leakage가 온도를 따라 함께 줄어들 수 있습니다. 이 효과는 leakage loop를 수렴할 때까지(ΔT < 0.1 K) 반복해야 드러납니다.

## 최소 실험 계획: 4밤, 약 35 run, 12/15부터 작성

전제는 run 1개 = config 1개 × workload 1개, 하룻밤 ~10 run입니다. 12/12 시험 전후에는 무인으로 돌릴 수 있게 구성했습니다.

| 시점 | 에이전트 작업 / 야간 run | 산출물 |
|---|---|---|
| 12/9–10 낮 | `rename.cc`에 counter 추가 (intra-group RAW source 수, WAW dest 수, cycle당 RAT read/write 분포). `ratReadPorts`/`ratWritePorts` param과 예산 초과 시 group을 끊는 stall 추가 (기본값 무제한) | 패치 + 단일 workload smoke test |
| **Night 1 (12/10)** | baseline + counter (stall 없음), 12R/6W stall config, 각각 전 workload (~10 run) | bypass 비율, cycle 비용 |
| 12/11 낮 | per-event model에서 bypass된 RAT access를 빼고, McPAT에는 rename read/write count를 줄여 입력 (포트 수 반영 경로 확인). HotSpot leakage loop 수렴. 새 열점 block과 ceiling 확인 | 1차 ΔT_peak, K/% |
| **Night 2 (12/11)** | 민감도 run: 8R/4W(공격적 설정), 12R/6W + rename stage +1 (정직한 timing) | Pareto 2–3점 |
| **Night 3 (12/13)** | **12R/6W + cb2l2d 조합** (~5 run). 남는 slot에 width 4 + bypass 조합 | 조합의 additivity |
| Night 4 (12/14, 선택) | 열점이 exu/mmu/lsu로 옮겨갔다면 selective DVFS k=4, 한 단계 (wall-time 기준) | ceiling 돌파 여부 |
| 12/15–17 | HotSpot만 다시 돌려 r_convec 0.14 vs 0.10 민감도 확인 (gem5 run 불필요). 보고서 작성 | 최종 표 |

보고 지표는 ΔT_peak(K), ΔROI cycles(DVFS를 쓰면 wall-time), K/%, chip power/EDP, 새 열점 block 이름입니다. 성공 기준은 width 4와 비슷한 K를 ≤2% cycles로 내는 것, 즉 K/%를 2배 이상으로 올리는 것입니다. 이 기준은 가설이며 측정으로 확인해야 합니다.

## Conclusion

이번 결과들이 공통으로 말하는 것은 ren 쪽 K 여유가 이미 width 4 근처에서 거의 소진됐다는 점입니다. 남은 개선 여지는 두 가지입니다. 하나는 같은 K를 더 싸게 얻는 것(에너지/op 감소)이고, 다른 하나는 열점이 옮겨간 뒤 block 전체를 한꺼번에 낮추는 것(voltage)입니다. power-aware rename은 첫째를 가장 싸게 해결하고, power model 간 불일치까지 풀어 주므로 이번 주의 최선입니다.

**검토 메모 (기존 결과와 대조):** 1위 후보의 예상치 −3 ~ −5 K는 낙관적일 가능성이 큽니다.
- **근거 1:** `width_power`에서 확인한 바로는 McPAT ren 동적 전력의 68%가 비교기(DCL)이고, RAT 배열은 약 32%입니다.
- **근거 2:** intra-group bypass에도 비교기는 여전히 필요합니다. 그래서 물리적으로 줄어드는 것은 RAT 배열 접근뿐입니다. 이 경우 ren 동적 전력 감소는 약 32% × 42% ≈ 13%이고, 상한표에 대입하면 약 −0.8 K입니다.
- **근거 3:** McPAT은 DCL 에너지를 RAT read마다 매깁니다. 이 회계를 그대로 따르면 ren 동적 전력이 ~42% 줄어 약 −2.4 K입니다.
- **정리:** 기대 범위는 −0.8 ~ −2.4 K로, width 4(−4 ~ −5 K)보다 작습니다. 대신 cycle 비용이 ~0.5%라 K/%로는 여전히 좋을 수 있습니다.
- **다음 할 일:** gem5 전에 기존 stats와 bound 스크립트로 이 상한부터 확인하는 게 맞습니다. intra-group 비율은 rename 관련 stats로 근사할 수 있습니다.

불확실성도 분명히 해 둡니다. RAT 포트·access 감소를 온도(K)로 보고한 문헌은 찾지 못했습니다. 이 setup에서 ren block의 실제 wattage와 McPAT RAT 포트 모델링 경로도 아직 미확인입니다. 따라서 Night 1의 bypass 비율이 계획 전체의 go/no-go 신호입니다. 이 비율이 Moshovos의 42%보다 크게 낮으면(예: <20%) 2위 후보인 memory-phase adaptive width로 넘어가는 것이 맞습니다. 또 r_convec 0.14가 runaway 근처라 조합 이득이 증폭돼 보일 수 있으므로, 0.10 민감도를 함께 보고해야 수치가 공정합니다.

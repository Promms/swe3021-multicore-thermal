# 우리 실험에서 만날 수 있는 gem5 이슈

우리 빌드는 gem5 v25.1.0.1이다. 아래는 우리 구성(x86, O3, Classic 캐시, Ruby MESI_Two_Level / MESI_Three_Level, Garnet, Atomic 부팅 뒤 checkpoint 복원)에서 나타날 수 있는 upstream 이슈만 모은 것이다.

쓰는 법: 구현 중에 아래 "증상"을 보면, 먼저 "재현 확인"대로 이 이슈가 맞는지 확인한다. 맞으면 "해결 후보"를 적용한다. 수정 PR이 없는 이슈는 직접 고쳐서 upstream PR을 올릴 수 있다.

## 0. 우리가 찾았고 upstream에 보고가 없는 이슈

2026-11-22에 gem5 GitHub 이슈·PR을 검색했을 때 0.1~0.3과 같은 보고가 없었다. 셋 다 upstream develop 소스에도 같은 코드가 있다. develop의 `Sequencer::readCallback`도 합쳐진 요청을 모두 같은 데이터로 끝내고, L0 `Data_Stale` 전이도 그대로다.

### 0.1 합쳐진 load가 stale 데이터를 받음 (MESI_Three_Level random tester 실패)

- 해당 문제: P2 주 평가(3단계 캐시). 수정 전 프로토콜이 1단계 "프로토콜" 기준을 통과하지 못한다.
- 재현: `configs/example/ruby_random_test.py`, 16코어, `--num-clusters=1 --num-l2caches=16 --num-dirs=16 --network=garnet --topology=Mesh_XY --mesh-rows=4 --maxloads=100000`, flush 검사 끔(0.2 때문).
- 증상: `Check.cc:332: panic: Action/check failure: proc: 14 address: 0x3e8 ... byte: 114 [1000, value: 49 ...]`, tick 6003018. 세 번 돌려 세 번 같다.
- 좁힌 결과:

  | 실행 | 결과 |
  | --- | --- |
  | Garnet, VC 4개, XY 라우팅 | 실패 |
  | Garnet, VC 4개, table 라우팅 | 실패(같은 주소, 같은 tick) |
  | Garnet, VC 1개 | 통과 |
  | Garnet, 20,000 load | 통과 |
  | SimpleNetwork, 16코어 | 통과 |
  | SimpleNetwork, 4코어 | 통과 |
  | MESI_Two_Level, Garnet, VC 4개, 같은 조건 | 통과 |

- 원인(ProtocolTrace로 확인): Sequencer의 요청 합치기와 stale 데이터가 겹친다. 줄 0x3c0에서 일어난 순서:

  | tick | 일 |
  | --- | --- |
  | 6001681 | 코어 14가 IFETCH를 낸다. L1은 `IS`로 데이터를 기다린다 |
  | 6002882 | LLC 뱅크 15가 코어 14에 데이터를 보내고, 곧바로 코어 1의 GETX 때문에 무효화를 보낸다 |
  | 6002891 | 1 flit짜리 무효화가 5 flit짜리 데이터보다 먼저 도착한다. 코어 14 L1은 `IS_I`가 되고 ack을 보낸다 |
  | 6002917 | 코어 1의 store(0x3eb, 검사 대상 바이트)가 끝난다 |
  | 6002931 | tester가 코어 14에서 검사 load(0x3e8)를 낸다. 같은 줄에 요청이 남아 있으므로 Sequencer가 캐시에 보내지 않고 6001681 요청 뒤에 붙인다(`insertRequest`가 `Aliased`를 돌려준다) |
  | 6003011 | 데이터가 도착한다. L1은 `IS_I → I`에서 L0에 `Data_Stale`를 보내고, L0은 `hx_load_hit`/`hx_ifetch_hit`를 부른다 |
  | 6003016 | `Sequencer::readCallback`이 목록의 요청을 모두 같은 데이터로 끝낸다. 6001681 요청에는 옛 값이 맞지만, store가 끝난 뒤 낸 6002931 요청에도 옛 값이 간다 |

- VC 수와의 관계: VC 수는 원인이 아니라 타이밍만 바꾼다(추정). 이번 실행에서는 무효화가 데이터보다 130 cycle 먼저 도착해서, 그 사이에 store 완료와 새 load가 들어갈 틈이 생겼다.
- MESI_Two_Level: 같은 형태가 있다. `MESI_Two_Level-L1cache.sm`의 `IS_I`에서 `I`로 가는 전이(`Data_all_Acks`, `DataS_fromL1`)도 `hx_load_hit`로 합쳐진 요청을 모두 끝낸다. 10만 load에서는 통과하지만, 40만 load에서는 실패한다(`proc: 7 address: 0x404`).
- 실제 CPU 영향(미확인): O3는 무효화를 받으면(`forward_eviction_to_cpu`) 이미 실행한 load를 squash한다. 그래서 대부분 가려질 수 있다. L0의 `Inst_IS, Data_Stale` 전이에는 `forward_eviction_to_cpu`가 없다.
- 수정: `problem2/gem5/patches/ruby-stale-coalesced-load.patch`. 기준 커밋은 c8222cc(v25.1.0.1)이고, WSL gem5 브랜치는 `p2-stale-coalesced-load`(커밋 안 함)다.
  - Sequencer에 `staleReadCallback`을 추가한다. 데이터를 실제로 요청한 첫 요청만 끝내고, 남은 요청은 다시 캐시로 보낸다. 쓰기 요청을 다시 보내는 `processReadCallback`의 기존 방식과 같다.
  - MESI_Three_Level L0의 `IS`/`Inst_IS` + `Data_Stale` 전이와, MESI_Two_Level L1의 `IS_I` → `I` 전이 두 개가 이 callback을 쓴다. `IS_I, Data_Exclusive → E`는 데이터가 유효하므로 그대로 둔다.
- 수정 확인(16코어, 4×4 Garnet, VC 4개, flush 검사 끔):

  | 실행 | 수정 전 | 수정 후 |
  | --- | --- | --- |
  | MESI_Three_Level 10만 load | 실패 | 통과 |
  | MESI_Three_Level 40만 load | 실패 | 통과 |
  | MESI_Two_Level 10만 load | 통과 | 통과 |
  | MESI_Two_Level 40만 load | 실패 | 통과 |
  | MESI_Three_Level SimpleNetwork 10만 load | 통과 | 통과 |
  | 2단계 mesh SE L1 검사(코어 0 L1D hit) | 84,287 / 1,430 miss | 같음 |

- 수정 후 trace 확인(`--debug-flags=ProtocolTrace,RubySequencer,RubyTest`, 분석은 `problem2/gem5/stale_check.py`):
  - "버그 상황" 정의: miss를 낸 요청의 Begin 뒤, 그리고 합쳐진 요청을 tester가 만들기 전에, 다른 코어의 store가 같은 줄에서 끝났다.
  - 검출 확인: 수정 전 Two_Level 40만 load 실행의 마지막 구간(tick 20,790,000부터)에서 실제 실패한 `proc 7, 0x404`가 이 정의로 잡힌다.

  | 실행(수정 후) | stale 완료 | 다시 보낸 load | 그중 버그 상황 | 받은 줄이 stale 줄과 다름 | stale 데이터로 같이 끝난 요청 |
  | --- | --- | --- | --- | --- | --- |
  | MESI_Three_Level 10만 load | 889 | 23 | 18 | 23 | 0 |
  | MESI_Two_Level 40만 load | 29,246 | 111 | 32 | 56 | 0 |

  - 다시 보낸 load는 모두 끝났고, random tester는 각 값을 검사해 통과했다. 그래서 버그 상황의 요청이 store 뒤의 값을 받았다고 본다.
  - Two_Level 버그 상황 32건 중 3건은 받은 줄이 stale 줄과 같았다. store가 같은 값을 쓴 경우로 보이며 확인하지 않았다.
  - 다시 보낸 요청에는 store도 있다(3L 75건, 2L 416건). store는 수정 전에도 `readCallback`이 다시 보냈다.
- Two_Level 40만 load 실패 순서(수정 전 trace): 3L과 같다.
  - tick 20818521: 코어 7이 IFETCH 0x42c를 낸다.
  - tick 20818568: Inv가 도착해 코어 7 L1이 `IS_I`가 된다.
  - tick 20818590: 코어 4의 store 0x407이 끝난다.
  - tick 20818661: tester가 코어 7에서 check load 0x404를 만든다. 이 load는 앞 요청 뒤에 붙는다.
  - tick 20818782: `IS_I → I`에서 두 요청이 같은 stale 줄로 끝나고, check가 byte 3(0x407)에서 실패한다.
- gem5 회귀 테스트(`tests/gem5/memory/test.py`의 Ruby 항목 6개):
  - upstream은 이 테스트를 NULL 빌드로 돌린다. 여기서는 같은 설정 스크립트와 인자를 X86_P2 바이너리로 두 프로토콜에서 돌렸다.
  - 모든 경우에서 수정 전과 수정 후의 결과가 같고, 종료 tick까지 같다.

  | 항목 | MESI_Two_Level | MESI_Three_Level |
  | --- | --- | --- |
  | ruby_random_test (5,000 load) | 통과 | 통과(flush 검사 끔) |
  | ruby_direct_test | 통과 | 통과 |
  | ruby_mem_test garnet | 통과 | 통과 |
  | ruby_mem_test simple, functional | 통과 | 실패 `read of 40b140 ... returns 0, expected a9` |
  | ruby_mem_test simple-extra, functional | 실패 `Read access failed at 0x109740` | 통과 |
  | ruby_mem_test simple-extra 4코어, functional | 실패 `Read access failed at 0x1091c1` | 실패 `read of 106203 ... returns 0` |

  - functional 항목의 실패는 수정 전 바이너리에서도 같은 tick에 같은 메시지로 난다. 이번 수정과 관계없는 기존 문제이며, 원인은 보지 않았다.
- develop 이식: develop은 Sequencer callback에 `cBusy` 인자가 생겨 patch가 그대로 붙지 않는다. 손으로 옮겨 WSL worktree `gem5-develop`의 브랜치 `upstream-stale-coalesced-load`에 커밋했다(push 안 함). SLICC 부분은 그대로 붙었다.
- develop의 NULL 빌드로 확인:
  - upstream testlib의 `gem5/memory` long 묶음을 NULL(MI_example) 빌드로 돌렸고 16개 모두 통과했다.
  - MESI 두 프로토콜을 넣은 NULL 빌드(`NULL_P2`)로 위 Ruby 항목 6개와 100,000 load random test를 돌렸다. MESI_Three_Level은 flush 검사를 껐다.
  - random(5,000·100,000 load)과 direct는 두 프로토콜 모두 통과했다.
  - functional 항목은 X86_P2에서와 같은 4개가 같은 주소, 같은 cycle, 같은 메시지로 실패했다. 이 실패는 0.3에 정리했다.
- upstream PR 전에 남은 일: PR을 올릴지 결정한다.

### 0.2 MESI_Three_Level flush 경로의 버그 (일부 수정, deadlock 남음)

- 해당 문제: random tester의 flush 검사(`check_flush`, MESI_Three_Level에서 자동으로 켜짐). 우리 워크로드에서 CLFLUSH가 나오는지는 확인하지 않았다. 지금 3단계 random tester는 flush 검사를 끄고 돌린다.
- 출처: CLFLUSH 지원 PR [gem5/gem5#2675](https://github.com/gem5/gem5/pull/2675)(2025-10 merge). develop에도 같은 코드가 있다.
- 하나를 고치면 그 뒤의 문제가 드러났다. 찾은 순서대로 적는다.

  | # | 위치 | 원인 | 증상 | 수정 |
  | --- | --- | --- | --- | --- |
  | 1 | L0 `I_F, Flush_Ack` | 없는 줄을 flush하는 상태라 `cache_entry`가 비었는데 `cache_entry.DataBlk`를 넘긴다 | `SubBlock::internalMergeFrom` segfault | TBE 블록을 넘기는 action을 따로 둔다. Sequencer는 flush 데이터를 쓰지 않는다 |
  | 2 | L0 flush 완료 + Sequencer | flush 완료가 `writeCallback`이라 뒤에 합쳐진 store까지 끝낸다. store는 곧 없어질 블록(또는 TBE)에 쓰이고 사라진다 | check 실패 `proc 15, 0x410`(tick 669689, 1번 수정 후) | `writeUniqueCallback`으로 바꿔 flush만 끝내고 뒤 요청은 다시 보낸다 |
  | 3 | L1 transient 상태 + `External_Flush_Data` | L2(LLC)에서 온 요청인데 L0 요청 큐를 멈춘다(`z0_stallAndWaitL0Queue`) | `MessageBuffer::stallMessage: isReady` assert(tick 687907) | 이 이벤트만 L2 요청 큐를 멈추게 한다(`z2`). `D_F, External_Flush_Data_Ack → I`에 빠진 `kd_wakeUpDependents`도 넣는다 |
  | 4 | RubyTester `Check::initiateFlush` | `FlushReq`에는 응답이 없는데(`NeedsResponse` 없음) 진행 기록을 남겨 지워지지 않는다 | 5만 cycle 뒤 거짓 deadlock 보고 | flush는 진행 기록을 남기지 않는다 |
  | 5 | 미확인 | LLC 뱅크 15가 줄 0x5fc0의 GETS(코어 15), GETX(코어 6)를 받지 못한다. 그 줄을 victim으로 기다리는 코어 6의 store(0x4de8)가 끝나지 않는다 | 진짜 deadlock 보고(tick 733051) | 없음. 요청이 L1에서 안 나갔는지 네트워크에서 멈췄는지 보지 않았다 |

- 수정 상태: 1~4는 WSL의 두 gem5 트리(`p2-stale-coalesced-load`, `gem5-develop`)에 들어 있다. 1번만 커밋했고 2~4는 커밋하지 않았다. `problem2/gem5/patches/ruby-three-level-flush.patch`가 1~4를 담는다.
- 확인: 1~4를 넣은 바이너리에서 flush 검사를 끈 MESI_Three_Level 40만 load와 MESI_Two_Level 40만 load가 통과한다. flush 검사를 켜면 5번에서 멈춘다.

### 0.3 MESI 프로토콜의 functional 읽기가 실패하거나 0을 읽음 (수정함)

- 해당 문제: `ruby_mem_test --functional N`(`tests/gem5/memory/test.py`의 simple 계열 항목). upstream testlib은 이 항목을 NULL(MI_example)로만 돌려서 MESI에서는 드러나지 않는다.
- 수정 전 실패 (같은 설정에서는 매번 같은 tick에 난다):

  | 항목 | MESI_Two_Level | MESI_Three_Level |
  | --- | --- | --- |
  | mem-simple | 통과 | `read of 40b140 ... returns 0, expected a9` |
  | mem-simple-extra | `Read access failed at 0x109740` | 통과 |
  | mem-simple-extra (4코어) | `Read access failed at 0x1091c1` | `read of 106203 ... returns 0, expected 3d` |

- 수정하지 않은 develop(71544177) NULL 빌드에서도 같은 주소, 같은 cycle로 실패한다. `--functional 0`이면 모두 통과한다. timing 접근이 아니라 functional 읽기 경로의 문제다.
- 원인은 세 가지이고, trace(`MemTest`, `RubySystem`, `ProtocolTrace`, `RubyQueue`)로 실패 순간의 상태와 답한 버퍼를 확인했다.

  | 번호 | 증상 | 원인 | 수정 |
  | --- | --- | --- | --- |
  | 1 | MESI_Two_Level `Read access failed` | directory가 `IM`(메모리 읽기 대기)이나 `MI`(write-back을 메모리로 보냄)일 때 L1·L2도 모두 Busy다. `simpleFunctionalRead`는 Busy만 있으면 버퍼와 네트워크만 찾고 메모리는 보지 않아 실패를 돌려준다 | `MESI_Two_Level-dir.sm`의 `IM`, `MI`를 `Maybe_Stale`로 바꾼다. 버퍼와 네트워크에 더 새 사본이 없으면 directory를 거쳐 메모리에서 읽는다. MemCtrl은 write를 받는 즉시 메모리에 반영하므로(`addToWriteQueue`→`accessAndRespond`) 이때 메모리가 최신이다 |
  | 2 | MESI_Three_Level `returns 0` (L2 입력 버퍼가 답함) | Ruby L1이 clean 블록을 내보낼 때 PUTX에 데이터를 넣지 않는다. 메시지의 `functionalRead`는 PUTX이면 데이터를 읽으므로 빈 블록(0)을 돌려준다 | `MESI_Three_Level-L1cache.sm`의 `g_issuePUTX`가 항상 `DataBlk`를 채운다. MESI_Two_Level L1과 같은 방식이다 |
  | 3 | MESI_Three_Level `returns 0` (`bufferToL1`이 답함, 50%에서만 보임) | L0의 `g_issuePUTX`도 2와 같다 | `MESI_Three_Level-L0cache.sm`의 `g_issuePUTX`도 항상 `DataBlk`를 채운다 |

- 2와 3은 timing에 영향이 없다. `MessageSize`는 그대로이고, 받는 쪽(L2의 `mr_writeDataToCacheFromRequest`, L1의 `u_writeDataFromL0Request`)은 `Dirty`일 때만 데이터를 쓴다.
- 확인 (develop NULL_P2):
  - 실패하던 4개를 포함한 simple 계열 6개가 `--functional 10`과 `--functional 50`, 200M tick에서 모두 통과한다. 수정 전에는 10%에서 4개, 1·2만 넣은 상태의 50%에서 3단계 3개가 실패했다.
  - Ruby 회귀 항목 14개(random 5,000·100,000 load, direct, mem 4종, 두 프로토콜)가 모두 통과한다. random과 direct의 종료 tick이 수정 전과 같다.
- 확인 (X86_P2, v25.1): 같은 수정을 넣은 바이너리에서 simple 계열 6개가 `--functional 50`, 200M tick으로 모두 통과한다.
- 수정 상태: WSL의 두 gem5 트리(`p2-stale-coalesced-load`, `gem5-develop`)에 두 커밋(directory, PUTX)으로 들어 있다. push는 하지 않았다. `problem2/gem5/patches/ruby-mesi-functional-read.patch`가 같은 내용이다.
- upstream 검색 결과 (2026-11-22, GitHub 이슈·PR 키워드 검색):
  - 같은 영역을 고친 기존 작업이 있다. [#1044](https://github.com/gem5/gem5/issues/1044)(MESI_Three_Level functional read 실패 보고), [#1045](https://github.com/gem5/gem5/pull/1045)(메시지 종류 추가), [#1489](https://github.com/gem5/gem5/pull/1489)(`Maybe_Stale` 지원과 L1 권한 수정)이다. 모두 merge되어 develop에 들어 있다.
  - 우리 세 원인은 이들이 다루지 않은 경우다. #1489는 directory에 `functionalReadPriority`만 더했고 `IM`·`MI`는 Busy로 남겼다. #1045는 PUTX가 데이터를 담는다고 보았는데 clean PUTX는 담지 않는다. 그리고 이 셋이 들어 있는 develop에서도 실패가 그대로 난다.
  - GitHub 밖(메일링 리스트, 예전 Gerrit·Jira)은 찾지 않았다.
- 우리 실험과의 관계: SE 모드의 syscall이 functional 접근으로 사용자 메모리를 읽고 쓴다. 수정 전 바이너리로 돌린 우리 워크로드에서 이 문제가 실제로 났는지는 확인하지 않았다.

### 0.4 x86 `hlt`가 걸려 있는 인터럽트를 보지 않고 코어를 재움 (수정함, upstream 검색 안 함)

- 해당 문제: FS 모드에서 x86 코어가 idle에 드는 모든 실행. 스레드가 자주 잠들고 깨는 워크로드(barrier, 락)에서 크게 드러난다.
- 증상: 코어 하나가 깨우는 IPI를 받고도 다음 타이머(1 ms)까지 잔다. 그 스레드를 기다리는 나머지 코어도 멈춰 16개 코어가 모두 잠든 구간이 생긴다. streamcluster에서 WaFFLe way 끄기를 켠 실행은 이런 구간이 전체의 38%였고 `base`보다 2배 느렸다.
- 원인: `MicroHalt::execute`(`src/arch/x86/insts/microspecop.hh`)가 조건 없이 `suspend()`를 부른다. 인터럽트가 꺼진 동안 도착한 IPI는 `sti; hlt`의 `hlt`가 commit된 뒤에야 처리될 수 있는데(O3 commit은 명령어 목록이 빌 때까지 인터럽트를 미룬다), 그 전에 코어가 잠든다. 잠든 코어는 새 인터럽트 요청이 올 때만 깨므로(`interrupts.cc`의 `cpu->wakeup(0)`) 이미 걸려 있는 IPI로는 깨지 않는다. 실제 CPU는 걸려 있고 막히지 않은 인터럽트가 있으면 `hlt`에서 바로 깬다.
- gem5 안의 다른 구현: KVM CPU는 걸린 인터럽트를 확인한다(`kvm/x86_cpu.cc`의 `checkInterruptsRaw`). Arm WFI는 깨울 조건이 이미 있으면 `quiesceTick(next_cycle + 1)`로 다음 cycle에 깬다(`arch/arm/isa/insts/misc.isa`).
- 수정: `problem2/gem5/patches/x86-hlt-pending-interrupt.patch`(13줄). `BaseCPU::checkInterrupts`가 참이면 Arm WFI처럼 다음 cycle에 깨고, 아니면 전과 같이 잠든다.
- 확인 (2026-12-04, X86_P2, streamcluster 16스레드):
  - way 끄기만 켠 짧은 실행(측정 3,500만 cycle, `Quiesce`·`LocalApic` 추적): 인터럽트가 걸린 채 `hlt`에 들어간 24번이 모두 1 cycle 뒤에 깼다. 16개 코어가 모두 잠든 100k cycle 기록이 처음 300개 중 0개다(수정 전 64개). 걸린 인터럽트 없이 잠든 경우는 전처럼 IPI로 깬다.
  - WaFFLe 전체(`--ways --fg-dvfs`) 실행의 처음 300개 기록: 모두 잠든 기록 0개(수정 전 47개).
  - `base`·`waffle`을 끝까지 돌린 비교는 진행 중이다.
- develop: 2026-11-22 기준 develop에도 같은 코드가 있다. upstream 이슈·PR은 아직 검색하지 않았다.
- 우리 실험과의 관계: 수정 전 바이너리로 돈 실행은 `base`를 포함해 모두 이 동작을 가진다. 얼마나 영향을 받았는지는 실행마다 다르고, 고친 바이너리로 다시 돌려 cycle 수가 같으면 그 실행은 이 경우를 만나지 않은 것이다.

## 1. 수정 PR이 없는 이슈

### 1.1 MESI_Three_Level checkpoint 복원 후 MessageBuffer panic — [gem5/gem5#1597](https://github.com/gem5/gem5/issues/1597)

- 해당 문제: P2 주 평가(3단계 캐시).
- 조건: x86, stdlib `MESIThreeLevelCacheHierarchy`, O3 8코어, FS. ROI에서 만든 checkpoint를 복원한 뒤 실행한다. 우리 구성과 거의 같다.
- 증상: MessageBuffer에서 FIFO 순서 위반으로 panic.
- 상태: 2024-09에 열렸고, 댓글과 수정 시도가 없다. gem5-users에 같은 보고가 두 번 있다(2021 Jiayi Huang, 2024-08 Dinesh Joshi). 2021 글이 원인을 gdb로 짚었고 "ordered를 끄는 것"을 우회로 썼다. 수정은 들어가지 않았다(2026-11-25 검색 기준).
- 재현 (2026-11-25): bodytrack simlarge, 16코어 O3, 워밍업 5천만 cycle 뒤 T11 도중(실행 10,588초, tick 3063886834878) `l1_controllers05.bufferFromL1`에서 `delta: 333 arrival_time: cur+333 last arrival_time: cur+666`. 이슈와 같은 버퍼, 같은 1 cycle delta다. fluidanimate 같은 길이 실행에서는 나지 않았다.
- 원인 (backtrace로 확인): `L0Cache_Controller::wakeup` → `MessageBuffer::delayHead` → `enqueue`. 같은 cycle에 (1) Ruby L1이 L0의 `bufferFromL1`(ordered)에 2 cycle 뒤 도착하는 메시지를 넣고, (2) L0가 이 버퍼의 맨 앞 메시지를 처리하지 못해 `delayHead`로 1 cycle 뒤로 다시 넣는다. L0가 처리하지 못하는 이유는 그 주소가 다른 큐에 막혀 있어서다(`peek(..., block_on="addr")`, x86 lock RMW 동안 Sequencer가 `blockOnQueue`로 주소를 mandatory 큐에 묶는다, 코드로 확인). (2)의 도착 시각이 (1)보다 1 cycle 이르므로 strict FIFO 검사가 panic한다. `delayHead`는 `enqueue`에 `bypassStrictFIFO`를 넘기지 않는다.
- 의미: (2)로 다시 넣은 메시지는 원래 맨 앞이었으니 1 cycle 이르게 도착해도 순서는 맞다. 검사가 잘못 걸린 것이다. 오히려 도착 시각이 같은 경우는 검사를 통과하는데, 다시 넣은 메시지가 새 counter를 받아 같은 시각의 뒤 메시지보다 뒤로 간다(같은 주소면 순서가 바뀐다, 코드로 본 추정이고 실제로 일어나는지는 확인 안 함).
- 우회: L0의 `bufferFromL1`을 `ordered=False`로 둔다. ordered는 이 검사와 randomization 경로에만 쓰이고, 우리는 Ruby randomization을 켜지 않는다. 그래서 panic이 나지 않는 실행의 동작은 바뀌지 않는다(코드로 본 판단, 실행으로 비교는 안 함).
- 수정 (2026-11-25, 팀 결정으로 우회 대신 이것을 씀): `delayHead`를 `MessageBuffer.cc`로 옮겨, 메시지의 원래 counter를 유지하고 strict FIFO 검사를 건너뛰며 `m_last_arrival_time`과 bypass 표시를 되돌리지 않게 했다. 같은 시각 동점에서도 원래 순서가 유지된다. `problem2/gem5/patches/ruby-delayhead-fifo.patch`, gem5 트리 `p2-gdvfs` 작업 트리(커밋 안 함). 빌드 285초(-j4). 확인: random tester 회귀, bodytrack 바닐라 재실행(같은 tick을 지나는지), fluidanimate 바닐라 재실행(수정 전 실행과 기록이 같은지). PR 후보.

### 1.2 Ruby checkpoint 복원 crash — [gem5/gem5#3185](https://github.com/gem5/gem5/issues/3185)

- 해당 문제: P2 (2단계, 3단계 모두).
- 조건: Ruby 캐시로 checkpoint를 저장하고 복원한다. 같은 checkpoint를 Classic 캐시로 복원하면 정상이다. 이슈는 KVM 부팅을 썼다.
- 증상: `Assertion 'when >= getCurTick()' failed` 또는 SEGV.
- 상태: 댓글에서 event queue가 여러 개일 때 `RubySystem::startup()`의 warmup이 tick을 0으로 돌리는 것을 원인으로 의심한다. 시험 패치가 있지만 다른 SEGV가 났다고 한다.
- 재현 확인: 우리는 Atomic 부팅이라 event queue가 하나일 수 있다. 같은 증상이 나는지, event queue 수가 몇 개인지 본다.
- 해결 후보: 이슈 댓글의 패치를 시험한다. 안 되면 원인 분석.

### 1.3 MESI_Two_Level 디렉토리 DMA 경쟁 panic — [gem5/gem5#3760](https://github.com/gem5/gem5/issues/3760)

- 해당 문제: P2 2단계 검증 구성. 우리가 수정할 `MESI_Two_Level-L2cache.sm`과 같은 프로토콜이다.
- 조건: DMA가 M 상태 줄을 읽거나 쓰는 순간, LLC가 그 줄을 clean replacement하고 있다.
- 증상: 디렉토리 `M_DRD` 또는 `M_DWR` 상태에서 `CleanReplacement`로 "Invalid transition" panic.
- 상태: 작성자가 원인을 분석했다. 수정 PR은 없다.
- 주의: 뱅크를 끌 때 교체를 몰아서 일으키므로, 이 경쟁이 baseline보다 자주 날 수 있다.
- 재현 확인: `configs/example/ruby_mem_test.py --num-dmas`로 이슈 방법대로 재현한다. 우리 실험에서 나면 panic 메시지의 상태와 이벤트 이름이 같은지 본다.
- 해결 후보: 디렉토리에 `M_DRD`/`M_DWR` + `CleanReplacement` 전이를 추가한다. 이슈 본문의 분석을 따른다.

### 1.4 O3 TimeBuffer assert — [gem5/gem5#3096](https://github.com/gem5/gem5/issues/3096)

- 해당 문제: P1, P2 (O3 전체).
- 조건: 캐시 miss가 한꺼번에 풀려서 LSQ wakeup이 같은 tick에 몰린다. writeback 폭을 줄인 구성에서 잘 난다.
- 증상: `IEW::instToCommit`에서 `Assertion 'idx >= -past && idx <= future' failed`. v26에서는 fast 빌드에서도 panic으로 바뀌었다([#3574](https://github.com/gem5/gem5/pull/3574)). v25.1 fast 빌드에서는 검사 없이 넘어갈 수 있다.
- 재현 확인: opt 빌드에서 같은 assert가 나는지 본다.
- 해결 후보: 댓글의 제안대로 `forwardComSize`(iewQueue 깊이)를 늘린다. 근본 수정은 없다.

### 1.5 O3 단계 사이 1 cycle 빈 사이클 — [gem5/gem5#3190](https://github.com/gem5/gem5/issues/3190)

- 해당 문제: P1, P2 (O3 전체).
- 증상: 없음. 막혔던 단계가 풀릴 때마다 1 cycle을 버려서 IPC가 조금 낮게 나온다.
- 영향: 모든 구성에 똑같이 걸려서 상대 비교에는 영향이 작다. IPC 절대값을 Haswell 실측과 비교할 때만 고려한다.
- 재현 확인: 이슈 방법대로 `Decode,Fetch` 디버그 trace에서 "Done unblocking" 다음 cycle에 "Nothing to do"가 나오는지 본다.
- 해결 후보: 없음. 고치면 모든 결과가 바뀌므로 실험 중간에는 고치지 않는다.

## 2. v26에서 고쳐졌고 우리 빌드에 없는 이슈

만나면 해당 PR을 우리 빌드에 가져다 붙인다.

### 2.1 Ruby drain이 진행 중 write-back을 보지 않음 — [gem5/gem5#3358](https://github.com/gem5/gem5/pull/3358)

- 해당 문제: P2 checkpoint 저장.
- 증상: 눈에 보이는 오류가 없을 수 있다. checkpoint 순간 진행 중이던 write-back 데이터가 빠지면, 복원 뒤 프로그램 출력이 틀리거나 다른 곳에서 죽는다.
- 재현 확인: 같은 checkpoint에서 복원한 실행의 PARSEC 출력이 맞는지 본다. checkpoint 직전 Ruby 컨트롤러에 진행 중 트랜잭션이 있었는지 본다.
- 해결: #3358을 가져다 붙인다.

### 2.2 O3 긴 실행에서 명령어 객체 누수 — [gem5/gem5#3022](https://github.com/gem5/gem5/pull/3022), [#3280](https://github.com/gem5/gem5/pull/3280)

- 해당 문제: P1, P2 (O3 x86 긴 실행).
- 증상: `DynInst count on ... exceeded 1500` assert.
- 해결: 두 PR을 가져다 붙인다.

### 2.3 O3 squash assert — [gem5/gem5#3487](https://github.com/gem5/gem5/pull/3487)

- 해당 문제: P1, P2.
- 증상: `InstructionQueue::doSquash()`의 `getFault() != NoFault || isMemRef()` assert.
- 해결: PR을 가져다 붙인다.

### 2.4 stdlib Ruby 2단계 L1 index — [gem5/gem5#3618](https://github.com/gem5/gem5/issues/3618), [#3638](https://github.com/gem5/gem5/pull/3638)

- 해당 문제: P2 2단계 검증 구성.
- 증상: 없음. L1 hit률이 비정상적으로 낮다.
- 재현 확인(2026-11-22): 우리 4×4 Garnet 2단계 구성, 코어 0만 32 KB 배열을 100번 읽는 SE 실행에서 stdlib 값(64)은 L1D hit 38%, 6을 넣으면 98%다. 실행 시간도 2배 차이다.
- 해결: `problem2/gem5/mesi_two_level_mesh.py`가 `start_index_bit = 6`을 넣는다.

## 3. 확인했고 해당 없는 이슈

- x86 `call` 복귀 주소 오류([#2905](https://github.com/gem5/gem5/pull/2905)): decoupled frontend를 켰을 때만 생긴다. 우리는 끈다. P1 Haswell 결과의 `ret` 예측 실패율이 0.2~0.9%라서 해당 없음을 확인했다. P2에서 decoupled frontend를 켜면 다시 본다.
- private 캐시 클럭([#3376](https://github.com/gem5/gem5/pull/3376)): CPU와 보드 클럭이 같아서 해당 없다.
- 복원 후 `quiesceCycles` 오류([#3754](https://github.com/gem5/gem5/issues/3754)): CPU 전환(`takeOverFrom`) 방식에는 해당 없다. P2에서 O3로 바로 복원하면 이 통계는 쓰지 않는다.

# GDVFS 에뮬레이션 (c6_gating emu_gdvfs.py + layout, gem5 없음)

r_convec 0.15(repo 설정), stock 회계, 팀 GDVFS 규칙(74.5 °C 넘은 core는 다음 기록을 2.25 GHz / 0.97 V로), 자기 일관 시작 상태(바깥 반복, 0.2 K 규칙). 낮은 동작점 % = core×기록 중 낮은 점 비율. 시간 늘어남: mean = 깨어 있는 core 평균, max = 가장 느린 core(barrier). team 행은 c6_gating emu의 gdvfs 값과 같다(swaptions 49.3% / 17.01%). A20g의 blackscholes·freqmine·swaptions는 시작 상태가 0.7–0.8 K씩 흔들리며 끝나지 않아 표에 없다.

| 앱 | layout | 수렴 | 낮은 동작점 % | 늘어남 mean % | 늘어남 max % | 정상 상태 peak °C | 칩 W |
| --- | --- | --- | --- | --- | --- | --- | --- |
| blackscholes | team | yes | 29.5 | 10.35 | 32.67 | 74.42 | 96.6 |
| blackscholes | A10g | yes | 20.2 | 7.09 | 32.18 | 74.46 | 101.1 |
| bodytrack | team | yes | 18.8 | 5.77 | 18.60 | 72.65 | 88.2 |
| bodytrack | A10g | yes | 10.7 | 3.28 | 18.14 | 72.69 | 92.3 |
| bodytrack | A20g | yes | 0.1 | 0.04 | 0.58 | 72.59 | 98.0 |
| fluidanimate | team | yes | 0.0 | 0.00 | 0.00 | 73.27 | 84.9 |
| fluidanimate | A10g | yes | 0.0 | 0.00 | 0.00 | 72.70 | 84.4 |
| fluidanimate | A20g | yes | 0.0 | 0.00 | 0.00 | 69.61 | 84.2 |
| freqmine | team | yes | 48.8 | 16.09 | 32.90 | 74.50 | 99.2 |
| freqmine | A10g | yes | 39.5 | 13.02 | 32.90 | 74.58 | 104.1 |
| streamcluster | team | yes | 42.8 | 3.92 | 6.18 | 74.60 | 101.1 |
| streamcluster | A10g | yes | 32.1 | 2.94 | 5.41 | 74.54 | 105.6 |
| streamcluster | A20g | yes | 16.9 | 1.55 | 4.74 | 74.46 | 112.9 |
| swaptions | team | yes | 49.3 | 17.01 | 32.80 | 74.58 | 97.2 |
| swaptions | A10g | yes | 40.1 | 13.82 | 32.76 | 74.67 | 102.2 |

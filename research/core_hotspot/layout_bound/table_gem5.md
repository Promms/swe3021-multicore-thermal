# gem5: GDVFS(74.5 °C)가 A10g floorplan에서 덜 걸리는가

cycles = ROI ticks / 333 (phases.json, warmup_end -> marker_end; same markers, same work). Low % = core x record share at
the low V/F point (gdvfs.json levels). Temperatures: online per-record core temperature (hottest part of each core,
gdvfs.json core_temp_c): time mean and max of the chip maximum. Recovery = (team cycles - A10g cycles) / (team cycles -
HF base cycles). Prediction = emu_layout.py (same start state as the run).

| 앱 | cycles vs HF base %: team / A10g | A10g vs team cycles % | 회수 % | 낮은 동작점 %: team / A10g (예측) | peak 시간 평균 °C: team / A10g | peak 최고 °C: team / A10g |
| --- | --- | --- | --- | --- | --- | --- |
| swaptions | +7.29 / +5.82 | -1.37 | +20 | 62.8 / 50.5 (49.3 / 40.1) | 74.70 / 74.69 | 74.92 / 74.92 |
| blackscholes | +9.42 / +7.75 | -1.53 | +18 | 29.5 / 20.2 (29.5 / 20.2) | 74.58 / 74.58 | 74.69 / 74.76 |
| freqmine | 진행 중 / 없음 | | | | | |
| bodytrack | 진행 중 / 없음 | | | | | |

# bound_hotspot: upper bounds of two core-hotspot ideas (post-processing only)

Method and limits: README.md. HF team runs (8 apps x base/waffle, 3-level, 22 nm), r_convec 0.14. sp = own steady-state peak, tp = transient peak (hottest block over all records, transient from that steady state), sa = steady area mean, ta = transient area mean (mean over records). d = variant - same policy without the change (K); dB = variant - base policy without the change (WaFFLe + variant vs base). Negative = cooler. Mean / best = mean and most negative over the 8 apps.

## Reference (no change)

| app | policy | sp C | sp block | sa C | tp C | tp block | ren - exu K (peak tile) | ren - hottest other core block K | core power W/core (mean) | max - min W | CV % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blackscholes | base | 78.72 | core9_ren | 72.11 | 78.73 | core9_ren | 2.52 | 1.21 | 6.32 | 4.46 | 16.9 |
| blackscholes | waffle | 77.64 | core9_ren | 71.02 | 77.67 | core9_ren | 2.46 | 1.18 | 6.20 | 4.39 | 17.0 |
| bodytrack | base | 75.21 | core9_ren | 68.89 | 78.33 | core11_ren | 2.57 | 1.12 | 5.48 | 3.83 | 16.8 |
| bodytrack | waffle | 74.04 | core9_ren | 67.73 | 77.27 | core11_ren | 2.54 | 1.06 | 5.35 | 3.71 | 16.6 |
| canneal | base | 61.11 | router9 | 59.13 | 61.25 | router9 | nan | nan | 2.75 | 0.14 | 1.1 |
| canneal | waffle | 59.24 | router9 | 57.33 | 59.53 | router9 | nan | nan | 2.27 | 0.19 | 1.8 |
| dedup | base | 68.39 | core3_ren | 64.11 | 72.49 | core7_ren | 2.62 | 2.62 | 4.18 | 3.09 | 20.8 |
| dedup | waffle | 68.11 | core5_ren | 63.51 | 72.30 | core15_ren | 1.87 | 1.27 | 4.02 | 2.95 | 20.4 |
| fluidanimate | base | 72.30 | core15_ren | 65.78 | 73.28 | core9_ren | 3.02 | 3.02 | 4.65 | 4.39 | 17.6 |
| fluidanimate | waffle | 71.04 | core9_ren | 64.91 | 72.37 | core9_ren | 1.65 | 1.65 | 4.41 | 4.25 | 17.7 |
| freqmine | base | 83.55 | core5_ren | 76.60 | 83.75 | core5_ren | 3.59 | 1.16 | 7.46 | 1.03 | 3.0 |
| freqmine | waffle | 82.51 | core5_ren | 75.62 | 82.71 | core5_ren | 3.58 | 1.14 | 7.21 | 1.05 | 3.3 |
| streamcluster | base | 80.18 | core9_ren | 74.32 | 80.77 | core9_ren | 2.25 | 0.98 | 6.77 | 0.37 | 1.6 |
| streamcluster | waffle | 75.87 | core9_ren | 70.46 | 76.81 | core9_ren | 2.02 | 0.88 | 5.96 | 0.29 | 1.5 |
| swaptions | base | 84.14 | core9_ren | 76.33 | 84.15 | core9_ren | 3.41 | 1.19 | 7.40 | 4.23 | 13.4 |
| swaptions | waffle | 83.16 | core9_ren | 75.38 | 83.19 | core9_ren | 3.40 | 1.18 | 7.27 | 4.15 | 13.4 |

Core power = 7 core blocks incl. private L2, dynamic + leakage, average over records at the steady state. ren - exu / ren - hottest other: steady state, on the tile with the hottest block (empty when it is not a core block).

## Candidate 1: thread-to-tile mapping

static = hottest thread (mean core dynamic) to the coolest tile (tile ranking under equal per-tile power); search = greedy + pairwise-swap local search on the linear steady model (best of 3 starts), then the full loop; win50 / win10 = search redone every 50 / 10 records (5M / 1M cycles) on that window's mean power, migration cost 0.

### Summary

| mapping | policy | d sp mean | d sp best | d tp mean | d tp best | d sa mean | d ta mean | dB sp mean | dB tp mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| static | base | -0.39 | -1.21 | -0.19 | -0.63 | -0.05 | -0.05 | -0.39 | -0.19 |
| static | waffle | -0.38 | -0.93 | -0.09 | -0.35 | -0.05 | -0.05 | -1.87 | -1.45 |
| search | base | -0.63 | -2.53 | -0.00 | -0.43 | -0.04 | -0.04 | -0.63 | -0.00 |
| search | waffle | -0.61 | -2.12 | -0.09 | -0.36 | -0.04 | -0.04 | -2.11 | -1.45 |
| win50 | base | -0.42 | -1.30 | -0.27 | -0.62 | -0.05 | -0.05 | -0.42 | -0.27 |
| win50 | waffle | -0.32 | -0.84 | -0.32 | -1.20 | -0.04 | -0.04 | -1.81 | -1.69 |
| win10 | base | -0.28 | -1.22 | -0.51 | -2.06 | -0.05 | -0.05 | -0.28 | -0.51 |
| win10 | waffle | -0.20 | -0.83 | -0.53 | -2.11 | -0.04 | -0.04 | -1.70 | -1.89 |

### Per app, base: d sp / d tp (K), steady peak block after

| app | sp block before | static | search | win50 | win10 |
| --- | --- | --- | --- | --- | --- |
| blackscholes | core9_ren | -0.10 / -0.09 (core9_ren) | -0.10 / -0.09 (core5_ren) | -0.11 / -0.09 (core5_ren) | -0.14 / -0.10 (core5_ren) |
| bodytrack | core9_ren | -0.16 / -0.02 (core11_ren) | -0.31 / -0.17 (core11_ren) | -0.23 / -0.30 (core0_ren) | -0.01 / -0.36 (core0_ren) |
| canneal | router9 | -0.01 / +0.00 (router9) | -0.03 / +0.00 (router9) | -0.03 / -0.01 (router9) | -0.04 / -0.01 (router9) |
| dedup | core3_ren | -0.56 / -0.63 (core12_ren) | -1.00 / +0.85 (core8_ren) | -0.34 / -0.62 (core12_ren) | +0.51 / -2.06 (core12_ren) |
| fluidanimate | core15_ren | -1.21 / +0.07 (core12_ren) | -2.53 / +0.20 (core5_ren) | -1.30 / -0.14 (core12_ren) | -1.22 / -0.32 (core12_ren) |
| freqmine | core5_ren | -0.47 / -0.22 (core9_ren) | -0.49 / -0.23 (core9_ren) | -0.47 / -0.40 (core9_ren) | -0.61 / -0.52 (core9_ren) |
| streamcluster | core9_ren | -0.38 / -0.44 (core5_ren) | -0.39 / -0.43 (core5_ren) | -0.40 / -0.45 (core5_ren) | -0.44 / -0.48 (core9_ren) |
| swaptions | core9_ren | -0.17 / -0.17 (core9_ren) | -0.18 / -0.17 (core9_ren) | -0.48 / -0.18 (core6_ren) | -0.27 / -0.19 (core5_ren) |

### Per app, waffle: d sp / d tp (K), steady peak block after

| app | sp block before | static | search | win50 | win10 |
| --- | --- | --- | --- | --- | --- |
| blackscholes | core9_ren | -0.12 / -0.11 (core5_ren) | -0.12 / -0.11 (core5_ren) | -0.12 / -0.11 (core5_ren) | -0.13 / -0.12 (core5_ren) |
| bodytrack | core9_ren | -0.09 / -0.08 (core11_ren) | -0.26 / -0.05 (core7_ren) | +0.06 / -0.34 (core0_ren) | +0.44 / -0.60 (core0_ren) |
| canneal | router9 | -0.00 / +0.00 (router9) | -0.03 / +0.00 (router9) | -0.04 / -0.01 (router9) | -0.04 / -0.01 (router9) |
| dedup | core5_ren | -0.93 / -0.06 (core12_ren) | -1.34 / -0.14 (core8_ren) | -0.26 / -1.20 (core12_ren) | +0.21 / -2.11 (core12_ren) |
| fluidanimate | core9_ren | -0.87 / +0.18 (core12_ren) | -2.12 / +0.24 (core12_ren) | -0.84 / +0.00 (core12_ren) | -0.83 / -0.28 (core12_ren) |
| freqmine | core5_ren | -0.50 / -0.15 (core9_ren) | -0.53 / -0.14 (core6_ren) | -0.55 / -0.36 (core9_ren) | -0.58 / -0.47 (core9_ren) |
| streamcluster | core9_ren | -0.36 / -0.35 (core9_ren) | -0.36 / -0.36 (core5_ren) | -0.37 / -0.39 (core9_ren) | -0.42 / -0.44 (core9_ren) |
| swaptions | core9_ren | -0.15 / -0.14 (core9_ren) | -0.15 / -0.15 (core5_ren) | -0.43 / -0.17 (core6_ren) | -0.27 / -0.18 (core5_ren) |

Perms (thread i -> tile perm[i]) in `perms/`.

## Candidate 2: less rename / exu dynamic power

renX / exuX = dynamic power of core<t>_ren / core<t>_exu x (1 - X%) in every record; all = every tile; thr = tiles whose hottest core block in the own base steady state is >= that peak - 2 K (thr05: - 0.5 K).Leakage unchanged except through temperature. spread_* = the same watts per tile and record removed from all 7 core blocks in proportion to their dynamic power (a core-wide V/f cut with the same dynamic saving). saved W = mean dynamic power removed per chip.

### Summary

| variant | policy | saved W (mean) | d sp mean | d sp best | d tp mean | d tp best | d sa mean | d ta mean | dB sp mean | dB tp mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ren10_all | base | 0.39 | -0.62 | -0.88 | -0.73 | -1.18 | -0.15 | -0.15 | -0.62 | -0.73 |
| ren10_all | waffle | 0.38 | -0.56 | -0.85 | -0.71 | -1.14 | -0.13 | -0.13 | -2.05 | -2.08 |
| ren25_all | base | 0.97 | -1.53 | -2.18 | -1.76 | -2.55 | -0.36 | -0.36 | -1.53 | -1.76 |
| ren25_all | waffle | 0.95 | -1.39 | -2.12 | -1.74 | -2.57 | -0.32 | -0.32 | -2.89 | -3.10 |
| ren50_all | base | 1.95 | -2.91 | -4.32 | -3.33 | -4.57 | -0.70 | -0.70 | -2.91 | -3.33 |
| ren50_all | waffle | 1.91 | -2.65 | -4.20 | -3.27 | -4.55 | -0.63 | -0.63 | -4.14 | -4.63 |
| ren10_thr | base | 0.35 | -0.61 | -0.88 | -0.65 | -1.17 | -0.13 | -0.13 | -0.61 | -0.65 |
| ren10_thr | waffle | 0.34 | -0.55 | -0.84 | -0.65 | -1.13 | -0.12 | -0.12 | -2.05 | -2.02 |
| ren25_thr | base | 0.86 | -1.50 | -2.17 | -1.34 | -2.32 | -0.32 | -0.33 | -1.50 | -1.34 |
| ren25_thr | waffle | 0.86 | -1.37 | -2.11 | -1.32 | -2.50 | -0.29 | -0.29 | -2.86 | -2.68 |
| ren50_thr | base | 1.73 | -2.68 | -4.30 | -2.10 | -3.35 | -0.64 | -0.64 | -2.68 | -2.10 |
| ren50_thr | waffle | 1.72 | -2.54 | -4.19 | -2.15 | -4.28 | -0.58 | -0.58 | -4.03 | -3.51 |
| exu10_all | base | 2.99 | -1.10 | -1.89 | -1.11 | -1.88 | -1.02 | -1.02 | -1.10 | -1.11 |
| exu10_all | waffle | 2.90 | -0.98 | -1.70 | -0.99 | -1.70 | -0.92 | -0.92 | -2.48 | -2.35 |
| exu25_all | base | 7.46 | -2.54 | -4.13 | -2.56 | -4.13 | -2.39 | -2.39 | -2.54 | -2.56 |
| exu25_all | waffle | 7.25 | -2.32 | -3.81 | -2.34 | -3.81 | -2.18 | -2.18 | -3.81 | -3.70 |
| exu50_all | base | 14.93 | -4.75 | -7.51 | -4.80 | -7.50 | -4.54 | -4.54 | -4.75 | -4.80 |
| exu50_all | waffle | 14.51 | -4.39 | -7.05 | -4.41 | -7.05 | -4.18 | -4.18 | -5.89 | -5.78 |
| exu10_thr | base | 2.58 | -1.01 | -1.85 | -0.99 | -1.85 | -0.91 | -0.91 | -1.01 | -0.99 |
| exu10_thr | waffle | 2.55 | -0.90 | -1.67 | -0.90 | -1.67 | -0.82 | -0.82 | -2.40 | -2.27 |
| exu25_thr | base | 6.45 | -2.33 | -4.06 | -2.29 | -4.05 | -2.12 | -2.12 | -2.33 | -2.29 |
| exu25_thr | waffle | 6.37 | -2.12 | -3.74 | -2.10 | -3.74 | -1.96 | -1.96 | -3.62 | -3.47 |
| exu50_thr | base | 12.89 | -4.33 | -7.36 | -4.21 | -6.80 | -4.02 | -4.02 | -4.33 | -4.21 |
| exu50_thr | waffle | 12.75 | -4.01 | -6.91 | -3.90 | -6.38 | -3.74 | -3.74 | -5.51 | -5.26 |
| renexu50_all | base | 16.88 | -7.60 | -11.30 | -8.03 | -11.31 | -5.09 | -5.09 | -7.60 | -8.03 |
| renexu50_all | waffle | 16.42 | -7.10 | -10.86 | -7.69 | -10.86 | -4.69 | -4.69 | -8.59 | -9.05 |
| ren50_thr05 | base | 0.61 | -1.07 | -2.25 | -0.70 | -0.94 | -0.22 | -0.22 | -1.07 | -0.70 |
| ren50_thr05 | waffle | 0.57 | -0.96 | -1.75 | -0.60 | -0.88 | -0.20 | -0.20 | -2.40 | -1.91 |
| spread_ren10_all | base | 0.39 | -0.19 | -0.33 | -0.20 | -0.33 | -0.14 | -0.14 | -0.19 | -0.20 |
| spread_ren10_all | waffle | 0.38 | -0.17 | -0.30 | -0.18 | -0.30 | -0.13 | -0.13 | -1.67 | -1.54 |
| spread_ren25_all | base | 0.97 | -0.47 | -0.81 | -0.48 | -0.80 | -0.35 | -0.35 | -0.47 | -0.48 |
| spread_ren25_all | waffle | 0.95 | -0.42 | -0.75 | -0.45 | -0.74 | -0.32 | -0.32 | -1.92 | -1.81 |
| spread_ren50_all | base | 1.95 | -0.92 | -1.58 | -0.96 | -1.58 | -0.69 | -0.69 | -0.92 | -0.96 |
| spread_ren50_all | waffle | 1.91 | -0.83 | -1.45 | -0.89 | -1.45 | -0.62 | -0.62 | -2.32 | -2.25 |
| spread_ren50_thr | base | 1.73 | -0.87 | -1.56 | -0.87 | -1.56 | -0.63 | -0.63 | -0.87 | -0.87 |
| spread_ren50_thr | waffle | 1.72 | -0.78 | -1.44 | -0.82 | -1.44 | -0.57 | -0.57 | -2.28 | -2.18 |
| spread_ren50_thr05 | base | 0.61 | -0.49 | -0.64 | -0.49 | -0.81 | -0.22 | -0.22 | -0.49 | -0.49 |
| spread_ren50_thr05 | waffle | 0.57 | -0.44 | -0.60 | -0.43 | -0.77 | -0.19 | -0.19 | -1.88 | -1.75 |

### Per app, base: d sp / d tp (K), steady peak block after

| app | sp block before | ren10_all | ren25_all | ren50_all | ren50_thr | ren50_thr05 | exu50_all | renexu50_all | spread_ren50_all |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blackscholes | core9_ren | -0.69 / -0.69 (core9_ren) | -1.72 / -1.72 (core9_ren) | -3.23 / -3.24 (core10_exu) | -3.23 / -3.24 (core10_exu) | -0.94 / -0.94 (core8_ren) | -5.91 / -5.90 (core11_ren) | -9.32 / -9.33 (core9_ren) | -1.05 / -1.04 (core9_ren) |
| bodytrack | core9_ren | -0.65 / -1.18 (core9_ren) | -1.60 / -2.55 (core9_ren) | -3.18 / -4.57 (core9_ren) | -2.68 / -1.67 (core4_ren) | -0.99 / -0.92 (core15_ren) | -4.52 / -4.60 (core11_ren) | -7.85 / -9.45 (core9_ren) | -0.96 / -1.12 (core9_ren) |
| canneal | router9 | -0.02 / -0.02 (router9) | -0.05 / -0.05 (router9) | -0.11 / -0.10 (router9) | -0.11 / -0.10 (router9) |  | -1.57 / -1.57 (router9) | -1.68 / -1.67 (router9) | -0.11 / -0.11 (router9) |
| dedup | core3_ren | -0.44 / -0.93 (core6_ren) | -1.05 / -2.33 (core6_ren) | -1.96 / -4.06 (core6_mmu) | -1.94 / -3.22 (core6_mmu) | -0.97 / -0.79 (core10_ren) | -2.47 / -2.68 (core3_ren) | -4.70 / -6.94 (core6_mmu) | -0.50 / -0.65 (core3_ren) |
| fluidanimate | core15_ren | -0.81 / -0.60 (core15_ren) | -2.03 / -1.52 (core15_ren) | -3.47 / -2.96 (core15_exu) | -2.25 / -0.03 (core9_ren) | -2.25 / -0.03 (core9_ren) | -3.42 / -3.51 (core15_ren) | -7.44 / -6.85 (core15_ren) | -0.62 / -0.64 (core15_ren) |
| freqmine | core5_ren | -0.82 / -0.83 (core5_ren) | -2.01 / -2.05 (core5_ren) | -3.94 / -4.03 (core6_mmu) | -3.86 / -3.15 (core12_ren) | -0.81 / -0.72 (core6_ren) | -6.42 / -6.43 (core5_ren) | -9.64 / -9.59 (core10_lsu) | -1.50 / -1.51 (core5_ren) |
| streamcluster | core9_ren | -0.64 / -0.69 (core9_ren) | -1.60 / -1.72 (core9_ren) | -3.10 / -3.35 (core6_exu) | -3.10 / -3.35 (core6_exu) | -0.68 / -0.67 (core10_ren) | -6.18 / -6.19 (core9_ren) | -8.88 / -9.08 (router9) | -1.01 / -1.03 (core9_ren) |
| swaptions | core9_ren | -0.88 / -0.88 (core9_ren) | -2.18 / -2.18 (core9_ren) | -4.32 / -4.32 (core10_mmu) | -4.30 / -2.03 (core10_mmu) | -0.85 / -0.85 (core4_ren) | -7.51 / -7.50 (core11_ren) | -11.30 / -11.31 (core9_ren) | -1.58 / -1.58 (core9_ren) |

### thr tiles and the core-wide V/f equivalent of ren50_all (base)

| app | thr tiles (ren50_thr) | thr05 tiles | core dynamic W (chip) | ren50_all saved W | share of core dynamic | f at the same saving (MHz, V/f line) |
| --- | --- | --- | --- | --- | --- | --- |
| blackscholes | 0,1,2,3,5,6,7,8,9,10,11,12,13,14,15 | 5,6,7,9,10,11 | 71.97 | 2.40 | 3.3 % | 2943 |
| bodytrack | 0,1,2,5,6,7,8,9,10,11,12,13,14,15 | 5,6,7,8,9,10,11 | 61.58 | 2.28 | 3.7 % | 2936 |
| canneal | 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15 | none | 22.41 | 0.46 | 2.1 % | 2964 |
| dedup | 3,4,5,6,7,8,9,10,11,12,13,14,15 | 3,5,6,7,9,11 | 43.93 | 1.35 | 3.1 % | 2947 |
| fluidanimate | 15 | 15 | 50.64 | 1.50 | 3.0 % | 2949 |
| freqmine | 0,1,2,3,4,5,6,7,8,9,10,11,13,14,15 | 5,9,10 | 83.85 | 2.61 | 3.1 % | 2947 |
| streamcluster | 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15 | 5,6,9 | 76.91 | 2.19 | 2.9 % | 2951 |
| swaptions | 0,1,2,3,4,5,6,8,9,10,11,12,13,14,15 | 5,9,10 | 83.20 | 2.78 | 3.3 % | 2943 |

f: linear between the two P2 operating points in dynamic power ratio, every core at that frequency (whole-chip saving = ren50_all saving). The spread_ren50_all row above is the temperature of that same saving spread over the core.

## Rough IPC cost of narrower rename / issue (cmp_paper16c, paper configuration)

HF team runs have no per-cycle histograms (power.txt.gz; stats.txt.gz not fetched). cmp_paper16c stats.txt.gz, all records and cores. gem5 O3 has no rename-per-cycle histogram: commit.numCommittedDist stands in for rename, numIssuedDist for issue. cyc>k = share of cycles above k; exc k = instructions above k in those cycles / all instructions (pessimistic first-order loss; buffers absorb part of it, so the real loss is between 0 and exc). Paper configuration FU pool is 2/1/1/1 (issue max 5-6 seen); the team configuration has a wider FU pool (4 IntAlu, 2 FP mult, 2 loads, 3 SIMD ...), so its issue numbers would be larger. Estimate only.

| app | policy | commit/cycle | commit cyc>6 | commit exc 6 | commit cyc>4 | commit exc 4 | issue/cycle | issue max | issue exc 6 | issue exc 4 | fetch exc 6 | fetch exc 4 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blackscholes | base | 1.54 | 11.7 % | 14.5 % | 15.3 % | 32.9 % | 1.60 | 5 | 0.0 % | 0.0 % | 4.3 % | 24.8 % |
| blackscholes | waffle | 1.54 | 11.7 % | 14.5 % | 15.3 % | 32.9 % | 1.60 | 5 | 0.0 % | 0.0 % | 4.3 % | 24.8 % |
| bodytrack | base | 1.57 | 13.2 % | 16.1 % | 14.7 % | 34.3 % | 1.61 | 6 | 0.0 % | 0.2 % | 10.6 % | 31.6 % |
| bodytrack | waffle | 1.57 | 13.1 % | 16.1 % | 14.7 % | 34.3 % | 1.61 | 6 | 0.0 % | 0.2 % | 10.6 % | 31.6 % |
| canneal | base | 0.39 | 2.4 % | 10.4 % | 3.2 % | 25.6 % | 0.42 | 5 | 0.0 % | 0.0 % | 8.0 % | 29.3 % |
| canneal | waffle | 0.52 | 3.2 % | 10.4 % | 4.2 % | 25.6 % | 0.56 | 5 | 0.0 % | 0.0 % | 8.0 % | 29.2 % |
| fluidanimate | base | 1.75 | 12.1 % | 13.3 % | 15.7 % | 30.1 % | 1.96 | 5 | 0.0 % | 0.0 % | 7.1 % | 27.6 % |
| fluidanimate | waffle | 1.78 | 12.4 % | 13.4 % | 16.1 % | 30.3 % | 2.00 | 5 | 0.0 % | 0.0 % | 7.1 % | 27.6 % |
| swaptions | base | 2.13 | 17.7 % | 15.8 % | 20.1 % | 33.8 % | 2.20 | 5 | 0.0 % | 0.0 % | 5.8 % | 25.0 % |
| swaptions | waffle | 2.14 | 17.6 % | 15.7 % | 20.1 % | 33.8 % | 2.20 | 5 | 0.0 % | 0.0 % | 5.8 % | 25.0 % |

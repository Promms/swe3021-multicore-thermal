# Item 3: squash, full events, rename activity in stall intervals, core temperature vs idle

HF = team configuration runs (8 apps, base, records 0..n-2 as the thermal runs; power.txt.gz holds only a stats subset: no renamedInsts / squashedInsts / full events). paper = cmp_paper16c runs (paper configuration, FU pool 2/1/1/1, 5 apps, base, full stats.txt.gz). w8 fluid = width_static runs_w8 fluidanimate (team configuration, full stats). One stats dump = one 100k-cycle record per core; numCycles counts only ticking cycles, so idle share = 1 - numCycles / 100k.

## Squash ratio

| app | HF (decoded - committed ops) / decoded | HF undoneMaps / (committed + undone maps) | paper (renamed - committed ops) / renamed | paper rename.squashedInsts / renamed | paper proxy decoded | paper proxy undone |
| --- | --- | --- | --- | --- | --- | --- |
| blackscholes | 5.9 | 5.5 | 5.3 | 0.29 | 5.9 | 5.5 |
| bodytrack | 5.6 | 4.3 | 5.9 | 0.49 | 6.9 | 5.1 |
| canneal | 15.9 | 13.5 | 15.8 | 1.29 | 17.9 | 14.7 |
| dedup | 22.0 | 17.9 | | | | |
| fluidanimate | 18.3 | 16.9 | 18.3 | 1.18 | 19.9 | 18.5 |
| freqmine | 20.1 | 18.1 | | | | |
| streamcluster | 4.4 | 4.0 | | | | |
| swaptions | 4.9 | 3.5 | 5.6 | 0.51 | 6.4 | 5.0 |
| fluidanimate (w8 team cfg, full stats) | | | 16.6 | 1.23 | 18.3 | 16.9 |
| **mean HF 8** | **12.1** | **10.5** | | | | |

(%). rename.squashedInsts counts only instructions squashed while in the rename stage; renamed - committed is the wrong-path work that passed rename.

## Full events per ticking cycle (%), rename status share (%)

| run | ROB full | IQ full | LQ full | SQ full | regs full | rename Running | Idle | Blocked | Unblocking | Squashing | idle share of wall cycles |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blackscholes | 0.07 | 45.27 | 0.00 | 0.00 | 3.25 | 12.8 | 22.9 | 16.0 | 48.1 | 0.1 | 6.3 |
| bodytrack | 0.96 | 35.34 | 0.00 | 0.10 | 1.58 | 15.3 | 23.9 | 21.9 | 38.5 | 0.2 | 26.1 |
| canneal | 0.07 | 11.09 | 0.00 | 0.03 | 0.01 | 5.4 | 8.4 | 74.3 | 11.5 | 0.1 | 22.1 |
| fluidanimate | 0.11 | 7.50 | 0.00 | 0.00 | 0.21 | 39.6 | 44.1 | 7.2 | 8.3 | 0.6 | 35.3 |
| swaptions | 1.23 | 4.50 | 0.00 | 1.03 | 0.02 | 42.8 | 45.6 | 3.9 | 7.4 | 0.2 | 4.7 |
| fluidanimate w8 team | 0.13 | 1.93 | 0.00 | 0.00 | 0.26 | 43.4 | 47.1 | 6.1 | 2.5 | 0.6 | 38.9 |

## Rename activity by stall quartile (intervals = 100k-cycle record x core with >= 50 % ticking cycles; quartiles by cycles)

all = (ROB + IQ + LQ + SQ full events) / ticking cycles; rob = ROB full only. Q1 = least stalled quarter.

| run | key | stall share Q1 / Q4 (%) | renamed per cycle Q1 / Q2 / Q3 / Q4 | RAT reads per cycle Q1 / Q4 | Q4 / Q1 renamed | r(stall, renamed/cycle) |
| --- | --- | --- | --- | --- | --- | --- |
| blackscholes | all | 43.63 / 46.69 | 1.63 / 1.63 / 1.62 / 1.61 | 2.28 / 2.26 | 0.984 | -0.11 |
| blackscholes | rob | 0.05 / 0.10 | 1.63 / 1.63 / 1.62 / 1.61 | 2.28 / 2.25 | 0.985 | -0.53 |
| bodytrack | all | 27.95 / 40.99 | 1.81 / 1.55 / 1.57 / 1.72 | 2.69 / 2.68 | 0.949 | -0.74 |
| bodytrack | rob | 0.60 / 1.28 | 1.65 / 1.59 / 1.71 / 1.71 | 2.46 / 2.63 | 1.035 | -0.01 |
| canneal | all | 10.39 / 12.36 | 0.45 / 0.45 / 0.45 / 0.49 | 0.64 / 0.73 | 1.092 | +0.66 |
| canneal | rob | 0.04 / 0.11 | 0.46 / 0.46 / 0.46 / 0.46 | 0.67 / 0.67 | 1.007 | +0.04 |
| fluidanimate | all | 2.17 / 14.07 | 2.31 / 2.17 / 2.00 / 2.03 | 2.68 / 2.37 | 0.878 | -0.69 |
| fluidanimate | rob | 0.02 / 0.28 | 2.14 / 2.16 / 2.12 / 2.09 | 2.41 / 2.44 | 0.979 | -0.23 |
| swaptions | all | 4.09 / 9.74 | 2.25 / 2.27 / 2.27 / 2.24 | 3.01 / 2.92 | 0.994 | -0.16 |
| swaptions | rob | 0.86 / 1.65 | 2.26 / 2.25 / 2.26 / 2.25 | 2.99 / 2.96 | 0.994 | -0.11 |
| fluidanimate w8 team | all | 0.42 / 4.42 | 2.32 / 2.22 / 2.17 / 2.02 | 2.72 / 2.25 | 0.871 | -0.70 |
| fluidanimate w8 team | rob | 0.02 / 0.34 | 2.15 / 2.21 / 2.21 / 2.16 | 2.41 / 2.52 | 1.007 | -0.42 |

## Core peak temperature vs idle share (HF, base, per app: Pearson r over the 16 cores)

Core temperature = hottest of the core's 7 blocks in the bound_hotspot base run (steady = own steady state, tr = transient maximum). idle = 1 - numCycles / wall cycles over records 0..n-2 (halted / quiesced time).

| app | idle mean % | idle min / max % | r(steady peak, idle) | r same, cores idle < 90 % (n out) | r(tr peak, idle) | r(steady peak, committed ops/cycle) | r(idle, core dyn W) | hottest core | its idle % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blackscholes | 6.2 | 0.0 / 99.9 | -0.94 | -0.11 (1) | -0.94 | +0.94 | -1.00 | core9 | 0.0 |
| bodytrack | 30.7 | 24.3 / 99.9 | -0.84 | -0.51 (1) | -0.82 | +0.84 | -1.00 | core9 | 24.3 |
| canneal | 11.6 | 10.1 / 22.0 | -0.17 | -0.17 (0) | -0.12 | +0.36 | -0.98 | core6 | 10.4 |
| dedup | 44.7 | 22.8 / 99.9 | -0.89 | -0.55 (2) | -0.87 | +0.88 | -1.00 | core3 | 22.8 |
| fluidanimate | 38.9 | 0.5 / 99.9 | -0.78 | -0.90 (1) | -0.71 | +0.79 | -1.00 | core15 | 0.5 |
| freqmine | 0.0 | 0.0 / 0.0 | +0.41 | +0.41 (0) | +0.40 | +0.32 | +0.15 | core5 | 0.0 |
| streamcluster | 0.5 | 0.3 / 0.9 | -0.09 | -0.09 (0) | -0.13 | +0.65 | +0.21 | core9 | 0.4 |
| swaptions | 4.9 | 0.0 / 77.6 | -0.74 | -0.74 (0) | +0.07 | +0.74 | -1.00 | core9 | 0.0 |

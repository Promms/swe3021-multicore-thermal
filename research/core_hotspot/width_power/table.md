# width_power: width_static rename runs with the width_power power cases

Method: README.md. d = width k - width 8 (HF base), steady peak = own steady state, r_convec 0.14. cycle % per K = cycle increase per 1 K of steady-peak decrease. Means: 4 apps (fluidanimate out: its OS thread split changes with the width).

Mean of 4 apps (fluidanimate out)

| width | case | ren dyn x | leak x | area x | cycles % | d steady peak K (min / max app) | d transient peak K | cycle % per K (of means) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 6 | model (per-event model as built (ratio 1)) | 1.000 | 1.000 | 1.000 | +1.51 | -0.52 (-1.22 / +0.03) | -0.56 | 2.91 |
| 6 | gphys (gating, physical DCL count) | 0.805 | 1.000 | 1.000 | +1.51 | -1.94 (-2.69 / -1.32) | -2.20 | 0.78 |
| 6 | gate (gating, McPAT DCL accounting) | 0.683 | 1.000 | 1.000 | +1.51 | -2.82 (-3.60 / -2.13) | -3.13 | 0.54 |
| 6 | mcpatw (McPAT decode_width (int RAT only; width_static)) | 0.669 | 1.000 | 1.000 | +1.51 | -2.89 (-3.67 / -2.19) | -3.20 | 0.52 |
| 6 | mcpR (McPAT rename width (int+fp), dynamic only) | 0.661 | 1.000 | 1.000 | +1.51 | -2.98 (-3.77 / -2.28) | -3.30 | 0.51 |
| 6 | full (mcpR + leakage + area) | 0.661 | 0.959 | 0.735 | +1.51 | -1.94 (-2.70 / -1.28) | -2.12 | 0.78 |
| 4 | model (per-event model as built (ratio 1)) | 1.000 | 1.000 | 1.000 | +4.09 | -1.30 (-2.85 / -0.02) | -1.38 | 3.15 |
| 4 | gphys (gating, physical DCL count) | 0.610 | 1.000 | 1.000 | +4.09 | -4.00 (-5.50 / -2.65) | -4.36 | 1.02 |
| 4 | gate (gating, McPAT DCL accounting) | 0.464 | 1.000 | 1.000 | +4.09 | -4.84 (-6.32 / -3.30) | -5.23 | 0.85 |
| 4 | mcpatw (McPAT decode_width (int RAT only; width_static)) | 0.435 | 1.000 | 1.000 | +4.09 | -4.89 (-6.35 / -3.33) | -5.32 | 0.84 |
| 4 | mcpR (McPAT rename width (int+fp), dynamic only) | 0.418 | 1.000 | 1.000 | +4.09 | -4.96 (-6.39 / -3.37) | -5.39 | 0.82 |
| 4 | full (mcpR + leakage + area) | 0.418 | 0.918 | 0.526 | +4.09 | -3.64 (-5.11 / -2.28) | -3.98 | 1.12 |

## Per app

| app | width | case | ren dyn factor | cycles % | chip W | d chip W | steady peak C | d K | peak block | transient d K | cycle % per K |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| swaptions | 6 | model | 1.000 | +0.66 | 130.45 | -1.14 | 83.81 | -0.33 | core9_ren | -0.33 | 1.99 |
| swaptions | 6 | gphys | 0.805 | +0.66 | 128.28 | -3.31 | 82.13 | -2.01 | core9_ren | -2.01 | 0.33 |
| swaptions | 6 | gate | 0.683 | +0.66 | 126.93 | -4.66 | 81.09 | -3.05 | core9_ren | -3.05 | 0.22 |
| swaptions | 6 | mcpatw | 0.669 | +0.66 | 126.83 | -4.76 | 81.01 | -3.13 | core9_ren | -3.13 | 0.21 |
| swaptions | 6 | mcpR | 0.661 | +0.66 | 126.69 | -4.89 | 80.90 | -3.24 | core9_ren | -3.24 | 0.21 |
| swaptions | 6 | full | 0.661 | +0.66 | 126.85 | -4.73 | 82.11 | -2.03 | core9_ren | -2.02 | 0.33 |
| swaptions | 4 | model | 1.000 | +2.48 | 128.19 | -3.40 | 83.12 | -1.02 | core9_ren | -1.01 | 2.43 |
| swaptions | 4 | gphys | 0.610 | +2.48 | 124.11 | -7.47 | 79.88 | -4.26 | core9_ren | -4.25 | 0.58 |
| swaptions | 4 | gate | 0.464 | +2.48 | 122.71 | -8.88 | 78.76 | -5.38 | core10_mmu | -5.38 | 0.46 |
| swaptions | 4 | mcpatw | 0.435 | +2.48 | 122.51 | -9.08 | 78.62 | -5.52 | core10_mmu | -5.52 | 0.45 |
| swaptions | 4 | mcpR | 0.418 | +2.48 | 122.28 | -9.30 | 78.46 | -5.68 | core10_mmu | -5.69 | 0.44 |
| swaptions | 4 | full | 0.418 | +2.48 | 122.52 | -9.07 | 80.27 | -3.86 | core9_ren | -3.86 | 0.64 |
| bodytrack | 6 | model | 1.000 | +2.79 | 96.31 | -1.83 | 74.65 | -0.56 | core9_ren | -0.72 | 5.02 |
| bodytrack | 6 | gphys | 0.805 | +2.79 | 95.13 | -3.01 | 73.45 | -1.76 | core9_ren | -2.73 | 1.59 |
| bodytrack | 6 | gate | 0.683 | +2.79 | 94.40 | -3.74 | 72.70 | -2.51 | core9_ren | -3.68 | 1.11 |
| bodytrack | 6 | mcpatw | 0.669 | +2.79 | 94.35 | -3.79 | 72.64 | -2.57 | core9_ren | -3.75 | 1.09 |
| bodytrack | 6 | mcpR | 0.661 | +2.79 | 94.27 | -3.87 | 72.56 | -2.65 | core9_ren | -3.85 | 1.05 |
| bodytrack | 6 | full | 0.661 | +2.79 | 94.29 | -3.85 | 73.44 | -1.77 | core9_ren | -2.47 | 1.58 |
| bodytrack | 4 | model | 1.000 | +6.51 | 94.15 | -3.99 | 73.90 | -1.31 | core9_ren | -1.67 | 4.99 |
| bodytrack | 4 | gphys | 0.610 | +6.51 | 91.99 | -6.15 | 71.62 | -3.59 | core9_ren | -4.96 | 1.82 |
| bodytrack | 4 | gate | 0.464 | +6.51 | 91.21 | -6.93 | 70.86 | -4.35 | core9_exu | -6.04 | 1.50 |
| bodytrack | 4 | mcpatw | 0.435 | +6.51 | 91.10 | -7.04 | 70.83 | -4.37 | core9_exu | -6.16 | 1.49 |
| bodytrack | 4 | mcpR | 0.418 | +6.51 | 90.97 | -7.17 | 70.80 | -4.40 | core9_exu | -6.19 | 1.48 |
| bodytrack | 4 | full | 0.418 | +6.51 | 91.00 | -7.14 | 71.89 | -3.32 | core9_ren | -4.62 | 1.96 |
| blackscholes | 6 | model | 1.000 | +0.00 | 112.81 | +0.13 | 78.75 | +0.03 | core9_ren | +0.03 |  |
| blackscholes | 6 | gphys | 0.805 | +0.00 | 111.42 | -1.26 | 77.41 | -1.32 | core9_ren | -1.32 | 0.00 |
| blackscholes | 6 | gate | 0.683 | +0.00 | 110.58 | -2.10 | 76.59 | -2.13 | core9_ren | -2.13 | 0.00 |
| blackscholes | 6 | mcpatw | 0.669 | +0.00 | 110.51 | -2.17 | 76.53 | -2.19 | core9_ren | -2.19 | 0.00 |
| blackscholes | 6 | mcpR | 0.661 | +0.00 | 110.42 | -2.25 | 76.45 | -2.28 | core9_ren | -2.28 | 0.00 |
| blackscholes | 6 | full | 0.661 | +0.00 | 110.45 | -2.23 | 77.44 | -1.28 | core9_ren | -1.28 | 0.00 |
| blackscholes | 4 | model | 1.000 | +0.31 | 112.69 | +0.01 | 78.70 | -0.02 | core9_ren | -0.02 |  |
| blackscholes | 4 | gphys | 0.610 | +0.31 | 109.96 | -2.72 | 76.07 | -2.65 | core9_ren | -2.65 | 0.12 |
| blackscholes | 4 | gate | 0.464 | +0.31 | 108.96 | -3.72 | 75.42 | -3.30 | core10_exu | -3.30 | 0.09 |
| blackscholes | 4 | mcpatw | 0.435 | +0.31 | 108.81 | -3.87 | 75.39 | -3.33 | core10_exu | -3.34 | 0.09 |
| blackscholes | 4 | mcpR | 0.418 | +0.31 | 108.64 | -4.03 | 75.35 | -3.37 | core10_exu | -3.38 | 0.09 |
| blackscholes | 4 | full | 0.418 | +0.31 | 108.71 | -3.97 | 76.44 | -2.28 | core9_ren | -2.29 | 0.14 |
| freqmine | 6 | model | 1.000 | +2.60 | 128.54 | -4.19 | 82.33 | -1.22 | core5_ren | -1.22 | 2.13 |
| freqmine | 6 | gphys | 0.805 | +2.60 | 126.59 | -6.14 | 80.85 | -2.69 | core5_ren | -2.73 | 0.96 |
| freqmine | 6 | gate | 0.683 | +2.60 | 125.43 | -7.31 | 79.94 | -3.60 | core5_ren | -3.65 | 0.72 |
| freqmine | 6 | mcpatw | 0.669 | +2.60 | 125.34 | -7.39 | 79.88 | -3.67 | core5_ren | -3.73 | 0.71 |
| freqmine | 6 | mcpR | 0.661 | +2.60 | 125.22 | -7.52 | 79.78 | -3.77 | core5_ren | -3.82 | 0.69 |
| freqmine | 6 | full | 0.661 | +2.60 | 125.35 | -7.38 | 80.85 | -2.70 | core5_ren | -2.73 | 0.96 |
| freqmine | 4 | model | 1.000 | +7.05 | 123.17 | -9.56 | 80.70 | -2.85 | core5_ren | -2.84 | 2.47 |
| freqmine | 4 | gphys | 0.610 | +7.05 | 120.09 | -12.64 | 78.05 | -5.50 | core5_ren | -5.56 | 1.28 |
| freqmine | 4 | gate | 0.464 | +7.05 | 119.04 | -13.69 | 77.23 | -6.32 | core10_lsu | -6.22 | 1.12 |
| freqmine | 4 | mcpatw | 0.435 | +7.05 | 118.89 | -13.84 | 77.19 | -6.35 | core10_lsu | -6.26 | 1.11 |
| freqmine | 4 | mcpR | 0.418 | +7.05 | 118.72 | -14.02 | 77.15 | -6.39 | core10_lsu | -6.30 | 1.10 |
| freqmine | 4 | full | 0.418 | +7.05 | 118.83 | -13.90 | 78.43 | -5.11 | core5_ren | -5.17 | 1.38 |
| fluidanimate | 6 | model | 1.000 | -11.82 | 91.19 | +6.81 | 72.67 | +0.36 | core14_ren | +1.26 |  |
| fluidanimate | 6 | gphys | 0.805 | -11.82 | 90.38 | +6.01 | 71.56 | -0.75 | core14_ren | +0.07 | -15.80 |
| fluidanimate | 6 | gate | 0.683 | -11.82 | 89.88 | +5.51 | 70.86 | -1.44 | core14_ren | -0.67 | -8.21 |
| fluidanimate | 6 | mcpatw | 0.669 | -11.82 | 89.85 | +5.47 | 70.81 | -1.49 | core14_ren | -0.73 | -7.92 |
| fluidanimate | 6 | mcpR | 0.661 | -11.82 | 89.79 | +5.42 | 70.74 | -1.57 | core14_ren | -0.81 | -7.55 |
| fluidanimate | 6 | full | 0.661 | -11.82 | 89.80 | +5.43 | 71.58 | -0.72 | core14_ren | +0.18 | -16.40 |
| fluidanimate | 4 | model | 1.000 | -24.78 | 102.51 | +18.13 | 75.42 | +3.11 | core9_ren | +3.33 |  |
| fluidanimate | 4 | gphys | 0.610 | -24.78 | 100.32 | +15.94 | 73.25 | +0.94 | core9_ren | +0.89 |  |
| fluidanimate | 4 | gate | 0.464 | -24.78 | 99.51 | +15.13 | 72.81 | +0.50 | core9_exu | +0.25 |  |
| fluidanimate | 4 | mcpatw | 0.435 | -24.78 | 99.39 | +15.02 | 72.78 | +0.47 | core9_exu | +0.22 |  |
| fluidanimate | 4 | mcpR | 0.418 | -24.78 | 99.26 | +14.88 | 72.75 | +0.44 | core9_exu | +0.19 |  |
| fluidanimate | 4 | full | 0.418 | -24.78 | 99.31 | +14.93 | 73.58 | +1.27 | core9_ren | +1.31 |  |


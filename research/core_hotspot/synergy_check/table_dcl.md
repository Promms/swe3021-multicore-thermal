# Item 1: stock vs corrected DCL (base policy, r_convec 0.14, own steady state)

stock = bound_hotspot base run (McPAT DCL as is). corrected = bound_dcl.py: per record and core, ren dynamic minus E_DCL x (int + fp RAT reads) plus 10.5 comparisons per decoded instruction at 4 bit (int) / 5 bit (fp). d = corrected - stock (K). ren-exu = hottest ren block - hottest exu block on the chip (K).

| app | ren dyn W chip stock / corr | sp stock C (block) | sp corr C (block) | d sp K | tp stock C | tp corr C (block) | d tp K | ren-exu stock K | ren-exu corr K | conv |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blackscholes | 4.79 / 1.53 | 78.72 (core9_ren) | 75.20 (core10_exu) | -3.53 | 78.73 | 75.20 (core10_exu) | -3.53 | +2.41 | -1.02 | True |
| bodytrack | 4.57 / 1.36 | 75.21 (core9_ren) | 71.60 (core9_exu) | -3.60 | 78.33 | 73.06 (core10_exu) | -5.27 | +2.57 | -0.85 | True |
| canneal | 0.93 / 0.28 | 61.11 (router9) | 60.96 (router9) | -0.15 | 61.25 | 61.10 (router9) | -0.15 | -0.09 | -0.72 | True |
| dedup | 2.70 / 0.85 | 68.39 (core3_ren) | 66.22 (core6_exu) | -2.17 | 72.49 | 67.73 (core6_exu) | -4.76 | +1.67 | -0.55 | True |
| fluidanimate | 3.01 / 1.03 | 72.30 (core15_ren) | 68.70 (core15_exu) | -3.61 | 73.28 | 70.17 (core9_exu) | -3.11 | +3.02 | -1.29 | True |
| freqmine | 5.21 / 1.70 | 83.55 (core5_ren) | 79.03 (core10_lsu) | -4.52 | 83.75 | 79.30 (core9_lsu) | -4.45 | +3.50 | -0.08 | True |
| streamcluster | 4.39 / 1.42 | 80.18 (core9_ren) | 76.80 (core6_exu) | -3.38 | 80.77 | 77.13 (router9) | -3.64 | +2.23 | -0.83 | True |
| swaptions | 5.56 / 1.80 | 84.14 (core9_ren) | 78.91 (core9_exu) | -5.23 | 84.15 | 78.92 (core9_exu) | -5.23 | +3.41 | -0.60 | True |
| **mean (8)** | | | | **-3.27** | | | **-3.77** | | | |

## Static rename width 4 under stock vs corrected DCL

d = width 4 - width 8 steady peak (K), each against its own width-8 reference (stock: bound_hotspot base; corrected: dcl_base). width 4 runs = width_static gem5 runs (events and run length of a 4-wide rename). model = energy model as built (no per-event change); gate = only the comparators of a 4-group switch (stock: ren x 0.464, width_power; corrected: 4.5 comparisons per instruction); mcpR = rename unit designed 4-wide (stock: ren x 0.418; corrected: non-DCL ren x 0.855 + 4.5 comparisons).

| app | stock model | stock gate | stock mcpR | corr gate | corr mcpR | corr gate block |
| --- | --- | --- | --- | --- | --- | --- |
| swaptions | -1.02 | -5.38 | -5.68 | -0.74 | -0.84 | core9_exu |
| bodytrack | -1.31 | -4.35 | -4.40 | -0.95 | -1.01 | core9_exu |
| blackscholes | -0.02 | -3.30 | -3.37 | -0.01 | -0.08 | core10_exu |
| freqmine | -2.85 | -6.32 | -6.39 | -2.03 | -2.10 | core10_lsu |
| fluidanimate | +3.11 | +0.50 | +0.44 | +3.95 | +3.89 | core9_exu |
| **mean 4 apps (fluidanimate out)** | **-1.30** | **-4.84** | **-4.96** | **-0.93** | **-1.01** | |

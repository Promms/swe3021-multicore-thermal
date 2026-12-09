# Technique estimates from the per-unit cuts

dsp = steady-peak change (K) interpolated linearly through (0, 0), (25 %, d25), (50 %, d50) of the unit cut (table_cut.md); frac = cut share of that unit power (mean over apps). FPU gating is a direct run (record x core with <= 0.001 FP ops/cycle gated: FPU event + base power removed).

| technique | unit | frac base | mean d base | min d base (app) | frac acc | mean d acc | min d acc (app) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| narrow_width_alu | int ALU | 0.291 | -0.48 | -0.95 (swaptions) | 0.291 | -0.38 | -0.66 (freqmine) |
| bus_tag_consumer_only | result bus | 0.156 | -0.41 | -0.73 (swaptions) | 0.156 | -0.17 | -0.26 (blackscholes) |
| bus_significance_compression | result bus | 0.296 | -0.76 | -1.36 (swaptions) | 0.296 | -0.32 | -0.46 (blackscholes) |
| bus_segmented_half | result bus | 0.500 | -1.26 | -2.16 (swaptions) | 0.500 | -0.52 | -0.77 (swaptions) |
| rob_retention_latches | ROB | 0.250 | -0.45 | -0.80 (swaptions) | 0.250 | -0.20 | -0.29 (blackscholes) |
| iq_wakeup_gating | IQ | 0.151 | -0.17 | -0.31 (swaptions) | 0.151 | -0.14 | -0.26 (blackscholes) |
| rf_bypass_read_skip_50 | RF | 0.207 | -0.22 | -0.40 (swaptions) | 0.207 | -0.18 | -0.27 (blackscholes) |
| fpu_fp_inactive_gating | FPU | - | -0.55 | -1.58 (freqmine) | - | -0.46 | -1.33 (freqmine) |

Per app (d steady peak K, acc baseline):

| technique | blackscholes | bodytrack | canneal | dedup | fluidanimate | freqmine | streamcluster | swaptions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| narrow_width_alu | -0.36 | -0.45 | -0.05 | -0.30 | -0.39 | -0.66 | -0.24 | -0.62 |
| bus_tag_consumer_only | -0.26 | -0.22 | -0.02 | -0.08 | -0.18 | -0.17 | -0.18 | -0.24 |
| bus_significance_compression | -0.46 | -0.40 | -0.05 | -0.15 | -0.34 | -0.34 | -0.34 | -0.46 |
| bus_segmented_half | -0.73 | -0.64 | -0.08 | -0.26 | -0.57 | -0.58 | -0.57 | -0.77 |
| rob_retention_latches | -0.29 | -0.23 | -0.03 | -0.11 | -0.20 | -0.26 | -0.21 | -0.28 |
| iq_wakeup_gating | -0.26 | -0.18 | -0.02 | -0.04 | -0.14 | -0.10 | -0.19 | -0.20 |
| rf_bypass_read_skip_50 | -0.27 | -0.24 | -0.03 | -0.09 | -0.15 | -0.20 | -0.19 | -0.25 |
| fpu_fp_inactive_gating | -0.07 | -0.43 | -0.10 | -0.99 | -0.34 | -1.33 | -0.36 | -0.06 |

Per app (d steady peak K, base baseline):

| technique | blackscholes | bodytrack | canneal | dedup | fluidanimate | freqmine | streamcluster | swaptions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| narrow_width_alu | -0.39 | -0.50 | -0.05 | -0.42 | -0.40 | -0.83 | -0.32 | -0.95 |
| bus_tag_consumer_only | -0.57 | -0.46 | -0.05 | -0.22 | -0.37 | -0.43 | -0.42 | -0.73 |
| bus_significance_compression | -1.04 | -0.86 | -0.09 | -0.45 | -0.69 | -0.86 | -0.75 | -1.36 |
| bus_segmented_half | -1.76 | -1.45 | -0.16 | -0.75 | -1.17 | -1.40 | -1.22 | -2.16 |
| rob_retention_latches | -0.54 | -0.45 | -0.07 | -0.29 | -0.39 | -0.61 | -0.46 | -0.80 |
| iq_wakeup_gating | -0.28 | -0.19 | -0.02 | -0.06 | -0.15 | -0.14 | -0.24 | -0.31 |
| rf_bypass_read_skip_50 | -0.28 | -0.26 | -0.03 | -0.13 | -0.16 | -0.27 | -0.26 | -0.40 |
| fpu_fp_inactive_gating | -0.07 | -0.46 | -0.10 | -1.32 | -0.35 | -1.58 | -0.44 | -0.07 |

Combinations (direct runs, jobs_combo.txt): combo1 = FP-inactive FPU gating + narrow-width int ALU; combo2 = combo1 + result-bus significance compression. sum = sum of the single-technique estimates above. d steady peak K (new hottest block if not exu).

| app | base combo1 | base sum1 | base combo2 | base sum2 | acc combo1 | acc sum1 | acc combo2 | acc sum2 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blackscholes | -0.46 | -0.46 | -1.50 | -1.50 | -0.43 (c10_mmu) | -0.43 | -0.81 (c10_mmu) | -0.89 |
| bodytrack | -0.95 | -0.96 | -1.78 | -1.83 | -0.81 (c10_mmu) | -0.87 | -1.11 (c10_mmu) | -1.27 |
| canneal | -0.15 (rt9) | -0.15 | -0.24 (rt9) | -0.24 | -0.15 (rt9) | -0.15 | -0.20 (rt9) | -0.20 |
| dedup | -1.63 (c6_mmu) | -1.74 | -1.94 (c6_mmu) | -2.19 | -1.29 (c6_mmu) | -1.29 | -1.44 (c6_mmu) | -1.44 |
| fluidanimate | -0.75 | -0.75 | -1.44 | -1.44 | -0.72 | -0.72 | -1.05 | -1.06 |
| freqmine | -2.29 (c10_lsu) | -2.41 | -2.98 (c10_lsu) | -3.27 | -1.99 (c10_lsu) | -1.99 | -2.33 (c10_lsu) | -2.33 |
| streamcluster | -0.68 (rt9) | -0.76 | -1.35 (rt9) | -1.51 | -0.60 (rt9) | -0.60 | -0.94 (rt9) | -0.94 |
| swaptions | -1.03 | -1.03 | -2.22 (c10_mmu) | -2.39 | -0.68 (c10_mmu) | -0.68 | -1.14 (c10_mmu) | -1.14 |
| **mean** | **-0.99** | **-1.03** | **-1.68** | **-1.79** | **-0.83** | **-0.84** | **-1.13** | **-1.16** |

# Dominant exu sub-unit per app

Ranked by steady-peak change at a 50 % cut (most negative first). fp/issued = FP+SIMD non-memory share of issued micro-ops (gem5 issuedInstType). headroom = hottest exu block - hottest non-exu block (named) in the baseline (K); a negative headroom means an exu cut cannot lower the chip peak until that block is also handled.

| app | fp/issued | base: 1st (d50) | 2nd | 3rd | headroom base K | acc: 1st (d50) | 2nd | 3rd | headroom acc K |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blackscholes | 0.449 | FPU (-2.36) | result bus (-1.76) | ROB (-1.09) | +0.79 (c10_mmu) | FPU (-1.58) | result bus (-0.73) | IQ (-0.67) | +0.07 (c10_mmu) |
| bodytrack | 0.282 | FPU (-1.57) | result bus (-1.45) | ROB (-0.90) | +0.69 (c10_mmu) | FPU (-1.20) | int ALU (-0.67) | result bus (-0.64) | +0.12 (c10_mmu) |
| canneal | 0.273 | FPU (-0.57) | complex ALU (-0.32) | int ALU (-0.21) | -0.60 (rt9) | FPU (-0.53) | complex ALU (-0.32) | int ALU (-0.21) | -0.81 (rt9) |
| dedup | 0.000 | result bus (-0.75) | FPU (-0.72) | int ALU (-0.67) | +0.34 (c6_mmu) | FPU (-0.54) | int ALU (-0.48) | complex ALU (-0.36) | -0.04 (c6_mmu) |
| fluidanimate | 0.248 | FPU (-1.29) | result bus (-1.17) | ROB (-0.79) | +1.17 (c10_mmu) | FPU (-1.24) | int ALU (-0.65) | result bus (-0.57) | +0.47 (c10_mmu) |
| freqmine | 0.000 | result bus (-1.40) | ROB (-1.17) | int ALU (-1.10) | -0.74 (c10_lsu) | int ALU (-0.88) | FPU (-0.66) | result bus (-0.58) | -1.43 (c10_lsu) |
| streamcluster | 0.418 | FPU (-1.73) | result bus (-1.22) | ROB (-0.85) | +0.07 (rt9) | FPU (-1.65) | IQ (-0.63) | result bus (-0.57) | -0.51 (rt9) |
| swaptions | 0.195 | result bus (-2.16) | FPU (-1.94) | ROB (-1.54) | +0.33 (c10_mmu) | FPU (-1.25) | int ALU (-0.86) | result bus (-0.77) | -0.37 (c10_mmu) |

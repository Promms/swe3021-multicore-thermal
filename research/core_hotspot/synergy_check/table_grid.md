# Item 4: ren x exu dynamic cut grid (base policy, all 16 tiles, bound.py)

Cell = mean over the 8 apps of d steady peak (K) vs the same baseline without cut; in brackets the number of apps whose hottest block is a ren / exu / other block. Cut = core<t>_ren / core<t>_exu dynamic power x (1 - X) in every record and tile.

## stock McPAT DCL: d steady peak K, mean 8 apps [ren/exu/other hottest]

| ren cut \ exu cut | 0 % | 5 % | 10 % | 15 % | 20 % |
| --- | --- | --- | --- | --- | --- |
| 0 % | +0.00 [7/0/1] | -0.57 [7/0/1] | -1.10 [7/0/1] | -1.60 [7/0/1] | -2.08 [7/0/1] |
| 10 % | -0.62 [7/0/1] | -1.18 [7/0/1] | -1.71 [7/0/1] | -2.21 [7/0/1] | -2.69 [7/0/1] |
| 20 % | -1.23 [7/0/1] | -1.78 [7/0/1] | -2.30 [7/0/1] | -2.79 [7/0/1] | -3.27 [7/0/1] |
| 30 % | -1.83 [7/0/1] | -2.37 [7/0/1] | -2.88 [7/0/1] | -3.37 [7/0/1] | -3.84 [7/0/1] |
| 40 % | -2.43 [7/0/1] | -2.96 [7/0/1] | -3.46 [7/0/1] | -3.95 [7/0/1] | -4.42 [7/0/1] |

### stock McPAT DCL: d transient peak K, mean 8 apps

| ren cut \ exu cut | 0 % | 5 % | 10 % | 15 % | 20 % |
| --- | --- | --- | --- | --- | --- |
| 0 % | +0.00 | -0.57 | -1.11 | -1.61 | -2.10 |
| 10 % | -0.73 | -1.29 | -1.82 | -2.32 | -2.81 |
| 20 % | -1.43 | -1.98 | -2.51 | -3.01 | -3.49 |
| 30 % | -2.10 | -2.65 | -3.17 | -3.66 | -4.14 |
| 40 % | -2.74 | -3.28 | -3.79 | -4.28 | -4.76 |

## corrected DCL baseline: d steady peak K, mean 8 apps [ren/exu/other hottest]

| ren cut \ exu cut | 0 % | 10 % | 20 % |
| --- | --- | --- | --- |
| 0 % | +0.00 [0/6/2] | -1.19 [0/4/4] | -2.25 [0/3/5] |
| 20 % | -0.09 [0/6/2] | -1.27 [0/5/3] | -2.37 [0/4/4] |
| 40 % | -0.17 [0/6/2] | -1.35 [0/5/3] | -2.46 [0/5/3] |

### corrected DCL baseline: d transient peak K, mean 8 apps

| ren cut \ exu cut | 0 % | 10 % | 20 % |
| --- | --- | --- | --- |
| 0 % | +0.00 | -1.22 | -2.29 |
| 20 % | -0.09 | -1.30 | -2.42 |
| 40 % | -0.18 | -1.39 | -2.51 |

## Per app, stock grid: d steady peak K (hottest block after)

### blackscholes (base 78.72 C, core9_ren)

| ren \ exu | 0 % | 5 % | 10 % | 15 % | 20 % |
| --- | --- | --- | --- | --- | --- |
| 0 % | +0.00 (core9_ren) | -0.68 (core9_ren) | -1.35 (core9_ren) | -2.00 (core9_ren) | -2.64 (core9_ren) |
| 10 % | -0.69 (core9_ren) | -1.37 (core9_ren) | -2.02 (core9_ren) | -2.66 (core9_ren) | -3.29 (core9_ren) |
| 20 % | -1.38 (core9_ren) | -2.03 (core9_ren) | -2.67 (core9_ren) | -3.31 (core9_ren) | -3.95 (core9_ren) |
| 30 % | -2.05 (core9_ren) | -2.69 (core9_ren) | -3.33 (core9_ren) | -3.97 (core9_ren) | -4.60 (core9_ren) |
| 40 % | -2.70 (core9_ren) | -3.34 (core9_ren) | -3.98 (core9_ren) | -4.62 (core9_ren) | -5.25 (core9_ren) |

### bodytrack (base 75.21 C, core9_ren)

| ren \ exu | 0 % | 5 % | 10 % | 15 % | 20 % |
| --- | --- | --- | --- | --- | --- |
| 0 % | +0.00 (core9_ren) | -0.55 (core9_ren) | -1.08 (core9_ren) | -1.58 (core11_ren) | -2.02 (core11_ren) |
| 10 % | -0.65 (core9_ren) | -1.18 (core9_ren) | -1.71 (core9_ren) | -2.21 (core9_ren) | -2.69 (core9_ren) |
| 20 % | -1.28 (core9_ren) | -1.81 (core9_ren) | -2.33 (core9_ren) | -2.83 (core9_ren) | -3.30 (core9_ren) |
| 30 % | -1.91 (core9_ren) | -2.44 (core9_ren) | -2.95 (core9_ren) | -3.44 (core9_ren) | -3.92 (core9_ren) |
| 40 % | -2.55 (core9_ren) | -3.07 (core9_ren) | -3.58 (core9_ren) | -4.06 (core9_ren) | -4.53 (core9_ren) |

### canneal (base 61.11 C, router9)

| ren \ exu | 0 % | 5 % | 10 % | 15 % | 20 % |
| --- | --- | --- | --- | --- | --- |
| 0 % | +0.00 (router9) | -0.16 (router9) | -0.31 (router9) | -0.47 (router9) | -0.63 (router9) |
| 10 % | -0.02 (router9) | -0.18 (router9) | -0.34 (router9) | -0.49 (router9) | -0.65 (router9) |
| 20 % | -0.04 (router9) | -0.20 (router9) | -0.36 (router9) | -0.51 (router9) | -0.67 (router9) |
| 30 % | -0.06 (router9) | -0.22 (router9) | -0.38 (router9) | -0.53 (router9) | -0.69 (router9) |
| 40 % | -0.08 (router9) | -0.24 (router9) | -0.40 (router9) | -0.56 (router9) | -0.71 (router9) |

### dedup (base 68.39 C, core3_ren)

| ren \ exu | 0 % | 5 % | 10 % | 15 % | 20 % |
| --- | --- | --- | --- | --- | --- |
| 0 % | +0.00 (core3_ren) | -0.25 (core3_ren) | -0.50 (core3_ren) | -0.75 (core3_ren) | -0.99 (core3_ren) |
| 10 % | -0.44 (core6_ren) | -0.72 (core6_ren) | -0.99 (core6_ren) | -1.26 (core6_ren) | -1.53 (core6_ren) |
| 20 % | -0.85 (core6_ren) | -1.12 (core6_ren) | -1.39 (core6_ren) | -1.67 (core6_ren) | -1.94 (core6_ren) |
| 30 % | -1.26 (core6_ren) | -1.53 (core6_ren) | -1.80 (core6_ren) | -2.07 (core6_ren) | -2.34 (core6_ren) |
| 40 % | -1.64 (core5_ren) | -1.92 (core5_ren) | -2.19 (core5_ren) | -2.46 (core5_ren) | -2.73 (core5_ren) |

### fluidanimate (base 72.30 C, core15_ren)

| ren \ exu | 0 % | 5 % | 10 % | 15 % | 20 % |
| --- | --- | --- | --- | --- | --- |
| 0 % | +0.00 (core15_ren) | -0.35 (core15_ren) | -0.70 (core15_ren) | -1.05 (core15_ren) | -1.40 (core15_ren) |
| 10 % | -0.81 (core15_ren) | -1.17 (core15_ren) | -1.52 (core15_ren) | -1.86 (core15_ren) | -2.21 (core15_ren) |
| 20 % | -1.63 (core15_ren) | -1.98 (core15_ren) | -2.33 (core15_ren) | -2.68 (core15_ren) | -3.02 (core15_ren) |
| 30 % | -2.44 (core15_ren) | -2.79 (core15_ren) | -3.14 (core15_ren) | -3.49 (core15_ren) | -3.83 (core15_ren) |
| 40 % | -3.25 (core15_ren) | -3.60 (core15_ren) | -3.95 (core15_ren) | -4.30 (core15_ren) | -4.64 (core15_ren) |

### freqmine (base 83.55 C, core5_ren)

| ren \ exu | 0 % | 5 % | 10 % | 15 % | 20 % |
| --- | --- | --- | --- | --- | --- |
| 0 % | +0.00 (core5_ren) | -0.85 (core5_ren) | -1.62 (core5_ren) | -2.31 (core5_ren) | -2.95 (core5_ren) |
| 10 % | -0.82 (core5_ren) | -1.64 (core5_ren) | -2.39 (core5_ren) | -3.06 (core5_ren) | -3.68 (core5_ren) |
| 20 % | -1.62 (core5_ren) | -2.42 (core5_ren) | -3.14 (core5_ren) | -3.80 (core5_ren) | -4.41 (core5_ren) |
| 30 % | -2.41 (core5_ren) | -3.20 (core5_ren) | -3.89 (core5_ren) | -4.54 (core5_ren) | -5.14 (core5_ren) |
| 40 % | -3.21 (core5_ren) | -3.97 (core5_ren) | -4.64 (core5_ren) | -5.27 (core5_ren) | -5.87 (core5_ren) |

### streamcluster (base 80.18 C, core9_ren)

| ren \ exu | 0 % | 5 % | 10 % | 15 % | 20 % |
| --- | --- | --- | --- | --- | --- |
| 0 % | +0.00 (core9_ren) | -0.71 (core9_ren) | -1.36 (core9_ren) | -1.99 (core9_ren) | -2.61 (core9_ren) |
| 10 % | -0.64 (core9_ren) | -1.34 (core9_ren) | -1.97 (core9_ren) | -2.60 (core9_ren) | -3.22 (core9_ren) |
| 20 % | -1.28 (core9_ren) | -1.96 (core9_ren) | -2.59 (core9_ren) | -3.21 (core9_ren) | -3.80 (core9_ren) |
| 30 % | -1.91 (core9_ren) | -2.57 (core9_ren) | -3.20 (core9_ren) | -3.79 (core9_ren) | -4.39 (core9_ren) |
| 40 % | -2.54 (core9_ren) | -3.19 (core9_ren) | -3.79 (core9_ren) | -4.38 (core9_ren) | -4.97 (core9_ren) |

### swaptions (base 84.14 C, core9_ren)

| ren \ exu | 0 % | 5 % | 10 % | 15 % | 20 % |
| --- | --- | --- | --- | --- | --- |
| 0 % | +0.00 (core9_ren) | -0.98 (core9_ren) | -1.89 (core9_ren) | -2.70 (core9_ren) | -3.43 (core9_ren) |
| 10 % | -0.88 (core9_ren) | -1.84 (core9_ren) | -2.72 (core9_ren) | -3.51 (core9_ren) | -4.23 (core9_ren) |
| 20 % | -1.74 (core9_ren) | -2.69 (core9_ren) | -3.55 (core9_ren) | -4.32 (core9_ren) | -5.03 (core9_ren) |
| 30 % | -2.61 (core9_ren) | -3.54 (core9_ren) | -4.37 (core9_ren) | -5.12 (core9_ren) | -5.82 (core9_ren) |
| 40 % | -3.48 (core9_ren) | -4.38 (core9_ren) | -5.18 (core9_ren) | -5.92 (core9_ren) | -6.61 (core9_ren) |


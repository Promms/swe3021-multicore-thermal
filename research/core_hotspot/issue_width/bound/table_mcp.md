| tag | meaning | d steady peak K, 8-app mean (best) | d transient K, 8-app | d steady K, 4-app mean | chip d W (4-app) | peak block after (swaptions, bodytrack, blackscholes, freqmine) |
| --- | --- | --- | --- | --- | --- | --- |
| renG6phys | rename 6, conservative gating (ren x 0.805) | -1.20 (-1.70) | -1.39 | -1.47 | -1.78 | core9_ren, core9_ren, core9_ren, core5_ren |
| renG4phys | rename 4, conservative gating (ren x 0.610) | -2.37 (-3.39) | -2.67 | -2.91 | -3.51 | core9_ren, core9_ren, core9_ren, core5_ren |
| exuI6dyn | issue 6, McPAT exu dyn x 0.900 | -1.10 (-1.88) | -1.10 | -1.48 | -6.04 | core9_ren, core9_ren, core9_ren, core5_ren |
| exuI6full | issue 6, McPAT exu dyn + leak 0.937 + area 0.819 | -1.17 (-1.91) | -1.17 | -1.54 | -6.34 | core9_ren, core9_ren, core9_ren, core5_ren |
| exuI4dyn | issue 4, McPAT exu dyn x 0.800 | -2.08 (-3.43) | -2.09 | -2.75 | -11.33 | core9_ren, core11_ren, core9_ren, core5_ren |
| exuI4full | issue 4, McPAT exu dyn + leak 0.884 + area 0.685 | -2.27 (-3.64) | -2.29 | -2.96 | -12.04 | core9_ren, core11_ren, core11_ren, core5_ren |
| renexuRI6dyn | rename+issue 6, McPAT ren x 0.661, exu x 0.900 | -3.11 (-4.68) | -3.41 | -3.91 | -8.71 | core9_ren, core9_ren, core9_ren, core5_ren |
| renexuRI6full | rename+issue 6, McPAT dyn + leak + area (ren, exu) | -2.26 (-3.54) | -2.40 | -2.94 | -9.03 | core9_ren, core9_ren, core9_ren, core5_ren |
| renexuRI4dyn | rename+issue 4, McPAT ren x 0.418, exu x 0.800 | -5.25 (-7.91) | -5.68 | -6.65 | -15.47 | core10_mmu, core9_ren, core10_mmu, core10_lsu |
| renexuRI4full | rename+issue 4, McPAT dyn + leak + area (ren, exu) | -4.15 (-6.39) | -4.43 | -5.36 | -16.18 | core9_ren, core9_ren, core9_ren, core5_ren |
| mcpI6dyn | issue 6, McPAT literal: all 5 units dyn (incl. IFU buffer artifact) | -1.84 (-3.07) | -1.88 | -2.47 | -8.68 | core9_ren, core11_ren, core9_ren, core5_ren |
| mcpI6full | issue 6, McPAT literal: all units dyn + leak + area | -1.04 (-2.15) | -0.92 | -1.49 | -9.32 | core11_ren, core11_ren, core11_ren, core5_ren |
| mcpI4dyn | issue 4, McPAT literal: all 5 units dyn | -3.42 (-5.53) | -3.52 | -4.50 | -15.83 | core9_ren, core11_ren, core11_ren, core5_ren |
| mcpI4full | issue 4, McPAT literal: all units dyn + leak + area | -1.64 (-3.01) | -1.43 | -2.23 | -17.04 | core11_ren, core11_ren, core11_ren, core11_ren |
| mcpRI6dyn | rename+issue 6, McPAT literal all units dyn | -3.81 (-5.80) | -4.17 | -4.85 | -11.26 | core9_ren, core9_ren, core9_ren, core5_ren |
| mcpRI6full | rename+issue 6, McPAT literal all units dyn + leak + area | -2.95 (-4.66) | -3.10 | -3.86 | -11.89 | core9_ren, core9_ren, core9_ren, core5_ren |
| mcpRI4dyn | rename+issue 4, McPAT literal all units dyn | -6.22 (-9.86) | -6.78 | -8.01 | -19.90 | core9_exu, core9_exu, core10_exu, core10_lsu |
| mcpRI4full | rename+issue 4, McPAT literal all units dyn + leak + area | -5.45 (-8.37) | -5.79 | -7.03 | -21.01 | core9_ren, core9_ren, core10_exu, core5_ren |

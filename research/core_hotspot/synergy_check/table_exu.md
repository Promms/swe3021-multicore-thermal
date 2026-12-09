# exu dynamic power split

Shares of exu dynamic power (%). (a) McPAT print_level 5, team mcpat_p2, 10 evenly spaced base records per app, 16 cores summed (McPAT Execution Unit runtime dynamic). (b) Team energy model (problem2 p2_energy, the power bound.py heats with), all base records 0..n-2, by event group; model exu = McPAT exu + 1/5 of McPAT pipeline-register power + a constant P0 (0.5255 W/core).

## (a) McPAT sub-units

| app | exu W/core | int IQ | fp IQ | ROB | int RF | fp RF | int ALU | FPU | complex ALU | result bus | scheduler (IQ+fpIQ+ROB) | RF (int+fp) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blackscholes | 2.372 | 2.3 | 7.6 | 13.2 | 2.7 | 5.7 | 8.5 | 29.0 | 7.4 | 21.4 | 23.1 | 8.4 |
| bodytrack | 1.918 | 3.1 | 5.3 | 13.0 | 4.5 | 4.0 | 11.8 | 25.1 | 9.6 | 21.4 | 21.4 | 8.5 |
| canneal | 0.831 | 3.4 | 1.7 | 8.8 | 2.4 | 1.5 | 13.7 | 36.9 | 21.1 | 9.4 | 13.9 | 3.9 |
| dedup | 1.464 | 5.9 | 0.2 | 15.5 | 8.0 | 0.0 | 17.7 | 17.9 | 12.0 | 20.3 | 21.6 | 8.0 |
| fluidanimate | 1.731 | 3.5 | 4.9 | 13.8 | 4.3 | 3.0 | 12.6 | 25.2 | 10.2 | 20.4 | 22.2 | 7.3 |
| freqmine | 2.021 | 7.0 | 0.0 | 18.7 | 9.6 | 0.0 | 17.3 | 13.0 | 8.8 | 22.6 | 25.7 | 9.6 |
| streamcluster | 2.104 | 2.9 | 7.7 | 13.6 | 3.2 | 4.9 | 8.9 | 28.3 | 8.3 | 19.9 | 24.2 | 8.1 |
| swaptions | 2.431 | 4.1 | 4.7 | 15.5 | 5.8 | 3.5 | 13.0 | 20.1 | 7.4 | 23.3 | 24.3 | 9.3 |
| **mean** | | **4.0** | **4.0** | **14.0** | **5.1** | **2.8** | **12.9** | **24.4** | **10.6** | **19.8** | **22.0** | **7.9** |

## (b) Energy model event groups

| group | blackscholes | bodytrack | canneal | dedup | fluidanimate | freqmine | streamcluster | swaptions | mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| int IQ wakeup | 0.3 | 0.5 | 0.3 | 0.9 | 0.5 | 1.1 | 0.3 | 0.6 | **0.6** |
| int IQ read (issue) | 1.7 | 2.3 | 3.0 | 3.9 | 2.5 | 4.9 | 2.0 | 3.0 | **2.9** |
| int IQ write (dispatch) | 0.2 | 0.4 | 0.3 | 0.8 | 0.5 | 1.0 | 0.3 | 0.5 | **0.5** |
| fp IQ wakeup | 1.6 | 1.1 | 0.4 | 0.0 | 0.9 | 0.0 | 1.5 | 1.0 | **0.8** |
| fp IQ read (issue) | 3.5 | 2.5 | 0.8 | 0.1 | 2.4 | 0.0 | 4.6 | 2.1 | **2.0** |
| fp IQ write (dispatch) | 2.5 | 1.7 | 0.6 | 0.1 | 1.6 | 0.0 | 2.3 | 1.6 | **1.3** |
| ROB | 13.2 | 13.4 | 9.3 | 14.6 | 13.5 | 18.7 | 13.5 | 15.5 | **14.0** |
| int RF read | 1.1 | 2.0 | 1.1 | 3.2 | 1.8 | 4.0 | 1.5 | 2.4 | **2.1** |
| int RF write | 1.6 | 2.6 | 1.5 | 4.2 | 2.5 | 5.6 | 1.5 | 3.4 | **2.9** |
| fp RF read | 2.3 | 1.8 | 0.7 | 0.0 | 1.0 | 0.0 | 1.9 | 1.4 | **1.1** |
| fp RF write | 3.4 | 2.3 | 0.8 | 0.0 | 2.0 | 0.0 | 3.4 | 2.1 | **1.8** |
| int ALU | 4.8 | 7.5 | 3.4 | 10.9 | 7.5 | 13.0 | 4.3 | 9.4 | **7.6** |
| FPU | 18.0 | 11.6 | 5.5 | 0.0 | 9.8 | 0.0 | 17.1 | 9.3 | **8.9** |
| complex ALU | 0.0 | 0.5 | 0.0 | 0.0 | 0.1 | 0.2 | 0.0 | 0.2 | **0.1** |
| result bus | 21.4 | 21.9 | 9.9 | 18.8 | 20.2 | 22.6 | 20.0 | 23.3 | **19.8** |
| pipeline regs (1/5 share) | 2.2 | 2.3 | 1.1 | 2.3 | 2.2 | 3.0 | 2.2 | 2.6 | **2.2** |
| constant P0 | 22.2 | 25.6 | 61.4 | 40.2 | 31.3 | 26.0 | 23.8 | 21.6 | **31.5** |
| exu W/core | 2.370 | 2.054 | 0.856 | 1.308 | 1.680 | 2.021 | 2.210 | 2.430 | |

## (c) ren in the energy model (for item 1)

| group | blackscholes | bodytrack | canneal | dedup | fluidanimate | freqmine | streamcluster | swaptions | mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RAT read incl. DCL (int) | 23.4 | 40.3 | 47.2 | 73.6 | 46.2 | 73.0 | 31.9 | 46.6 | **47.8** |
| RAT read incl. DCL (fp) | 50.3 | 35.7 | 28.5 | 0.7 | 25.0 | 0.0 | 41.4 | 26.8 | **26.0** |
| RAT write / free list | 8.9 | 7.8 | 7.9 | 7.8 | 9.4 | 8.5 | 8.6 | 8.4 | **8.4** |
| pipeline regs (1/5 share) | 17.4 | 16.2 | 16.3 | 17.9 | 19.4 | 18.5 | 18.1 | 18.2 | **17.8** |
| ren W/core | 0.299 | 0.286 | 0.058 | 0.169 | 0.188 | 0.326 | 0.274 | 0.348 | |

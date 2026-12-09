# width_power: power-model basis for a narrower rename / issue stage (part A)

Task task_26bc8637abbe (owner's own improvement study, candidate 2 of `bound_hotspot`; not team report text). No gem5 run,
no commit, no push. Numbers: `table.md` (machine copies `ratios.json`, `summary_a.json`).

## 1. What the energy model does with width (code reading)

- `p2_energy` (model `rconv_sweep/hf/pw/energy/model.json`, built at width 8): core<i>_ren dynamic =
  `rename_reads` x 2.910e-11 J + `rename_writes` x 5.386e-12 J (+ the same for `fp_rename_*`) + `pipeline_duty_cycle` x cycles x 7.775e-11 J
  (the last term is McPAT's pipeline-register power, split 1/5 to each of ifu / ren / lsu / mmu / exu). core<i>_exu = ROB, IQ
  (`inst_window_*`, `fp_inst_window_*`), register files, ALU / FPU / MUL accesses, cdb (bypass) accesses x fixed J + P0 0.5255 W.
  No width parameter enters `predict`: a narrower stage changes power only through event counts and run length.
- McPAT inputs (`problem1/gem5_to_mcpat.py`): `decode_width` = gem5 decodeWidth, `issue_width` = `peak_issue_width` =
  `fp_issue_width` = gem5 issueWidth, `commit_width` = commitWidth; ALU / MUL / FPU counts from the FU pool (4 / 1 / 2). gem5
  renameWidth has no McPAT input.
- McPAT `core.cc` / `logic.cc` (mcpat_p2 = McPAT 1.3 + l1d-ports + return-value patches), RAM-based RAT, physical register file:
  - Renaming unit: int front RAT 2*decodeW read / decodeW write ports; **fp front RAT and fp free list use `fp_decodeW` = fp_issue_width**;
    int free list decodeW read / decodeW-1+commitW write; retire RATs commit-width ports.
  - Dependency-check logic (DCL): 3(W^2 - W) comparators, W = decodeW (`logic.cc` 162); its whole energy is charged on **every**
    RAT read (`core.cc` 2603: reads x (E_RAT_read + E_DCL)). So McPAT's DCL energy per renamed instruction grows as W^2 - W.
  - Execution unit: int IQ peak_issueW read/write/search ports, fp IQ fp_issueW ports, ROB peak_issueW write / peak_issueW read
    (`peak_commitW` is set from peak_issue_width), RF 2*peak_issueW read / peak_issueW write ports; bypass wire lengths follow the
    RF / IQ heights. ALUs counted, not width-sized.
  - Pipeline registers (`logic.cc` 365-413) scale with fetchW, decodeW, issueW, commitW.
  - Instruction buffer (IFU) read ports = peak_issue_width (so a McPAT "issue width" change also cuts IFU power, -10 / -18 %;
    gem5 issueWidth does not touch the fetch buffer: a mapping artifact).

## 2. McPAT ratios (`scripts/mcpat_vars.py`, `scripts/ratios.py`)

Five HF base records (swaptions 400, fluidanimate 100, bodytrack 360, blackscholes 570, freqmine 280; `rconv_sweep/inputs`),
each run as is and with the width inputs changed in all 16 cores (same event statistics, so a runtime-dynamic ratio is an
energy-per-event ratio). `mcpat_src/` = mcpat_p2 + one patch: env `MCPAT_DCL_W` sets the DCL comparator width without changing
any port count; without it the output is identical to mcpat_p2 (checked on all 5 records, max rel. diff 0). Spread over the 5
records is < 0.01 in every ratio below (`ratios.json` has min / max).

Width-8 values per core (mean): ren 0.326 W dynamic, 0.021 W leakage, 0.161 mm2; exu 2.322 W, 0.407 W, 2.512 mm2.
McPAT's DCL is 68 % (66-71 %) of ren dynamic at width 8 (from G<W>: 1 - s (1 - (W^2-W)/56)).

| case | what changes | ren dyn | ren leak | ren area | exu dyn | exu leak | exu area |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G6 / G4 | DCL comparators only (all arrays still 8 ports) | 0.683 / 0.464 | 1 | 1 | 1 | 1 | 1 |
| D6 / D4 | decode_width (int RAT, int free list, DCL, decode pipe regs); = width_static mcpatw | 0.669 / 0.435 | 0.973 / 0.945 | 0.877 / 0.780 | 1.000 / 0.999 | | |
| R6 / R4 | decode_width + fp_issue_width (full rename width: int + fp RAT / free list) | 0.661 / 0.418 | 0.959 / 0.918 | 0.735 / 0.526 | (0.990 / 0.979, fp IQ side effect, not used) | | |
| I6 / I4 | issue_width, peak_issue_width, fp_issue_width (= gem5 issueWidth) | (0.955 / 0.910, fp RAT side effect) | | | 0.900 / 0.800 | 0.937 / 0.884 | 0.819 / 0.685 |
| RI6 / RI4 | R + I | 0.624 / 0.345 | 0.780 / 0.560 | 0.700 / 0.456 | 0.900 / 0.799 | 0.936 / 0.882 | 0.819 / 0.685 |

exu inside (I4): RF 0.569, IQ+ROB 0.561 (int IQ 0.552, fp IQ 0.535, ROB 0.571), ALU / FPU / MUL / bypass 1.000. Attribution:
peak_issue_width drives int IQ, ROB and RF read ports (exu 0.928 / 0.856 alone), issue_width the RF access counts (0.982 / 0.964),
fp_issue_width the fp IQ (0.990 / 0.980). IFU in I6 / I4: 0.898 / 0.816 (instruction buffer ports, artifact, see 1).
Full table incl. leakage / area of every sub-structure: `ratios.txt`.

## 3. Is the McPAT ratio fair for a fixed-size chip that gates unused ports?

Fixed chip, width reduced at run time: the RAT / IQ / ROB / RF arrays keep their 8-wide cells. A multi-ported cell has one
wordline and two bitlines per port, and the drivers see a load proportional to the port count (Safi, Moshovos, Veneris,
TVLSI 18(3) 2010; ISLPED 2007): gating a port removes that port's accesses, not the per-access energy of the other ports. So
array energy per event stays at the 8-port value; area and leakage stay (ports are clock-gated, not power-gated).
What gating does remove is per-cycle logic whose amount depends on the group width: the rename DCL comparators (a k-wide group
needs only the comparators among k instructions) and the pipeline-register lanes. In McPAT the ren saving is almost all DCL:
gating only the comparators (G) gives 0.683 / 0.464, i.e. 96-97 % of the D-ratio saving and 93-95 % of the R saving. The array
part (D vs G, R vs G) is small. So for **rename** the McPAT ratio does not overstate a gated fixed chip, *within McPAT's DCL
accounting*. That accounting is pessimistic (it charges all 3(W^2-W) comparators on every RAT read; physically an instruction
in a k-group compares against its k-1 older neighbours), so a more conservative gating case scales the DCL part per renamed
instruction with (k-1)/7: `gphys` = 1 - 0.682 (1 - (k-1)/7) = 0.805 / 0.610.
For **issue** nothing in McPAT's exu is quadratic in width; the whole exu ratio is port-count array scaling. A gated fixed
chip keeps the 8-port array energy, so its per-event exu ratio is 1 (only the event count / run length changes, as in the
`model` case). The McPAT I ratio (0.900 / 0.800) describes a chip *designed* 6- / 4-wide.

Cases used below (range = conservative ... McPAT):
- `model`: ratio 1 (width only through events and time) - floor.
- `gphys` (conservative gating, rename): ren dyn x 0.805 / 0.610, leakage and area unchanged.
- `gate`: ren dyn x G (McPAT DCL accounting, gating): 0.683 / 0.464.
- `mcpatw`: width_static (D, 2 records: 0.674 / 0.443). `mcpR`: ren dyn x R 0.661 / 0.418 only.
- `full`: R dynamic + leakage + area (the narrower RAT also has a smaller block; freed area given to core rest, tile unchanged).
- issue: conservative = exu x 1 (gem5 run needed for the event / time effect); McPAT `exuI<k>dyn` exu x 0.900 / 0.800,
  `exuI<k>full` + leakage 0.937 / 0.884 + area 0.819 / 0.685.

## 4. Literature

- Safi, Moshovos, Veneris, "On the Latency and Energy of Checkpointed Superscalar Register Alias Tables", IEEE TVLSI 18(3), 2010
  (and ISLPED 2007): full-custom 130 nm RAT, base 4-way = 12 read / 4 write ports, 8-way = 24 / 8; per port one wordline + two
  bitlines, driver load proportional to the port count; RAT delay rises with issue width; read energy measured with all ports
  active. Basis for "gating keeps per-access array energy".
- Kucuk, Ergin, Ponomarev, Ghose, "Energy Efficient Register Renaming", PATMOS 2003 (LNCS 2799): -30 % RAT energy with no
  performance loss, by skipping RAT reads of sources produced inside the same rename group (intra-group dependences, i.e. the
  same comparator outputs as the DCL) and a small translation buffer (abstract; full text not read).
- Brooks, Martonosi, "Dynamic Thermal Management for High-Performance Microprocessors", HPCA 2001: decode throttling (decode
  bandwidth reduced by 2 per cycle) relies on clock gating of the unused width; microarchitectural responses (incl. decode2)
  cost 2 % performance for mildly hot and 12 % for very hot benchmarks vs 7 % / 22 % for f or V/f scaling at the same trigger.
  Wattch, which that work uses, charges an unused (clock-gated) port 10 % of its active power (cc3 style; from memory of Brooks,
  Tiwari, Martonosi ISCA 2000, not re-read here).
- Bahar, Manne, "Power and Energy Reduction via Pipeline Balancing", ISCA 2001: issue width reduced at run time (clusters gated
  in an 8-wide 21264-like core) from issue IPC; saves issue-logic and execution-unit power. Numbers not verified here (full text
  not reachable).
The published per-unit savings (RAT -30 %, gated ports at 10 % of active power) fit the `gphys` ... `gate` band for rename. No
source found that gives a circuit-level number for a narrower IQ / RF at fixed size.

## 5. width_static recomputed (`scripts/apply.sh`, `scripts/bound2.py`, `scripts/table_a.py`)

Same loop as width_static (own steady state + transient, r_convec 0.14, records 0..n-2) on the width_static per-record inputs.
`bound2.py` = width_static `bound.py` + `--dyn u=f`, `--leak u=f` (leakage table x f), `--area u=f` (block area x f, freed area to
core rest; floorplan rebuilt). All 50 runs converged (`runs.log`). Width 8 = HF base run. Results: `table.md`.

## Files

`mcpat_src/` (patched McPAT, `build.log`), `mcpat_vars/` (90 McPAT runs, `mcpat_vars.json`), `ratios.json`, `ratios.txt`,
`work/<app>_w<k>/<case>/`, `runs.log`, `summary_a.json`, `table_a_rows.md`, `table.md`, `scripts/`.

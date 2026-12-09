# width_static: fixed renameWidth 6 / 4 on every core (gem5) vs the HF base runs

Task task_55d8983683f5, second part (owner approved the gem5 runs on 2026-12-07). Goal: the real
performance cost and power change of a narrower rename stage (candidate 2 of `p2check/bound_hotspot`).
Numbers: `table.md` (machine copy `summary.json`). No commit, no push.

## Runs

| item | value |
| --- | --- |
| code | WSL worktree `~/projects/swe3021-width-static` = main 93309ba + option only (not committed): `p2_core.configure_core(core, rename_width=8)`, `p2_fs.py --rename-width N` (default 8), `run_compare.sh` env `RENAME_WIDTH`, `CMP_DIR` (output folder), `SKIP_POST=1` (stop after gem5). With nothing set the command lines are the same as main |
| gem5 | `toolchain/gem5/build/X86_P2/gem5.opt` md5 42d4d02d1c45c5b2fd5a29e44a21f1b0 (hlt patch), not rebuilt |
| configuration | team: `p2_fs.py three` (3-level, 16 O3 cores, 22 nm model), LP=1: checkpoint `ckpt/lp_three_<app>_simlarge`, warm-up / end markers from its `lp_marks.json`, policy `base` (`--lru`), records of 100k cycles, `--trace-check` |
| change | `renameWidth` = 6 or 4 in all 16 cores; fetch / decode / dispatch / issue / wb / commit stay 8. Checked in every run's `config.ini` (16 x renameWidth=k, other widths 8) |
| apps | swaptions, bodytrack, blackscholes, fluidanimate, freqmine (canneal left out: its hotspot is router9) |
| queue | `scripts/queue.sh` (systemd user unit `p2-width-static`), at most 5 at once (about 4.6 GB each), width 4 first, width 6 in the freed slots; `queue.log` |
| restart | first launch 2026-12-07 23:29 was lost: the WSL distro was terminated at 23:43 (idle termination after the last wsl.exe client exited; no OOM in dmesg), killing the user units in warm-up. Relaunched 2026-12-08 01:41 with a detached `wsl.exe -- sleep 86400` (Windows Start-Process, hidden) holding the distro open. Old queue log: `aborted_0743/` |
| outputs | `runs_w<k>/<app>_base/` (gem5 output: stats.txt.gz, power.txt.gz, phases.json, config.ini/json), `runs_w<k>/<app>_base.log` |

## Width-8 reference

The HF base LP runs (`rconv_sweep/stage/<app>_base`, revision in `rconv_sweep/README.md`), not rerun here:
- same checkpoints and markers: local `ckpt/lp_three_<app>_simlarge/*` (incl. `lp_marks.json`) md5 = HF `MD5SUMS` for all 5 apps;
- HF README: those base runs use gem5 with the `hlt` patch and main's APIC-timer fix (the APIC fix only matters with FG-DVFS, not in `base`); the `m_hitRank` stats-only patch of some HF builds does not change simulation;
- check after the runs: committed instructions between the markers (table "d insts %"); the markers fix the app work, kernel instructions may differ slightly.

Result of the check (`scripts/activity.py` on power.txt.gz, records 0..n-2):

| app | run | insts G | quiesce (hlt) share of core cycles | mean busy cores | per-core insts min / max (M) |
| --- | --- | --- | --- | --- | --- |
| swaptions | HF w8 / w4 | 1.5354 / 1.5348 | 0.053 / 0.052 | 15.22 / 15.25 | 22.4-100.9 / 24.8-100.7 |
| blackscholes | HF w8 / w4 | 1.6950 / 1.6956 | 0.066 / 0.066 | 15.00 / 15.00 | 0.1-113.1 / 0.1-113.1 |
| freqmine | HF w8 / w4 | 1.0038 / 1.0025 | 0 / 0 | 16 / 16 | 55.3-66.2 / 56.3-65.7 |
| bodytrack | HF w8 / w4 | 1.0471 / 1.0473 | 0.441 / 0.435 | 11.16 / 11.23 | 0.0-71.6 / 0.0-71.5 |
| fluidanimate | HF w8 / HF waffle / w4 | 1.0775 / 1.0783 / 1.0724 | **0.637 / 0.742 / 0.187** | 9.81 / 9.31 / 13.49 | **0.1-110.6 / 0.1-114.9 / 58.6-76.9** |
| fluidanimate | w6 | 1.0773 | 0.431 | 11.21 | 0.1-96.1 |

| fluidanimate | own w8 (this folder) | 1.0775 | 0.637 | 9.81 | 0.1-110.6 |

Four apps run the same way at every width (same work split, same halt share). fluidanimate does not: in
the HF base one core commits only 0.1 M instructions and cores are halted 64 % of the time, in the width-4
run every core commits 59-77 M and halts 19 % (24.8 % fewer cycles), width 6 is in between (43 %, 11.8 %
fewer cycles). To tell a setup difference from a width effect, fluidanimate width 8 was rerun here
(`scripts/w8_fluid.sh`, unit `p2-width-w8fluid`, same command as main, started when a slot freed): it
reproduces the HF base exactly (111,194,858 cycles marker to marker, same instruction count, halt share
and per-core split; steady peak 72.30 C). So the HF base runs are a valid width-8 reference (same
checkpoint, markers and gem5, deterministic), and the fluidanimate change is caused by the width, but not
as a rename-throughput cost: the timing change sends the guest OS down a different thread-placement path
(which core gets which thread / sleeps), which changes the run length by -12 % / -25 % and the power by
+5 to +18 W. fluidanimate is therefore listed but left out of the means. The same sensitivity could
affect any fluidanimate comparison (e.g. the team's bdl2 / cb2l2d cycle numbers); not checked here.

## Post-processing (`scripts/post.sh`, watcher unit `p2-width-post`; `scripts/table.py`)

Per finished run: staging (`stage/<app>_w<k>`, the run's own config.json), per-record McPAT inputs
(`rconv_sweep/scripts/lazy.py make_inputs`, same as `p2_energy.interval_inputs`, energy model
`rconv_sweep/hf/pw/energy` = `pw/energy`), then `scripts/bound.py` (copy of `bound_hotspot/scripts/bound.py`:
the `p2_thermal.run` loop, own steady state + transient from it, r_convec 0.14, records 0..n-2) in two
variants. Width 8 = the same loop on the HF run (`bound_hotspot/work/<app>_base/base`, identical to
`rconv_sweep` at r 0.14).

- `model`: the per-event energy model as built. 
- `mcpatw`: core<i>_ren dynamic power x the McPAT ratio below (`--cut-ren 1 - ratio`).

### Power-model limit: rename width is not an input of the energy model

The per-event model (`p2_energy`, `pw/energy/model.json`) was fitted from McPAT runs at one configuration
(decode_width 8). Its ren output is `rename_reads`, `rename_writes`, `fp_rename_*` x a fixed energy per event
plus a pipeline-duty term; `p2_mcpat.convert` writes no rename width (McPAT has none: its renaming unit is
sized by `decode_width`, which follows gem5 `decodeWidth`, 8 here). So in `model` a narrower rename changes
power only through event counts and run length, not the energy per event.

Estimate (`scripts/mcpat_width.py`, McPAT only): two HF team per-record McPAT inputs (fluidanimate base
record 100, swaptions base record 400) run with `decode_width` 8 / 6 / 4 in all cores, nothing else changed
(`mcpat_width/`). Renaming Unit (16 cores):

| decode_width | runtime dynamic (fluidanimate / swaptions) | ratio to 8 | leakage ratio | area ratio |
| --- | --- | --- | --- | --- |
| 8 | 4.766 / 5.459 W | 1 | 1 | 1 |
| 6 | 3.231 / 3.656 W | 0.678 / 0.670 (mean 0.674) | 0.973 | 0.877 |
| 4 | 2.144 / 2.380 W | 0.450 / 0.436 (mean 0.443) | 0.945 | 0.780 |

`mcpatw` applies the mean dynamic ratio to every record's ren dynamic power. Not applied: the leakage
ratio (McPAT ren leakage is 0.33 W per chip in these inputs, so the change is < 0.02 W), the smaller area (floorplan kept),
and McPAT's decoder change (IFU dynamic changes by < 0.3 %, and gem5 decode width stays 8 anyway).
The McPAT ratio is McPAT's port-count scaling of the RAT, not a measured circuit.

## Comparison rows

Team fluidanimate results (given in the task: bdl2 cycles +0.01 %, peak -1.0 K; cb2l2d cycles +7.72 %, peak -2.4 K)
and the bound (`bound_hotspot`: ren dynamic -50 % on all cores, steady peak -2.91 K mean over 8 apps, no IPC
change modelled) are listed next to the width runs; "cycle % per K" = cycle increase per 1 K of steady-peak decrease.

## Files

- `table.md`, `summary.json`: results. `queue.log`, `post.log`: run logs.
- `scripts/`: `queue.sh`, `post.sh`, `bound.py`, `mcpat_width.py`, `table.py`.
- `mcpat_width/`: McPAT inputs / logs / `mcpat_width.json`.
- `stage/`, `inputs/`, `work/`: post-processing (work/<app>_w<k>/<tag>/bound_<tag>.json).

# issue_width: narrower issue (exu hotspot) on the hot cores - bound and gem5 plan (part B)

Task task_26bc8637abbe. No gem5 launched (waiting for the owner's approval). No commit, no push.

## B1. Bound (no gem5; `bound/`)

Same loop and inputs as `bound_hotspot` (HF team runs, 8 apps x base / waffle, r_convec 0.14, records 0..n-2), unchanged
`bound_hotspot/scripts/bound.py`. New here: rename + exu cut together at 10 / 25 % (`bound/jobs_renexu.txt`); exu 10/25/50 %,
ren 10/25/50 % and ren+exu 50 % are the bound_hotspot runs (reused, not rerun). `bound/table.md` (`table_b1.py`), all converged.

| dynamic cut (all 16 cores) | base: d steady peak K, 8-app mean (best) | 4-app mean | waffle 8-app |
| --- | --- | --- | --- |
| ren 10 / 25 / 50 % | -0.62 / -1.53 / -2.91 | -0.76 / -1.88 / -3.67 | -0.56 / -1.39 / -2.65 |
| exu 10 / 25 / 50 % | -1.10 / -2.54 / -4.75 | -1.49 / -3.34 / -6.09 | -0.98 / -2.32 / -4.39 |
| ren + exu 10 / 25 / 50 % | -1.71 / -4.02 / -7.60 | -2.21 / -5.12 / -9.53 | -1.54 / -3.70 / -7.10 |

The exu cut cools the hot block (still core<i>_ren in most apps) through lateral heat flow: exu (2.5 mm2) sits next to ren
(0.16 mm2) and carries ~7x its dynamic power. Per watt saved the ren cut is ~5x more effective (ren 50 %: -2.91 K for 1.95 W
chip; exu 10 %: -1.10 K for 2.99 W).

### McPAT-ratio estimate on the width-8 runs (no cycle change; `bound/table_mcp.md`, `width_power/scripts/bound2.py`)

Ratios from `width_power` (McPAT issue_width = peak_issue_width = fp_issue_width = k). Conservative (gated fixed chip) for issue
is exu x 1 = no change without gem5 (see width_power README 3).

| case | d steady peak K, 8-app (4-app) | chip d W (4-app) |
| --- | --- | --- |
| issue 6, exu dyn x 0.900 / + leak + area | -1.10 (-1.48) / -1.17 (-1.54) | -6.0 / -6.3 |
| issue 4, exu dyn x 0.800 / + leak + area | -2.08 (-2.75) / -2.27 (-2.96) | -11.3 / -12.0 |
| rename+issue 6, ren 0.661 exu 0.900 / + leak + area | -3.11 (-3.91) / -2.26 (-2.94) | -8.7 / -9.0 |
| rename+issue 4, ren 0.418 exu 0.800 / + leak + area | -5.25 (-6.65) / -4.15 (-5.36) | -15.5 / -16.2 |
| rename 6 / 4 conservative gating (ren 0.805 / 0.610) | -1.20 (-1.47) / -2.37 (-2.91) | -1.8 / -3.5 |
| (McPAT literal, all core units incl. IFU buffer artifact) issue 6 / 4 dyn | -1.84 / -3.42 | |

### IPC pressure (from existing gem5 stats, `numIssuedDist`, all cores)

Share of cycles issuing more than 6 / 4: 0.07-0.76 % / 5.2-10.8 %; pessimistic excess (instructions above the cap / all issued):
width 6 0.04-0.47 %, width 4 3.0-6.9 % (runs_w6 of width_static for 5 apps, runs_w8 fluidanimate; rename 6 already caps those
runs a little). So issueWidth 6 should cost < 0.5 % cycles and also change exu power by very little unless the McPAT ratio is
believed; issueWidth 4 is where both the cost and the gain are.

## B2. gem5 plan (NOT run)

Code: worktree `~/projects/swe3021-width-static` (not committed): `p2_core.configure_core(core, rename_width=8, issue_width=8)`,
`p2_fs.py --issue-width N` (default 8), `run_compare.sh` env `ISSUE_WIDTH` (unset = unchanged command line). Checked with
`DRY=echo`: `--rename-width 4 --issue-width 4` reach p2_fs. gem5 binary unchanged (md5 42d4d02d...).

Configurations (team setup as width_static: `three`, LP=1 checkpoints + markers, base policy, 100k-cycle records, --trace-check):

| id | renameWidth | issueWidth | apps | runs |
| --- | --- | --- | --- | --- |
| I4 | 8 | 4 | swaptions, bodytrack, blackscholes, freqmine | 4 |
| RI4 | 4 | 4 | same | 4 |
| I6 | 8 | 6 | same | 4 |
| RI6 | 6 | 6 | same | 4 |

fluidanimate left out (thread split changes with the core timing, width_static README). Width 8 = HF base runs; rename-only 6 / 4
= width_static runs, so RI - R isolates the issue part.

Time (width_static, 5 at once on PC1): blackscholes 5.7 h, swaptions 4.7 h, freqmine 3.4 h, bodytrack 3.3 h; 4.1-4.6 GB each
(5 at once ~22 GB of 25 GB). Per configuration ~17 run-hours; all 16 runs ~68 run-hours = **~14-16 h wall** with 5 slots;
priority order I4, RI4 (8 runs, ~7-8 h), then I6, RI6 (another ~7-8 h). A 12-run option (drop I6, expected ~0 effect) saves ~3.5 h.
Queue: copy of width_static `queue.sh` (systemd user unit, at most 5, longest first), Windows keepalive (`wsl.exe -- sleep`)
during the runs, stopped at the end. Post: width_static `post.sh` flow (stage, per-record inputs, bound2.py) in cases
`model`, conservative (ren x gphys for renameWidth < 8, exu x 1), McPAT dyn (ren R, exu I), McPAT full (+ leak + area).
Outputs: `issue_width/runs_<id>/`, `issue_width/work/`, nothing overwritten.

## B3. gem5 runs I4 / RI4 (owner approved 2026-12-09; task task_37c22592b3e0)

Only the 8 approved runs: I4 (issueWidth 4, rename 8) and RI4 (rename 4 + issue 4) x swaptions, bodytrack, blackscholes,
freqmine; other widths 8, `three`, LP=1 checkpoints + markers, base, gem5 md5 42d4d02d (not rebuilt), worktree
`swe3021-width-static` (not committed). Queue `scripts/queue.sh` (unit `p2-issue-width`, 5 at once), 2026-12-09 05:06 - 12:50,
all rc=0, 3.0-5.9 h, 4.1-4.3 GB each; keepalive `wsl.exe -d Ubuntu-24.04 -- sleep 86400` (Windows, hidden), stopped at the end.
Every `config.ini`: 16 x issueWidth=4, renameWidth 8 (I4) / 4 (RI4), other widths 8. Committed instructions within 0.01 % of
width 8 (freqmine RI4 -0.087 %, same as R4).

Post (`scripts/post.sh`, unit `p2-issue-post`; `scripts/bound2.py` = width_power copy; `scripts/table_runs.py` -> `table_runs.md`,
`summary_runs.json`). Cases: model; cons (ren x 0.610 if rename 4, exu x 1); gate (ren x 0.464, exu x 1); mcpR (ren x 0.418 if
rename 4, exu x 0.800); full (mcpR + leakage ren 0.918 / exu 0.884 + area ren 0.526 / exu 0.685). For I4 cons = gate = model.
Width 8 = HF base runs, R4 = width_static w4 (+ width_power cases).

**Power-input fix (issue width only).** `problem1/gem5_to_mcpat.py` 227 sets `pipeline_duty_cycle = ops / (cycles x issueWidth)`;
the per-event model (fitted at width 8) charges width-8 pipeline-register energy per duty x cycle on ifu/ren/lsu/mmu/exu, so
issueWidth 4 doubled that term (first freqmine RI4 pass: +8.5 W chip vs R4 with event counts within 1 %; log kept as
`post_dutyartifact.log`). The stage now uses a copy of config.json with issueWidth 8 (power inputs only); the width effect on
energy per event enters only through the cases, as in the width_power ratio runs (which also keep the width-8 duty).
Anyone feeding narrow-issue gem5 runs to `p2_energy` without this hits the same artifact.

Result (4-app means, steady peak, `table_runs.md`):

| config | cycles % | model K | cons K | gate K | McPAT dyn K | McPAT full K | cycle %/K (cons / gate / McPAT dyn) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R4 (width_static) | +4.09 | -1.30 | -4.00 | -4.84 | -4.96 | -3.64 | 1.02 / 0.85 / 0.82 |
| I4 | +0.36 | -0.06 | -0.06 | -0.06 | -2.79 | -3.00 | - / - / 0.13 |
| RI4 | +4.14 | -1.33 | -4.02 | -4.85 | -7.43 | -6.22 | 1.03 / 0.85 / 0.56 |
| RI4 - R4 | +0.05 | -0.03 | -0.03 | -0.02 | -2.47 | -2.58 | |
| team cb2l2d fluidanimate | +7.72 | -2.4 | | | | | 3.22 |

Issue 4 costs almost nothing (I4 +0.36 %: bodytrack +1.29, freqmine +0.16, others 0; on top of rename 4 +0.03..+0.08 %), and
in gem5 it changes event counts so little that a gated fixed chip gains ~0 K. Its whole temperature effect is the McPAT
exu ratio of a chip *designed* 4-wide (-2.5 to -3.0 K, exu -8 to -10 W), not a run-time gating knob. Hot block: stays
core<i>_ren except where ren is cut hard (gate / McPAT R4, RI4: core10_mmu / core10_lsu / core10_exu).

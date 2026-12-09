# bound_hotspot: upper bounds of two core-hotspot ideas (post-processing only)

Task task_55d8983683f5 (owner's own improvement study, not team report text). No gem5 run, build, commit or push.
Question: how much can (1) thread-to-tile mapping and (2) a narrower / lower-power rename (and exu) on the
hot cores lower the core hotspot (core<i>_ren, `results/EXPERIMENTS.md` 6-7), as an upper bound from the
existing power records. Numbers: `table.md` (machine copy `summary.json`).

## Inputs

| item | value |
| --- | --- |
| runs | HF team runs (3-level, 22 nm, 8 apps x base/waffle), as staged by `p2check/rconv_sweep` (`stage/`, per-record McPAT inputs `inputs/`, energy model `hf/pw/energy`; see its README for revision and md5) |
| config | `configs/power_thermal_p2.json` of the WSL repo (main 93309ba), r_convec 0.14 (largest value where all 16 runs converge; 0.15 runs away for 4 runs) |
| records | `--dumps 0-$((n-2))` (last, shorter record left out), as the team method |
| reference check | `scripts/bound.py` with no change reproduces the `rconv_sweep` r 0.14 steady peaks (e.g. freqmine base 356.696 K = 83.55 C, steady peak and area mean of all 16 runs identical to `rconv_sweep/summary.json` at r 0.14) |
| IPC estimate | `p2check/cmp_paper16c/*/stats.txt.gz` (paper configuration, 5 apps); the HF runs have no per-cycle histograms in `power.txt.gz` and `stats.txt.gz` was not fetched |

## Thermal loop (`scripts/bound.py`)

Same loop as `rconv_sweep/scripts/sweep.py` = `p2_thermal.run`: per-record power at the current record
temperatures (dynamic + leakage from the table, WaFFLe FG-DVFS mix and gated ways as in the team code) ->
HotSpot steady state at the average power -> transient over all records from that steady state -> new
record temperatures; start 350 K; stop when no block of any record changes by 0.02 K or more (no tail).
All 380 runs (16 reference + 364 variants) converged (`runs.log`).

Reported per run (`work/<app>_<pol>/<tag>/bound_<tag>.json`):
- steady peak / area mean: the own steady state at the last pass (team approach A);
- transient peak: hottest block over all records of the last pass's transient (from that steady state);
  transient area mean: mean over records of the area-weighted mean.

The change is applied to the per-record **dynamic** power before leakage is added; leakage follows only
through the block temperature (the leakage table is the same for every tile, checked in the script).

## Candidate 1: thread-to-tile mapping

`--perm` / `--perm-file`: the thread on core i runs on tile perm[i]; its 7 core blocks' dynamic power
(core<i>_l2 .. core<i>_rest, private L2 included) and its WaFFLe FG-DVFS share move with it. LLC banks,
routers and mc stay (address interleaving, not thread-owned).

Choosing permutations (`scripts/search.py`):
- Linear model: HotSpot's block model is linear, so steady T = T_amb + R P. R (145 x 145) from one HotSpot
  steady run per block with 1 W (`work/R/R.json`); R P_avg reproduces the base steady states to 1e-8 K.
  Model of a mapping: moved per-thread average core dynamic + core leakage at the model temperature
  (fixed point), LLC / router / mc fixed at the base run's average. The model's base peak is within 0.05 K
  of the full loop for base runs (waffle up to 0.6 K, FG leakage mix ignored); it is used only to choose,
  every chosen mapping is then run through `bound.py`.
- (a) static: threads ranked by mean core dynamic power, tiles ranked by their hottest core block when every
  tile runs the mean thread; hottest thread -> coolest tile.
- (b) search: best of three local searches (pairwise swap until no swap lowers the model steady peak),
  started from (a), from a greedy placement (threads in falling power, each to the tile that gives the lowest
  peak so far) and from the identity.
- (c) dynamic: (b) redone for every window of 50 records (5M cycles) and 10 records (1M cycles) on that
  window's mean dynamic power; the mapping changes at window edges. **Migration cost is 0** (no cache warm-up,
  no context-switch time or energy), and the choice uses the window's own future power (oracle).

## Candidate 2: lower rename / exu power on hot cores

`--cut-ren X` / `--cut-exu X`: core<t>_ren / core<t>_exu dynamic power x (1 - X) in every record,
X = 10, 25, 50 %. Tiles: `all` (16) or `thr` (tiles whose hottest core block in the run's own base steady
state is within 2 K of that peak; with this app set it selects 13-16 tiles in 6 of 8 apps, so `thr05`
(within 0.5 K) was added for X = 50 %). Only the ren / exu dynamic power changes: no change in the other
blocks' activity, no IPC change (a narrower rename would also lower IPC, stretch the run and change every
block's power; not modelled), no leakage change except through temperature.

Core-wide comparison: `--spread` removes the same watts per tile and record from all 7 core blocks in
proportion to their dynamic power (a core-wide V/f cut with the same dynamic saving, voltage-driven
leakage reduction not included). `table.md` also gives the frequency at which a whole-chip V/f cut would
save the same dynamic power (linear in dynamic ratio between the P2 points 3000 MHz / 1.12 V and
2250 MHz / 0.97 V).

IPC cost (`scripts/ipc_est.py`, estimate only): gem5 O3 has no per-cycle rename histogram, so
`commit.numCommittedDist` stands in for rename, `numIssuedDist` for issue, `fetch.nisnDist` for fetch;
summed over all cores and stats dumps of each cmp_paper16c run. For width k: share of cycles above k, and
the excess share sum max(0, n - k) c_n / sum n c_n, a pessimistic first-order loss (buffers absorb part of
it; the real loss is between 0 and that value). The paper configuration's FU pool (2/1/1/1) already caps
issue at 5-6 per cycle; the team configuration's FU pool is wider, so its issue numbers would be larger.

## Files

- `table.md`: reference temperatures and core-power spread, candidate 1 and 2 summaries and per-app rows, IPC estimate.
- `summary.json`: per (app, policy, variant) metrics.
- `runs.log`: every bound.py run (pass count, time, memory). `jobs_*.txt`: the job lists.
- `perms/`: chosen permutations (static / search: model prediction; win: perm per record).
- `ipc/`: histogram sums per cmp_paper16c run.
- `work/<app>_<pol>/<tag>/`: bound.py output (`bound_<tag>.json`, per-pass history, steady and transient
  per-block maxima, average block power). `work/R/R.json`: response matrix.
- `scripts/`: `bound.py` (loop), `runs.sh` (driver), `search.py` (R, mapping search), `gen_cut.py`
  (candidate-2 jobs), `summ.py`, `make_table.py`, `ipc_est.py`.

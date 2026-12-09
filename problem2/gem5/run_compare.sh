#!/bin/bash
# Problem 2 comparison runs on heavy workloads (plan step 7).
# Each argument is APP:POLICY; all given runs start at once (WSL memory: about
# 4.6 GB each). POLICY: none, p1, p2, gdvfs, gdp1 (= GDVFS + P1), gdp2, and for
# WaFFLe (plan step 8) base (no technique), ws (way shutdown), fgdvfs, waffle
# (both). The WaFFLe runs use LRU caches ([WF] Table 1) and their own start
# state $P/start_base/APP.steady (the base run's steady state).
# Per run: O3 warm-up 50M cycles, then 20 x T = 5M cycles with 0.1M-cycle power
# records. P1/P2 move blocks (--migrate) and hold every request to a bank
# while it turns off (--hold-requests, GDP 4.1.1). GDVFS uses the threshold below and
# the workload's start state for its online temperatures.
# Every record also goes to stats.txt.gz with all counters (stalls, migration,
# NoC latency, ...), so the run answers later questions without a rerun.
# After gem5: policy decision replay (P1/P2), temperatures by the explicit
# stepping from the workload's start state ($P/start/APP.steady: steady state
# at the vanilla run's average power, shared by every policy), and a summary.
# DRY=echo prints the gem5 command lines into the logs instead of running.
# LP=1: LoopPoint window runs instead. Checkpoint ckpt/lp_three_APP_simlarge,
# warm-up and measurement end at the loop-branch markers of its lp_marks.json
# (lp_marks.py), so every policy does the same work; outputs in cmp_lp/. One
# start state per workload for every policy, start_lp/APP.steady: made here
# from the APP:waffle run of the same call when missing (as start_waffle/),
# else start_waffle/APP.steady stands in (ROI-start window; note printed). The
# last power record ends at the end marker and is shorter, so the thermal
# replay leaves it out; the summary gives the measured cycles (marker to marker).
#   LP=1 bash run_compare.sh bodytrack:base bodytrack:waffle
#
# Run (WSL): bash run_compare.sh bodytrack:none fluidanimate:none
set -u
TOOL_ROOT="${TOOL_ROOT:-$HOME/projects/swe3021-toolchain}"
P=$TOOL_ROOT/p2check
GEM5=$TOOL_ROOT/gem5
HERE="$(cd "$(dirname "$0")" && pwd)"
PROJ="$(cd "$HERE/../.." && pwd)"
CYCLE=333                       # ticks per 3 GHz cycle
WARMUP=$((50000000 * CYCLE))
MEASURE=$((20 * 5000000 * CYCLE))
THRESHOLD=74.5                  # GDVFS, Celsius (plan section 3, decided 2026-11-27 for the split-core model, r_convec 0.15)
LP=${LP:-0}
C=$P/cmp; S=start
[ "$LP" = 1 ] && { C=$P/cmp_lp; S=start_lp; }
# RENAME_WIDTH=n: renameWidth of every core (default: unset = 8, unchanged).
# CMP_DIR: output folder instead of cmp/ or cmp_lp/. SKIP_POST=1: stop after gem5.
C=${CMP_DIR:-$C}
RW=""; [ -n "${RENAME_WIDTH:-}" ] && RW="--rename-width $RENAME_WIDTH"
# ISSUE_WIDTH=n: issueWidth of every core (default: unset = 8, unchanged).
[ -n "${ISSUE_WIDTH:-}" ] && RW="$RW --issue-width $ISSUE_WIDTH"
mkdir -p $C

for run in "$@"; do
  app=${run%%:*}; pol=${run##*:}
  out=$C/${app}_${pol}
  [ -e $out ] && { echo "$out exists, not overwriting"; exit 1; }
  st=$P/$S/${app}.steady
  [ "$LP" = 1 ] && [ ! -f $st ] && st=$P/start_waffle/${app}.steady
  gd="--gdvfs $THRESHOLD --thermal-start $st"
  if [ "$LP" = 1 ]; then
    ck=$P/ckpt/lp_three_${app}_simlarge
    timing=$(python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print('--warmup-marker', d['warmup_marker'], '--end-marker', d['end_marker'])" $ck/lp_marks.json) \
      || { echo "no markers: $ck/lp_marks.json (team_lpmark.sh mark $app)"; exit 1; }
  else
    ck=$P/ckpt/three_${app}_simlarge; timing="--warmup $WARMUP --measure $MEASURE"
  fi
  case $pol in
    none) extra="" ;;
    p1|p2) extra="--policy $pol --migrate --hold-requests" ;;
    gdvfs) extra="$gd" ;;
    gdp1|gdp2) extra="--policy p${pol#gdp} --migrate --hold-requests $gd" ;;
    base) extra="--lru" ;;
    ws) extra="--lru --ways" ;;
    fgdvfs) extra="--lru --fg-dvfs" ;;
    waffle) extra="--lru --ways --fg-dvfs" ;;
    *) echo "unknown policy $pol"; exit 1 ;;
  esac
  (cd $GEM5 && /usr/bin/time -f "%e s %M KB" ${DRY:-} build/X86_P2/gem5.opt -d $out --stats-file=stats.txt.gz "$HERE/p2_fs.py" three restore \
     --workload $app --size simlarge --checkpoint $ck \
     $timing --interval 5000000 --trace 100000 --trace-check $extra $RW \
     > $C/${app}_${pol}.log 2>&1; echo "rc=$?" >> $C/${app}_${pol}.log) &
done
wait
[ "${SKIP_POST:-0}" = 1 ] && exit 0

cd "$PROJ"
if [ "$LP" = 1 ]; then
  # start_lp/APP.steady: steady state at the average power of the APP:waffle run
  # (full records only), shared by every policy of APP.
  for run in "$@"; do
    app=${run%%:*}; pol=${run##*:}
    st=$P/start_lp/${app}.steady; out=$C/${app}_waffle
    [ "$pol" = waffle ] && [ ! -f $st ] && [ -f $out/power.txt.gz ] || continue
    n=$(zcat $out/power.txt.gz | grep -c Begin)
    if python3 -m problem2.p2_thermal run $out $C/st_${app} --dumps 0-$((n - 2)) > $C/st_${app}.log 2>&1; then
      mkdir -p $P/start_lp && cp $C/st_${app}/start.steady $st && echo "== start state $st (from ${app}_waffle)"
    else
      echo "== start state for $app failed: $(tail -1 $C/st_${app}.log)"
    fi
  done
fi
for run in "$@"; do
  app=${run%%:*}; pol=${run##*:}
  out=$C/${app}_${pol}; log=$C/${app}_${pol}.log
  echo "== $app $pol: gem5 $(grep '^rc=' $log) errors=$(grep -c 'panic\|fatal\|Traceback' $log) $(grep ' KB$' $log)"
  case $pol in p1|gdp1) rp=p1 ;; p2|gdp2) rp=p2 ;; *) rp="" ;; esac
  [ -n "$rp" ] && python3 "$HERE/policy_replay.py" $out $rp | tail -2
  if [ "$LP" = 1 ]; then
    start=$P/start_lp/${app}.steady
    [ -f $start ] || { start=$P/start_waffle/${app}.steady; echo "   (no start_lp/${app}.steady: start_waffle stands in)"; }
    last=2      # the record cut at the end marker is shorter: left out of the thermal replay
    python3 -c "import json,sys; e={x['event']: x['sim_tick'] for x in json.load(open(sys.argv[1]))}; print('   measured cycles (warm-up marker to end marker): %d' % ((e['marker_end'] - e['warmup_end']) // 333))" $out/phases.json 2>/dev/null
  else
    start=$P/$S/${app}.steady
    case $pol in base|ws|fgdvfs|waffle) start=$P/${S}_base/${app}.steady ;; esac
    last=1
  fi
  [ -f $out/waffle.json ] && python3 "$HERE/waffle_replay.py" $out | tail -3
  n=$(zcat $out/power.txt.gz | grep -c Begin)
  python3 -m problem2.p2_thermal replay $out $C/th_${app}_${pol} \
    --start $start --dumps 0-$((n - last)) > $C/th_${app}_${pol}.log 2>&1 \
    || { echo "thermal failed: $(tail -1 $C/th_${app}_${pol}.log)"; continue; }
  python3 - $out $C/th_${app}_${pol} <<'EOF'
import json, sys
from pathlib import Path
from problem2.p2_mcpat import parse_dumps
from problem2.p2_thermal import TOOLS
out, th = Path(sys.argv[1]), Path(sys.argv[2])
d, _ = parse_dumps(out / 'power.txt.gz')
meta = json.load(open(out / 'trace.json'))
steps = meta['interval_cycles'] // meta['trace_cycles']
t = json.load(open(th / 'thermal.json'))
A = json.load(open(TOOLS / 'p2check/pw/energy/leakage/leakage.json'))['area_mm2']
names, W, T = t['blocks'], t['power_w'], t['temperature_k']
core = [i for i, b in enumerate(names) if b.startswith('core')]
llc = [i for i, b in enumerate(names) if b.startswith('llc')]
area = sum(A[b] for b in names)
ipc = []
for k in range(len(d) // steps):
    rec = d[k * steps:(k + 1) * steps]
    ins = sum(r.get(f'board.processor.cores{c}.core.commitStats0.numInsts', 0) for r in rec for c in range(16))
    ipc.append(ins / (steps * meta['trace_cycles']))   # per elapsed cycle, as the policy
pol = out / 'policy.json'
off = [e['states'].count(2) for e in json.load(open(pol))] if pol.exists() else []
print(f"records {len(T)}, sysIPC per T {[round(x, 2) for x in ipc]}")
if off:
    print(f"off banks per T {off}")
if (out / 'gdvfs.json').exists():
    lv = t['levels']
    print(f"GDVFS low core-records {100 * sum(map(sum, lv)) / (16 * len(lv)):.0f}%, per T "
          f"{[round(100 * sum(map(sum, lv[k * steps:(k + 1) * steps])) / (16 * steps)) for k in range(len(lv) // steps)]}")
print(f"insts total {sum(r.get(f'board.processor.cores{c}.core.commitStats0.numInsts', 0) for r in d for c in range(16)) / 1e9:.3f} G, "
      f"chip {sum(map(sum, W)) / len(W):.1f} W, LLC {sum(sum(r[i] for i in llc) for r in W) / len(W):.2f} W, "
      f"area-avg {sum(sum(r[i] * A[b] for i, b in enumerate(names)) / area for r in T) / len(T) - 273.15:.2f} C, "
      f"core max {max(max(r[i] for i in core) for r in T) - 273.15:.2f} C, "
      f"LLC max {max(max(r[i] for i in llc) for r in T) - 273.15:.2f} C")
EOF
done

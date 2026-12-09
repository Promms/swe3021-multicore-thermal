# Post-processing of each finished issue-width run (watcher; systemd user unit p2-issue-post).
# Per run runs_<id>/<app>_base with rc=0 (id = I4, RI4):
#  1. stage/<app>_<id>/: links to power.txt.gz, phases.json, trace.json, config.json (the run own) + nrecords
#  2. per-record McPAT inputs (rconv_sweep/scripts/lazy.py make_inputs, as width_static)
#  3. scripts/bound2.py (= width_power bound2.py: own steady state + transient, r 0.14, records 0..n-2), cases:
#     model : per-event model as built (width only through events / time)          [= cons = gate for I4]
#     cons  : RI4 only, ren dyn x gphys4 0.6100 (gating, physical DCL count), exu x 1
#     gate  : RI4 only, ren dyn x G4 0.4638 (gating, McPAT DCL accounting), exu x 1
#     mcpR  : McPAT dynamic: ren x R4 0.4184 (RI4 only), exu x I4 0.8005
#     full  : mcpR + leakage (ren 0.9184, exu 0.8840) + area (ren 0.5263, exu 0.6852), freed area to core rest
#  ratios: width_power/ratios.json (means over 5 records).
set -u
P=~/projects/swe3021-toolchain/p2check; W=$P/issue_width; R=$P/rconv_sweep
source ~/projects/swe3021-toolchain/venv/bin/activate
unset P2_POWER_CONFIG
cd ~/projects/swe3021-multicore-thermal
specs() { case $1 in
  I4) printf "%s\n" "model" "mcpR --dyn exu=0.8005" "full --dyn exu=0.8005 --leak exu=0.8840 --area exu=0.6852" ;;
  RI4) printf "%s\n" "model" "cons --dyn ren=0.6100" "gate --dyn ren=0.4638" "mcpR --dyn ren=0.4184,exu=0.8005" \
        "full --dyn ren=0.4184,exu=0.8005 --leak ren=0.9184,exu=0.8840 --area ren=0.5263,exu=0.6852" ;;
  esac; }
post() { id=$1; a=$2; O=$W/runs_$id/${a}_base; S=$W/stage/${a}_$id; I=$W/inputs/${a}_$id
  mkdir -p $S $I
  for f in power.txt.gz phases.json trace.json; do ln -sfn $O/$f $S/$f; done
  # config.json for the power inputs: issueWidth 4 -> 8. gem5_to_mcpat sets pipeline_duty_cycle = ops / (cycles x issueWidth);
  # the per-event model (fitted at width 8) charges width-8 pipeline-register energy per duty x cycle, so width 4 would
  # double that term on ifu/ren/lsu/mmu/exu (mapping artifact; McPAT would also halve the registers). The width effect
  # on energy per event enters only through the cases (mcpR / full exu x 0.800, as the width_power ratio runs, which keep
  # the width-8 duty). The run own config.json is not changed.
  sed "s/\"issueWidth\": 4/\"issueWidth\": 8/" $O/config.json > $S/config.json
  [ $(grep -c "\"issueWidth\": 8" $S/config.json) -eq 16 ] || { echo "config fix failed $S" >> $W/post.log; return 1; }
  n=$(zcat $S/power.txt.gz | grep -c Begin); echo $n > $S/nrecords
  [ -f $I/done ] || { python3 -c "
import sys; from pathlib import Path
sys.path.insert(0, sys.argv[4])
from lazy import make_inputs
make_inputs(sys.argv[1], Path(sys.argv[2]), list(range(int(sys.argv[3]) - 1)))
print(\"inputs ok\", sys.argv[1], int(sys.argv[3]) - 1)" $S $I $n $R/scripts > $I.log 2>&1 && touch $I/done; }
  specs $id | while read -r spec; do set -- $spec; tag=$1; shift
    Wk=$W/work/${a}_$id/$tag; mkdir -p $Wk; ln -sfn $I $Wk/inputs
    [ -f $Wk/bound_$tag.json ] || /usr/bin/time -f "%e s %M KB" nice -n 10 python3 $W/scripts/bound2.py $S $Wk --dumps 0-$((n - 2)) \
      --energy $R/hf/pw/energy --rconv 0.14 --tag $tag "$@" < /dev/null > $Wk/run.log 2>&1
    echo "$(date -Is) $a $id $tag $* :: $(tail -2 $Wk/run.log | tr "\n" " ")" >> $W/post.log
  done
  touch $W/work/${a}_$id/post_done; }
while true; do
  for id in I4 RI4; do for a in blackscholes swaptions freqmine bodytrack; do
    L=$W/runs_$id/${a}_base.log
    [ -f $W/work/${a}_$id/post_done ] && continue
    grep -q "^rc=0" $L 2>/dev/null || continue
    post $id $a
  done; done
  [ $(ls $W/work/*/post_done 2>/dev/null | wc -l) -ge 8 ] && break
  grep -q "all done" $W/queue.log 2>/dev/null && [ $(grep -c "^rc=0" $W/runs_*/*_base.log 2>/dev/null | awk -F: "{s+=\$2} END{print s}") -eq $(ls $W/work/*/post_done 2>/dev/null | wc -l) ] && break
  sleep 120
done
echo "post done $(date -Is)" >> $W/post.log

# Post-processing of each finished width run (watcher; started next to queue.sh).
# Per run runs_w<k>/<app>_base with rc=0:
#  1. stage/<app>_w<k>/: links to power.txt.gz, phases.json, trace.json, config.json (the run's own) + nrecords
#  2. per-record McPAT inputs (rconv_sweep/scripts/lazy.py make_inputs, same as p2_energy.interval_inputs)
#  3. scripts/bound.py (= bound_hotspot loop: own steady state + transient, r 0.14, records 0..n-2):
#     tag model  : the per-event model as it is (width enters only through event counts)
#     tag mcpatw : core<i>_ren dynamic x McPAT ratio (decode_width k vs 8, mcpat_width/mcpat_width.json mean of 2 records)
set -u
P=~/projects/swe3021-toolchain/p2check; W=$P/width_static; R=$P/rconv_sweep
source ~/projects/swe3021-toolchain/venv/bin/activate
unset P2_POWER_CONFIG
cd ~/projects/swe3021-multicore-thermal
ratio() { python3 -c "import json,sys; s=json.load(open('$W/mcpat_width/mcpat_width.json')); k=sys.argv[1]; r=[v['ratio'+k]['ren']['Runtime Dynamic'] for v in s.values()]; print(round(1-sum(r)/len(r), 4))" $1; }
post() { k=$1; a=$2; O=$W/runs_w$k/${a}_base; S=$W/stage/${a}_w$k; I=$W/inputs/${a}_w$k
  mkdir -p $S $I
  for f in power.txt.gz phases.json trace.json config.json; do ln -sfn $O/$f $S/$f; done
  n=$(zcat $S/power.txt.gz | grep -c Begin); echo $n > $S/nrecords
  [ -f $I/done ] || { python3 -c "
import sys; from pathlib import Path
sys.path.insert(0, sys.argv[4])
from lazy import make_inputs
make_inputs(sys.argv[1], Path(sys.argv[2]), list(range(int(sys.argv[3]) - 1)))
print('inputs ok', sys.argv[1], int(sys.argv[3]) - 1)" $S $I $n $R/scripts > $I.log 2>&1 && touch $I/done; }
  cut=$(ratio $k)
  for spec in "model" "mcpatw --cut-ren $cut"; do set -- $spec; tag=$1; shift
    Wk=$W/work/${a}_w$k/$tag; mkdir -p $Wk; ln -sfn $I $Wk/inputs
    [ -f $Wk/bound_$tag.json ] || /usr/bin/time -f "%e s %M KB" nice -n 10 python3 $W/scripts/bound.py $S $Wk --dumps 0-$((n - 2)) \
      --energy $R/hf/pw/energy --rconv 0.14 --tag $tag "$@" > $Wk/run.log 2>&1
    echo "$(date -Is) $a w$k $tag $* :: $(tail -2 $Wk/run.log | tr '\n' ' ')" >> $W/post.log
  done
  touch $W/work/${a}_w$k/post_done; }
while true; do
  for k in 4 6; do for a in blackscholes swaptions fluidanimate bodytrack freqmine; do
    L=$W/runs_w$k/${a}_base.log
    [ -f $W/work/${a}_w$k/post_done ] && continue
    grep -q '^rc=0' $L 2>/dev/null || continue
    post $k $a
  done; done
  [ $(ls $W/work/*/post_done 2>/dev/null | wc -l) -ge 10 ] && break
  grep -q "all done" $W/queue.log 2>/dev/null && [ $(grep -c "^rc=0" $W/runs_w*/*_base.log 2>/dev/null | awk -F: '{s+=$2} END{print s}') -eq $(ls $W/work/*/post_done 2>/dev/null | wc -l) ] && break
  sleep 120
done
echo "post done $(date -Is)" >> $W/post.log

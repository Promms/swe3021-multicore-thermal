# Own width-8 base run for fluidanimate (the HF base is not comparable: 64 % quiesce and one core with
# 0.1M insts, vs 19 % and 58.6-76.9M per core in the width-4 run; see README). Starts when fewer than
# 5 gem5 run, same command as main (no RENAME_WIDTH), then the same post steps (tag model only).
set -u
P=~/projects/swe3021-toolchain/p2check; W=$P/width_static; R=$P/rconv_sweep
RC=~/projects/swe3021-width-static/problem2/gem5/run_compare.sh
while [ $(pgrep -c gem5.opt) -ge 5 ]; do sleep 60; done
echo "launch w8 fluidanimate $(date -Is)" >> $W/queue.log
LP=1 SKIP_POST=1 CMP_DIR=$W/runs_w8 bash $RC fluidanimate:base > $W/runs_w8_fluidanimate.out 2>&1
echo "done w8 fluidanimate $(date -Is) $(grep '^rc=' $W/runs_w8/fluidanimate_base.log) $(grep ' KB$' $W/runs_w8/fluidanimate_base.log)" >> $W/queue.log
source ~/projects/swe3021-toolchain/venv/bin/activate
unset P2_POWER_CONFIG
cd ~/projects/swe3021-multicore-thermal
a=fluidanimate; O=$W/runs_w8/${a}_base; S=$W/stage/${a}_w8; I=$W/inputs/${a}_w8
mkdir -p $S $I
for f in power.txt.gz phases.json trace.json config.json; do ln -sfn $O/$f $S/$f; done
n=$(zcat $S/power.txt.gz | grep -c Begin); echo $n > $S/nrecords
python3 -c "
import sys; from pathlib import Path
sys.path.insert(0, sys.argv[4])
from lazy import make_inputs
make_inputs(sys.argv[1], Path(sys.argv[2]), list(range(int(sys.argv[3]) - 1)))" $S $I $n $R/scripts > $I.log 2>&1 && touch $I/done
Wk=$W/work/${a}_w8/model; mkdir -p $Wk; ln -sfn $I $Wk/inputs
/usr/bin/time -f "%e s %M KB" nice -n 10 python3 $W/scripts/bound.py $S $Wk --dumps 0-$((n - 2)) \
  --energy $R/hf/pw/energy --rconv 0.14 --tag model > $Wk/run.log 2>&1
echo "$(date -Is) $a w8 model :: $(tail -2 $Wk/run.log | tr '\n' ' ')" >> $W/post.log
touch $W/work/${a}_w8/post_done

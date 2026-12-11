# bash queue_B0.sh : the 8 GDVFS-only runs, after queue_B.sh has started its last run; at most 5 gem5 at once
D=~/projects/swe3021-toolchain/p2check/c6_gating; S=$(dirname $(readlink -f $0))
until grep -q "start freqmine" $D/queue_B.log; do sleep 30; done; sleep 60
for a in canneal dedup blackscholes fluidanimate streamcluster swaptions bodytrack freqmine; do
  while [ $(pgrep -xc gem5.opt) -ge 5 ]; do sleep 30; done
  echo "$(date -Is) start $a" >> $D/queue_B0.log; bash $S/run_B0.sh $a & sleep 20
done; wait; echo "$(date -Is) DONE" >> $D/queue_B0.log

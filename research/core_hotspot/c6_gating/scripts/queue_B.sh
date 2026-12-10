# bash queue_B.sh : the 8 runs, never more than 5 gem5 processes on the machine (others' runs counted)
D=~/projects/swe3021-toolchain/p2check/c6_gating; S=$(dirname $(readlink -f $0))
for a in canneal dedup blackscholes fluidanimate streamcluster swaptions bodytrack freqmine; do
  while [ $(pgrep -xc gem5.opt) -ge 5 ]; do sleep 30; done
  echo "$(date -Is) start $a" >> $D/queue_B.log; bash $S/run_B.sh $a & sleep 20
done; wait; echo "$(date -Is) DONE" >> $D/queue_B.log

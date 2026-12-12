# bash queue_W.sh [NJ] : detached queue of the 8 wire-delay runs (NJ at once, default 4; at most 5). Start after queue_L is done.
D=~/projects/swe3021-toolchain/p2check/layout_bound; S=$(dirname $(readlink -f $0))
cd $D && setsid nohup bash -c "printf '%s\n' 'swaptions alu1 IntAlu=1' 'swaptions ld1 MemRead=1,FloatMemRead=1' 'blackscholes alu1 IntAlu=1' 'blackscholes ld1 MemRead=1,FloatMemRead=1' 'freqmine alu1 IntAlu=1' 'freqmine ld1 MemRead=1,FloatMemRead=1' 'bodytrack alu1 IntAlu=1' 'bodytrack ld1 MemRead=1,FloatMemRead=1' | xargs -P ${1:-4} -L 1 bash -c 'echo \$(date -Is) start \$0 \$1 >> $D/queue_W.log; bash $S/run_W.sh \$0 \$1 \$2; echo \$(date -Is) end \$0 \$1 >> $D/queue_W.log'; echo \$(date -Is) DONE >> $D/queue_W.log" > /dev/null 2>&1 < /dev/null &
sleep 3

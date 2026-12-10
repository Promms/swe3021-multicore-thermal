# bash run_B.sh <app> [smoke] : one gem5 run, GDVFS 74.5 C + causal C6 (T_th 100 us, entry 87 us, exit 133 us),
# LP=1 checkpoint and markers, LRU caches as the HF base runs, own gem5 build (toolchain/gem5-c6 = gem5-p2 +
# patches/p2-c6-exit-latency.patch; the team binary is not touched).
set -u
a=$1; TR=~/projects/swe3021-toolchain; P=$TR/p2check; D=$P/c6_gating; G=$TR/gem5-c6
ck=$P/ckpt/lp_three_${a}_simlarge; o=$D/runs_B/${a}_gdvfs_c6; lim=74.5
tm=$(python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print('--warmup-marker', d['warmup_marker'], '--end-marker', d['end_marker'])" $ck/lp_marks.json) || exit 1
[ "${2:-}" = smoke ] && { o=$D/runs_B/smoke_$a; tm="--warmup $((1000000 * 333)) --measure $((5000000 * 333))"; lim=${LIM:-72}; }
[ -e $o ] && { echo "$o exists"; exit 1; }
mkdir -p $D/runs_B; cd $G
/usr/bin/time -f "%e s %M KB" build/X86_P2/gem5.opt -d $o --stats-file=stats.txt.gz $D/repo/problem2/gem5/p2_fs.py three restore \
  --workload $a --size simlarge --checkpoint $ck $tm --interval 5000000 --trace 100000 --trace-check --lru \
  --gdvfs $lim --thermal-start $D/startB/$a.steady --energy $P/rconv_sweep/hf/pw/energy --c6 100 > $o.log 2>&1
echo "rc=$?" >> $o.log

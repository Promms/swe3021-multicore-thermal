# bash run_B0.sh <app> : comparison run of run_B.sh, GDVFS only. Same binary, checkpoint, markers, start state,
# energy model and limit; the only difference is that --c6 100 is missing.
set -u
a=$1; TR=~/projects/swe3021-toolchain; P=$TR/p2check; D=$P/c6_gating; G=$TR/gem5-c6
ck=$P/ckpt/lp_three_${a}_simlarge; o=$D/runs_B/${a}_gdvfs; lim=74.5
tm=$(python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print('--warmup-marker', d['warmup_marker'], '--end-marker', d['end_marker'])" $ck/lp_marks.json) || exit 1
[ -e $o ] && { echo "$o exists"; exit 1; }
cd $G
/usr/bin/time -f "%e s %M KB" build/X86_P2/gem5.opt -d $o --stats-file=stats.txt.gz $D/repo/problem2/gem5/p2_fs.py three restore \
  --workload $a --size simlarge --checkpoint $ck $tm --interval 5000000 --trace 100000 --trace-check --lru \
  --gdvfs $lim --thermal-start $D/startB/$a.steady --energy $P/rconv_sweep/hf/pw/energy > $o.log 2>&1
echo "rc=$?" >> $o.log

# bash run_L.sh <app> <layout> : gem5 GDVFS (74.5 C, team rule) with the online thermal model on a floorplan variant.
# Pair: layout 'team' (= team floorplan, --layout omitted) and e.g. 'A10g'. Same binary (gem5-c6 without --c6 = team
# behaviour, c6_gating), checkpoint, markers, energy model, r_convec 0.15 (repo config), stock accounting, LRU.
# Start state: each layout's own self-consistent GDVFS state from emu_layout.py (emu/<app>_gdvfs_<layout>/start.steady).
set -u
a=$1; l=$2; TR=~/projects/swe3021-toolchain; P=$TR/p2check; D=$P/layout_bound; G=$TR/gem5-c6
ck=$P/ckpt/lp_three_${a}_simlarge; o=$D/runs_L/${a}_$l; lim=74.5; st=$D/emu/${a}_gdvfs_$l/start.steady
tm=$(python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print('--warmup-marker', d['warmup_marker'], '--end-marker', d['end_marker'])" $ck/lp_marks.json) || exit 1
[ -e $o ] && { echo "$o exists"; exit 1; }
[ -f $st ] || { echo "no start $st"; exit 1; }
lay=""; [ $l = team ] || lay="--layout $D/repo/research/core_hotspot/layout_bound/layouts/$l.json"
mkdir -p $D/runs_L; cd $G
/usr/bin/time -f "%e s %M KB" build/X86_P2/gem5.opt -d $o --stats-file=stats.txt.gz $D/repo/problem2/gem5/p2_fs.py three restore \
  --workload $a --size simlarge --checkpoint $ck $tm --interval 5000000 --trace 100000 --trace-check --lru \
  --gdvfs $lim --thermal-start $st --energy $P/rconv_sweep/hf/pw/energy $lay > $o.log 2>&1
echo "rc=$?" >> $o.log

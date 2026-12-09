# Extract per-record per-core stats: HF team runs (power.txt.gz, 8 apps, base) and
# cmp_paper16c (paper config, full stats.txt.gz, 5 apps, base) and width_static w8 fluidanimate.
set -u
P=~/projects/swe3021-toolchain/p2check; O=$P/synergy_check/stats; mkdir -p $O
S=$(dirname $(readlink -f $0))
{
for a in blackscholes bodytrack canneal dedup fluidanimate freqmine streamcluster swaptions; do
  echo "$P/rconv_sweep/hf/results/$a/base/power.txt.gz $O/hf_${a}.json"; done
for a in blackscholes bodytrack canneal fluidanimate swaptions; do
  echo "$P/cmp_paper16c/${a}_base/stats.txt.gz $O/paper_${a}.json"; done
echo "$P/width_static/runs_w8/fluidanimate_base/stats.txt.gz $O/w8_fluidanimate.json"
} | while read src out; do [ -s $out ] || echo "$src $out"; done |
  xargs -P ${NJ:-5} -L 1 nice -n 5 python3 $S/stats_extract.py

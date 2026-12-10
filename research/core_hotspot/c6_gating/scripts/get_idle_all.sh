S=$(dirname $(readlink -f $0))
for p in base waffle; do for a in freqmine swaptions blackscholes bodytrack streamcluster fluidanimate dedup canneal; do echo $a $p; done; done | xargs -P 4 -L 1 bash $S/get_idle.sh

# bash misslat_all.sh : stream the 8 HF base stats files one after another (detached)
D=~/projects/swe3021-toolchain/p2check/chip_bound
cd $D && setsid nohup bash -c 'for a in freqmine swaptions blackscholes bodytrack streamcluster fluidanimate dedup canneal; do bash scripts/miss_lat.sh $a; done' > misslat.log 2>&1 < /dev/null &

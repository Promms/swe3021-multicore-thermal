# bash emu_all.sh : GDVFS emulation, every app whose base reaches the 74.5 C limit at r 0.15 (canneal: 62 C, dedup: at most 73.4 C)
D=~/projects/swe3021-toolchain/p2check/c6_gating; S=$(dirname $(readlink -f $0)); source ~/projects/swe3021-toolchain/venv/bin/activate; cd $D
for a in fluidanimate blackscholes streamcluster swaptions bodytrack freqmine; do for p in gdvfs gdvfs_c6; do echo $a $p; done; done \
 | grep -v "freqmine gdvfs_c6\|streamcluster gdvfs_c6" | xargs -P ${NJ:-10} -L 1 python3 $S/emu_gdvfs.py $D >> emu.log 2>&1

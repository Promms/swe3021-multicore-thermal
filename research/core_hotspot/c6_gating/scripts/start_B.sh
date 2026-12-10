# bash start_B.sh : design B start states (r_convec 0.15, stock accounting) -> $D/startB/<app>.steady
# GDVFS apps: self-consistent state of emu_gdvfs.py (gdvfs_c6; freqmine, streamcluster never sleep: gdvfs).
# canneal, dedup never reach 74.5 C: own steady state of base + causal100.
D=~/projects/swe3021-toolchain/p2check/c6_gating; mkdir -p $D/startB
for a in fluidanimate blackscholes swaptions bodytrack; do cp $D/emu/${a}_gdvfs_c6_causal100/start.steady $D/startB/$a.steady; done
for a in streamcluster freqmine; do cp $D/emu/${a}_gdvfs_causal100/start.steady $D/startB/$a.steady; done
for a in canneal dedup; do cp $D/work/${a}_base/stock_r0.15/causal100/start.steady $D/startB/$a.steady; done
wc -l $D/startB/*

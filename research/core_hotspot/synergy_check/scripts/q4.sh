cd ~/projects/swe3021-toolchain/p2check/synergy_check/work
for a in */dcl_base */dclw4_gate; do echo "$a $(head -1 $a/run.log)"; done

cd ~/projects/swe3021-toolchain/p2check/synergy_check/exu/swaptions
f=$(ls -d dump*/ | head -1)out.txt
awk '/Execution Unit:/{c++} c==1' $f | sed -n 1,95p

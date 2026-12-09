# bash mcpat_exu.sh : McPAT (team mcpat_p2 binary, print_level 5) on 10 evenly spaced
# base records per app (records 0..n-2 as the thermal runs), unchanged HF inputs.
set -u
P=~/projects/swe3021-toolchain/p2check; R=$P/rconv_sweep; O=$P/synergy_check/exu; mkdir -p $O
BIN=~/projects/swe3021-toolchain/mcpat_p2/mcpat
one() { a=$1; d=$2; D=$O/${a}/dump$d; mkdir -p $D
  [ -s $D/out.txt ] && grep -q "Execution Unit" $D/out.txt && return 0
  cp $R/inputs/${a}_base/dump$d/mcpat.xml $D/
  (cd $D && $BIN -infile mcpat.xml -print_level 5 > out.txt 2>&1) && rm -f $D/mcpat.xml; }
export -f one; export O R BIN
for a in blackscholes bodytrack canneal dedup fluidanimate freqmine streamcluster swaptions; do
  n=$(cat $R/stage/${a}_base/nrecords); last=$((n - 2))
  for k in 0 1 2 3 4 5 6 7 8 9; do echo "$a $(( (last * (2 * k + 1)) / 20 ))"; done
done | xargs -P ${NJ:-5} -L 1 bash -c 'one $0 $1'
echo done

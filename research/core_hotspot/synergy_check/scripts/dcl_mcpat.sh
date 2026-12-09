# bash dcl_mcpat.sh <app> <dump>
# Comparator energy vs comparator width in McPAT's rename DCL, from McPAT runs only.
# Runs the width_power McPAT build (mcpat_p2 + env MCPAT_DCL_W, which changes only the
# DCL comparator count 3(W^2-W); output identical to mcpat_p2 without it) on one HF
# base record, with phy_Regs_IRF_size = phy_Regs_FRF_size = 2^k (comparator width
# compare_bits = ceil(log2 phy regs) + 32, logic.cc 146-148) and DCL_W in {8, 2}.
# ren(DCL_W=8) - ren(DCL_W=2) = (168 - 6) comparators x e(bits) x RAT reads: the RAT
# array change from phy_Regs cancels in the difference.
set -eu
a=$1; d=$2
P=~/projects/swe3021-toolchain/p2check; O=$P/synergy_check/dcl/${a}_$d; mkdir -p $O
BIN=$P/width_power/mcpat_src/mcpat
X=$P/rconv_sweep/inputs/${a}_base/dump$d/mcpat.xml
run() { n=$1; w=$2; dw=$3; D=$O/p${n}_w$dw; mkdir -p $D
  [ -s $D/out.txt ] && grep -q "Renaming Unit" $D/out.txt && return 0
  sed -E "s/(<param name=\"phy_Regs_(IRF|FRF)_size\" value=\")[0-9]+/\1$n/" $X > $D/mcpat.xml
  (cd $D && MCPAT_DCL_W=$dw $BIN -infile mcpat.xml -print_level 5 > out.txt 2>&1); }
export -f run; export O X BIN
for n in 32 64 168 1024 65536; do for dw in 8 2; do echo "$n x $dw"; done; done |
  xargs -P ${NJ:-5} -L 1 bash -c 'run $0 $1 $2'
echo done

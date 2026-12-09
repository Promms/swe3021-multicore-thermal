# bash runs.sh < jobs   (one job per line: app pol bl tag [bound_chip options...])
# pol = base | waffle; bl = stock (team McPAT accounting) | corr (synergy_check corrected DCL +
# exu_bound acc exu accounting; base policy only). rconv_sweep staging, r_convec 0.14,
# records 0..n-2, NJ at once (default 5, never more than 5).
set -u
P=~/projects/swe3021-toolchain/p2check; D=$P/chip_bound; R=$P/rconv_sweep
S=$(dirname $(readlink -f $0))
source ~/projects/swe3021-toolchain/venv/bin/activate
unset P2_POWER_CONFIG
cd ~/projects/swe3021-multicore-thermal
DCL="--dcl-es 2.7016e-11 --dcl-rint 0.1140 --dcl-rfp 0.1387 --dcl-cpi 10.5"
declare -A ACC=([blackscholes]=0.7995,0.5388 [bodytrack]=0.9138,0.5515 [canneal]=0.5227,0.4013
  [dedup]=0.5712,0.5425 [fluidanimate]=0.9968,0.5354 [freqmine]=1.0000,0.5485
  [streamcluster]=0.9977,0.5351 [swaptions]=0.8752,0.5508)
job() { a=$1; pol=$2; bl=$3; tag=$4; shift 4
  St=$R/stage/${a}_$pol; In=$R/inputs/${a}_$pol
  n=$(cat $St/nrecords); W=$D/work/${a}_$pol/$bl/$tag
  [ -f $W/bound_$tag.json ] && return 0
  B=""
  if [ $bl = corr ]; then f=${ACC[$a]}; B="$DCL --acct bus=0.5,fpu=${f%,*},rob=${f#*,}"; [ $pol = waffle ] && B="$B --allow-fg-acct"; fi
  mkdir -p $W; ln -sfn $In $W/inputs
  /usr/bin/time -f "%e s %M KB" nice -n ${NICE:-5} python3 $S/bound_chip.py $St $W --dumps 0-$((n - 2)) \
    --energy $R/hf/pw/energy --rconv ${RCONV:-0.14} --tag $tag $B "$@" > $W/run.log 2>&1
  echo "$(date -Is) $a $pol $bl $tag $* :: $(tail -2 $W/run.log | tr '\n' ' ')" >> $D/runs.log; }
export -f job; export D R S DCL
export ACC_S="$(declare -p ACC)"
NJ=${NJ:-5}; [ $NJ -gt 5 ] && NJ=5
tr -d '\r' | grep -v '^#' | grep . | xargs -P $NJ -L 1 bash -c 'eval "$ACC_S"; job "$@"' _

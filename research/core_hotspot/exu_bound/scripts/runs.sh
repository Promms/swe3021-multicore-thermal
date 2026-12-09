# bash runs.sh < jobs   (one job per line: app tag [bound_exu options...])
# HF base runs, rconv_sweep staging, r_convec 0.14, records 0..n-2, NJ at once (default 5).
# Every job runs bound_exu.py on the corrected-DCL baseline (synergy_check dcl_base options).
set -u
P=~/projects/swe3021-toolchain/p2check; D=$P/exu_bound; R=$P/rconv_sweep
S=$(dirname $(readlink -f $0))
source ~/projects/swe3021-toolchain/venv/bin/activate
unset P2_POWER_CONFIG
cd ~/projects/swe3021-multicore-thermal
DCL="--dcl-es 2.7016e-11 --dcl-rint 0.1140 --dcl-rfp 0.1387 --dcl-cpi 10.5"
job() { a=$1; tag=$2; shift 2
  St=$R/stage/${a}_base; In=$R/inputs/${a}_base
  n=$(cat $St/nrecords); W=$D/work/$a/$tag
  [ -f $W/bound_$tag.json ] && return 0
  mkdir -p $W; ln -sfn $In $W/inputs
  /usr/bin/time -f "%e s %M KB" nice -n ${NICE:-5} python3 $S/bound_exu.py $St $W --dumps 0-$((n - 2)) \
    --energy $R/hf/pw/energy --rconv ${RCONV:-0.14} --tag $tag $DCL "$@" > $W/run.log 2>&1
  echo "$(date -Is) $a $tag $* :: $(tail -2 $W/run.log | tr '\n' ' ')" >> $D/runs.log; }
export -f job; export D R S DCL
tr -d '\r' | xargs -P ${NJ:-5} -L 1 bash -c 'job "$@"' _

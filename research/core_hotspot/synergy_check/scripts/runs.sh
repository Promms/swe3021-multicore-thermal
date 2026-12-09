# bash runs.sh < jobs   (one job per line: app tag script [options...]; script = bound | bound_dcl)
# HF base runs, rconv_sweep staging, r_convec 0.14, records 0..n-2, NJ at once (default 5).
# bound = bound_hotspot/scripts/bound.py unchanged; bound_dcl = width_power bound2.py + --dcl-* options.
# Width-4 jobs (app ending in _w4) use the width_static staging and inputs.
set -u
P=~/projects/swe3021-toolchain/p2check; D=$P/synergy_check; R=$P/rconv_sweep; WS=$P/width_static
S=$(dirname $(readlink -f $0))
source ~/projects/swe3021-toolchain/venv/bin/activate
unset P2_POWER_CONFIG
cd ~/projects/swe3021-multicore-thermal
job() { a=$1; tag=$2; scr=$3; shift 3
  case $a in
    *_w4) St=$WS/stage/$a; In=$WS/inputs/$a ;;
    *) St=$R/stage/${a}_base; In=$R/inputs/${a}_base ;;
  esac
  n=$(cat $St/nrecords); W=$D/work/$a/$tag
  [ -f $W/bound_$tag.json ] && return 0
  mkdir -p $W; ln -sfn $In $W/inputs
  /usr/bin/time -f "%e s %M KB" nice -n ${NICE:-5} python3 $S/$scr.py $St $W --dumps 0-$((n - 2)) \
    --energy $R/hf/pw/energy --rconv ${RCONV:-0.14} --tag $tag "$@" > $W/run.log 2>&1
  echo "$(date -Is) $a $tag $scr $* :: $(tail -2 $W/run.log | tr '\n' ' ')" >> $D/runs.log; }
export -f job; export D R WS S
tr -d '\r' | xargs -P ${NJ:-5} -L 1 bash -c 'job "$@"' _

# bash runs.sh < jobs   (one job per line: app pol tag [bound.py options...])
# Runs bound.py on the rconv_sweep staging (same inputs, r_convec 0.14), NJ at once.
set -u
P=~/projects/swe3021-toolchain/p2check; D=/home/anzanda/projects/swe3021-toolchain/p2check/issue_width/bound; BH=$P/bound_hotspot; R=$P/rconv_sweep
source ~/projects/swe3021-toolchain/venv/bin/activate
unset P2_POWER_CONFIG
cd ~/projects/swe3021-multicore-thermal
job() { a=$1; pol=$2; tag=$3; shift 3
  S=$R/stage/${a}_$pol; n=$(cat $S/nrecords); W=$D/work/${a}_${pol}/$tag
  [ -f $W/bound_$tag.json ] && return 0
  mkdir -p $W; ln -sfn $R/inputs/${a}_$pol $W/inputs
  /usr/bin/time -f "%e s %M KB" nice -n ${NICE:-5} python3 $P/width_power/scripts/bound2.py $S $W --dumps 0-$((n - 2)) \
    --energy $R/hf/pw/energy --rconv ${RCONV:-0.14} --tag $tag "$@" > $W/run.log 2>&1
  echo "$(date -Is) $a $pol $tag $* :: $(tail -2 $W/run.log | tr '\n' ' ')" >> $D/runs_mcp.log; }
export -f job; export D R BH P
xargs -P ${NJ:-12} -L 1 bash -c 'job "$@"' _

# bash runs.sh < jobs   (one job per line: app pol bl r tag [bound_layout options...])
# c6_gating/scripts/runs.sh with bound_layout.py, $D/work/<app>_<pol>/<bl>_r<r>/<tag>/.
#   layout=<name>  -> --layout $S/../layouts/<name>.json
#   perm=<name>    -> --perm-file $D/perms/<app>_<pol>_<bl>_r<r>_<name>.json
#   ways=<name>    -> --ways-map $D/ways/<app>_<bl>_r<r>_<name>.json
# Window (33 ms) start: pol waffle -> the same tag's base-policy steady state (same layout), so run the base-policy
# jobs first; pol base: its own transient (start = own steady state). NJ at once (default 12; no gem5 running).
set -u
P=~/projects/swe3021-toolchain/p2check; D=$P/layout_bound; R=$P/rconv_sweep
S=$(dirname $(readlink -f $0))
source ~/projects/swe3021-toolchain/venv/bin/activate
unset P2_POWER_CONFIG
DCL="--dcl-es 2.7016e-11 --dcl-rint 0.1140 --dcl-rfp 0.1387 --dcl-cpi 10.5"
declare -A ACC=([blackscholes]=0.7995,0.5388 [bodytrack]=0.9138,0.5515 [canneal]=0.5227,0.4013
  [dedup]=0.5712,0.5425 [fluidanimate]=0.9968,0.5354 [freqmine]=1.0000,0.5485
  [streamcluster]=0.9977,0.5351 [swaptions]=0.8752,0.5508)
job() { a=$1; pol=$2; bl=$3; r=$4; tag=$5; shift 5
  St=$R/stage/${a}_$pol; In=$R/inputs/${a}_$pol
  n=$(cat $St/nrecords); W=$D/work/${a}_$pol/${bl}_r$r/$tag
  [ -f $W/bound_$tag.json ] && return 0
  B=""; o=""
  if [ $bl = corr ]; then f=${ACC[$a]}; B="$DCL --acct bus=0.5,fpu=${f%,*},rob=${f#*,}"; [ $pol = waffle ] && B="$B --allow-fg-acct"; fi
  for x in "$@"; do case $x in
    layout=*) o="$o --layout $S/../layouts/${x#layout=}.json";;
    perm=*) o="$o --perm-file $D/perms/${a}_${pol}_${bl}_r${r}_${x#perm=}.json";;
    ways=*) o="$o --ways-map $D/ways/${a}_${bl}_r${r}_${x#ways=}.json";;
    *) o="$o $x";; esac; done
  if [ $pol = waffle ]; then
    start=$D/work/${a}_base/${bl}_r$r/$tag/start.steady
    [ $tag = base ] && start=$P/c6_gating/work/${a}_base/${bl}_r$r/base/start.steady
    [ -f $start ] || { echo "$(date -Is) $a $pol $bl $r $tag :: SKIP no base-policy start" >> $D/runs.log; return 0; }
    o="$o --start $start"; fi
  mkdir -p $W; ln -sfn $In $W/inputs
  /usr/bin/time -f "%e s %M KB" nice -n 5 python3 $S/bound_layout.py $St $W --dumps 0-$((n - 2)) \
    --energy $R/hf/pw/energy --rconv $r --tag $tag $B $o > $W/run.log 2>&1
  echo "$(date -Is) $a $pol $bl $r $tag $* :: $(tail -2 $W/run.log | tr '\n' ' ')" >> $D/runs.log; }
export -f job; export D R S DCL P
export ACC_S="$(declare -p ACC)"
NJ=${NJ:-12}
tr -d '\r' | grep -v '^#' | grep . | xargs -P $NJ -L 1 bash -c 'eval "$ACC_S"; job "$@"' _

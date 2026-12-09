# Recompute the width_static rename runs with the width_power ratios (bound2.py, same loop as width_static).
# Cases per run runs_w<k>/<app>_base (k = 6, 4):
#   gphys: core ren dynamic x (1 - s (1 - (k-1)/7)), s = McPAT DCL share of ren dynamic at width 8 (ratios.json dcl_share_w8):
#          RAT arrays keep 8-port energy, comparators per renamed instruction scale with (k-1) (physical count, not McPAT's per-read whole set)
#   gate : core ren dynamic x G<k> (only the dependency-check comparators of a k-wide group switch; RAT/free-list arrays keep 8-port energy)
#   mcpR : core ren dynamic x R<k> (McPAT rename unit redesigned k-wide: int + fp RAT / free-list ports and DCL)
#   full : mcpR + ren leakage x R<k> leakage + ren area x R<k> area (freed area to core rest)
# Width 8 = bound_hotspot/work/<app>_base/base (unchanged). model / mcpatw(D) rows: width_static.
# usage: bash apply.sh   (NJ parallel jobs, default 8)
set -u
P=~/projects/swe3021-toolchain/p2check; W=$P/width_power; WS=$P/width_static; R=$P/rconv_sweep
source ~/projects/swe3021-toolchain/venv/bin/activate
unset P2_POWER_CONFIG
cd ~/projects/swe3021-multicore-thermal
r() { python3 -c "import json,sys; d=json.load(open('$W/ratios.json'))['ratio'][sys.argv[1]]['Renaming Unit'][sys.argv[2]]['mean']; print(round(d,4))" "$1" "$2"; }
jobs=()
for k in 6 4; do
  G=$(r G$k 'Runtime Dynamic'); GP=$(python3 -c "import json; print(round(json.load(open('$W/ratios.json'))['gphys']['$k'],4))"); RD=$(r R$k 'Runtime Dynamic'); RL=$(r R$k Leakage); RA=$(r R$k Area)
  for a in swaptions bodytrack blackscholes freqmine fluidanimate; do
    jobs+=("$k $a gphys --dyn ren=$GP")
    jobs+=("$k $a gate --dyn ren=$G")
    jobs+=("$k $a mcpR --dyn ren=$RD")
    jobs+=("$k $a full --dyn ren=$RD --leak ren=$RL --area ren=$RA")
  done
done
job() { k=$1; a=$2; tag=$3; shift 3
  S=$WS/stage/${a}_w$k; n=$(cat $S/nrecords); Wk=$W/work/${a}_w$k/$tag
  [ -f $Wk/bound_$tag.json ] && return 0
  mkdir -p $Wk; ln -sfn $WS/inputs/${a}_w$k $Wk/inputs
  /usr/bin/time -f "%e s %M KB" nice -n 5 python3 $W/scripts/bound2.py $S $Wk --dumps 0-$((n - 2)) \
    --energy $R/hf/pw/energy --rconv 0.14 --tag $tag "$@" > $Wk/run.log 2>&1
  echo "$(date -Is) $a w$k $tag $* :: $(tail -2 $Wk/run.log | tr '\n' ' ')" >> $W/runs.log; }
export -f job; export W WS R
printf '%s\n' "${jobs[@]}" | xargs -P ${NJ:-8} -L 1 bash -c 'job "$@"' _
echo "apply done $(date -Is)" >> $W/runs.log

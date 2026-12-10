# bash runs.sh < jobs   (one job per line: app pol bl r tag [bound_c6 options...])
# chip_bound/scripts/runs.sh with r_convec per job, $D/work/<app>_<pol>/<bl>_r<r>/<tag>/ and gate=<rule>
# (-> --gate-file gate/<app>_<pol>/<rule>.json). Tags other than 'base' need the base of the same
# app/pol/bl/r (open-loop reference) and the base-policy start state. NJ at once (default 12; no gem5 running).
set -u
P=~/projects/swe3021-toolchain/p2check; D=$P/c6_gating; R=$P/rconv_sweep
S=$(dirname $(readlink -f $0))
source ~/projects/swe3021-toolchain/venv/bin/activate
unset P2_POWER_CONFIG
DCL="--dcl-es 2.7016e-11 --dcl-rint 0.1140 --dcl-rfp 0.1387 --dcl-cpi 10.5"
declare -A ACC=([blackscholes]=0.7995,0.5388 [bodytrack]=0.9138,0.5515 [canneal]=0.5227,0.4013
  [dedup]=0.5712,0.5425 [fluidanimate]=0.9968,0.5354 [freqmine]=1.0000,0.5485
  [streamcluster]=0.9977,0.5351 [swaptions]=0.8752,0.5508)
job() { a=$1; pol=$2; bl=$3; r=$4; tag=$5; shift 5
  St=$R/stage/${a}_$pol; In=$R/inputs/${a}_$pol
  n=$(cat $St/nrecords); B0=$D/work/${a}_$pol/${bl}_r$r; W=$B0/$tag
  [ -f $W/bound_$tag.json ] && return 0
  B=""; o=""
  if [ $bl = corr ]; then f=${ACC[$a]}; B="$DCL --acct bus=0.5,fpu=${f%,*},rob=${f#*,}"; [ $pol = waffle ] && B="$B --allow-fg-acct"; fi
  for x in "$@"; do case $x in gate=*) o="$o --gate-file $D/gate/${a}_$pol/${x#gate=}.json";; *) o="$o $x";; esac; done
  if [ $tag != base ]; then
    grep -q '"converged": true' $B0/base/bound_base.json 2>/dev/null || { echo "$(date -Is) $a $pol $bl $r $tag :: SKIP base not converged" >> $D/runs.log; return 0; }
    o="$o --ref $B0/base"; fi
  start=$D/work/${a}_base/${bl}_r$r/base/start.steady
  [ $pol$tag = basebase ] || o="$o --start $start"
  mkdir -p $W; ln -sfn $In $W/inputs
  /usr/bin/time -f "%e s %M KB" nice -n 5 python3 $S/bound_c6.py $St $W --dumps 0-$((n - 2)) \
    --energy $R/hf/pw/energy --rconv $r --tag $tag $B $o > $W/run.log 2>&1
  echo "$(date -Is) $a $pol $bl $r $tag $* :: $(tail -2 $W/run.log | tr '\n' ' ')" >> $D/runs.log; }
export -f job; export D R S DCL
export ACC_S="$(declare -p ACC)"
NJ=${NJ:-12}
tr -d '\r' | grep -v '^#' | grep . | xargs -P $NJ -L 1 bash -c 'eval "$ACC_S"; job "$@"' _

# bash get_idle.sh <app> <pol> : stream the HF stats.txt.gz (not stored) and keep only the per-record
# core power-state lines (gem5 PowerState: ticks in CLK_GATED = thread context suspended by hlt), the
# quiesce / busy cycles and the record length -> $D/idle/<app>_<pol>.txt.gz
set -u
REV=49df5148a101967f19c3bc956ca02cdd962337bd
D=~/projects/swe3021-toolchain/p2check/c6_gating; mkdir -p $D/idle
a=$1; p=$2; o=$D/idle/${a}_$p.txt.gz
[ -s $o ] && exit 0
curl -sfL --retry 5 "https://huggingface.co/datasets/seunghaLee/swe3021-p2-inputs/resolve/$REV/results/$a/$p/stats.txt.gz" \
 | zcat | grep -E '^(---------- Begin|simTicks|board\.processor\.cores[0-9]+\.core\.(numCycles|quiesceCycles|idleCycles|power_state\.(numTransitions|ticksClkGated::(samples|min_value|max_value)|pwrStateResidencyTicks::[A-Z_]+)) )' \
 | awk '/Begin/{print "B";next}{print $1,$2}' | sed 's/board\.processor\.cores//;s/\.core\./ /;s/power_state\.//' | gzip > $o.tmp
rc="${PIPESTATUS[*]}"
mv $o.tmp $o
echo "$a $p records $(zcat $o | grep -c '^B') rc=$rc"

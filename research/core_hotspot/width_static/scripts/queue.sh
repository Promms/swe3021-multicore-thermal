# Fixed rename width runs: LP=1 base, renameWidth 4 then 6, at most 5 gem5 at once.
# Repo: worktree ~/projects/swe3021-width-static (main 93309ba + --rename-width option, not committed).
# Each run = run_compare.sh with one APP:base, RENAME_WIDTH, CMP_DIR=runs_w<k>, SKIP_POST=1.
set -u
W=~/projects/swe3021-toolchain/p2check/width_static
RC=~/projects/swe3021-width-static/problem2/gem5/run_compare.sh
Q=$W/queue.log
jobs_list="4:blackscholes 4:swaptions 4:fluidanimate 4:bodytrack 4:freqmine 6:blackscholes 6:swaptions 6:fluidanimate 6:freqmine 6:bodytrack"
run() { k=${1%%:*}; a=${1##*:}
  echo "launch w$k $a $(date -Is)" >> $Q
  LP=1 RENAME_WIDTH=$k SKIP_POST=1 CMP_DIR=$W/runs_w$k bash $RC $a:base > $W/runs_w${k}_$a.out 2>&1
  echo "done w$k $a $(date -Is) $(grep '^rc=' $W/runs_w$k/${a}_base.log) $(grep ' KB$' $W/runs_w$k/${a}_base.log)" >> $Q; }
for j in $jobs_list; do
  while [ $(jobs -rp | wc -l) -ge ${MAXJ:-5} ]; do sleep 30; done
  run $j &
  sleep 5
done
wait
echo "all done $(date -Is)" >> $Q

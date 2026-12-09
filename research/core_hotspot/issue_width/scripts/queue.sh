# Fixed issue width runs (owner approval 2026-12-09): I4 = issueWidth 4 (rename 8), RI4 = renameWidth 4 + issueWidth 4.
# LP=1 base, other widths 8, at most 5 gem5 at once, longest first.
# Repo: worktree ~/projects/swe3021-width-static (main 93309ba + --rename-width/--issue-width options, not committed).
set -u
W=~/projects/swe3021-toolchain/p2check/issue_width
RC=~/projects/swe3021-width-static/problem2/gem5/run_compare.sh
Q=$W/queue.log
jobs_list="RI4:blackscholes I4:blackscholes RI4:swaptions I4:swaptions RI4:freqmine I4:freqmine RI4:bodytrack I4:bodytrack"
run() { id=${1%%:*}; a=${1##*:}
  case $id in I4) rw=8;; RI4) rw=4;; esac
  echo "launch $id $a $(date -Is)" >> $Q
  LP=1 RENAME_WIDTH=$rw ISSUE_WIDTH=4 SKIP_POST=1 CMP_DIR=$W/runs_$id bash $RC $a:base > $W/runs_${id}_$a.out 2>&1
  echo "done $id $a $(date -Is) $(grep "^rc=" $W/runs_$id/${a}_base.log) $(grep " KB$" $W/runs_$id/${a}_base.log)" >> $Q; }
for j in $jobs_list; do
  while [ $(jobs -rp | wc -l) -ge ${MAXJ:-5} ]; do sleep 30; done
  run $j &
  sleep 5
done
wait
echo "all done $(date -Is)" >> $Q

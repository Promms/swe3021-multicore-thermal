# bash all.sh : sync this branch's problem1/problem2/configs to $D/repo, sleeps, jobs, thermal runs
S=$(dirname $(readlink -f $0)); D=~/projects/swe3021-toolchain/p2check/c6_gating; cd $D
B=$(readlink -f $S/../../../..); mkdir -p repo; rsync -a --delete --exclude __pycache__ $B/problem1 $B/problem2 $B/configs repo/
python3 $S/sleeps.py $D > sleeps.log; python3 $S/gen_jobs.py $D
for j in base waffle0 knob; do bash $S/runs.sh < jobs_$j.txt; echo "DONE $j $(date -Is)" >> runs.log; done

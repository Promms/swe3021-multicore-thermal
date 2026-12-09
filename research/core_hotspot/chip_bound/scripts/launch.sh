# bash launch.sh <jobs file> [NJ]   detached thermal jobs (setsid), at most 5 at once
D=~/projects/swe3021-toolchain/p2check/chip_bound
cd $D && setsid nohup bash -c "NJ=${2:-5} bash scripts/runs.sh < $1; echo DONE $1 >> runs.log" >> runs_launch.out 2>&1 < /dev/null &

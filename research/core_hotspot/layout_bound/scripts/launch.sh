# bash launch.sh <base jobs> <waffle jobs> [NJ]   detached: base-policy jobs, then WaFFLe jobs (window start = base-policy steady)
D=~/projects/swe3021-toolchain/p2check/layout_bound; S=$(dirname $(readlink -f $0)); L=$(readlink -f $1); W=$(readlink -f $2)
cd $D && setsid nohup bash -c "NJ=${3:-16} bash $S/runs.sh < $L; NJ=${3:-16} bash $S/runs.sh < $W; echo DONE $L $W >> runs.log" >> runs_launch.out 2>&1 < /dev/null &

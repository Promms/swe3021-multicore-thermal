S=$(dirname $(readlink -f $0))
NJ=${NJ:-3} bash $S/scripts/runs.sh < $S/jobs_dcl.txt; echo DCLDONE

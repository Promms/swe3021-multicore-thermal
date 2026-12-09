# bash launch.sh : all thermal jobs (skips finished ones), NJ=8
S=$(dirname $(readlink -f $0))
cat $S/jobs_dcl.txt $S/jobs_grid.txt $S/jobs_grid_dcl.txt | NJ=${NJ:-8} bash $S/scripts/runs.sh
echo ALLDONE

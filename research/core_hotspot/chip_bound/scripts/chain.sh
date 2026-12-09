# bash chain.sh : wait for the 4-slot runner (xargs -P 4) to end, then retry failed knob jobs and run
# the combinations with 4 slots (the 1-slot hottest-k runner keeps the total at 5).
D=~/projects/swe3021-toolchain/p2check/chip_bound
cd $D && setsid nohup bash -c 'while pgrep -f "[x]args -P 4" > /dev/null; do sleep 20; done; cat jobs_knob.txt jobs_combo.txt | NJ=4 bash scripts/runs.sh; echo DONE chain >> runs.log' >> runs_launch.out 2>&1 < /dev/null &

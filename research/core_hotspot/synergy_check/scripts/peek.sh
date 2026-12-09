cd ~/projects/swe3021-toolchain/p2check/synergy_check
for f in work/*/*/run.log; do echo "$f: $(head -c 250 $f | tr '\n' ' ')"; done | head -${1:-12}
echo; wc -l < runs.log 2>/dev/null; tail -3 runs.log 2>/dev/null; uptime

# bash miss_lat.sh <app> : stream the HF base stats.txt.gz (not stored) and keep only the
# Ruby sequencer latency summary lines per dump -> $D/misslat/<app>.txt
set -u
REV=49df5148a101967f19c3bc956ca02cdd962337bd
D=~/projects/swe3021-toolchain/p2check/chip_bound; mkdir -p $D/misslat
a=$1
curl -sfL --retry 3 "https://huggingface.co/datasets/seunghaLee/swe3021-p2-inputs/resolve/$REV/results/$a/base/stats.txt.gz" \
 | zcat | grep -E '^(---------- Begin|simTicks|board\.cache_hierarchy\.ruby_system\.(m_latencyHistSeqr|m_missLatencyHistSeqr|m_hitLatencyHistSeqr)::(samples|mean))' \
 > $D/misslat/$a.txt
echo "$a $(grep -c Begin $D/misslat/$a.txt) dumps rc=${PIPESTATUS[0]}"

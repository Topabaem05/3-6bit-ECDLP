#!/bin/sh
cd /private/tmp/claude-501/s/460337186513/scratchpad/chk/mirror/research/r6_m4_redesign/w12_hw_package/tools
export OMP_NUM_THREADS=1 TMPDIR=/private/tmp/claude-501/s/460337186513/scratchpad/chk/tmp
for m in noiseless frames noisy; do
  s=$(date +%s); /Users/topamini/code/양자연구/.venv/bin/python -I -B tests/t8_e2e_aer.py $m > logs/t8_e2e_aer_$m.log 2>&1; echo "t8 $m rc=$? $(($(date +%s)-s))s"
done

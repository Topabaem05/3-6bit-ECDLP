#!/bin/sh
cd /private/tmp/claude-501/s/460337186513/scratchpad/chk/mirror/research/r6_m4_redesign/w12_hw_package/tools
export OMP_NUM_THREADS=1 TMPDIR=/private/tmp/claude-501/s/460337186513/scratchpad/chk/tmp
for t in t1_pinning t2_referee_inputs t3_export t4_budget t5_preflight; do
  s=$(date +%s); /Users/topamini/code/양자연구/.venv/bin/python -I -B tests/$t.py > logs/$t.log 2>&1; echo "$t rc=$? $(($(date +%s)-s))s"
done
s=$(date +%s); /Users/topamini/code/양자연구/.venv/bin/python -I -B tests/t7_equivalence.py 6 6 > logs/t7_equivalence.log 2>&1; echo "t7 rc=$? $(($(date +%s)-s))s"

#!/bin/sh
cd /private/tmp/claude-501/s/460337186513/scratchpad/chk/mirror
export OMP_NUM_THREADS=1 TMPDIR=/private/tmp/claude-501/s/460337186513/scratchpad/chk/tmp W12_SCRATCH=/private/tmp/claude-501/s/460337186513/scratchpad/chk/w12scratch
SP=research/r6_m4_redesign/w12_hw_package/secrets
for t in t1_reblind_unit t2_git_autosync t3_leakscan_public t4_pipeline_compat; do
  s=$(date +%s); /Users/topamini/code/양자연구/.venv/bin/python -I $SP/tests/$t.py > $SP/logs/rerun_$t.log 2>&1; echo "$t rc=$? $(($(date +%s)-s))s"
done

#!/bin/sh
. "$(dirname "$0")/env.sh"
export W12_SCRATCH=$S/w12scratch; mkdir -p $W12_SCRATCH
cd $S/mirrorA
SP=research/r6_m4_redesign/$PK/secrets; mkdir -p $SP/logs $SP/out
for t in t1_reblind_unit t2_git_autosync t3_leakscan_public t4_pipeline_compat; do
  s=$(date +%s); $P -I -B $SP/tests/$t.py > $SP/logs/rerun_$t.log 2>&1; echo "$t rc=$? $(($(date +%s)-s))s"
done

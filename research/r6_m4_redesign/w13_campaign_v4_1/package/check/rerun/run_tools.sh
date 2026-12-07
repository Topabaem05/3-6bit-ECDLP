#!/bin/sh
. "$(dirname "$0")/env.sh"
cd $MA/$PK/tools && mkdir -p logs out
for t in t1_pinning t2_referee_inputs t3_export t4_budget t5_preflight; do
  s=$(date +%s); $P -I -B tests/$t.py > logs/$t.log 2>&1; echo "$t rc=$? $(($(date +%s)-s))s"
done
s=$(date +%s); $P -I -B tests/t7_equivalence.py 6 6 > logs/t7_equivalence.log 2>&1; echo "t7 rc=$? $(($(date +%s)-s))s"

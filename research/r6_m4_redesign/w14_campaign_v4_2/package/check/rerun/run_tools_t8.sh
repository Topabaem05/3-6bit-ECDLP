#!/bin/sh
. "$(dirname "$0")/env.sh"
cd $MA/$PK/tools && mkdir -p logs out
for m in noiseless frames noisy; do
  s=$(date +%s); $P -I -B tests/t8_e2e_aer.py $m > logs/t8_e2e_aer_$m.log 2>&1; echo "t8 $m rc=$? $(($(date +%s)-s))s"
done

#!/bin/sh
# V-eval4 H3 (campaign v4.1) -- reproduction commands.  Simulation only; nothing is submitted to IBM.
# Each step is below the 15-minute cap on this machine (15 cores); e3 runs one process per scenario.
set -e
cd "$(dirname "$0")"
PY=/Users/topamini/code/양자연구/.venv/bin/python
shasum -a 256 ../../../w13_campaign_v4_1/campaign_v4_1.json > logs/sha_start_rerun.txt
$PY -I e1_laws.py         > logs/e1_laws.log 2>&1          # own exact laws, 21 circuits x 9 settings (~40 s)
$PY -I e2_compare.py      > logs/e2_compare.log 2>&1       # side-by-side vs pinned producer modules (~15 s)
for s in K-median K-layered K-median-x1.5; do              # main scenarios, 20,000 trials each (~8.5 min in parallel)
  $PY -I e3_protocol.py $s 20000 500 41207 > logs/e3_$s.log 2>&1 &
done
wait
for s in K-good K-slow K-mcm3 K-mcm5 K-median-x2 K-median-x2.5; do   # report-only, 2,000 trials each
  $PY -I e3_protocol.py $s 2000 500 41207 > logs/e3_$s.log 2>&1 &
done
wait
$PY -I e4_kfg.py 1000000 200000 > logs/e4_kfg.log 2>&1     # KF-G honest false STOP, validity, power (~4 min)
$PY -I e5_negctrl.py 200 > logs/e5_negctrl.log 2>&1        # scalar re-implementation + negative controls (~3 min)
$PY -I e6_prejob_exact.py > logs/e6_prejob_exact.log 2>&1  # exact pre-job DO_NOT_START probabilities (~5 s)
$PY -I e7_results.py > logs/e7_results.log 2>&1            # results.json + verdict
shasum -a 256 ../../../w13_campaign_v4_1/campaign_v4_1.json > logs/sha_end_rerun.txt

#!/bin/bash
cd /Users/topamini/code/양자연구/research/r9_robustness/drift_check
P=/Users/topamini/code/양자연구/.venv/bin/python
while pgrep -f "c1_margins.py rand_0" > /dev/null; do sleep 5; done
OMP_NUM_THREADS=1 $P -I -B c3_campaign_extra.py > logs/c3x.log 2>&1

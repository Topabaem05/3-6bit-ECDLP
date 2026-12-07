#!/bin/bash
# waits for the c3 chain, then runs the remaining single-process jobs (keeps at most 2 worker processes overall)
cd /Users/topamini/code/양자연구/research/r9_robustness/drift_check
P=/Users/topamini/code/양자연구/.venv/bin/python
while pgrep -f "run_c3.sh" > /dev/null; do sleep 5; done
OMP_NUM_THREADS=1 $P -I -B c5_memory.py KM > logs/c5_KM.log 2>&1
OMP_NUM_THREADS=1 $P -I -B c5_memory.py x2 > logs/c5_x2.log 2>&1
OMP_NUM_THREADS=1 $P -I -B c6_markov.py > logs/c6.log 2>&1
OMP_NUM_THREADS=1 $P -I -B c1_margins.py rand_1 > logs/c1_rand_1.log 2>&1

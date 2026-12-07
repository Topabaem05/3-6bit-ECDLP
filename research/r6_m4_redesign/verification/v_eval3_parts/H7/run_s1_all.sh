#!/bin/sh
# H7: run all 13 workers (10 targets, 2 KATs, KF), K-median, 2 x 10^6 Aer shots each, T = 10^4 paired tables per N
cd "$(dirname "$0")"
P=/Users/topamini/code/양자연구/.venv/bin/python
export OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cat logs/s1_jobs.txt | xargs -P 5 -L 1 sh -c "$P -I s1_run.py \$0 \$1 2 1000000 10000" > logs/s1_run.log 2>&1

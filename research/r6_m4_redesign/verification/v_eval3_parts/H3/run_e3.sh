#!/bin/sh
# runs every line "SCENARIO CHUNK TRIALS" of logs/e3_jobs.txt, 5 at a time
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
cat logs/e3_jobs.txt | xargs -P 5 -L 1 sh -c '/Users/topamini/code/양자연구/.venv/bin/python -I e3_protocol.py $0 $1 $2 250 >> logs/e3_protocol.log 2>&1'

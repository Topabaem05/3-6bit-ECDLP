#!/bin/sh
# negative controls of the own protocol implementation (K-median, 200 trials each)
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for n in target_wrong_key target_swap kat_swap canary_swap kf_keyed replica_swap target_grouped_rows; do
  /Users/topamini/code/양자연구/.venv/bin/python -I e3_protocol.py K-median 900 200 100 $n >> logs/e3_negctrl.log 2>&1
done

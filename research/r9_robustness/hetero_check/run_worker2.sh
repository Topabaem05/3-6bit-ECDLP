#!/bin/zsh
# phase 2 (after the machine became contended at ~00:50): reduced device counts, H9 / H9s first.
# usage: ./run_worker2.sh <worker 0|1>
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
PY=/Users/topamini/code/양자연구/.venv/bin/python
cd /Users/topamini/code/양자연구/research/r9_robustness/hetero_check
w=$1
for spec in "H9 60" "H9s 60" "H10 50" "H2 50" "H3 50" "H6 50" "H12 50" "H9 100" "H9s 100" "H10 80" "H3 60"; do
  set -- ${=spec}
  n=0
  while (( n < 40 )); do
    $PY -I -B ck_run.py $1 $2 $w 2 840 >> logs/run_$1_w$w.log 2>&1
    tail -1 logs/run_$1_w$w.log | grep -q "^done" && break
    n=$((n+1))
  done
done
echo "worker $w finished" >> logs/worker2_$w.log

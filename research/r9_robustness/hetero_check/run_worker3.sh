#!/bin/zsh
# phase 3 (load dropped at ~01:26): extend H9 / H9s (paired comparison), H10, H3, H6, H12.
# worker 0 first runs the Aer cross-check (ck_v1_aer.py, 1 thread) so that at most 2 processes run at a time.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
PY=/Users/topamini/code/양자연구/.venv/bin/python
cd /Users/topamini/code/양자연구/research/r9_robustness/hetero_check
w=$1
if [[ $w == 0 ]]; then $PY -I -B ck_v1_aer.py 200000 > logs/ck_v1_aer.log 2>&1; fi
for spec in "H9s 200" "H9 200" "H10 150" "H3 150" "H6 100" "H12 100"; do
  set -- ${=spec}
  n=0
  while (( n < 40 )); do
    $PY -I -B ck_run.py $1 $2 $w 2 840 >> logs/run_$1_w$w.log 2>&1
    tail -1 logs/run_$1_w$w.log | grep -q "^done" && break
    n=$((n+1))
  done
done
echo "worker $w finished" >> logs/worker3_$w.log

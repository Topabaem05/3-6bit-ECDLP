#!/bin/zsh
# usage: ./run_worker.sh <worker 0|1>   (2 workers in total, 1 thread each; each call <= 840 s, re-launched to resume)
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
PY=/Users/topamini/code/양자연구/.venv/bin/python
cd /Users/topamini/code/양자연구/research/r9_robustness/hetero_check
w=$1
for spec in "B_Kmedian 2000" "B_x1.5 2000" "B_x2 2000" "D2_tls_q1 2000" "D2_tls_q4 2000" "D2_cz_12 2000" \
            "D2_cz_34 2000" "D2_ro_ctrl20_r3 2000" "D_ro_ctrl10_r3 2000" \
            "H8 400" "H5 300" "H9 250" "H9s 250" "H10 250" "H3 200" "H6 200" "H12 200" "H2 150"; do
  set -- ${=spec}
  n=0
  while (( n < 30 )); do
    $PY -I -B ck_run.py $1 $2 $w 2 840 >> logs/run_$1_w$w.log 2>&1
    tail -1 logs/run_$1_w$w.log | grep -q "^done" && break
    n=$((n+1))
  done
done
echo "worker $w finished" >> logs/worker_$w.log

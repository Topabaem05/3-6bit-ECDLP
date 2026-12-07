#!/bin/zsh
# Runs every scenario of the hetero track in resumable <= 14-min calls (2 worker processes, 1 thread each).
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
PY=/Users/topamini/code/양자연구/.venv/bin/python
cd /Users/topamini/code/양자연구/research/r9_robustness/hetero
for s in "$@"; do
  for attempt in 1 2 3 4 5 6 7 8; do
    out=$($PY -I -B s1_run.py "$s" ${NDEV:-0} 2 10 840 2>&1 | tee -a "logs/s1_run_${s//\//_}.log" | tail -1)
    echo "$s attempt $attempt: $out"
    case "$out" in *"done chunks"*) n=${out#*done chunks }; a=${n%% /*}; b=${n#*/ }; b=${b%% *}; [ "$a" = "$b" ] && break;; esac
  done
done

#!/bin/zsh
# independent checker OC runs (2 worker processes, 1 BLAS thread each); resumable
cd /Users/topamini/code/양자연구/research/r9_robustness/ldirect_backup_check
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
P=/Users/topamini/code/양자연구/.venv/bin/python
run() { for i in 1 2 3 4 5 6; do $P -I -B c2_oc.py "$@" 780 2 && return 0; done; return 1; }
MAIN=K-median,K-layered,K-median-x1.5,K-median-x2,K-good
run L 8192 $MAIN 10000
run H 8192 $MAIN 10000
run L 8192 K-slow,K-mcm3,K-mcm5,K-median-x2.5 4000
for N in 16384 24576 32768 36864 40960; do run L $N K-median-x1.5 4000; done
run L 16384 K-layered 4000
echo ALL_DONE

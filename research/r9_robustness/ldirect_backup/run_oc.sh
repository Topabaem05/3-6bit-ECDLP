#!/bin/zsh
# run_oc.sh -- chained, resumable OC runs (each python process stops starting chunks after 780 s; at most 2 workers).
# Usage: zsh run_oc.sh STAGE   (STAGE = main | other | nscan)
cd /Users/topamini/code/양자연구/research/r9_robustness/ldirect_backup || exit 1
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2
P=/Users/topamini/code/양자연구/.venv/bin/python
MAIN=K-median,K-layered,K-median-x1.5,K-median-x2,K-good
OTHER=K-slow,K-mcm3,K-mcm5,K-median-x2.5
run() {  # design N settings T
  for i in 1 2 3 4 5 6 7 8; do
    $P -I -B s3_oc.py "$1" "$2" "$3" "$4" 780 2 && return 0
  done
  return 1
}
case "$1" in
  main)
    run L 8192 $MAIN 10000 && run H 8192 $MAIN 10000 ;;
  other)
    run L 8192 $OTHER 4000 && run H 8192 $OTHER 2000 ;;
  nscan)
    for N in 16384 24576 32768 36864 40960; do
      run L $N K-median,K-layered,K-median-x1.5 2000 || exit 1
      run L $N K-median-x2,K-good 1000 || exit 1
    done ;;
esac

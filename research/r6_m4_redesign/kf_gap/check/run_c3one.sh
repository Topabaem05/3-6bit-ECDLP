#!/bin/zsh
# run_c3one.sh CASE SETTING EPS T TAG [loose] -> out/c3/<...>.json (skips if present)
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/kf_gap/check
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
f="out/c3/$1__$2__$3__$5${6:+__$6}.json"
[ -f "$f" ] && exit 0
/Users/topamini/code/양자연구/.venv/bin/python -I -B c3_counter.py "$1" "$2" "$3" "$4" "$5" "$f" $6 >> logs/c3_counter.log 2>&1

#!/bin/sh
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval3_parts/H8
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
tag=$(echo "$@" | tr ' :' '__')
/usr/bin/time -p /Users/topamini/code/양자연구/.venv/bin/python -I t6_pipeline.py "$@" > logs/t6_$tag.log 2>&1

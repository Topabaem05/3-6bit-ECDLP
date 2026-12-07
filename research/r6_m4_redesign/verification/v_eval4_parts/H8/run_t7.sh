#!/bin/zsh
# t7 lanes (simulation only).  usage: ./run_t7.sh LANE
PY=/Users/topamini/code/양자연구/.venv/bin/python
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval4_parts/H8
case $1 in
  1) for g in stress2a stress2b stress2c; do $PY -I -B t7_pipeline.py $g > logs/t7_$g.log 2>&1; done ;;
  2) for g in rec_med rec_oth; do $PY -I -B t7_pipeline.py $g > logs/t7_$g.log 2>&1; done ;;
  3) for g in perm stress1 noncommon honest; do $PY -I -B t7_pipeline.py $g > logs/t7_$g.log 2>&1; done ;;
esac

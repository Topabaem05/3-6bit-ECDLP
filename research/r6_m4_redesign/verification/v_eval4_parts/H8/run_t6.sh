#!/bin/zsh
# t6 parts (simulation only).  usage: ./run_t6.sh LANE
PY=/Users/topamini/code/양자연구/.venv/bin/python
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval4_parts/H8
case $1 in
  1) for p in benign wrong; do $PY -I -B t6_isa_audit.py $p > logs/t6_$p.log 2>&1; done ;;
  2) for p in faults1 faults2; do $PY -I -B t6_isa_audit.py $p > logs/t6_$p.log 2>&1; done ;;
esac

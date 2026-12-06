#!/bin/bash
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w1a_direct
PY=/Users/topamini/code/양자연구/.venv/bin/python
$PY -I s3_lower.py screen 1 2 3 4 5 6 7 8 9 10 > logs/s3_screen.log 2>&1
$PY -I s3b_dproute.py > logs/s3b_dproute.log 2>&1
$PY -I s3c_mmdrel.py > logs/s3c_mmdrel.log 2>&1
echo ALLDONE >> logs/s3c_mmdrel.log

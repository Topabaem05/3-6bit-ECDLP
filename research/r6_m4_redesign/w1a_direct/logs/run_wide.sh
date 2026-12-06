#!/bin/bash
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w1a_direct
PY=/Users/topamini/code/양자연구/.venv/bin/python
export W1A_KEEP=200 W1A_POOL_PREFIX=poolwide
$PY -I s2_candidates.py 1 2 3 4 5 > logs/s2_wide_1-5.log 2>&1
$PY -I s2_candidates.py 6 7 8 9 10 > logs/s2_wide_6-10.log 2>&1
export W1A_LO=80 W1A_HI=200 W1A_OUT=extra_dp3
$PY -I s3d_dp_more.py > logs/s3d_dp3.log 2>&1
echo ALLDONE >> logs/s3d_dp3.log

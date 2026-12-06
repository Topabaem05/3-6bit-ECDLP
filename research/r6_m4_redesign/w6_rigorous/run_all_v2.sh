#!/bin/zsh
# re-run every evaluation with the amended frozen rule (prereg_rule_s.json v2)
set -e
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w6_rigorous
export OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
P=/Users/topamini/code/양자연구/.venv/bin/python
W=${1:-10}
$P -I s0_selftest.py > logs/v2_s0.log 2>&1
$P -I s5_power.py $W > logs/v2_s5.log 2>&1
$P -I s5b_margins.py 6 > logs/v2_s5b.log 2>&1
$P -I s7_recommend.py $W > logs/v2_s7.log 2>&1
$P -I s3_validity.py $W > logs/v2_s3.log 2>&1
$P -I s3c_ftie.py $W > logs/v2_s3c.log 2>&1
NS=$($P -I -c "import json;print(json.load(open('out/s7_recommend.json'))['N_S'])")
$P -I s6_nulls.py $NS $W 100000 > logs/v2_s6_NS.log 2>&1
$P -I s6_nulls.py 16384 $W 100000 > logs/v2_s6_16384.log 2>&1
$P -I s6_nulls.py 32768 $W 100000 > logs/v2_s6_32768.log 2>&1
$P -I s8_results.py > logs/v2_s8.log 2>&1
echo ALLDONE

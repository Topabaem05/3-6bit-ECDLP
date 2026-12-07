#!/bin/zsh
# sequential MC runner (kf_gap/mitigation); each invocation stays well under 15 min of wall time per chunk
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/kf_gap/mitigation
PY="/Users/topamini/code/양자연구/.venv/bin/python -I -B"
until grep -q "^done" logs/m2_stress_main_c0.log; do sleep 5; done
$PY m2_mc.py stress_main out/m2_stress_main_c1.json 6 1 2 > logs/m2_stress_main_c1.log 2>&1
$PY m2_mc.py honest out/m2_honest.json 6 > logs/m2_honest.log 2>&1
$PY m2_mc.py stress_maps out/m2_stress_maps_c0.json 6 0 2 > logs/m2_stress_maps_c0.log 2>&1
$PY m2_mc.py stress_maps out/m2_stress_maps_c1.json 6 1 2 > logs/m2_stress_maps_c1.log 2>&1
$PY m2_mc.py inversion out/m2_inversion.json 6 > logs/m2_inversion.log 2>&1
$PY m2_mc.py kf_extra out/m2_kf_extra.json 6 > logs/m2_kf_extra.log 2>&1
echo ALLDONE

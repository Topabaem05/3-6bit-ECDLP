#!/bin/bash
# sequential MC runner (kf_gap/mitigation); every invocation is a chunk well under 15 min wall time
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/kf_gap/mitigation || exit 1
PY=(/Users/topamini/code/양자연구/.venv/bin/python -I -B)
"${PY[@]}" m2_mc.py honest out/m2_honest_c0.json 6 0 2 > logs/m2_honest_c0.log 2>&1
"${PY[@]}" m2_mc.py honest out/m2_honest_c1.json 6 1 2 > logs/m2_honest_c1.log 2>&1
"${PY[@]}" m2_mc.py stress_maps out/m2_stress_maps_c0.json 6 0 2 > logs/m2_stress_maps_c0.log 2>&1
"${PY[@]}" m2_mc.py stress_maps out/m2_stress_maps_c1.json 6 1 2 > logs/m2_stress_maps_c1.log 2>&1
"${PY[@]}" m2_mc.py inversion out/m2_inversion.json 6 > logs/m2_inversion.log 2>&1
"${PY[@]}" m2_mc.py kf_extra out/m2_kf_extra.json 6 > logs/m2_kf_extra.log 2>&1
echo ALLDONE

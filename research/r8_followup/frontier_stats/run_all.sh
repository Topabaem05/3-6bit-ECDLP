#!/bin/sh
# FR-S reproduction (simulation only).  Run from this directory:  sh run_all.sh
# Inputs are project files only (no downloaded code or data):
#   W6a frozen rule + visibility fits, W4 exact dmsim laws.
set -e
PY=/Users/topamini/code/양자연구/.venv/bin/python
W6=/Users/topamini/code/양자연구/research/r6_m4_redesign/w6_rigorous
W4=/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval/out/s2_noise.npz
cd "$(dirname "$0")"
mkdir -p out logs
$PY -I f0_selftest.py "$W4" "$W6"                                   | tee logs/f0_selftest.log
$PY -I f1_alpha.py                                                  | tee logs/f1_alpha.log
$PY -I f2_family.py "$W6/prereg_rule_s.json" "$W6/out/s1_visfit.json" "$W4" | tee logs/f2_family.log
$PY -I f2b_extra_stage.py out/f2_family.json                         | tee logs/f2b.log
$PY -I f3_power.py out/f2_family.json s1 7 1000                     | tee logs/f3_stage1.log
$PY -I f3_power.py out/f2_family.json s2 7 1000 500                 | tee logs/f3_stage2.log
$PY -I f4_candidate.py out/f2_family.json out/f3_stage1.json        | tee logs/f4_candidate.log
$PY -I f5_validity.py out/f2_family.json 7                          | tee logs/f5_validity.log
$PY -I f9_results.py                                                | tee logs/f9_results.log
shasum -a 256 rule_sr.py f*.py out/*.json > HASHES.sha256

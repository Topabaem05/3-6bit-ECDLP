#!/bin/bash
# chain of campaign scenarios (one process at a time)
cd /Users/topamini/code/양자연구/research/r9_robustness/drift_check
P=/Users/topamini/code/양자연구/.venv/bin/python
while read -r s n; do
  OMP_NUM_THREADS=1 $P -I -B c3_campaign.py "$s" "$n" > "logs/c3_${s}.log" 2>&1
done <<LIST
base_KM 1000
X_e01_0.5_pubwin_B 2000
X_e01_0.6_pubwin_B 2000
X_e01_0.7_pubwin_B 2000
ADV_e01_0.6_shotmix0.7_targets 1000
ADV_e01_0.6_D1rows_mix_targets 1000
X_e01_0.5_shotmix0.7_B 1000
X_e01_0.6_shotmix0.7_B 1000
AB_A1_B4 1000
AB_A1_B2 1000
LIST

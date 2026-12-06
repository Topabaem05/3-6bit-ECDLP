#!/bin/zsh
cd /Users/topamini/code/양자연구/research/r4_subblock_math
for kc in "5 0" "5 1" "4 0" "4 1" "4 2" "4 3" "4 4" "4 5" "4 6" "4 7" "4 8"; do
  /Users/topamini/code/양자연구/.venv/bin/python -I m3_cz_cost_sat.py 13 ${=kc} 900
done

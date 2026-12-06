cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w1c_reachable
PY=/Users/topamini/code/양자연구/.venv/bin/python
for spec in "2 T5" "2 path5" "3 T5" "3 path5" "4 T5" "4 path5"; do
  m=${spec%% *}; lay=${spec##* }
  # wait until the a1more run of this (m, layout) has finished for all 12 orbit representatives
  while [ $(ls out/sols/${m}_1_${lay}_*.json 2>/dev/null | wc -l) -lt 12 ] || ls out/sols/${m}_1_${lay}_*.lock >/dev/null 2>&1 || [ $(grep -l beam_w128_s7 out/sols/${m}_1_${lay}_*.json 2>/dev/null | wc -l) -lt 12 ]; do sleep 30; done
  W1C_THREADS=4 W1C_LBMAX=8 W1C_LBTIME=900 $PY -I -u src/s1_search.py $m 1 $lay lb
done

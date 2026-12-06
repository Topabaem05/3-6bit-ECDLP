cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w1c_reachable
for spec in "2 path5" "3 T5" "3 path5"; do
  m=${spec%% *}; lay=${spec##* }
  W1C_THREADS=5 /Users/topamini/code/양자연구/.venv/bin/python -I -u src/s1_search.py $m 1 $lay a1
  W1C_THREADS=5 /Users/topamini/code/양자연구/.venv/bin/python -I -u src/s1_search.py $m 1 $lay a1more
done

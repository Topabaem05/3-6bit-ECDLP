cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w1c_reachable
PY=/Users/topamini/code/양자연구/.venv/bin/python
for lay in T5 path5; do
  # wait until all 12 m_a=3 a2 records of this layout have their three beam runs
  while [ $(grep -l beam_w32_s3 out/sols/3_2_${lay}_*.json 2>/dev/null | wc -l) -lt 12 ]; do sleep 30; done
  W1C_THREADS=${A3THREADS:-6} $PY -I -u src/s1_search.py 4 3 $lay a3h
done

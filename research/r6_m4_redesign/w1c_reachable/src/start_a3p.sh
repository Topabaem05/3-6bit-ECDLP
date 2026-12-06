cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w1c_reachable
while [ $(grep -l beam_w32_s3 out/sols/3_2_path5_*.json 2>/dev/null | wc -l) -lt 12 ]; do sleep 10; done
date
env W1C_THREADS=6 W1C_TLIM=240 /Users/topamini/code/양자연구/.venv/bin/python -I -u src/s1_search.py 4 3 path5 a3hb

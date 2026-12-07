#!/bin/zsh
# second batch: more K-good worst-case chunks; map2_8 below eps 0.5 where canaries may not fire
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/kf_gap/check
xargs -P 5 -L 1 ./run_one.sh <<'LIST'
K-good copy_mul10 0.4725 5000 c4
K-good copy_mul10 0.4725 5000 c5
K-good copy_mul10 0.4725 5000 c6
K-good copy_mul10 0.4725 5000 c7
K-median map2_8 0.40 5000 c0
K-median map2_8 0.43 5000 c0
K-median map2_8 0.45 5000 c0
K-median map2_8 0.47 5000 c0
K-median map2_8 0.48 5000 c0
K-median map2_8 0.49 5000 c0
K-median copy_mul10 0.3925 5000 c0
LIST
echo ALLDONE_B >> logs/c1_protocol.log

#!/bin/zsh
# c1 runs, 5 in parallel; each run < ~6 min.  Lines: SETTING NOISE EPS T TAG [targets_only]
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/kf_gap/check
xargs -P 5 -L 1 ./run_one.sh <<'LIST'
K-good copy_mul10 0.4725 5000 c0
K-good copy_mul10 0.4725 5000 c1
K-good copy_mul10 0.4725 5000 c2
K-good copy_mul10 0.4725 5000 c3
K-median copy_mul10 0.3725 5000 c0
K-median copy_mul10 0.3725 5000 c1
K-median copy_mul10 0.3725 5000 c2
K-median copy_mul10 0.3725 5000 c3
K-median map2_8 0.5 5000 c0
K-median map2_8 0.5 5000 c1
K-median map2_8 0.5 5000 c2
K-median map2_8 0.5 5000 c3
K-layered copy_mul10 0.3075 5000 c0
K-layered copy_mul10 0.3075 5000 c1
K-median none 0 2500 c0
K-median none 0 2500 c1
K-layered none 0 2500 c0
K-layered none 0 2500 c1
K-median-x1.5 none 0 2500 c0
K-median-x1.5 none 0 2500 c1
K-median N1_copy 0.2 1000 ctl targets_only
K-median N1_copy 0.24 2000 c0
LIST
echo ALLDONE >> logs/c1_protocol.log

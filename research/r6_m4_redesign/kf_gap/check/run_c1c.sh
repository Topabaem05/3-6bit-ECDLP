#!/bin/zsh
# third batch: spot checks of the stress track's requested grid (copy_id = N1_copy, copy_neg = N2_mirror) + extra c3 cases
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/kf_gap/check
xargs -P 3 -L 1 ./run_one.sh <<'LIST'
K-layered N1_copy 0.1 4000 g0
K-layered N2_mirror 0.1 4000 g0
K-median N1_copy 0.2 4000 g0
K-median N1_copy 0.1 4000 g0
LIST
xargs -P 3 -L 1 ./run_c3one.sh <<'LIST'
vneg_circuits_noKAT K-good 0.62 2000 c0
vneg_circuits_noKAT K-layered 0.62 2000 c0
vneg_circuits_noKAT K-median 0.62 2000 c1
LIST
echo ALLDONE_C > logs/c1c.done

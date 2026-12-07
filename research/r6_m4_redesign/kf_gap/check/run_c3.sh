#!/bin/zsh
# c3 counterexample runs, 4 in parallel.  Lines: CASE SETTING EPS T TAG [loose]
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/kf_gap/check
xargs -P 4 -L 1 ./run_c3one.sh <<'LIST'
honest K-median 0 1000 c0
vneg_all K-median 0.7 2000 c0
vneg_circuits_noKAT K-median 0.55 2000 c0
vneg_circuits_noKAT K-median 0.58 2000 c0
vneg_circuits_noKAT K-median 0.6 2000 c0
vneg_circuits_noKAT K-median 0.62 2000 c0
vneg_circuits_noKAT K-median 0.65 2000 c0
vneg_circuits_noKAT K-median 0.7 2000 c0
vneg_circuits_noKAT K-median 0.8 2000 c0
slot_copy_mirror K-median 0.18 2000 c0
slot_copy_mirror K-median 0.2 2000 c0
slot_copy_mirror K-median 0.22 2000 c0
slot_copy_mirror K-median 0.26 2000 c0
slot_copy_mirror_tgt K-median 0.18 2000 c0
slot_copy_mirror_tgt K-median 0.2 2000 c0
slot_copy_mirror_tgt K-median 0.22 2000 c0
slot_copy_mirror_tgt K-median 0.26 2000 c0
u5_all K-median 0.8 2000 c0
v5_all K-median 0.7 2000 c0
u5_all_cansafe K-median 0.75 2000 c0
u5_all_cansafe K-median 0.8 2000 c0
u5_all_cansafe K-median 0.85 2000 c0
copy_tgt_only K-median 0.2 2000 c0
copy_tgt_only K-median 0.24 2000 c0
copy_tgt_only K-median 0.3 2000 c0
copy_tgt_only K-median 0.3 4000 c0 loose
copy_tgt_only K-median 0.4 4000 c0 loose
vneg_all K-median 0.8 2000 c0 loose
LIST
echo ALLDONE_C3 >> logs/c3_counter.log

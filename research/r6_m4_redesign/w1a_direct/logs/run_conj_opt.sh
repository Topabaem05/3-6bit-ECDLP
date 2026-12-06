#!/bin/bash
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w1a_direct
/usr/bin/time -l out/conj4 7 26 3 400 14 1 3 1 3 6 < out/targets.txt > cand/conj_opt_Ru7_Rc26.jsonl 2> logs/conj_opt_Ru7_Rc26.time
/usr/bin/time -l out/bfs4_dc 6 6 1 300 14 < out/targets.txt > cand/bfs_wit_s1_300.jsonl 2> logs/bfs_wit_s1_300.time

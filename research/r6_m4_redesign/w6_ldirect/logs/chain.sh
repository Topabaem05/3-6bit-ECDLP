#!/bin/zsh
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w6_ldirect
P=/Users/topamini/code/양자연구/.venv/bin/python
until grep -q "EXIT" logs/s5_run_Kmedian_1e6.log; do sleep 5; done
W6_THREADS=6 $P -I s5_aer.py run K-layered 1000000 > logs/s5_run_Klayered_1e6.log 2>&1; echo EXIT $? >> logs/s5_run_Klayered_1e6.log
W6_THREADS=6 $P -I s5_aer.py run K-median 10000000 > logs/s5_run_Kmedian_1e7.log 2>&1; echo EXIT $? >> logs/s5_run_Kmedian_1e7.log
for s in K-good K-slow K-mcm3 K-mcm5 K-median-x1.5 K-median-x2 K-median-x2.5; do
  W6_THREADS=6 $P -I s5_aer.py run $s 1000000 >> logs/s5_run_supp.log 2>&1
done
echo EXIT $? >> logs/s5_run_supp.log
echo CHAIN_DONE > logs/chain.done

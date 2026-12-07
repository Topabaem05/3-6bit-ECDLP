#!/bin/zsh
# re-run of every H3 scenario (after the p-tail bookkeeping fix in engine.py)
PY=/Users/topamini/code/양자연구/.venv/bin/python
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval5_parts/H3H5
for fam in honest honest-noprobe; do
  for s in K-median K-layered K-median-x1.5; do $PY -I s3_h3.py $s 10000 $fam 100 > logs/s3_${fam}_$s.log 2>&1; done
  for s in K-good K-slow K-mcm3 K-mcm5 K-median-x2 K-median-x2.5; do $PY -I s3_h3.py $s 2000 $fam 100 > logs/s3_${fam}_$s.log 2>&1; done
done
echo done > logs/run_s3_all.done

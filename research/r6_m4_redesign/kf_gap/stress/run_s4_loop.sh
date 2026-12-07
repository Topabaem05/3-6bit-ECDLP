#!/bin/zsh
# resumable driver: each invocation of s4_factorized.py stops starting new batches after 780 s; rerun until all cells exist
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/kf_gap/stress
PY=/Users/topamini/code/양자연구/.venv/bin/python
CELLS=${1:-out/s4_cells.json}
NW=${2:-4}
T=${3:-10000}
for i in $(seq 1 30); do
  OMP_NUM_THREADS=1 $PY -I -B s4_factorized.py run $CELLS $NW $T 780 out/s4 >> logs/s4_factorized.log 2>&1
  n_need=$($PY -I -B -c "import json,os; c=json.load(open('$CELLS')); print(sum(not os.path.exists('out/s4/%s__%s__%.4f.json'%(x['setting'],x['variant'],float(x['eps']))) for x in c))")
  echo "loop $i remaining $n_need" >> logs/s4_factorized.log
  [ "$n_need" = "0" ] && break
done
OMP_NUM_THREADS=1 $PY -I -B s4_factorized.py merge out/s4 >> logs/s4_factorized.log 2>&1
echo DONE >> logs/s4_factorized.log

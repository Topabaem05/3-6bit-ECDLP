#!/bin/zsh
# c1 runs: each line = SETTING NOISE EPS T TAG [targets_only]; 5 processes in parallel, each < ~6 min
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/kf_gap/check
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
PY="/Users/topamini/code/양자연구/.venv/bin/python -I -B"
cat <<'LIST' | while read s n e t g x; do echo "$s $n $e $t $g $x"; done | xargs -P 5 -L 1 zsh -c 'f=out/c1/${0}__${1}__${2}__${4}${5:+__$5}.json; [ -f $f ] || '"$PY"' c1_protocol.py $0 $1 $2 $3 $4 $f $5 >> logs/c1_protocol.log 2>&1'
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
echo done >> logs/c1_protocol.log

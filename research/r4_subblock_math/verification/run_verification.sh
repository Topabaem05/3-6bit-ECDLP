#!/bin/zsh
# Re-runs every check in this verification folder (independent scripts + isolated re-run of the R4 scripts).
# The R4 scripts are COPIED to rerun/w/scripts (outputs go to rerun/w/scripts/out, the researcher's out/ is untouched);
# rerun/original is a symlink to the read-only package so the copied scripts find it at HERE.parent.parent/original.
set -e
V=/Users/topamini/code/양자연구/research/r4_subblock_math/verification
PY=/Users/topamini/code/양자연구/.venv/bin/python
cd $V
$PY -I v_inverter_mitm.py        # ~90 s : F11 min 10 / F13 min 11 by numpy meet-in-the-middle
$PY -I v_anf_rank.py             # <1 s  : non-affine ANF ranks + lemma random test
$PY -I v_parity_group.py         # ~5 s  : A_16, parity
$PY -I v_inverter_transpile.py   # ~5 s  : Qiskit CZ counts of the inverter circuits
$PY -I v_qasm_counts.py          # ~5 s  : QASM CZ / depth (own parser + Qiskit on patched in-memory copy)
$PY -I v_m1_qiskit.py            # ~2 s  : M1 adder as 256x256 Qiskit Operator
$PY -I v_f127.py                 # <1 s  : F_127 squaring, pebbling (2 models), in-place inversion parity
$PY -I v_curves_tau.py           # ~2 s  : curves, tau_cert, statevector swap identity
$PY -I v_package_text_checks.py  # ~2 s  : imports, 616-clause recount, HTML z3 stub semantics
$PY -I v_html_vs_roadmap.py      # <1 s  : cross-source CZ/depth/tau table
# isolated re-run of the researcher's scripts
mkdir -p rerun/w/scripts/out
[ -e rerun/original ] || ln -s /Users/topamini/code/양자연구/original rerun/original
cp ../*.py ../*.cpp rerun/w/scripts/
cd rerun/w/scripts
for s in m1_adder_real_gates m6_f127_inversion curves_parameters tau_cert_analysis catalogue_consistency \
         bfs_layers_crosscheck m1_routing_estimate m3_modadder_construction; do $PY -I $s.py > out/$s.stdout; done
clang++ -O3 -std=c++17 -o out/bfs4_exact bfs4_exact.cpp
clang++ -O3 -std=c++17 -o out/cz_cost_f11 cz_cost_f11.cpp
out/bfs4_exact 5 5 0 11 > out/bfs_S5E5.json            # ~7 s
out/bfs4_exact 6 6 1 13 > out/bfs_S6E6X1_p13.json      # ~3 min
out/cz_cost_f11 > out/cz_cost_f11.json                 # ~2 min
$PY -I m3_exact_synthesis_sat.py 11 9 900  > out/sat_p11_n9.log    # UNSAT ~30 s
$PY -I m3_exact_synthesis_sat.py 11 10 900 > out/sat_p11_n10.log   # SAT ~11 s
$PY -I m3_cz_cost_sat.py 11 3 2 900 > out/czsat_11_3_2.log          # UNSAT
$PY -I m3_cz_cost_sat.py 11 3 3 900 > out/czsat_11_3_3.log          # SAT
$PY -I m3_cz_cost_sat.py 13 4 3 900 > out/czsat_13_4_3.log          # UNSAT ~2 min
$PY -I peres_cz_numeric.py 120 > out/peres.log                      # ~70 s
for f in out/*.json; do b=$(basename $f); [ -f ../../../../out/$b ] && (cmp -s $f ../../../../out/$b && echo "SAME $b" || echo "DIFF $b"); done

#!/bin/zsh
cd /private/tmp/claude-501/s/460337186513/scratchpad/chk/mirror/research/r6_m4_redesign/w12_hw_package/audit_tests
export OMP_NUM_THREADS=1 TMPDIR=/private/tmp/claude-501/s/460337186513/scratchpad/chk/tmp
run() { s=$(date +%s); "$@" > logs/rerun_$(echo $2 $3 | tr ' ./' '___').log 2>&1; echo "$2 $3 rc=$? $(($(date +%s)-s))s"; }
run /Users/topamini/code/양자연구/.venv/bin/python -I s0_provenance.py
run /Users/topamini/code/양자연구/.venv/bin/python -I t0_selftest.py
run /Users/topamini/code/양자연구/.venv/bin/python -I t1_baseline_benign.py 8
run /Users/topamini/code/양자연구/.venv/bin/python -I t2_faults.py prescreen 5
run /Users/topamini/code/양자연구/.venv/bin/python -I t2_faults.py targets_a 8
run /Users/topamini/code/양자연구/.venv/bin/python -I t2_faults.py others 8
run /Users/topamini/code/양자연구/.venv/bin/python -I t4_instrument_xcheck.py 8
run /Users/topamini/code/양자연구/.venv/bin/python -I t5_cli_e2e.py /private/tmp/claude-501/s/460337186513/scratchpad/chk/audit_work

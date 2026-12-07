#!/bin/zsh
. "$(dirname "$0")/env.sh"
cd $MA/$PK/audit_tests && mkdir -p logs out
run() { s=$(date +%s); "$@" > logs/rerun_$(echo $4 $5 | tr ' ./' '___').log 2>&1; echo "$4 $5 rc=$? $(($(date +%s)-s))s"; }
run $P -I -B s0_provenance.py
run $P -I -B t0_selftest.py
run $P -I -B t1_baseline_benign.py 8
run $P -I -B t2_faults.py prescreen 5
run $P -I -B t2_faults.py targets_a 8
run $P -I -B t2_faults.py others 8
run $P -I -B t4_instrument_xcheck.py 8
run $P -I -B t5_cli_e2e.py $S/audit_work

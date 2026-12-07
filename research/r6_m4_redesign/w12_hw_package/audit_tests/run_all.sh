#!/bin/zsh
# audit_tests (w12_hw_package): reproduce every result of this part.  Simulation only; no IBM contact, no credentials.
# Each step is a separate computation (each < ~15 min wall on an unloaded 15-core machine; under load 150-230 several
# steps took 10-25 min).  Outputs: out/*.json, results.json; logs in logs/.
set -e
cd "$(dirname "$0")"
P=/Users/topamini/code/양자연구/.venv/bin/python
export OMP_NUM_THREADS=1
$P -I s0_provenance.py                                   # vendor copy of the registered audit + sha256 provenance
$P -I t0_selftest.py               > logs/t0_selftest.log 2>&1   # parser / emitter / laws / graph / compiler checks
$P -I t1_baseline_benign.py 10     > logs/t1_baseline_benign.log 2>&1   # 5 snapshots, levels 0-3, benign edits
$P -I t1b_init_sched.py 6          > logs/t1b_init_sched.log 2>&1       # qubits_initially_zero=True, scheduling
$P -I t2_faults.py prescreen 5     > logs/t2_prescreen.log 2>&1         # all 720 one-stage-constant errors (laws)
$P -I t2_faults.py targets_a 10    > logs/t2_targets_a.log 2>&1         # fault matrix, targets keys 1-3
$P -I t2_faults.py targets_b 10    > logs/t2_targets_b.log 2>&1         # keys 4-6
$P -I t2_faults.py targets_c 10    > logs/t2_targets_c.log 2>&1         # keys 7-10
$P -I t2_faults.py others 8        > logs/t2_others.log 2>&1            # KATs, KF, CALA..CALD
$P -I t2_faults.py placement_extra 4 > logs/t2_placement_extra.log 2>&1 # placement with another hub (17 circuits)
$P -I t3_runtime_job.py 2          > logs/t3_runtime_job.log 2>&1       # runtime per circuit, job-level verdicts
$P -I t4_instrument_xcheck.py 8    > logs/t4_instrument_xcheck.log 2>&1 # independent instrument cross-check (Aer)
# referee CLI end to end; WORK must be OUTSIDE the repository (ID-named ISA files and sealed outputs go there)
WORK=${WORK:-$(mktemp -d)}
$P -I t5_cli_e2e.py "$WORK"        > logs/t5_cli_e2e.log 2>&1
$P -I t9_results.py                > logs/t9_results.log 2>&1           # results.json + leak scan

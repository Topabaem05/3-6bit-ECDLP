#!/bin/sh
# R5: reproduce every number (order matters: timing -> signal -> budget -> others -> build)
set -e
PY=/Users/topamini/code/양자연구/.venv/bin/python
cd "$(dirname "$0")"
$PY -I r5_qasm_timing.py
$PY -I r5_signal_shots.py
$PY -I r5_schedule_budget.py
$PY -I r5_html_audit.py
$PY -I r5_embedded_z3_stub_check.py
$PY -I r5_literature_numbers.py
$PY -I r5_build_results.py

#!/bin/sh
# w13_campaign_v4_1/package/tools (copy of w12_hw_package/tools + w13 fixes) -- reproduction commands (simulation only; nothing is submitted to IBM; no credentials).
set -e
cd "$(dirname "$0")"
PY=/Users/topamini/code/양자연구/.venv/bin/python
export OMP_NUM_THREADS=1
$PY -I -B tests/t1_pinning.py          > logs/t1_pinning.log 2>&1         # item 1: mandatory campaign sha256
$PY -I -B tests/t2_referee_inputs.py   > logs/t2_referee_inputs.log 2>&1  # item 2: referee input cross-check
$PY -I -B tests/t3_export.py           > logs/t3_export.log 2>&1          # item 3: metadata ids, pairing (Aer toy)
$PY -I -B tests/t4_budget.py           > logs/t4_budget.log 2>&1          # item 4: rolling cap / forecast rule
$PY -I -B tests/t5_preflight.py        > logs/t5_preflight.log 2>&1       # item 5: pre-run allow-list check
$PY -I -B tests/t7_equivalence.py 6 6  > logs/t7_equivalence.log 2>&1     # frozen vs hardened, 216 law-level campaigns
$PY -I -B tests/t8_e2e_aer.py noiseless > logs/t8_e2e_aer_noiseless.log 2>&1   # Aer e2e + tamper matrix (~5 min)
$PY -I -B tests/t8_e2e_aer.py noisy     > logs/t8_e2e_aer_noisy.log 2>&1       # Aer e2e with noise (~15 min)
$PY -I -B tests/t8_e2e_aer.py frames    > logs/t8_e2e_aer_frames.log 2>&1      # amendment hook F = 2 (~7 min)
$PY -I -B s9_results.py                                                   # results.json, PROVENANCE.json, TOOLS_MANIFEST.json

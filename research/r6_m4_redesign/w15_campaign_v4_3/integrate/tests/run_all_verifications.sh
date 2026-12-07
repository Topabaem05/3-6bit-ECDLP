#!/bin/zsh
# run_all_verifications.sh -- Sequential full verification suite (V1..V6) against the final
# integrated USER_PACKAGE/ and campaign_v4_3_DRAFT.json. Strictly <= 3 CPU cores at every stage;
# cleans up every /tmp/v43_integrate_* directory as soon as it is no longer needed.
set -euo pipefail
INT="/Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/integrate"
PY="/Users/topamini/code/양자연구/.venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=2
export VECLIB_MAXIMUM_THREADS=2
export OPENBLAS_NUM_THREADS=2

mkdir -p "$INT/out" "$INT/logs"
rm -rf /tmp/v43_integrate_v1 /tmp/v43_integrate_tamper /tmp/v43_integrate_aer /tmp/v43_integrate_rehearsal

echo "=== [V1] check_user_package + readback-instance + stubenv & UX ==="
"$PY" -I -B "$INT/tests/v1_package_and_ux.py" --scratch /tmp/v43_integrate_v1 --out "$INT/out/v1_package_and_ux.json"
rm -rf /tmp/v43_integrate_v1

echo "=== [V3a] bytecode & tamper suite ==="
"$PY" -I -B "$INT/tests/v3_tamper.py" /tmp/v43_integrate_tamper "$INT/out/v3_tamper.json"
rm -rf /tmp/v43_integrate_tamper

echo "=== [V3b] p-value exception fallback suite ==="
"$PY" -I -B "$INT/tests/v3_pvalue.py" "$INT/out/v3_pvalue.json"

echo "=== [V6] real offline Qiskit Aer P1 + PRE + Job A/B circuit smoke ==="
"$PY" -I -B "$INT/tests/v6_aer_smoke.py" --scratch /tmp/v43_integrate_aer --out "$INT/out/v6_aer_smoke.json"
rm -rf /tmp/v43_integrate_aer

echo "=== [V2] mandatory rehearsal via r6env.sh / r6py ==="
zsh "$INT/tests/v2_rehearsal.sh" /tmp/v43_integrate_rehearsal "$INT/out/v2_rehearsal.json" > "$INT/logs/v2_rehearsal.log" 2>&1
tail -15 "$INT/logs/v2_rehearsal.log"

echo "=== [V4] full 7,257,600 sigma enumeration over all rehearsal return packages ==="
OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  "$PY" -I -B "$INT/tests/v4_sigma_enum.py" \
  --run /tmp/v43_integrate_rehearsal/home/r6_v43_rehearsal_tmp/run \
  --workers 3 --out "$INT/out/v4_sigma_enum.json"
rm -rf /tmp/v43_integrate_rehearsal

echo "=== [V5] full-procedure OC check (10,000 campaigns x 3 settings) ==="
OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  "$PY" -I -B "$INT/tests/v5_oc_check.py" \
  --trials 10000 --chunk 250 --workers 2 --out "$INT/out/v5_oc_check.json"

echo "=== ALL 6 VERIFICATIONS PASSED ==="

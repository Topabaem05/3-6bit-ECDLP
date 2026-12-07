# Campaign v4.3 Integration Commands (Decision H-D8)

All commands run strictly offline/stub-only (never contact IBM, never read credentials, never run git), using isolated no-bytecode Python with at most 3 CPU cores total:

```zsh
PY="/Users/topamini/code/양자연구/.venv/bin/python"
W15="/Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3"
INT="$W15/integrate"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2
```

## 1. Build `campaign_v4_3_DRAFT.json` + `.sha256` & Unified `THEOREM_v4_2.md` Edits

```zsh
"$PY" -I -B "$INT/build_draft_registration.py"
"$PY" -I -B "$INT/build_theory_edits.py"
```

Outputs:
- `w15_campaign_v4_3/campaign_v4_3_DRAFT.json` + `.sha256`
- `w15_campaign_v4_3/integrate/out/draft_build_report.json`
- `w15_campaign_v4_3/integrate/out/theory_edits_unified.json` (dry-verified against `w14_campaign_v4_2/theory/THEOREM_v4_2.md` without modifying it)

## 2. Full Verification Suite (V1–V6, sequential, all scratch under `/tmp/v43_integrate_*`)

Single end-to-end runner:

```zsh
zsh "$INT/tests/run_all_verifications.sh" > "$INT/logs/run_all_verifications.log" 2>&1
```

Or run individually:

### V1. `check_user_package.py` + `readback-instance` + `--phase stubenv` & UX

```zsh
"$PY" -I -B "$INT/tests/v1_package_and_ux.py" \
  --scratch /tmp/v43_integrate_v1 \
  --out "$INT/out/v1_package_and_ux.json"
rm -rf /tmp/v43_integrate_v1
```

### V2. Mandatory Rehearsal (`rehearsal_v42.py --phase all` via `r6env.sh` / `r6py`)

```zsh
zsh "$INT/tests/v2_rehearsal.sh" /tmp/v43_integrate_rehearsal "$INT/out/v2_rehearsal.json" \
  > "$INT/logs/v2_rehearsal.log" 2>&1
```

*(Keep `/tmp/v43_integrate_rehearsal` until V4 completes, then `rm -rf /tmp/v43_integrate_rehearsal`.)*

### V3. Bytecode & Tamper Suite + `p = NOT COMPUTED` Exception Fallback Suite

```zsh
"$PY" -I -B "$INT/tests/v3_tamper.py" /tmp/v43_integrate_tamper "$INT/out/v3_tamper.json"
rm -rf /tmp/v43_integrate_tamper

"$PY" -I -B "$INT/tests/v3_pvalue.py" "$INT/out/v3_pvalue.json"
```

### V4. Full 10! × 2! = 7,257,600 σ-Enumeration Across All Rehearsal Return Packages

```zsh
OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  "$PY" -I -B "$INT/tests/v4_sigma_enum.py" \
  --run /tmp/v43_integrate_rehearsal/home/r6_v43_rehearsal_tmp/run \
  --workers 3 \
  --out "$INT/out/v4_sigma_enum.json"
rm -rf /tmp/v43_integrate_rehearsal
```

### V5. Full-Procedure OC Check (10,000 Campaigns × 3 Settings on Integrated `s3_probe.py` + `DRAFT`)

```zsh
OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  "$PY" -I -B "$INT/tests/v5_oc_check.py" \
  --trials 10000 --chunk 250 --workers 2 \
  --out "$INT/out/v5_oc_check.json"
```

### V6. Real Offline Qiskit Aer P1 + PRE + Job A/B Circuit Smoke Check

```zsh
"$PY" -I -B "$INT/tests/v6_aer_smoke.py" \
  --scratch /tmp/v43_integrate_aer \
  --out "$INT/out/v6_aer_smoke.json"
rm -rf /tmp/v43_integrate_aer
```

## 3. Final Hygiene & Untouched-Baseline Verification

```zsh
find "$W15" \( -name '__pycache__' -o -name '*.pyc' -o -name '*.pyo' \)
ls -d /tmp/v43_integrate_* 2>/dev/null || echo "NO_TMP_LEFT"
shasum -a 256 \
  "$W15/../w14_campaign_v4_2/campaign_v4_2.json" \
  "$W15/../w14_campaign_v4_2/theory/THEOREM_v4_2.md" \
  "$W15/campaign_v4_3_DRAFT.json"
```

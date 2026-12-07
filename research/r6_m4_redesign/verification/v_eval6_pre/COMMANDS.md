# Commands Used for Independent Pre-Freeze Spot Check (`v_eval6_pre`)

All commands ran strictly with simulation/stubs only (no IBM network access, no credentials, no git commands, no edits outside `verification/v_eval6_pre/` and temporary `/tmp/v43_eval6_pre_*` directories).

## 0. Verify DRAFT SHA-256

```bash
shasum -a 256 /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/campaign_v4_3_DRAFT.json
# Expected: 0ac88bd3a413797b68ae34caad1e3d4e650e74ecd13516c16adb93d3dded3965
```

## 1. Check 1 — Independent Probe F8 Derivation & Corner OC

```bash
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_pre/c1_probe_f8.py
```

Outputs: `verification/v_eval6_pre/c1_probe_f8_out.json`.

## 2. Check 2 — Independent `.pyc` Tamper Refusal

```bash
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_pre/c2_pyc_tamper.py
```

Scratch directory `/tmp/v43_eval6_pre_tamper/` created and deleted automatically in `finally:`.
Outputs: `verification/v_eval6_pre/c2_pyc_tamper_out.json`.

## 3. Check 3 — Stopped Attempt (Gate STOP) & Exhaustive 7,257,600 σ-Enumeration

```bash
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_pre/c3_sigma_enum.py
```

Compiles `verification/v_eval6_pre/c3_sigma_enum_core.cpp` into `/tmp/v43_eval6_pre_sigma/enum_core` (`clang++ -O3 -std=c++17 -pthread`), runs the stopped attempt through Gate STOP + `s4g_referee.py final` + `s6_package.py` with SIGMA `chmod 000`, tests unburned reuse & burned refusal, runs 9-digest positive control + full `7,257,600` scan across 43 publishable files, and deletes `/tmp/v43_eval6_pre_sigma/` in `finally:`.
Outputs: `verification/v_eval6_pre/c3_sigma_enum_out.json`.

## 4. Check 4 — Mandatory Rehearsal per `OPERATOR_GUIDE_KO.md` §0–§1.2

```bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2
rm -rf /tmp/v43_eval6_pre_reh && mkdir -p /tmp/v43_eval6_pre_reh
export R6PKG="/Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/USER_PACKAGE"
export R6_TAG="v43eval6pre"
export PY="/Users/topamini/code/양자연구/.venv/bin/python"
export REG="/Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/campaign_v4_3_DRAFT.json"
export R6_PYCACHE="/tmp/v43_eval6_pre_reh/empty_pycache"
source "$R6PKG/tools/r6env.sh"
export RH="/tmp/v43_eval6_pre_reh/rh"
export REG_SHA="$(shasum -a 256 "$REG" | awk '{print $1}')"

r6py "$PKG/tools/check_user_package.py" --registration "$REG" --registration-sha256 "$REG_SHA" --show
r6py "$PKG/secrets/reblind_v4x.py" prepare --registration "$REG" --registration-sha256 "$REG_SHA" --out "$RH/inst"
r6py "$G/rehearsal_v42.py" --base "$RH/run" --registration "$REG" --registration-sha256 "$REG_SHA" \
    --instance "$RH/inst" --phase all --out "$RH/rehearsal.json"
find "$R6_PYCACHE" -mindepth 1 | wc -l   # Verified: 0
rm -rf /tmp/v43_eval6_pre_reh
```

Happy-path verbatim outcome follow-up (`--phase happy`) was also executed under the same `r6env.sh` + `r6py` setup to archive `happy.result` (`10/10` certified, `0` false, `p = 1/3628800`) into `c4_rehearsal_out.json`, followed by `rm -rf /tmp/v43_eval6_pre_reh`.

## 5. Final Cleanup & Hygiene Verification

```bash
ls -la /tmp/v43_eval6_pre_* 2>&1 || true
find /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3 \
     /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_pre \
     \( -name "__pycache__" -o -name "*.pyc" -o -name "*.pyo" \) 2>/dev/null | wc -l
find /Users/topamini/code/양자연구/research \
     \( -name "__pycache__" -o -name "*.pyc" -o -name "*.pyo" \) \
     -newer /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/campaign_v4_3_DRAFT.json \
     2>/dev/null | wc -l
```

# Campaign v4.3.1 Integration & Verification Commands (Decision H-D8a)

All commands run strictly offline/stub-only (zero IBM contact, zero credential reads, zero `git` commands), with isolated no-bytecode Python and bounded thread counts:

```zsh
PY="/Users/topamini/code/양자연구/.venv/bin/python"
W16="/Users/topamini/code/양자연구/research/r6_m4_redesign/w16_campaign_v4_3_1"
INT="$W16/integrate"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2
```

## 1. Build `campaign_v4_3_1_DRAFT.json` + `.sha256`

```zsh
"$PY" -I -B "$INT/build_draft_registration.py"
```

Outputs:
- `w16_campaign_v4_3_1/campaign_v4_3_1_DRAFT.json` + `.sha256`
- `w16_campaign_v4_3_1/integrate/out/draft_build_report.json`

## 2. Verification Suite (a)–(d) (All Scratch in `/tmp/v431_build_*`, Deleted Afterward)

### (a) Package Integrity (`37/37 PACKAGE OK`) & `r6env.sh` Syntax

```zsh
R6PKG="$W16/USER_PACKAGE"
bash -n "$R6PKG/tools/r6env.sh"
zsh -n "$R6PKG/tools/r6env.sh"

export R6_PYCACHE=/tmp/v431_build_pyc_a R6_TAG=v431_smoke_a PY
source "$R6PKG/tools/r6env.sh"
export REG="$W16/campaign_v4_3_1_DRAFT.json"
REG_SHA=$(awk '{print $1}' "${REG%.json}.sha256")
r6py "$PKG/tools/check_user_package.py" --registration "$REG" --registration-sha256 "$REG_SHA" --show
find "$R6_PYCACHE" -mindepth 1 | wc -l
```

### (b) Unit & 10,000-Draw Parity Suite (`L2-M2`, `H4-F1`, `prejob_v431`, `L1-N3`, `L1-N4`, Docs)

```zsh
"$PY" -I -B "$INT/tests/t_v431_unit.py"
```

### (c) Mandatory Rehearsal (`reblind_v4x` + `derive_check` + `rehearsal_v42 --phase all` & `stubenv`)

```zsh
rm -rf /tmp/v431_build_pyc_c /tmp/v431_build_rh && mkdir -p /tmp/v431_build_rh
export R6PKG="$W16/USER_PACKAGE" R6_PYCACHE=/tmp/v431_build_pyc_c R6_TAG=v431_rehearsal PY
source "$R6PKG/tools/r6env.sh"
export REG="$W16/campaign_v4_3_1_DRAFT.json"
REG_SHA=$(awk '{print $1}' "${REG%.json}.sha256")
export RH=/tmp/v431_build_rh

r6py "$PKG/secrets/reblind_v4x.py" prepare --registration "$REG" --registration-sha256 "$REG_SHA" --out "$RH/inst"
r6py "$PKG/secrets/derive_check.py" --instance "$RH/inst" --mode public --mode psi --mode operator
r6py "$G/rehearsal_v42.py" --base "$RH" --registration "$REG" --registration-sha256 "$REG_SHA" --instance "$RH/inst" --phase all --out "$RH/rehearsal_summary.json"
r6py "$G/rehearsal_v42.py" --base "$RH" --registration "$REG" --registration-sha256 "$REG_SHA" --phase stubenv
cp "$RH/rehearsal_summary.json" "$INT/out/rehearsal_summary.json"
find "$R6_PYCACHE" -mindepth 1 | wc -l
```

### (d) `OPERATOR_GUIDE_KO.md` CLI `argparse` & `L2-M2` Audit

```zsh
"$PY" -I -B "$INT/tests/t_guide_cli_audit.py"
```

## 3. Clean Up Scratch & Verify Hygiene / Frozen Baselines

```zsh
rm -rf /tmp/v431_build_*
find "$W16" \( -name "__pycache__" -o -name "*.pyc" -o -name "*.pyo" -o -type l \)
shasum -a 256 \
  "$W16/../w15_campaign_v4_3/campaign_v4_3.json" \
  "$W16/../w15_campaign_v4_3/theory/THEOREM_v4_3.md" \
  "$W16/../w13_campaign_v4_1/protocol/prejob_v41.py" \
  "$W16/campaign_v4_3_1_DRAFT.json"
```

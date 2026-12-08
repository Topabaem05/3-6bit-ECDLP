# Campaign v4.3.2 Surgical Patch & Verification Commands (Decision H-D8b)

All commands run strictly offline/stub-only (zero IBM contact, zero credential reads, zero `git` commands), with isolated no-bytecode Python:

```zsh
PY="/Users/topamini/code/양자연구/.venv/bin/python"
W17="/Users/topamini/code/양자연구/research/r6_m4_redesign/w17_campaign_v4_3_2"
INT="$W17/integrate"
export PYTHONDONTWRITEBYTECODE=1
```

## 1. Build `campaign_v4_3_2_DRAFT.json` + `.sha256`

```zsh
"$PY" -I -B "$INT/build_draft_registration.py"
```

Outputs:
- `w17_campaign_v4_3_2/campaign_v4_3_2_DRAFT.json` + `.sha256`
- `w17_campaign_v4_3_2/integrate/out/draft_build_report.json`

## 2. Verification Suite (a)–(d) (All Scratch in `/tmp/v432_build_*`, Deleted Afterward)

### (a) Package Integrity (`37/37 PACKAGE OK`) & `r6env.sh` Syntax

```zsh
R6PKG="$W17/USER_PACKAGE"
bash -n "$R6PKG/tools/r6env.sh"
zsh -n "$R6PKG/tools/r6env.sh"

mkdir -p /tmp/v432_build_envhome
HOME=/tmp/v432_build_envhome R6PKG="$W17/USER_PACKAGE" R6_TAG=v432test PY="$PY" \
  REG="$W17/campaign_v4_3_2_DRAFT.json" /bin/zsh -c '
  set -e
  source "$R6PKG/tools/r6env.sh"
  REG_SHA=$(awk "{print \$1}" "$REG_SHA_FILE")
  r6py "$PKG/tools/check_user_package.py" --registration "$REG" --registration-sha256 "$REG_SHA" --show
  ls -A "$R6_PYCACHE" | wc -l
'
```

### (b) Unit Regression Suite (`V7-L2-M1`, `V7-L2-N1`, `V7-L2-N2`, `V7-L1-N2`, `V7-L1-N3`, `V7-L2-N3`, `s5_publish`)

```zsh
"$PY" -I -B "$INT/tests/t_v432_unit.py"
```

### (c) Mandatory Rehearsal (`reblind_v4x` + `derive_check` + `rehearsal_v42 --phase all` & `stubenv`)

```zsh
rm -rf /tmp/v432_build_reh && mkdir -p /tmp/v432_build_reh/home
/bin/zsh -c '
  set -e
  export HOME=/tmp/v432_build_reh/home PYTHONDONTWRITEBYTECODE=1
  export R6PKG="/Users/topamini/code/양자연구/research/r6_m4_redesign/w17_campaign_v4_3_2/USER_PACKAGE"
  export R6_TAG=v432reh PY="/Users/topamini/code/양자연구/.venv/bin/python"
  export REG="/Users/topamini/code/양자연구/research/r6_m4_redesign/w17_campaign_v4_3_2/campaign_v4_3_2_DRAFT.json"
  source "$R6PKG/tools/r6env.sh"
  REG_SHA=$(awk "{print \$1}" "$REG_SHA_FILE")
  r6py "$PKG/secrets/reblind_v4x.py" prepare --registration "$REG" --registration-sha256 "$REG_SHA" --out /tmp/v432_build_reh/inst
  r6py "$PKG/secrets/derive_check.py" --instance /tmp/v432_build_reh/inst --mode public --mode psi --mode operator
  r6py "$G/rehearsal_v42.py" --base /tmp/v432_build_reh/run --registration "$REG" --registration-sha256 "$REG_SHA" --instance /tmp/v432_build_reh/inst --phase all --out /tmp/v432_build_reh/rehearsal.json
  r6py "$G/rehearsal_v42.py" --base /tmp/v432_build_reh/stubenv --registration "$REG" --registration-sha256 "$REG_SHA" --phase stubenv
  cp /tmp/v432_build_reh/rehearsal.json /Users/topamini/code/양자연구/research/r6_m4_redesign/w17_campaign_v4_3_2/integrate/out/rehearsal_summary.json
'
```

### (d) `OPERATOR_GUIDE_KO.md` & `CHECKLIST_KO.md` CLI `argparse` & Stale-Token Audit

```zsh
"$PY" -I -B "$INT/tests/t_guide_cli_audit.py"
```

## 3. Clean Up Scratch & Verify Hygiene / Frozen Baselines

```zsh
rm -rf /tmp/v432_build_*
find "$W17" \( -name "__pycache__" -o -name "*.pyc" -o -name "*.pyo" -o -type l \)
shasum -a 256 \
  "$W17/../w16_campaign_v4_3_1/campaign_v4_3_1.json" \
  "$W17/../w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md" \
  "$W17/../w15_campaign_v4_3/campaign_v4_3.json" \
  "$W17/../w15_campaign_v4_3/theory/THEOREM_v4_3.md" \
  "$W17/campaign_v4_3_2_DRAFT.json"
```

# Campaign v4.4 (Wave 1-A) -- commands

All commands are offline / stub-only (zero IBM contact, zero credential reads, zero `git` commands). Every Python call is
`PYTHONDONTWRITEBYTECODE=1 <repo>/.venv/bin/python -I -B` (chain scripts additionally `-X pycache_prefix=<empty 0700 dir>`).
`<repo>` is the repository root; run from `research/r6_m4_redesign/w19_campaign_v4_4_1`.

```zsh
export PYTHONDONTWRITEBYTECODE=1
PY=<repo>/.venv/bin/python
```

## 1. Evidence tools (simulation only; outputs in `integrate/out/`)

```zsh
$PY -I -B integrate/tools/kfg_eval.py 2000          # KF-G: permutation invariance, nulls, power vs v4.1, eps / s sensitivity
$PY -I -B integrate/tools/kfg_null_big.py 20000     # KF-G honest false STOP, 20,000 tables per SPEC law
$PY -I -B integrate/tools/c6_laws.py                # laws for the guard calibration (reads r9 driftlib read-only)
$PY -I -B integrate/tools/c6_guards.py 500          # R3-SW / R3-MG thresholds, honest false-block, e01 stress (150,000 tables)
$PY -I -B integrate/tools/c8_growth.py 300          # theta grid: L-direct x2.5, r = 17 growth, H-direct per-table power
$PY -I -B integrate/tools/f8_calibrate_v44.py       # F8 thresholds for 1,024-shot PAT / PATC
```

## 2. Build the DRAFT registration (not a freeze)

```zsh
$PY -I -B integrate/build_draft_registration.py     # -> campaign_v4_4_1_DRAFT.json (+ .sha256), analyst_allowlist_v4_4_1.json
```

## 3. Checks

```zsh
EMPTY=$(mktemp -d); chmod 700 $EMPTY
$PY -I -B -X pycache_prefix=$EMPTY USER_PACKAGE/tools/check_user_package.py --registration campaign_v4_4_1_DRAFT.json \
    --registration-sha256 $(cut -d' ' -f1 campaign_v4_4_1_DRAFT.sha256) --show
$PY -I -B -X pycache_prefix=$EMPTY integrate/tests/t_v44_unit.py
```

## 4. Rehearsal (stub runtime + qiskit-aer, scratch under /tmp, removed afterwards)

```zsh
export HOME=/tmp/v44_reh_home; mkdir -p $HOME
export R6PKG=<repo>/research/r6_m4_redesign/w19_campaign_v4_4_1/USER_PACKAGE R6_TAG=v44reh PY=<repo>/.venv/bin/python
export REG=<repo>/research/r6_m4_redesign/w19_campaign_v4_4_1/campaign_v4_4_1_DRAFT.json
source $R6PKG/tools/r6env.sh
REG_SHA=$(awk '{print $1}' "$REG_SHA_FILE")
r6py $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 $REG_SHA --out /tmp/v44_reh_inst
r6py $PKG/secrets/derive_check.py --instance /tmp/v44_reh_inst --mode public --mode psi --mode operator
r6py $G/rehearsal_v44.py --base /tmp/v44_reh_run --registration $REG --registration-sha256 $REG_SHA \
     --instance /tmp/v44_reh_inst --phase all --out /tmp/v44_reh_all.json
```

## 5. Not done in Wave 1-A

`freeze/` (see `freeze/WAVE3_TODO.md`): no `campaign_v4_4_1.json` exists; the final SHA-256 freeze is Wave 3.

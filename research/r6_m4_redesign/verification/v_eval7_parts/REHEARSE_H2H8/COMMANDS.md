# V-eval7 Verification Commands — PART REHEARSE + H2 + H8 (Campaign v4.3.1)

All Python invocations used `PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B`. All scratch directories were placed under `/tmp/v431_eval7_rh_*` and removed after verification. No IBM calls, credentials, git commands, or direct reads of repository `referee_sealed/` were executed.

## 1. Environment (`r6env.sh`), SHA-256 (`L2-M1`), Package Check & Deprecated Package Refusal
```bash
# Test r6env.sh in both /bin/zsh and /bin/bash (isolated HOME under /tmp)
HOME=/tmp/v431_eval7_rh_envtest_home /bin/zsh -c '
  export R6PKG=/Users/topamini/code/양자연구/research/r6_m4_redesign/w16_campaign_v4_3_1/USER_PACKAGE
  export R6_TAG=eval7zsh PY=/Users/topamini/code/양자연구/.venv/bin/python
  source "$R6PKG/tools/r6env.sh"
  r6py -c "import sys; print(sys.flags.isolated, sys.flags.dont_write_bytecode, sys.pycache_prefix)"
'
HOME=/tmp/v431_eval7_rh_envtest_home /bin/bash -c '
  export R6PKG=/Users/topamini/code/양자연구/research/r6_m4_redesign/w16_campaign_v4_3_1/USER_PACKAGE
  export R6_TAG=eval7bash PY=/Users/topamini/code/양자연구/.venv/bin/python
  source "$R6PKG/tools/r6env.sh"
  r6py -c "import sys; print(sys.flags.isolated, sys.flags.dont_write_bytecode, sys.pycache_prefix)"
'

# SHA-256 visual match check (L2-M1)
shasum -a 256 /Users/topamini/code/양자연구/research/r6_m4_redesign/w16_campaign_v4_3_1/campaign_v4_3_1.json
cat /Users/topamini/code/양자연구/research/r6_m4_redesign/w16_campaign_v4_3_1/campaign_v4_3_1.sha256
grep -n 17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8 /Users/topamini/code/양자연구/research/r6_m4_redesign/MILESTONE_H.md

# Package check (--show)
r6py $PKG/tools/check_user_package.py --registration $REG --registration-sha256 17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8 --show

# Deprecated package refusals (w15_campaign_v4_3/USER_PACKAGE, w14_campaign_v4_2/package, w14_campaign_v4_2/integrate/chain)
PYTHONDONTWRITEBYTECODE=1 $PY -I -B -X pycache_prefix=/tmp/v431_eval7_rh_empty_pyc \
  $R6/w15_campaign_v4_3/USER_PACKAGE/tools/check_user_package.py --registration $REG --registration-sha256 $REG_SHA
PYTHONDONTWRITEBYTECODE=1 $PY -I -B -X pycache_prefix=/tmp/v431_eval7_rh_empty_pyc \
  $R6/w15_campaign_v4_3/USER_PACKAGE/guide/ref/s0_preflight.py --ws /tmp/v431_eval7_rh_dep_ws/w15_ws --rehearsal --campaign $REG --campaign-sha256 $REG_SHA
PYTHONDONTWRITEBYTECODE=1 $PY -I -B -X pycache_prefix=/tmp/v431_eval7_rh_empty_pyc \
  $R6/w14_campaign_v4_2/package/guide/ref/s0_preflight.py --ws /tmp/v431_eval7_rh_dep_ws/ws_w14_on_w16inst --rehearsal --instance /tmp/v431_eval7_rh_dep_ws/w16_inst_tmp --campaign-sha256 $W16_DSHA
PYTHONDONTWRITEBYTECODE=1 $PY -I -B $R6/w14_campaign_v4_2/integrate/chain/guide/ref/s0_preflight.py \
  --ws /tmp/v431_eval7_rh_dep_ws/ws_w14int_on_w16 --rehearsal --instance /tmp/v431_eval7_rh_dep_ws/w16_inst_tmp --campaign-sha256 $W16_DSHA
```

## 2. Mandatory Rehearsal (`--phase all`)
```bash
PYTHONDONTWRITEBYTECODE=1 $PY -I -B -X pycache_prefix=/tmp/v431_eval7_rh_all/empty_pyc \
  $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 $REG_SHA --out /tmp/v431_eval7_rh_all/inst
PYTHONDONTWRITEBYTECODE=1 $PY -I -B -X pycache_prefix=/tmp/v431_eval7_rh_all/empty_pyc \
  $G/rehearsal_v42.py --base /tmp/v431_eval7_rh_all/run --registration $REG --registration-sha256 $REG_SHA \
  --instance /tmp/v431_eval7_rh_all/inst --phase all --out /tmp/v431_eval7_rh_all/rehearsal.json
```

## 3. Verbatim Manual Naive-Operator Walkthrough (`--phase stubenv`)
Executed end-to-end inside `/tmp/v431_eval7_rh_manual/` under `/bin/zsh` using the printed `r6stub()` function:
`check_user_package.py` -> `reblind_v4x.py prepare` -> `rehearsal_v42.py --phase stubenv` -> `derive_check.py --mode public` & `--mode psi --mode operator` -> `s5_publish.py readback-instance` (4 files) -> `s0_preflight.py --rehearsal` -> `s5_publish.py readback RUN_FILES.sha256` -> `api_smoke.py offline/account` -> `s2_backend.py` -> `s4a_layout.py` -> `s4b_prepare.py` -> `s4c_audit.py A/B` -> `s4p_order.py check` -> `s3_probe.py declare/build/submit/fetch (P1)` -> `s3c_calib.py build` + `s4c_audit.py PRE` + `submit/fetch/evaluate` -> Job A (`s4d_submit plan/submit`, `s4e_fetch`, `s4f_analyst prepare/run`, `s5_publish readback`, `s4g_referee refetch --job A`, `s4g_referee gate`, `s4p_order release`) -> Job B (`s4c_audit --job B`, `s4d_submit submit --job B`, `s4e_fetch`, `s4f_analyst prepare/run`, `s5_publish readback` into `$RB`, `s4p_order verify --public-file $RB/submission_B.json`, `s4g_referee refetch --job B --public-file $RB/shots_B.sha256 --public-file $RB/submission_B.json`, `s4g_referee final --public-file ×5`, `s4p_order open --public-file $RB/submission_B.json`) -> `s6_package.py` -> `s5_publish.py list` -> `s0_preflight.py --recheck`.

## 4. H2 Pin Re-Hash, Tree Digest, Pinned Leakscan & Isolated Tamper Suite
```bash
# Re-hash all 77/77 pins, check freeze.pins_rehashed.n_pins == 77, recompute 37-file tree_digest
PYTHONDONTWRITEBYTECODE=1 $PY -I -B -c '<77-pin & tree_digest verifier>'

# Pinned leakscan on frozen v4.3.1 files (without reading repository referee_sealed/ directly)
PYTHONDONTWRITEBYTECODE=1 $PY -I -B $R6/w10_tools/leakscan.py --sealed $R6/w8_hdirect/referee_sealed/sealed_manifest.json \
  $R6/w16_campaign_v4_3_1/campaign_v4_3_1.json \
  $R6/w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json \
  $R6/w16_campaign_v4_3_1/campaign_v4_3_1_revisions.json --rel-to $R6
PYTHONDONTWRITEBYTECODE=1 $PY -I -B $R6/w10_tools/leakscan.py --sealed $R6/w8_hdirect/referee_sealed/sealed_manifest.json \
  $R6/w16_campaign_v4_3_1/USER_PACKAGE $R6/w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md --rel-to $R6

# Isolated tamper / .pyc / symlink / canary suite (66 cases) in /tmp/v431_eval7_rh_tamper
PYTHONDONTWRITEBYTECODE=1 $PY -I -B /tmp/v431_eval7_rh_tamper/run_tamper_tests.py
```

## 5. Security Fixes (`L2-M2`, `L1-N3`, `L1-N4`), H8 Continuity & C++ CommonCrypto 7.26M σ-Enumeration
```bash
# L2-M2 (29 cases), L1-N3 (4 cases), L1-N4 (8 direct sentinel + 3 CLI chmod 000 = 11 cases)
PYTHONDONTWRITEBYTECODE=1 $PY -I -B /tmp/v431_eval7_rh_secfixes/run_secfixes_and_h8.py

# H8 9/9 core + 39/39 shared pin continuity vs v_eval6, prejob_v431 (L82 + 8 guards), budget_v42 (H4-F1 5 guards + clamp)
PYTHONDONTWRITEBYTECODE=1 $PY -I -B -c '<H8 continuity + prejob_v431 + budget_v42 checks>'

# Standalone C++17 CommonCrypto SHA-256 enumerator (4 threads, 333,849,600 hashes across 4 real target sets + 42 positive controls)
clang++ -O3 -std=c++17 -pthread -Wall -Wextra /tmp/v431_eval7_rh_enum/sigma_enum.cpp -o /tmp/v431_eval7_rh_enum/sigma_enum
PYTHONDONTWRITEBYTECODE=1 $PY -I -B /tmp/v431_eval7_rh_enum/run_enum.py
```

## 6. Cleanup & Final Hygiene Verification
```bash
rm -rf /tmp/v431_eval7_rh_*
find /Users/topamini/code/양자연구 -name '__pycache__' -o -name '*.pyc' -o -name '*.pyo' | grep -v '/\.venv/'
```

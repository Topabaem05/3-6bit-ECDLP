# V-eval8 Verification Commands — PART REHEARSE + H1–H8 Continuity & Security

All Python invocations used `PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B`, ≤ 4 CPU threads, temporary scratch strictly under `/tmp/v432_eval8_*` (deleted upon completion), and zero IBM/credential/git/direct-`referee_sealed/` access.

## 1. Frozen Integrity, H1–H8 Continuity, H6 Audit Hook, and Leakscan

```bash
# 1a. Re-hash frozen v4.3.2 registration, 78/78 pins, 37/37 USER_PACKAGE files, 188 embedded claims,
#     untouched w16/w15/w13 baselines, and 100% SHA-256 continuity vs v_eval7 (22 unchanged pkg files, 40 shared pins)
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B /tmp/v432_eval8_work/check_t1.py

# 1b. Pinned leakscan over frozen v4.3.2 artifacts + USER_PACKAGE/ (41 files -> 0 findings)
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w10_tools/leakscan.py \
  --sealed /Users/topamini/code/양자연구/research/r6_m4_redesign/w8_hdirect/referee_sealed/sealed_manifest.json \
  --rel-to /Users/topamini/code/양자연구/research/r6_m4_redesign \
  --json /tmp/v432_eval8_work/t1_leakscan.json \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w17_campaign_v4_3_2/campaign_v4_3_2.json \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w17_campaign_v4_3_2/analyst_allowlist_v4_3_2.json \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w17_campaign_v4_3_2/campaign_v4_3_2_revisions.json \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w17_campaign_v4_3_2/USER_PACKAGE

# 1c. H6 isolated empty-directory sys.addaudithook test on frozen campaign_v4_3_2.json + analyst_allowlist_v4_3_2.json
#     (Job A & Job B under -I -B -X pycache_prefix=<empty>) + rule_canonical_sha256 verification
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B /tmp/v432_eval8_work/check_h6.py
```

## 2. Naive Operator Rehearsal (Verbatim from `OPERATOR_GUIDE_KO.md` & `CHECKLIST_KO.md`)

```bash
# 2a. Test tools/r6env.sh in BOTH /bin/zsh and /bin/bash, check_user_package.py --show (37/37 PACKAGE OK),
#     non-r6py R5 refusal, and deprecated copy refusals (w16, w15, w14/package, w14/integrate/chain)
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B /tmp/v432_eval8_work/check_t2_env_pkg.py

# 2b. Mandatory rehearsal (--phase all: happy + 41 branches B01-B44 + 39 package_all SIGMA chmod 000)
/bin/zsh -c '
set -e
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1
export R6PKG=/Users/topamini/code/양자연구/research/r6_m4_redesign/w17_campaign_v4_3_2/USER_PACKAGE
export R6_TAG=eval8_reh
export PY=/Users/topamini/code/양자연구/.venv/bin/python
export R6_PYCACHE=/tmp/v432_eval8_pyc_reh
source "$R6PKG/tools/r6env.sh"
export REG_SHA=cfc2a6b2474ea91d4bc5b63d76334729d1d7905868db3eccb0b7b76e413fda95
r6py "$PKG/secrets/reblind_v4x.py" prepare --registration "$REG" --registration-sha256 "$REG_SHA" --out /tmp/v432_eval8_reh/inst
r6py "$G/rehearsal_v42.py" --base /tmp/v432_eval8_reh/run --registration "$REG" --registration-sha256 "$REG_SHA" \
  --instance /tmp/v432_eval8_reh/inst --phase all --out /tmp/v432_eval8_reh/rehearsal.json
'

# 2c. Verbatim manual --phase stubenv full CLI walk (from §0.6 -> §2 -> §1.2(d) -> §1.4 -> s5_publish list ->
#     §1.2(b)(c) -> §3 -> §4 P1/P1b/P2 -> §5 PRE -> §6 Job A + refetch + gate + release ->
#     §7 Job B + verify + refetch + final + open -> §10 s6_package)
/bin/zsh /tmp/v432_eval8_work/run_manual_walk.zsh
```

## 3. Adversarial Verification (`V7-L2-M1`, `V7-L2-N1`, Tamper Suite, C++17 σ-Enumeration)

```bash
# 3a. Direct replay of V7-L2-M1 Exploit 1 (FORGED_IBM_JOB_999), Exploit 2 (POST_REFETCH_SWAP_888),
#     Exploit 2b (same-job-id SHA swap) under SIGMA chmod 000 + 30-case V7-L2-N1 path & os.link hardlink suite
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B /tmp/v432_eval8_work/run_exploits.py

# 3b. Isolated .pyc / byte-tamper / symlink / hook / direct-reexec / bypass suite (45/45 refused, 0 canaries)
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B /tmp/v432_eval8_work/run_tamper_suite.py
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B /tmp/v432_eval8_work/run_tamper_extra.py

# 3c. Independent C++17 CommonCrypto SHA-256 10! x 2! sigma-enumeration (4 threads) on:
#     (a) fresh v4.3.2 instance public/, (b) stopped b44 return package, (c) happy manual return package
#     + full 64-hex and 12-hex truncated prefix synthetic positive controls (82/82 recovered, 0 real hits)
clang++ -O3 -std=c++17 -Wall -Wextra /tmp/v432_eval8_cpp/sigma_enum.cpp -o /tmp/v432_eval8_cpp/sigma_enum
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B /tmp/v432_eval8_work/run_cpp_sigma_enum.py
```

## 4. Cleanup & Post-Run Verification

```bash
rm -rf /tmp/v432_eval8_*
# Verified 0 /tmp/v432_eval8_* remaining, 0 new __pycache__/.pyc/.pyo in repo (0 in w15/w16/w17/v_eval8),
# and all frozen artifacts untouched.
```

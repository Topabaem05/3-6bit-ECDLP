# COMMANDS — V-eval5 REHEARSE (naive operator, package/guide)

- Date: 2026-12-07 UTC (local 2026-12-08 KST). Role: naive operator. Guide used: `w14_campaign_v4_2/package/guide/` (OPERATOR_GUIDE_KO.md sha256 954553af..., CHECKLIST_KO.md 41647fcf...).
- All workspaces are outside the repository in the session scratch area: `SCR=/private/tmp/claude-501/s/460337186513/scratchpad/naive_op` (not in a git work tree: `git rev-parse` fails there).
- Nothing went to IBM. No account, no credentials, no network download. No git.
- The full command log with every output and exit code was kept in `$SCR/cmdlog.txt` (copied here as `cmdlog.txt`). Sealed material was deleted at the end (see RESULTS.md section 6).

## Environment (guide section "공통 환경 변수", with the deviations marked)

```bash
export SCR=/private/tmp/claude-501/s/460337186513/scratchpad/naive_op
export R6=/Users/topamini/code/양자연구/research/r6_m4_redesign
export PKG=$R6/w14_campaign_v4_2/package
export G=$PKG/guide/ref
export REG=$R6/w14_campaign_v4_2/campaign_v4_2.json      # DEVIATION: the guide has a placeholder; path from the freeze summary
export REGSHA=6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3
export INST=$SCR/r6_instance_20261208                     # guide: $HOME/...; here under scratch
export WS=$SCR/r6_hw_run_20261208
export BK=ibm_kingston
export RH=$SCR/r6_rehearsal_tmp
# PY: step 1.1 not run (PyPI download). First the research venv, then a scratch venv with the stub (see step 4).
PY1=/Users/topamini/code/양자연구/.venv/bin/python
PY2=$SCR/r6_hw_venv/bin/python
```

## 0. Start record

```bash
shasum -a 256 $REG          # 2026-12-07T16:20:53Z  6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3
(cd $R6 && find . -type f -print0 | sort -z | xargs -0 shasum -a 256) > $SCR/r6_manifest_start.txt   # 6678 files
```

## 1. Guide section 1.2 (a): mandatory rehearsal, exactly as written (PY1)

```bash
$PY1 -I -B $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 $REGSHA --out $RH/inst     # rc 0, derived 7b987a6e...
$PY1 -I -B $G/rehearsal_v42.py --base $RH/run --registration $REG --registration-sha256 $REGSHA \
    --instance $RH/inst --phase all --out $RH/rehearsal.json                                                       # rc 1 after 3:22; traceback; no rehearsal.json
```

## 2. Guide section 2: re-blind for the hardware path (throwaway, outside the repository)

```bash
$PY1 -I <-X pycache_prefix attempt, ineffective> $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 $REGSHA --out $INST   # rc 0, derived e590c81b...
$PY1 -I $PKG/secrets/derive_check.py --instance $INST              # DERIVE CHECK (public): PASS
$PY1 -I $PKG/secrets/derive_check.py --instance $INST --referee    # DERIVE CHECK (referee): PASS
# simulated publication (no gist): copy $INST/public/* to $SCR/pubsim/inst_public, "download" to $SCR/pubsim_readback
shasum -a 256 $SCR/pubsim_readback/campaign_reblinded.json         # e590c81b... (= local copy)
# simulated offline backup of the three sealed files: $SCR/offline_backup_sealed (0700 / 0600)
```

Note: in zsh an unquoted `$PX` does not split, so `-X pycache_prefix=...` reached Python as one malformed option and was ignored. The guide commands without `-B` then wrote 3 `.pyc` files into the repository package tree (removed later, RESULTS.md finding M4).

## 3. Guide section 1.4: preflight

```bash
$PY1 -I $G/s0_preflight.py --ws $WS --instance $INST --campaign-sha256 e590c81b... --account-name r6-open
#   rc 1: PREFLIGHT REFUSED (nothing written): qiskit-ibm-runtime None != registered pin 0.51.0
```

## 4. Improvised stub venv (not documented by the guide; finding M1)

```bash
mkdir -p $SCR/stub_ibm && cp -R $RH/run/stubs/happy/qiskit_ibm_runtime $SCR/stub_ibm/ && mkdir $SCR/stub_ibm/_jobs
echo '{"version": "0.51.0"}' > $SCR/stub_ibm/control.json
uv venv --offline --python 3.11 $SCR/r6_hw_venv
printf "%s\n%s\n" $SCR/stub_ibm /Users/topamini/code/양자연구/.venv/lib/python3.11/site-packages > <venv site-packages>/r6_naive_op.pth
$PY2 -I $G/s0_preflight.py --ws $WS --instance $INST --campaign-sha256 e590c81b... --account-name r6-open
#   rc 1: PREFLIGHT REFUSED: qiskit-ibm-runtime STUB 0.51.0 != registered pin 0.51.0   (correct refusal)
$PY2 -I $G/s0_preflight.py --ws $WS --instance $INST --campaign-sha256 e590c81b... --account-name r6-open --rehearsal
#   rc 0: PREFLIGHT OK, REHEARSAL, run files 58, RUN_FILES.sha256 a15b1272...
```

## 5. Hardware path up to (not including) the first submission (PY2, rehearsal-mode workspace, stub IBM)

```bash
$PY2 -I $G/s5_publish.py --ws $WS list                                       # rc 0, attempt r6-v42-6b94a7e5083a
# simulated publish of RUN_FILES.sha256 -> $SCR/pubsim/r6-v42-6b94a7e5083a/, read back -> $WS/readback/
$PY2 -I $G/s5_publish.py --ws $WS readback --downloaded $WS/readback/RUN_FILES.sha256   # READ-BACK OK a15b1272...
$PY2 -I $G/api_smoke.py --ws $WS offline                                     # PASS
# section 1.3 (save_account with getpass): NOT RUN (no credentials by rule)
$PY2 -I $G/api_smoke.py --ws $WS account --backend $BK                       # PASS (stub service)
$PY2 -I $G/s2_backend.py --ws $WS --list                                     # rc 0
$PY2 -I $G/s2_backend.py --ws $WS --backend $BK                              # BACKEND CHECK OK
$PY2 -I $G/s4a_layout.py --ws $WS --snapshot $WS/operator/calib_ibm_kingston_2026-12-07T162303Z.json   # rc 0, rank 1 in simulated region
$PY2 -I $G/s4b_prepare.py --ws $WS --backend $BK                             # PREPARE OK (level 1, 17/17)
$PY2 -I $G/s4c_audit.py --ws $WS --job A                                     # ALL_CIRCUITS_MATCH_SEALED_KEYS, hardened SUBMIT_ALLOWED
$PY2 -I $G/s4c_audit.py --ws $WS --job B                                     # same
$PY2 -I $G/s4p_order.py --ws $WS check                                       # SEED OK
$PY2 -I $G/s3_probe.py --ws $WS declare --set P1,P1b,P2                      # rc 0; simulated publish + READ-BACK OK
$PY2 -I $G/s3_probe.py --ws $WS build --job P1 --backend $BK                 # rc 0   <-- STOP POINT of the hardware path
```

## 6. Continuation with simulated returns, same workspace (PY2, stub)

```bash
RF=a15b12725dd3a097c40e8245c4a97c77ad143c25058a27d8293566319a9ada06
$PY2 -I $G/s3_probe.py --ws $WS submit --job P1 --backend $BK --confirm P1 --public-run-files $RF   # stub-P1-0
$PY2 -I $G/s3_probe.py --ws $WS fetch --job P1                                # PROBE P1: PASS
# P1b, P2: build / submit / fetch -> PASS, PASS; probe_*.json simulated publish + READ-BACK OK
$PY2 -I $G/s3c_calib.py --ws $WS build --backend $BK                          # rc 0
$PY2 -I $G/s4c_audit.py --ws $WS --job PRE                                    # ALL_CIRCUITS_MATCH
$PY2 -I $G/s3c_calib.py --ws $WS submit --backend $BK --confirm PRE --public-run-files $RF   # stub-PRE-3
$PY2 -I $G/s3c_calib.py --ws $WS fetch ; ... usage ; ... evaluate             # START (usage 9.5 s)
# calib_report.json, shots_PRE.sha256: simulated publish + READ-BACK OK
$PY2 -I $G/s4d_submit.py --ws $WS plan --job A                                # DRY RUN cap 111 s
$PY2 -I $G/s4d_submit.py --ws $WS submit --job A --confirm A --public-run-files $RF          # stub-A-4
$PY2 -I $G/s4e_fetch.py --ws $WS fetch --job A ; ... usage --job A            # DONE EXPORTED, usage 26.0 s final
# shots_A.sha256: simulated publish + READ-BACK OK
$PY2 -I $G/s4f_analyst.py --ws $WS prepare --job A                            # 8 files, exact allow-list
$PY2 -I $G/s4f_analyst.py --ws $WS run --job A                                # PUBLISH NOW commitments_A.txt
# commitments_A.txt: simulated publish + READ-BACK OK
$PY2 -I $G/s4g_referee.py --ws $WS gate --public-file $WS/readback/commitments_A.txt --public-file $WS/readback/shots_A.sha256
#   rc 0: GATE A: STOP ['EXPORT_FIDELITY_NOT_CHECKED'] -> next job B: STOP
# gate_A.json: simulated publish + READ-BACK OK
$PY2 -I $G/s4p_order.py --ws $WS release                                      # rc 1 REFUSED (gate not SUBMIT; correct)
$PY2 -I $G/s4g_referee.py --ws $WS final                                      # rc 1 TypeError: unseal() missing 'published'
$PY2 -I $G/s6_package.py --ws $WS                                             # rc 1 REFUSED: package only after final / close-out
```

## 7. Diagnosis (outside the naive-operator procedure; marked as "looked elsewhere")

```bash
grep -rn EXPORT_FIDELITY_NOT_CHECKED $R6 --include='*.py'                      # integrate/chain/protocol42/referee_v42.py export_check
grep -n "s4g_referee\|OPERATOR_GUIDE\|REBLIND_V4X_RULE\|version_note" $REG     # registration pins integrate/chain/guide, not package/guide
# sha256 comparison package/{guide,protocol42,secrets} vs integrate/chain/{...}: 2 guide files, 11 code files and 1 rule file differ (RESULTS.md B1)
$PY1 -I -B $R6/w14_campaign_v4_2/integrate/tools/t_sigma_leak_enum.py --instance $INST --workers 6 --check-sealed \
    --extra-public $WS/publish --json $SCR/sealed_leak/leak_v1.json             # 16.3 s: sigma_recoverable true, 1 match / 7,257,600
# .pyc demonstration on scratch copies of derive_check.py / reblind_v4x.py / hwlib.py / s4p_order.py: __pycache__ written next to them
```

## 8. Secondary check: rehearsal of the guide that the registration pins (integrate/chain/guide)

```bash
IPKG=$R6/w14_campaign_v4_2/integrate/chain
$PY1 -I -B $IPKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 $REGSHA --out $SCR/pinned_rehearsal_tmp/inst
$PY1 -I -B $IPKG/guide/ref/rehearsal_v42.py --base $SCR/pinned_rehearsal_tmp/run --registration $REG \
    --registration-sha256 $REGSHA --instance $SCR/pinned_rehearsal_tmp/inst --phase all --out $SCR/pinned_rehearsal_tmp/rehearsal.json
```

## 9. End

```bash
shasum -a 256 $REG                                                             # end value: RESULTS.md section 6
(cd $R6 && find . -type f -print0 | sort -z | xargs -0 shasum -a 256) > $SCR/r6_manifest_end.txt; diff start end (v_h7plus excluded)
rm -rf $INST $SCR/offline_backup_sealed $RH $SCR/pinned_rehearsal_tmp $SCR/sealed_leak $WS ...   # sealed material deleted; RESULTS.md section 6
```

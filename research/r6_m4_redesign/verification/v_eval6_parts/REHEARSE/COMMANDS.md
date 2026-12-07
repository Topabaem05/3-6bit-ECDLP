# V-eval6 REHEARSE — 실행 명령 기록

공통 환경:
- `PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2`
- `R6PKG=/Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/USER_PACKAGE`
- `R6_TAG=eval6_walk`
- `PY=/Users/topamini/code/양자연구/.venv/bin/python`
- `R6_PYCACHE=/tmp/v43_eval6_rehearse_pyc`
- 셸: `zsh` (macOS). IBM 접속·자격 증명·git·네트워크 내려받기 없음. 모든 임시 경로는 `/tmp/v43_eval6_rehearse_*` 사용 후 전부 삭제.

## 1. 사전 하드웨어 확인 (§0.5, §0.6, §2, §0.4(1))

```bash
mkdir -p /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/REHEARSE /tmp/v43_eval6_rehearse_walk
source "$R6PKG/tools/r6env.sh"
cat "$REG_SHA_FILE"
shasum -a 256 "$REG"
export REG_SHA=668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48
r6py "$PKG/tools/check_user_package.py" --registration "$REG" --registration-sha256 "$REG_SHA" --show
# exit 0: PACKAGE OK (36 regular files checked against 36 pins; no bytecode); R6_PYCACHE=0
```

```bash
export INST=/tmp/v43_eval6_rehearse_inst
export RB0=/tmp/v43_eval6_rehearse_rb0
r6py "$PKG/secrets/reblind_v4x.py" prepare --registration "$REG" --registration-sha256 "$REG_SHA" --out "$INST"
# exit 0: derived_registration_sha256=3976a2cb9817e65d36363ccb1aeebf46a7eedcf09667baa283e67d911ddf6d0b, n_unkeyed_sigma_dependent=0

r6py "$PKG/secrets/derive_check.py" --instance "$INST" --mode public
# exit 0: DERIVE CHECK (public): PASS

r6py "$PKG/secrets/derive_check.py" --instance "$INST" --mode psi --mode operator
# exit 0: DERIVE CHECK (public+psi+operator): PASS

mkdir -p "$RB0"
for f in campaign_reblinded.json analyst_view.json analyst_allowlist.json COMMITMENTS.txt; do
  cp "$INST/public/$f" "$RB0/$f"
  r6py "$G/s5_publish.py" readback-instance --instance "$INST" --downloaded "$RB0/$f"
done
# exit 0 x 4: READ-BACK OK x 4; campaign_reblinded.json prints --campaign-sha256 3976a2cb...; R6_PYCACHE=0
```

## 2. 필수 예행연습 (§1.2(a))

```bash
export RH=/tmp/v43_eval6_rehearse_rh
rm -rf "$RH"
r6py "$PKG/secrets/reblind_v4x.py" prepare --registration "$REG" --registration-sha256 "$REG_SHA" --out "$RH/inst"
# exit 0: derived_registration_sha256=e3b0e6ebbdb4940326bdd6b41bdd36157d7f3f75dc1bfee4c7738214376dc1c9, n_unkeyed_sigma_dependent=0

r6py "$G/rehearsal_v42.py" --base "$RH/run" --registration "$REG" --registration-sha256 "$REG_SHA" \
    --instance "$RH/inst" --phase all --out "$RH/rehearsal.json"
# exit 0 (386.6 s):
# {"ok": true, "seconds": 386.6, "happy": "success", "n_branches": 39, "n_branches_ok": 39,
#  "n_package_all": 37, "n_package_all_ok": 37, "failed": [], "errors": []}
# R6_PYCACHE=0
```

## 3. 선택 수동 스텁 워크스루 (§1.2(d) → §1.4–§10 끝까지)

### 3.1 `stubenv` 준비 및 소각된 `$RH/inst` 재사용 음성 대조

```bash
r6py "$G/rehearsal_v42.py" --base "$RH/manual" --registration "$REG" --registration-sha256 "$REG_SHA" --phase stubenv
# exit 0: STUB ENV READY; defines:
r6stub() { "$PY" -I -B /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/USER_PACKAGE/guide/ref/verified_run.py --stub-path /tmp/v43_eval6_rehearse_rh/manual/stubs/manual "$@"; }

# §1.2(a)에서 이미 소각된 $RH/inst로 사전 점검 시도 (음성 대조, N1 확인):
DERIVED_SHA=$(r6py -c "import json; print(json.load(open('$RH/inst/INSTANCE.json'))['derived_sha256'])")
r6stub "$G/s0_preflight.py" --ws "$RH/manual_ws_burned_test" --rehearsal --instance "$RH/inst" --campaign-sha256 "$DERIVED_SHA"
# exit 1: PREFLIGHT REFUSED (nothing written): the instance is BURNED ...
```

### 3.2 새 비소각 인스턴스(`/tmp/v43_eval6_rehearse_inst`)로 안내서 전 단계 실행

```bash
export INST=/tmp/v43_eval6_rehearse_inst
export WS=/tmp/v43_eval6_rehearse_manual_ws
INST_SHA=$(r6py -c "import json; print(json.load(open('$INST/INSTANCE.json'))['derived_sha256'])")

# 사전 점검, 재확인, 공개 목록/다시 받기, API 스모크, 당일 준비 (§1.4, §0.4, §1.2(b)(c), §3)
r6stub "$G/s0_preflight.py" --ws "$WS" --rehearsal --instance "$INST" --campaign-sha256 "$INST_SHA"   # exit 0
r6stub "$G/s0_preflight.py" --ws "$WS" --recheck                                                      # exit 0
r6stub "$G/s5_publish.py" --ws "$WS" list                                                             # exit 0
mkdir -p "$WS/readback" && cp "$WS/publish/RUN_FILES.sha256" "$WS/readback/RUN_FILES.sha256"
r6stub "$G/s5_publish.py" --ws "$WS" readback --downloaded "$WS/readback/RUN_FILES.sha256"            # exit 0 -> RF=ebdfd93d...
r6stub "$G/api_smoke.py" --ws "$WS" offline                                                           # exit 0 (PASS 6/6)
r6stub "$G/api_smoke.py" --ws "$WS" account --backend "$BK"                                           # exit 0 (PASS 7/7)
r6stub "$G/s2_backend.py" --ws "$WS" --list                                                           # exit 0
r6stub "$G/s2_backend.py" --ws "$WS" --backend "$BK"                                                  # exit 0 (BACKEND CHECK OK)
SNAP=$(ls -t "$WS"/operator/calib_${BK}_*.json | head -n 1)
r6stub "$G/s4a_layout.py" --ws "$WS" --snapshot "$SNAP"                                               # exit 0 (rank 1 in-sim-region=True)
r6stub "$G/s4b_prepare.py" --ws "$WS" --backend "$BK"                                                 # exit 0 (PREPARE OK 17/17)
r6stub "$G/s4c_audit.py" --ws "$WS" --job A                                                           # exit 0 (SUBMIT_ALLOWED)
r6stub "$G/s4c_audit.py" --ws "$WS" --job B                                                           # exit 0 (SUBMIT_ALLOWED)
r6stub "$G/s4p_order.py" --ws "$WS" check                                                             # exit 0 (SEED OK)

# 프로브 P1, P1b, P2 (§4)
RF=ebdfd93d0bb4148b579e4dca614655db9e5a00c6e655bf988a51f1dbcd5c41de
r6stub "$G/s3_probe.py" --ws "$WS" declare --set P1,P1b,P2                                            # exit 0 (+ readback probe_declaration.json)
for J in P1 P1b P2; do
  r6stub "$G/s3_probe.py" --ws "$WS" build  --job "$J" --backend "$BK"                                # exit 0
  r6stub "$G/s3_probe.py" --ws "$WS" submit --job "$J" --backend "$BK" --confirm "$J" --public-run-files "$RF"  # exit 0
  r6stub "$G/s3_probe.py" --ws "$WS" fetch  --job "$J"                                                # exit 0 (PASS; PUBLISH NOW sha256 == readback)
  cp "$WS/publish/probe_${J}.json" "$WS/readback/probe_${J}.json"
  r6stub "$G/s5_publish.py" --ws "$WS" readback --downloaded "$WS/readback/probe_${J}.json"           # exit 0
done

# 사전 job PRE (§5)
r6stub "$G/s3c_calib.py" --ws "$WS" build --backend "$BK"                                             # exit 0
r6stub "$G/s4c_audit.py" --ws "$WS" --job PRE                                                         # exit 0 (SUBMIT_ALLOWED)
r6stub "$G/s3c_calib.py" --ws "$WS" submit --backend "$BK" --confirm PRE --public-run-files "$RF"     # exit 0
r6stub "$G/s3c_calib.py" --ws "$WS" fetch                                                             # exit 0 (9.5 s complete)
r6stub "$G/s3c_calib.py" --ws "$WS" evaluate                                                          # exit 0 (START)
# + readback calib_report.json, shots_PRE.sha256 (exit 0 x 2)

# Job A, 분석 A, 다시 가져오기, 관문, 순서 공개 (§6)
r6stub "$G/s4d_submit.py" --ws "$WS" plan   --job A                                                   # exit 0
r6stub "$G/s4d_submit.py" --ws "$WS" submit --job A --confirm A --public-run-files "$RF"              # exit 0
r6stub "$G/s4e_fetch.py"  --ws "$WS" fetch  --job A                                                   # exit 0 (26.0 s final True)
r6stub "$G/s4f_analyst.py" --ws "$WS" prepare --job A                                                 # exit 0
r6stub "$G/s4f_analyst.py" --ws "$WS" run     --job A                                                 # exit 0
# + readback shots_A.sha256, commitments_A.txt (exit 0 x 2)
r6stub "$G/s4g_referee.py" --ws "$WS" refetch --job A --public-file "$WS/readback/shots_A.sha256"     # exit 0 (MATCH; + readback refetch_A.json)
r6stub "$G/s4g_referee.py" --ws "$WS" gate --public-file "$WS/readback/commitments_A.txt" \
    --public-file "$WS/readback/shots_A.sha256"                                                       # exit 0 (RUN_B / SUBMIT; + readback gate_A.json)
r6stub "$G/s4p_order.py" --ws "$WS" release                                                           # exit 0

# Job B, 분석 B, 순서 검증, 다시 가져오기, 최종 판정, 순서 열기, 반환 묶음 (§7, §10)
r6stub "$G/s4c_audit.py" --ws "$WS" --job B                                                           # exit 0 (re-audit clean)
r6stub "$G/s4d_submit.py" --ws "$WS" submit --job B --confirm B --public-run-files "$RF"              # exit 0
r6stub "$G/s4e_fetch.py"  --ws "$WS" fetch  --job B                                                   # exit 0 (61.0 s final True)
r6stub "$G/s4f_analyst.py" --ws "$WS" prepare --job B                                                 # exit 0
r6stub "$G/s4f_analyst.py" --ws "$WS" run     --job B                                                 # exit 0
# + readback shots_B.sha256, submission_B.json, commitments_B.txt (exit 0 x 3)
r6stub "$G/s4p_order.py" --ws "$WS" verify                                                            # exit 0 (ok: True)
r6stub "$G/s4g_referee.py" --ws "$WS" refetch --job B --public-file "$WS/readback/shots_B.sha256"     # exit 0 (MATCH; + readback refetch_B.json)
r6stub "$G/s4g_referee.py" --ws "$WS" final \
    --public-file "$WS/readback/commitments_A.txt" --public-file "$WS/readback/shots_A.sha256" \
    --public-file "$WS/readback/commitments_B.txt" --public-file "$WS/readback/shots_B.sha256"        # exit 0 (success 10/10, p=1/3628800)
r6stub "$G/s4p_order.py" --ws "$WS" open                                                              # exit 0
# + readback dupblock_B.json, outcome.json, PUB_ORDER_B.opening.json (exit 0 x 3)
r6stub "$G/s5_publish.py" --ws "$WS" list                                                             # exit 0 (22/22 READY)
r6stub "$G/s6_package.py" --ws "$WS"                                                                  # exit 0 (133 files, leakscan 0, sigma_hygiene 0/60)
```

### 3.3 비예행연습 사전 점검 거부 문구 확인 (§1.2(d), §1.4)

```bash
r6py "$PKG/secrets/reblind_v4x.py" prepare --registration "$REG" --registration-sha256 "$REG_SHA" --out /tmp/v43_eval6_rehearse_inst2 >/dev/null
SHA2=$(r6py -c "import json; print(json.load(open('/tmp/v43_eval6_rehearse_inst2/INSTANCE.json'))['derived_sha256'])")
r6stub "$G/s0_preflight.py" --ws /tmp/v43_eval6_rehearse_neg1 --instance /tmp/v43_eval6_rehearse_inst2 --campaign-sha256 "$SHA2"
# exit 1: PREFLIGHT REFUSED (nothing written): the imported qiskit_ibm_runtime is the rehearsal STUB ... (dir not created)
r6py   "$G/s0_preflight.py" --ws /tmp/v43_eval6_rehearse_neg2 --instance /tmp/v43_eval6_rehearse_inst2 --campaign-sha256 "$SHA2"
# exit 1: PREFLIGHT REFUSED (nothing written): qiskit-ibm-runtime is not installed ... (dir not created)
```

## 4. 정리 및 최종 무결성 점검

```bash
ls -A /tmp/v43_eval6_rehearse_pyc | wc -l                                     # 0
rm -rf /tmp/v43_eval6_rehearse_*
ls -d /tmp/v43_eval6_rehearse_* 2>/dev/null | wc -l                           # 0
ls -d "$HOME"/r6_v43_* "$HOME"/.r6_empty_pycache 2>/dev/null                  # (없음, HOME clean)
find /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3 \
     /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts \
     \( -name "__pycache__" -o -name "*.pyc" \) -print                        # (출력 없음: 0건)
shasum -a 256 /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/campaign_v4_3.json
# 668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48 (불변)
```

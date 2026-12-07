# FIXER `package` — 실행 명령 기록 (`COMMANDS.md`)

모든 Python 실행은 아래 환경과 격리·무바이트코드 플래그로 수행했다.

```zsh
PY=/Users/topamini/code/양자연구/.venv/bin/python
ENV="PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2"
FP=/Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/fix_package
```

IBM 호출, 자격 증명 읽기, 네트워크 내려받기, git 명령은 사용하지 않았다. 모든 임시 디렉터리(`/tmp/v43_fix_package_*`)는 실행 직후 삭제했다.

## 1. 출처 검증 및 v4.2 기준선 실패 재현 (이전 세션)

```zsh
cd "$FP"
env $ENV "$PY" -I -B p0_provenance.py --out PROVENANCE_COPY_V42.json
# -> exit 0 (registration_ok: true, 38 files, 33/33 pins equal)

# v4.2 기준선 B10/B15/B25 실패 재현 (logs/baseline_v42_reblind.log, logs/baseline_v42_B10_B15_B25.log)
# -> exit 1, ok: false (B10, B15, B25 모두 read 3/30 불일치로 FAIL)
```

## 2. 단일 사용자 패키지(`trial/USER_PACKAGE`) 및 시험 등록 조립

```zsh
cd "$FP"
rm -rf trial/USER_PACKAGE trial/campaign_v4_3_TRIAL.json trial/campaign_v4_3_TRIAL.sha256
env $ENV "$PY" -I -B assemble_user_package.py \
    --out trial/USER_PACKAGE \
    --registration-out trial/campaign_v4_3_TRIAL.json \
    --report out/assemble_trial.json
# -> exit 0, n_files: 35, trial sha256: d1e4cc482711abbfc97966fb1fa68caaf943b636fbaad40d9aa5664eb74215f9
```

## 3. 시험 `t2`: `tools/check_user_package.py` (10/10 PASS)

```zsh
rm -rf /tmp/v43_fix_package_t2 && mkdir -p /tmp/v43_fix_package_t2
cd "$FP"
env $ENV "$PY" -I -B tests/t2_package_check.py \
    --scratch /tmp/v43_fix_package_t2 \
    --out out/t2_package_check.json 2>&1 | tee logs/t2_package_check.log
rm -rf /tmp/v43_fix_package_t2
# -> exit 0, 10/10 ok, throwaway_package_deleted: true
```

## 4. 시험 `t3`: `s5_publish.py readback-instance` (9/9 PASS)

```zsh
rm -rf /tmp/v43_fix_package_t3 && mkdir -p /tmp/v43_fix_package_t3
cd "$FP"
env $ENV "$PY" -I -B tests/t3_readback_instance.py \
    --scratch /tmp/v43_fix_package_t3 \
    --instance /tmp/v43_fix_package_t3/inst \
    --out out/t3_readback_instance.json 2>&1 | tee logs/t3_readback_instance.log
rm -rf /tmp/v43_fix_package_t3
# -> exit 0, 9/9 ok, derived_sha256_matches_instance: true, inside_repo_probe_removed: true
```

## 5. 시험 `t4`: `--phase stubenv`, G4 거부 문구, `s5_publish`, `s3_probe PUBLISH NOW` (9/9 PASS)

```zsh
rm -rf /tmp/v43_fix_package_t4 && mkdir -p /tmp/v43_fix_package_t4
cd "$FP"
env $ENV "$PY" -I -B tests/t4_stubenv_and_ux.py \
    --scratch /tmp/v43_fix_package_t4 \
    --out out/t4_stubenv_and_ux.json 2>&1 | tee logs/t4_stubenv_and_ux.log
rm -rf /tmp/v43_fix_package_t4
# -> exit 0, 9/9 ok
```

## 6. 시험 `t1`: 필수 예행연습 전체 (`rehearsal_v42.py --phase all`, happy + 38분기 PASS)

```zsh
rm -rf /tmp/v43_fix_package_reh && mkdir -p /tmp/v43_fix_package_reh
cd "$FP"
env $ENV zsh tests/t1_mandatory_rehearsal.sh /tmp/v43_fix_package_reh > logs/t1_mandatory_rehearsal.log 2>&1
cp /tmp/v43_fix_package_reh/t1_rehearsal.json out/t1_rehearsal.json
rm -rf /tmp/v43_fix_package_reh
# -> exit 0, ok: true, seconds: 391.2, happy: "success" (58 steps), n_branches_ok: 38/38, failed: [], errors: []
# -> files in empty pycache prefix: 0
```

## 7. `patch.diff` 생성·적용 검증 및 `out/registration_changes.json`·`results.json` 생성

```zsh
cd "$FP"
# unified diff 생성 (copy_v42/chain/ -> tree/, 수정 7 + 신규 2 = 9파일, 1956행)
# 임시 사본 /tmp/v43_fix_package_patchcheck에 patch -p1 적용 후 tree/와 바이트 대조 -> 9/9 일치, 임시 디렉터리 삭제
# out/registration_changes.json 및 results.json 생성 (디스크 sha256 직접 계산)
```

## 8. 최종 위생 점검

```zsh
# /tmp/v43_fix_package_* 잔여 없음 확인
# fix_package/ 내부 __pycache__ / *.pyc / *.pyo 0건 확인
# trial/USER_PACKAGE에 대해 check_user_package.py PACKAGE OK 재확인
```

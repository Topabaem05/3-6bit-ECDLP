# V-eval7 / AUDIT 실행 명령 및 검증 기록

모든 Python 실행은 `PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B`를 사용했으며, IBM 호출·자격 증명 읽기·`git` 실행·저장소 내 `referee_sealed/` 직접 읽기는 0건이다. 모든 대상 파일(`w7..w16`, `kf_gap`, `verification/v_eval1..6*`, `MILESTONE_H.md`, `REPORT_R9.md`)은 읽기 전용으로만 점검했다.

## 1. 3-렌즈 종합 적대적 감사 프로브 (`audit_v431_probe.py`)

```bash
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval7_parts/AUDIT/audit_v431_probe.py
```

- **산출물:** `verification/v_eval7_parts/AUDIT/raw_audit_probe.json`
- **주요 검증 항목 및 결과:**
  1. **무결성·기준선 불변:** `campaign_v4_3_1.json` (`17bec9b8…`) 일치, `THEOREM_v4_3_1.md` (`29dc689a…`) 일치, `pins` **77/77**, `design_screens` **56/56**, `USER_PACKAGE/` **37/37** 정규 파일(`tree_digest = cbcc7287…`, 특수파일·바이트코드 0건), `w15` 등록/이론·`w14` 이론·`w13/prejob_v41.py` 불변.
  2. **Lens 1 (`rule_v42_extras`, F8, `L1-N3`, `L1-N4`, 메타데이터·단어 스캔):**
     - `THEOREM_v4_3_1.md` 축약 해시 76건 중 74건 디스크 일치(2건은 V-theory42 이전 `THEOREM_v4_2.md` 초판 역사 해시 `2c9eb27e…df1459`).
     - §A6 번호 스캔 → `[1..16, 17, 17]` (`V7-L1-N1` 포착).
     - `V-eval7`·`같은 모델`·`공개된 뒤`·`초안` 패턴 스캔 → L55/L764/L1399 과거형 V-eval7(`V7-L3-M1`), L1287 `"같은 모델"`(`V7-L3-N1`), L829/L1362 `dupblock_B`(`V7-L1-N2`) 포착.
     - `rule_v42_extras.py` v3 도달 가능 65/65 $(r,M)$ 쌍 일치, 7종 예외 주입 전부 `p = "NOT COMPUTED"`.
     - `s3_probe.PROBE_DEFAULTS`와 등록 `probe_rules.thresholds` 일치.
     - `hwlib.submit_job` 4/4 소각 가드 통과(`L1-N3`).
     - `referee_v42.unseal` 4/4 SIGMA 비개봉 센티넬 시험 통과(`L1-N4`).
  3. **Lens 2 (`L2-M2` 적대적 우회 시험, `H4-F1`, `prejob_v431`, 패키지/쉘/리허설):**
     - `check_user_package.py --show` (`-X pycache_prefix=<empty>`): `exit 0`, `PACKAGE OK`, `.pyc` 0건.
     - `r6env.sh`: `bash -n` 0, `zsh -n` 0, zsh 소싱 변수 6종 확인.
     - 18/18 CLI 진입점 `verified_run.py` 부트스트랩 확인, `rehearsal_v42.py` **40분기** 확인.
     - **적대적 `L2-M2` 시험:**
       - 심볼릭 링크(`$RB/submission_B.json -> $WS/publish/submission_B.json`): `verify`/`refetch` 모두 `exit 1` 무기록 거부.
       - 하드링크(`os.link`): `verify` `exit 0` (`V7-L2-N1`).
       - 로컬 `$WS/publish/shots_A.sha256` 직접 전달: `refetch --job A` `exit 0` (`V7-L2-N1`).
       - **변조된 `submission_B.json["ibm_job_id"] = "FORGED_IBM_JOB_999"`:** `refetch --job B` `exit 1` (`match: false`, `MISMATCH (job has no verdict)`), 그러나 직후 `final` **`exit 0`**, `export.B = {"ok": true, "reasons": []}`, **SIGMA 개봉**, **`CAMPAIGN OUTCOME: success`** (`V7-L2-M1` 실증!).
       - **`refetch` 통과 후 `submission_B.json` 교체:** `final` **`exit 0`**, **`CAMPAIGN OUTCOME: success`** (`V7-L2-M1` 실증!).
     - **`H4-F1`:** 비유한·불리언·음수·문자열 `submitted_cap` 전원 거부, 초과 상한 거부 및 U2 클램프 확인, 2,000회 무작위 유한 패리티 차이 **0건**, `fix_files_sha256["1"]` 일치.
     - **`prejob_v431`:** `CALZXT_minus_CALZ_err` 정확 산출(`prejob_v41` 미출력 확인), `NaN`/`inf`/bool → `P5_REMAINING_INVALID`/`P5_USAGE_MALFORMED`, `s3c_calib.independent_evaluate` 121/121 경계 조합 불일치 **0건**, 500회 유한 패리티 차이 **0건**.
  4. **Lens 3 (공시 매트릭스·R9 원시 해시·`MILESTONE_H.md`):**
     - 5대 핵심 문서 전원 R9 수치·인수인계·비-Fable·비-사람검토·H-D1–H-D8a·암호해독 아님 공시 확인.
     - `REPORT_R9.md` 원시 JSON 해시 **14/14** 일치.

## 2. 인라인 교차 검증 (편집 바이트 재생, `MILESTONE_H.md` 해시, 안내서 CLI 플래그, 예산 상수)

```bash
# (a) w15 vs w16 USER_PACKAGE 36->37 파일 전수 차분 + apply_v431_theory_edits.py 23건 메모리 재생
# (b) MILESTONE_H.md 12개 64-hex SHA-256 전수 대조 + REPORT_R9.md 14개 원시 JSON 해시 대조
# (c) OPERATOR_GUIDE_KO.md 92개 r6py/$PY 명령어 플래그 vs 각 스크립트 argparse 전수 대조
# (d) budget_v42.py 파생표(min_remaining_table, rep_delay_max_s, f9_ratio_max) vs campaign_v4_3_1.json 대조
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B - << 'PY'
# (실행 요약: THEORY REPLAY n_edits=23 exact_match=True sha_match=True;
#  MILESTONE_H 12/12 matched; REPORT_R9 14/14 matched;
#  OPERATOR_GUIDE_KO 92/92 CLI commands BAD_CMDS=[];
#  budget_v42 min_remaining 499/473/458/439/399/283 & 465/439/399/283 exact match)
PY
```

## 3. 사후 청결성 및 불변성 재확인

```bash
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B - << 'PY'
# w16_campaign_v4_3_1/ 및 verification/v_eval7_parts/AUDIT/ 내 __pycache__/.pyc/.pyo 0건,
# /tmp/v431_audit_* 잔여 0건, 핵심 동결 파일 및 기존 기준선 SHA-256 재확인
PY
```

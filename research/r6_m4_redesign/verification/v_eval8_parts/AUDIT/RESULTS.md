# Campaign v4.3.2 독립 3-렌즈 적대적 감사 보고서 (`V-eval8 / AUDIT`)

> **감사자 및 출처 고지 (정직성 기록):** 이 감사는 동결된 **Campaign v4.3.2** (`w17_campaign_v4_3_2/campaign_v4_3_2.json`, SHA-256 `cfc2a6b2474ea91d4bc5b63d76334729d1d7905868db3eccb0b7b76e413fda95`)에 대해 **Antigravity (Gemini 4) 독립 서브세션**이 수행한 3-렌즈(이론·증명·동결 정합성 / 하드웨어 패키지·운영 준비성 / 범위·주장·정직성) 적대적 감사다. **사람 검토자는 없으며**, v4.3/v4.3.1/v4.3.2 판에 대한 Fable 5.2 Max 재검토는 수행되지 않았다. 모든 대상 파일(`w7..w17`, `kf_gap`, `verification/v_eval1..7*`, `MILESTONE_H.md`, `REPORT_R9.md`)은 **읽기 전용**으로만 점검했으며 1바이트도 수정하지 않았다. IBM 호출·자격 증명 읽기·`git` 실행·저장소 내 `referee_sealed/` 직접 읽기는 0건이다.

---

## 1. 총괄 요약 및 렌즈별 판정

**최종 종합 판정: `SOUND` (Blocker 0 / Major 0 / Nit 3)**

- 직전 **V-eval7 AUDIT (`Blocker 0 / Major 2 / Nit 7`) + REHEARSE (`Nit 1`)** 총 **10건**의 지적 사항(`V7-L2-M1`, `V7-L3-M1`, `V7-L1-N1`, `V7-L1-N2`, `V7-L1-N3`, `V7-L2-N1`, `V7-L2-N2`, `V7-L2-N3`, `V7-L3-N1`, `REHEARSE N1`)이 **10/10 전수 완전 해소(CLOSED)** 되었음을 코드 전수 차분(`w16` vs `w17` 15개 수정 파일·22개 불변 파일), 메모리 내 이론 편집 재생, AST 정적 분석, 그리고 동결 `w17_campaign_v4_3_2/` 대상 실제 종단간 CLI 적대적 공격 실증(SIGMA `chmod 000`)으로 독립 확인했다. *(범위 외 불변 문서인 `research/r9_robustness/REPORT_R9.md` 단독 헤더의 이전 `L3-N2`만 기존대로 `UNCHANGED` 유지.)*
- 특히 v4.3.1에서 발견된 2건의 Major는 다음과 같이 완전히 닫혔다:
  1. **`V7-L2-M1` 완전 차단 확인:** 동결 `w17_campaign_v4_3_2/`를 대상으로 `wrong_submission_B_ibm_job_id_bypass`, 실패 `refetch` 뒤 원본 복원 후 `final` 강행, `post_refetch_submission_B_swap_unchecked`(IBM job ID 변조 및 동일 `ibm_job_id`·`submitted_ids` 유지 상태의 미세 필드 변조), `s4p_order open` 위조 `ibm_job_id`, 빈 `ibm_job_id` 등 모든 우회 공격을 실제 CLI(`verified_run.py` + 스텁 런타임 + SIGMA `chmod 000`)로 재현·공격한 결과 **전원 닫힌 쪽 차단(`outcome: "no-conclusion"`, `sigma_opened_after: false`, `opened_map.json` 미생성, `dupblock_B.json` 미생성)** 되었으며, 정상 양성 대조군만 `CAMPAIGN OUTCOME: success` (`10/10`, `p = 1/3628800`)로 통과했다.
  2. **`V7-L3-M1` 완전 해소 확인:** `THEOREM_v4_3_2.md`, `campaign_v4_3_2.json`, `OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md`, `RULE_V42_NOTE.md`, `REBLIND_V4X_RULE.json`, `freeze/RESULTS.md`, `integrate/RESULTS.md`, `MILESTONE_H.md` 9개 문서 전체에서 `V-eval8` 언급 10건 전수가 예정·대기·진행형이며, 미완료 검증을 과거형으로 단정하는 허위 서술은 **0건**이다.
- 추가 적대적 정밀 점검 결과 **차단(Blocker) 0건, 중대(Major) 0건**이며, 실행 안전성이나 수학적 상한을 훼손하지 않는 극소형 문서·방어타입 **Nit 3건**(`V8-L1-N1`, `V8-L2-N1`, `V8-L2-N2`)만 투명하게 기록한다.

| 렌즈 | 감사 대상 | 판정 | Blocker | Major | Nit | 핵심 요약 |
|:--|:--|:--|--:|--:|--:|:--|
| **Lens 1** | 이론·증명·동결 등록 정합성 (`THEOREM_v4_3_2.md`, `campaign_v4_3_2.json`, `f3_freeze.json`, `revisions`, `allowlist`) | **`SOUND`** | 0 | 0 | 1 | `THEOREM_v4_3_1.md`→`THEOREM_v4_3_2.md` 22건(`W01`–`W22`) 100% 바이트 재현, **78/78** 핀·**60/60** `design_screens`·**35/35** 인라인 해시·**81/81** 본문 축약 해시·**44/44** `freeze.changes_from_draft`(`"freeze"` 포함) 전수 일치, 활성 `DRAFT`/`pending` **0건**, 핵심 상한($9.0\times 10^{-7}$, $9.0\times 10^{-6}$, $2/10!$) 및 65/65 도달 가능 $(r,M)$·7/7 예외 `NOT COMPUTED` 불변, `V7-L1-N1`~`N3` 전수 해소. 다만 `THEOREM_v4_3_2.md` L1237·L1362의 `dupblock_B.json` 작성 vs PSI 유효성 내부 순서 압축 표현 1건(`V8-L1-N1`). |
| **Lens 2** | 하드웨어 실행 패키지·운영 준비성 (`USER_PACKAGE/` 37파일 vs 동결 `campaign_v4_3_2.json`, `MILESTONE_H.md`) | **`SOUND`** | 0 | 0 | 2 | 37/37 정규 파일(`a40e48ce…`), `check_user_package.py --show` `PACKAGE OK`(0 `.pyc`, 구 `w16` 거부), `r6env.sh` bash/zsh 정상, 18/18 `verified_run.py` 부트스트랩, 93/93 안내서 CLI 명령어·8/8 Job B 플래그 일치, 41분기(`B01–B44`), `MILESTONE_H.md` 17/17 해시 일치, **`V7-L2-M1` 종단간 CLI 공격 전수 차단(SIGMA `chmod 000`)**, **`V7-L2-N1` 경로/심볼릭/하드링크 19/19 거부**, `V7-L2-N2` 27/27 `.py` AST 죽은 코드 0건, `V7-L2-N3`·`REHEARSE N1` 전수 해소, `H4-F1`·`prejob_v431` 건전. 다만 오류 문구·문서의 `record_B.json` 표기(실제 경로 `operator/job_B.json`, `V8-L2-N1`) 및 비실행 합성 입력의 타입/누락 극단 경계(`V8-L2-N2`) 2건 Nit. |
| **Lens 3** | 범위·주장·정직성 (`THEOREM_v4_3_2.md`, `campaign_v4_3_2.json`, `OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md`, `freeze/RESULTS.md`, `MILESTONE_H.md`, `REPORT_R9.md`) | **`SOUND`** | 0 | 0 | 0 | **`V7-L3-M1` 완전 해소**(9개 문서 전체 `V-eval8` 과거형 허위 주장 **0건**), **`V7-L3-N1` 완전 해소**(`THEOREM_v4_3_2.md` §B3 L1287 교차 모델 계보·Fable 미재검토·사람 검토 없음·R9 `e01 ≥ 0.45` 반영), 5대 핵심 문서 정직성 공시 매트릭스 **100% 완비**, `REPORT_R9.md` 14/14 원시 JSON 해시 일치. *(범위 외 미수정 `REPORT_R9.md`의 이전 `L3-N2`는 `UNCHANGED` 기록.)* |
| **합계** | **Campaign v4.3.2 전체** | **`SOUND`** | **0** | **0** | **3** | **Blocker 0 / Major 0**, V-eval7 지적 10/10 완전 해소, 경미한 비악용 Nit 3건. |

---

## 2. 대상 무결성 및 기존 기준선 불변 검증

감사 전후 모든 동결 대상과 이전 기준선(`w13`–`w16`)은 1바이트도 변경되지 않았으며, `w15`–`w17` 및 `verification/v_eval8_parts/AUDIT/` 내 `__pycache__`/`.pyc`/`.pyo`는 **0건**, `/tmp/v432_eval8_audit_*` 및 임시 스크래치 디렉터리 잔존 **0건**이다.

| 대상 파일 / 디렉터리 | 기대 SHA-256 / 기준 | 감사 확인 |
|:--|:--|:--|
| `w17_campaign_v4_3_2/campaign_v4_3_2.json` | `cfc2a6b2474ea91d4bc5b63d76334729d1d7905868db3eccb0b7b76e413fda95` | **일치 (불변)** (`campaign_v4_3_2.sha256` 일치) |
| `w17_campaign_v4_3_2/analyst_allowlist_v4_3_2.json` | `19b833b653c52acf3374e4db254ecfe9969ca367b43f7fb263bf00d98b47f470` | **일치 (불변)** |
| `w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md` | `7285321b9669f6999bc301b37257586582446241f6e1162523f00dd304a589ab` | **일치 (불변)** (`THEOREM_v4_3_1.md` + 22편집 100% 바이트 재현) |
| `w17_campaign_v4_3_2/campaign_v4_3_2_DRAFT.json` | `434186d1c669f492e8a084c38848569d1370c4ab53c807ca2c77730ae6fce2fb` | **일치 (불변)** |
| `w17_campaign_v4_3_2/USER_PACKAGE/` (37파일 `tree_digest`) | `a40e48ce20ebb116efd63205b6d12f8a732178423c59142d5f1a4d5a848d6265` | **일치** (`pins` **78/78**, `design_screens` **60/60**, 특수파일·링크·바이트코드 **0건**) |
| `w16_campaign_v4_3_1/campaign_v4_3_1.json` | `17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8` | **일치 (기존 동결 불변)** |
| `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md` | `29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043` | **일치 (기존 동결 불변)** |
| `w15_campaign_v4_3/campaign_v4_3.json` | `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` | **일치 (기존 동결 불변)** |
| `w14_campaign_v4_2/campaign_v4_2.json` | `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3` | **일치 (기존 동결 불변)** |
| `w13_campaign_v4_1/protocol/prejob_v41.py` | `d015a0e3f9e457e6f5e230f85dfd96757e2db9b7ec84498d32bd28d7c37365d1` | **일치 (원본 불변)** |
| `research/r9_robustness/REPORT_R9.md` 원시 JSON 14건 | 본문 표의 14개 64-hex SHA-256 | **14/14 일치** |

- `w16_campaign_v4_3_1/USER_PACKAGE/`(37파일) vs `w17_campaign_v4_3_2/USER_PACKAGE/`(37파일) 파일 단위 전수 차분 결과: **추가 0건**, **삭제 0건**, **수정 15건**, **바이트 동일 22건** (`budget_v42.py`, `prejob_v431.py`, `rule_v42_extras.py`, `derive_check.py`, `probe_circuits/*`, `api_smoke.py`, `s2_backend.py`–`s4f_analyst.py`, `s6_package.py`, `stub_runtime_src.py` 포함). 수정된 15개 파일의 전체 줄 단위 차분을 직접 검수했다.

---

## 3. 직전 V-eval7 지적 사항 전수 해소 대조표 (총 10건 + 범위 외 1건)

| 이전 ID | 출처 · 등급 | 요약 | v4.3.2 판정 | 직접 검증 근거 |
|:--|:--|:--|:--|:--|
| **`V7-L2-M1`** | V-eval7 AUDIT L2 · **Major** | `referee_v42.export_check()`가 `refetch["match"]` 및 `public_submission_sha256`을 무시해 `ibm_job_id` 불일치 실패 `refetch` 또는 재조회 후 교체에도 `final`이 SIGMA를 열고 `success` 반환; `s4p_order` `ibm_job_id` 미대조 | **CLOSED** | `referee_v42.py` L190–215가 `refetch.get("match") is True` (`EXPORT_FIDELITY_MATCH_FALSE`), `public_submission_sha256` (`EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH`), `sub_ibm_job_id == refetch["ibm_job_id"]` (`EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH`) 강제; `s4g_referee.py` L381–385 연동; `s4p_order.py` L132–139 `PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH` 강제; **실제 CLI 공격 4종(위조 ID·실패 후 복원·재조회 후 ID 교체·재조회 후 미세 필드 교체) SIGMA `chmod 000`에서 전원 `no-conclusion` + SIGMA 비개봉 실증**, `B44` 추가(41/41분기) |
| **`V7-L3-M1`** | V-eval7 AUDIT L3 · **Major** | 동결 `THEOREM_v4_3_1.md` L55·L764·L1399가 미실행 V-eval7을 과거형 "확인되었다"/"수행했다"로 허위 서술 | **CLOSED** | `THEOREM_v4_3_2.md` L12·L55·L764·L1399 및 `campaign_v4_3_2.json` L7·L1311·L1790, `freeze/RESULTS.md` L24, `MILESTONE_H.md` L3·L224 등 9개 문서 전체의 `V-eval8` 언급 10건 전원 예정·대기·진행형(과거형 확정 서술 **0건**) |
| **`V7-L1-N1`** | V-eval7 AUDIT L1 · Nit | `THEOREM_v4_3_1.md` §A6 표 항목 번호 `17` 중복 | **CLOSED** | `THEOREM_v4_3_2.md` §A6 행 번호 엄밀히 `[1..18]`(`17` = R9 `e01 ≥ 0.45`, `18` = 레지스터 의존 기제 M7/M8); §C.1 L1461 `"항목 18(v4.2 원문 당시 항목 17, 레지스터 의존 기제)"` 정정; L986·L1287·등록 JSON의 `"항목 17"` 단일 지칭 확보 |
| **`V7-L1-N2`** | V-eval7 AUDIT L1 · Nit | 11곳 잔여 `dupblock_B.json` "공개 뒤 개봉" 시점 표현 | **CLOSED** | 11곳 전원(`THEOREM_v4_3_2.md` L829·L1362, `campaign_v4_3_2.json` L932·L1366·L1382·L1396·L1669, `s4g_referee.py` L6–7, `referee_v42.py` L22·L30–31, `REBLIND_V4X_RULE.json` L84, `reblind_v4x.py` L22·L358, `RULE_V42_NOTE.md` L26·L218)을 "`final`이 SIGMA 개봉 전 공개 `decode_B`에서 계산·`publish/dupblock_B.json` 기록 후 `outcome.json`과 함께 공개"로 통일 (`"중복 키 차단이 공개된 뒤"` 0건) |
| **`V7-L1-N3`** | V-eval7 AUDIT L1 · Nit | `THEOREM` 잔여 `"초안"`, `computed_by` 교차참조, `deprecated_copies` `v4.3`, `(R)` vs `(U_sigma)`, `changes_from_draft` `"freeze"` 누락 | **CLOSED** | `THEOREM_v4_3_2.md` L229/L445/L1650 정비(역사적 v1/조각 언급 4건만 잔존); `campaign_v4_3_2.json` `computed_by` L1379에 C1/F13/public `submission_B`/`AUDIT_BINDING_NOT_SIGMA` 명시; `deprecated_copies` L1065–1070에 `w16` 추가 및 `v4.3.2` 갱신; `randomisation_dependency` L1756 `(U_sigma)` 통일; `freeze.changes_from_draft` **44/44** 구조 차분 정확 일치(`"freeze"` 포함) |
| **`V7-L2-N1`** | V-eval7 AUDIT L2 · Nit | `s4g_referee.public_values` 경로 제한 비대칭(`shots_*`/`commitments_*` 누락) 및 `os.link` 하드링크 우회 | **CLOSED** | `s4g_referee.py` L76–88이 모든 `--public-file`(`commitments_*`, `shots_*`, `submission_*`)에 `$WS`/`$INST` 외부·정규 파일·`os.path.samefile` 하드링크 거부 적용; `s4p_order.py` L59–62 및 `s5_publish.py` L122–123·L166–167 동일 적용; **실제 CLI 공격 19/19 거부**(`$WS`·`$INST` 경로, 심볼릭 링크, `os.link` 하드링크, 심볼릭→하드링크 연쇄 포함) |
| **`V7-L2-N2`** | V-eval7 AUDIT L2 · Nit | `referee_v42.py` L332–342 도달 불가능한 죽은 코드 | **CLOSED** | 해당 블록 완전 삭제 확인; `USER_PACKAGE/` 내 **27/27** `.py` 파일 전체 AST 구문·`return`/`raise` 이후 도달 불가 문장 스캔 결과 **0건** |
| **`V7-L2-N3`** | V-eval7 AUDIT L2 · Nit | `USER_PACKAGE/` 8곳 잔여 구 버전·초안 독스트링/문구 | **CLOSED** | 8곳 전수 정리 확인(`RULE_V42_NOTE.md` L26·L57·L76, `s4g_referee.py` L15, `verified_run.py` L1, `referee_v42.py` L1–3, `s0_preflight.py` L236, `OPERATOR_GUIDE_KO.md` L520 `"v4.3.2에서는"`) + 37파일 전수 스캔 활성 잔여 토큰 **0건** |
| **`V7-L3-N1`** | V-eval7 AUDIT L3 · Nit | `THEOREM_v4_3_1.md` §B3 L1287 보고 문장 틀 `"같은 모델"` 잔존 | **CLOSED** | `THEOREM_v4_3_2.md` L1287이 Claude Opus 5.5(v4.2 원문·초기 코드) → Antigravity(Gemini 4) 교차 모델 v4.3/v4.3.1/v4.3.2 개정·검증, v4.3 이후 Fable 5.2 Max 미재검토·사람 전문가 검토 없음, R9 `e01 ≥ 0.45`(`§A6 항목 17`)을 정확히 수록 |
| **`REHEARSE N1`** | V-eval7 REHEARSE · Cosmetic Nit | `s5_publish.py list`의 `shots_A`/`shots_B` 용도에 `refetch` 미표기 | **CLOSED** | `s5_publish.py` `TABLE` L42–50 및 실제 `s5_publish.py --ws $WS list` 출력에 `shots_A.sha256`=`--public-file (refetch / gate / final)`, `commitments_A.txt`=`--public-file (gate / final)`, `shots_B.sha256`=`--public-file (refetch / final)`, `refetch_{A,B}.json`=`record only (v4.3+)` 반영 확인 |
| *`L3-N2`* | *V-eval6 AUDIT L3 · Nit (범위 외)* | *단독 문서 `research/r9_robustness/REPORT_R9.md` 헤더의 사람 검토 없음/벤치마크 문구 부재* | ***UNCHANGED*** | *`REPORT_R9.md`는 v4.3.2 패치 범위 밖의 고정 보고서로 미수정(상위 v4.3.2 5대 핵심 문서는 전원 공시 완비; 원시 JSON 해시 14/14 일치)* |

---

## 4. 렌즈별 상세 감사 결과 및 신규 발견 사항

### 4.1 Lens 1 — 이론, 증명 및 동결 등록 무결성 (`SOUND`: Blocker 0 / Major 0 / Nit 1)

#### 건전성 확인 핵심
1. **이론 편집 바이트 재현 및 해시 전수 일치:** 불변 `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md`(`29dc689a…f56043`)에 `w17_campaign_v4_3_2/theory/apply_v432_theory_edits.py`의 22개 편집(`W01`–`W22`, 각 정확히 1회 일치)을 메모리에서 재생 적용한 결과 동결 `THEOREM_v4_3_2.md`(`7285321b…a589ab`)와 **100% 바이트 일치**한다(`provenance.json` 일치). 본문의 축약 SHA-256 토큰 **81/81**개가 디스크·핀·역사 기록 해시와 100% 일치하며, 모든 `w17_campaign_v4_3_2/USER_PACKAGE/` 인용 파일이 최신 v4.3.2 해시와 정확히 일치한다.
2. **동결 등록 무결성 및 차분 검증:**
   - `pins` **78/78** (`freeze.pins_rehashed.n_pins == 78 == len(pins)`), `design_screens` **60/60**, 인라인 파일-해시 쌍 **35/35** 및 `fix_files_sha256`/`documents`/`analyst`/`rule` 불일치 **0건**.
   - `campaign_v4_3_2_DRAFT.json`(`434186d1…`) → `campaign_v4_3_2.json`(`cfc2a6b2…`)의 독립 구조 차분 결과 정확히 **44개 경로**가 변경되었으며 `freeze.changes_from_draft`(44개, 최상위 `"freeze"` 포함)와 **44/44 100% 일치**(누락 0, 초과 0).
   - 활성 메타데이터 내 잔여 `DRAFT`/`pending` 토큰 **0건**(오직 `from_draft`/`changes_from_draft`/`integrate_end_to_end_on_draft`/역사 `fragments.chain.file`/`item_5.pending: false` 및 동결 시점 사실인 `status`/`independent_verification`의 V-eval8 대기 표기만 존재).
   - `campaign_v4_3_2_revisions.json` 5단계 이력(`v4 → v4.1 → v4.2 → v4.3 → v4.3.1 → v4.3.2`) 해시 사슬·초안 해시 100% 연속 일치. Job B 순서 약속값 `33c8948b…`은 `f1_seed_commitment.json`과 일치하며 v4.1–v4.3.1 약속값 4종과 모두 다르다(5/5 고유).
3. **핵심 수학 상한 및 규약 불변:** 키당 $9.0\times 10^{-7}$, 캠페인 $9.0\times 10^{-6}$, 무작위화 $2/10!$ 상한과 PART A/B 증명 구조 불변. `rule_v42_extras.py` v3의 도달 가능 **65/65** $(r,M)$ 조합에서 $p \le 10^{-6} \iff (F'=0 \land r \ge 8)$ 일치(`10/10` → `1/3628800`, `8/10` → `1/1814400 = 2/10!`), 7종 예외 주입(`ValueError`~`RecursionError`) **7/7** `computed=False, p="NOT COMPUTED"` 및 `outcome="success"` 유지 확인. `s3_probe.PROBE_DEFAULTS`와 등록 `operator_chain.probe_rules` 100% 일치.

#### Lens 1 발견 사항
- **Blocker:** 0건.
- **Major:** 0건.
- **Nit (1건):**
  - **[`V8-L1-N1`] `THEOREM_v4_3_2.md` §B3 L1237 및 §B4 L1362의 `dupblock_B.json` 기록 vs PSI 유효성 내부 순서 압축 표현**
    - **위치:** `w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md` L1237, L1362 (대조: `THEOREM_v4_3_2.md` L829, `OPERATOR_GUIDE_KO.md` L566, `guide/ref/s4g_referee.py` L385–390·L413).
    - **근거:** 실제 `s4g_referee.py final`은 C1·F13 통과 직후 `RV.preseal()`(L385–388)에서 `publish/dupblock_B.json`을 먼저 기록한 뒤 `RV.unseal()`(L413)에서 PSI 단계 유효성(Rep 확정)을 검사하고, 통과한 경우에만 SIGMA를 연다(`OPERATOR_GUIDE_KO.md` L566 및 `THEOREM_v4_3_2.md` L829와 정확히 일치). 반면 L1237·L1362는 "C1·F13·PSI 유효성을 확인/통과한 뒤 `publish/dupblock_B.json`을 기록"으로 내부 순서를 압축 기술했다. `dupblock_B.json`은 이미 공개된 `decode_B.json`의 결정적 함수(`uses_sealed_map=false`)이며 PSI/SIGMA 어느 쪽도 읽지 않고 어떤 상한·봉인 안전성에도 영향이 없으므로 순수 서술 정밀도 Nit다.

---

### 4.2 Lens 2 — 하드웨어 패키지 및 운영 준비성 (`SOUND`: Blocker 0 / Major 0 / Nit 2)

#### 건전성 확인 핵심
1. **단일 패키지·쉘·CLI·리허설·`MILESTONE_H.md`:**
   - `w17_campaign_v4_3_2/USER_PACKAGE/` **37/37** 정규 파일(심볼릭 링크 0, 바이트코드 0, `tree_digest = a40e48ce…8d6265`). `check_user_package.py --show` exit `0` (`PACKAGE OK`, `pycache_files = 0`); 구 `w16_campaign_v4_3_1/USER_PACKAGE/tools/check_user_package.py`에 v4.3.2 등록 전달 시 exit `1` (`PACKAGE REFUSED`) 확인.
   - `tools/r6env.sh`: `/bin/bash -n` 및 `/bin/zsh -n` exit `0`; 격리 `HOME`에서 bash·zsh 양쪽 소싱 시 `$REG`, `$REG_SHA_FILE`, `$INST`–`$RH`(`r6_v432_*`), `r6py`(`isolated=1`, `dont_write_bytecode=1`, `pycache_prefix` 활성) 정상 동작.
   - **18/18** CLI 진입점 `verified_run.py` 부트스트랩 확인. 독립 AST 파서로 `OPERATOR_GUIDE_KO.md` 코드 블록 내 **93/93** CLI 명령어 플래그 전수 검증 통과(`0` 미일치) 및 **8/8** Job B `verify`/`refetch`/`final`/`open`의 `--public-file $RB/submission_B.json` 전달 확인.
   - `rehearsal_v42.py` **41개 분기**(`B01`–`B44`, `B44_refetch_mismatch_and_submission_swap_refused` 포함) 및 `MILESTONE_H.md` 내 64-hex 해시 **17/17** 100% 일치 확인.
   - `budget_v42.py` (`H4-F1` 4종 비정상 `submitted_cap` 차단, 클램프 경계 `85.0→True`/`85.1→False`, `min_remaining_table` `499..283`/`465..283`, `rep_delay_max_s = 1.6007 ms`, `f9_ratio_max = 1.4314`) 및 `prejob_v431.py` (`CALZXT_minus_CALZ_err` 실증 출력 + `P5_REMAINING_INVALID`/`P5_USAGE_MALFORMED` 차단) 모두 건전.
2. **`V7-L2-M1` 적대적 공격 종단간 실증 (`verified_run.py` + 스텁 + SIGMA `chmod 000`):**

| 공격 / 시험 시나리오 | 대상 CLI / 함수 | 관찰 결과 | 판정 |
|:--|:--|:--|:--|
| `export_check()` 비-`True` `match` 7종 (`False`/`None`/`"true"`/`"True"`/`1`/`[True]`/키 누락) | `referee_v42.export_check` | 7/7 `ok=False`, `EXPORT_FIDELITY_MATCH_FALSE` | **차단** |
| `export_check()` `public_submission_sha256` / `sub_ibm_job_id` 변조·누락·빈값·비dict 10종 | `referee_v42.export_check` | 10/10 `ok=False` (`PUBLIC_SUBMISSION_MISMATCH` / `SUBMISSION_JOB_ID_MISMATCH` / `NOT_CHECKED`) | **차단** |
| **Exploit 1 (`wrong_submission_B_ibm_job_id_bypass`)**: 로컬+`$RB` `submission_B.json`의 `ibm_job_id="FORGED_IBM_JOB_999"` | `s4p_order verify`, `s4g refetch B`, `s4g final` (SIGMA `000`), `s4p_order open` | `verify` exit 1(`PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH`), `refetch` exit 1(`match: false`), `final` **`no-conclusion`**(`EXPORT_FIDELITY_MATCH_FALSE`+`SUBMISSION_JOB_ID_MISMATCH`, **SIGMA 비개봉**, `opened_map`/`dupblock` 미생성), `open` exit 1(`PUB_ORDER_B.opening.json` 미생성) | **완전 차단** |
| **Exploit 1b**: 실패 `refetch`(`match: false`) 뒤 원본 `submission_B.json` 복원 후 재-`refetch` 없이 `final` 강행 | `s4g final` (SIGMA `000`) | **`no-conclusion`**(`EXPORT_FIDELITY_MATCH_FALSE`+`PUBLIC_SUBMISSION_MISMATCH`), **SIGMA 비개봉** | **완전 차단** |
| **Exploit 2 (`post_refetch_submission_B_swap_unchecked`)**: 정상 `refetch`(`match: true`) 후 `ibm_job_id="POST_REFETCH_SWAP_888"` 교체 → `final` | `s4g final` (SIGMA `000`) | **`no-conclusion`**(`PUBLIC_SUBMISSION_MISMATCH`+`SUBMISSION_JOB_ID_MISMATCH`), **SIGMA 비개봉** | **완전 차단** |
| **Exploit 2b**: 정상 `refetch` 후 **동일 `ibm_job_id`·`submitted_ids` 유지**한 채 여분 필드 1개 삽입 → `final` | `s4g final` (SIGMA `000`) | **`no-conclusion`**(`EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH`), **SIGMA 비개봉** | **완전 차단** |
| **Exploit 3**: 정상 `final` 뒤 위조 `ibm_job_id`로 `s4p_order open` 및 빈 `ibm_job_id=""`로 `s4p_order verify` | `s4p_order open` / `verify` | 둘 다 exit `1`(`PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH`), `PUB_ORDER_B.opening.json` 미생성 | **완전 차단** |
| **양성 대조군**: 정상 공개 파일로 `verify → refetch B → final → open` | 전체 체인 R | `outcome: "success"`, `10/10` 인증, 거짓 `0`, `p = 1/3628800`, `PUB_ORDER_B.opening.json` 정상 생성, `pycache_prefix` 빈 상태(`0`) | **정상 통과** |

3. **`V7-L2-N1` 경로·심볼릭 링크·하드링크 적대적 실증 (19/19 거부):**
   - `$WS/publish/` 직접 전달(`shots_A`, `commitments_A`, `shots_B`, `submission_B`: 4/4 거부 `outside $WS`), `$INST/` 내부 사본(`shots_A`: 1/1 거부 `outside $INST`), 심볼릭 링크(`refetch A`, `verify`, `readback`: 3/3 거부), `os.link` 하드링크(`refetch A`, `final commitments_A`, `refetch B shots_B`, `final commitments_B`, `refetch B submission_B`, `verify`, `readback submission_B`, `readback shots_A`, `readback-instance campaign_reblinded.json`: 9/9 거부 `hardlink`), 심볼릭 링크→하드링크 2단 연쇄(`verify`, `refetch B`: 2/2 거부 `hardlink`).

#### Lens 2 발견 사항
- **Blocker:** 0건.
- **Major:** 0건.
- **Nit (2건):**
  - **[`V8-L2-N1`] 오류 메시지·문서의 `record_B.json` 표기 vs 실제 파일 경로 `operator/job_B.json`**
    - **위치:** `w17_campaign_v4_3_2/USER_PACKAGE/guide/ref/s4p_order.py` L138 (`!= record_{job}.json job_id`), `USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md` L33·L80·L564, `w17_campaign_v4_3_2/campaign_v4_3_2.json` L5·L25·L932·L1677, `MILESTONE_H.md` L217.
    - **근거:** `s4p_order.py` L132는 `H.record_path(ws, job)`(`hwlib.py` L796: `$WS/operator/job_B.json`)을 정확히 읽으며, `s4p_order.py` 독스트링 L17·L21도 `operator/job_B.json`으로 바르게 적었다. 그러나 L138 오류 문구와 v4.3.2 안내서/등록 서술은 V-eval7 감사 약칭인 `record_B.json`을 그대로 사용해 실제 파일명과 어긋난다(기능·보안 영향 없음).
  - **[`V8-L2-N2`] 비실행 합성 입력에 대한 `export_check()` 타입 경계 및 `s4p_order.py` L133 `job_B.json` 부재 시 건너뜀**
    - **위치:** `w17_campaign_v4_3_2/USER_PACKAGE/protocol42/referee_v42.py` L203·L211; `w17_campaign_v4_3_2/USER_PACKAGE/guide/ref/s4p_order.py` L133–139.
    - **근거:** (1) `export_check()` L203은 `ibm_job_id is None`만 검사해 비어 있거나 공백뿐인 문자열(`""` for Job A, `"   "`)이나 파이썬 `True == 1` 유형 혼용을 직접 단위 호출에서 거부하지 않는다(실제 IBM/스텁 런타임은 항상 비공백 문자열을 반환하므로 실제 경로에서는 재현 불가). (2) `s4p_order.py` L133은 `if os.path.exists(rec_path):` 조건을 두어 `$WS/operator/job_B.json`이 삭제된 상태에서 위조 `ibm_job_id`로 `verify`를 호출하면 exit `0`으로 통과한다(실증 확인). 그러나 `$WS/operator/job_B.json`이 없으면 `s4g_referee.py refetch --job B`가 실패해 `final` 자체가 거부되고, `refetch` 이후 삭제해도 `final`이 `public_submission_sha256`과 `refetch["ibm_job_id"]`를 여전히 강제하므로 판정 경로 우회는 불가능하다.

---

### 4.3 Lens 3 — 범위, 주장 및 정직성 (`SOUND`: Blocker 0 / Major 0 / Nit 0)

#### 핵심 공시 매트릭스 (9개 문서 전수 검사)

| 공시 항목 | `campaign_v4_3_2.json` | `THEOREM_v4_3_2.md` | `OPERATOR_GUIDE_KO.md` | `CHECKLIST_KO.md` | `MILESTONE_H.md` | `RULE_V42_NOTE.md` | `REBLIND_V4X_RULE.json` | `freeze/RESULTS.md` |
|:--|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|
| `REPORT_R9.md` 인용 | **O** | **O** | **O** | **O** | **O** | **O** | — | — |
| R9 성공률 `~65–85%` / `~35–65%` / `<5–30%` | **O** | **O** | **O** | **O** | **O** | — | — | — |
| R9 `e01 ≥ 0.45` 및 `0.20–0.80%` 잔존 FC | **O** | **O** | **O** | **O** | **O** | **O** | — | — |
| Claude Opus 5.5 → Antigravity (Gemini 4) 인수인계 | **O** | **O** | **O** | **O** | **O** | **O** | **O** | — |
| v4.3/v4.3.1/v4.3.2 Fable 5.2 Max 재검토 없음 | **O** | **O** | **O** | **O** | **O** | **O** | **O** | **O** |
| 사람 검토 없음 | **O** | **O** | **O** | **O** | **O** | **O** | **O** | **O** |
| 암호해독 아님($r=11$ 하드웨어 벤치마크) | **O** | **O** | **O** | **O** | **O** | — | — | — |
| 자동승인 `H-D1–H-D8b` 사용자 미확인 | **O** | **O** | **O** | **O** | **O** | — | — | **O** |
| 동결 v4.3.2 해시 `cfc2a6b2…` 기재 | (자기 자신) | — | §0.6 대조 지시 | 대조 지시 | **O** (L3, L220) | — | — | **O** (L10) |
| `V-eval8` 미완료 동결 시점 시제 준수 (`V7-L3-M1`) | **O** | **O** | **O** | **O** | **O** | **O** | **O** | **O** |

#### Lens 3 발견 사항
- **Blocker:** 0건.
- **Major:** 0건.
- **Nit:** 0건. *(단독 고정 문서 `research/r9_robustness/REPORT_R9.md`는 v4.3.2 범위 밖으로 미수정되어 이전 `L3-N2`가 `UNCHANGED`로 유지되며, 그 원시 JSON 해시 14/14는 디스크와 정확 일치한다.)*

---

## 5. 종합 결론

동결된 **Campaign v4.3.2** (`w17_campaign_v4_3_2/campaign_v4_3_2.json`, SHA-256 `cfc2a6b2474ea91d4bc5b63d76334729d1d7905868db3eccb0b7b76e413fda95`, 단일 패키지 37파일 `tree_digest = a40e48ce…8d6265`, `THEOREM_v4_3_2.md` `7285321b…`)는 직전 V-eval7의 모든 지적 사항 10/10(`V7-L2-M1`, `V7-L3-M1`, Nit 8건)을 빠짐없이 닫았으며, 3개 렌즈 독립 적대적 감사 결과 **Blocker 0 / Major 0 / Nit 3**으로 **`SOUND`** 판정이다.

- 본 감사는 **시뮬레이션·정적·적대적 코드/문서 감사**에 한정되며, 실제 IBM 하드웨어 성공을 보장하지 않는다(R9 모형 기반 성공률 구간 및 `e01 ≥ 0.45` 반례, 사람 검토 없음, Fable v4.3+ 미재검토, 사용자 전용 준비 및 결정 `H-D1–H-D8b` 확인 필요는 모두 그대로 유지된다).
- 발견된 3건의 경미한 Nit(`V8-L1-N1`, `V8-L2-N1`, `V8-L2-N2`)는 어느 것도 보안 경계·수학 상한·정상 운영 절차를 해치지 않으므로 추가 재동결 없이 하드웨어 전 사용자 확인 단계로 진행하기에 타당하다.

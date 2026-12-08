# Campaign v4.3.2 동결 기록 (`w17_campaign_v4_3_2/freeze/`)

- 작성일: 2026-12-08 · 결정: `MILESTONE_H.md` **H-D8b** (V-eval7 AUDIT Major 2건 `V7-L2-M1`·`V7-L3-M1` 및 Nit 8건 전수 해소) · 작성: Antigravity(Gemini 4) 주 세션
- 시뮬레이션 한정. IBM 제출 없음, 자격 증명·계정 호출 없음, Fable 5.2 Max v4.3~v4.3.2 재검토 없음, 사람 검토 없음.

## 동결 산출물 및 SHA-256

| 항목 | 경로 | SHA-256 |
|:--|:--|:--|
| 동결 등록 | `w17_campaign_v4_3_2/campaign_v4_3_2.json` | `cfc2a6b2474ea91d4bc5b63d76334729d1d7905868db3eccb0b7b76e413fda95` |
| 등록 해시 기록 | `w17_campaign_v4_3_2/campaign_v4_3_2.sha256` | 동결 등록 sha256 일치 확인 |
| 개정 이력 | `w17_campaign_v4_3_2/campaign_v4_3_2_revisions.json` | v4.1 → v4.2 → v4.3 → v4.3.1 → v4.3.2 연속 이력 |
| 분석자 허용 목록 | `w17_campaign_v4_3_2/analyst_allowlist_v4_3_2.json` | `19b833b653c52acf3374e4db254ecfe9969ca367b43f7fb263bf00d98b47f470` |
| 정리 보충 문서 | `w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md` | `7285321b9669f6999bc301b37257586582446241f6e1162523f00dd304a589ab` |
| 단일 사용자 패키지 | `w17_campaign_v4_3_2/USER_PACKAGE/` (37파일) | `tree_digest = a40e48ce20ebb116efd63205b6d12f8a732178423c59142d5f1a4d5a848d6265` |
| Job B 순서 약속값 | `~/r6_sealed_campaign_v4_3_2/referee_sealed/pub_order_seed_v4_3_2.json` (저장소 밖, 0600/0700) | `33c8948b41fa783ff0cb98c31adcd6e74f0b2ec9e93059eccc6f3e448ecc9dfc` |

## 동결 검증 요약 (`freeze/out/f3_freeze.json`)

- **핀 재해시:** `analyst_allowlist_v4_3_2.json`을 먼저 작성·핀 추가한 뒤 최종 `rehash_claims(c)` 실행 → `freeze.pins_rehashed.n_pins == len(pins) == 78` 일치, stale 0건; `freeze.changes_from_draft`에 최상위 `"freeze"` 포함(`V7-L1-N3` 해소).
- **`V7-L2-M1`·`H4-F1`·`prejob_v431` 동결 스모크:** 동결 `referee_v42.export_check()`에서 `match=False` (`EXPORT_FIDELITY_MATCH_FALSE`), `sub_ibm_job_id != refetch["ibm_job_id"]` (`EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH`), 재조회 후 `public_submission_sha256` 교체 (`EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH`) 모두 차단 확인; `budget_v42` 위조/`NaN` 상한 및 `prejob_v431` `CALZXT_minus_CALZ_err`/`NaN` 가드 통과.
- **기존 동결 불변 보존:** `w16_campaign_v4_3_1/` (`17bec9b8…`, `THEOREM_v4_3_1.md` `29dc689a…`), `w15_campaign_v4_3/` (`668b8444…`), `w13_campaign_v4_1/protocol/prejob_v41.py` (`d015a0e3…`) 100% 불변.
- **독립 사후 검증:** 빈 디렉터리 분석자 `verify_inputs` 통과(바이트코드 0), `check_user_package.py --show` (`r6env.sh` + `r6py`) `37/37 PACKAGE OK` (`pycache_files = 0`), 동결 `reblind_v4x` + `derive_check --mode public --mode psi --mode operator` `PASS`, 고정 `leakscan.py` 동결 산출물 6건 `exit 0` (`n_findings = 0`).
- **남은 단계:** 동결 바이트(`cfc2a6b2…`)에 대한 독립 검증 **V-eval8** (`REHEARSE+H2/H8`, 연속성 검증, 3렌즈 적대적 감사) 및 사용자 확인(`H-D1`–`H-D8b`).

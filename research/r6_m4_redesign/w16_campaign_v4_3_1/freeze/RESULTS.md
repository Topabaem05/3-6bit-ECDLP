# Campaign v4.3.1 동결 기록 (`w16_campaign_v4_3_1/freeze/`)

- 작성일: 2026-12-08 · 결정: `MILESTONE_H.md` **H-D8a** (V-eval6 AUDIT·H4-F1·REHEARSE 지적 전수 해소) · 작성: Antigravity(Gemini 4) 주 세션(Claude Opus 5.5 주간 한도 도달 이후 인수인계)
- 시뮬레이션 한정. IBM 제출 없음, 자격 증명·계정 호출 없음, Fable 5.2 Max v4.3/v4.3.1 재검토 없음, 사람 검토 없음.

## 동결 산출물 및 SHA-256

| 항목 | 경로 | SHA-256 |
|:--|:--|:--|
| 동결 등록 | `w16_campaign_v4_3_1/campaign_v4_3_1.json` | `17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8` |
| 등록 해시 기록 | `w16_campaign_v4_3_1/campaign_v4_3_1.sha256` | 동결 등록 sha256 일치 확인 |
| 개정 이력 | `w16_campaign_v4_3_1/campaign_v4_3_1_revisions.json` | v4.1 → v4.2 → v4.3 → v4.3.1 연속 이력 |
| 분석자 허용 목록 | `w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json` | `c89d9212a92ab35b22099e33c921f11889f58b58a9cdb83843cc477664154b3d` |
| 정리 보충 문서 | `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md` | `29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043` |
| 단일 사용자 패키지 | `w16_campaign_v4_3_1/USER_PACKAGE/` (37파일) | `tree_digest = cbcc728770bd246a097aa9f6e1d248f168e4f2082b00ed7243872c9bb76846f0` |
| Job B 순서 약속값 | `~/r6_sealed_campaign_v4_3_1/referee_sealed/pub_order_seed_v4_3_1.json` (저장소 밖, 0600/0700) | `b77db1ae203b1ee16e81829bc977aa41c31c64a4ed3a4cca4d94fe6fb8c4a559` |

## 동결 검증 요약 (`freeze/out/f3_freeze.json`)

- **핀 재해시 순서 수정 (`L1-M1` 해소):** `analyst_allowlist_v4_3_1.json`을 먼저 작성·핀 추가한 뒤 최종 `rehash_claims(c)`를 실행해 `freeze.pins_rehashed.n_pins == len(pins) == 77` 일치, stale 0건.
- **활성 메타데이터 정합 (`L1-M1`/`L1-N5`/`L3-N1` 해소):** `amendment.id = "v4.3.1"`, `campaign_version = "v4.3.1"`, 활성 필드 `DRAFT`/`pending` 잔여 0건, `pins_note` 단일화, `out_of_model_caveats` 및 `status`에 `REPORT_R9.md` 핵심 추정치(~65–85% / ~35–65% / <5–30%, `e01 >= 0.45` 0.20–0.80%) 명시.
- **기존 동결 보존:** `w15_campaign_v4_3/campaign_v4_3.json`(`668b8444…`), `w15_campaign_v4_3/theory/THEOREM_v4_3.md`(`3763be90…`), `w13_campaign_v4_1/protocol/prejob_v41.py`(`d015a0e3…`) 100% 불변 확인.
- **예산 및 방어심층 (`H4-F1`):** 사전 job(35 s) 포함 최악 상한 합 **458 s ≤ 480 s**; `budget_v42.after`에서 위조 상한(`SUBMITTED_CAP_ABOVE_REGISTERED`)·`NaN`(`SUBMITTED_CAP_INVALID`) 직접 차단 확인.
- **사전 job 모듈 (`prejob_v431.py`):** `CALZXT_minus_CALZ_err` 키 출력 및 `remaining_after_s=NaN` 시 `DO_NOT_START (P5_REMAINING_INVALID)` 차단 확인.
- **독립 사후 검증:**
  - 빈 디렉터리 분석자 `verify_inputs`: 통과, 바이트코드 0건.
  - `referee_v42.Ctx42`: 동결 등록에서 정상 적재(`dup`, `rand`, `export_fidelity`, `rule_v42_extras` v3).
  - `USER_PACKAGE/tools/check_user_package.py --show` (`r6env.sh` + `r6py`): `PACKAGE OK`, 37/37 핀 일치, `pycache_files = 0`.
  - 동결 등록 `reblind_v4x.py prepare` + `derive_check.py --mode public --mode psi --mode operator`: `PASS`, `pycache_files = 0`.
  - 고정 누설 검사기(`w10_tools/leakscan.py`): 동결 산출물 6건 전체 `exit 0`, `n_findings = 0`.
- **남은 단계:** 동결 바이트(`17bec9b8…`)에 대한 독립 전체 재검증 **V-eval7**(H1–H8, 소박한 운영자 리허설, 3렌즈 적대적 감사 — 목표 Blocker 0 / Major 0) 및 사용자 확인(H-D1–H-D8a).

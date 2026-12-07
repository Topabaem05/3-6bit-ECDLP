# Campaign v4.3 동결 기록 (`w15_campaign_v4_3/freeze/`)

- 작성일: 2026-12-08 · 결정: `MILESTONE_H.md` **H-D8** (항목 1–5) · 작성: Antigravity(Gemini 4) 주 세션(Claude Opus 5.5 주간 한도 도달 이후 인수인계)
- 시뮬레이션 한정. IBM 제출 없음, 자격 증명·계정 호출 없음, 사람 검토 없음.

## 동결 산출물 및 SHA-256

| 항목 | 경로 | SHA-256 |
|:--|:--|:--|
| 동결 등록 | `w15_campaign_v4_3/campaign_v4_3.json` | `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` |
| 등록 해시 기록 | `w15_campaign_v4_3/campaign_v4_3.sha256` | 동결 등록 sha256 일치 확인 |
| 개정 이력 | `w15_campaign_v4_3/campaign_v4_3_revisions.json` | v4.1 → v4.2 → v4.3 연속 이력 |
| 분석자 허용 목록 | `w15_campaign_v4_3/analyst_allowlist_v4_3.json` | `d865c36b03d4f004667b4c0f0c72d305f110d71262ddb91c45851c6bab561004` |
| 정리 보충 문서 | `w15_campaign_v4_3/theory/THEOREM_v4_3.md` | `3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0` |
| 단일 사용자 패키지 | `w15_campaign_v4_3/USER_PACKAGE/` (36파일) | `tree_digest = 2a839499f49d9335f9d6924be61d46dceedd4bf0f09759e05030ec2fe51e40ff` |
| Job B 순서 약속값 | `~/r6_sealed_campaign_v4_3/referee_sealed/pub_order_seed_v4_3.json` (저장소 밖, 0600/0700) | `0d41fb23083466f8bcab46b723307066d3c56beb0596ab61e2566f4b893b6274` |

## 동결 검증 요약 (`freeze/out/f3_freeze.json`)

- 초안(`campaign_v4_3_DRAFT.json`, `0ac88bd3…`) 대비 모든 핀(75 + allowlist = 76) 및 파일 주장 재해시: stale 0건.
- 기존 동결 보존: `w14_campaign_v4_2/campaign_v4_2.json`(`6a727dda…`) 및 `w14_campaign_v4_2/theory/THEOREM_v4_2.md`(`68c9b361…`) 불변 확인.
- 예산: 사전 job(35 s) 포함 최악 상한 합 **458 s ≤ 480 s**, `budget_v42.rules` 초안과 동일.
- 독립 검증:
  - 빈 디렉터리 분석자 `verify_inputs`: 통과, 바이트코드 0건.
  - `referee_v42.Ctx42`: 동결 등록에서 정상 적재(`dup`, `rand`, `export_fidelity`, `rule_v42_extras` v3).
  - `USER_PACKAGE/tools/check_user_package.py --show` (`r6env.sh` + `r6py`): `PACKAGE OK`, 36/36 핀 일치, `pycache_files = 0`.
  - 고정 누설 검사기(`w10_tools/leakscan.py`): 동결 산출물 6건 전체 `exit 0`, `n_findings = 0`.
- 남은 단계: 동결 바이트(`668b8444…`)에 대한 독립 전체 재검증 **V-eval6**(H1–H8, 소박한 운영자 리허설, 수식·패키지·범위 최종 감사) 및 사용자 확인(H-D1–H-D8).

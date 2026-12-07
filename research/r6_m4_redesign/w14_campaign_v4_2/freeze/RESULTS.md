# PART freeze — 캠페인 v4.2 동결 (결정 H-D7)

- 날짜: 2026-12-08. 작성: Claude 에이전트(같은 모델의 별도 세션). 사람 검토와 이 파트에 대한 독립 검증은 없다.
- 범위: 시뮬레이션과 스텁만 썼다. IBM에 아무것도 제출하지 않았다. 자격 증명, IBM 계정 호출, git은 쓰지 않았다.
- 이 연구는 하드웨어 벤치마크이고 암호해독이 아니다. 모든 잡음·과금 수치는 가정 모형(SPEC §6·§8, R5 모형) 안의 값이다.
- 기계 판독본: `results.json`. 재현 명령: `COMMANDS.md`. 기록: `out/*.json`(ID·키·시드 없음), `logs/*.log`.

**판정: 캠페인 v4.2를 동결했다. 동결 등록으로 안내서 전체를 끝에서 끝까지 다시 돌렸다(정직 6/6 성공, 거짓 인증 보고 0, 실패 분기와 변조 82/82). 두 누설 검사의 공개·분석자 파일 발견은 0이다. 다만 안내서 §1.2 (a)의 필수 예행연습 명령을 그대로 돌리면 `"ok": false`(35개 분기 중 32개 통과)가 나온다(§7). 하드웨어 전에 등록 개정으로 고쳐야 한다.**

- 등록: `w14_campaign_v4_2/campaign_v4_2.json`, sha256 `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3`(`campaign_v4_2.sha256`). 개정 기록: v4.1 `ef50bd3b…4a56487` → v4.2, 이유 H-D7(`campaign_v4_2_revisions.json`).
- 입력: integrate 초안 판 2 `4c30b57e…a001`. 고정값 71개와 초안의 파일 해시 주장 146개를 모두 다시 계산했고, 모두 현재 파일과 같았다. 초안의 64자리 16진 값 116개는 모두 설명된다(파일 해시 113, 다시 계산한 비파일 다이제스트 2, 동결에서 바꾼 v4.1 순서 약속값 1).
- 동결이 초안에서 바꾼 곳은 38개 JSON 경로다. 목록은 등록의 `freeze.changes_from_draft`에 있다. 그 밖의 값(캡, 샷, 역할, 규칙, 문턱, 결정 경로와 체인 파일의 고정값, 문장)은 초안과 같다. 다른 곳이 바뀌면 동결 스크립트가 거부한다.
- 최종 분석자 허용 목록: `w14_campaign_v4_2/analyst_allowlist_v4_2.json`, sha256 `65e69fe3…583fc6`. 고정 구성원 6개와 그 sha256은 v4.1과 같다.
- 새 Job B 순서 시드: 저장소 밖 봉인 파일(`~/r6_sealed_campaign_v4_2/referee_sealed/pub_order_seed_v4_2.json`, 파일 600, 디렉터리 700). 등록에는 약속값 `42b3e8a3…b1d2f74d`만 있다. 사용자의 재블라인드가 시드와 약속값을 모두 바꾼다.
- 이론 보충: `THEOREM_v4_2.md`를 동결 때 다시 해시했다. `68c9b361…b9ccdb`로 초안의 고정값과 같다.

## 1. 동결 등록

| 항목 | 값 |
|:--|:--|
| 파일 | `w14_campaign_v4_2/campaign_v4_2.json` |
| sha256 | `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3` |
| 형식, 개정 | `r6-campaign-v4.2/1`, `v4.2`, amendment_revision 0 |
| 기준 | v4.1 `w13_campaign_v4_1/campaign_v4_1.json` `ef50bd3b…4a56487` |
| 초안 | `w14_campaign_v4_2/integrate/campaign_v4_2_DRAFT.json` 판 2 `4c30b57e…a001` (블록 `freeze.from_draft`) |
| 고정값 | 72개(초안 71 + 허용 목록 v4.2) |
| 예산 | 탐침 P1 21 s, P1b 10 s, P2 3 s, PRE 35 s, A 111 s, B 278 s. 최악 경로 cap 합 458 s, 예약 합 469 s + 안전 10 s ≤ 480 s. capB_min 274 s, 허용 오차 5 s, 창 28일. 사전 job은 480 s 안에서 센다 |
| 개정 기록 | `campaign_v4_2_revisions.json`: v4 rev 1 → v4.1(w13 기록 사본, 출처 sha256 표시), v4.1 → v4.2(이유 H-D7, 초안 파일과 sha256) |
| sha256 파일 | `campaign_v4_2.sha256` (데이터 전에 공개) |

동결이 바꾼 필드(초안 대비):

- 식별 필드: `format`, `revision`, `revision_note`, `title`("DRAFT" 삭제), `status`, `created`(2026-12-08), `producer`. `draft_revision`은 `freeze` 블록으로 옮겼다.
- 분석자: `analyst.allowlist_file` = `analyst_allowlist_v4_2.json`, `allowlist_sha256`, `allowlist_note`, 고정값 `w14_campaign_v4_2/analyst_allowlist_v4_2.json`. v4 rev 1과 v4.1 허용 목록은 기록으로만 고정값에 남는다(`pins_note`).
- Job B 순서: `commitment_sha256`(새 시드), `commitment_status`, `seed_location`, `reblinded_instance`.
- 설계 기록: `design_screens`에 16개 추가(integrate 기록 13개, `integrate/results.json`, 이 파트의 `f0_snapshot_before.json`과 `f1_seed_commitment.json`), `design_screens_note`.
- 이론: `theory.supplement.pinned_at`(다시 해시한 결과), `theory.supplement.review_state`(새 필드, §5).
- `verification_pending`을 `verification`으로 바꿨다. 끝에서 끝까지 기록(초안), 동결 검사 기록(이 파트), **남은 독립 검증**(H3, H4, H5, H8 재검증과 코드 대조, THEOREM_v4_2 수정판의 Fable 재검토, H-D1–H-D7의 사용자 확인)을 적었다.
- 새 블록 `freeze`: 초안 파일·sha256·판, 바뀐 경로 목록, 고정값 재계산 결과, 허용 목록, 시드 약속값과 위치, 이론 보충 sha256.

## 2. 고정값과 해시를 다시 계산함 (`out/f3_freeze.json`)

- 초안의 고정값 71개는 모두 현재 파일과 같았다.
- 초안 안의 파일 해시 주장 146개도 모두 현재 파일과 같았다. 대상은 고정값, 설계 기록 26개, 기준 등록, v4.1 조각, 규칙·분석자 모듈, KF-G·순서·사전 job 모듈, 사전 job 회로 4개, 고친 파일 목록, 강화 감사 파일, 체인 사본 트리 다이제스트(파일 31개), 이론 문서 셋, 규칙 NOTE, 조각 넷, 원래 규칙 조각, 중복 키·무작위화 모듈, 체인 모듈 둘, 탐침 회로 매니페스트, 안내서 두 문서, 재블라인드 규칙·도구·검사기다.
- 비파일 다이제스트 2개도 다시 계산했다. `rule.rule_canonical_sha256`는 고정된 사전 등록의 규칙을 고정된 규칙 모듈의 `canonical_sha256`로 다시 계산했다. `job_b_pub_order.registered_ids_sha256`는 등록의 Job B ID 목록에서 다시 계산했다.
- 체인 R 사본의 실행 파일 31개는 모두 고정되어 있고 고정값과 같다.
- 동결 뒤 다시 읽기: 등록 sha256 = `campaign_v4_2.sha256`, 고정값 72개 모두 현재 파일과 같음, 허용 목록 고정값 일치.
- 분석자 격리 확인: 허용 목록 구성원 6개와 동결 등록만 든 빈 임시 디렉터리에서 고정된 rev-1 `analyst.verify_inputs`가 통과했다(역할 17, job A·B, KF-G 모듈과 래퍼 고정값 일치, 바이트코드 없음).
- 심판 확인: 고정된 `referee_v42.Ctx42`가 동결 등록으로 고정 모듈(referee_v41, 분석자, 규칙 추가 모듈)을 불러왔다. 중복 키 차단, 무작위화 통계, 내보내기 충실도 필수가 모두 켜져 있다.
- 예산: 등록 블록이 초안과 같고, 고정된 `budget_v42.rules`가 초안과 같은 규칙을 냈다. 최악 경로 합을 따로 더해 등록 값과 맞췄다.
- 동결 스크립트를 마지막에 다시 돌렸다. 등록과 허용 목록 모두 "unchanged"였다(§9).

## 3. 최종 분석자 허용 목록 `analyst_allowlist_v4_2.json`

- 고정 구성원: `analyst.py`, `rule_s_v3.py`, `prereg_rule_s_v3.json`, `analyst_view.json`, `kfg_v41.py`, `analyst_v41.py`. 파일, 출처, sha256, 종류가 v4.1 허용 목록(`cdfc457e…`)과 같다. 동결 스크립트가 각 출처 파일과 등록 고정값을 대조했다.
- v4.1에서 바뀐 것: 제목, 규칙 문장, V-eval4 C3 디렉터리 규칙(정확히 이 파일들, 일반 파일만, 하위 디렉터리·심볼릭 링크·`__pycache__`·`.pyc`·`.pyo` 없음, 실행 전후 검사, 실행 뒤에는 `out/`에 두 파일만), 회차별 구성원(하드웨어: 재블라인드 인스턴스의 파생 등록, 예행연습: `campaign_v4_2.json`), 재블라인드 메모(`analyst_view.json` 구성원만 바뀜).
- 끝에서 끝까지 실행에서 재블라인드 도구가 이 허용 목록에서 인스턴스 허용 목록을 만들었다. `derive_check`의 `allowlist_only_view_member_changed`가 모든 인스턴스에서 통과했다. C3 분기(B26, I01)도 통과했다.

## 4. Job B 순서 시드 (`out/f1_seed_commitment.json`)

- 등록이 고정한 `w13_campaign_v4_1/protocol/pub_order_v41.py`(`new_seed` = OS CSPRNG)로 등록된(정규) Job B ID 목록에 대해 새 시드를 뽑았다.
- 봉인 파일: `~/r6_sealed_campaign_v4_2/referee_sealed/pub_order_seed_v4_2.json`. 저장소 밖이다. 파일 모드 600, `~/r6_sealed_campaign_v4_2`와 `referee_sealed` 디렉터리 모드 700이다. O_EXCL로 한 번만 쓴다. 다시 돌리면 확인만 한다.
- 공개: 약속값 `42b3e8a3fa2dd0a186d0a6cc17f1641361b030776cfb1c9a8594fee2b1d2f74d`. v4.1 약속값(`77e48611…`)과 다르다. 봉인 시드가 이 약속값을 연다(참/거짓만 기록). 시드와 유도 순서는 봉인 파일 밖 어디에도 쓰지 않았다.
- 하드웨어 실행은 이 시드를 쓰지 않는다. 사용자가 하드웨어 직전에 재블라인드하면 Job B ID가 바뀌고, 인스턴스가 PSI 봉인에 새 시드를 뽑고 파생 등록에 새 약속값을 넣는다(`reblind_derivation`). 이 파트의 시드는 정규 등록의 약속값을 정할 뿐이다.

## 5. 이론 보충 `THEOREM_v4_2.md`

- 동결 때 다시 해시했다: `68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb`. 초안의 고정값과 같다. 이 파트가 일하는 동안 바뀌지 않았다(§9).
- `theory.supplement.review_state`에 다음을 적었다. 고정한 수정판은 아직 Fable 5.2 Max 재검토를 받지 않았다(문서 §0.1). integrate RESULTS §7이 적은 곳(봉인 하나, INT-E 확인 없음, ValueError 경로, 재블라인드 v1 도구 해시)은 아직 고침 전 코드를 서술한다. 등록 블록과 고정 코드가 실제 상태다. 상한 9 × 10⁻⁷(키당), 9 × 10⁻⁶(캠페인), 2/10!에는 영향이 없다.
- 이 파트는 THEOREM_v4_2.md를 읽기만 했다. THEOREM_v4_1.md는 쓰지 않았고 그 예정 내용을 다른 파일에 다시 적지 않았다.

## 6. 동결 등록으로 안내서 끝에서 끝까지 (`out/f4_honest_*.json`, `out/f4_suite.json`)

- 방법: integrate 하네스(`i3_e2e.py`, `i3_suite.py`)를 바이트코드 쓰기를 끈 채 읽기 전용으로 불렀다. 등록 경로만 동결 등록으로 바꿨다(`f4_e2e.py`). 하네스는 동결 등록에서 고정된 `reblind_v4x.py`로 재블라인드 인스턴스를 만들고, `derive_check.py`(public, 그다음 psi + operator)를 돌리고, 안내서를 순서대로 실행한다. IBM은 스텁, 제출 전 단계는 Aer, Job A·B 반환은 제출 회로에서 알아본 정확 dmsim 법칙이다.
- 모든 인스턴스는 기준 sha256이 동결 등록(`6a727dda…`)이었고 derive_check public과 psi + operator가 모두 통과했다.

| 정직 설정 | 캠페인 | 성공 | 거짓 인증 보고 | 관문 | cap_B' | KF-G log E (A) | p | 중복 | 단계 |
|:--|--:|--:|--:|:--|--:|:--|:--|--:|--:|
| K-median | 2 | 2 | 0 | RUN_B ×2 | 278 s | −39.9, −50.0 | 1/10! ×2 | 0 | 83 모두 기대대로 |
| K-layered | 2 | 2 | 0 | RUN_B ×2 | 278 s | −50.7, −63.2 | 1/10! ×2 | 0 | 83 |
| K-median ×1.5 | 2 | 2 | 0 | RUN_B ×2 | 278 s | −66.1, −105.3 | 1/10! ×2 | 0 | 83 |

- 실패 분기와 변조: **82/82** 기대대로, 단계 971개가 모두 기대한 종료 코드였다(7개 조각, 조각마다 처음의 안내서 전체 실행도 성공). 분기 목록과 범위는 integrate와 같다(B01–B38 중 체인 분기, 등록된 30회 사용량 읽기를 쓰는 B10r·B15r·B25r, I01–I47). 범위 표에서 빠진 분기는 없다.
- 정직 실행 6 캠페인은 절차가 끝까지 도는지의 확인이다. 성공 확률 추정이 아니다. 성공 확률과 거짓 인증 수치는 PART rule과 V-eval4의 값이다.

## 7. 안내서 §1.2 (a) 필수 예행연습을 글자 그대로 (`out/f6_guide_rehearsal.json`) — **문제 발견**

- 사용자가 하드웨어 전에 해야 하는 명령을 동결 등록에 그대로 돌렸다. `reblind_v4x.py prepare`(통과), `derive_check.py` public과 psi + operator(통과), 그다음 체인의 `rehearsal_v42.py --phase all`이다. 부하 때문에 `--only`로 두 조각으로 나눴고, 두 조각 모두 정상 경로가 "success"였다.
- 결과: **35개 분기 중 32개 통과, `"ok": false`.** 실패한 분기는 B10(P1 사용량 미보고), B15(사전 job 사용량 미보고), B25(U_A 미보고)다.
- 원인: 고정된 `rehearsal_v42.py`의 세 분기는 예행연습 기본값인 사용량 읽기 3회를 가정한다. 예를 들어 B10은 세 번째 `usage`에서 종료 코드 1(DO_NOT_START)을 기대한다. 그런데 등록은 `operator_chain.settings.usage.max_reads = 30`이다. 그래서 체인 스크립트는 세 번째 읽기에서 "read 3/30, 다시 읽기"(종료 코드 4)를 낸다. 체인 스크립트는 등록대로 동작한다. 실패하는 것은 예행연습 도구의 기대값이다.
- 근거: 같은 세 경우를 30회 읽기로 다시 짠 integrate 분기 B10r, B15r, B25r은 동결 등록에서 모두 통과했다(`f4_suite.json`: P1은 30회 읽기 뒤 `P1_USAGE_NOT_REPORTED`로 DO_NOT_START, PRE는 30회 뒤 `P5_USAGE_NOT_REPORTED`, A는 cap + 5 s = 116 s로 세고 cap_B' 278 s).
- 이 문제는 동결이 만든 것이 아니다. `max_reads = 30`은 초안의 값이고 동결이 바꾸지 않았다(`freeze.changes_from_draft`에 없음). PART chain은 `max_reads = 3`으로 바꾼 예행연습 등록(`package/draft/make_rehearsal_registration.py` 83행)에서 35/35를 기록했고, "동결 등록으로 `rehearsal_v42.py` 다시 실행"을 동결 요구로 남겼다(`package/RESULTS.md` 100행, 117행). integrate는 이 세 분기를 B10r·B15r·B25r로 바꿔 돌렸고, 안내서 명령 그대로의 `--phase all` 결과는 기록하지 않았다. 이 파트가 그 요구를 처음 실행했다.
- 결과: 안내서는 "기대: `"ok": true`"라고 적는다. 사용자가 안내서대로 하면 필수 예행연습이 실패로 끝난다. 결정 경로(관문, 유효성, 판정)의 문제는 아니다. 그러나 하드웨어 진행 여부를 정하는 단계의 문제다.
- 고치는 길(이 파트는 하지 않았다. `integrate/`는 다른 파트의 디렉터리이고, 고정 파일을 바꾸면 등록 개정이 필요하다):
  1. `rehearsal_v42.py`의 B10, B15, B25가 `settings.usage.max_reads`까지 다시 읽게 고친다(integrate `i3_suite.py`의 B10r, B15r, B25r 방식). 체인 사본과 고정값을 바꾸고, **데이터 전에** v4.2 개정(amendment_revision 1)으로 다시 동결한다. 개정 뒤 이 파트의 f3–f6을 다시 돌린다.
  2. 또는 안내서 §1.2 (a)의 기대 결과를 "B10, B15, B25를 뺀 모든 분기 ok, 그 셋은 integrate 하네스의 B10r, B15r, B25r로 확인"으로 고친다. 이것도 고정된 안내서를 바꾸므로 같은 개정이 필요하다.
- 1을 권한다. 사용자가 하는 명령 하나가 그대로 "ok": true를 내야 하기 때문이다.

## 8. 누설 검사 (`out/f5_sigma_enum.json`, `out/f5_leakscan.json`)

**σ 열거 시험** (`integrate/tools/t_sigma_leak_enum.py`, sha256 `2050cd46…`; V-theory42 B-1 회귀 시험)

- 대상: f4와 f6이 동결 등록에서 만든 재블라인드 인스턴스 11개(정직 3, 스위트 7, 예행연습 1. 예행연습 인스턴스는 두 조각의 publish 디렉터리로 두 번 셌다: 12행).
- 각 인스턴스에서 10! × 2! = 7,257,600개 배정을 모두 열거했다. 공격자가 만들 수 있는 솔트 없는 다이제스트(운영자 매니페스트 v1·v2 문구, 합친 대응표, SIGMA·PSI 대응표, 각각 그대로와 정규형, 10개 형판)와 ID별 회로 해시를 계산했다. 이것을 다음 파일들의 64자리 16진 값(인스턴스마다 7,500개 남짓)과 비교했다.
  - 인스턴스 공개 파일 4개(파생 등록, 분석자 보기, 허용 목록, `COMMITMENTS.txt`)
  - 그 실행의 `publish/` 디렉터리 전체(정직 실행, 스위트와 예행연습의 정상 경로; `RUN_FILES.sha256`, 탐침·사전 job 보고, 관문, 약속값, 샷 해시, 제출 기록, 중복 차단, 결과, 다시 가져오기 기록)
  - `w14_campaign_v4_2/` 트리 전체(동결 등록, 허용 목록, 개정 기록, sha256 파일, 이 파트의 기록, 다른 파트의 공개 파일)
  - 분석자 허용 목록 구성원 6개의 사본
- 결과: **12행 모두 복원 가능한 배정 0개, ID별 회로 해시 일치 0개, 모든 배정 열거 완료.** 행마다 공개 파일 551–552개, 약 20–27 s.
- 양성 대조: 한 인스턴스의 운영자 쪽 값 둘(운영자 매니페스트 파일의 sha256, 회로 하나의 sha256)을 임시 공개 디렉터리에 심었다. 시험이 둘 다 잡았다(`operator_manifest_v2_dump` 형판에서 배정 1개 복원, ID별 회로 해시 일치 1개). 심은 파일은 바로 지웠다.

**고정 누설 검사** (`w10_tools/leakscan.py`, 등록 고정값 `19c98152…`; 봉인 입력: w8 대응표 + 인스턴스마다 PSI·SIGMA 대응표, 25개)

| 묶음 | 대상 | 파일 | 발견 |
|:--|:--|--:|--:|
| G1 공개·분석자 | `w14_campaign_v4_2/` 트리 전체, 등록이 고정하거나 설계 기록으로 적은 w14 밖 파일 57개(분석자 허용 목록 구성원, 결정 경로 코드, 보정 회로, 앞선 기록, 이론 문서 셋), 인스턴스 공개 디렉터리와 실행 `publish/` 디렉터리 | 845 | **0** |
| G2 정보용 | 고정된 운영자 쪽 매니페스트 `w8_hdirect/qasm/manifest.json` | 1 | 3 (`sealed_attribute`) |

- G2의 3건은 v4.1의 옛 ID와 회로별 속성(회로 sha256 등)이 짝지어 있다는 뜻이다. 이 매니페스트와 w8 봉인 대응표는 w8 때부터 자동 푸시된 저장소에 있었다. 그래서 등록은 옛 ID와 대응표를 노출된 것으로 보고, 하드웨어에는 재블라인드 인스턴스만 쓰게 한다(`reblind_derivation.mandatory_for_hardware`). 새로 생긴 누설이 아니고, 공개·분석자 역할 파일도 아니다. 정보로만 적는다.
- 모든 쓰기가 끝난 뒤 `freeze/` 디렉터리 전체(스크립트, `out/`, `logs/`, `results.json`, `RESULTS.md`, `COMMANDS.md`)와 최상위 동결 파일 넷을 같은 검사기(w8 대응표)로 다시 검사했다: 파일 50개, 발견 0(`f9_results.py`).

## 9. 보호 트리와 다시 실행 (`out/f0_compare.json`)

- 작업 전후 스냅숏(경로 해시 키 형태)을 비교했다.
  - w8–w13, `kf_gap/`, `verification/`의 앞선 회차: 바뀐 파일 0.
  - `verification/`에서 바뀐 171개(추가 168, 변경 3)는 모두 `verification/v_h7plus/`에 있다. 다른 세션이 이 파트가 도는 동안 쓰고 있던 현재 회차다. 이 파트는 그 디렉터리에 쓰지 않았다.
  - 다른 w14 파트(`api`, `caps`, `docs`, `integrate`, `package`, `rule`, `theory`, `theory_work`): 바뀐 파일 0. integrate 하네스와 체인을 읽기 전용(`-I -B`)으로 실행했고 바이트코드도 생기지 않았다.
  - `MILESTONE_H.md`, 초안(`4c30b57e…`), `THEOREM_v4_2.md`(`68c9b361…`): 바뀌지 않음.
- 동결 스크립트를 끝에 다시 돌렸다. 등록과 허용 목록 모두 "unchanged"였다(같은 sha256). 검사 기록은 상태 필드와 시간을 빼면 첫 실행과 같다(`out/f3_freeze_first_run.json`, `out/f3_freeze.json`).

## 10. 사용자가 하드웨어 전에 할 일

- 안내서의 `$REG`(§0, "동결 단계가 정함")는 `$R6/w14_campaign_v4_2/campaign_v4_2.json`이고, `<동결 sha256>`은 `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3`이다. 공개 장소에 올린 사본을 다시 내려받아 `shasum -a 256`으로 확인한다.
- §7의 예행연습 문제를 먼저 처리한다(등록 개정이 필요하다).
- 하드웨어 직전에 사용자 본인이 재블라인드한다(안내서 §2): `reblind_v4x.py prepare --registration $REG --registration-sha256 <동결 sha256> --out $INST`(저장소와 git 작업 트리 밖), `derive_check.py` public, 그다음 psi + operator. SIGMA 봉인은 최종 판정까지 열지 않는다. 인스턴스가 Job B 순서 시드와 약속값을 새로 만든다. 이 파트의 봉인 시드는 쓰지 않는다.
- 남은 독립 검증(§11)과 결정 H-D1–H-D7의 확인은 사용자 몫이다.

## 11. 남은 한계 (정직한 목록)

1. **같은 모델.** 초안, 동결, 검사, 이 문서를 모두 같은 모델(Claude)이 만들었다. 사람 검토가 없다. 등록의 `verification.independent_verification`이 적은 독립 검증(H3, H4, H5, H8 재검증과 코드 대조)은 아직 없다.
2. **이론 보충의 재검토.** 고정한 THEOREM_v4_2 수정판은 Fable 5.2 Max 재검토를 받지 않았다. 문서 일부는 고침 전 코드를 서술한다(§5).
3. **예행연습 명령.** §7. 안내서의 필수 예행연습이 동결 등록에서 "ok": false다.
4. **스텁.** 스텁 런타임은 0.51 API를 흉내 낼 뿐이다. 실제 서비스의 다시 가져오기, `job_tags`, 사용량 필드는 확인하지 않았다([미확인-IBM]).
5. **σ를 아는 사람.** 운영자와 감사는 회로를 가지므로 σ를 계산할 수 있다. 봉인 분리는 코드 경로만 막는다(THEOREM_v4_2 §B4 요구 10). 한 사람 방식의 내보내기 충실도는 같은 IBM 계정으로 다시 가져오므로 계정 소유자를 신뢰 경로에서 빼지 못한다.
6. **실행 수.** 끝에서 끝까지 정직 실행은 설정마다 2 캠페인이다. 절차 확인이고 성공 확률 추정이 아니다.
7. **문장 수준의 낡은 표현.** 고정된 안내서 머리말과 체크리스트는 "v4.2 등록은 아직 동결되지 않았다", "숫자는 초안의 값"이라고 적는다. 숫자는 동결 등록과 같으므로(동결이 숫자를 바꾸지 않음) 동작에는 영향이 없다. 허용 목록 v4.1에서 물려받은 `outputs` 문장의 "sealed map"은 v4.2에서 SIGMA 봉인을 뜻한다. 다음 개정 때 함께 고칠 수 있다.
8. **부하.** 다른 세션의 계산과 함께 돌아 일부 조각이 15분을 넘었다(최장 33분). 계산을 더 나누지는 않았다. 결과에는 영향이 없다.

## 12. 안전 분류기와 금지 사항

- 이 파트에서 안전 분류기가 거부한 도구 호출은 없다.
- THEOREM_v4_1.md를 쓰지 않았다. 그 예정 내용을 다른 파일에 다시 적지 않았다. THEOREM_v4_2.md는 읽기만 했다.
- 이 파트가 쓴 곳: `w14_campaign_v4_2/`의 최상위 동결 파일 넷(`campaign_v4_2.json`, `campaign_v4_2.sha256`, `campaign_v4_2_revisions.json`, `analyst_allowlist_v4_2.json`), `w14_campaign_v4_2/freeze/`, 저장소 밖 봉인 디렉터리 `~/r6_sealed_campaign_v4_2/`, 저장소 밖 임시 영역(끝에 지움).
- w8–w13, `kf_gap/`, `verification/`, 다른 w14 파트(`api`, `caps`, `docs`, `integrate`, `package`, `rule`, `theory`, `theory_work`)는 쓰지 않았다(§9). integrate의 하네스와 체인은 바이트코드 쓰기를 끄고 읽기 전용으로 실행했다.
- 봉인 대응표는 고정된 referee 코드(재블라인드 도구, 누설 검사, σ 열거 도구 안의 `load_sealed`)로만 읽었다. 파일 ID → 키 대응을 봉인 디렉터리 밖에 쓰지 않았다. 출력에는 ID와 키를 잇는 정보가 없다.
- llm-wiki와 Hindsight는 쓸 수 없었다(과제 조건).

# PART integrate — 캠페인 v4.2 초안 등록과 운영 절차 끝에서 끝까지 (결정 H-D7)

- 날짜: 2026-12-07. 작성: Claude 에이전트(같은 모델의 별도 세션). 사람 검토와 이 파트에 대한 독립 검증은 없다.
- 범위: 시뮬레이션과 스텁만 썼다. IBM에 아무것도 제출하지 않았다. 자격 증명, IBM 계정 호출, git은 쓰지 않았다.
- 이 연구는 하드웨어 벤치마크이고 암호해독이 아니다. 모든 잡음·과금 수치는 가정 모형(SPEC §6·§8, R5 모형) 안의 값이다.
- 이 파트는 두 회차로 했다. 1회차는 초안 조립과 고침 F1–F5다. 2회차는 V-theory42 1회차 검증에서 나온 오케스트레이터 항목 1–6과 고침 F6–F14다. 이 문서는 2회차가 끝난 상태를 적는다.
- 결과 요약 기계 판독본: `results.json`. 재현 명령: `COMMANDS.md`. 고침 기록: `out/i2_fixes.json`과 `out/i2_diffs/`.

〔STATUS〕

## 1. 초안 등록 `campaign_v4_2_DRAFT.json` (판 2, 동결 아님)

〔DRAFT〕

- 입력: v4.1 등록(`ef50bd3b…4a56487`), PART caps 조각, PART rule 조각의 integrate 개정본(`rule/campaign_v4_2_rule_fragment.json`), PART chain 조각, integrate 체인 R 사본(`chain/`), API 사실(`../api/API_FACTS.md`), 정리 문서 `../theory/THEOREM_v4_2.md`.
- 고정(pins): v4.1 고정값, 규칙 모듈과 NOTE(integrate 사본), 체인 R의 모든 파일(참조 스크립트, 예행연습 도구, `protocol42`의 예산 모듈과 심판 래퍼, 프로브 회로와 매니페스트, 재블라인드 도구·검사기·규칙, 안내서 두 문서). `operator_chain.run_files_pinned = true`: 사전 점검이 실행 파일마다 등록 고정값과 같은지 확인하고, 다르면 아무것도 쓰지 않고 거부한다(F1).
- 상수: 예산 블록(caps, 허용 오차, 창 길이 `allowance_window_days`), 시간 창, 샘플러, 배치 필터, 프로브 문턱과 패턴은 모두 등록에서 읽는다(F3, F6; §6).
- 재블라인드 파생 규칙 `reblind_derivation`: 규칙·도구·검사기의 sha256, 파생 등록에서 달라도 되는 곳(ID, ID에서 나온 해시, Job B 순서 약속값, `reblinding` 블록 하나), 정확한 `reblinding` 키 목록, 공개 다이제스트 정책, 검사 방법, 봉인 둘(§2.1, §2.2).
- 중복 키 차단 `duplicate_key_block`과 무작위화 통계량 `randomisation_statistic`은 사전 등록 블록이다. 결과표 `outcome_table`에는 "부분(DUPLICATE_KEY)"가 있다(§2.3, §2.4).
- 새 블록 `operator_chain.seals`(PSI·SIGMA 봉인)와 `operator_chain.export_fidelity`(내보내기 충실도, 필수)(§2.2, §2.5).
- 이론 블록: `theory.supplement` = `w14_campaign_v4_2/theory/THEOREM_v4_2.md`와 그 sha256 `68c9b361…ccdb`. 상태는 "written in the main session with the user's authorisation; verified by v_theory42 round 1 (4 lenses) and a Fable 5.2 Max formula check (SOUND WITH ISSUES); no human review"다. H-D6 항목 (5)는 더 이상 대기 상태가 아니다(`theory.item_5.pending = false`). `theory.assumption`은 THEOREM_v4_2 (A0.19)–(A0.23) 형태로 바꿨고, v4.1 문구는 `assumption_v4_1_text`에 남겼다(§2.6).
- 과제 문장 사이의 차이: 과제 앞부분은 H-D6 항목 (5)의 상태를 "pending user decision (safety classifier refused the write twice)"로 적으라고 했다. 뒤의 오케스트레이터 요구 (6)은 "더 이상 대기가 아니다"라고 했다. 더 구체적이고 나중인 요구 (6)을 따랐다. THEOREM_v4_1.md는 쓰지 않았고 그 예정 내용을 다시 적지 않았다.
- 동결은 다음 단계의 일이다. 동결 단계는 모든 입력을 다시 해시하고 독립 검증(H3, H4, H5, H8)을 다시 해야 한다. THEOREM_v4_2.md가 바뀌면 초안을 다시 만들어야 한다.

## 2. 오케스트레이터 요구 1–6의 처리

〔ITEMS〕

## 3. 고침 목록

| 고침 | 파일 | 무엇이 어긋났나 | 어떻게 찾았나 | 시험 |
|:--|:--|:--|:--|:--|
| F1 | `s0_preflight.py` | 실행 파일을 등록 고정값과 대조하지 않음 | 고정 집합 검토 | 스위트 I40 |
| F2 | 사전 점검, `hwlib`, `derive_check`, `reblind_v4x` | 등록되지 않은 파생 규칙·도구도 받아들임 | 재블라인드 도구와 등록 통합 | I38, I39, B38 |
| F3 | `s3_probe.py` | 프로브 판정 상수가 스크립트에 고정됨 | 상수 정적 검사 | I18–I20, i4 섭동 |
| F4 | 초안 조립 | caps 조각의 `paths`(시도 경로 표)가 w10 예산 도구의 job 그래프와 충돌해 관문이 멈춤 | 첫 끝에서 끝까지 실행 | 모든 관문 |
| F5 | 안내서, 체크리스트 | 경로와 예행연습 등록이 초안과 다름 | 문서 대조 | i5 |
| F6 | `hwlib`, 사전 점검, 초안 | 허용량 창 28일이 스크립트 상수 | 상수 정적 검사 | i4 섭동, B34 |
| F7 | `s3c_calib.py` | 안내서 §5.3의 `reconcile --job PRE`를 스크립트가 거부(인자 오류) | 1회차 스위트 I26 실패 | I26 |
| F8 | `reblind_v4x`, 규칙 파일, `derive_check`, `hwlib`, 사전 점검 | **Blocker**: 솔트 없는 운영자 매니페스트 해시가 공개되어 σ 복원 가능. 체인의 `RUN_FILES.sha256`도 같은 해시를 공개 | 요구 1, 그리고 고치는 중에 `RUN_FILES` 경로를 찾음 | i8 L1–L4, 실행 인스턴스 열거 |
| F9 | 도구, 규칙, 검사기, `hwlib`, 사전 점검, 감사, 심판 스크립트, 묶음, `referee_v42`, 예행연습 | 봉인 하나에 σ와 KAT 키가 함께 있고 감사·관문이 데이터 전에 전부 읽음 | 요구 2 | I41, I42, I46, I47 |
| F10 | 규칙 모듈 판 2, `referee_v42` | p 계산 실패가 판정 전체를 멈춤 | 요구 3 | r1 v2, i8 U1, I47 |
| F11 | 규칙 모듈, `referee_v42`, 예행연습 B30 | "부분(DUPLICATE_KEY)" 표지 없음 | 요구 4 | B30, r1 v2 |
| F12 | NOTE, 규칙 조각, 자체 시험, `r3_jdup.py` | NOTE의 거짓 문장, 사영 안 된 귀무, J ∩ DUP 미집계 | 요구 4 | r3, r1 v2 |
| F13 | `s4g_referee.py`, `referee_v42`, 예행연습, 안내서, 체크리스트 | 샷 파일과 IBM job 결과를 대조하지 않음(INT-E) | 요구 5 | I43, I44, I45 |
| F14 | 초안 조립, 안내서 | 이론 블록이 THEOREM_v4_2를 고정하지 않음 | 요구 6 | `out/i1_build.json` |

- 사본의 모든 변경은 고침 번호와 함께 `out/i2_fixes.json`에 있다. 설명 없는 변경은 0건이다. 원본(`w14_campaign_v4_2/package/`, `w14_campaign_v4_2/rule/`)은 쓰지 않았다.

## 4. 운영 절차 끝에서 끝까지 (스텁 IBM, Aer, 정확 법칙)

〔E2E〕

## 5. 누설과 σ 열거

〔LEAK〕

## 6. 상수, 안내서 숫자, 보호 트리

〔CHECKS〕

## 7. 정리 문서에 반영할 것 (오케스트레이터가 관리; 이 파트는 고치지 않았다)

`THEOREM_v4_2.md`(sha256 `68c9b361…ccdb`)의 다음 서술은 이 파트의 고침 전 코드 상태를 적고 있다. 초안 판 2와 integrate 사본에서는 바뀌었다.

| 위치 | 지금 문서 | 초안 판 2의 상태 |
|:--|:--|:--|
| §0.1 마지막 항목 "같은 등록 개정은 다음도 고쳐야 한다 (1)–(3)" | 할 일로 적음 | (1) `theory.assumption` 바꿈, (2) 조각·NOTE 귀무를 사영된 𝒵_dec 위 (H_σ)로 바꿈, (3) 결과표와 모듈에 "부분(DUPLICATE_KEY)" 넣음 |
| §0.3 "이름 대응"의 대체 목록 | 고정된 NOTE·조각이 틀림 | integrate 사본의 NOTE·조각이 고쳐졌고, 초안은 그 사본을 고정한다(원본 `rule/`은 그대로) |
| §B0 "현재 코드에서 ψ는 봉인 사상 파일을 읽는다", §B4 요구 8, 10, 12 "현재 두 도구는 … 한 봉인 사상" | 봉인 하나 | 봉인 둘(PSI, SIGMA). 관문·유효성·감사는 PSI만, SIGMA는 최종 판정만 연다(F9). 감사는 표적 키를 봉인에서 읽지 않는다 |
| §B0.1 표 "decode 무결성 C1 … (INT-E)는 확인하지 않는다", §A6 항목 15, §B3 보고 틀 | INT-E 확인 코드 없음 | 심판의 다시 가져오기(F13)가 INT-E를 확인한다. 한 사람 방식에서는 같은 계정이다 |
| §B1 끝 "PART rule의 r2 집계는 J ∩ DUP를 따로 세지 않는다 … 뒤의 실행은 따로 세야 한다" | 빈도 모름 | 15건(슬롯 0–4 복사 ε = 0.20, J 70건 중), 모두 (B2.23) 만족(`out/r3_jdup.json`) |
| §B3 항목 3 "현재 초안 코드는 ValueError로 멈춘다" | 판정 전체가 멈춤 | 모듈 판 2는 상태·분류를 먼저 계산하고 p를 "NOT COMPUTED"로 적는다(F10) |
| §B4 "reblind_v4x.py 초안" 항목들, 보조정리 B4.1 뒤 항목, 요구 6 "현재 초안은 이 요구를 어긴다", §B5 "확인하지 않은 것" 1 | 도구가 요구 6, 7을 어김 | 도구 판 2(sha256 `e3b11324…37e68`)는 솔트 없는 σ 함수를 공개하지 않는다. 10! × 2!개 배정 전수 열거에서 0건(§5) |
| §B4 "두 도구" 첫 항목의 sha256 `5a939ec4…0235cb`, `380ca6be…3cb791` | PART chain 원본 | 초안은 integrate 사본(도구 `e3b11324…37e68`, 규칙 `38ca4205…bb34e`, 검사기 `5d0950dc…2fae`)을 고정 |

- 이 목록은 문서를 고치라는 제안일 뿐이다. 수식과 상한(키당 9.0 × 10⁻⁷, 캠페인 9.0 × 10⁻⁶, 2/10!)은 바뀌지 않는다.

## 8. 남은 한계 (정직한 목록)

〔LIMITS〕

## 9. 안전 분류기와 금지 사항

- 이 회차에서 안전 분류기가 거부한 도구 호출은 없다.
- THEOREM_v4_1.md를 쓰지 않았다. 그 예정 내용을 다른 파일에 다시 적지 않았다. THEOREM_v4_2.md는 읽기만 했다(오케스트레이터가 관리).
- w8–w13, 앞선 회차의 `verification/`, `kf_gap/`, 다른 w14 파트(`package/`, `rule/`, `caps/`, `docs/`, `api/`, `theory/`, `theory_work/`)는 쓰지 않았다(§6의 보호 트리 비교).
- 봉인 대응표는 referee 코드(`w10_tools/referee/referee.py` `load_sealed`)와 누설 검사 코드로만 읽었다. 파일 ID → 키 대응을 봉인 디렉터리 밖에 쓰지 않았다. 출력에는 ID와 키를 잇는 정보가 없다.
- llm-wiki와 Hindsight는 쓸 수 없었다(과제 조건).

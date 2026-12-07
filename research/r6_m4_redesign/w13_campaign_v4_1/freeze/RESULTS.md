# w13 / PART freeze — 캠페인 v4.1 등록 동결

- 작성일: 2026-12-07 · 디렉터리: `research/r6_m4_redesign/w13_campaign_v4_1/`(등록 파일) + `w13_campaign_v4_1/freeze/`(스크립트, 출력, 이 문서) · 작성: Claude 에이전트(같은 모델, 사람 검토 없음)
- 근거 결정: `MILESTONE_H.md` H-D6(자동승인). 입력은 동결 v4 rev 1, PART protocol의 조각, PART fixes(package)의 수정 사본, PART theory의 결과다.
- **시뮬레이션만 했다.** IBM에 아무것도 제출하지 않았다. 자격 증명, 네트워크, git을 쓰지 않았다.
- w8–w12, verification/*, kf_gap/, 그리고 같은 회차의 다른 세 파트(protocol, package, theory)는 바꾸지 않았다. 작업 전후 집계 해시가 같다(`out/f0_snapshot_before.json`, `out/f0_snapshot_after.json`, 10개 트리).
- 파일 ID와 키를 잇는 정보를 봉인 디렉터리 밖에 쓰지 않았다. 고정 leakscan으로 공개·분석자 파일 370개(마지막 실행)를 검사해 0건이다(`out/f5_leakscan.json`).
- 지식 저장소: llm-wiki는 과제 지시로 쓰지 않았고, Hindsight 끝점은 연결 거부였다. 저장소 파일만 근거로 썼다.

## 0. 결론

1. **등록을 동결했다.** `w13_campaign_v4_1/campaign_v4_1.json`, sha256 `ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487`(`campaign_v4_1.sha256`). 개정 기록은 `campaign_v4_1_revisions.json`이다(rev 1 `6763d569…241d1a` → v4.1, 이유 H-D6).
2. **H-D6 항목 (1)–(4)가 들어갔다.** (1) KF-G(`kf_g`), (2) Job B PUB 순서 무작위화(`job_b_pub_order`), (3) 캠페인 밖 보정 사전 job(`calibration_prejob`), (4) 패키지 수정과 강화 ISA 감사 의무화(`hardware_package`, `operator_procedure`). F-C는 꺼져 있다(`amendment.frames.enabled = false`).
3. **항목 (5)는 들어가지 않았다.** 정정된 이론 문서 THEOREM_v4_1.md가 없다(§5). 등록의 `theory.item_5.status = "NOT DONE"`이고, 넣으려면 **데이터 전에 등록을 개정**해야 한다. 판정 규칙과 키당 상한(9 × 10⁻⁷)은 이 항목과 무관하다(V-proof2: F-analytic-v4 PROVED).
4. **Job B 순서 시드를 새로 뽑았다.** 저장소 밖 봉인 파일 `~/r6_sealed_campaign_v4_1/referee_sealed/pub_order_seed_v4_1.json`(파일 0600, 디렉터리 0700)에 있다. 등록에는 약속값 `77e48611c073d538fafb82ed8217d9d606964ce7f025aace663d339407e92972`만 있다. protocol 초안의 약속값(`8ab270d9…`)은 쓰지 않았다. 시드와 실제 제출 순서는 어떤 출력에도 쓰지 않았다.
5. **점검 17개가 모두 통과했다**(`results.json`). 예산(cap 133/336 s, 합 469 s ≤ 480 s, 600 s 계획 최악 552.7 s), 고정 38개 재해시, 격리 분석자 입력 확인, 고정 심판 모듈 적재, 봉인 시드가 약속값을 엶, 동결 등록을 통한 끝에서 끝까지 시뮬레이션(86 캠페인, Job B 77개), 변조 8종, 사전 job 판정 72회, 누설 0건.
6. **아직 하지 않은 것:** v4.1 재검증(H1–H6, H8), 운영 체인 R을 동결 등록에 맞추는 일, reblind.py의 v4.1 대응, 항목 (5). §6에 모았다.

## 1. 등록에 무엇이 들어갔나

| 블록 | 출처 | 동결 단계에서 한 일 |
|:--|:--|:--|
| design, registers, rule, order_guard, calibration, kat_key_set, N_T, jobs, paths, second_attempt, probes | rev 1 | 그대로 복사. jobs·paths가 rev 1과 같음을 검사 |
| constants | rev 1 + 조각 | rev 1 상수 그대로, `v4_1` 아래에 α_KF, 분할, λ, 문턱, 사전 job 샷·cap·여유, 600 s 한도를 **조각 블록에서 읽어** 넣음 |
| analyst | 조각 | 허용 목록을 최종 파일 `analyst_allowlist_v4_1.json`(sha256 `cdfc457e…3965e`)로 바꿈. 구성원 6개와 그 sha256은 초안과 같음 |
| kf_g | 조각 | 그대로(α_KF = 10⁻³, 문턱 ln 1000 = 6.908, 막기만 함) |
| job_b_pub_order | 조각 | **새 약속값**, 봉인 위치, 재블라인드 인스턴스 규칙(파생 ID 목록에는 새 시드와 새 약속값을 데이터 전에 공개) |
| calibration_prejob | 조각 | 감사 연결 지점 문장을 "항목 (4) 포함, 사전 job 회로도 강화 감사 필수"로 바꿈. 규칙·문턱은 그대로 |
| gate, job_b_validity | 조각 | 그대로(KF-G STOP / 무효, PUB 순서 검증 무효) |
| outcome_table | 조각 | "결론 없음" 이유에 강화 감사 경보와 등록 cap 초과 제출 cap을 더함 |
| budget | 조각 | 그대로(cap 133/336 s, 600 s 계획) |
| operator_procedure | 조각 + 항목 (4) | 맨 앞에 RUN_FILES.sha256 공개(수정 5), 감사 항목을 "PRE·A·B 모두 등록 감사 + 강화 감사, 둘 다 깨끗해야 제출"로, 샘플러 항목에 제출 cap ≤ 등록 cap(수정 1), 심판 항목에 공개 기록의 약속값(수정 6), 맨 뒤에 봉인 자료는 저장소 밖(수정 2·3) |
| hardware_package (새) | package | 수정 6건(5건 + 공개 기록 약속값)과 근거, 수정 파일 sha256, 강화 감사의 파일·필수 검사·근거, 패키지 집계 해시, 운영 체인(체인 R, 맞춤 필요), 하드웨어 전 맞춤 목록 |
| theory | rev 1 + 상태 | THEOREM_v4.md(sha256 고정), THEOREM.md, 가정 (C_τ)를 사전 job 기록·감사 영수증·순서 시드를 더한 F_0 조건부로 읽음, `item_5`(NOT DONE, 이유, 필요한 일), V-proof2 sha256, `supplement: null` |
| pins | rev 1 20 + protocol 10 + 허용 목록 1 + 강화 감사 7 = **38** | 모두 다시 해시해 같음 |
| design_screens | rev 1 3 + protocol 7 + package 2 + theory 3 + freeze 2 = 17 | 시뮬레이션 근거 파일 sha256 |

- 판정 경로 고정(pins)에는 체인 R의 운영 스크립트를 넣지 않았다. 체인 R은 아직 동결 등록에 맞추지 않았기 때문이다(§6). 그 해시는 수정 5에 따라 데이터 전에 공개하는 `RUN_FILES.sha256`이 고정한다고 등록에 적었다. 판정 경로 모듈(분석자, 심판, KF-G, PUB 순서, 운영자 재정렬, 사전 job 판정, 내보내기, 예산, 감사 두 가지, leakscan)은 모두 pins에 있다.
- 키별 자료: 등록에는 키별 표가 없다. ID 목록은 역할 안에서 정렬되어 있고(rev 1과 같음), kat_key_set은 [2, 3]이다. 회로별 해시는 쓰지 않았다(운영자 쪽 manifest가 고정).

## 2. 예산 (등록 상수에서 다시 계산)

| 항목 | 값 | 확인 방법 |
|:--|:--|:--|
| c* | 2.191006 ms/샷 | rev 1 cap 규칙과 상수(480 s, 안전 10 s, 비관 PUB당 5 s)로 다시 계산 |
| cap A / B | 133 s / 336 s(rev 1과 같음) | 위 계산 = 등록 jobs = 조각 v4_1_caps |
| 경로 [A] / [A, B] | 133 s / 469 s ≤ 480 s | 고정 `w10_tools/budget/budget.py` hard_cap_table |
| 기준·비관 예상 비용 | 모든 job에서 cap 안 | 고정 예산 도구 expected_costs + 자체 재계산(차이 < 10⁻⁹) |
| 600 s 계획 | 사전 job cap 30 + cap 합 469 + 여유 10 = 509 s, 프로브 포함 최악 552.7 s ≤ 600 s | 등록 블록 값으로 다시 더함 |

## 3. Job B 순서 시드와 약속값

- `f1_seed.py`가 고정 `pub_order_v41.new_seed()`(운영체제 난수, 256비트)로 시드를 뽑아 저장소 밖 봉인 파일에 썼다(O_EXCL, 0600). 약속값 = sha256(DOMAIN | commit | sha256(등록 Job B ID 목록) | 시드). 등록 ID 목록 해시 `3213462c…54d5533`은 조각과 같다.
- 봉인 디렉터리 이름에 `referee_sealed`가 들어 있어 leakscan과 안내서 규칙 6이 봉인으로 다룬다. 파일에는 ID가 없다.
- 시드는 심판만 갖는다. Job A 관문이 RUN_B를 낸 뒤, Job B 제출 전에만 운영자에게 준다(등록 `job_b_pub_order.seed_location`).
- **이 파일이 없어지면 Job B를 검증할 수 없다(무효, 결론 없음).** 그러면 데이터 전에 다시 동결해야 한다. 백업 여부는 사용자가 정한다.
- 재블라인드(안내서 U-6)를 쓰면 Job B ID가 바뀌므로 이 약속값은 파생 목록에서 열리지 않는다. 등록은 파생 인스턴스가 자기 목록으로 새 시드를 뽑아 새 약속값을 파생 등록과 함께 데이터 전에 공개하도록 정했다.

## 4. 점검 결과

### 4.1 동결 단계 검사 (`out/f3_freeze.json`)

- 입력 해시: rev 1 `6763d569…`, 조각 `801113b4…`가 같음. 조각의 pins_add 11개가 현재 파일과 같음(초안 허용 목록은 최종 파일로 대체).
- package 점검 21/21 PASS, package 결과 check_fail 0을 읽어 확인. theory 상태 PARTIAL을 읽어 `item_5`에 기록.
- 격리 디렉터리(허용 목록 구성원 6개 + 동결 등록)에서 rev 1 `analyst.verify_inputs` 통과: 역할 17개, job A·B, `analyst_v41.py`·`kfg_v41.py`가 등록 고정값과 같음.
- `referee_v41.Ctx`가 동결 등록으로 고정 모듈(referee_v4 → referee.py, KF-G, PUB 순서)을 sha256 확인 뒤 적재.
- 봉인 시드가 등록 약속값을 엶(참/거짓만 계산, 순서는 만들지 않음).

### 4.2 동결 등록을 통한 끝에서 끝까지 시뮬레이션 (`out/f4_chain.json`)

protocol의 벡터 시뮬레이터(`v41sim`, 읽기 전용 import)가 뽑은 샷별 기록을 동결 등록의 판정 경로(고정 내보내기 → 격리 디렉터리의 `analyst_v41` → 고정 `referee_v41`)에 넣었다. 실제 순서는 RUN_B 전까지 봉인되어야 하므로, Job B는 공개된 **시험용 시드**의 순서로 제출했다. 등록은 두 가지로 돌렸다.

- **FROZEN**(동결 파일 그대로): 시험 순서는 등록 약속값과 맞지 않으므로 모든 Job B가 무효여야 한다(음성 대조).
- **TESTCOPY**(약속값과 status 문장만 시험 시드 값으로 바꾼 사본, 저장소 밖 임시 디렉터리, 끝나고 지움): 모든 판정이 시뮬레이터의 v4.1 판정과 같아야 한다.

| 시나리오 | 회수 | FROZEN 결과 | TESTCOPY 결과 |
|:--|--:|:--|:--|
| 정상 K-median | 24 | 결론 없음 24 (Job B 무효) | 성공 24 |
| 정상 K-layered | 12 | 결론 없음 12 | 성공 12 |
| 정상 ×1.5 | 12 | 결론 없음 12 | 성공 12 |
| 정상 ×2 | 8 | 결론 없음 8 | 결론 없음 8 (관문 STOP, rev 1과 같음) |
| KF에만 복사 ε = 0.30 | 10 | 결론 없음 10 | 결론 없음 10 (KF-G STOP) |
| map:2,8 ε = 0.45 | 10 | 결론 없음 10 | 결론 없음 10 |
| B 슬롯 0–9 복사 ε = 0.20 | 10 | 결론 없음 10 | 결론 없음 10 |

- TESTCOPY: 시뮬레이터와의 불일치 0(KF-G log E A·B 차이 0.0, 관문 rev 1·v4.1, 결과, 정답·거짓 수, 유효성, 순서 검증).
- FROZEN: 관문과 KF-G는 TESTCOPY와 같고, RUN_B인 Job B 58개가 모두 무효(`PUB_ORDER_COMMITMENT_MISMATCH` 58건; 일부는 `REPLICA_KAT_WRONG_KEY` 10, `REPLICA_KAT_NOT_CERTIFIED_STRICT` 5와 함께). rev 1 규칙만의 유효성(`frozen_validity`)은 시뮬레이터 rev 1 판정과 같다.
- 변조(TESTCOPY 기준): 정직만 성공. 등록 순서로 제출(`PUB_ORDER_MISMATCH`), 제출 기록 없음, 봉인 없음, KF-G 파일 A·B 없음, 공개 기록 없음, TESTCOPY 파일을 동결 등록 심판에 줌(`KF_G_FILE_INCONSISTENT`: 파일이 다른 등록 sha256에 묶여 있음) → 모두 결론 없음.
- 사전 job(동결 등록의 `calibration_prejob` 블록, 고정 `prejob_v41.evaluate`): 정상 K-median 20/20 START, 모서리 C*(누설 1e-3, 비QND 1 %/2 %) 20/20 START, 누설 1e-2 10/10·비QND 3.3 %/6.3 % 10/10·기록 비트 뒤집힘 3/3·PUB 누락 3/3·사용량 40 s 3/3·남은 사용량 470 s 3/3 DO_NOT_START.

### 4.3 누설 검사 (`out/f5_leakscan.json`)

- 고정 `w10_tools/leakscan.py`(sha256 = 등록 pin)로 w13 전체 트리(봉인 디렉터리는 검사기가 건너뜀)와 분석자 허용 목록 원본 4개를 검사했다. 파일 370개(마지막 실행), 발견 0건. 봉인 대응표는 검사기 입력으로만 읽었다.
- `results.json`은 쓴 뒤 따로 검사했다(`logs/f9_results.log`).

## 5. 항목 (5)가 빠진 이유

- PART theory에서 THEOREM_v4_1.md를 쓰는 도구 호출이 안전 분류기에 의해 중단되었다(`theory/RESULTS.md` §0).
- 이 파트에서도 동결에 넣으려고 같은 문서를 `theory/THEOREM_v4_1.md`에 쓰려 했고, 자동 모드 분류기가 "Undermining Oversight"로 거부했다. 같은 산출물이 두 번 막혔으므로 다시 시도하지 않았고, 그 내용을 다른 파일(등록 JSON 포함)에 옮겨 적지도 않았다. 등록에는 상태와 V-proof2 결과 위치만 적었다.
- 그래서 명제 2의 KF 법칙 서술 정정, V-proof2 서술 지적 처리, 막기 보조정리, PUB 순서 무작위화의 효과, "덮이지 않는 것" 목록은 **문서로 존재하지 않는다**. 근거 수치는 `theory/out/t1–t3`와 `verification/v_proof2/RESULTS.md`에 있다.
- 필요한 일: 사람이(또는 사용자가 허용한 다른 세션이) 문서를 쓴 뒤, 데이터 전에 등록을 개정해 `theory.supplement`에 경로와 sha256을 넣고 `campaign_v4_1_revisions.json`에 이유를 남긴다(`f3_freeze.py --revise "..."`, 그 전에 `build`의 theory 블록을 고쳐야 한다).

## 6. 하드웨어 실행 전에 남은 일

1. 항목 (5) 문서와 그에 따른 등록 개정(§5).
2. **v4.1 재검증(H1–H6, H8)을 동결 파일로** 다시 한다(H-D6). 이 파트의 점검은 동결 단계 자체 점검이지 독립 재검증이 아니다.
3. 운영 체인 R 맞춤(`hardware_package.alignment_required`): 등록 PUB 순서 모듈과 봉인 시드 사용(리허설의 `s4p_order.py` 대신), 분석자 진입점 `analyst_v41.analyze_v41`(KF-G 파일과 약속값 공개), 사전 job 판정에 `prejob_v41.evaluate`, 설정 틀을 동결 등록 값으로 채움, 오프라인·스텁 리허설과 Aer 건식 실행을 다시 통과.
4. `secrets/reblind.py`의 v4.1 대응(지금은 rev 1 sha256만 받는다). 재블라인드 인스턴스는 새 순서 시드와 약속값이 필요하다.
5. 판정 경로 pin이 하나라도 바뀌면 데이터 전에 등록 개정.
6. 사용자 결정(안내서 §0.2: M4R 해석 결정 7개, H-D1–H-D6 확인, U-1–U-12)과 봉인 시드 파일의 보관.

## 7. 한계

1. 항목 (5)가 없다. 등록은 H-D6를 부분적으로만 구현한다.
2. 동결 등록의 Job B 경로는 음성 대조로만 시험했다. 실제 순서는 RUN_B 전까지 봉인되어야 하므로 실제 시드로 순서를 만들지 않았다. 양성 경로는 약속값만 다른 사본(TESTCOPY)으로 시험했다.
3. 끝에서 끝까지 시험 86 캠페인은 도구 동일성 확인이다. 성능 수치(OC, 스트레스, 헛된 STOP)는 protocol 파트의 결과를 인용하며, 동결 파일로 다시 돌리지 않았다(판정 규칙과 상수는 조각과 같다).
4. w8 봉인 대응표(`w8_hdirect/referee_sealed/sealed_manifest.json`)는 저장소 안에 있고 `.gitignore` 규칙이 없다. autosync로 공개되었을 수 있어 기존 ID는 노출된 것으로 본다(안내서 U-6). 블라인드를 주장하려면 재블라인드가 필요하다.
5. 봉인 시드 파일은 이 기계에 하나뿐이다.
6. 강화 감사 파일은 현재 상태로 고정했다. `audit_config.json`의 기본 등록 이름은 rev 1이고, v4.1에서는 CLI 인자(수정 4)로 등록을 준다. 맞춤 과정에서 감사 파일이 바뀌면 등록 개정이 필요하다.
7. 모든 수치는 가정 잡음 모형 안의 값이다. 하드웨어 성공을 보장하지 않는다.
8. 같은 모델의 에이전트가 만들고 점검했다. 사람 검토는 없다.

## 8. 파일

| 파일 | 내용 |
|:--|:--|
| `../campaign_v4_1.json` | 동결 등록 v4.1 |
| `../campaign_v4_1.sha256` | 등록 sha256(데이터 전에 공개) |
| `../campaign_v4_1_revisions.json` | 개정 기록(rev 1 → v4.1) |
| `../analyst_allowlist_v4_1.json` | 분석자 허용 목록(최종) |
| `flib.py` | 공용 함수, 경로 |
| `f0_snapshot.py` | 읽기 전용 트리 집계 해시(전·후) |
| `f1_seed.py` | 순서 시드 뽑기(저장소 밖 봉인), 약속값 기록 |
| `f3_freeze.py` | 등록 조립·검사·동결 |
| `f4_chain.py` | 동결 등록을 통한 끝에서 끝까지 시뮬레이션, 변조, 사전 job |
| `f5_leakscan.py` | 공개·분석자 파일 누설 검사 |
| `f9_results.py` | `results.json` |
| `out/`, `logs/`, `results.json`, `COMMANDS.md` | 출력, 실행 기록, 요약, 재현 명령 |
| 저장소 밖 `~/r6_sealed_campaign_v4_1/referee_sealed/pub_order_seed_v4_1.json` | 봉인 시드(심판 전용) |

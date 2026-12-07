# PART chain 결과 — 캠페인 v4.2 하드웨어 패키지 (결정 H-D7 항목 (1), (4), (5)와 (2)·(3)의 연결)

- 작성일: 2026-12-07 · 폴더 `research/r6_m4_redesign/w14_campaign_v4_2/package/` · 생산자: Claude(같은 모델의 별도 세션). 사람 검토와 독립 검증은 없다.
- 상태: **완료(시뮬레이션과 스텁 시험 안에서).** 운영 체인 R을 v4.x 등록에 맞추었고, Fable 하드웨어 패키지 검토의 Blocker 2·Major 13·Nit 6건 중 이 파트 범위의 것은 모두 고쳤다(§2). 남은 Blocker 1건(v4.2 동결·재검증·이론 문서)은 다른 파트와 사용자의 일이다.
- 범위: 시뮬레이션만. IBM에 아무것도 제출하지 않았고, 자격 증명과 IBM 계정 호출을 쓰지 않았고, 패키지를 설치하거나 내려받지 않았다. git 명령은 쓰지 않았다(§8). w8–w13, 앞 회차 `verification/`, `kf_gap/`은 바꾸지 않았다(복사본과 sha256: `PROVENANCE_COPY_W14.json`, 바뀐 파일: `PROVENANCE_W14.json`). THEOREM_v4_1.md나 그 예정 내용을 쓰지 않았다. 안전 분류기가 거부한 도구 호출은 없다.
- llm-wiki와 Hindsight는 쓸 수 없었다(작업 지시; Hindsight 엔드포인트 연결 실패).

## 0. 요약

1. **사용자가 연결 코드를 쓰거나 프로토콜을 정하지 않고 등록 절차를 돌릴 수 있게 했다.** 설정은 등록과 재블라인드 인스턴스에서 만들어지고(템플릿 없음), 모든 판단 값은 등록에서 읽는다. 사용자에게 남은 결정은 백엔드, 선택 프로브 선언, 공개 장소(두 선택지), 별도 분석자 여부, 자동승인 결정 확인뿐이다(안내서 §0.3).
2. **등록 모듈을 그대로 쓴다:** Job B 순서 = 등록 시드 + `pub_order_v41`(새로 뽑지 않음), 운영 = `operator_v41`, 분석 = `analyst_v41`(decode + KF-G 파일, 두 약속값), 사전 job 판정 = `prejob_v41`(패키지 평가기는 거부하는 교차 확인), 심판 = 새 감싸개 `protocol42/referee_v42.py` → `referee_v41`.
3. **V-eval4 조건:** C1 decode 약속값 재계산·입력 대조·공개값 대조·고정 분석자 재현(`referee_v42.check_decode`), C2 강화 감사 목록의 파일 7개 전부를 불러올 때마다 고정값과 대조(`hwlib.load_hardened`), C3 분석자 디렉터리 정확히 허용 목록(실행 전후, `__pycache__`/.pyc 거부), C4 재블라인드 인스턴스 의무, C5 예산 도구가 v4.1·v4.2 등록을 받고 없는/NaN 사용량을 cap + 허용 오차로 센다(`protocol42/budget_v42.py`).
4. **IBM API 사실 반영:** qiskit-ibm-runtime **0.51.0 고정**(0.52+는 PUB별 다른 shots를 거부; M01), 사용량은 `qpu_charge_time_seconds`(status complete일 때만; M02), 남은 허용량은 `usage_remaining_seconds`를 이름으로(RU 값을 초로 읽지 않음; M03), 대기 중 job은 "기다림"(M06). QPU 없는 스모크 시험 `api_smoke.py`(계정 없음 / 계정 있음, job 없음).
5. **재블라인드 `secrets/reblind_v4x.py` + 등록된 파생 규칙 `REBLIND_V4X_RULE.json` + 검사기 `derive_check.py`.** 동결 v4.1 등록에 대해 버리는 디렉터리에서 시험하고 지웠다: 공개·심판 검사 PASS, 저장소 안 출력 거부, 바뀐 파생 등록 검출, σ 균등성 선별 1,000회 χ² = 106.3(시뮬레이션한 귀무 평균 90.2, p = 0.12).
6. **스텁 IBM 모듈 + Aer로 안내서 전체와 모든 실패 분기를 돌렸다.** 두 방식(예행연습 등록 / 그것의 재블라인드 인스턴스) 각각 188단계 모두 기대 종료 코드, 실패 분기 35개 모두 통과, 정상 경로 결과 "success"(무잡음이므로 정상), 무작위화 p = 1/10!. 예행연습이 실제 버그 1건(애매한 제출 뒤 채택한 job 기록에 제출 계획이 빠짐)을 찾았고 고쳤다(§4.3).

## 1. 산출물

| 경로 (`package/` 기준) | 무엇 |
|:--|:--|
| `guide/OPERATOR_GUIDE_KO.md`, `guide/CHECKLIST_KO.md` | 한국어 안내서와 한 장 체크리스트 (v4.2) |
| `guide/ref/hwlib.py` | 체인 R 공통 함수: 설정 생성·검증, 실행 파일 목록, 사용량·남은 허용량, 제출 멱등성(의도·reconcile), 상태 먼저 fetch, 원장(창 회계), C2 감사 로더, 봉인 자료 확인 |
| `guide/ref/s0_preflight.py` … `s6_package.py`, `s5_publish.py`, `api_smoke.py` | 단계 명령 (16개; 새로 쓴 것: `s5_publish.py`, `api_smoke.py`) |
| `guide/ref/rehearsal_v42.py`, `guide/ref/stub_runtime_src.py` | 필수 예행연습과 가짜 런타임 소스(실제 import 경로에 없음) |
| `guide/probe_circuits/` | 프로브 회로 4개 QASM + 매니페스트(sha256 등록용) |
| `protocol42/budget_v42.py`, `protocol42/referee_v42.py` | 판정 경로 모듈(v4.2 등록 고정 예정) |
| `secrets/reblind_v4x.py`, `secrets/derive_check.py`, `secrets/REBLIND_V4X_RULE.json` | 재블라인드, 검사기, 등록할 파생 규칙 |
| `draft/campaign_v4_2_chain_fragment.json` (`c8_chain_fragment.py`) | 이 파트의 등록 조각(DRAFT): `operator_chain` 블록, 바꿀 필드, 고정값, 동결 요구 |
| `draft/make_rehearsal_registration.py` | v4.1 + caps + rule + chain 조각을 합친 **예행연습 등록**(저장소 밖에만 씀, 새 시드) |
| `check42/` | 시험 스크립트와 출력(`out/`): t1 예산 교차 확인, t2 재블라인드, 예행연습 요약 2개, t8 누설 검사 |
| `results.json`, `COMMANDS.md`, `PROVENANCE_COPY_W14.json`, `PROVENANCE_W14.json` | 기록 |
| `w13_records/` | w13 패키지 루트 기록, w13 안내서 기록(`guide_records/`), 쓰지 않는 w13 보정 회로 사본(`guide_calib_unused/`; 등록 회로는 `w13_campaign_v4_1/protocol/circuits/`), 대체된 스크립트(`selftest_offline.py`, `selftest_stub_runtime.py`, 패키지 `kfg_v41.py`, v41 설정 템플릿) |

`audit_tests/`, `tools/`, `secrets/`(옛 reblind), `check/`는 w13 바이트 복사본 그대로다. 강화 감사는 등록이 고정한 w13 경로에서 불러온다(바이트 동일).

## 2. Fable 하드웨어 패키지 검토(reviews[2]) 처리

| 등급 | 지적 | 처리 | 근거 (시험) |
|:--|:--|:--|:--|
| Blocker | 체인 R이 동결 등록과 맞지 않음(순서 새로 뽑기, rev 1 분석자·심판, 자체 사전 job 평가, 설정) | 고침 | §0 항목 2; 정상 경로 2방식; `submission_B.json`이 `operator_v41.submission_record`; B29(순서 위반 → Job B 무효) |
| Blocker | v4.1 재검증·항목 (5) 미완, 등록 상태 | **이 파트 밖** | v4.2 동결·재검증·`THEOREM_v4_2.md`는 다른 파트/주 세션/사용자. 스크립트는 v4.x 블록 없는 등록과 인스턴스 없는 하드웨어 작업 공간을 거부 |
| Major | 사전 점검이 검증 전에 설정을 씀 | 고침 | 검증 뒤 쓰기, 거부 시 아무것도 안 씀(B02), 다른 설정 거부(B03) |
| Major | run_config가 RUN_FILES 밖 | 고침 | `WS:run_config.json`을 목록에 넣고 매 단계 대조(B04); 판단 값은 등록에서 |
| Major | 데이터 전 실패 뒤 재시도 불가·불명 | 고침 | 시도 = 작업 공간, 안내서 §9 표, `s3c build --level/--rebuild`, `s4b --force --level 0` + 새 감사(B37), 앞선 시도 창 회계(B34) |
| Major | 사전 job fetch 한 번에 끝남, 사용량·남은 허용량 없음 | 고침 | fetch/usage/evaluate 분리(정상 경로, B15, B16), P1 사용량 보고를 PRE 전제로(B10), `--remaining-s` 항상 가능(B13) |
| Major | 미보고 U_A를 등록 규칙처럼 씀, `remaining_usage`가 마지막 키 | 고침 | PART caps의 U1(cap + 5 s로 셈; B25), 이름으로 읽기(B13; 스텁이 `_ru` 키를 함께 줌) |
| Major | F11–F13 기준이 패키지 밖, 30 s cap 검사 없음 | 고침 | 안내서 §4.3 표; F9 비 한도와 rep_delay 한도를 등록에서 계산(t1: 1.4314, 1.6007 ms); 모든 등록 cap으로 sampler 생성 |
| Major | 중복 제출, 대기 job을 결론 없음으로 | 고침 | 의도 기록 + reconcile(B19 채택, B20 없음 → 재제출, B21 가장 이른 job 채택 + 취소), 상태 먼저(정상 경로 exit 3) |
| Major | 데이터 없는 종료 불가 | 고침 | 약속값 없는 `final` → `outcome.json` no-conclusion(B09, B14, B23) |
| Major | KF0를 cal로 감사, 심판 영수증 없음 | 고침 | `s4c_audit.py --job PRE`(KF0 = kf형, 등록 감사 + 강화 감사), PRE 제출이 영수증 요구 |
| Major | 재블라인드가 v4.1에 안 맞음, 봉인 대응표가 저장소 안 | 고침 | `reblind_v4x` + `derive_check`(t2, B38); 하드웨어는 인스턴스만(사전 점검) |
| Major | 공개 장소 미정 | 고침 | 두 선택지 + 표 + `s5_publish.py readback`(내려받은 사본의 sha256만 다음 단계에 씀) |
| Major | 예행연습이 `--ws`를 지움 | 고침 | `safe_to_delete`(B32: 실제 job 기록, 비예행연습 설정, 저장소 경로 거부) |
| Major | 런타임 버전 미고정, API 이름 기억에서 | 고침 | 0.51.0 고정, `api_smoke.py`(B06: 0.52 같은 런타임 FAIL), `runtime_check` |
| Nit ×6 | 낡은 문장, 경로 없는 참조, 봉인 문구, 별도 분석자 반환, 순서, 계정·자격 증명 정리 | 고침 | 안내서 재작성; `s4f pack/record`; 준비·감사를 PRE 앞으로; `set_as_default` 없음; §10.2–10.3; s6 거부 메시지(정상 경로에서 시험) |

## 3. V-eval4 조건과 H-D7 항목

| 항목 | 구현 | 시험 |
|:--|:--|:--|
| C1 | `referee_v42.check_decode`: 등록 sha256으로 약속값 재계산 = decode 필드 = 공개값, 입력 5개 = 등록, 샷 파일 sha256 = 파일 = 공개값, 고정 분석자 재현. 실패한 job은 판정 없음 → 결론 없음 | B27(공개 뒤 cert_key 변경 → RECOMPUTE·NOT_THE_PUBLIC), B27b(틀린 공개값); 정상 경로에서 재현값 일치 |
| C2 | `hwlib.load_hardened`: 등록 목록의 파일 7개(isa_audit, referee_isa_audit, common, audit_config, 벤더 등록 감사와 기록, kf_build)를 불러올 때 고정값과 대조, 검증한 바이트로 실행·해석 | B05(바뀐 `isa_audit.py` 거부, 원본은 통과) |
| C3 | `s4f_analyst.c3_check`(실행 전후) | B26(.pyc, 여분 파일, 바뀐 구성원 각각 거부) |
| C4 | `reblind_v4x` 의무(사전 점검) | t2, B38, 인스턴스 방식 예행연습 |
| C5 | `budget_v42`: v4.1·v4.2 모양 모두; U1; PRE 남은 허용량 검증 | t1(2만 경우 결정 차이 0) |
| H-D7 (1) | 위 전부 + 재시도·중복·데이터 없는 종료·공개·역할 | 예행연습 35분기 |
| H-D7 (2) | PART caps 규칙(U1, U2, H, W; PRE cap 35 s, 480 s 안)을 등록에서 읽어 집행 | t1: PART caps 참조 구현과 20,000 경우 제출 결정·cap 차이 0, 계속/정지 차이 0(정지 사유 표기만 866건 다름: PRE는 등록 사유 `P5_CAP_NOT_HONOURED`) |
| H-D7 (3) | `referee_v42`가 `rule_v42_extras.target_statuses_v42`를 유효한 Job B에만 부름; 봉인을 열기 전에 `dupblock_B.json` 기록 | B30(두 표적이 같은 키 → 둘 다 차단, 부분 8/10, p = 2/10!) |
| H-D7 (4) | `reblind_v4x` + 규칙 + `derive_check` | t2, B38 |
| H-D7 (5) | 0.51.0 고정, 사용량·남은 허용량 읽기, 상태 먼저, `api_smoke.py` | B06, B10, B13, B15, B16, 정상 경로 |

## 4. 검증

### 4.1 예행연습 (스텁 런타임 + qiskit-aer, 무잡음)

| 방식 | 단계 | 분기 | 정상 경로 결과 | 시간 |
|:--|--:|--:|:--|--:|
| 예행연습 등록(평범, w8 ID) | 188/188 | 35/35 | success, 10/10, p = 1/3,628,800 | 295 s |
| 재블라인드 인스턴스(새 ID·σ·시드) | 188/188 | 35/35 | success, 10/10, p = 1/3,628,800 | 278 s |

정상 경로: 사전 점검 → RUN_FILES 다시 읽기 → 스모크 2개 → 백엔드 → 배치 → ISA → 감사 A·B → 시드 확인 → 프로브 선언·P1(대기 → 사용량 대기 → PASS)·P1b·P2(끊김, 준수) → PRE 빌드·감사·제출·fetch(사용량 대기)·evaluate 거부·usage·START → A 제출(대기 → 완료) → 분석 → 공개값 없는 관문 거부 → 관문(cap_B' 278 s) → 순서 공개 → B → 분석 → 순서 검증 → 최종 → 시드 공개 → s6 자격 증명 거부·통과(누설 검사 clean) → 마지막 재점검. 분기 목록은 `check42/out/rehearsal_{plain,instance}.json`(B01–B38; B22는 정상 경로에 포함, B33은 정상 경로의 s6 시험, B35는 B38, B36은 t1).

### 4.2 기타 시험

- t1 예산(`check42/out/t1_budget_crosscheck.json`): 위 표. 없는/NaN/inf/음수/불리언/문자열 사용량 6가지 모두 A에서 116 s(= 111 + 5)로 셈. v4.1 등록: 사전 job 전 509 s 규칙 그대로(509 통과, 508 거부).
- t2 재블라인드(`check42/out/t2_reblind_frozen_v41.json`): 동결 v4.1(ef50bd3b…)에서 공개·심판 검사 PASS, 봉인 디렉터리 0700·파일 0600, 저장소 안 출력 거부(디렉터리도 안 생김), 틀린 등록 sha256 거부, shots를 바꾼 파생 등록 검출, σ 1,000회 χ² = 106.3(귀무 평균 90.2, p = 0.12; 앞선 200회 실행 셋: 106.9, 84.2(p 0.64), 117.8(p 0.03) — 모두 기록, 균등에서 벗어난 증거 아님으로 판단). 버리는 디렉터리는 지웠다.
- t8 누설 검사(`check42/out/t8_leakscan.json`): 고정 `leakscan.py`로 이 파트가 저장소에 쓴 출력·기록 파일을 w8 봉인 대응표와 인스턴스 봉인 대응표에 대해 검사, 발견 0.

### 4.3 예행연습이 찾은 것

- **버그(고침):** 애매한 제출 뒤 `reconcile`로 채택한 job 기록에 제출 계획(등록 순서·제출 순서·cap)이 없어 내보내기가 KeyError로 멈췄다(B19 첫 실행). 의도 기록에 계획 전체를 넣고 채택 때 그것을 쓰도록 고쳤다. 이후 모든 실행에서 통과.
- 실행 도중 `hwlib.py`를 고치자 이미 사전 점검한 작업 공간의 모든 다음 단계가 "run file differs"로 거부했다(RUN_FILES 보호가 의도대로 동작). 최종 판정은 모든 수정 뒤 새로 돌린 runD, runE다.

## 5. v4.2 등록에 필요한 것 (동결 단계에 넘김)

`draft/campaign_v4_2_chain_fragment.json`(sha256 `cf7c0ce7…f2b548`):
- 새 블록 `operator_chain`: 모듈(`budget_v42`, `referee_v42`와 sha256), 운영 설정(배치 필터·시뮬레이션 영역·트랜스파일·시간 창·샘플러 옵션·런타임 고정·사용량 읽기 횟수·태그·프로브 회로와 계획), C1–C3·C5 규칙 문장, 제출·reconcile·fetch 규칙, 프로브 판정 규칙(F1–F13, F9 비, rep_delay), 시도·종료·공개 규칙, 재블라인드 규칙 참조, 런타임 고정 이유.
- 바꿀 필드: `calibration_prejob.budget.remaining_needed_after_prejob_s` = 규칙 W의 A 전 요구량(111 + 5 + 278 + 5 = 399 s; 고정 `prejob_v41.evaluate`가 이 키를 읽음), `cap_s` 35, `audit_hook` 문장, `hardware_package.operator_chain`, `alignment_required = []`.
- 고정값 추가: `protocol42/*.py`, 프로브 회로·매니페스트, `secrets/reblind_v4x.py`, `derive_check.py`, `REBLIND_V4X_RULE.json`.
- 동결 요구: caps 조각의 예산 블록 키(`caps`, `jobs.<name>.max_execution_time_s/reserve_s/counted_in_480/optional/continue_bound_s`, `capB_min_s`, `order`, `tolerance_s`, `p2_tolerance_s`, `models`, `durations_us(_by_id)`)를 그대로 `budget`에 넣을 것, `jobs[A/B].max_execution_time_s` = caps, 동결 등록으로 `rehearsal_v42.py` 다시 실행.
- 인터페이스 주의: PART rule이 낸 함수는 `perm_pvalue(cert, true_map, key_set=None)`, `dup_key_block(cert, key_set)`이다(작업 문장의 `perm_pvalue(cert, n_keys=10)`와 다름). 심판은 둘을 함께 적용하는 `target_statuses_v42`를 부른다.

## 6. 이 파트가 고른 것 (사용자가 바꿀 수 있음; 모두 막기만 하는 규칙)

1. **B 2시간 창:** 등록 문장 "Submit B within 2 h"를 엄격히 읽어, 창이 지나면 B를 내지 않는다(w13은 경고만). 타당성은 간격에 의존하지 않으므로(THEOREM_v4 §6) 경고로 되돌릴 수도 있다.
2. **배치가 시뮬레이션 영역 밖이면 실행하지 않음**(w13의 U-8 덮어쓰기 옵션 삭제).
3. **P1 사용량 보고를 PRE의 전제로**, F9 비 한도(1.43, PRE가 묶음), rep_delay 한도(1.60 ms, B가 묶음): 등록 수치에서 계산하는 새 운영 정지 규칙.
4. **C1 (c) 재현:** 심판이 고정 분석자를 샷 파일에 다시 돌려 약속값을 재현해야 판정한다(새 막기 규칙).
5. **하드웨어는 재블라인드 인스턴스만**(C4와 등록의 봉인 자료 조항에서).
6. **U1 "cap으로 센다"를 cap + 허용 오차로 읽음:** PART caps가 그대로의 cap은 안전하지 않다고 보였다(음성 대조 N1: 484 s).
7. **중복 제출 규칙:** 가장 먼저 만들어진 job이 등록 job(결과를 보기 전에 정한 규칙; PART rule의 요구 "결과를 보지 않는 규칙").
8. 예행연습 등록에만 사용량 읽기 횟수 3회·간격 1 s(조각의 등록값은 30회·60 s).

## 7. 한계와 미확인

- **스텁은 실제 IBM이 아니다.** 실제 0.51.0 패키지는 설치하지 않았으므로(내려받기 금지) `api_smoke.py`를 실제 모듈에서 돌려 보지 못했다. 미확인: 2026-12 서버가 섞인 shots를 받는가(P1이 첫 확인), 실제 job의 사용량 키와 complete까지 시간, Open Plan `service.usage()` 키, `service.jobs(job_tags=…)`가 방금 낸 job을 바로 보여 주는가, `max_execution_time` 최솟값·초과량, 행 순서, 메타데이터 반환, `delete_account` 이름, 0.51.0 `fake_provider`의 백엔드 이름(`FakeFez` 등을 차례로 찾음).
- v4.2 등록은 아직 없다. 예행연습 등록은 초안 조각 조합이고 시드는 예행연습용이다. 동결 값이 다르면 스크립트는 그 값을 따른다. 동결 뒤 `rehearsal_v42.py`를 다시 돌려야 한다.
- 시험하지 않은 경로: `s2_backend.py --fake`, `s3_probe.py offline`, `s3c_calib.py offline`, `s4d_submit.py offline`(안내서가 쓰지 않는 w13 방식의 오프라인 분기).
- 모든 판정은 같은 모델의 작업이다. 사람 검토, 독립 검증, Fable 평가를 받지 않았다.
- 무작위화 p-값과 중복 키 차단의 의미와 한계는 PART rule 문서(`../rule/RULE_V42_NOTE.md`)를 따른다. 표적에만 걸리는 키 무관 잡음은 여전히 관문이 막지 못한다.

## 8. 규칙 준수 기록

- IBM 제출·계정 호출·자격 증명: 없음. 스텁 런타임은 임시 영역에만 쓰였다.
- git: 명령을 쓰지 않았다. 다만 복사 단계 셸 한 줄에 인자 없는 `git mv`가 잘못 들어가 사용법 오류로 끝났다(저장소 변경 없음). 재블라인드 도구의 git 하위 프로세스 검사도 지우고 `.git` 조상 검사만 남겼다.
- ID → 키 대응: 봉인 디렉터리 밖에 쓰지 않았다(누설 검사 0). 봉인 대응표는 고정 referee 코드(`load_sealed`), 누설 검사기, 심판 역할 코드(`derive_check --referee`, `load_sealed_checked`)로만 읽었다. B30 요약에서 중복된 키 값을 지웠다(복사 방향과 함께 ID–키 추론이 가능했기 때문).
- 임시 영역(`/private/tmp/claude-501/s/460337186513/scratchpad/w14chain`: 예행연습 작업 공간, 인스턴스, 예행연습 등록과 시드)은 끝에 지웠다.
- THEOREM_v4_1.md: 쓰지 않았고 예정 내용을 옮겨 적지 않았다. 안전 분류기 거부: 없음.

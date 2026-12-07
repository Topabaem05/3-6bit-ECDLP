# PART api 결과 (캠페인 v4.2, 결정 H-D7 항목 (5)) — 2026-12-07

- 산출물: `API_FACTS.md`(사실 24개 F01–F24와 불일치 14개 M01–M14, 한국어), `api_facts.json`(같은 내용, 기계용), `COMMANDS.md`.
- 방법: 공식 IBM Quantum 문서와 qiskit-ibm-runtime GitHub를 읽기만 했다. IBM 계정 호출·제출·설치 없음. 인용은 WebFetch 결과이고 원문 HTML과 바이트 대조하지 않았다.
- 생산자: Claude(같은 모델의 별도 세션). 사람 검토 없음.

## 판정

체인 R 참조 스크립트의 IBM API 가정은 **2026-12-07 현재 공식 API와 세 곳에서 어긋나고, 셋 모두 하드웨어 실행을 막는다.**

1. **M01 PUB별 shots(Blocker).** qiskit-ibm-runtime 0.52.0(2026-11-09)부터 SamplerV2는 한 job 안의 서로 다른 shots를 제출 전에 거부한다(0.48.0에서 폐기 예고). Job A·B와 프로브 P1은 등록대로 "job 하나 = IBM job 하나"로 낼 수 없다. 안내서의 버전 미고정 설치가 0.52.1을 받으므로(M07) 실제로 걸린다. 선택지: 0.51.0 고정(등록 유지, 폐기 예고 경로, 서버 수용 미확인) 또는 등록 개정(shots별 job 분할, 또는 같은 shots).
2. **M02 사용량 필드(Blocker).** `usage.quantum_seconds`는 REST API 2026-03-15 판에서 삭제되었다. 지금 필드는 `usage.qpu_charge_time_seconds` + `usage.status`(pending/complete)다. 고치지 않으면 사전 job은 데이터와 무관하게 항상 DO_NOT_START이고, U_A 규칙(138 s)을 평가할 수 없다.
3. **M03 남은 허용량(Blocker, 안전 방향).** `remaining_usage()`가 `usage_remaining_ru`(RU)를 초로 읽을 수 있다. 그러면 모든 제출이 거부되고 우회할 수 없다. 시간 필드는 향후 삭제 예정이고, RU↔시간 환산은 공식 문서끼리 다르다.

그 밖에 Major 4건: cap이 정확한 상한이 아니라는 문서 서술(M04, H4 "하드 상한" 서술과 PART caps에 관련), 0.52의 SamplerV2가 Executor 기반 클라이언트 쪽 구현이라는 점(M05), 대기 중 job을 "결론 없음"으로 처리하는 fetch(M06, Fable Major 8을 SDK 코드로 확인), 버전 미고정 설치(M07).

일치: channel `ibm_quantum_platform`, `save_account` 인자, `SamplerV2(mode=backend)`, 옵션 이름(init_qubits, rep_delay, job_tags, 최상위 max_execution_time, 트월링·DD), init_qubits 의미, BitArray 레지스터 이름 접근과 비트 순서(내보내기의 `get_bitstrings` 교차 확인), 상태 문자열, 동적 회로 제한(납품 회로는 한 비트 조건, 중첩·조건 안 측정 없음), Open Plan 10분/28일·session 불가, QPY ≥ 13, qiskit 2.6.3이 0.52.x 요구(`>=2.3.0,<3`) 안.

## 확인하지 못한 것

0.51 클라이언트의 PUB별 shots를 서버가 지금 받는지, SDK가 받는 metrics 응답의 실제 키, Open Plan의 `service.usage()` 실제 키, usage가 complete가 되기까지의 시간, `max_execution_time` 서버 최솟값·초과량, BitArray 행의 획득 순서, `circuit_metadata` 되돌림, ibm_kingston target의 `if_else`. 이것들은 계정이나 제출이 필요하다. `API_FACTS.md` §5에 QPU를 쓰지 않는(또는 프로브 P1만 쓰는) 확인 단계를 제안했다.

## 하지 않은 것

w8–w13, 이전 검증, kf_gap 수정 없음(복사도 없음). THEOREM_v4_1.md 관련 작성 없음. 거부된 도구 호출 없음. 스크립트 수정은 이 PART 범위가 아니다(H-D7 (1)의 체인 R 정렬 작업이 이 사실을 쓴다).

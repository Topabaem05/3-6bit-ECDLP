# PART api — IBM Quantum Compute(옛 Qiskit Runtime) API 사실 확인과 체인 R 대조

- 날짜: 2026-12-07 (모든 문서 조회일 = 2026-12-07)
- 범위: 결정 H-D7 항목 (5). 공식 문서(quantum.cloud.ibm.com/docs)와 qiskit-ibm-runtime GitHub(릴리스 노트, 태그된 stable 브랜치 소스)를 **읽기만** 했다. 패키지를 내려받거나 설치하지 않았고, 웹의 코드를 실행하지 않았고, IBM 계정 호출·제출·자격 증명 사용은 없다.
- 비교 대상(읽기 전용, sha256): `w13_campaign_v4_1/package/guide/ref/` 의 `hwlib.py`(8018853…c738a), `s2_backend.py`(986a237…1c821), `s3_probe.py`(a9f13b8…52622), `s3c_calib.py`(6c2a3c4…c44f3), `s4d_submit.py`(ebd82b6…36979), `s4e_fetch.py`(331aa75…54fa). 보조로 `campaign_v4_1.json`(ef50bd3b…4a56487), `OPERATOR_GUIDE_KO.md`(b75f859…b7044), `w10_tools/operator/export_shots.py`(5391f74…4e1), `s4b_prepare.py`(5b71e81…31). 전체 해시는 `api_facts.json`의 `provenance`.
- 생산자: Claude(같은 모델의 별도 세션). 사람 검토 없음. 이 문서는 정리 문서 THEOREM_v4_1.md와 무관하다.

## 0. 방법과 한계

1. 문서와 소스는 WebFetch 도구로 읽었다. 이 도구는 페이지를 작은 모델로 요약해 돌려주므로, 아래 인용(각 15단어 미만)은 "원문 그대로"를 요청해 받은 값이지만 **원문 HTML과 바이트 단위로 대조하지 않았다.** 결론을 바꾸는 인용(M01–M03)은 서로 다른 두 출처(문서 + 소스 코드, 또는 문서 + REST 변경 기록)로 겹쳐 확인했다.
2. 계정이 필요한 사실(Open Plan 인스턴스의 `service.usage()` 실제 키, 서버의 `max_execution_time` 최솟값, ibm_kingston target의 `if_else`)은 이 작업에서 확인할 수 없다. "미확인"으로 표시했다.
3. 로컬에서 실행한 것은 읽기 전용 검사뿐이다(설치된 qiskit 버전·QPY 버전·`transpile` 인자 확인, 납품 QASM 13개의 제어 흐름 형태와 명령 수 추정). 명령은 `COMMANDS.md`.
4. 공식 문서끼리 어긋나는 곳이 있다(§2 F12, F14). 그런 곳은 양쪽을 다 적고, 소스 코드가 어느 쪽인지 적었다.

## 1. 요약 — 하드웨어 전에 막아야 할 불일치

| ID | 등급 | 한 줄 요약 | 출처 사실 |
|:--|:--|:--|:--|
| M01 | **Blocker** | qiskit-ibm-runtime **0.52.0부터 한 job 안에서 PUB마다 다른 shots를 쓸 수 없다**(클라이언트 쪽·서버 쪽 SamplerV2 모두 제출 전에 예외). Job A(8,192×5 + 2,048×2), Job B(8,192×13 + 2,048×4), 프로브 P1(2,048/512/1,024)은 "등록 job 하나 = `sampler.run` 하나 = IBM job 하나"로 제출할 수 없다. 안내서의 버전 미고정 설치는 0.52.1을 받는다. 사전 job(2,048×4)은 영향 없음. | F05, F06, F01 |
| M02 | **Blocker** | `job.metrics()['usage']['quantum_seconds']`(와 `['seconds']`)는 **REST API 2026-03-15 판에서 삭제되었다.** 지금 필드는 `usage.qpu_charge_time_seconds`(초)·`usage.value`(RU)·`usage.status`(pending/complete)다. 결과: 사전 job 판정 P5가 데이터와 무관하게 항상 `P5_USAGE_NOT_REPORTED` → DO_NOT_START(최대 30 s 소모 뒤), U_A는 항상 "보고 없음"(규칙 "U_A > 138 s이면 B 안 냄"을 평가할 수 없음), 프로브 F9 = None, P2의 F12 = 항상 INCONCLUSIVE. | F12 |
| M03 | **Blocker**(안전 방향이지만 실행 불가) | `remaining_usage()`는 키 이름에 "remaining"이 든 **마지막** 수치를 고른다. 0.52의 `service.usage()`는 `usage_remaining_seconds` 다음에 `usage_remaining_ru`를 덧붙인다(RU 한도 키가 있을 때). 그러면 RU 값(Open Plan은 10 RU 규모)을 초로 읽어 모든 제출이 "남은 사용량 < 479/509 s"로 거부되고, `--remaining-s`는 서비스 값이 없을 때만 쓰이므로 우회도 안 된다. 시간 필드는 "향후 판에서 삭제" 예정이다. | F13, F14 |
| M04 | Major | `max_execution_time`은 정확한 상한이 아니다: 문서가 "정확히 그 시각에 취소하지 못할 수 있음", "소비했지만 집계되지 않은 사용량"을 명시한다. 등록의 "cap 합 = 하드 상한"(H4)과 overrun 여유 5 s는 문서로 뒷받침되지 않는 프로젝트 가정이다. H-D7 (2) 재계산(PART caps)과 관련. | F11 |
| M05 | Major | 0.52에서 `from qiskit_ibm_runtime import SamplerV2`는 **클라이언트 쪽 Executor 기반 Sampler**다(서버 쪽 `sampler` 프로그램이 아님). 결과 메타데이터의 실행 구간이 `executor.chunk_timing`으로 바뀌고 `execution_spans`는 없다. PUB 메타데이터 `circuit_metadata`에 `{"id": …}`가 되돌아오는지는 문서에 없다(고정 내보내기가 `require_metadata_id=True`로 요구). 리허설은 Aer만 썼다. | F05, F18, F19 |
| M06 | Major | `job.result(timeout=…)`은 아직 대기·실행 중인 job에서 `RuntimeJobTimeoutError`를 낸다(SDK 소스). s4e/s3c/s3_probe는 이것을 "결과 없음 → 결론 없음"으로 처리한다(Fable 하드웨어 검토 Major 8을 SDK 코드로 확인). `cap` 초과 취소는 상태 `ERROR`(사유 코드 1305) + `RuntimeJobMaxTimeoutError`다. | F21 |
| M07 | Major | 안내서 §1.1의 설치 줄이 qiskit-ibm-runtime 버전을 고정하지 않는다 → 0.52.1 → M01. 반대로 안내서가 걱정한 qiskit 2.6.3 충돌은 0.52.1에서는 없다(`qiskit>=2.3.0,<3`). | F01, F02 |

Minor·참고 항목(M08–M14)과 일치 항목은 §3, §4.

**권고 방향(이 PART에서 구현하지 않음; 등록 결정은 오케스트레이터/사용자):**
- M01: (a) `qiskit-ibm-runtime==0.51.0`(또는 0.48.1–0.51.0)으로 고정 — 등록을 바꾸지 않지만, 0.48.0부터 폐기 예고된 경로이고 **2026-12 시점 서버가 PUB별 shots를 아직 받는지 미확인**; (b) shots 종류별로 IBM job을 나눔(A, B 각 2개) — "등록 job 하나 = IBM job 하나", job별 cap, 오버헤드(서브 job당 약 2 s), 롤링 cap, PUB 순서 무작위화 단위가 바뀌므로 **등록 개정**(C7); (c) 모든 PUB를 같은 shots로 — 통계 규칙과 예산이 바뀌므로 등록 개정. 어느 경우든 QPU를 쓰지 않는 적합성 단계(§5)에서 실제 설치본으로 Job A PUB 목록이 `run()`을 통과하는지 확인해야 한다.
- M02: `metrics()['usage']`의 `qpu_charge_time_seconds`를 `status == "complete"`일 때만 측정값으로 쓰고(제한된 횟수로 다시 읽기), `value`/`unit`(RU)도 기록한다. 없으면 "보고 없음". `job.usage()` 기본값은 pending 동안 **0**을 돌려주므로 측정값으로 쓰면 안 된다(M08).
- M03: `usage_remaining_seconds` 키를 이름으로 읽는다. 없으면 `usage_limit_seconds`(없으면 `usage_allocation_seconds`) − `usage_consumed_seconds`. `_ru` 키를 초로 쓰지 않는다. 시간 필드가 없으면 거부하고, 대시보드 값을 명시적 옵션으로 받아 편차로 기록하거나, RU→초 환산 규칙을 등록한다(문서 간 충돌: F14).

## 2. 확인한 사실 (URL, 조회일 2026-12-07, 짧은 인용)

각 항목의 "체인 R 가정"은 위 6개 스크립트가 무엇을 가정하는지, "판정"은 일치 ✓ / 불일치 ✗ / 미확인 ? 이다.

### F01 — 현재 qiskit-ibm-runtime 버전
- 최신 0.52.1. 문서 릴리스 노트는 "0.52.1 (2026-11-11)", GitHub 릴리스 페이지는 "Latest" 0.52.1(12 Nov; 시간대 차이로 보임). 그 앞: 0.52.0(2026-11-09), 0.51.0(2026-10-22), 0.50.0(2026-09-24), 0.49.0(2026-08-10), 0.48.0(2026-07-14).
- URL: https://quantum.cloud.ibm.com/docs/en/api/qiskit-ibm-runtime/release-notes , https://github.com/Qiskit/qiskit-ibm-runtime/releases
- 공식 동적 회로 안내서의 권장 버전: "qiskit-ibm-runtime~=0.52.0" (https://quantum.cloud.ibm.com/docs/en/guides/execute-dynamic-circuits)
- 체인 R 가정: 버전 미고정 설치(안내서 §1.1 169–174행), "[미확인-IBM: 호환 버전 조합]". 판정: ✗(M07).

### F02 — qiskit 버전 요구
- stable/0.52 `pyproject.toml`: `"qiskit>=2.3.0,<3"`, `requires-python=">=3.10"`, 그 밖에 `samplomatic>=0.21.0`, `qiskit-mitigation==0.1.1`, `pydantic>=2.13.0`, `ibm-quantum-schemas>=0.13.20261016,<1`, `numpy>=1.26.2`.
- 릴리스 노트 0.48.0: "The minimal version of Qiskit required is now 2.3.0".
- URL: https://github.com/Qiskit/qiskit-ibm-runtime/blob/stable/0.52/pyproject.toml
- 로컬 연구 venv: qiskit 2.6.3, qiskit-aer 0.18.4, numpy 2.4.6, qiskit-ibm-runtime 없음, Python 3.11.16.
- 판정: qiskit 2.6.3은 요구 범위 안 ✓. 새 의존성(samplomatic, qiskit-mitigation)이 qiskit 2.6.3과 맞는지는 설치해 보지 않아 ?.

### F03 — channel 이름
- 기본값 `ibm_quantum_platform`. 인용: "This is set to `ibm_quantum_platform` by default". `ibm_cloud`는 같은 API로 가는 옛 값, `local`은 로컬 시험 모드.
- 0.42.0 릴리스 노트: "the `ibm_quantum` channel name has been removed".
- 0.49.0: "The Qiskit Runtime service has been renamed to IBM Quantum Compute service"; 클래스 별칭: "can also be accessed as `qiskit_ibm_runtime.IBMQuantumComputeService`".
- URL: https://quantum.cloud.ibm.com/docs/en/api/qiskit-ibm-runtime/qiskit-runtime-service
- 체인 R 가정: 안내서 190행 `save_account(channel='ibm_quantum_platform', …)`, hwlib는 channel을 넘기지 않음(저장된 계정 사용). 판정: ✓.

### F04 — save_account / 생성자 인자
- 시그니처: `save_account(token=None, url=None, instance=None, channel=None, filename=None, name=None, proxies=None, verify=None, overwrite=False, set_as_default=None, private_endpoint=False, region=None, plans_preference=None, tags=None)`. `token` 설명 "IBM Cloud API key.", `name` "Name of the account to save.".
- 생성자 인자: channel, token, url, filename, name("Name of the account to load from file."), instance, proxies, verify, private_endpoint, url_resolver, region, plans_preference, tags. 인자 없이 만들면 해당 channel의 기본 계정, 그다음 `set_as_default=True`로 저장한 전체 기본 계정을 쓴다.
- 저장 위치: "`$HOME/.qiskit/qiskit-ibm.json`" (https://quantum.cloud.ibm.com/docs/en/guides/save-credentials). `instance`를 생략하면 접근 가능한 모든 인스턴스를 가져와 자동 선택한다.
- 체인 R 가정: hwlib.py:12, 689–697 `QiskitRuntimeService(name=name) if name else QiskitRuntimeService()`; 안내서가 instance를 묻는다. 판정: ✓. (참고: `overwrite=False`가 기본이라 같은 이름이 이미 있으면 저장이 실패할 수 있음 — Fable Nit 20과 같은 범주.)

### F05 — SamplerV2 생성(mode=backend)과 0.52의 클래스 교체
- 0.52 `__init__.py`: `from .executor_sampler import SamplerV2, SamplerV2 as Sampler` (https://github.com/Qiskit/qiskit-ibm-runtime/blob/stable/0.52/qiskit_ibm_runtime/__init__.py). 0.52.0 변경: "Switch top-level Sampler and Estimator imports" (#3538).
- 0.51 `__init__.py`: `from .sampler import SamplerV2, SamplerV2 as Sampler`(서버 쪽, 프로그램 id `"sampler"`).
- 클라이언트 쪽 Sampler: "built on top of the Executor primitive"; mode: "A BackendV2 if you are using job mode." (https://quantum.cloud.ibm.com/docs/en/api/qiskit-ibm-runtime/executor-sampler-sampler)
- 서버 쪽 `qiskit_ibm_runtime.server_side.sampler.SamplerV2`: 0.50.0부터 "The SamplerV2 class is deprecated" 경고. 결과는 "an instance of `qiskit.primitives.containers.PrimitiveResult`". (https://quantum.cloud.ibm.com/docs/en/api/qiskit-ibm-runtime/server-side-sampler-sampler-v2)
- 체인 R 가정: hwlib.py:711–712 `from qiskit_ibm_runtime import SamplerV2; SamplerV2(mode=backend)` — 즉 서버 쪽 SamplerV2라고 가정(record에 클래스 기록 없음). 판정: 생성 방식 ✓, 설치 버전에 따라 실행 경로가 바뀜 ✗(M05).

### F06 — PUB마다 다른 shots
- 0.48.0(2026-07-14) 폐기 예고: "Running a `SamplerV2` job with different `pub.shots` values across PUBs is deprecated."
- 0.52.0(2026-11-09) 삭제: "The ability to run a `SamplerV2` job with different `pub.shots` values across PUBs" (PR #3529: "deprecated as part of the 0.48 release").
- 0.52 클라이언트 쪽(`executor_sampler/utils.py`, `extract_shots_from_pubs`): `IBMInputValueError("All pubs must have the same number of shots. …")`.
- 0.52 서버 쪽(`server_side/sampler.py`): `ValueError("Specifying different 'shots' across pubs is not supported. …")`, 권고 "Submit one job for each desired shot count instead." 그리고 Batch 사용을 권한다.
- 0.51 서버 쪽(`sampler.py`): 경고 "Specifying different 'shots' across pubs is deprecated" 뒤 그대로 제출.
- URL: https://github.com/Qiskit/qiskit-ibm-runtime/blob/stable/0.52/qiskit_ibm_runtime/executor_sampler/utils.py , https://github.com/Qiskit/qiskit-ibm-runtime/blob/stable/0.52/qiskit_ibm_runtime/server_side/sampler.py , https://raw.githubusercontent.com/Qiskit/qiskit-ibm-runtime/stable/0.51/qiskit_ibm_runtime/sampler.py , https://github.com/Qiskit/qiskit-ibm-runtime/pull/3529
- 등록: campaign_v4_1.json 599행 "shots per PUB exactly as registered; one IBM job per registered job". 등록 shots: A {8192: 5, 2048: 2}, B {8192: 13, 2048: 4}, PRE {2048: 4}. hwlib.py:604 P1 = 2048/512/1024.
- 판정: ✗(M01). 0.51 고정 시 서버가 PUB별 shots를 아직 받는지는 ?(공식 문서에 서버 쪽 제거 공지는 찾지 못함).

### F07 — 옵션 이름(execution.init_qubits, execution.rep_delay, environment.job_tags, max_execution_time, 트월링, DD)
- 0.52 클라이언트 쪽 `options_models.SamplerOptions`(Pydantic, 알 수 없는 필드 거부, 대입 검증): 최상위 `default_shots`(4096), `dynamical_decoupling`(`enable=False`), `environment`(`log_level`, `job_tags=[]`, `private`, `max_execution_time`(폐기 예고), `image`), `execution`(`init_qubits=True`, `rep_delay=None`, `scheduler_timing`, `stretch_values`, `meas_type='classified'`), `experimental`, `max_execution_time`, `simulator`, `twirling`(`enable_gates=None`, `enable_measure=None`, …). (https://quantum.cloud.ibm.com/docs/en/api/qiskit-ibm-runtime/options-models-sampler-options)
- 변환기(`options_models/converters.py`): 최상위 `max_execution_time`, `environment` 전체, `execution`(meas_type 제외)을 Executor 옵션으로 넘긴다.
- 트월링 `None`은 제출 전에 해석된다(`finalize_options`); 클라이언트 쪽은 "When twirling is disabled, circuits must not contain BoxOp instructions."
- 체인 R 가정: hwlib.py:713–721 — `max_execution_time`(최상위), `dynamical_decoupling.enable=False`, `twirling.enable_gates/enable_measure=False`, `execution.init_qubits`, `execution.rep_delay`(None이면 설정 안 함), `environment.job_tags`. 판정: 이름은 두 옵션 클래스 모두에 있음 ✓. 납품 회로에 BoxOp 없음 ✓.

### F08 — init_qubits
- "Whether to reset the qubits to the ground state for each shot." 기본 True. (https://quantum.cloud.ibm.com/docs/en/api/qiskit-ibm-runtime/options-execution-options-v2)
- 체인 R: 캠페인·사전 job True, 프로브 P1b만 False. 판정: ✓.

### F09 — rep_delay
- "This is the delay between a measurement and the subsequent quantum circuit." `backend.dynamic_reprate_enabled=True`인 백엔드만, 범위 `backend.rep_delay_range`, 기본 `backend.default_rep_delay`. 옵션 값의 단위는 문서에 없다 ?.
- SDK `BackendConfiguration`: µs 입력을 초로 바꾼다 — `self.default_rep_delay = default_rep_delay * 1e-6 # convert to sec`. (https://github.com/Qiskit/qiskit-ibm-runtime/blob/stable/0.52/qiskit_ibm_runtime/models/backend_configuration.py)
- 2026-02 변경 기록: "from 20-500 µs to 20-2000 µs on our Heron and Eagle QPUs", 기본값은 모든 QPU에서 그대로. 사용량 안내서: 기본값은 "250 microseconds on most IBM Quantum backends". (ibm_phoenix(Nighthawk r2)의 기본 1 µs 공지는 Heron과 무관.)
- 체인 R 가정: hwlib.py:431–433, s2_backend.py:83–84는 `configuration()` 값을 초로 다루고 500 µs 이하인지 본다; 옵션은 None(기본값). 판정: ✓.

### F10 — job_tags와 job 조회
- "Tags to be assigned to the job." "The tags can subsequently be used as a filter in the … `jobs()` function call." (https://quantum.cloud.ibm.com/docs/en/api/qiskit-ibm-runtime/options-environment-options)
- REST: 태그 최대 8개, 각 0–86자 (https://quantum.cloud.ibm.com/docs/en/api/qiskit-runtime-rest/tags/jobs).
- `service.jobs(limit=10, skip=0, backend_name=None, pending=None, …, job_tags=None, session_id=None, created_after=None, created_before=None, descending=True, include_mocks=False)`; 태그 필터: "Matched jobs are associated with all tags." `pending=True`는 QUEUED·RUNNING.
- 체인 R 가정: 태그 `["r6-campaign-v4", job]`, `["r6-v41-prejob", "PRE"]`, `["r6-probe", job]`. 판정: ✓. 중복 제출 대조(Fable Major 8)에 쓸 수 있는 API가 있다.

### F11 — max_execution_time
- 단위 초: "Maximum execution time in seconds." 최상위에 둔다; `EnvironmentOptions` 쪽은 0.50.0부터 "Setting `max_execution_time` via `EnvironmentOptions` is deprecated".
- 무엇을 세는가: "is based on *QPU usage* (quantum usage only), not wall clock time." 그리고 "based only on the time the QPU is locked to execute your job" (monitor-job).
- 최솟값: 문서에 없다. SDK 필드에 하한 검사가 없다. SDK는 REST 요청의 `cost`로 보낸다(`payload["cost"] = max_execution_time`, 값이 참일 때만). REST `cost`: 정수 초, 최소 0, 최대 10800, 넘으면 깎음. 서버 쪽 실효 최솟값은 ?(프로브 P1 F11, P2로만 확인 가능).
- 초과하면: "it is forcibly canceled and a `RuntimeJobMaxTimeoutError` exception is raised." SDK는 사유 코드 1305의 취소를 상태 `ERROR`로 바꾸고 `result()`에서 `RuntimeJobMaxTimeoutError`를 낸다(부분 결과 없음; 부분 결과 여부는 문서에 없음).
- 정확도: "might not be able to cancel the job exactly at the `max_execution_time`", "QPU usage might be consumed but not collected." 서비스 상한: "The service enforces a maximum execution time limit of three hours".
- 동적 회로와의 상호작용: 공식 문서에서 찾지 못함 ?. (`scheduler_timing`은 "NOT the time used for billing".)
- URL: https://quantum.cloud.ibm.com/docs/en/guides/max-execution-time , https://raw.githubusercontent.com/Qiskit/qiskit-ibm-runtime/stable/0.52/qiskit_ibm_runtime/api/rest/runtime.py , https://raw.githubusercontent.com/Qiskit/qiskit-ibm-runtime/stable/0.52/qiskit_ibm_runtime/options_models/environment.py
- 체인 R 가정: hwlib.py:713 최상위 `int(cap)` ✓; 등록 538/588행 "U_A > cap_A + 5 s → B 안 냄", 사전 job `overrun_margin_s` 5 s; H4 "하드 상한". 판정: 설정 방식 ✓, "하드 상한"과 5 s 여유는 문서 근거 없음 ✗(M04).

### F12 — job 사용량 보고(job.metrics(), job.usage())와 시점
- REST 변경 기록 2026-03-15: "The APIs no longer return the response properties bss, usage.quantum_seconds and usage.seconds." 2026-04-15: `circuits_execution_time_ns`가 metrics 응답의 최상위로 이동. (https://quantum.cloud.ibm.com/docs/en/api/qiskit-runtime-rest/changelog)
- REST metrics 스키마: `usage.qpu_charge_time_seconds` "The amount of resource usage in seconds."; `usage.value`(RU), `usage.unit`("resource_units"), `usage.status` "Status of billing data completeness."(pending/complete), `usage.details[]`; `circuits_execution_time_ns`; `timestamps.created/running/finished`. (https://quantum.cloud.ibm.com/docs/en/api/qiskit-runtime-rest/tags/jobs)
- RU 이전 안내: "In a future release, IBM Quantum will remove the time fields." pending이면 값이 바뀔 수 있다. (https://quantum.cloud.ibm.com/docs/en/guides/migrate-to-resource-units)
- SDK `RuntimeJobV2.usage(partial=False, resource_units=False)`: `qpu_charge_time_seconds`(또는 `value`)를 읽고, status가 pending이면 0. 문서: "0 until the usage calculation is completed". `metrics()`는 REST 응답을 그대로 돌려준다. `usage_estimation`은 `estimated_running_time_seconds`를 `quantum_seconds`라는 이름으로 담는다. (https://raw.githubusercontent.com/Qiskit/qiskit-ibm-runtime/stable/0.52/qiskit_ibm_runtime/runtime_job_v2.py)
- SDK 이력: 0.45–0.47의 `usage()`는 `usage.quantum_seconds`를 읽었고, 0.48.0부터 `qpu_charge_time_seconds` + status를 읽는다(stable/0.47, stable/0.48 `base_runtime_job.py`).
- 문서 간 충돌: max-execution-time 안내서 예제는 아직 `job.metrics()['usage']['quantum_seconds']`를 쓴다. REST 변경 기록과 SDK 코드(0.48+)는 이 필드가 없다는 쪽이다. SDK가 보내는 `IBM-API-Version` 값은 소스에서 찾지 못했다 ?.
- 언제 볼 수 있나: "After a workload has completed, there are several ways to view its actual usage." complete까지 걸리는 시간은 문서에 없다 ?. 시스템 오류로 실패·취소되면 "the reported usage is zero".
- 체인 R 가정: hwlib.py:638–650 `metrics()['usage']['quantum_seconds']`, `['seconds']`; 이를 s3c_calib.py:366–368(→ 239–240 P5), s4e_fetch.py:66–70(U_A), s3_probe.py:160–176(F9, F12)이 쓴다. hwlib.py:654–657은 `job.usage()`를 기록만 한다. 판정: ✗(M02, M08).

### F13 — service.usage()와 남은 허용량
- "Return usage information for the current active instance." 반환형 `dict[str, Any]`, 필드 설명 없음.
- SDK 0.52 소스: 서버의 `cloud_usage` 사전에 `usage_remaining_seconds = max(limit_or_allocation − consumed, 0)`를 넣고, RU 한도·배정이 있으면 이어서 `usage_remaining_ru`를 넣는다. 0.52.0 노트: 사전에 `usage_consumed_ru`, `usage_limit_ru`, `usage_allocation_ru`가 더해짐. (https://raw.githubusercontent.com/Qiskit/qiskit-ibm-runtime/stable/0.52/qiskit_ibm_runtime/qiskit_runtime_service.py)
- RU 이전 안내: 인스턴스 사용량의 `usage_consumed_seconds`, `usage_limit_seconds`, `usage_allocation_seconds`는 `_ru` 필드로 대체(시간 필드는 향후 삭제).
- Open Plan 인스턴스가 실제로 돌려주는 키: ?(계정 호출 필요).
- 체인 R 가정: hwlib.py:729–750 — 이름에 "remaining"이 든 마지막 수치(불리언 포함) 선택, 없으면 `usage_limit_seconds − usage_consumed_seconds`(`usage_allocation_seconds`는 보지 않음); `--remaining-s`는 서비스 값이 None일 때만. 사용처: s2_backend.py:51, s3_probe.py:246–257, s3c_calib.py:340–347, 369–371, s4d_submit.py:230–236. 판정: ✗(M03).

### F14 — 자원 단위(RU)
- "For standard QPU workloads, 1 RU = 1 minute of QPU compute time." (plans-overview), 2026-11 변경 기록도 같은 환산.
- 반면 RU 이전 안내: "There is no fixed rate between RUs and time." 그리고 RU를 시간으로 바꾸지 말라고 한다.
- 판정: 문서 간 충돌. 등록의 초 단위 예산 규칙(538, 541, 585–588행)이 어느 필드를 쓰는지, 시간 필드가 사라지면 무엇을 하는지는 등록 결정이다(M11).

### F15 — Open Plan 허용량과 실행 모드
- "the RU equivalent of up to 10 minutes per 28-day rolling window" (plans-overview); max-execution-time 안내서: "up to 10 minutes on a QPU per 28-day rolling window".
- 추가 허용량(선택): 2026-03-16부터 자격 있는 사용자(12개월에 20분 사용)가 12개월 동안 180분을 신청할 수 있다. Open Plan 인스턴스는 us-east 지역에서만 만든다.
- 실행 모드: "Open Plan users cannot submit session jobs." job 모드는 `mode=backend`로 쓴다. batch를 Open Plan에서 허용한다는 명시 문장은 찾지 못함 ?.
- 드라이 런(RU 소비 없는 사용량 추정)은 Flex, Premium, On-Prem 플랜만 — Open Plan에는 없다.
- QPU: "The Heron r2 ibm_kingston … is now available to all Open Plan users."(변경 기록 2026-04; 공지 URL 날짜 2026-03-16, 공지 페이지는 조회 시 404라 검색 결과로만 확인), ibm_fez·ibm_marrakesh는 2025-10부터 Open Plan. "ibm_torino is now retired"(2026-04).
- 체인 R 가정: 600 s / 28일, job 모드 ✓; s2_backend.py:18 후보에 ibm_torino ✗(M09); 안내서 219행 "fez, torino 제공 여부 미확인" → fez 제공, torino 퇴역.

### F16 — 사용량 계산 방식
- "Single job usage is measured as the time the QPU is locked to execute the job." 서브 job당 약 2 s 오버헤드, 빠른 식 `2+0.00035*<num executions>`(고급 완화·사용자 rep_delay 없을 때).
- URL: https://quantum.cloud.ibm.com/docs/en/guides/estimate-job-run-time
- 체인 R 가정: R5 모형(기준 오버헤드 2 s, rep_delay 250 µs; 비관 5 s, 500 µs). 판정: 기준 모형은 문서 식과 같은 형태 ✓.

### F17 — BitArray 행 순서와 get_bitstrings / get_counts
- "The left-most axis of this array runs over ordered shots" — "ordered"가 획득 순서인지는 문서에 없다 ?. (https://quantum.cloud.ibm.com/docs/en/guides/sampler-input-output)
- 레지스터마다 BitArray 하나, 레지스터 이름으로 속성 접근.
- 비트 순서: "the index `0` corresponds to the least-significant bit in the array", 문자열에서는 가장 오른쪽. `get_bitstrings()` "Return a list of bitstrings."; `get_counts()` 개수 사전(순서 정보 없음). 배열 안 바이트 순서는 문서에 명시가 없다(`to_bool_array`의 기본 `order="big"`). (https://quantum.cloud.ibm.com/docs/en/api/qiskit/qiskit.primitives.BitArray , qiskit stable/2.6)
- 체인 R 가정: hwlib.py:624–635 `pub_rows`와 고정 내보내기(export_shots.py 45–61행)는 바이트를 빅엔디언으로 합쳐 정수를 만들고 `get_bitstrings()`와 교차 확인, `get_counts()`는 쓰지 않는다. 판정: ✓(교차 확인이 바이트 순서 가정을 지킨다). 획득 순서는 문서로 확인되지 않음 → 프로브 P1b(F13)와 순서 가드가 계속 필요.

### F18 — 회로 메타데이터가 결과로 돌아오는가
- PUB 결과 메타데이터 예시에 `'circuit_metadata': {}`가 있다. "The metadata returned (if any) is implementation-specific." (https://quantum.cloud.ibm.com/docs/en/guides/primitive-input-output)
- 0.52 클라이언트 쪽: 회로 메타데이터를 비우고 `"circuits_metadata": [pub.circuit.metadata …]`로 전달 데이터에 실어 보낸다(`executor_sampler/prepare.py`). 결과에 그대로 다시 넣는다는 문장은 문서에 없다 ?.
- 체인 R 가정: s3_probe.py:92–94(F3), s4e_fetch.py:82–85, 고정 내보내기 `require_metadata_id=True` — 없으면 내보내기 거부(결론 없음). 판정: ?(프로브 P1 F3로 확인해야 함; 실패해도 거짓 인증 쪽이 아니라 결론 없음 쪽).

### F19 — 결과 수준 메타데이터(실행 구간)
- 옛 서버 쪽 Sampler: `result.metadata["execution"]["execution_spans"]`. 클라이언트 쪽: `result.metadata["executor"].chunk_timing`, "The client-side Sampler does not return `ExecutionSpans` objects." (sampler-input-output)
- 체인 R 가정: hwlib.py:669–686은 `execution.execution_spans`만 본다. 판정: 0.52에서는 `available=False`(F10은 판정에 쓰지 않으므로 기록 손실만) ✗ Minor(M05에 포함).

### F20 — Heron(ibm_kingston 포함)의 동적 회로
- "The new version of dynamic circuits is now available to all users on all backends." 지원 백엔드 확인: `service.backends(dynamic_circuits=True)`. (https://quantum.cloud.ibm.com/docs/en/guides/execute-dynamic-circuits)
- Heron 예시(ibm_fez)의 지원 명령에 `if_else`, `store`, `measure_2`, `measure_reset`, `reset_2`, `xslow`가 있다. (https://quantum.cloud.ibm.com/docs/en/guides/qpu-information) ibm_kingston은 Heron r2(변경 기록). ibm_kingston target의 `if_else`를 명시한 문서는 찾지 못함 → s2의 target 검사로 확인.
- 제한: "Nested conditionals are not allowed." "Having `reset` or measurements inside conditionals is not supported." 산술, for/while/switch 불가, "The operand used in an `if_test` statement must be 32 or fewer bits."(한 비트 비교는 레지스터 크기 무관). 클라이언트 쪽 Sampler: "Dynamical decoupling is incompatible with dynamic circuits." 분수 게이트와 동적 회로는 함께 못 씀(`use_fractional_gates` 기본 False).
- 로컬 확인(납품 QASM 13개, `w8_hdirect/qasm/`): 조건은 `if (ca[0] == true) { x $3; }` 꼴의 한 비트 비교, 중첩 없음, 조건 블록 안 측정·reset 없음, 레지스터 `ca[4]`, `cb[4]`.
- 체인 R 가정: hwlib.py:420, s2_backend.py:75 target에 `if_else` 확인, DD 끔. 판정: ✓. 참고: Heron target의 새 명령(`measure_reset`, `reset_2`, `xslow`)은 s4b의 네이티브 허용 목록(rz/sx/x/cz/measure/if_else/barrier)이 거부하므로 안전 방향. IBM 번역 단계 플러그인(`get_translation_stage_plugin`)이 이런 명령을 넣는지는 ?(M13).

### F21 — job 상태와 결과 가져오기
- `status()` 반환: `Literal['INITIALIZING','QUEUED','RUNNING','CANCELLED','DONE','ERROR']`.
- SDK 0.52 `result()`: `wait_for_final_state(timeout)` 시간 초과 → `RuntimeJobTimeoutError`; `ERROR`이고 사유 코드 1305 → `RuntimeJobMaxTimeoutError`; 그 밖 `ERROR` → `RuntimeJobFailureError`; `CANCELLED` → `RuntimeInvalidStateError`. (API 문서의 docstring은 시간 초과를 `RuntimeJobMaxTimeoutError`로 적어 코드와 다르다.)
- `service.job(job_id)`, `job.error_message()`, `job.in_final_state()`, `job.wait_for_final_state()`, `RuntimeEncoder` 모두 있다. `IBMBackend.run()`은 더는 지원되지 않는다(체인 R은 쓰지 않음).
- 체인 R 가정: s3_probe.py:277–282, s3c_calib.py:360–365, s4e_fetch.py:48–52 `job.result(timeout=…)` 예외를 모두 잡아 결과 없음으로 처리, s4e_fetch.py:72–73 "NO_RESULT … no conclusion". 판정: 예외 처리 ✓, 대기 중 job을 결론 없음으로 보는 것은 ✗(M06).

### F22 — job 한도
- "At most, 10 million executions are allowed for Sampler jobs due to output size." 실행 수 = 회로 수 × shots. 큐비트당 제어 명령 "up to 26.8 million"(가중치: measure 10, reset 17, init 50, cz 5, sx/x 2, rz 1; shots를 곱하는지는 문서에 없음). `max_shots`, `max_experiments`는 더는 적용되지 않는다. (https://quantum.cloud.ibm.com/docs/en/guides/dynamic-circuits-considerations)
- 캠페인: A 45,056회, B 114,688회. 납품 회로 하나의 큐비트당 가중 명령 수 최대 2,610(로컬 추정). shots를 곱하지 않는 해석(곱하면 1천만 실행 한도에 도달할 수 없으므로 유일하게 일관된 해석)에서 한도보다 훨씬 작다. 판정: ✓(해석 가정 표시).

### F23 — QPY 버전
- 2026-11: "no longer supports circuits serialized with QPY versions older than 13". 로컬 qiskit 2.6.3의 QPY_VERSION = 18. 판정: ✓.

### F24 — IBMBackend
- `configuration()` → `QasmBackendConfiguration`; `supported_features`에 동적 회로용 "qasm3"; `status()` → `BackendStatus`(operational, pending_jobs; `status_msg="internal"`이면 받지만 처리하지 않음); `target`, `dt`, `max_circuits`(옛 값, 정확하지 않음). (https://quantum.cloud.ibm.com/docs/en/api/qiskit-ibm-runtime/ibm-backend)
- 체인 R 가정: s2_backend.py:21–33, hwlib.py:415–444. 판정: ✓. (operational만 보고 `status_msg`는 기록만 함 — 참고.)

## 3. 불일치 목록 (스크립트 파일:행)

| ID | 등급 | 위치 | 스크립트 가정 | 공식 사실 | 결과 |
|:--|:--|:--|:--|:--|:--|
| M01 | Blocker | hwlib.py:602–606(P1 shots), 700–726; s3_probe.py:258–261; s4d_submit.py:17–18, 237–239; 등록 599행 | PUB별 등록 shots를 한 `sampler.run`으로 제출 | 0.52.0+ 두 SamplerV2 모두 거부(F06) | 0.52.x에서 A, B, P1 제출 불가(QPU 비용 없음). 0.48–0.51은 경고만, 서버 수용은 미확인 |
| M02 | Blocker | hwlib.py:638–650; s3c_calib.py:239–240, 366–368; s4e_fetch.py:66–70; s3_probe.py:160–176 | `usage.quantum_seconds`(초) | 2026-03-15 판에서 삭제, 지금은 `qpu_charge_time_seconds` + status(F12) | 사전 job 항상 DO_NOT_START, U_A 규칙 평가 불가, F9 없음, F12 INCONCLUSIVE |
| M03 | Blocker | hwlib.py:729–750; s2_backend.py:51; s3_probe.py:246–257; s3c_calib.py:340–347, 369–371; s4d_submit.py:230–236 | "remaining"이 든 마지막 수치 = 남은 초 | `usage_remaining_ru`가 뒤에 붙을 수 있음, 시간 필드 향후 삭제(F13, F14) | RU를 초로 읽어 모든 제출 거부, 우회 옵션 없음 |
| M04 | Major | 등록 538, 541, 585–588행; s3c `overrun_margin_s` 5 s; s4e_fetch.py:69–70 | cap 합 = 하드 상한, 초과는 5 s 안 | 취소가 정확하지 않고 집계 누락 가능, 크기 문서 없음(F11) | H4 "하드" 서술이 문서로 뒷받침되지 않음; P2 프로브가 유일한 실측 근거 |
| M05 | Major | hwlib.py:669–686, 711–712; s3_probe.py:92–94; s4e_fetch.py:82–85 | 최상위 SamplerV2 = 서버 쪽 `sampler` 프로그램, `execution_spans`, `circuit_metadata` 되돌림 | 0.52는 Executor 기반 클라이언트 쪽(F05, F18, F19) | 실행 경로가 리허설(Aer)과 다름; 구간 기록 없음; 메타데이터 되돌림은 프로브로만 확인 |
| M06 | Major | s4e_fetch.py:48–52, 72–73; s3c_calib.py:360–365; s3_probe.py:277–282 | 시간 초과 예외 = job 끝남·결과 없음 | 대기 중이면 `RuntimeJobTimeoutError`; cap 초과는 `ERROR`/1305(F21) | 유효한 job을 "결론 없음"으로 버릴 수 있음 |
| M07 | Major | 안내서 169–174행(설치), 196행 | 런타임 버전 미고정, qiskit 2.6.3 충돌 걱정 | 최신 0.52.1, `qiskit>=2.3.0,<3`(F01, F02) | M01 유발; qiskit 충돌 걱정은 근거 없음 |
| M08 | Minor | hwlib.py:654–657 | `job.usage()`는 기록만 | pending 동안 0 반환(F12) | v4.2에서 이 값을 측정값으로 쓰면 0을 "cap 안"으로 오판 |
| M09 | Minor | s2_backend.py:18; 안내서 219행 | 후보 ibm_torino, fez 제공 미확인 | torino 퇴역(2026-04), fez·marrakesh Open Plan(2025-10)(F15) | 후보 목록·안내 문구 정정 |
| M10 | Minor | hwlib.py:741–743 | 한도 = `usage_limit_seconds` | SDK는 limit 또는 `usage_allocation_seconds`(F13) | 배정형 인스턴스에서 계산 누락(M03와 함께 고침) |
| M11 | Minor | 등록 538, 541, 585–589행 | 예산 규칙이 초 단위 사용량에 기댐 | 시간 필드 향후 삭제, RU↔시간 환산 문서 간 충돌(F12, F14) | 등록이 사용할 필드와 그것이 없을 때의 규칙을 정해야 함 |
| M12 | 참고 | s2_backend.py:86–99 | 클라이언트 쪽 cap 설정 가능 여부 = 133/336/프로브 | SDK에 하한 없음 → 클라이언트 쪽 검사는 거의 항상 통과(F11). 30 s 사전 job cap은 목록에 없음(Fable Major 7) | 서버 최솟값은 여전히 제출로만 확인 |
| M13 | 참고 | s4b_prepare.py:11, 31–53 | 네이티브 허용 목록 | Heron target에 `measure_reset`, `reset_2`, `xslow` 등 추가(F20) | 허용 목록이 거부하므로 안전 방향; 번역 플러그인 동작은 미확인 |
| M14 | 참고 | — | — | 드라이 런은 Open Plan에 없음(F15) | 비용 없는 실측 대안이 없다 |

관련 비스크립트 위치(H-D7 (1)의 한국어 안내서 정렬 작업용): 안내서 437행 "`job.metrics()['usage']['quantum_seconds']`(U_A)" ✗(M02), 457행 "U_A 미보고면 133으로 계산"(Fable Major 6과 M02가 겹쳐 항상 이 분기로 감), 428행 job 태그 `r6-campaign-v4`(Fable Nit 15).

## 4. 일치 항목 (변경 불필요)

channel `ibm_quantum_platform`; `save_account` 인자와 `~/.qiskit/qiskit-ibm.json`; `QiskitRuntimeService(name=…)`; `SamplerV2(mode=backend)`가 job 모드; 옵션 이름 `execution.init_qubits`, `execution.rep_delay`, `environment.job_tags`, 최상위 `max_execution_time`, `twirling.enable_gates/enable_measure`, `dynamical_decoupling.enable`; `init_qubits` 의미와 기본값; rep_delay 기본값 사용과 `configuration()` 초 단위; PUB 튜플 `(circuit, None, shots)`; 레지스터 이름별 BitArray와 `get_bitstrings` 교차 확인, `get_counts` 미사용; `status()` 문자열(F12 검사의 "ERROR"가 cap 취소를 잡음); `service.job()`, `RuntimeEncoder`; 동적 회로 제한(한 비트 조건, 중첩·조건 안 측정 없음); Open Plan 10분/28일, session 불가·job 모드 사용; QPY ≥ 13; job 실행 수 한도.

## 5. 하드웨어 전 QPU 없는 적합성 단계(제안; Fable Major 14의 근거 자료)

설치 직후, 계정 호출 전에(사용자가 직접):
1. 버전 기록: `qiskit`, `qiskit-ibm-runtime`, `samplomatic`, `qiskit-mitigation`; `type(SamplerV2).__module__`(서버 쪽 `qiskit_ibm_runtime.sampler`/`server_side.sampler`인지, 클라이언트 쪽 `executor_sampler`인지)을 job 기록에 넣는다.
2. 가짜 백엔드(로컬 모드)로 Job A·B·P1·PRE의 PUB 목록을 `run()`에 넘겨 PUB별 shots 검사(M01)가 통과하는지 본다. 이 검사는 제출 전 클라이언트에서 일어난다(F06). QPU 사용 없음.
3. 모든 cap(133, 336, 30, 20, 10, 3 s)으로 sampler를 만들고 옵션 덤프를 기록한다.
계정 저장 뒤(사용자, 제출 없음):
4. `service.usage()`의 키 이름과 수치(식별자 제외)를 기록해 `usage_remaining_seconds`와 `_ru` 키가 함께 있는지 본다(M03).
5. 첫 QPU job(프로브 P1)이 끝난 뒤 `job.metrics()['usage']`의 키와 `status`를 기록하고, complete가 되는 데 걸린 시간을 잰다(M02; 사전 job보다 먼저).

## 6. 미확인으로 남는 것

- 2026-12 시점 서버가 0.51 클라이언트의 PUB별 shots 제출을 받는지.
- SDK가 보내는 `IBM-API-Version` 값, 그리고 그 판의 metrics 응답에 `quantum_seconds`가 정말 없는지(REST 변경 기록과 SDK 0.48+ 코드가 "없음" 쪽; 직접 응답은 보지 못함).
- Open Plan 인스턴스의 `service.usage()` 실제 키와 값.
- `usage.status`가 complete가 되기까지의 시간.
- `max_execution_time`의 서버 쪽 최솟값, 반올림, 초과량 크기, 동적 회로와의 상호작용.
- BitArray 행이 획득 순서인지.
- 클라이언트 쪽 Sampler 결과의 `circuit_metadata`가 회로 메타데이터를 그대로 되돌리는지.
- ibm_kingston target의 `if_else`(s2 검사로 확인), IBM 번역 플러그인이 새 명령을 넣는지.
- Open Plan에서 batch 모드 허용 여부의 명시 문장.
- samplomatic·qiskit-mitigation이 qiskit 2.6.3과 함께 설치되는지.

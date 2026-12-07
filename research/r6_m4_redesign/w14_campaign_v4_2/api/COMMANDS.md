# PART api — 실행한 명령과 읽은 페이지 (2026-12-07)

모든 명령은 읽기 전용이다. IBM 계정 호출, 제출, 패키지 내려받기·설치, 웹 코드 실행은 없다. Python은 `/Users/topamini/code/양자연구/.venv/bin/python -I`.

## 로컬 명령 (작업 디렉터리 `research/r6_m4_redesign`)

```sh
# 마일스톤·Fable 검토 읽기
head -40 MILESTONE_H.md; sed -n 41,100p MILESTONE_H.md
$PY -I -c "import json; d=json.load(open('verification/fable_egm_v41/egm_v41_raw.json')); ..."   # reviews[2] 출력

# 비교 대상 스크립트 읽기 (w13_campaign_v4_1/package/guide/ref)
grep -n -E "qiskit|Sampler|metrics|usage|..." hwlib.py; sed -n 1,30p / 95,115p / 395,470p / 600,760p hwlib.py
cat -n s2_backend.py s3_probe.py s4e_fetch.py; sed -n 60,140p / 236,250p / 355,380p s3c_calib.py; sed -n 1,250p s4d_submit.py
grep -n ... w10_tools/operator/export_shots.py; grep -n "native" s4b_prepare.py

# 등록의 PUB shots, 사전 job 예산, API 관련 문장
$PY -I -c "import json,collections; c=json.load(open('w13_campaign_v4_1/campaign_v4_1.json')); ..."
grep -n -E "quantum_seconds|one IBM job|..." w13_campaign_v4_1/campaign_v4_1.json
grep -n -E "save_account|channel|pip install|..." w13_campaign_v4_1/package/guide/OPERATOR_GUIDE_KO.md

# 로컬 패키지 버전, transpile 인자, BitArray 메서드, QPY 버전
$PY -I -c "import importlib.metadata as m; ..."          # qiskit 2.6.3, qiskit-aer 0.18.4, numpy 2.4.6, runtime 없음
$PY -I -c "import inspect; from qiskit import transpile; ...; import qiskit.qpy as q; print(q.QPY_VERSION)"   # True, 18

# 납품 QASM(봉인 아님)의 제어 흐름 형태와 큐비트당 가중 명령 수
sed -n 45,60p w8_hdirect/qasm/W894WT.qasm
$PY -I - w8_hdirect/qasm/W894WT.qasm   <<EOF ... (중첩 if, if 안 measure/reset 검사) EOF
$PY -I - w8_hdirect/qasm/*.qasm        <<EOF ... (measure 10, reset 17, cz 5, sx/x 2, rz 1 가중 합) EOF   # 최대 2,610

# 출처 해시, 작업 디렉터리 생성
shasum -a 256 <비교 대상 파일들>; mkdir -p w14_campaign_v4_2/api

# 산출물 검사
$PY -I -c "import json; d=json.load(open('api_facts.json')); ..."   # 사실 24, 불일치 14, 인용 길이 < 15단어
```

## 읽은 페이지 (WebFetch / WebSearch, 모두 2026-12-07)

공식 문서(quantum.cloud.ibm.com):
- /docs/en/api/qiskit-ibm-runtime/release-notes (offset 0, 앞부분 100,000자)
- /docs/en/api/qiskit-ibm-runtime (색인), /qiskit-runtime-service, /executor-sampler-sampler, /executor-sampler-sampler-v2, /server-side-sampler-sampler-v2, /options-models-sampler-options, /options-sampler-options, /options-execution-options-v2, /options-environment-options, /options-models-environment-options, /runtime-job-v2, /ibm-backend (/sampler-v2는 404)
- /docs/en/api/qiskit/qiskit.primitives.BitArray
- /docs/en/api/qiskit-runtime-rest/tags/jobs (앞부분 100,000자), /docs/en/api/qiskit-runtime-rest/changelog
- /docs/en/guides/max-execution-time, /monitor-job, /plans-overview, /migrate-to-resource-units, /execution-modes, /estimate-job-run-time, /latest-updates, /primitive-input-output, /sampler-input-output, /classical-feedforward-and-control-flow, /execute-dynamic-circuits, /processor-types, /qpu-information, /save-credentials, /dynamic-circuits-considerations
- /announcements/en/product-updates/2026-03-16-open-plan-news (404; 날짜는 검색 결과로만)

GitHub(Qiskit/qiskit-ibm-runtime, 읽기만):
- /releases, /releases/tag/0.52.0, /pull/3529
- stable/0.52: `__init__.py`, `pyproject.toml`, `executor_sampler/` 목록, `executor_sampler/sampler.py`, `executor_sampler/prepare.py`(blob, raw), `executor_sampler/utils.py`, `server_side/sampler.py`, `options_models/` 목록, `options_models/environment.py`, `options_models/converters.py`, `models/backend_configuration.py`, `runtime_job_v2.py`, `qiskit_runtime_service.py`(blob, raw offset 40,000), `api/session.py`, `api/client_parameters.py`, `api/rest/runtime.py`
- stable/0.51: `__init__.py`, `sampler.py`; stable/0.45, 0.46, 0.47, 0.48: `base_runtime_job.py`(stable/0.45의 `runtime_job_v2.py`도)

WebSearch(도메인 제한 quantum.cloud.ibm.com, github.com, ibm.com): usage 필드, IBM-API-Version, 런타임 버전 지원 정책, 동적 회로 제한, execution_spans, circuits_metadata, ibm_kingston Open Plan, max_execution_time와 동적 회로.

## 거부된 도구 호출

없음.

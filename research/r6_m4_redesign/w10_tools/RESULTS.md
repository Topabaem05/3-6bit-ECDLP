# R6 / X3 — 캠페인 v4의 분석자·운영자·심판·예산·누설 검사 도구 (`w10_tools/`)

- 작성일: 2026-12-07 · 트랙 R6 "M4 redesign" · 역할 X3 · 마일스톤 M4H(`../MILESTONE_H.md`)의 H2·H4·H6·H8에 쓸 도구
- **시뮬레이션만 했다. IBM에는 아무것도 제출하지 않았다. 자격 증명과 양자 서비스 네트워크 접속을 쓰지 않았다.**
- 다른 트랙 파일은 읽기와 경로 import만 했다. 고친 파일은 없다. X2의 `rule_s_v3.py`와 `prereg_rule_s_v3.json`은 바이트 단위 사본을 `analyst/`에 두었다(sha256 `b1f699dd…2fc9`, `f579e5e8…297d`, 원본과 같음).
- 봉인 대응표: W6b(`w6_ldirect/referee_sealed/`)와 W8(`w8_hdirect/referee_sealed/`)의 대응표를 누설 검사기와 감사의 **입력으로만** 읽었다. 대응표를 어떤 출력에도 옮기지 않았다. 시험용 합성 대응표는 임시 디렉터리의 `referee_sealed/`에만 만들고 실행 뒤 지웠다. 이 디렉터리의 보고서, 로그, results.json에는 파일 ID와 키를 잇는 정보가 없다(자가 누설 검사 0건, §6).
- 법칙은 X1의 v4 법칙이 아니라 **대용 법칙**이다. H-direct / T5 / (4,4)의 W4 정확 dmsim 법칙(`w4_eval/out/s2_noise.npz`)을 썼다. KF는 표적 평균 법칙의 주변분포 곱(곱 법칙)이고, CAL은 비트별 독립 판독 오류다. 모두 SPEC §6·§8의 **가정 잡음 모형**이다.
- 위키와 Hindsight는 과제 지시에 따라 쓰지 않았다.
- 증거 등급: **[실행]** 이 디렉터리의 시험 스크립트 · **[가정]** 잡음·과금 모형 · **[미확인]** 오프라인이라 확인할 수 없는 IBM 동작.

## 0. 요약

| # | 과제 | 결과 | 등급 |
|:--|:--|:--|:--|
| 1 | 분석자 패키지 `analyst/` | `analyze(shot_files, analyst_view_path, campaign_path, prereg_path, out_dir)`. 표준 라이브러리와 numpy만 쓴다. W2 디코더가 필요 없다(고정 N이라 η̂가 필요 없음). 규칙 모듈은 sha256을 먼저 검사한 뒤 실행한다. 판정이 X2 원본 모듈과 같다(표 60개, 연속값 차이 0.0). 고정값 변조 6종을 모두 거부한다. | 실행 |
| 2 | import·open 폐포 감사 | numpy만 있는 격리 인터프리터와 빈 디렉터리에서 실행했다. 불러온 외부 모듈은 numpy뿐이다. 연 파일은 허용 목록 7개, 출력, 표준 라이브러리, numpy뿐이다. 저장소 경로, 봉인 파일, dmsim, scipy, qiskit은 0건이다. 연구용 전체 인터프리터에서도 같고, 약속값(commitment)이 두 환경에서 같다. 허용 목록 `analyst/ALLOWLIST.json`(sha256 `75734108…b457`). | 실행 |
| 3 | 운영자 도구 `export_shots` | 레지스터를 이름으로 읽고, BitArray 행을 정수로 바꾸고, ca·cb를 행 단위로 결합하고, 행 순서를 그대로 둔다. Aer SamplerV2의 if_else 회로에서 모든 샷이 ca == cb로 정렬되고, 내보낸 순서가 Aer가 준 순서와 같다. 실제 H-direct 회로(W4, 무잡음 Aer)로 A → B를 끝까지 돌리면 표적 10개 모두 정답 인증이다. Aer의 shot branching 표본화는 행을 결과별로 묶어서 주고, 순서 가드가 이를 잡아 관문이 STOP한다. **IBM Runtime의 행 순서는 확인하지 못했다.** | 실행 / 미확인 |
| 4 | 심판 도구 `referee/` | KAT 판정, 관문, Job B 무효, 표적 판정, 캠페인 결과(success / failure-false-certification / partial / no-conclusion), 카나리아 재계산, 판정 재실행. 진리표 4개가 모두 맞다. 납품 감사(`circuit_audit.py`)는 회로의 정확한 무잡음 법칙을 자체 분기 시뮬레이터로 계산한다. dmsim과의 차이는 최대 3.9e-16이고, 주입한 컴파일 오류 5종을 모두 잡는다. | 실행 |
| 5 | 예산 도구 `budget/` | 작업 목록 JSON에 대해 일반적으로 동작한다. 허용된 모든 경로에서 상한 합, R5 기준·비관 비용, 샷당 손익분기를 계산한다. v4 골격(cap = 비관 PUB마다 비용 × 1.5)에서 cap은 A 73, B 210, A2 87, B2 296 s이다. 최악 경로 A → A2 → B2의 상한 합은 456 s ≤ 480 s다. 두 번째 시도를 20,480샷 이상으로 하면 480 s를 넘는다. | 산술+가정 |
| 6 | 누설 검사기 `leakscan.py` | 알려진 누설을 모두 잡는다. `campaign_v3.json`의 p_by_key 순서, v_eval2 파일 13개다. 합성 누설 15종을 20/20씩 잡는다. 깨끗한 합성 파일, 이 도구가 만드는 분석자용 파일, 이 디렉터리 자신에서는 0건이다. 새로 찾은 것: `w6_ldirect/RESULTS.md`에 키-ID 쌍 하나가 있다. W8(X1, 작업 중 스냅숏)의 `out/laws_dmsim.npz`, `out/aer_counts.npz`는 ID 이름으로 저장된 법칙이라 키를 복원할 수 있다. W8 `analyst_view.json`은 0건이다. | 실행 |
| 7 | 끝에서 끝까지 오류 주입 | 시나리오 4개 × 오류 23종 × 400회 = 캠페인 36,800회. 정상 경로의 성공률은 4개 시나리오 모두 1.000이다. **두 오류만 거짓 인증을 경보 없이 냈다.** 하나는 표적 하나가 다른 키로 컴파일된 경우이고, 다른 하나는 메타데이터 없이 표적 PUB 결과의 짝이 바뀐 경우다(각 1,600/1,600, 심판만 개봉 때 발견). 납품 감사와 메타데이터 ID 검사를 넣으면 두 오류 모두 1,600/1,600 결론 없음으로 끝난다. 나머지 21종에서 거짓 인증은 0이다. | 실행 |

## 1. 분석자 패키지 (`analyst/`, 시험 `tests/t1_analyst_unit.py`)

- 파일: `analyst.py`(sha256 `08e870bb…f191`), `rule_s_v3.py`와 `prereg_rule_s_v3.json`(X2 사본), `ALLOWLIST.json`.
- 불러올 때 검사하는 것(하나라도 다르면 분석을 거부한다):
  - 캠페인 파일 sha256(호출자가 기대값을 주면)
  - 분석자 보기(analyst view) sha256 = 캠페인에 고정된 값
  - analyst.py 자신의 sha256 = 캠페인에 고정된 값
  - 규칙 모듈 sha256 = `b1f699dd…`(실행 전에 검사하고, 검사한 바이트를 그대로 실행)
  - prereg sha256 = `f579e5e8…`
  - 기하 (4, 4), r = 11
  - 분석자 보기의 역할 = 캠페인 PUB의 역할
- job 처리: 등록되지 않은 ID, 중복 ID, 빠진 PUB, 샷 수가 등록과 다른 PUB가 하나라도 있으면 job은 INCOMPLETE다. 그 job에서는 어떤 인증도 나오지 않는다(끊긴 job은 결론 없음, THEOREM_v4 §3 보충).
- 표마다: 규칙 S v3(`decide_batch`) + 등록된 순서 가드(경보는 인증을 막기만 함). CAL 표는 카나리아(최빈 셀 = 패턴 셀)와 첫 사이클 e01/e10(Wilson 구간)을 낸다. KF는 세 경우에 경보다. 규칙 S가 키를 인증할 때, 독립성 e-값이 1/α2 이상일 때, 순서 가드가 울릴 때다.
- 출력 `decode_<job>.json`에 표별 판정, 보정, job 플래그, `commitment_sha256`이 들어간다. 약속값은 심판이 봉인을 열기 전에 공개한다.

| 시험 | 결과 |
|:--|:--|
| X2 원본 `rule_s_v3.py`와 비교 (3개 설정 × 키 10 × N 2개 = 표 60개) | 판정 60/60 같음, log E_I·쌍 여유 차이 0.0 |
| 고정값 변조 6종 (보기, prereg, 규칙 모듈, analyst.py 고정값, 캠페인 기대 sha, 다른 규칙 고정) | 6/6 거부 |
| 형식 오류 (등록 안 된 job, 기하, 셀 sha 불일치) | 3/3 거부 |
| 미지 ID, 중복 ID, 빠진 PUB, 짧은 PUB | 4/4 INCOMPLETE, 인증 0 |
| 약속값 | 같은 입력에서 같고, 판정 하나가 바뀌면 달라짐 |
| 순서 가드 거짓 경보 (독립동일, N = 8,192) | 표적 0/600, KF 0/180, CAL 0/180 |
| 순서 가드 검출 | 전체 정렬, u 정렬, 블록 16·64·512 정렬은 검출. **블록 4 정렬은 표 하나에서는 검출 못 함**(§7 참조) |
| 카나리아 | 전치, 레지스터별 역순, 결합 문자열 역순, 한 레지스터 역순: CALA·CALB 8/8 검출. 정상 데이터는 판독 오류 0.2까지 통과 |

## 2. import·open 폐포 감사 (`tests/t2_closure_audit.py`)

절차:
1. pip 없는 새 venv를 만들고, numpy만 별도 디렉터리의 심볼릭 링크로 넣었다. 그 인터프리터에서 numpy는 import되고, scipy, qiskit, qiskit-aer는 import되지 않는다.
2. 빈 디렉터리에 허용 목록 파일 7개만 복사했다: analyst.py, rule_s_v3.py, prereg, analyst_view.json, campaign 파일, 샷 파일 2개. 봉인 대응표는 다른 임시 디렉터리에 두었다.
3. `python -I -B`로 실행했다. `sys.addaudithook`(import, open, compile, exec, listdir, scandir, glob, subprocess, socket 등)과 `sys.setprofile`(실행된 코드 파일)로 기록했다.

| 항목 | numpy만 있는 인터프리터 | 연구용 전체 인터프리터 |
|:--|:--|:--|
| 실제로 불러온 외부 모듈 | numpy | numpy |
| 연 파일 | 허용 목록 7개, 출력 decode 2개, 표준 라이브러리 29, numpy 82 | 같음(표준 라이브러리 28) |
| 위반 (허용 밖 파일, 저장소 경로, referee_sealed, 네트워크·프로세스) | 0 | 0 |
| 금지 모듈 (qiskit, scipy, dmsim, decoder, w7lib, rule_s v2, referee 등) | 0 | 0 |
| 실행된 코드 파일 | analyst.py, rule_s_v3.py, 표준 라이브러리, numpy | 같음 |
| 실패한 import 시도 (불러오지 않음) | `org.python.core`(표준 라이브러리 copy의 Jython 탐색), `numpy._distributor_init_local`(numpy의 선택적 훅) | 같음 |
| 약속값 | 두 환경에서 같음 | |

- 분석자 디렉터리 안에서 `__pycache__/analyst.cpython-311.pyc`를 여는 시도가 1회 있었다(`-B`라 쓰지 않고, 파일이 없어 실패). 위반으로 세지 않았다.
- 같은 데이터로 심판을 돌리면 success(정답 10, 거짓 0)다.
- 한계: 감사 훅은 파이썬 수준 이벤트만 본다. numpy 확장 모듈의 C 수준 동적 링크는 import 이벤트로만 보인다.

## 3. 운영자 도구 (`operator/export_shots.py`, 시험 `tests/t3_operator_aer.py`)

- `prepare_pubs(campaign, job, circuits_by_id)`: 등록 순서의 PUB 목록을 만들고, 회로마다 메타데이터 `{"id": ID}`를 붙인다.
- `export_shots(result, ids, path, job, campaign_path, require_metadata_id=True)`: 레지스터를 이름으로 읽는다. 행 정수를 `get_bitstrings()`와 대조한다. ca·cb를 행 단위로 결합한다(x = 16u + v). 행 순서를 바꾸지 않는다. base64와 sha256을 쓴다. `get_counts()`는 쓰지 않는다.
- 거부하는 경우: 레지스터 이름 없음, 비트 폭 다름, 0차원이 아닌 PUB, ca·cb 샷 수 다름, 등록 순서와 다른 ID 목록, 회로 메타데이터 ID가 기대 ID와 다름(결과 짝 바뀜), 메타데이터를 요구했는데 없음.

| 시험 (Aer SamplerV2, qiskit-aer 0.18.4) | 결과 |
|:--|:--|
| (a) 반복 측정 회로, if_else 피드포워드 회로 (각 8,192샷) | 모든 샷에서 ca == cb, 내보낸 순서 = Aer 순서, 메타데이터 ID 확인, 순서 가드 경보 없음 |
| (b) 실제 H-direct 회로(W4 qasm3, 무잡음) 합성 캠페인 A → B | success, 정답 10, 거짓 0, 카나리아 정상, KF 경보 없음 |
| (c) shot branching 표본화 + 탈분극 잡음 | Aer가 행을 결과별로 묶어서 준다. 내보내기는 그 순서를 그대로 둔다. 순서 가드가 표 5개 중 3개(KAT 2, KF)를 잡아 관문 STOP, 인증 0 |
| (d) `BitArray.from_counts`로 다시 만든 행 | 순서 가드가 잡음 |
| (e) 거부 6종 | 6/6 |

- (b)의 KF는 제어 큐비트 연산만 남긴 시험용 회로다(시간 맞춤 아님).
- **미확인:** IBM Runtime SamplerV2가 행을 획득 순서로 주는지, 그리고 `PubResult.metadata["circuit_metadata"]`를 돌려주는지는 오프라인이라 확인하지 못했다. 메타데이터가 오지 않으면 PUB와 ID의 짝은 제출 순서에만 기댄다. 그때 표적끼리 짝이 바뀌면 심판 개봉 전에는 잡을 수 없다(§7).

## 4. 심판 도구 (`referee/referee.py`, `referee/circuit_audit.py`, 시험 `tests/t4_referee_budget.py`, `tests/t7_circuit_audit.py`)

- 관문(고정 N v4, SPEC_v4 §3) STOP 조건: job 불완전, 카나리아 실패(분석자 값 또는 심판 재계산), SWAP_ALARM, PIPELINE_ERROR, KF 없음 또는 경보, 관문 job의 순서 가드 경보. KAT 둘 다 PASS면 RUN_B다. 경보 없이 KAT 미인증이면, 두 번째 시도가 등록되어 있으면 RUN_SECOND_ATTEMPT, 아니면 STOP이다.
  - "관문 job에서 순서 가드가 하나라도 울리면 STOP"은 이 트랙이 넣은 규칙이다. 막기만 하므로 타당성(THEOREM_v4 명제 2)에 영향이 없다. 캠페인 등록에서 확정해야 한다.
- Job B 무효: job 불완전, 카나리아 실패, 복제 KAT의 틀린 키 인증, KF 복제 경보, 표적이 아닌 PUB의 순서 가드. 복제 KAT 미인증은 경고만 한다.
- 캠페인 결과 분류:
  - success: 유효한 job에서 표적 모두 정답, 거짓 인증 0.
  - failure-false-certification: 유효한 job에서 거짓 인증 1개 이상.
  - partial: 유효한 job에서 1–9개 정답, 거짓 인증 0.
  - no-conclusion: 관문 STOP, Job B 무효, job 없음이나 끊김, 내보내기 거부, 유효하지만 인증 0.
  - 무효 job 안의 거짓 인증은 주장이 아니다. 그래서 `n_false_reported` = 0이고, 투명성을 위해 `n_false_raw`로 따로 보고한다.

| 시험 | 결과 |
|:--|:--|
| KAT 판정 (k = 1..10 × 인증 키 0..10) | 110/110 맞음 |
| 관문 진리표 11경우, 무효 진리표 8경우, 결과 분류 6경우, 경로 따라가기 5경우 | 모두 기대값과 같음 |
| 카나리아 재계산 (샷 파일에서 독립 계산) | 정상 통과, 전치 검출 |
| 판정 재실행 (심판이 고정 규칙을 다시 돌림) | 정상 차이 0, 변조한 decode 1건 검출 |

납품 감사 (`circuit_audit.py`, 제출 전에 실행):
- 회로 OpenQASM 3 파일의 정확한 무잡음 기록 법칙을 자체 분기 시뮬레이터로 계산한다. qiskit은 텍스트 파싱에만 쓴다. 봉인 키의 이상 법칙과의 TVD > 1e-9이면 CIRCUIT_KEY_MISMATCH다. KF는 곱 법칙이어야 한다.
- 이 모듈은 회로에서 키를 구하므로 **심판 전용**이다. 분석자 허용 목록에 없다.

| 시험 (W4 H-direct / T5 / (4,4) 회로) | 결과 |
|:--|:--|
| 자체 시뮬레이터 vs R1 dmsim (키 10개) | 최대 \|ΔP\| 3.9e-16 |
| 자기 키 TVD / 다른 키 TVD 최소 | 1.8e-15 / 0.714 |
| 합성 캠페인 정상 납품 (13개, KF 시험용 회로 포함) | 모두 일치, KF 곱 법칙 TVD 1.5e-15 |
| 표적 하나를 다른 키로 컴파일 | 경보 |
| b-단계 하나를 다른 키 회로의 것으로 바꿈 | 경보 |
| a1 단계에 a2 단계 상수를 씀 | 경보 |
| KAT 하나가 G↔Q 교환 회로 | 경보 |
| KF 자리에 표적 회로 | 경보 |

- 관찰: H-direct의 a1–a3 단계 연산은 키 10개 회로에서 텍스트가 같다(G에만 의존). 그래서 "다른 키 회로의 a-단계로 바꾸기"는 오류가 아니다. a-단계 오류는 같은 회로 안의 상수 바꾸기로 주입했다.

## 5. 예산 도구 (`budget/budget.py`, 시험 `tests/t4_referee_budget.py`)

- 모형 R5(SPEC §6, 가정): 사용량 = sub-job 수 × 오버헤드 + Σ 샷 × (rep_delay + 회로 길이). 기준 2 s·250 µs, 비관 5 s·500 µs. H-direct 길이 42.7 / 86.2 µs(표적, KAT, KF; KF는 시간 맞춤이라 가정), CAL 10.0 / 29.2 µs.
- 손으로 계산한 작은 캠페인에서 job 비용, 상한 합, 손익분기, 순차 cap이 모두 맞았다.
- v4 골격(SPEC_v4 §3: A = KAT 2 + CAL 2 + KF, 각 8,192; B = 표적 10 + KAT 2 × 8,192, CAL 2 × 2,048, KF 8,192; 선택 두 번째 시도 A2·B2). cap = ceil(1.5 × 비관 PUB마다 비용):

| 변형 | cap (s) | 상한 합 최악 경로 | ≤ 480 s |
|:--|:--|--:|:--|
| 주 설계 (B에 KF 복제, 두 번째 시도 16,384) | A 73, B 210, A2 87, B2 296 | A → A2 → B2: 456 | 예 |
| KF 복제 없음, 두 번째 시도 16,384 | A 73, B 195, A2 87, B2 282 | 442 | 예 |
| 두 번째 시도 없음 | A 73, B 210 | A → B: 283 | 예 |
| 두 번째 시도 24,576 | A2 101, B2 383 | 557 | 아니오 |
| 두 번째 시도 32,768 | A2 116, B2 469 | 658 | 아니오 |

- 주 설계의 경로별 상한 합: A 73, A → A2 160, A → B 283, A → A2 → B2 456 s. 격자 {16,384, 20,480, 24,576, 28,672, 32,768, 40,960} 중 480 s 안에 드는 두 번째 시도는 16,384뿐이다.
- 예상 비용 A → B: 기준 job당 47.7, 기준 PUB마다 83.7, 비관 job당 97.7, 비관 PUB마다 187.7 s. 최악 경로 A → A2 → B2: 94.7 / 138.7 / 193.0 / 303.0 s. 모든 job에서 cap이 네 변형의 예상 비용을 덮는다.
- 샷 수: A 40,960, B 110,592, A2 57,344, B2 208,896.
- **샷당 손익분기** (실제 샷당 비용이 이 값을 넘으면):
  - job이 자기 cap에 걸려 끊긴다(결론 없음, 예산은 지켜짐). 비관 오버헤드, PUB마다 기준으로 A 1.17, B 1.22, A2 1.08, B2 1.06 ms/샷이다.
  - 최악 경로의 예상 비용이 480 s에 닿는다. 네 변형에서 1.16–1.54 ms/샷이다.
  - R5는 패키지 job의 샷당 비용을 1.03–1.28 ms로 기록했다(출처 미상). 이 값이 맞으면 1.5배 cap은 B·B2를 끊을 수 있다. 그 결과는 결론 없음이고, 예산 초과는 아니다.
  - 대안: 두 번째 시도를 빼면 B cap을 480 − 73 = 407 s까지 올릴 수 있다. 그때 B의 손익분기는 (407 − 15 × 5) / 110,592 = 3.00 ms/샷이다. 두 번째 시도와 cap 여유 중 무엇을 택할지는 캠페인 등록(X4)이 정해야 한다.
- `next_job_cap(campaign, job, spent, margin)`은 실제 사용량으로 다음 job의 cap을 낮춘다(탐침은 cap을 낮출 수만 있음). 예: A 뒤 사용량이 12–73 s이면 B 210 s, A2 87 s가 그대로 유지된다.
- **미확인:** IBM `max_execution_time`의 최솟값, 정수 초 반올림, 동적 회로의 실제 과금. 최솟값이 수백 초라면 job별 하드 상한 방식 자체가 480 s 안에 들지 않는다.

## 6. 누설 검사기 (`leakscan.py`, 시험 `tests/t5_leakscan.py`)

- 입력: 봉인 대응표(경로 인자)와 파일·디렉터리 목록. 출력: 파일 경로, 누설 유형, 숫자를 가린 문맥만 낸다. ID, 키, 대응을 출력하지 않는다. `referee_sealed/`, `referee_sim/`은 건너뛴다.
- 유형: json_pair(ID 객체나 레코드의 필드 = 키, k⁻¹, 11 − k, [d]G, 그 사전순 라벨), json_reverse_pair, sealed_attribute(CZ 수, CZ 깊이, 배치, 회로 sha256 등), decodable_data(ID별 256셀 분포나 개수, npz 포함 — 이상 법칙 최대우도 키 = 진짜 키), key_order_follows_id_order(파일 ID 순서로 쓴 키별 구조), ids_in_key_order, text_pair(일관된 "ID 구분자 숫자" 문맥), text_point, table_column, text_pair_single_review(강한 구문의 단일 쌍; 우연 확률 1/10이라 사람 확인용).
- 우연 일치를 막는 문턱: ID당 우연 확률 1/10의 이항 꼬리를 쓴다. 강한 구문(→, key, 키, k=, d=)은 ID 2개면 충분하다.

| 시험 | 결과 |
|:--|:--|
| `w7_campaign/campaign_v3.json` (W6b 대응표) | **p_by_key 키 순서 = 정렬된 파일 ID 순서**(key_order_follows_id_order). ID별 qasm sha256도 sealed_attribute로 잡힘 |
| `verification/v_eval2` | 13개 파일 검출: VERIFICATION.md(ID→키, ID별 CZ, 키 순서 줄), results.json, logs, out/*.json, out/e4_laws.npz(ID 이름 법칙) 등 |
| 합성 누설 15종 × 무작위 대응표 20개 | 15종 모두 20/20 검출 |
| 깨끗한 합성 파일 60개 (키 순서 정렬 표, 합산값, 키 없는 ID별 판정, 무작위 숫자) | 0건 |
| 이 도구의 고정 장치가 만든 분석자용 파일(보기, 캠페인) × 20 | 0건 |
| `goldfish_review_report.md` | 대응은 가려져 있다([생략]). 단일 키-ID 쌍 1개가 남아 있음(text_pair_single_review) |
| 자가 검사: `w10_tools/` 전체 (W6b·W8 대응표) | 0건 / 0건 |

참고 검사(판정 아님):
- r6_m4_redesign 전체(W6b 대응표, 파일 2,419개): 37개 파일에서 102건. 디렉터리별로 verification 20, w6_ldirect 9, w7_campaign 7, 최상위 1(goldfish 보고서)이다. `REPORT_M4_재설계.md`는 0건이다. 목록은 results.json `t5_leakscan.informational`에 있다.
  - **새로 찾은 것:** `w6_ldirect/RESULTS.md`에 "ID; k = 숫자" 형식의 단일 키-ID 쌍이 하나 있다.
- W8(X1, 작업 중 스냅숏, W8 대응표):
  - `w8_hdirect/out/laws_dmsim.npz`, `w8_hdirect/out/aer_counts.npz`는 ID 이름으로 저장된 법칙·개수라 키를 복원할 수 있다(decodable_data 10건). 봉인 디렉터리로 옮기거나 키·역할로 색인해야 한다(H2).
  - `w8_hdirect/qasm/manifest.json`의 ID별 qasm sha256(sealed_attribute 3건)은 운영자 쪽 파일이라 분석자에게 주지 않으면 된다.
  - `w8_hdirect/analyst_view.json`은 0건이다.
- 등록 파일 권고: 분석자가 보는 campaign_v4.json에 ID별 회로 sha256을 쓰면 회로 파일과 함께 키가 드러난다. 회로 묶음은 운영자 쪽(예: `qasm/manifest.json`의 sha256 하나)으로 고정하는 것이 좋다.

## 7. 끝에서 끝까지 오류 주입 (`tests/t6_e2e.py`)

시행마다 합성 v4 캠페인의 등록 job 그래프(A → B, 또는 A → A2 → B2)를 끝까지 돈다. 각 job은 대용 법칙에서 샷을 뽑는다 → qiskit `SamplerPubResult`(BitArray) → `export_shots` → `analyze` → 심판 순서다. 시나리오 4개 × 오류 23종 × 400회 = 36,800회, 6 프로세스로 451 s.

| 오류 | K-median | K-good | K-layered | K-mcm5 | 막은 장치 |
|:--|:--|:--|:--|:--|:--|
| 없음 (정상) | 성공 400 | 성공 400 | 성공 400 | 성공 400 | — |
| 행 전체 정렬 / u 정렬 / 블록 16 정렬 | 결론 없음 400 | 400 | 400 | 400 | 순서 가드 |
| 블록 4 정렬 | 성공 8, 부분 70, 없음 322 | 3 / 52 / 345 | 6 / 87 / 307 | 4 / 92 / 304 | 순서 가드(KF·CAL 표에서 약 절반), 나머지는 검정력 손실. 거짓 0 |
| ca↔cb 전치, 레지스터별 역순, 결합 문자열 역순, 한 레지스터 역순 | 결론 없음 400 | 400 | 400 | 400 | 카나리아(+ SWAP_ALARM) |
| 행 어긋남 (cb 한 칸 밀림) | 결론 없음 400 | 400 | 400 | 400 | KAT 미인증 → A2 → STOP |
| G↔Q 교환, b-위상 부호 오류 | 결론 없음 400 | 400 | 400 | 400 | SWAP_ALARM / PIPELINE_ERROR |
| **표적 하나 다른 키 컴파일 (감사 없음)** | **거짓 인증 400** | **400** | **400** | **400** | 없음. 심판만 개봉 때 발견 |
| 같은 오류 + 제출 전 납품 감사 | 결론 없음 400 | 400 | 400 | 400 | CIRCUIT_KEY_MISMATCH (§4) |
| 표적 PUB 결과 짝 바뀜, 메타데이터 있음 | 결론 없음 400 | 400 | 400 | 400 | 내보내기 거부 |
| **같은 오류, 메타데이터 없음** | **거짓 인증 400** | **400** | **400** | **400** | 없음. 심판만 개봉 때 발견 |
| 표적 PUB 하나 잘림 | 결론 없음 400 | 400 | 400 | 400 | INCOMPLETE → 무효 |
| KF u–v 의존, KF 자리에 표적 회로 | 결론 없음 400 | 400 | 400 | 400 | KF 경보 |
| 전치·결합 역순·행 정렬·G↔Q 교환이 B에서만 | 결론 없음 400 | 400 | 400 | 400 | B 카나리아, 복제 KAT, 가드 → 무효 |

- **경보 없는 거짓 인증(failure-false-certification)은 위 두 오류에서만 나왔다.** 나머지 21종 × 4개 시나리오 × 400회 = 33,600회에서는 0이다.
- 두 음성 결과의 의미:
  - 키 2·3 KAT를 그대로 두고 표적만 바꾸는 오류는 KAT 관문과 카나리아로 잡을 수 없다(REPORT §7.2 항목 5와 같음). 규칙 S는 회로가 실제로 구현한 키를 맞게 인증한다. 그래서 막는 방법은 데이터 밖의 장치뿐이다.
  - 필수 장치 1: 제출 전 심판의 납품 감사(H1 검증과 같은 계산). 제출용 ISA(트랜스파일) 회로도 같은 방식으로 감사하는 것을 권한다(이 트랙은 ISA 회로로 시험하지 않았다).
  - 필수 장치 2: 회로 메타데이터 ID와 `require_metadata_id=True` 내보내기. IBM Runtime이 메타데이터를 돌려주는지는 미확인이다.
- 블록 4 정렬은 분할(t mod 8 < 2)을 결과에 의존하게 만든다. 그래도 1,600회에서 거짓 인증 0, 원시 거짓 인증 0이었다. 증명은 없다(정리 3의 전제 밖).
- 이 표는 도구와 절차의 오류 처리 시험이다. H3의 성능 수치(시나리오마다 10⁴회 이상, X1 법칙)가 아니다.

## 8. 다른 트랙에 넘길 것

- **캠페인 등록(campaign_v4.json 작성자):**
  - `API.md` §1의 형식을 따른다. 다른 형식이면 변환기가 필요하다.
  - 고정할 것: analyst.py sha256, analyst_view.json sha256, rule_s_v3.py `b1f699dd…`, prereg `f579e5e8…`, `ALLOWLIST.json` sha256.
  - 분석자가 보는 등록 파일에 ID별 회로 sha256을 쓰지 않는다. 회로는 운영자 쪽 묶음 해시로 고정한다.
  - 관문 규칙에 "관문 job의 순서 가드 경보 → STOP"을 넣을지 확정한다.
  - 두 번째 시도는 cap 1.5배 기준으로 N2 ≤ 16,384여야 480 s 안에 든다. 아니면 두 번째 시도를 빼고 cap 여유를 늘린다(§5).
  - 운영 절차에 `prepare_pubs` + `require_metadata_id=True`와 제출 전 납품 감사를 필수로 넣는다.
- **X1:** `w8_hdirect/out/laws_dmsim.npz`, `out/aer_counts.npz`는 ID 이름이라 키를 복원할 수 있다. 봉인 디렉터리로 옮기거나 키·역할로 색인한다. `qasm/manifest.json`은 분석자에게 주지 않는다.
- **독립 검증자:** 이 도구들은 생산자 코드다. H6·H8 판정에는 검증자가 자기 코드로 다시 시험해야 한다.

## 9. 확인하지 않은 것과 한계

1. 법칙이 대용 법칙이다(W4 H-direct 회로, KF는 곱 법칙 대용, CAL은 비트별 독립 오류). X1의 v4 회로·KF 법칙으로 다시 돌려야 한다. 도구 코드는 법칙과 무관하다.
2. IBM Runtime의 행 순서, `circuit_metadata` 반환, `max_execution_time`의 최솟값과 반올림, 실제 과금은 오프라인이라 확인하지 못했다.
3. 누설 검사기는 휴리스틱이다. 알려진 변환(키, k⁻¹, 11 − k, [d]G, 라벨)과 봉인 파일에 있는 ID별 속성만 비교한다. 임의의 일대일 변환이나 봉인 파일에 없는 키 의존 속성(예: ID별 회로 길이)은 잡지 못한다. 단일 쌍은 강한 구문일 때만 "확인 필요"로 낸다. npz, JSON, 텍스트 밖의 형식(PDF, 이미지, pickle)은 읽지 않는다.
4. 순서 가드는 블록 4 정렬 같은 미묘한 순서를 표 하나에서는 잡지 못한다(§1, §7).
5. 폐포 감사는 파이썬 수준 감사 이벤트만 본다. 실행 환경은 numpy 2.4.6, Python 3.11.16 하나다.
6. 1e-7 수준의 거짓 인증률은 몬테카를로로 볼 수 없다. 이 트랙의 수치는 도구 동작 시험이고, 상한은 THEOREM_v4의 증명에 기댄다.
7. 납품 감사는 파일로 된 회로를 검사한다. 제출 직전 ISA 회로의 감사는 시험하지 않았다.
8. 시험과 도구는 같은 모델의 에이전트가 썼다. 사람 검토가 없다.

## 10. 재현 명령

```
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w10_tools
P=/Users/topamini/code/양자연구/.venv/bin/python; export TMPDIR=<스크래치 디렉터리>
OMP_NUM_THREADS=2 $P -I tests/t1_analyst_unit.py      # 분석자 단위 시험 (~2 s)
OMP_NUM_THREADS=2 $P -I tests/t2_closure_audit.py     # 폐포 감사, analyst/ALLOWLIST.json 다시 씀 (~2 s)
OMP_NUM_THREADS=4 $P -I tests/t3_operator_aer.py      # Aer 내보내기 (~40 s)
OMP_NUM_THREADS=2 $P -I tests/t4_referee_budget.py    # 심판·예산, out/v4_skeleton_campaign.json (~1 s)
OMP_NUM_THREADS=2 $P -I tests/t7_circuit_audit.py     # 납품 감사 (~2.5 min)
OMP_NUM_THREADS=2 $P -I tests/t5_leakscan.py          # 누설 검사기 (~20 s)
OMP_NUM_THREADS=1 $P -I tests/t6_e2e.py 400 6         # 오류 주입 36,800회, t7 결과 필요 (~8 min, 6 프로세스)
$P -I s9_results.py                                   # results.json + 자가 누설 검사
$P -I budget/budget.py out/v4_skeleton_campaign.json  # 예산 표
$P -I leakscan.py --sealed <봉인 대응표> --rel-to <기준 디렉터리> <경로...>
```

- 시드는 태그 문자열의 sha256에서 만든다(`w10lib.seed_of`). 합성 ID와 대응표는 실행마다 임시 디렉터리에 만들고 지운다.
- 로그: `logs/*.log`. 집계 출력: `out/*.json`. 15분을 넘은 계산은 없다(가장 긴 것은 t6의 451 s).

## 11. 파일

- `analyst/analyst.py`, `analyst/rule_s_v3.py`, `analyst/prereg_rule_s_v3.json`, `analyst/ALLOWLIST.json` — 분석자 패키지
- `operator/export_shots.py` — 운영자 내보내기(`prepare_pubs`, `export_shots`)
- `referee/referee.py`, `referee/circuit_audit.py` — 심판 판정과 납품 감사(심판 전용)
- `budget/budget.py` — 예산 도구
- `leakscan.py` — 누설 검사기
- `w10lib.py` — 시험용 고정 장치(분석자 패키지 아님)
- `tests/t1`–`t7` — 시험, `s9_results.py` — results.json 조립
- `API.md` — 형식과 함수(영문), `results.json` — 기계 판독용 요약, `out/`, `logs/`

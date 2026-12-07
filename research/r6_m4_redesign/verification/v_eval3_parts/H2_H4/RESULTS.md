# V-eval3 / 파트 H2_H4 — 마일스톤 M4H 기준 H2(등록)·H4(하드 예산) 독립 검증

- 작성일: 2026-12-07 · 역할: 독립 검증자(V-eval3의 한 파트) · 디렉터리: `research/r6_m4_redesign/verification/v_eval3_parts/H2_H4/`
- 대상: X4 `w11_campaign_v4/campaign_v4.json`(동결 등록), X2 `w9_rules3/prereg_rule_s_v3.json`·`rule_s_v3.py`, X3 `w10_tools`(analyst, referee, budget, export_shots, circuit_audit, leakscan), X1 `w8_hdirect`(납품 회로, manifest), X4 `referee_v4.py`(rev 1에서 추가).
- 코드는 모두 이 디렉터리에서 새로 썼습니다. 생산자 모듈은 시험 대상(변조 시험)과 나란히 비교(budget.py)할 때만 불러왔습니다. 다른 트랙의 파일은 고치지 않았습니다.
- 봉인 파일은 마지막 심판 비교(`h2_referee_compare.py`)에서 한 번만 읽었고, 결과는 합계로만 적었습니다. 누설 검사에 쓴 "참값"(파일 ID와 키의 관계)은 납품 QASM의 자체 무잡음 시뮬레이션으로 메모리 안에서만 만들었습니다. 이 디렉터리의 어떤 파일에도 ID와 키의 대응, 또는 ID 순서로 쓴 키별 자료가 없습니다(자체 누설 검사로 확인).
- 시뮬레이션만 했습니다. IBM에는 아무것도 보내지 않았고 자격 증명을 쓰지 않았습니다. 예산 수치는 R5 모형(SPEC §6)의 **가정**입니다.
- 위키(llm-wiki/Hindsight)는 사용할 수 없었습니다(과제 지시). 조회와 기록 없이 진행했습니다.

## 0. 판정

| 기준 | 판정 | 판정을 정한 수치 |
|:--|:--|:--|
| **H2** 등록 | **MET**(주의 사항 있음, §5의 1·2번) | sha256 고정값 확인: rev 0은 52/52, rev 1(현재)은 53/53이 일치합니다(판정 경로 고정값 35/35, 36/36). 내장 상수 3/3도 일치합니다. 변조 시험 22/22가 기대대로 나왔습니다. 고정된 파일, 분석자 보기, 규칙 모듈, 사전 등록, 샷 데이터의 변조는 불러올 때 모두 거부됐습니다. 순서 가드, 샷 수, 보정 패턴, 작업 그래프, 엄격 복제 규칙 상수는 등록 파일에서 읽습니다. 자체 누설 검사는 파일 3,089개를 봤고, 분석자에게 보이는 파일 8개와 공개 파일 2,461개에서 LEAK 0건, REVIEW 0건입니다. 대조 시험은 양성 15/15를 검출했고, 음성 6/6은 깨끗했습니다. |
| **H4** 하드 예산 | **MET** | 허용 경로 2개([A], [A→B]). 상한 합은 133 s와 469 s이고, 둘 다 480 s 이하입니다. R5 예상 비용의 최대값(비관, PUB마다)은 A 60.24 s(상한 133 s), B 151.76 s(상한 336 s), 경로 최대 212.0 s입니다. 손익분기 샷당 비용은 job 기준 최소 2.175 ms/샷이고, 모형의 비관 샷당 비용은 0.586 ms입니다. 이동 상한 규칙의 최악 총합은 474 s입니다. 상한에 걸려 끊긴 job은 결론 없음으로 끝납니다(시험 3/3). |

- campaign_v4.json sha256: 작업 시작 시 `a3252589b412947c14eb1d624a4f99db7285000b29f1a44564991358e27a18d2`(rev 0), 작업 끝 `6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a`(rev 1). X4가 13:45에 등록을 개정했습니다(§5의 1번). 두 판을 모두 검증했고, 판정은 두 판에서 같습니다. job, 샷, 상한, 예산 블록은 두 판이 같습니다.
- 이 판정은 가정 잡음·과금 모형 안의 결론입니다. 플랫폼이 max_execution_time을 지킨다는 것은 확인하지 않은 가정입니다.

## 1. 방법과 독립성

| 구성 요소 | 이 파트의 코드 | 생산자 코드의 쓰임 |
|:--|:--|:--|
| sha256 확인 | `h2_pins.py`: 바이트 해시, 사전 등록 `rule` 객체의 정준 JSON 해시(sort_keys, `(",", ":")`), ast로 읽은 내장 상수 | 없음(생산자 모듈을 import하지 않음) |
| 변조 시험 | `h2_tamper.py`: 허용 목록 파일만 든 임시 디렉터리, 자체 샷 파일 작성기(API.md §3 형식), 가짜 키(메모리 안 난수) | analyst.py, referee.py, referee_v4.py는 **시험 대상**으로만 실행 |
| 누설 검사 | `h2_leak.py`: 자체 QASM 해석기와 분기 상태벡터 시뮬레이터(`h24lib.py`)로 참값을 메모리에서 계산. JSON 구조·텍스트·표·순서·npz 이름을 검사 | 없음. 생산자 leakscan.py는 실행하지 않음 |
| 누설 검사 대조 | `h2_leak_controls.py`: 가짜 ID와 가짜 키로 만든 누설 파일(임시)과 깨끗한 파일 | 없음 |
| 예산 | `h4_budget.py`: 자체 경로 도출, 자체 R5, CAL 길이 자체 추정 | budget.py는 나란히 비교만 |
| 최종 심판 비교 | `h2_referee_compare.py`: 자체 참값 vs 봉인 manifest(합계만) | 없음 |

- 자체 시뮬레이터 확인: E(F_7): y² = x³ + 2x + 6, G = (1,3)의 위수는 11입니다. 납품 13개 파일 중 키 회로 12개는 자체 Fejér 법칙과의 TVD가 최대 1.5e-15이고, 두 번째로 가까운 키와는 0.714 이상 떨어져 있습니다. KF는 곱 법칙과의 TVD가 5.4e-16입니다. CALA·CALB·CALC·CALD의 무잡음 기록은 패턴 칸(43, 212, 141, 78)과 확률 1로 같습니다. 자체 이상 법칙과 rule_s_v3.ideal_joint의 차이는 1.4e-17입니다(비교용).
- 최종 심판 비교: 키 13/13, 역할 13/13이 봉인 manifest와 일치합니다. 표적은 키 1..10을 덮고, KAT 키 집합은 {2, 3}으로 등록과 같습니다.

## 2. H2 — 등록

### 2.1 sha256 고정값 (`h2_pins.py`, `out/h2_pins_rev0.json`, `out/h2_pins_current.json`)

| 묶음 | rev 0 | rev 1(현재) | 내용 |
|:--|--:|--:|:--|
| 등록 파일 vs 공개 sha256 | 1/1 | 1/1 | rev 0: `campaign_v4_revisions.json`의 old_sha256(= 시작 시 기록값). rev 1: `campaign_v4.sha256` |
| campaign.pins | 19/19 | 20/20 | analyst.py, rule_s_v3.py(w9, w10 사본), prereg v3(w9, w10), export_shots, referee, circuit_audit, budget, leakscan, manifest, compile_hdirect, 라이브러리, CALA–CALD, analyst_view, allow-list. rev 1에는 referee_v4.py가 더해짐 |
| campaign.rule | 5/5 | 5/5 | 모듈·prereg sha256(두 위치), rule_canonical_sha256 = 자체 정준 해시 |
| campaign.analyst | 3/3 | 3/3 | 모듈, analyst_view, allow-list |
| design_screens | 3/3 | 3/3 | 동결 전 선별 시뮬레이션 s0, s0b, s0c |
| allow-list 고정 구성원(X4 v4, X3) | 4/4 + 3/3 | 4/4 + 3/3 | 원본 파일과 일치. w10 사본과 w9 원본은 바이트 단위로 같음 |
| prereg v3 내부 + w9 *.sha256 | 12/12 | 12/12 | rule_canonical_sha256, v2 파일·rule_s.py·v2 정준 해시, provenance(v2 out/*.json 3개 + rule_s.py), amendment(s5c_stress.json, v1 파일), w9 *.sha256 2개 |
| 운영자 쪽 | 2/2 | 2/2 | manifest의 회로 13개 해시 = QASM 파일(합계로만 기록), LIB_SHA256 |
| **합계** | **52/52** | **53/53** | 불일치 0 |

- 내장 상수: rule_s_v3.PREREG_V3_SHA256, analyst.RULE_S_V3_SHA256, analyst.PREREG_V3_SHA256 모두 등록값과 같습니다(3/3).
- 등록 파일의 `code` 필드(gate, job_b_validity, outcome_table)가 가리키는 파일은 모두 고정돼 있습니다. CAL 회로 4개도 고정돼 있습니다. manifest의 ID 집합은 등록의 PUB ID 집합과 같습니다.
- v3와 v2의 `rule` 차이는 geometry, reference_marginals(새로 명시), independence.d0_key_selection(새 규칙), independence.eta_solver(명시)뿐입니다. 이는 prereg의 changed_fields 선언과 같습니다. α, 통계량, θ 격자, 설계 가시도, 분할, 독립성 성분은 같습니다.
- 정적 검사: 판정 경로 코드(analyst, rule_s_v3, referee, referee_v4, budget, export_shots, circuit_audit)는 저장소 모듈을 import하지 않고 절대 경로가 없습니다. 실행 중에 읽는 저장소 파일은 모두 고정돼 있습니다. 예외는 봉인 map이고, 이것은 §5의 3번에 적었습니다.
- 동결 순서: rev 0은 13:30:40에 동결됐습니다. 이는 OC 시뮬레이션 출력(s2_oc 13:33)보다 앞섭니다. rev 1(13:45)은 rev 0의 시뮬레이션 결과를 보고 개정했고, 이유와 이전 sha256을 기록했습니다. 실제 표적 데이터는 어느 시점에도 없습니다.

### 2.2 상수 읽기와 불러올 때의 해시 검사 (`h2_tamper.py`, `out/h2_tamper.json`)

임시 디렉터리에 허용 목록 파일(analyst.py, rule_s_v3.py, prereg_rule_s_v3.json, analyst_view.json)과 campaign_v4.json(rev 1)만 복사했습니다. 사례마다 새 사본을 하나씩 변조했습니다. 원본은 건드리지 않았습니다.

| 사례 | 결과 | 뜻 |
|:--|:--|:--|
| 기준(공개 sha 없이 / 있이) | 수락 / 수락 | 가짜 키 데이터에서 A: KAT 2개 인증, B: 12개 인증, 경보 없음 |
| analyst_view 역할 바꿈 / 공백 추가 | 거부 / 거부 | 등록 안의 view 고정값과 대조 |
| analyst.py 주석 추가 | 거부 | 자기 해시와 등록 고정값 대조 |
| rule_s_v3.py 주석 추가 | 거부 | 내장 고정값과 대조 |
| prereg α1 = 1e-3 / prereg 변경 + rule_s_v3 내장값까지 맞춤 | 거부 / 거부 | analyst의 내장 prereg 고정값이 막음 |
| 등록의 analyst·view·rule 고정값 변경 | 거부(3/3) | |
| 샷 셀 1바이트 변조 / 다른 등록용 샷 파일 | 거부 / 거부 | PUB별 cells_sha256, 샷 파일의 campaign_sha256 |
| **등록의 순서 가드 상수 z = 0** | **수락**, 가드 경보 3건(A)·13건(B), 문턱이 바뀜 | 상수를 등록에서 읽는다는 증거. 동시에, 공개 sha를 주지 않으면 등록 파일 자체는 검사하지 않는다는 뜻 |
| 같은 변조 + 공개 sha 전달 | 거부 | |
| 등록 파일 공백 추가(sha 없이 / 있이) | 수락 / 거부 | |
| analyst.py 변경 + 등록 고정값까지 맞춤(sha 없이 / 있이) | 수락 / 거부 | 신뢰의 뿌리는 공개된 등록 sha256 |
| 등록의 KAT 샷 수 4,096 | 수락, job A INCOMPLETE, 인증 0 | 샷 수를 등록에서 읽음 |
| 등록의 CALC 패턴 변경 | 수락, canary_ok = False(A, B) | 패턴을 등록에서 읽음(analyst_view의 cal_patterns는 대조하지 않음) |
| job A의 KAT 하나가 3,000샷으로 끊김 | 수락, INCOMPLETE | 아래 R4 |

심판 경로(가짜 봉인 dict를 메모리에만 두고 실행):

| 사례 | 결과 |
|:--|:--|
| R0 기준(referee.py) / R7 기준(referee_v4.py) | success, 정답 10 / success, 정답 10 |
| R1·R10 decode의 입력 해시(campaign, analyst, prereg)가 틀림 | 둘 다 검출 못 함(success) |
| R2·R9 등록 dict 변조(require_kf = false) | 둘 다 검출 못 함(등록 해시를 검사하지 않음) |
| R3 작업 그래프 변경(after.decision) | no-conclusion: 그래프를 등록에서 읽음 |
| R8 referee_v4: 변조한 referee.py 사본 / R11 등록의 referee.py 고정값 변경 | 거부 / 거부(고정값 대조) |
| R12 엄격 복제 규칙 true / false(복제 KAT 미인증 decode) | no-conclusion / success: 규칙을 등록에서 읽음 |
| R4 job A 끊김 / R5 job B 결과 없음 / R6 job B의 표적 하나가 5,000샷 | 모두 no-conclusion(STOP, 데이터 없음, INVALID). 보고된 거짓 인증 0 |

정리: 등록이 고정하는 모든 파일은 analyst와 rule_s_v3가 불러올 때 해시로 검사합니다. referee_v4는 referee.py를 검사합니다. 상수는 등록과 사전 등록 파일에서 읽습니다. 다만 등록 파일 자체의 sha256은 analyst에서 선택 인자(`expected_campaign_sha256`, 기본값 None)일 때만 검사하고, 심판 경로는 전혀 검사하지 않습니다(§5의 2번).

### 2.3 자체 누설 검사 (`h2_leak.py`, `h2_leak_controls.py`)

- 범위: `research/r6_m4_redesign` 아래 파일 3,089개를 봤습니다(__pycache__ 제외, 이미지·압축 제외, npz는 배열 이름만).
  - 분석자에게 보이는 파일 8개: campaign_v4.json, campaign_v4.sha256, analyst_view.json, analyst_allowlist_v4.json, w10 analyst.py, rule_s_v3.py, prereg, ALLOWLIST.json
  - 공개 파일 2,461개: 보고서, results.json, 로그, out/*.json, 스크립트, paper/, 이 디렉터리
  - 운영자 쪽 72개: qasm/, ops/, ID로 이름 붙인 법칙·카운트 npz, manifest. 회로별 자료가 있어도 되지만 분석자에게 가면 안 되는 파일입니다.
  - 진행 중인 다른 검증자 파일 548개는 따로 집계했습니다(ID가 든 파일 0개, 발견 0건). 봉인 파일 12개는 건너뛰었습니다.
- 검사 유형:
  - 명시적 쌍: ID 열쇠 객체나 ID를 가진 객체의 키성 필드가 f(d)와 같은지(f ∈ {d, d⁻¹ mod 11, 11 − d}, 점 [d]G), 역방향(키 1..10 열쇠 → ID), 병렬 목록(ID 목록과 정수 목록)
  - 텍스트: 같은 위치에 f(d)가 3줄 이상 나오고 이항 p ≤ 1e-3인 쌍, 강한 구문 한 건(key/키/d=/k=/->), 점 "(x, y)"와 "[d]G", 마크다운 표 열
  - 회로 속성: ID별 CZ 수(자체 계산 CZ와 대조), CZ 깊이, 배치(placement/register_qubits), 길이, 회로·ops sha256, 256칸 분포(ML 키 = 참 키인지)
  - 순서: ID 목록, dict 삽입 순서, 줄과 파일의 첫 등장 순서. 알파벳 순서나 역할 블록 안 알파벳 순서가 아니면 표시하고, 키 순서이면 LEAK로 봅니다. 키 순열(10개, 12개)이 정렬된 ID 순서의 키와 같은지, KAT 키 쌍이 KAT ID 옆에서 ID 순서로 쓰였는지도 봅니다. ID가 없는 텍스트의 괄호 목록과 표 열도 봅니다.
  - npz 배열 이름의 ID
- 결과:

| 분류 | 파일 | ID가 있는 파일 | LEAK | REVIEW |
|:--|--:|--:|--:|--:|
| 분석자에게 보임 | 8 | 2 | 0 | 0 |
| 공개 | 2,461 | 4 | 0 | 0 |
| 운영자 쪽 | 72 | 27 | 0(허용 메모 3: manifest의 ID별 회로 해시, ID 이름 npz 2개) | 0 |

- 등록 구조: analyst_view의 열쇠는 note, design, target_ids, kat_ids, kat_key_set, kf_id, cal_ids, cal_patterns뿐입니다. ID 목록은 정렬돼 있습니다. 등록의 PUB 필드는 id, role, shots뿐이고, 역할 안에서 ID 순서로 정렬돼 있으며, 역할 안의 샷 수는 같습니다. jobs 밖에는 ID가 없습니다. ID별 CZ, 배치, 회로 해시는 없습니다(회로 묶음은 운영자 쪽 manifest의 해시로만 고정).
- 키별 CZ 수는 서로 다른 값이 4개뿐입니다(d와 11 − d가 같음). 그래도 ID별 CZ가 공개되면 키 후보가 좁혀지므로 검사했고, 해당 사례는 0건입니다.
- 생산자 키별 표의 삽입 순서: `w8_hdirect/out/s1_deliver.json`의 cz_by_key_in_key_order는 자체 키 순서 CZ와 같습니다(파일 ID 순서가 아님).
- 대조: 양성 15/15를 검출했습니다(명시적 쌍, 병렬 목록, 분석자 파일의 ID별 CZ, 키 순서 ID 목록, ID 순서 키 목록, 텍스트 쌍, 표 열, 점, 회로 해시, ID 순서 KAT 쌍, 역방향, ID별 분포, 강한 구문 한 건(REVIEW), ID 없는 텍스트 목록, ID 없는 표 열). 음성 6/6은 깨끗했습니다(정렬된 ID와 역할, 키 순서 표, PUB 기록, 정렬된 판정 줄, 역할 블록, 키 순서 텍스트).
- 비교: X4의 동결 스크립트가 돌린 생산자 leakscan은 등록 파일 3개를 검사해 0건이었습니다(`logs/s1_freeze*.log`). 이 검사는 같은 3개를 포함해 3,089개를 다른 구현으로 봤고, 역시 0건입니다.

## 3. H4 — 하드 예산 (`h4_budget.py`, `out/h4_budget.json`)

자체 R5: 사용량 = sub-job 수 × 오버헤드 + Σ 샷 × (rep_delay + 길이). 기준은 2 s / 250 µs, 비관은 5 s / 500 µs이고, 모형 상수는 SPEC 본문에서 가져왔습니다(등록 값과 같음). 경로는 `after` 연결에서 직접 도출했고, 어느 job 뒤에서든 멈출 수 있으므로 접두사를 모두 넣었습니다. 등록의 `paths`와 같고, 두 번째 시도와 탐침은 등록되지 않았습니다. 판정은 rev 0과 rev 1에서 같습니다.

| 경로 | 상한 | 상한 합 | ≤ 480 s | 예상 비용 최대(4개 변형) | 경로 손익분기 ms/샷(비관 오버헤드, PUB마다) |
|:--|:--|--:|:--|--:|--:|
| A | 133 | 133 | 예 | 60.2 s | 9.877 |
| A → B | 133 + 336 | **469** | 예 | 212.0 s | 2.254 |

| job | 상한 | PUB / 샷 | 기준 1개/job | 기준 PUB마다 | 비관 1개/job | 비관 PUB마다 | 자체 보수 길이로 본 최소 여유 | job 손익분기 ms/샷(비관, PUB마다) |
|:--|--:|:--|--:|--:|--:|--:|--:|--:|
| A | 133 | 7 / 45,056 | 14.52 | 26.52 | 30.24 | 60.24 | 72.76 s | 2.175 |
| B | 336 | 17 / 114,688 | 35.30 | 67.30 | 71.76 | 151.76 | 184.24 s | 2.189 |

- 길이 교차 확인: CAL은 회로에서 직접 추정했습니다(SPEC 시간, 제어 큐비트 직렬). 기준 9.984 µs, 비관 29.184 µs이고, 등록값 10.0 / 29.2 이하입니다. H-direct는 W7 s5_hdirect 기준 42.716 / 비관 86.2 µs이고, X1 K-median 표적 최대 42.716, KF 42.344입니다. 등록 기준값 42.7은 실측 최대보다 0.016 µs 짧지만, 비용 차이는 job당 0.002 s 이하입니다. 자체 계산은 더 긴 값을 써서 위 여유를 냈습니다.
- 손익분기: 실제 샷당 비용이 2.175 ms(job A, 비관 오버헤드, PUB마다)를 넘을 때 비로소 상한이 정상 실행을 끊습니다. 모형 샷당 비용은 기준 0.29 ms, 비관 0.59 ms입니다. R5가 출처 없이 적은 1.03–1.28 ms/샷보다도 큽니다. 상한이 정상 실행을 끊어도 결과는 결론 없음이고, 예산은 넘지 않습니다.
- 이동 상한(등록 규칙): cap_B' = min(cap_B, floor(480 − U_A − 5)), U_A > cap_A + 5이면 B를 내지 않습니다. U_A를 0–200 s(0.1 s 간격, 2,001점)로 바꾸며 계산했고, 최악 총합은 474 s ≤ 480 s입니다.
- 끊긴 job → 결론 없음: §2.2의 R4–R6(analyst와 referee 실제 코드)을 보십시오.
- 생산자 budget.py와 비교: 경로가 같고, 최악 상한 합 469 s가 같으며, job 비용 최대 차이는 0.0 s입니다.

## 4. 결론

- H2: 등록과 사전 등록의 고정값은 디스크 파일과 모두 일치합니다. 판정 코드는 상수를 등록·사전 등록 파일에서 읽고, 고정된 파일의 해시를 불러올 때 검사합니다. 분석자에게 보이는 파일과 공개 파일에는 자체 검사로 찾은 ID–키 연결이 없습니다. **MET**. 등록 파일 자체의 해시 검사가 선택 사항이라는 주의 사항이 있습니다.
- H4: 허용 경로마다 job 상한의 합이 480 s 이하(최악 469 s)입니다. 기준·비관 예상 비용은 job마다 상한보다 낮습니다(여유 ≥ 72.8 s). **MET**.

## 5. 문제와 주의 사항

1. **작업 중 등록 개정.** 작업 시작 시 campaign_v4.json은 rev 0(`a3252589…18d2`)이었습니다. X4가 13:45에 rev 1(`6763d569…1d1a`)로 개정했습니다. 이유는 rev 0의 파이프라인 오류 시뮬레이션에서 Job B에만 나타나는 G↔Q 교환이 K-layered에서 400회 중 9회 거짓 인증을 냈기 때문입니다. 개정 내용은 엄격 복제 규칙과 job마다의 ISA 회로 감사이고, `referee_v4.py`가 새로 고정됐습니다. 두 판을 모두 검증했습니다. job, 샷, 상한, 예산은 같습니다. 개정은 시뮬레이션 데이터만 보고 했고 실제 표적 데이터는 없으므로 "표적 데이터보다 먼저 동결"을 어기지 않습니다. 다만 H3·H5·H8 검증은 rev 1과 그 뒤에 다시 만든 출력으로 해야 합니다.
2. **등록 파일 자체의 해시 검사가 강제되지 않습니다.** analyst는 `expected_campaign_sha256`를 받을 때만 등록 sha256을 검사합니다(기본값 None). 등록의 operator_procedure는 이 인자를 요구하지 않습니다. 그래서 상수를 바꾼 등록 사본, 그리고 analyst.py와 고정값을 함께 바꾼 사본이 수락됐습니다(T08, T10, T15). referee.py와 referee_v4.py는 등록 sha256도, decode에 기록된 입력 해시(campaign, analyst, prereg)도 검사하지 않습니다(R1, R2, R9, R10). referee_v4는 referee.py 하나만 등록 고정값과 대조합니다. 권고: 절차에 `--campaign-sha256 <campaign_v4.sha256 값>`을 의무로 넣고, referee_v4가 등록 sha256과 decode.inputs를 대조하게 하십시오. 위조는 공개된 sha256과 decode의 commitment로 사후 검출할 수 있으므로 판정은 MET로 두었습니다.
3. **봉인 map은 해시로 등록되지 않았습니다.** 대신 manifest(고정)가 회로 해시를 고정하고, 회로가 키를 정합니다. 이 검증의 무잡음 시뮬레이션 키는 봉인 map과 13/13 일치합니다. 제출 전 회로 감사도 의무입니다. 그래서 실질적인 영향은 작습니다.
4. **저장소 자동 동기화.** `tools/autosync.sh`는 모든 변경을 origin(GitHub)에 push합니다. `.gitignore`와 `.git/info/exclude`는 `referee_sealed/`, `qasm/`, `ops/`, ID로 이름 붙인 법칙 npz를 제외하지 않습니다. 원격 저장소의 공개 여부는 확인하지 않았습니다(네트워크와 git을 쓰지 않음). 하드웨어 실행에서 분석자 격리는 분석자가 저장소에 접근하지 못한다는 절차 조건에 기대게 됩니다. 이는 H2·H6의 실제 운용 조건입니다.
5. 분석자는 analyst_view의 cal_patterns와 등록의 패턴을 대조하지 않습니다(T18). 두 파일이 모두 고정돼 있으므로 문제는 되지 않습니다.
6. 예산 안전은 플랫폼이 max_execution_time을 지킨다는 가정에 기댑니다. 이동 상한은 A가 5 s까지 넘는 것을 견딥니다(최악 474 s). 더 크게 넘으면 등록 밖의 상황입니다. KF의 비관 길이는 따로 계산된 값이 없어 H-direct 값을 썼습니다. K-slow에서 KF 61.54 µs는 표적 최대 61.92 µs 이하입니다.
7. 누설 검사의 한계: 휴리스틱 검사이므로 모든 경로가 없음을 증명하지는 못합니다. 키별 실수 표(η*, 여유 등)가 ID 순서로 쓰였는지는 ID별 참값이 없어 CZ 표 하나로만 확인했습니다. 운영자 쪽 파일의 수정 시각 순서 같은 메타데이터는 보지 않았습니다.

## 6. 재현

```
cd research/r6_m4_redesign/verification/v_eval3_parts/H2_H4
/Users/topamini/code/양자연구/.venv/bin/python -I h2_pins.py                       # 현재 등록(rev 1)
/Users/topamini/code/양자연구/.venv/bin/python -I h2_pins.py ../../../w11_campaign_v4/out/rev0/campaign_v4_rev0.json a3252589b412947c14eb1d624a4f99db7285000b29f1a44564991358e27a18d2 rev0
/Users/topamini/code/양자연구/.venv/bin/python -I h2_tamper.py
/Users/topamini/code/양자연구/.venv/bin/python -I h2_leak.py
/Users/topamini/code/양자연구/.venv/bin/python -I h2_leak_controls.py
/Users/topamini/code/양자연구/.venv/bin/python -I h4_budget.py
/Users/topamini/code/양자연구/.venv/bin/python -I h2_referee_compare.py              # 최종 심판 비교(봉인 manifest를 읽음, 합계만 출력)
/Users/topamini/code/양자연구/.venv/bin/python -I h9_results.py a3252589b412947c14eb1d624a4f99db7285000b29f1a44564991358e27a18d2
```

출력: `out/*.json`, `logs/*.log`, `results.json`. 각 스크립트는 몇 초 안에 끝납니다(누설 검사는 약 20 s).

# V-eval3 H6 — 분석자 격리 독립 검증 (MILESTONE_H 기준 H6)

- 작성일: 2026-12-07 · 역할: 독립 검증자(H6 부분) · 디렉터리: `research/r6_m4_redesign/verification/v_eval3_parts/H6/`
- 대상: `w11_campaign_v4/analyst_allowlist_v4.json`(sha256 4705238a…249f)과 `w10_tools/analyst/` 분석자 패키지(analyst.py 08e870bb…191, rule_s_v3.py b1f699dd…fc9, prereg_rule_s_v3.json f579e5e8…97d), `w11_campaign_v4/analyst_view.json`(b9c31ea2…59f), 동결된 `campaign_v4.json`.
- 이 검증의 코드는 모두 이 디렉터리에서 새로 썼습니다. 생산자 코드는 §6의 나란히 비교에서만 실행했습니다. 봉인 파일은 열지 않았습니다(봉인 디렉터리는 이름과 os.stat 크기만 썼습니다). 시뮬레이션만 했고 IBM에는 아무것도 보내지 않았습니다. git은 쓰지 않았습니다. llm-wiki와 Hindsight는 쓸 수 없어서 조회 없이 진행했습니다.

## 0. 판정

| 기준 | 판정 | 판정을 정한 수치 |
|:--|:--|:--|
| **H6** 분석자 격리 | **MET** | 허용 목록 파일만 둔 빈 디렉터리에서 감사한 실행 9/9에서 위반 0건입니다(적재 방식 3가지 × 런타임 2개 + 귀무 데이터 1회 + rev 0 캠페인 2회). 분석자 디렉터리에서는 허용 파일 7개만 읽고 out/decode_A·B.json만 썼습니다. 그 밖의 open은 표준 라이브러리(39–54회)와 numpy(82회)뿐입니다. 새 모듈은 표준 라이브러리, numpy(84개), analyst뿐이고, qiskit·scipy·dmsim·decoder·referee·컴파일러 import 시도는 0회입니다. 저장소 밖 런타임(R2)에서는 모든 단계의 감사 사건과 dyld 적재에서 저장소 경로가 0회 나왔습니다. sandbox-exec로 저장소 전체 읽기와 네트워크를 막아도 2/2 실행이 같은 commitment로 끝났습니다. 고정 파일 변조 14/14건이 결정 전에 깨끗하게 실패했습니다. |

- 이 판정은 "분석 도구의 실행 폐포에 봉인 파일, 키 계산 코드, dmsim, 저장소 절대 경로가 없다"는 뜻입니다. 분석 결정의 통계적 성질(H3·H5)이나 도구 오류(H8)는 이 부분에서 판정하지 않았습니다.
- 사소한 지적 3건(§7)은 판정을 바꾸지 않습니다. 모두 등록 절차를 따르면 막히는 경우이거나 절차 문구를 보강하라는 권고입니다.

## 1. 캠페인 파일 sha256 기록

| 시점 | sha256 | 비고 |
|:--|:--|:--|
| 작업 시작(13:36:26 KST) | a3252589b412947c14eb1d624a4f99db7285000b29f1a44564991358e27a18d2 | rev 0 |
| 감사 실행 시작·끝, 보고서 작성 | 6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a | rev 1 (`campaign_v4.sha256`와 같음) |

- X4가 13:45:08에 campaign_v4.json을 rev 1로 다시 동결했습니다(`campaign_v4_revisions.json`, rev 0 사본 `out/rev0/campaign_v4_rev0.json`). 차이는 심판 유효성 규칙(엄격한 복제 KAT 규칙), 운영자 감사 문구, `referee_v4.py` 고정값 추가뿐입니다. 분석자 고정값, 허용 목록 고정값, 규칙 고정값, 순서 감시, 보정 패턴, job·PUB 목록은 같습니다.
- 모든 감사 실행은 rev 1을 썼습니다. rev 0 파일로도 R1·R2에서 한 번씩 감사했고 위반 0건이었습니다.

## 2. 고정값 확인 (`h6_run.py` 1단계)

| 확인 | 결과 |
|:--|:--|
| 허용 목록 sha256 = campaign `analyst.allowlist_sha256` = campaign `pins` | 4705238a…249f, 일치 |
| 고정 구성원 4개: 파일 sha256 = 허용 목록 고정값 = campaign 고정값 | 4/4 일치 (analyst.py, rule_s_v3.py, prereg, analyst_view.json) |
| w10 사본 = w9_rules3 원본 (rule_s_v3.py, prereg) | 일치 |
| X3 `ALLOWLIST.json`의 고정 구성원 = v4 허용 목록 | 일치 |
| analyst.py에 박힌 RULE_S_V3_SHA256·PREREG_V3_SHA256, rule_s_v3.py에 박힌 PREREG_V3_SHA256 | 고정값과 일치 |
| 복사본 sha256 (빈 디렉터리 안) | 모든 실행에서 원본·고정값과 같음, 심볼릭 링크 없음, 일반 파일만 있음 |

## 3. 방법

| 구성 요소 | 이 검증의 코드 |
|:--|:--|
| 준비 | `h6lib.stage_analyst_dir`: 새 빈 디렉터리(tempfile.mkdtemp, 저장소 밖 scratch)에 허용 목록 고정 구성원 4개 + 동결 campaign_v4.json + 합성 shots_A·B.json만 바이트 복사합니다. 복사 전후 sha256을 허용 목록·campaign_v4.sha256과 대조합니다. |
| 감사 장치 | `h6_audit_driver.py`: 다른 디렉터리(scratch/harness)에 복사해서 `python -I -B`로 실행합니다. 인터프리터가 미리 적재한 것 말고는 아무것도 import하기 전에 `sys.addaudithook`과 `sys.setprofile`을 설치합니다. open, import, exec, compile, listdir/scandir, 쓰기·삭제·이름 변경, 프로세스, 소켓, ctypes, putenv 사건을 단계(적재/분석/사후)와 호출 위치(파일:함수)와 함께 기록합니다. 실행된 Python 함수도 모두 셉니다. dyld 적재는 DYLD_PRINT_LIBRARIES로 기록합니다. |
| 적재 방식 | exec(경로로 읽어 compile/exec, sys.path 변경 없음), import(분석자 디렉터리를 sys.path 앞에 넣고 보통 import), cli(analyst.py를 `__main__`으로 실행, argv 전달) |
| 런타임 | R1 = 프로젝트 venv(numpy 2.4.6). R2 = scratch에 새로 만든 venv(같은 uv CPython 3.11.16)에 같은 numpy를 바이트 복사(내려받기 없음). R2 프로세스는 저장소 경로를 전혀 쓰지 않습니다. |
| 분류 | `h6lib.analyse_log`: 경로를 NFC로 정규화한 realpath로 분석자 디렉터리 / 표준 라이브러리 / numpy / site-packages 기타 / venv 기타 / 저장소(런타임 밖) / 기타로 나눕니다. 위반: 허용 파일 밖 읽기, decode 밖 쓰기, 허용 루트 밖 open·listdir·exec·compile·함수 실행, 금지 모듈(또는 그 import 시도), 프로세스·네트워크·파일 삭제 사건, 금지 파일과 sha256이 같은 파일 |
| 합성 데이터 | `h6lib.synthetic_cells`(자체 Fejér 법칙): 표적·KAT 표 모두 같은 법칙 0.8·P_ideal(·|d_syn=4) + 0.2·균일(키 하나로 고정, ID별 키 정보 없음), KF는 키 없는 곱 법칙, CAL은 공개 패턴 + 비트 뒤집힘 2 %. 샷 수는 등록값 그대로입니다. 귀무 시나리오는 표적·KAT·KF 모두 균일입니다. decode 파일은 scratch 실행 디렉터리 안에만 있었고 끝에 지웠습니다. 결과에는 역할별 합산만 남겼습니다. |
| 운영체제 격리 | `sandbox-exec` 프로필 `(allow default)(deny network*)(deny file-read* file-write* (subpath <저장소 NFC>) (subpath <저장소 NFD>))` 아래에서 R2로 실행 |

검출기 자체 시험(잘못된 경우): 일부러 규칙을 어기는 analyst.py(저장소 API.md 읽기, scratch의 가짜 "sealed_manifest.json" 읽기, 저장소 디렉터리 listdir, scipy import, subprocess 실행, 가짜 dmsim.py exec, 분석자 디렉터리에 다른 파일 쓰기)를 같은 장치로 돌렸습니다. 위반 유형 7/7을 모두 검출했습니다. 같은 가짜 분석자는 sandbox 안에서 첫 저장소 읽기에서 PermissionError로 막혔습니다.

## 4. 깨끗한 실행 결과 (위반 0건 / 9회)

| 실행 | open 분류 (분석자 dir / numpy / stdlib) | 새 모듈 (numpy / stdlib / 내장·frozen / analyst) | import 시도 | 저장소 경로 사건 (런타임 밖) | dyld (시스템 / python / numpy) |
|:--|:--|:--|--:|:--|:--|
| R1 exec | 11 / 82 / 39 | 84 / 43 / 16 / 1 | 146 | 173 (0) | 546 / 1 / 2 |
| R1 import | 12 / 82 / 39 | 84 / 43 / 16 / 1 | 147 | 173 (0) | 546 / 1 / 2 |
| R1 cli | 11 / 82 / 47 | 84 / 51 / 21 / – | 159 | 173 (0) | 546 / 1 / 2 |
| R2 exec | 11 / 82 / 46 | 84 / 50 / 20 / 1 | 157 | 0 (0) | 546 / 1 / 2 |
| R2 import | 12 / 82 / 46 | 84 / 50 / 20 / 1 | 158 | 0 (0) | 546 / 1 / 2 |
| R2 cli | 11 / 82 / 54 | 84 / 58 / 25 / – | 170 | 0 (0) | 546 / 1 / 2 |
| R1 exec, 귀무 데이터 | 11 / 82 / 39 | 84 / 43 / 16 / 1 | 146 | 173 (0) | 546 / 1 / 2 |
| R1 exec, rev 0 캠페인 | 11 / 82 / 39 | 84 / 43 / 16 / 1 | 146 | 173 (0) | 546 / 1 / 2 |
| R2 exec, rev 0 캠페인 | 11 / 82 / 46 | 84 / 50 / 20 / 1 | 157 | 0 (0) | 546 / 1 / 2 |

- 분석자 디렉터리 파일과 연 함수: analyst.py(장치가 읽음, `sha256_file` 자기 해시), campaign_v4.json·analyst_view.json·shots_A/B.json(`_read_json`), prereg(`sha256_file`, rule_s_v3 `load_prereg`), rule_s_v3.py(`load_rule_module`, 해시한 바이트를 compile/exec), out/decode_A·B.json 쓰기(`analyze`). import 모드에서 1회 더 있는 open은 import 장치가 없는 `__pycache__/analyst.cpython-311.pyc`를 찾아본 것입니다(-B라서 파일이 생기지 않음). 실행 뒤 디렉터리에는 허용 파일 7개와 decode 2개만 있었습니다.
- R1의 저장소 경로 사건 173건은 모두 프로젝트 `.venv`(numpy 파일, site-packages 목록) 안입니다. 런타임 밖 저장소 경로는 0건입니다.
- 실패한 import 시도는 `numpy._distributor_init_local`(numpy 선택 모듈), `org`, `org.python`, `org.python.core`(표준 라이브러리 copy/pickle의 Jython 확인)뿐입니다. 금지 모듈 import 시도는 0건입니다.
- 무해한 런타임 사건: numpy가 import 때 OPENBLAS_MAIN_FREE를 설정·해제하고, ctypes가 import 때 dlopen(None)을 엽니다. R1에서는 uv/virtualenv의 meta-path 훅 `_virtualenv.find_spec`이 import마다 불립니다(.pth로 site가 미리 적재, distutils/setuptools만 손봄). 훅이 없는 R2와 sandbox 실행의 commitment가 R1과 같습니다.
- 실행된 rule_s_v3 함수 31개는 결정 경로(이상 법칙, 통계량, 쌍 검정, D0 적합, 동률 규칙, 분할)뿐입니다. "SIMULATION ONLY" 함수 margins, growth, sample_split은 한 번도 실행되지 않았습니다. analyst.py 함수 23개(cli는 main 포함 24개)도 해시·입출력·순서 감시·카나리아·규칙 호출뿐입니다.
- 합성 신호 데이터의 결과(역할별 합산): Job A 완전, 카나리아 통과, KF 경보 없음, KAT 2/2 인증. Job B 표적 10/10이 합성 키 4로 인증, KAT 2/2, KF 경보 없음, 순서 감시 표시 0. 귀무 데이터에서는 모든 역할에서 인증 0입니다. 모든 깨끗한 실행(6회)의 commitment가 같습니다(A 0bf16ed6…, B 6e530e69…). decode 파일에 절대 경로가 없습니다.

## 5. sandbox 실행

| 실행 | 결과 |
|:--|:--|
| R2 exec, 저장소 읽기·쓰기 금지 + 네트워크 금지 | rc 0, 위반 0, commitment = 깨끗한 실행과 같음 |
| R2 cli, 같은 프로필 | rc 0, 위반 0, commitment 같음 |
| 대조: 가짜 분석자, 같은 프로필 | 저장소 API.md 읽기에서 PermissionError로 중단(프로필이 실제로 막음을 확인) |

- 분석 도구는 저장소의 어떤 파일(봉인 파일, dmsim, 컴파일러, 회로 포함)에도 닿지 않고 같은 결과를 냅니다. 감사 훅이 보지 못하는 C 확장 내부 파일 접근도 이 실행으로 함께 배제됩니다.

## 6. 변조 시험 (R1, exec, 감사 장치 아래)

"깨끗한 실패" = rc 3(analyze 예외), RuntimeError/ValueError/FileNotFoundError와 불일치 메시지, 해당 job의 decode 없음, 변조된 규칙 코드의 compile/exec 0회.

| 시험 | 변조 | 결과 |
|:--|:--|:--|
| T1 | analyst.py 끝에 주석 | RuntimeError "analyst.py sha256 … is not the one pinned", decode 0, out 디렉터리 없음 |
| T2 | rule_s_v3.py에 표지 파일을 쓰는 코드 추가 | RuntimeError "rule module sha256 … is not the pinned", 규칙 compile/exec 0회, 표지 파일 없음 |
| T3 / T3b | prereg alpha1 1e-7 → 1e-3 / 끝에 개행 | RuntimeError "prereg sha256 … != pinned" |
| T4 | analyst_view.json 끝에 개행 | RuntimeError "analyst_view.json sha256 is not the one pinned" |
| T5a | campaign 순서 감시 z 8 → 80, 기대 sha256 전달 | RuntimeError "campaign sha256 … != expected" |
| T5b | 같은 변조, 기대 sha256 없음, 샷 파일에 campaign_sha256 있음 | RuntimeError "shot file was exported for a different campaign file" |
| T6a / T6b | shots_A / shots_B의 셀 1개를 바꾸고 cells_sha256은 그대로 | ValueError "per-shot data sha256 mismatch". T6b는 앞선 decode_A만 남음 |
| T7 / T10 | rule_s_v3.py / analyst_view.json 삭제 | FileNotFoundError |
| T8 | rule_s_v3.py를 v2 규칙(w6_rigorous/rule_s.py)으로 바꿔치기 | RuntimeError "rule module sha256 …", 해시만 읽고 compile/exec 0회 |
| T9 / T9b | analyst.py 변조 + campaign의 analyst 고정값을 새 해시로 고침 | 기대 sha256 있으면 "campaign sha256 … != expected", 없으면 "different campaign file" |
| T5c (빈틈 기록) | campaign z 변조, 기대 sha256 없음, 샷 파일에 campaign_sha256 없음 | 분석이 끝까지 진행됨(rc 0, decode 2개). §7-1 |

- 결과: 14/14 깨끗한 실패, 빈틈 1건 기록. 변조된 규칙 코드는 어떤 경우에도 실행되지 않았습니다(해시를 먼저 확인하고, 해시한 바이트만 실행).

## 7. 지적 사항

1. (사소, 절차) `analyze()`를 기본값(expected_campaign_sha256=None)으로 부르고 샷 파일에 campaign_sha256이 없으면(export_shots를 campaign_path 없이 부른 경우), 바뀐 campaign_v4.json(예: 순서 감시 z 8 → 80)을 그대로 받습니다. referee.py와 referee_v4.py는 decode의 inputs.campaign_sha256을 등록값과 비교하지 않습니다. 등록 절차(API.md: campaign_path를 넘겨 내보내기)를 따르면 막힙니다. 운영 절차에 "analyze()에 공개된 sha256을 넘긴다" 또는 "심판이 decode inputs의 해시를 등록값과 비교한다"를 넣기를 권합니다.
2. (사소, 절차) analyst.py의 자기 해시 확인은 확인 대상 코드 안에서 돕니다. 실수로 바뀐 파일만 잡습니다. 실행 전에 실행자가 허용 목록 sha256과 대조해야 합니다(이 검증의 장치는 그렇게 했습니다). 운영 절차(operator_procedure)에는 이 사전 대조가 명시 단계로 없습니다.
3. (사소) 뒤쪽 샷 파일이 변조되면 앞 job의 decode 파일을 쓴 뒤 예외로 끝납니다(T6b). 예외가 난 실행은 "결론 없음"으로 처리해야 합니다.
4. (정보) 이 검증 도중 campaign_v4.json이 rev 1로 바뀌었습니다(§1). H6 관련 필드는 같고 두 판 모두 감사했습니다.
5. (정보, 방법 한계) 감사 훅은 C 확장 내부의 파일 접근을 보지 못합니다. dyld 적재 기록과 sandbox 실행(저장소 전체 읽기 금지)으로 보완했습니다. sandbox-exec는 macOS에서 사용 중단 예고된 도구이지만 이 시스템에서 동작했고, 대조 실험으로 차단을 확인했습니다.

## 8. 정적 확인 (`h6_static.py`)

| 확인 | 결과 |
|:--|:--|
| import (AST) | analyst.py: __future__, argparse(main 안), base64, hashlib, importlib.util, json, math, numpy, os. rule_s_v3.py: __future__, functools, hashlib, json, math, numpy, os |
| 동적 코드 | analyst.py의 spec_from_file_location / module_from_spec / compile / exec 4곳(해시 확인 뒤 규칙 적재)과 os.makedirs(out_dir)뿐. rule_s_v3.py에는 없음 |
| 파일 열기 | analyst.py 4곳(인자로 받은 경로), rule_s_v3.py 2곳(prereg 경로) |
| sys.path·sys.modules·환경 변수 | 0곳 |
| 절대 경로 문자열 | 복사본 5개에서 `/Users`, `/home`, `/private`, `/tmp`, `양자연구`, `file://` 0건. campaign_v4.json의 `r6_m4_redesign` 1건은 "paths relative to research/r6_m4_redesign"라는 상대 경로 설명입니다. 분석자는 그 경로들을 열지 않습니다(감사 결과). |
| 키 계산 흔적 | 모듈로 연산은 rule_s_v3.py의 `k*d % r`, `k*j % r`, `int(d) % r`(r = 11, 후보 법칙 색인)와 `t % split_den`(행 분할)뿐. F_7 산술, 점 덧셈, 이산로그 함수 없음. 인자 이름 Q는 SIMULATION ONLY 함수(margins, growth, sample_split)의 "모의 법칙"이고 실행되지 않음 |
| 금지 파일과 비교 | dmsim.py 2개, w8_hdirect·w6_ldirect 컴파일러, referee, operator, budget, leakscan, w11 스크립트, decoder, 회로 파일 등 126개의 sha256과 같은 복사본 0개. 키·회로 코드와 겹치는 함수 이름은 sha256_bytes, sha256_file, wilson, fejer, __init__(공용 도구·이상 법칙 커널)뿐 |
| JSON 연결 검사 | ID를 열쇠로 쓰는 dict는 공개 CAL 패턴·CAL 회로 경로뿐. ID를 담은 dict의 필드는 {id, role, shots}뿐. ID 순서의 키 순열 목록 없음(prereg의 [1..10]은 후보 키 목록). 비밀 성격 필드 이름 없음 |
| 봉인 디렉터리 (내용을 열지 않음) | 봉인 파일 12개(w5·w6·w8 referee_sealed, w7 referee_sim). 복사본과 이름이나 크기가 같은 것 0개. w11 referee_sealed는 비어 있었음 |

## 9. 나란히 비교 (생산자 코드)

- 생산자 analyst.py를 저장소 위치에서 그대로(-I -B) 같은 합성 샷으로 실행한 commitment(A 0bf16ed6…, B 6e530e69…)가 격리 실행과 같습니다. 생산자 디렉터리는 바뀌지 않았습니다(pyc 생성 없음).
- 생산자 자체 감사(`w10_tools/out/t2_closure_audit.json`)의 numpy open 82회, 허용 파일 집합, 금지 모듈 0개와 이 검증의 독립 결과가 일치합니다.

## 10. 재현

```
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval3_parts/H6
/Users/topamini/code/양자연구/.venv/bin/python -I -B h6_run.py <scratch 디렉터리> <작업 시작 sha256> <관측 시각>
/Users/topamini/code/양자연구/.venv/bin/python -I -B h6_report.py <scratch 디렉터리>
```

- 실행 시간: 전체 약 15초(감사 실행 28회, 각 0.5–0.7초).
- 파일: `h6lib.py`(준비·합성 데이터·분류), `h6_audit_driver.py`(감사 장치), `h6_static.py`(정적 검사), `h6_run.py`(전체 실행), `h6_report.py`(results.json 작성), `results.json`(정리본), `h6_raw_results.json`(원자료 전체). 감사 로그 원본은 scratch(`/private/tmp/claude-501/s/460337186513/scratchpad/h6_work/logs/`)에 있습니다.
- 출력 파일에는 파일 ID가 하나도 없습니다(검사함). 키 값은 합성 데이터의 고정 키 4뿐입니다.

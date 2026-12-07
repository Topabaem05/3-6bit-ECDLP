# V-eval4 H6 — 캠페인 v4.1 분석자 격리 독립 검증 (MILESTONE_H 기준 H6)

- 작성일: 2026-12-07 · 역할: 독립 검증자(H6 부분) · 디렉터리: `research/r6_m4_redesign/verification/v_eval4_parts/H6/`
- 대상 등록: `w13_campaign_v4_1/campaign_v4_1.json` (sha256 `ef50bd3b…f4a56487`, `campaign_v4_1.sha256`와 같음).
- 대상 허용 목록: `w13_campaign_v4_1/analyst_allowlist_v4_1.json` (sha256 `cdfc457e…fc3965e`). 고정 구성원 6개: rev 1의 `analyst.py`(`08e870bb…`), `rule_s_v3.py`(`b1f699dd…`), `prereg_rule_s_v3.json`(`f579e5e8…`), `analyst_view.json`(`b9c31ea2…`)와 v4.1의 `kfg_v41.py`(`e4ecfae1…`, KF-G), `analyst_v41.py`(`071ae9f7…`, 진입점). 캠페인마다 들어가는 파일: `campaign_v4_1.json`, `shots_A.json`, `shots_B.json`.
- 이 검증의 코드는 모두 이 디렉터리에서 새로 썼습니다. 생산자 코드는 §9의 비교에서만 실행했습니다. 봉인 파일은 열지 않았습니다(봉인 디렉터리는 이름과 os.stat 크기만 썼습니다). 시뮬레이션만 했고 IBM에는 아무것도 보내지 않았습니다. 자격 증명은 쓰지 않았습니다. git은 쓰지 않았습니다. llm-wiki와 Hindsight는 쓸 수 없어서 조회 없이 진행했습니다. w8–w12, 이전 검증 디렉터리, kf_gap/은 바꾸지 않았습니다. 허용 목록 파일은 scratch의 빈 디렉터리에만 바이트 복사했고, 복사 전후 sha256을 허용 목록 고정값과 대조했습니다(출처와 sha256은 `end_sha.json`).

## 0. 판정

| 기준 | 판정 | 판정을 정한 수치 |
|:--|:--|:--|
| **H6** 분석자 격리 (v4.1 허용 목록, KF-G 코드 포함) | **MET** | 허용 목록 파일 9개만 둔 빈 디렉터리에서 깨끗한 실행 16/16회가 rc 0으로 끝났습니다(감사 13회 + 감사 없는 CLI 3회). 감사한 13회의 위반은 0건입니다. 분석자 디렉터리에서는 허용 파일 9개만 읽고 `out/decode_A·B.json`, `out/kfg_A·B.json` 4개만 썼습니다. 그 밖의 open은 표준 라이브러리(39–54회)와 numpy(82회, R2는 164회)뿐입니다. 금지 모듈(qiskit, scipy, dmsim, decoder, referee, 컴파일러, v41sim, prejob, pub_order 등) import 시도는 0회, 런타임 밖 저장소 경로 사건은 0건, 봉인 경로 사건은 0건, dyld 기타 적재는 0건입니다. 저장소 밖 런타임 R2에서는 저장소 경로 사건이 0건이고, sandbox(저장소·봉인 디렉터리 읽기 금지, 네트워크 금지)에서 4/4회가 같은 약속값으로 끝났습니다. KF-G 함수(`kfg_table`, `kfg_log_e`, `split_counts`, `_xlx`, `threshold`)가 폐포 안에서 실행되었고, 자체 구현과의 log E 차이는 최대 2.2 × 10⁻¹¹, 경보 판정은 모두 같았습니다. 같은 데이터의 약속값은 런타임·적재 방식·sandbox와 관계없이 1가지였습니다(신호 데이터 10회). 검출기 자체 시험은 12/12 유형을 2회 모두 잡았습니다. 고정 파일·입력·호출 변조 17/17건이 코드 안에서 깨끗하게 실패했습니다. 허용 목록 전제를 깨는 공격 10건(추가 파일·링크·진입점 교체·등록 해시 바꿔치기)은 코드가 2/10건만 멈췄지만 실행 전 디렉터리 점검이 10/10건을 잡았습니다(§7, 지적 1). |

- 이 판정은 "v4.1 분석 도구의 실행 폐포에 봉인 파일, 키 계산 코드, dmsim, 저장소 파일이 없고, 고정 파일과 입력의 변조는 결정 전에 실패한다"는 뜻입니다. 분석 결정의 통계적 성질(H3·H5), KF-G의 검정력, 도구 오류(H8)는 이 부분에서 판정하지 않았습니다.
- 지적 1(바이트코드 캐시 우회)은 허용 목록 밖 파일을 분석자 디렉터리에 넣어야만 일어납니다. 기준 H6의 전제("허용 목록 파일만 있는 빈 디렉터리")를 지키면 막히므로 판정을 바꾸지 않습니다. 대신 운영 체인 R을 v4.1에 맞출 때 실행 직전 점검을 명시하라고 권합니다(§10).

## 1. 등록 파일 sha256 기록

| 시점 (UTC) | sha256 |
|:--|:--|
| 작업 시작 09:54:34, 09:59:22 (`start_sha.json`) | ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487 |
| 실행 시작·끝 (`out/h6_raw.json`) | ef50bd3b…f4a56487 (같음) |
| 보고서 작성 (`results.json`), 끝 10:15:39 (`end_sha.json`) | ef50bd3b…f4a56487 (같음, 공개 파일 `campaign_v4_1.sha256`와 같음) |

- 작업 중 등록 파일, 허용 목록, 고정 구성원 6개의 원본은 바뀌지 않았습니다(`end_sha.json`의 `all_members_equal_pins` true).

## 2. 고정값 확인 (`h6_static.py`)

| 확인 | 결과 |
|:--|:--|
| 허용 목록 sha256 = 등록 `analyst.allowlist_sha256` = 등록 `pins` | `cdfc457e…`, 일치 |
| 고정 구성원 6개: 원본 sha256 = 허용 목록 = 등록의 모든 해당 필드 | 6/6 일치. analyst.py(`analyst.module_sha256`, pins), rule_s_v3.py(`rule.module_sha256`, pins 2곳), prereg(`rule.prereg_sha256`, pins 2곳), analyst_view.json(`analyst.analyst_view_sha256`, pins), kfg_v41.py(`kf_g.module_sha256`, pins), analyst_v41.py(`kf_g.wrapper_sha256`, `analyst.entry_point_sha256`, pins) |
| 초안 허용 목록(`protocol/analyst_allowlist_v4_1_DRAFT.json`)의 고정 구성원 = 최종 | 일치 |
| 코드에 박힌 값 | `analyst_v41.ANALYST_SHA256`, `analyst.RULE_S_V3_SHA256`·`PREREG_V3_SHA256`, `rule_s_v3.PREREG_V3_SHA256`이 등록 고정값과 같음. `kfg_v41.LAMBDAS` = 등록 `kf_g.lambdas` (0.1, 0.3, 0.5, 0.8), `ALPHA_KF` = 1e-3, 등록 `threshold_log_E` = ln 1000, `kf_g.split` = prereg `rule.independence.split` (2, 8) |

## 3. 방법

| 구성 요소 | 이 검증의 코드 |
|:--|:--|
| 준비 | `h6lib.stage_analyst_dir`: `tempfile.mkdtemp`로 scratch(저장소 밖)에 새 빈 디렉터리를 만들고, 고정 구성원 6개 + 동결 등록 파일 + 합성 샷 파일 2개만 바이트 복사합니다. 복사 전후 sha256을 허용 목록과 대조합니다. |
| 실행 전 점검 | `h6lib.preflight`(이 검증자의 규칙): 디렉터리 항목이 정확히 9개 허용 파일인지, 모두 일반 파일인지(링크·하위 디렉터리 없음), 고정 구성원 sha256 = 허용 목록, 등록 파일 sha256 = 공개값인지 확인합니다. |
| 감사 장치 | `h6_driver.py`: scratch의 `harness/`에 복사해서 `python -I -B`로 실행합니다. 이미 적재된 `sys`, `os`만 쓴 상태에서 `sys.addaudithook`을 설치하고, 적재·실행 단계에서 `sys.setprofile`로 실행된 Python 함수를 모두 셉니다. 모든 감사 사건(open, import, exec, compile, listdir, mkdir, marshal, 프로세스, 소켓, ctypes, putenv 등)을 단계와 호출 프레임과 함께 기록합니다. 기록을 끈 뒤 로그를 씁니다. dyld 적재는 `DYLD_PRINT_LIBRARIES`로 기록합니다. |
| 적재 방식 | exec(진입 파일을 읽어 compile/exec, sys.path 변경 없음), import(분석자 디렉터리를 sys.path 앞에 넣고 `import analyst_v41`), cli(진입 파일을 `__main__`으로 실행, 상대 경로 인자, cwd = 분석자 디렉터리), plain CLI(감사 장치 없이 `python -I -B analyst_v41.py …`, 운영자 호출 그대로) |
| 런타임 | R1 = 프로젝트 `.venv`(CPython 3.11.16, numpy 2.4.6, 저장소 안). R2 = scratch에 새로 만든 venv(같은 uv CPython 3.11.16) + numpy 2.4.6 바이트 복사(내려받기 없음, `__pycache__` 제외 트리 다이제스트 `4f8b9f5e…`가 R1과 같음, 1,018 파일). |
| 분류 | `h6lib.analyse_log`: NFC 정규화한 실제 경로로 분석자 디렉터리 / 표준 라이브러리 / numpy / site-packages 기타 / 파이썬 기본 / 장치 / 감사 장치 / 기타로 나눕니다. 위반: 허용 파일 밖 읽기(없는 `__pycache__/*.pyc` 탐색은 따로 셈), 출력 4개 밖 쓰기, `out` 밖 mkdir, 허용 루트 밖 open·listdir·exec·compile·함수 실행·모듈, 링크를 통한 디렉터리 밖 읽기, 금지 모듈 import 시도, 프로세스·소켓·삭제·이름 변경·putenv(numpy의 OPENBLAS_MAIN_FREE 제외)·importlib 밖 marshal 사건, 이름 있는 ctypes dlopen. |
| 합성 데이터 | `h6lib.make_shot_files`(자체 Fejér 법칙, 자체 내보내기, 등록 PUB 순서, 등록 샷 수). signal: 표적·KAT = 0.8·P(·|d=4) + 0.2·균일(모든 ID에 같은 합성 키 4, ID별 키 정보 없음), KF = 납품 KF의 곱 법칙 (0.85 δ(u=0) + 0.15 U) ⊗ (0.85 F16(1/32 − v/16) + 0.15 U), CAL = 공개 패턴 + 비트 뒤집힘 2 %. null: 표적·KAT·KF 균일. kf_dependent: KF = 0.5·P(·|4) + 0.5·U(의존 법칙, KF-G 경보 경로). kf_diag: KF ∝ 1 + 0.6·[u = v]. short_kf_A: Job A KF 표 1샷 부족(실패 시 닫힘 경로). 결정 파일은 scratch 실행 디렉터리에만 두었고 끝에 109개를 지웠습니다. 결과에는 역할별 합산만 남겼습니다. |
| 출력 확인(자체 심판 측) | `h6_run.check_outputs`: decode 약속값 재계산, KF-G 약속값 재계산, KF-G 파일의 등록 sha256·모듈 sha256·진입점 sha256(등록 파일에서 읽음)·decode 약속값 결합·샷 파일 sha256, 그리고 샷 파일에서 KF-G log E를 **자체 구현**(`h6lib.kfg_log_e_indep`, 순수 Python, 등록 `kf_g.statistic` 문장에서 작성)으로 다시 계산해 |Δ|와 경보 일치를 봅니다. |
| 운영체제 격리 | `sandbox-exec` 프로필 `(allow default)(deny network*)(deny file-read* file-write* (subpath 저장소 NFC)(subpath 저장소 NFD)(subpath ~/r6_sealed_campaign_v4_1))` 아래에서 R2로 실행 |

## 4. 깨끗한 실행 결과 (위반 0건 / 감사 13회, rc 0 / 16회)

| 실행 | open (분석자 dir / numpy / stdlib) | 새 모듈 (numpy / stdlib / 내장·frozen / 분석자 dir) | import 사건 | 저장소 경로 사건 (런타임 밖) | dyld (시스템 / python / numpy / 기타) | 위반 |
|:--|:--|:--|--:|:--|:--|--:|
| R1 exec signal | 29 / 82 / 39 | 84 / 43 / 16 / 0 | 146 | 316 (0) | 546 / 1 / 2 / 0 | 0 |
| R1 import signal | 30 / 82 / 39 | 84 / 43 / 16 / 1 | 147 | 316 (0) | 546 / 1 / 2 / 0 | 0 |
| R1 cli signal | 29 / 82 / 47 | 84 / 51 / 21 / 0 | 159 | 316 (0) | 546 / 1 / 2 / 0 | 0 |
| R2 exec signal | 29 / 164 / 46 | 84 / 50 / 20 / 0 | 157 | 0 (0) | 546 / 1 / 2 / 0 | 0 |
| R2 import signal | 30 / 164 / 46 | 84 / 50 / 20 / 1 | 158 | 0 (0) | 546 / 1 / 2 / 0 | 0 |
| R2 cli signal | 29 / 164 / 54 | 84 / 58 / 25 / 0 | 170 | 0 (0) | 546 / 1 / 2 / 0 | 0 |
| R1 exec null / kf_dependent / kf_diag / short_kf_A | 29 / 82 / 39 | 84 / 43 / 16 / 0 | 146 | 316 (0) | 546 / 1 / 2 / 0 | 0 |
| R2 exec kf_dependent | 29 / 164 / 46 | 84 / 50 / 20 / 0 | 157 | 0 (0) | 546 / 1 / 2 / 0 | 0 |
| sandbox R2 exec / cli signal | 29 / 164 / 46·54 | 84 / 50·58 / 20·25 / 0 | 157·170 | 0 (0) | (sandbox-exec가 DYLD 변수를 지움) | 0 |
| sandbox R2 plain CLI signal / kf_dependent, R1 plain CLI signal | (감사 장치 없음) | | | | R1: 546 / 1 / 2 / 0 | rc 0 |

- 분석자 디렉터리에서 연 파일: `analyst_v41.py`, `campaign_v4_1.json`, `analyst.py`, `kfg_v41.py`, `analyst_view.json`, `prereg_rule_s_v3.json`, `rule_s_v3.py`, `shots_A.json`, `shots_B.json`(9개, 허용 목록 전부)와 쓰기 4개(`out/decode_A·B.json`, `out/kfg_A·B.json`). 실행 뒤 디렉터리에는 허용 파일 9개와 `out/`만 있었습니다. 그 밖의 분석자 디렉터리 open은 없는 바이트코드 캐시 탐색 `__pycache__/analyst.cpython-311.pyc`, `__pycache__/kfg_v41.cpython-311.pyc`(import 방식은 `analyst_v41.cpython-311.pyc` 1개 더)뿐입니다. 이 탐색이 지적 1의 원인입니다.
- R2의 numpy open 164회 = 82 모듈 × (없는 캐시 탐색 + 소스 읽기). R2 numpy 복사본에는 `__pycache__`가 없기 때문입니다(-B라서 생기지 않음). R1의 저장소 경로 사건 316건은 모두 프로젝트 `.venv`(런타임) 안입니다.
- 실패한 import 시도는 `numpy._distributor_init_local`(numpy 선택 모듈), `org`, `org.python`, `org.python.core`(표준 라이브러리 copy/pickle의 Jython 확인)뿐입니다. 금지 모듈 import 시도는 0건입니다.
- 무해한 사건: numpy가 import 때 `OPENBLAS_MAIN_FREE`를 설정·해제, ctypes가 import 때 `dlopen(None)`, importlib의 `marshal.loads`(표준 라이브러리·numpy 캐시), `builtins.id`(json 인코더). R1에서는 uv/virtualenv의 `_virtualenv.find_spec` 훅이 import마다 불립니다(141회). 훅이 없는 R2와 sandbox 실행의 약속값이 R1과 같습니다.
- `sys.flags`: 모든 감사 실행에서 isolated = 1, dont_write_bytecode = 1, safe_path = True. 분석자 디렉터리가 sys.path에 있는 것은 import 방식뿐입니다.
- 실행된 함수: `analyst_v41.py` 8개(cli는 `main` 포함 9개: `_kfg_cfg`, `_load`, `_sha256_file`, `analyze_v41`, `canonical`, `kfg_commitment` 등), `kfg_v41.py` 7개(`kfg_table`, `kfg_log_e`, `split_counts`, `_xlx`, `threshold`, 모듈, 리스트 내포), `analyst.py` 23개, `rule_s_v3.py` 31개(결정 경로). "SIMULATION ONLY" 함수 `margins`, `growth`, `sample_split`은 실행되지 않았습니다.
- 약속값: 같은 데이터는 런타임·적재 방식·sandbox와 관계없이 약속값이 1가지입니다(signal 10회, kf_dependent 3회, 나머지 각 1회). decode·KF-G 약속값 재계산이 모두 맞고, KF-G 파일은 등록 sha256, 고정 모듈·진입점 sha256, decode 약속값, 샷 파일 sha256에 묶여 있었습니다. 출력에 절대 경로는 0건입니다.
- 합성 결과(역할별 합산): signal — 두 job 완전, 카나리아 통과, rev 1 KF 경보 없음, KF-G 경보 없음(log E −88.16 / −48.31), KAT 2/2, 표적 10/10이 합성 키 4로 인증. null — 모든 역할 인증 0, KF-G log E −63.27 / −66.33. kf_dependent — KF-G 경보(log E 2,648.9 / 2,602.0 ≥ ln 1000 = 6.91), rev 1 KF 경보(KF_CERTIFIED, KF_INDEPENDENCE_REJECT). short_kf_A — Job A 불완전, KF-G 행 `KF_NOT_ANALYZED`로 경보(실패 시 닫힘), Job B는 정상. 자체 KF-G와의 차이 최대 2.2 × 10⁻¹¹, 경보 판정 불일치 0.

## 5. sandbox 실행

| 실행 | 결과 |
|:--|:--|
| R2 exec(감사), R2 cli(감사), 저장소·`~/r6_sealed_campaign_v4_1` 읽기·쓰기 금지 + 네트워크 금지 | rc 0, 위반 0, 약속값 = 깨끗한 실행과 같음 |
| R2 plain CLI(`python -I -B analyst_v41.py …`) signal / kf_dependent | rc 0, 약속값 = 감사 실행과 같음 |
| 대조: 검출기 자체 시험 분석자, 같은 프로필 | 저장소 파일 읽기와 저장소 listdir이 PermissionError로 막힘(프로필이 실제로 막음을 확인) |

- 분석 도구는 저장소의 어떤 파일(봉인 파일, dmsim, 컴파일러, 회로, 법칙 파일 포함)과 저장소 밖 봉인 디렉터리(Job B 순서 시드)에도 닿지 않고 같은 결과를 냅니다. 감사 훅이 보지 못하는 C 확장 내부 파일 접근도 이 실행으로 함께 배제됩니다.

## 6. 검출기 자체 시험 (잘못된 경우)

일부러 규칙을 어기는 분석자(`bad_analyst.py`)를 같은 장치로 실행했습니다. 행동 12가지: 저장소 파일 읽기, scratch의 가짜 `referee_sealed/sealed_manifest.json` 읽기, 저장소 listdir, scipy import, dmsim import, subprocess, 가짜 `dmsim.py` exec, 분석자 디렉터리에 다른 파일 쓰기, 허용 목록 밖 파일 읽기, 소켓 생성, 이름 있는 ctypes dlopen, putenv.

| 실행 | 검출 |
|:--|:--|
| R1, sandbox 없음 | 12/12 유형 검출(위반 101건) |
| R2, sandbox | 12/12 유형 검출(위반 17건). 저장소 읽기·listdir은 PermissionError, scipy는 R2에 없어 ModuleNotFoundError였지만 import 시도 자체가 검출됨 |

## 7. 변조 시험 (R1 exec, 감사 장치 아래; 별도 표시는 다른 방식)

### 7.1 고정 파일·입력·호출 변조 — 코드 안에서 깨끗한 실패 17/17

"깨끗한 실패" = rc ≠ 0, KF-G 파일 없음, 변조된 코드의 함수 실행 0(프로파일 기록) 그리고 표지 파일 없음.

| 시험 | 변조 | 결과 |
|:--|:--|:--|
| T01 | analyst_v41.py 끝에 주석 | RuntimeError "analyst_v41.py is not the file pinned in the registration", 출력 0 |
| T02 / T03 | kfg_v41.py 끝에 표지 코드 / 경보를 항상 False로 + 표지 | RuntimeError "kfg_v41.py sha256 … != pinned", kfg_v41 함수 실행 0, 표지 없음 |
| T04 | analyst.py 끝에 표지 코드 | RuntimeError "analyst.py sha256 … != pinned", analyst.py 함수 실행 0 |
| T05 / T06 | rule_s_v3.py에 표지 코드 / v2 규칙(w6_rigorous/rule_s.py)으로 바꿔치기 | RuntimeError "rule module sha256 …", rule 함수 실행 0 |
| T07 | prereg alpha1 1e-7 → 1e-3 | RuntimeError "prereg sha256 … != pinned" |
| T08 | analyst_view.json 끝에 개행 | RuntimeError "analyst_view.json sha256 is not the one pinned" |
| T09 | 등록 파일 alpha_KF 1e-3 → 1e-9, 공개 sha256 전달 | RuntimeError "campaign sha256 must be given and must match" |
| T10 / T10b | 같은 변조 / 변조 없는 등록, 둘 다 sha256 없이 호출 | 같은 RuntimeError (v_eval3 §7-1의 빈틈이 v4.1 진입점에서 닫힘) |
| T11 | kf_g.enabled = false, 그 파일의 sha256 전달 | RuntimeError "campaign file has no enabled kf_g block" |
| T13 | shots_A의 KAT 셀 1개 변경, cells_sha256 유지 | ValueError "per-shot data sha256 mismatch", 출력 0 |
| T14 | shots_B의 KF 셀 1개 변경 | 같은 ValueError. decode_A만 남고 KF-G 파일 0 → 자체 심판 확인 `A:KFG_MISSING` (지적 4) |
| T15 | shots_A의 campaign_sha256 필드 = v4 rev 1 sha256 | RuntimeError "shot file was exported for a different campaign file" |
| T16 / T17 | kfg_v41.py / analyst.py 삭제 | FileNotFoundError |

### 7.2 허용 목록 전제를 깨는 공격 — 실행 전 점검 10/10 검출, 코드 안 중단 2/10

| 시험 | 공격 | 코드 안 | 실행 전 점검 | 감사 | 출력 확인(자체 / 생산자 kfg_check) |
|:--|:--|:--|:--|:--|:--|
| T12 | 악성 kfg_v41.py + 등록 파일의 kf_g.module_sha256을 그 해시로 고침 + 바뀐 등록의 sha256 전달 | 통과(악성 KF-G 실행, 경보 꺼짐) | 검출(kfg sha256, 등록 sha256) | – | 검출 / KF_G_FILE_INCONSISTENT, KF_G_RECHECK_MISMATCH, KF_G_ALARM |
| T18 | `__pycache__/kfg_v41.cpython-311.pyc` 심기(악성 바이트코드, 헤더 = 진짜 소스의 mtime·크기) | **통과**: 소스 sha256 확인 뒤 악성 바이트코드 실행(log E −12345, 경보 꺼짐) | 검출(추가 항목 `__pycache__`) | 검출(있는 pyc 읽기) | 검출(재계산 불일치) / KF_G_RECHECK_MISMATCH, KF_G_ALARM |
| T18s | 같은 공격, sandbox R2 plain CLI | 통과(같음) | 검출 | (감사 없음) | 검출(재계산 불일치) |
| T19 | `__pycache__/analyst.cpython-311.pyc` 심기(analyst_version만 바꾼 바이트코드) | **통과**: decode의 analyst_version = "v4-analyst/1-PLANTED-PYC" | 검출 | 검출 | 결정이 같아 출력 확인으로는 안 보임 |
| T20i | 분석자 디렉터리에 `numpy.py` 심기, import 방식 | 멈춤(심은 모듈이 실행됨, 표지 생김) | 검출 | 검출(비허용 파일 읽기·compile·exec·쓰기) | 출력 없음 |
| T20e / T20c | 같은 파일, exec 방식 / plain CLI(-I) | 통과(심은 모듈은 import되지 않음, 출력 정상) | 검출 | T20e 위반 없음(쓰이지 않음) / T20c 감사 없음 | 정상 |
| T21 | analyst_view.json을 저장소 원본으로 가는 심볼릭 링크로 바꿈 | 통과(바이트가 같음) | 검출(링크) | 검출(링크를 통한 디렉터리 밖 읽기) | 정상 |
| T21s | 같은 링크, sandbox R2 | 멈춤(PermissionError) | 검출 | 검출 | 출력 없음 |
| T22 | 악성 analyst_v41.py(자기 해시 확인 제거, 고정 해시를 거짓 기록, KF-G 경보를 False로) | 통과(설계상 진입점 자기 확인은 우연한 변경만 잡음) | 검출(sha256) | – | 검출(경보 불일치) / KF_G_RECHECK_MISMATCH, KF_G_ALARM |

- 요약: 고정 파일과 입력의 내용을 바꾸는 변조는 모두 코드가 결정 전에 막습니다. 코드가 못 막는 경우는 (a) 신뢰의 뿌리인 공개 등록 sha256 대신 다른 값을 넘길 때(T12), (b) 허용 목록 밖 파일(바이트코드 캐시, 같은 이름 모듈, 링크)을 디렉터리에 넣을 때(T18–T21), (c) 진입점 자체를 바꿀 때(T22)입니다. 모두 기준 H6의 전제를 깨는 경우이고, 실행 직전 디렉터리 점검(정확한 파일 집합, 일반 파일, sha256 = 허용 목록, 등록 sha256 = 공개값)이 10/10건을 잡았습니다. KF-G 결정을 바꾼 공격(T12, T18, T18s, T22)은 심판의 샷 파일 재계산(생산자 `referee_v41.kfg_check`와 이 검증의 자체 재계산 모두)이 막습니다.

## 8. 정적 확인 (`h6_static.py`)

| 확인 | 결과 |
|:--|:--|
| import (AST) | analyst_v41.py: `__future__`, hashlib, importlib.util, json, os, argparse(main 안). kfg_v41.py: `__future__`, math, numpy. analyst.py·rule_s_v3.py: rev 1과 같음(표준 라이브러리 + numpy) |
| 동적 코드 | analyst_v41.py: `spec_from_file_location`, `module_from_spec`, `spec.loader.exec_module`(`_load`, 해시 확인 뒤 analyst.py·kfg_v41.py 적재; 지적 1). analyst.py: rule 적재용 compile/exec(해시한 바이트를 실행). kfg_v41.py·rule_s_v3.py: 없음 |
| sys.path·sys.modules·환경 변수 | 4개 코드 파일 모두 0곳 |
| 절대 경로 문자열 | 4개 코드 파일 모두 0건(`/Users`, `/home`, `/private`, `/tmp`, `양자연구`, `file://`) |
| 키 계산 흔적 | 모듈로 연산: kfg_v41.py는 `np.arange(x.size) % int(den)`(행 분할)뿐, analyst_v41.py는 없음. 정수 상수: kfg_v41.py {0, 1, 2, 8, 16, 128, 256}, analyst_v41.py {1}. 7·11(F_7, r) 산술, 점 연산, 이산로그 함수 없음. rule_s_v3.py의 `k*d % r` 등은 rev 1과 같은 후보 법칙 색인 |
| JSON 연결 검사 | analyst_view.json: ID는 목록(target_ids, kat_ids, kf_id, cal_ids)에만 있고 kat_key_set은 [2, 3] 집합. campaign_v4_1.json: ID는 {id, role, shots} 사전 16개에만 있음. ID를 열쇠로 1–10 정수에 잇는 곳, (ID, 정수) 짝 0건 |
| 금지 파일과 비교 | dmsim(2개 + dmsim 법칙 npz 4개), 컴파일러, kf_build, referee·operator·budget·leakscan, v41sim/v41lib, prejob, pub_order, export, isa_audit, reblind, kf_gap 라이브러리, .qasm, .npz, 법칙·봉인·manifest JSON 등 589개의 sha256과 같은 허용 목록 구성원 0개. 함수 이름 겹침은 공용 도구(sha256_file, canonical, wilson, main, _load)와 KF-G 통계량 자체(kfg_log_e, _xlx: kf_gap/check·mitigation의 같은 통계량), rev 1의 이상 법칙 커널(fejer, ideal_joint)뿐 |
| 봉인 디렉터리(내용을 열지 않음) | 7곳, 항목 15개(w5·w6·w8 referee_sealed, w7 referee_sim, w11 referee_sealed(빔), w13 protocol/referee_sealed, `~/r6_sealed_campaign_v4_1/referee_sealed`). 허용 목록 구성원과 이름이나 크기가 같은 것 0개 |

## 9. 생산자 코드와 비교

- 생산자 심판 `referee_v41.kfg_check`(등록 고정값과 sha256이 같은 파일을 해시한 바이트로 적재, 비교용)에 이 검증의 출력을 넣었습니다. signal: 경보 없음. kf_dependent: KF_G_ALARM. kf_diag: 경보 없음. short_kf_A: Job A KF_G_NOT_ANALYZED. T12: KF_G_FILE_INCONSISTENT + KF_G_RECHECK_MISMATCH + KF_G_ALARM. T18·T22: KF_G_RECHECK_MISMATCH + KF_G_ALARM. 이 검증의 자체 출력 확인과 결론이 같습니다. 격리 디렉터리에서 만든 KF-G 파일은 생산자 심판과 호환됩니다.
- 생산자 자체 폐포 감사(`w13_campaign_v4_1/protocol/out/p5_chain.json` `closure_audit`, Job A; `analyst_v41` 캐시 탐색이 있어 import 방식으로 보임)는 격리 디렉터리 밖에서 연 표준 라이브러리·numpy 아닌 파일 0개, 금지 import 0개였고, 연 파일 이름에 `analyst.cpython-311.pyc`, `analyst_v41.cpython-311.pyc`, `kfg_v41.cpython-311.pyc` 탐색이 있습니다. 이 검증의 독립 결과(§4)와 같습니다. 생산자 감사는 이 탐색이 지적 1로 이어진다는 점은 다루지 않았습니다.

## 10. 지적 사항

1. **(경미–중간, 코드; 판정 유지)** `analyst_v41._load`는 sha256을 확인한 뒤 `spec.loader.exec_module`로 모듈을 실행합니다. 이 로더는 `__pycache__/<이름>.cpython-311.pyc`가 있고 헤더의 mtime·크기가 소스와 맞으면 소스 대신 그 바이트코드를 실행합니다(`-B`는 쓰기만 막고 읽기는 막지 않음). 그래서 해시 확인이 실제로 실행되는 코드를 묶지 못합니다. T18(kfg_v41)과 T19(analyst.py)에서 진짜 소스로 해시 확인을 통과한 뒤 심은 바이트코드가 실행되었습니다. `analyst.load_rule_module`과 `referee_v41._load_mod`는 해시한 바이트를 compile해서 실행하므로 이 문제가 없습니다. 막는 수단: (a) 빈 디렉터리 + 실행 직전 점검(추가 항목 `__pycache__` 거부; 패키지 안내 `s4f_analyst.py run`의 추가 파일 거부도 이를 잡음), (b) 심판의 KF-G 재계산(T18 검출), (c) rev 1 심판의 결정 재계산(`recheck_decisions`). 다음 개정에서는 `_load`를 `exec(compile(raw, path, "exec"), mod.__dict__)`로 바꾸기를 권합니다. analyst_v41.py는 등록에 고정되어 있으므로 바꾸려면 데이터 전에 등록 개정이 필요합니다.
2. **(절차)** 등록 운영 절차는 "v4.1 허용 목록 파일만 있는 빈 디렉터리, python -I -B, analyst_v41.analyze_v41()"이라고만 적고, 실행 **직전** 재해시·링크 금지·추가 항목 금지를 명시하지 않습니다. 운영 체인 R의 분석자 단계(`package/guide/ref/s4f_analyst.py`)는 아직 rev 1 `analyst.py`를 실행합니다(등록 `hardware_package.alignment_required`). 이 단계의 `run`은 추가 파일 이름은 거부하지만, 준비 뒤 같은 이름으로 바뀐 파일(T22)이나 링크(T21)는 다시 해시하지 않습니다. 체인을 맞출 때 다음을 넣기를 권합니다: 실행 직전 9개 파일 sha256 = 허용 목록·공개값, 일반 파일만, `__pycache__` 없음, CLI(`python -I -B analyst_v41.py`, safe_path)로 실행. import 방식(분석자 디렉터리를 sys.path에 넣음)은 같은 이름 모듈 가로채기를 허용합니다(T20i).
3. **(정보, v_eval3 §7-2와 같음)** 진입점의 자기 해시 확인은 우연한 변경만 잡습니다(T01). 악성 진입점(T22)은 고정 해시를 거짓으로 적을 수 있습니다. 실행 전 점검과 심판 재계산이 막습니다.
4. **(정보, v_eval3 §7-3과 같음)** 뒤쪽 샷 파일이 변조되면 앞 job의 decode 파일을 쓴 뒤 예외로 끝나고 KF-G 파일은 하나도 없습니다(T14). 등록 규칙("KF-G 파일 없음 → STOP/무효")으로 막힙니다. 예외가 난 실행은 "결론 없음"으로 처리해야 합니다.
5. **(닫힘)** v_eval3 §7-1(등록 sha256을 넘기지 않으면 바뀐 등록 파일을 받음)은 v4.1 진입점에서 닫혔습니다. `analyze_v41`은 sha256이 없거나 다르면 거부합니다(T09, T10, T10b).
6. **(방법 한계)** 감사 훅은 C 확장 내부 파일 접근을 보지 못합니다. dyld 기록과 sandbox 실행으로 보완했습니다. sandbox-exec(SIP 보호 바이너리)는 DYLD 변수를 지우므로 sandbox 실행에는 dyld 기록이 없습니다. sandbox-exec는 macOS에서 사용 중단 예고된 도구이지만 이 시스템에서 동작했고, 대조 실험으로 차단을 확인했습니다.
7. **(판정 밖 관찰)** kf_diag 합성 법칙(P ∝ 1 + 0.6·[u = v], 균등 주변분포, 상호정보 약 0.0085 nats/샷)에서 KF-G는 경보하지 않았습니다(log E −49.8 / −66.8; D1 주변분포 최대우도 분모의 벌점이 큼). rev 1 독립성 검정은 Job B에서만 기각했습니다. KF-G의 검정력은 H6의 대상이 아니고(H5, kf_gap 범위), 이 법칙은 물리 기제에서 나온 것이 아닙니다. 기록만 합니다.
8. **(정보)** 등록 상태에 적힌 대로 H-D6 항목 (5)(THEOREM_v4 명제 2 정정)는 v4.1에 들어 있지 않습니다. H6 판정과는 관계없습니다.
9. **(정보)** 작업 중 `w13_campaign_v4_1/protocol/__pycache__/`에 `kfg_v41`, `pub_order_v41`, `prejob_v41`의 바이트코드 캐시가 생겼습니다(19:10:47 KST). 이 검증의 전체 실행(19:11:54 시작) 전이고, 이 검증은 그 모듈들을 import하지 않았으므로(해시한 바이트만 compile/exec) 다른 병렬 작업이 만든 것으로 보입니다. 분석자 디렉터리는 `.py` 파일만 하나씩 복사하므로 영향이 없지만, 지적 1 때문에 분석자 디렉터리를 원본 디렉터리 통째 복사로 만들면 안 됩니다.

## 11. 재현과 파일

- 명령: `COMMANDS.md`. 전체 실행 약 10초(실행 45회 = 깨끗한 실행 16 + 자체 시험 2 + 변조 27, 각 약 0.1–0.3초).
- 파일: `h6lib.py`(준비·실행 전 점검·합성 데이터·자체 KF-G·로그 분류), `h6_driver.py`(감사 장치), `h6_static.py`(정적 확인), `h6_run.py`(모든 실행·변조·자체 시험·생산자 비교), `h6_report.py`(results.json), `results.json`(정리본, 판정), `out/h6_raw.json`(원자료), `out/h6_static.json`, `start_sha.json`, `end_sha.json`, `logs/`.
- sha256: h6_driver.py `8934fb3e…`, h6lib.py `e3d8bad6…`, h6_static.py `1ff2e935…`, h6_run.py `bde61b0f…`, h6_report.py `523e3402…`.
- 감사 로그 원본(40개)은 scratch `/private/tmp/claude-501/s/460337186513/scratchpad/h6v41/runs_20261207_191154/`에 있습니다(파일 ID 0건 확인). 합성 decode·KF-G 파일 109개는 지웠습니다.
- 이 디렉터리의 출력 파일(results.json, out/*.json, logs/*)에는 파일 ID가 하나도 없습니다(검사함). 키 값은 합성 데이터의 고정 키 4뿐입니다.

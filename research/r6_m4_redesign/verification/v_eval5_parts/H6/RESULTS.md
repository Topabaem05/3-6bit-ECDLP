# V-eval5 H6 — 캠페인 v4.2 분석자 격리와 C3 독립 검증

- 작성일: 2026-12-08 (KST) · 역할: 독립 검증자 H6 · 디렉터리: `research/r6_m4_redesign/verification/v_eval5_parts/H6/`
- 대상 등록: `w14_campaign_v4_2/campaign_v4_2.json`, sha256 `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3`.
- 대상 허용 목록: `w14_campaign_v4_2/analyst_allowlist_v4_2.json`, sha256 `65e69fe3…4d583fc6`. 고정 구성원 6개(`analyst.py`, `rule_s_v3.py`, `prereg_rule_s_v3.json`, `analyst_view.json`, `kfg_v41.py`, `analyst_v41.py`)와 캠페인마다 들어가는 등록 파일, `shots_<job>.json`.
- 대상 C3 규칙: 허용 목록 `directory_check_C3`, 등록 `operator_chain.analyst_directory_C3`, 고정된 운영 체인 `integrate/chain/guide/ref/s4f_analyst.py`(sha256 `f5057b11…` = 등록 고정값).
- 이 검증의 코드는 모두 이 디렉터리에서 새로 썼다. 생산자 코드는 두 가지로만 썼다. (1) 비교용: 고정값과 같은 바이트의 `s4f_analyst.c3_check`. (2) 시험 대상: 등록된 운영 경로(`s0_preflight.py --rehearsal`, `s4f_analyst.py prepare/run/pack/record`)를 호출만 했다. 생산자 파일은 바꾸지 않았다.
- 시뮬레이션만 했다. IBM에는 아무것도 보내지 않았다. 자격 증명은 쓰지 않았다. 봉인 파일은 열지 않았다(봉인 디렉터리는 이름만 셌다). git은 쓰지 않았다. llm-wiki와 Hindsight는 쓸 수 없어서 조회하지 않았다. 안전 분류기 거부는 0건이다. THEOREM_v4_1.md나 그 내용을 다시 쓰는 문서는 쓰지 않았다.

## 0. 판정

| 기준 | 판정 | 판정을 정한 수치 |
|:--|:--|:--|
| H6-1 깨끗한 디렉터리 실행 + 자체 import·open 감사 | **MET** | 새 빈 디렉터리 실행 14/14회가 rc 0이다. 디렉터리에는 고정 구성원 6개, 등록 파일, `shots_<job>.json`만 있었다(자체 C3 검사: 실행 전 문제 0건, 실행 후 0건). 감사 실행 7회에서 위반 0건이다. 분석자 디렉터리에서 읽은 파일은 허용 파일 8개뿐이고, 쓴 파일은 `out/decode_<job>.json`, `out/kfg_<job>.json`뿐이다. 모듈은 표준 라이브러리 77개, numpy 84개, 내장·frozen 39개, uv 훅 1개(R1)다. 봉인 경로 사건 0건, 런타임 밖 저장소 경로 사건 0건, 금지 토큰 0건이다. 검출기 자체 시험은 12/12 유형을 두 번 모두 잡았다. sandbox 실행 5회(저장소, `~/r6_sealed_*`, 미끼 봉인 디렉터리 읽기·쓰기 금지, 네트워크 금지)의 약속값이 깨끗한 실행과 같다. 샷 파일 4개마다 (decode, KF-G) 약속값 쌍이 1가지다. sandbox 대조에서 금지 접근 6/6이 막혔다. 정적 확인: 구성원 6/6의 sha256이 원본 = 허용 목록 = 등록 필드 = 고정값이다. 금지 범주 파일 697개 중 구성원과 같은 파일 0개, ID-키 짝 0건이다. |
| H6-2 분석자 디렉터리에 심은 `__pycache__`/.pyc 거부 (C3) | **MET** | 고정 장치 묶음: 실행 전 바이트코드 19가지를 자체 검사 19/19, 고정된 생산자 `c3_check` 19/19가 거부했다. 실행 후 바이트코드 2/2도 거부했다. 등록 경로 `s4f run`: 5/5가 실행 전에 거부되었다(`out/` 없음, 공개 파일 없음). 실행 중에 생긴 바이트코드 3/3은 실행 후 거부되었다. `pack`도 거부했다. 효력 확인: C3가 없으면 심은 바이트코드가 4/4 공격에서 실행되었다. 이때 모든 원본은 고정 sha256을 유지했다. 예: 귀무 데이터에서 KAT 2개와 KF 1개를 키 7로 인증(정상: 0개), KF-G log E 5745.1 → −12345.0(경보 숨김). |
| H6-3 변조된 구성원·등록·샷 파일 거부 (C3) | **MET** | 실행 전 변조 16가지를 자체 16/16, 생산자 16/16이 거부했다. 실행 후 변조 6가지도 6/6, 6/6 거부했다. 대조 2/2는 통과했다. 등록 경로 `s4f run`: 구성원 6개, 등록 파일, 샷 파일에 1바이트 추가, 심볼릭 링크, 추가 파일, 삭제를 11/11 실행 전에 거부했다. 실행 중 변경 3/3은 실행 후 거부했다. 깨끗한 A·B 실행은 통과했고, 약속값이 내 깨끗한 실행과 같다. 경계: FIFO 구성원은 자체 검사가 거부하고, 생산자 검사는 멈춘다(실행 없음, 우회 아님). 같은 바이트의 하드 링크는 둘 다 통과시킨다(등록 규칙이 허용함). |
| **H6 종합** (v4.2 허용 목록) | **MET** | H6-1, H6-2, H6-3 모두 MET. 등록 sha256은 시작과 끝이 같고 공개값과 같다. |
| 범위 탐침(H6 기준 아님): 분석자 디렉터리 밖에서 C3를 우회할 수 없는가 | **NOT MET** | K27: 고정 `s4f_analyst.py`, `hwlib.py`와 바이트가 같은 사본 옆 `__pycache__`에 hwlib 바이트코드를 심었다. 그러자 분석자 디렉터리에 심은 kfg_v41 바이트코드가 C3를 통과해 실행되었다. 공개 파일에 KF-G log E −12345.0, 경보 False가 들어갔다(`-I`, `-I -B` 모두). `-X pycache_prefix=<빈 디렉터리>`에서는 거부되었다. 가이드는 체인 스크립트를 −B 없이 `$PY -I`로 86회(77줄) 실행한다. K26: `record`가 실행 후 거부된 쌍을 rc 0으로 공개 파일에 넣었다. K25: 실행 명령을 해시 검사 없는 `operator/analyst_<job>_prepared.json`에서 읽는다. 밖의 스크립트가 밖의 파일을 읽은 뒤 정상 분석을 돌리자 그대로 받아들여졌다. |

- 판정의 뜻: 등록된 분석 도구(`python -I -B analyst_v41.py`)는 허용 파일만 있는 빈 디렉터리에서 돈다. 그 실행 폐포에는 봉인 파일, 키 계산 코드, dmsim, 런타임 밖 저장소 파일이 없다. C3 검사는 분석자 디렉터리 안의 바이트코드, 추가 항목, 구성원 변조를 실행 전후에 거부한다.
- 범위 탐침 NOT MET은 H6의 정의(분석자 디렉터리)를 벗어난 경로다. 그래서 H6 판정을 바꾸지 않았다. 그러나 이 경로는 C3가 막으려는 것과 같은 종류의 우회다. 하드웨어 전에 고치기를 권한다(§7 지적 1–3).

## 1. 등록 파일 sha256 기록

| 시점 (UTC) | sha256 | 근거 |
|:--|:--|:--|
| 시작 2026-12-07T16:47:33Z | `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3` | `start_sha.json` (공개 파일 `campaign_v4_2.sha256`과 같음) |
| 각 실행 끝 | 같음 | `out/*.json`의 `registration_sha256_end` |
| 끝 2026-12-07T17:00:31Z | 같음 | `end_sha.json` (`equal_start` true) |
| 문서 작성과 scratch 정리 뒤 2026-12-07T17:03:01Z | 같음 | `shasum -a 256` (COMMANDS.md §9 뒤) |

## 2. 정적 확인 (`h6_static.py` → `out/static.json`)

| 확인 | 결과 |
|:--|:--|
| 허용 목록 sha256 | `65e69fe3…` = 등록 `analyst.allowlist_sha256` = `pins` = `freeze.allowlist` |
| 고정 구성원 6개 | 6/6: 원본 sha256 = 허용 목록 = 등록 필드(`analyst.module_sha256`, `analyst_view_sha256`, `entry_point_sha256`, `kf_g.module_sha256`, `kf_g.wrapper_sha256`, `rule.module_sha256`, `rule.prereg_sha256`) = `pins` |
| v4.1 구성원과 같은가 | 같음(파일, 출처, sha256, 종류). 허용 목록의 출처 `base_sha256`(cdfc457e…)도 v4.1 파일과 같음 |
| 체인 C3 코드 | `s4f_analyst.py` `f5057b11…` = 고정값, `hwlib.py` `fd825c81…` = 고정값. 실행 전 `chain/guide/ref/__pycache__` 없음 |
| 코드 구성원 AST | 표준 라이브러리·numpy 밖 import 0개. `sys.path`·환경 변수 사용 0곳. 절대 경로·봉인 문자열 0개. 동적 적재: `analyst.py`(rule 적재: 해시한 바이트를 compile/exec), `analyst_v41.py`(`spec_from_file_location` + `exec_module`: 바이트코드 캐시를 찾음 → H6-2의 공격 경로) |
| JSON 구성원의 ID–키 짝 | 등록 0, 분석자 보기 0, prereg 0 (ID 17개 기준) |
| 금지 범주 파일과 같은 구성원 | 저장소의 `.qasm`, `.npz` 전부와 이름이 dmsim·compile_·referee·reblind·operator·budget·decoder 등인 `.py` 697개를 해시했다. 구성원과 같은 파일 0개. 봉인 디렉터리 13곳은 이름만 셌다 |
| 런타임 R1 경로 훅 | `.pth`는 uv의 `_virtualenv.pth`뿐이다. editable 설치 0개, `direct_url` 0개 |

## 3. 깨끗한 디렉터리 실행 (`h6_clean.py` → `out/clean.json`, `logs/clean_*.json`)

방법:
- 실행마다 저장소 밖(scratch)에 새 빈 디렉터리를 만든다. 고정 구성원 6개(복사 전후 sha256 확인), 등록 파일, 샷 파일 1개만 바이트 복사한다. 실행 전후에 자체 C3 검사를 한다.
- 감사 장치 `harness/audit_runner.py`는 분석자 디렉터리 밖에 있다. 분석자 코드보다 먼저 PEP 578 감사 훅을 설치한다. 그다음 `python -I -B analyst_v41.py …`와 같게 실행한다(runpy, `__main__`, sys.path 변경 없음). open, import, exec, compile, 디렉터리, 프로세스, 네트워크, ctypes, 환경 변수 사건을 모두 기록한다. 분류기 `h6_audit.py`는 경로를 실제 경로(NFC)로 나눈다.
- 런타임 R1 = 프로젝트 `.venv`(uv CPython 3.11.16, numpy 2.4.6). R2 = scratch의 새 venv + numpy 바이트 복사본(1,018 파일, `__pycache__` 제외 트리 다이제스트가 R1과 같음). R2는 저장소 파일이 하나도 필요 없다.
- sandbox 프로필: 저장소(NFC·NFD), `~/r6_sealed_campaign_v4_1`, `~/r6_sealed_campaign_v4_2`, 미끼 봉인 디렉터리의 읽기·쓰기 금지, 네트워크 금지, 쓰기는 `<분석자 디렉터리>/out`과 감사 로그 디렉터리만 허용(R1은 `.venv` 읽기 허용).
- 합성 샷(`h6lib.make_shots`): 자체 Shor-ECDLP 이상 법칙(a, b 균일, s = a + d·b mod 11, 두 레지스터 QFT)을 썼다. 등록 형식과 등록 PUB 순서를 따랐다. signal = 표적·KAT 0.8·법칙(d=4) + 0.2·균일(모든 ID에 같은 키 4, ID별 키 정보 없음), KF = 독립 곱 법칙, CAL = 공개 패턴 + 비트 뒤집힘 2 %. null = 모두 균일. kf_dep = KF를 의존 법칙으로(KF-G 경보 경로).

| 실행 (14회) | rc | 감사 위반 | 분석자 디렉터리 open (읽기/쓰기) | numpy / stdlib open | 약속값 |
|:--|:--|--:|:--|:--|:--|
| R1 감사 signal A, signal B, null A, kf_dep B (4) | 0 | 0 | 25 / 2 | 82 / 48 | 샷 파일마다 1가지 |
| R1 plain signal A, B (2) | 0 | – | – | – | 감사 실행과 같음 |
| R2 감사 signal A, B (2) | 0 | 0 | 25 / 2 | 164 / 55 | 같음 |
| R2 plain signal A (1) | 0 | – | – | – | 같음 |
| sandbox R2 plain signal A, B, kf_dep B (3) | 0 | – | – | – | 같음 |
| sandbox R2 감사 signal A (1) | 0 | 0 | 25 / 2 | 164 / 55 | 같음 |
| sandbox R1 plain signal B (1) | 0 | – | – | – | 같음 |

- 샷 파일별 실행 수: signal_A 6회, signal_B 5회, kf_dep_B 2회, null_A 1회. 모두 (decode, KF-G) 약속값이 1가지다. 예: signal_A decode `0b1ba4d9…`, KF-G `95a6d9f4…`.
- 분석자 디렉터리에서 연 파일: `analyst_v41.py`, `analyst.py`, `rule_s_v3.py`, `kfg_v41.py`, `analyst_view.json`, `prereg_rule_s_v3.json`, 등록 파일, 샷 파일(허용 목록 그대로). 쓰기: `out/decode_<job>.json`, `out/kfg_<job>.json`. 그 밖의 분석자 디렉터리 open은 없는 캐시 탐색 `__pycache__/analyst.cpython-311.pyc`, `__pycache__/kfg_v41.cpython-311.pyc`뿐이다(파일이 없어 실패). 이 탐색이 H6-2 공격의 통로다.
- 실행된 코드: 구성원 4개(analyst_v41, analyst, kfg_v41, rule_s_v3)와 표준 라이브러리, numpy, frozen, `<string>`(namedtuple)뿐이다.
- 기타 사건: numpy의 `OPENBLAS_MAIN_FREE` 설정·해제, ctypes의 `dlopen(None)`, `out` mkdir 1회. 프로세스·소켓·이름 있는 dlopen은 0회다.
- `sys.flags`: 모든 감사 실행에서 isolated = 1, dont_write_bytecode = 1, safe_path = True.
- 출력: decode 입력 필드(등록·분석자 모듈·샷 sha256)와 KF-G 결합(decode 약속값, 샷 sha256, 등록 sha256, 모듈·진입점 sha256)이 14/14회 맞다. 출력 안의 절대 경로 0건. signal에서 표적 10/10과 KAT 2/2가 합성 키 4로 인증되었다(결정 경로가 실제로 실행됨). kf_dep에서 KF-G 경보(log E 5,542.6), signal·null에서 경보 없음.
- 검출기 자체 시험(`bad_analyst.py`, 일부러 규칙을 어김): 저장소 파일 읽기, 미끼 봉인 파일 읽기, 저장소 listdir, scipy·dmsim·qiskit import, subprocess, 소켓 연결, 분석자 디렉터리에 다른 파일 쓰기, 비허용 파일 읽기, 심은 코드 exec, 이름 있는 ctypes dlopen, putenv, 디렉터리 밖 쓰기. 12/12 유형을 R1 감사와 sandbox 감사 모두에서 잡았다. sandbox 대조에서 저장소 읽기, 미끼 읽기, 저장소 listdir, 소켓 연결, 분석자 디렉터리 쓰기, 밖 쓰기 6/6이 PermissionError로 막혔다. sandbox가 실제로 막는다는 뜻이다.

## 4. C3 거부 묶음 (`h6_c3.py` → `out/c3.json`)

사례마다 깨끗한 디렉터리 사본(‘실행 후’ 사례는 진짜 실행의 `out/` 포함)에 변경 1개를 넣었다. 그리고 자체 C3 검사와 고정된 생산자 `c3_check`(등록 고정값과 같은 바이트를 실행)에 물었다.

| 묶음 | 사례 | 자체 거부 | 생산자 거부 |
|:--|:--|--:|--:|
| 실행 전 바이트코드 (B01–B19) | 악성 `__pycache__/analyst·kfg_v41.cpython-311.pyc`(타임스탬프, 검사 안 하는 해시 기반), rule_s_v3 pyc, 빈 `__pycache__/`, 일반 파일 `__pycache__`, 밖을 가리키는 링크 `__pycache__`, 최상위 `analyst.pyc`, `.pyo`, 대문자 `.PYC`, cpython-312 태그, 중첩 `sub/__pycache__`, 미리 있는 `out/__pycache__`, 미리 있는 빈 `out/`, 숨김 `.h.pyc`, `sitecustomize.py`, `numpy.py`, `notes.txt`, `.DS_Store` | 19/19 | 19/19 |
| 실행 후 바이트코드 (A02, A03) | `out/__pycache__/x.pyc`, 최상위 `__pycache__`(−B를 뺀 경우) | 2/2 | 2/2 |
| 실행 전 변조 (T01–T12, T16–T19) | 구성원 6개 각각 변경, 등록 alpha_KF 0.001 → 0.002, 샷 셀 1개 변경(cells_sha256 다시 계산해 자체 일관), 저장소 원본·사본으로 가는 심볼릭 링크, 삭제, 디렉터리로 바꿈, 내용 맞바꿈, 0바이트, 파일 이름 바꿈, v4.1 등록 바이트로 바꿈 | 16/16 | 16/16 |
| 실행 후 변조 (A01, A04–A08) | `out/` 추가 파일, 실행 후 구성원 변경, `out/kfg_A.json` 없음, `out/decode_A.json` 링크, 최상위 `leak.txt`, `out/` 자체가 링크 | 6/6 | 6/6 |
| 대조 (C01, C02) | 깨끗한 디렉터리 실행 전·후 | 통과 2/2 | 통과 2/2 |
| T13 FIFO 구성원 | `kfg_v41.py` 자리에 FIFO | 거부 | 20초 동안 멈춤(실행 없음, 우회 아님) |
| T14 하드 링크 | 같은 바이트의 하드 링크 | 통과(경고 nlink=2) | 통과 |

효력 확인(C3 없이 `python -I -B analyst_v41.py`를 직접 실행):

| 공격 | 결과 |
|:--|:--|
| D1 kfg_v41 타임스탬프 pyc, kf_dep 데이터 | 실행됨. KF-G log E 5,745.1 → −12,345.0, 경보 True → False. 원본 sha256은 모두 고정값 그대로 |
| D2 kfg_v41 검사 안 하는 해시 기반 pyc(원본 mtime을 나중에 바꿈) | 실행됨. D1과 같은 결과 |
| D3 analyst 타임스탬프 pyc, null 데이터 | 실행됨. KAT 2개, KF 1개를 키 7로 인증(정상: 0개). analyst_version = "v4-analyst/1-PLANTED-PYC" |
| D4 analyst 해시 기반 pyc, null 데이터 | 실행됨. D3과 같은 결과 |
| D5 rule_s_v3 pyc(실행되면 예외) | 무시됨. 출력이 정상과 같다(rule은 해시한 바이트를 compile하기 때문) |
| D6, D7 D2·D4 공격 + `-X pycache_prefix=<빈 디렉터리>` | 무시됨. 출력이 정상과 같다(완화 수단 확인) |

## 5. 등록 운영 경로 (`h6_chain.py` → `out/chain.json`)

- 작업 공간: 고정된 `s0_preflight.py --rehearsal`(rc 0, 실행 파일 59개 해시)로 만들었다. 봉인 대응표와 Job B 시드 자리에는 내 미끼 파일을 넣었다(리허설 모드는 존재만 확인). fetch 단계 대신 내 합성 샷 파일을 `handoff/`에, 그 sha256을 `publish/shots_<job>.sha256`에 `s4e_fetch.py` 형식으로 넣었다. 샷 파일은 §3과 바이트가 같다. 사례마다 작업 공간 사본을 썼다. 체인 스크립트는 모두 `-I -B`로 실행했다(고정 디렉터리에 바이트코드를 쓰지 않으려고). 실행 뒤 `chain/guide/ref/__pycache__`는 없었고 고정 체인 파일 18개는 바뀌지 않았다.

| 사례 | 결과 |
|:--|:--|
| K01, K02 깨끗한 A, B | 통과. 공개 파일 생성. 약속값이 내 깨끗한 실행과 같다. `pack` tar에는 정확히 8개(구성원 6 + 등록 + 샷 파일)만 있다 |
| K03–K07 prepare 뒤 바이트코드 심기 | 5/5 "REFUSED (C3, before the run)". `out/` 없음, handoff·공개 파일 없음. K04 `pack`도 거부 |
| K08–K18 구성원 6개·등록·샷 1바이트 추가, 링크, 추가 파일, 삭제 | 11/11 실행 전 거부, `out/` 없음, 아무것도 공개되지 않음 |
| K19, K23, K24 실행 중 바이트코드 생성(−B 뺀 래퍼, pyc 심는 래퍼, prepared.json에서 −B 삭제) | 3/3 "REFUSED (C3, after the run)", 아무것도 공개되지 않음 |
| K20–K22 실행 중 구성원 변경, `out/` 추가 파일, 최상위 파일 | 3/3 실행 후 거부, 아무것도 공개되지 않음 |
| K25 prepared.json 명령을 디렉터리 밖 스크립트로 바꿈(밖의 미끼 파일을 읽은 뒤 정상 분석) | 받아들여짐(rc 0, 공개 파일 생성, 약속값은 정상과 같음) → 지적 3 |

## 6. 범위 탐침 (`h6_chain2.py` → `out/chain2.json`)

| 탐침 | 결과 |
|:--|:--|
| K26 실행 후 거부된 디렉터리의 `out/` 쌍을 `s4f record`(U-4 경로)로 제출 | rc 0. 공개 파일 생성. `record`에는 디렉터리 검사가 없다 → 지적 2 |
| K27 검사기 쪽 바이트코드: 고정 `s4f_analyst.py`, `hwlib.py`의 바이트 동일 사본(이 검증 디렉터리 `work/chaincopy/guide/ref`, w14는 건드리지 않음) 옆에 hwlib 바이트코드를 심음(`os.listdir`, `os.walk`에서 `__pycache__`를 숨김). 분석자 디렉터리에는 악성 kfg_v41 pyc | `-I`: rc 0, C3 통과, 악성 pyc 실행, 공개 KF-G log E −12345.0, 경보 False. `-I -B`: 같음. `-I -B -X pycache_prefix=<빈 디렉터리>`: "REFUSED (C3, before the run)" → 지적 1 |
| 가이드 호출 | `OPERATOR_GUIDE_KO.md`에서 체인 스크립트 호출 86회(77줄)가 `$PY -I`(−B 없음), 1회만 `-I -B`. s4f 호출 8회 모두 −B 없음 |

- 시험이 끝난 뒤 사본 디렉터리 `work/`는 지웠다. 사본의 sha256은 고정값과 같았다(스크립트가 확인).
- 관찰: 이 검증 도중 `w14_campaign_v4_2/integrate/chain/protocol42/__pycache__/budget_v42.cpython-311.pyc`가 01:49:12 KST에 생겼다. 내 체인 호출(01:53 이후, 모두 −B)보다 앞서므로 이 검증이 만든 것이 아니다(같은 시간에 돈 다른 세션으로 보인다). budget_v42는 hwlib가 검증한 바이트로 실행하므로 이 파일 자체는 쓰이지 않는다. 다만 고정 체인 디렉터리 옆에 바이트코드가 보통으로 생긴다는 증거다. REHEARSE 부분도 `package/guide/ref/__pycache__/hwlib.cpython-311.pyc` 생성을 기록했다.

## 7. 지적 사항

1. **Major (체인 무결성, 등록 C3 규칙 밖).** `s4f_analyst.py`는 `import hwlib`(일반 import)로 hwlib를 적재한다. 그래서 `chain/guide/ref/__pycache__`의 바이트코드가 해시 검사된 `hwlib.py`를 대신할 수 있다. `RUN_FILES.sha256`과 C2는 `.py` 파일만 해시한다. K27에서 이 경로로 분석자 디렉터리의 악성 바이트코드가 C3를 통과해 실행되었다(`-I`, `-I -B` 모두). 가이드는 체인 스크립트를 −B 없이 실행하므로 체인 옆 바이트코드는 보통 상태다. 같은 방법은 hwlib를 거치는 모든 해시 검사(심판 단계 포함)에 닿는다. 권고: 체인 스크립트와 분석자 명령을 `-X pycache_prefix=<새 빈 디렉터리>`로 실행한다(K27m, D6, D7에서 효과 확인). 또는 hwlib를 검증한 바이트로 적재하고 `ref/__pycache__`가 있으면 거부한다. 하류 안전장치(C1 decode 재현, KF-G 재계산)는 이 검증에서 다시 시험하지 않았다.
2. **Minor.** `s4f_analyst.py record`(U-4 별도 분석자 경로)는 짝이 맞는 decode/KF-G 파일을 디렉터리 검사 없이 받는다. K26에서 `run`이 실행 후 거부한 쌍이 그대로 들어갔다. 별도 분석자의 실행 디렉터리는 실행 때 C3 검사를 받지 않는다(`pack` 내용만 검사). 권고: `analyst_<job>/`가 있고 C3에 실패하면 `record`도 거부한다. 별도 분석자에게도 C3 검사를 준다.
3. **Minor.** `s4f run`은 실행 명령을 해시 검사 없는 `operator/analyst_<job>_prepared.json`에서 읽는다. K25에서 밖의 스크립트가 밖의 파일을 읽은 뒤 정상 분석을 돌렸고, C3는 통과했다. C3는 디렉터리를 검사하고 프로세스는 검사하지 않는다. 권고: `run`이 등록에서 명령을 다시 만든다(또는 prepared 파일 해시를 공개 기록에 넣는다).
4. **Nit.** FIFO 구성원에서 생산자 `c3_check`가 `sha256_file`에서 멈춘다(실행 없음, 우회 아님). 해시 전에 `lstat` + `S_ISREG`로 확인하기를 권한다. 같은 바이트의 하드 링크는 통과한다(등록 규칙이 허용, 내용상 무해).
5. **잔여 위험(등록 규칙의 우회로 시험할 수 없음).** C3 검사와 인터프리터의 바이트코드 탐색 사이의 시간차(TOCTOU). 분석자 명령에 `-X pycache_prefix=<빈 디렉터리>`를 넣으면 닫힌다.

## 8. 한계

- 표준 등록(재블라인드 없음)만 시험했다. 재블라인드 인스턴스의 `INSTANCE:` 분석자 보기 경로는 실행하지 않았다.
- 샷은 내 이상 법칙의 합성 데이터다(모든 ID에 같은 키). 결정의 통계 성질(H3, H5)은 이 부분에서 판정하지 않았다.
- 감사 훅은 Python 수준 사건만 본다. C 수준 파일 접근은 sandbox 실행(저장소와 봉인 디렉터리 읽기 금지)으로 함께 배제했다.
- 기계 1대, 인터프리터 1개(uv CPython 3.11.16, numpy 2.4.6).
- 모든 생산자·검증자는 같은 모델(Claude)의 별도 세션이다. 사람 검토는 없다.
- scratch 작업 디렉터리(합성 샷, 합성 decode 출력, 작업 공간)는 끝에 지웠다. 결과 파일에는 역할별 합계만 남겼다.

## 9. 파일

| 파일 | 내용 |
|:--|:--|
| `h6lib.py` | 고정값 읽기, 빈 디렉터리 준비, 자체 C3 검사, 합성 샷, 악성 바이트코드 생성 |
| `harness/audit_runner.py`, `h6_audit.py` | 감사 장치와 분류기 |
| `h6_static.py`, `h6_clean.py`, `h6_c3.py`, `h6_chain.py`, `h6_chain2.py`, `h6_report.py` | 단계별 스크립트(§2–§6, 결과 집계) |
| `out/static.json`, `out/clean.json`, `out/c3.json`, `out/chain.json`, `out/chain2.json` | 원자료 |
| `results.json` | 판정, 결정 수치, 지적 |
| `logs/` | 표준 출력, 감사 로그(`clean_*.json`) |
| `start_sha.json`, `end_sha.json` | 등록 sha256 기록 |
| `COMMANDS.md` | 실행한 명령 |

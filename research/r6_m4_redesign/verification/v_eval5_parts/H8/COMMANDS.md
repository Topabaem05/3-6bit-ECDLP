# V-eval5 H8 — 실행한 명령

모든 명령은 이 디렉터리(`research/r6_m4_redesign/verification/v_eval5_parts/H8/`)에서 실행했다. 파이썬은 `/Users/topamini/code/양자연구/.venv/bin/python -I -B`(아래 `$PY`)다. IBM 접속, 자격 증명, git, 네트워크는 쓰지 않았다. 작업 공간, 재블라인드 인스턴스, 저장소 사본은 모두 세션 스크래치 `/private/tmp/claude-501/s/460337186513/scratchpad/h8/`(아래 `$SCR`)에 두었다.

| 순서 | 명령 | 하는 일 | 결과 파일 |
|--:|:--|:--|:--|
| 1 | `$PY t0_integrity.py before` | 등록 sha256, 고정값 72개, 블록 고정값 13개, 강화 감사 파일 7개, 저장소 트리 스냅숏(경로 목록은 `$SCR`에만) | `out/t0_integrity_before.json` |
| 2 | `rsync -a --exclude __pycache__ --exclude '*.pyc' --exclude r6_m4_redesign/verification/ --exclude r6_m4_redesign/paper/ research/r6_m4_redesign $SCR/mirror/research/` | 저장소 트리를 스크래치에 복사(체인 R은 가장 가까운 r6 뿌리를 쓰므로 복사본을 실행) | — |
| 3 | `$PY t1_mirror.py` | 복사본 4,015개 파일이 원본과 같고 고정값이 맞는지 | `out/t1_mirror.json` |
| 4 | `$PY t2_ownsim_check.py` | 자체 분기 상태벡터 시뮬레이터와 자체 이상 법칙 검증(등록 회로, Aer 표본 대조) | `out/t2_ownsim_check.json` |
| 5 | `$PY t3_chain.py happy --tag dbg1` | 안내서 전체(재블라인드 → 사전 점검 → 스모크 → 백엔드 → 배치 → ISA → 감사 → 프로브 → PRE → A → 분석 → 다시 가져오기 → 관문 → B → 분석 → 다시 가져오기 → 최종 → 반환 묶음), K-median. 검사점 저장 | `out/t3_dbg1.json` |
| 6 | `$PY t3_chain.py happy --setting K-layered --tag happy2_K-layered` | 같은 흐름, 새 인스턴스, K-layered | `out/t3_happy2_K-layered.json` |
| 7 | `$PY t4_audit_faults.py --jobs A,PRE,B --workers 8` | 결함 ISA 집합 148개(적용 가능 127개) → `s4c_audit.py` → 제출 시도 → 종료 기록 | `out/t4_audit_faults_APREB.json` |
| 8 | `$PY t5_branches.py --groups C3 --workers 3 --out t5_c3_smoke` | C3 분기 사전 시험 | `out/t5_c3_smoke.json` |
| 9 | `$PY t5_branches.py --groups C1,USG,AMB,CLO,EXF,C3 --workers 4` | C1, 사용량, 애매한 제출, 종료 기록, 내보내기 충실도, C3 분기 65개 | `out/t5_branches.json` |
| 10 | `$PY -c "import t5_branches as T; T.exf('B:inconsistent_edit') ..."` | 하네스 고침 뒤 한 분기 다시 실행해 결과 파일에 병합(첫 실행은 체인이 분석자 준비 단계에서 거부한 뒤 하네스가 예외를 냄) | `out/t5_branches.json` |
| 11 | `$PY t6_c2.py` | 별도 복사본 `$SCR/mirror_c2`에서 강화 감사 파일 7개 + kfg_v41.py 변조, CLI와 프로세스 안 `load_hardened` | `out/t6_c2.json` |
| 12 | `$PY t7_mc.py selfcheck` | 자체 KF-G·순서 가드·중복 차단·p-값 대 고정 모듈 | `out/t7_selfcheck.json` |
| 13 | `$PY t7_mc.py run --procs 6 --chunk 500` | 시나리오 49개 몬테카를로(정상, 기록 오류, kf_gap 공통 모드, 비공통 계열) | `out/t7_mc.json` |
| 14 | `$PY t8_family_chain.py --workers 5` | 잡음 계열을 체인으로 38 캠페인 + 같은 샷 파일에서 자체 에뮬레이션 대조(첫 실행은 GIL 병목으로 중단하고 키 캐시를 넣어 다시 실행) | `out/t8_family_chain.json` |
| 15 | `$PY t0_integrity.py after` | 끝 무결성과 트리 비교 | `out/t0_integrity_after.json` |
| 16 | `$PY -I /…/research/r6_m4_redesign/w10_tools/leakscan.py --sealed <w8 봉인 대응표> --sealed <인스턴스 PSI·SIGMA 대응표…> <이 디렉터리> --json logs/leakscan.json` | 고정 누설 검사기(봉인 대응표는 이 검사기만 읽음) | `logs/leakscan.json` |
| 17 | `$PY t9_results.py` | 기준별 판정과 결정 수치를 출력 파일에서 계산 | `results.json` |

로그: `logs/*.log`. 체인 단계별 전체 출력(경로에 ID가 있을 수 있음)은 `$SCR/runs/*/steps.log`에만 있다.

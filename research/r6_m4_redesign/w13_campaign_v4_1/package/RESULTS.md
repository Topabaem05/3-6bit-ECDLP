# w13 캠페인 v4.1 — PART fixes: 하드웨어 패키지 수정, 강화 ISA 감사 의무화, v4.1 운영 안내서

- 작성일: 2026-12-07 · 디렉터리 `research/r6_m4_redesign/w13_campaign_v4_1/package/` · 작성: Claude 에이전트(같은 모델, 사람 검토 없음)
- 근거 결정: `MILESTONE_H.md` H-D6 항목 (4)(하드웨어 패키지 수정 5건 + 강화 ISA 감사 의무화)와, 운영 안내서에 들어갈 항목 (1) KF-G, (2) Job B PUB 순서 무작위화, (3) 보정 사전 job. F-C는 채택하지 않았으므로 개정 훅은 꺼 둔 채로 두었다.
- **시뮬레이션만 했다.** IBM에 아무것도 제출하지 않았다. IBM 서비스에 연결하지 않았다. 자격 증명을 쓰지 않았다. qiskit-ibm-runtime을 설치하거나 불러오지 않았다. 실제 저장소에서 git을 실행하지 않았다(git은 저장소 밖 스크래치 저장소에서만).
- w8–w12, 이전 회차의 verification/*, kf_gap/은 고치지 않았다. w12 파트는 이 디렉터리로 **복사한 뒤** 고쳤고, 원본·사본의 sha256과 바뀐 파일마다 이유를 `PROVENANCE_COPY.json`(복사 직후)과 `PROVENANCE.json`(최종)에 적었다. kf_gap/의 KF-G 함수는 복사하고 원본 sha256을 모듈 안에 적었다. 점검 c0이 작업 전후로 읽기 전용 트리가 바뀌지 않았음을 확인했다.
- 같은 회차의 protocol 파트(`w13_campaign_v4_1/protocol/`, v4.1 등록 블록 **초안**)는 읽기만 했다(정렬과 대조용).
- 파일 ID와 키를 잇는 정보는 저장소 밖 스크래치 디렉터리의 `referee_sealed/`에만 생겼다. 이 디렉터리의 파일에는 ID가 없다(점검 c5).
- 지식 저장소: llm-wiki와 Hindsight는 쓸 수 없었다(지시대로). 저장소 파일만 근거로 썼다.

## 0. 결론

**PACKAGE FIXES: DONE (시뮬레이션 안에서).** w12 점검이 찾은 FAIL 다섯 건을 고친 사본에서 모두 다시 시험해 통과했고, 강화 ISA 감사(KF·CAL·배치 검사 포함)를 운영 절차의 필수 단계로 만들었고, 운영 안내서와 점검표를 v4.1(보정 사전 job, KF-G, Job B PUB 순서 무작위화)에 맞춰 다시 썼다. w12 점검 묶음 전체를 고친 사본으로 다시 돌려 모두 통과했고, 안내서 부록 A(v4.1)를 Aer 대역으로 **제출 직전까지** 끝까지 실행했다(44단계 모두 기대대로, 성공 10/10, 거짓 인증 0). 판정 항목별 결과는 `check/results.json`(21개 모두 PASS)에 있다.

단, **v4.1 등록은 아직 동결되지 않았다.** 이 패키지의 v4.1 기능은 protocol 파트의 등록 블록 **초안**에 맞춘 리허설 구현이고, 리허설 설정은 rev 1 등록 + v4.1 운영 기능이다(`guide/v41_rehearsal_config.json`). 하드웨어 실행 전에 동결 등록과 그 고정 모듈로 설정을 바꾸고 리허설을 다시 통과시켜야 한다(§5).

| # | 항목 | 결과 | 근거 |
|--:|:--|:--|:--|
| 1 | 수정 1: `budget_hw`가 등록 cap보다 큰 제출 cap을 거부 | PASS | c1 E2·E3, c7 F1 |
| 2 | 수정 2: 거부한 `reblind.py prepare`가 `.gitignore`를 남기지 않음 | PASS | c3 S6 T2, c7 F2 |
| 3 | 수정 3: git에서 무시되는 공개 디렉터리를 거부 | PASS | c3c |
| 4 | 수정 4: 강화 ISA 감사 CLI가 파생(재블라인드) 등록과 새 이름 회로를 받음 | PASS | c3b |
| 5 | 수정 5: 안내서가 참조 스크립트(와 체인 R이 쓰는 패키지 파일) sha256을 기록하고 등록 sha와 함께 공개 | PASS | c4, c4b H1–H3 |
| 6 | 두 체인 모두 "심판은 약속값을 공개 기록에서 읽는다"를 명시하고 검사 | PASS | c4 A20, c4b G3·H12, c7 F6 |
| 7 | 강화 ISA 감사 의무화(체인 R `s4c_audit.py` + `s4d_submit.py`) | PASS | c4, c4b H4, 자체 시험 변조 |
| 8 | w12 점검 묶음 재실행(tools, audit, secrets, guide 자체 시험 + c1, c2, c3, c5) | PASS | c6, c1, c2, c3, c5 |
| 9 | 안내서 부록 A(v4.1) Aer 건식 실행, 제출 직전까지 | PASS | c4 |
| 10 | 안내서 변조 23개(w12 G 사례 9개 + 새 H 사례 14개) | PASS | c4b |
| 11 | KF-G: 출처 함수와 같음, 정상 잡음 KF 경보 0, 의존 KF 경보, 끝에서 끝까지 관문 STOP | PASS | c7 K1·K2, 자체 시험 |
| 12 | 보정 사전 job: 회로·평가기가 protocol 초안과 같음, 무잡음 START, 주입 결함 DO_NOT_START, START 없으면 Job A 거부 | PASS | c7 P1, 자체 시험, c4b H5–H8 |
| 13 | PUB 순서: 데이터 전 약속, RUN_B 뒤에만 공개, 섞어 제출, 등록 순서로 내보내기, 판정 때 검증(불일치 → Job B 무효) | PASS | c4, c4b H9–H11 |

## 1. 무엇을 했나

### 1.1 복사와 출처

- `w12_hw_package/{tools,secrets,audit_tests,guide,check}`의 파일 103개를 `out/`, `logs/`, `__pycache__` 없이 복사했다(복사 직후 103/103 바이트 동일, `PROVENANCE_COPY.json`). 최종 상태는 `PROVENANCE.json`(바뀐 파일, 새 파일, 각 이유, w12 원본 불변 확인).
- 사본은 `research/r6_m4_redesign`을 "두 단계 위"로 찾았는데 패키지에서는 세 단계 위다. 그래서 경로 계산을 "w11_campaign_v4/campaign_v4.json과 w10_tools/가 있는 가장 가까운 상위 디렉터리"로 바꿨다(`_find_r6`, 8개 파일). w12 배치에서도 같은 값을 준다.
- 복사한 파트의 `RESULTS.md`는 w12 실행 기록이므로 맨 앞에 그 사실을 적고 내용은 그대로 두었다. 이 패키지의 결과는 이 문서와 `check/`에 있다.

### 1.2 수정 1 — 예산: 등록 cap보다 큰 제출 cap 거부 (`tools/budget/budget_hw.py`, `tools/operator/export_hw.py`)

- `next_job_cap`: 제출 cap이 등록 cap보다 크면 **STOP**(`SUBMITTED_CAP_ABOVE_REGISTERED:<job>`). "cap을 지키지 않음" 판정은 min(제출 cap, 등록 cap) + 5 s 기준이라 운영자 편차가 등록 문턱(138 s)을 옮기지 못한다. bool·문자열·NaN·0 이하 cap은 거부.
- `record_usage`와 `record_export`도 등록 cap보다 큰 제출 cap을 받지 않는다(운영자 manifest에 그런 값이 들어가지 않음). manifest를 손으로 고쳐 넣어도 `next_job_cap_from_manifest`가 STOP한다.
- 결과(c1, c7): w12 사례(제출 200 s, U_A = 150 s) → STOP(이유 둘 다), 제출 134 s·U_A = 30 s → STOP, 133 s·U_A = 137 s → 제출(cap 336), 100 s·106 s → STOP, 100 s·104 s → 제출, CLI 종료 코드 4(위반) / 0(등록 cap). c1의 나머지 12개 사례는 w12와 같게 통과.

### 1.3 수정 2·3 — 재블라인드 (`secrets/reblind.py`)

- **수정 2:** `prepare`가 아무것도 쓰기 전에 봉인 루트에 git 추적 파일이 있는지 묻고(`git_pre_check`) 있으면 거부한다. 이 실행이 쓴 `.gitignore`는 목록에 넣어 두고, 거부되면 되돌릴 때 지운다. 결과: 추적 디렉터리로 가는 심볼릭 링크 봉인 루트 → 거부, 남은 파일 0(c3 S6 T2; w12에서는 `.gitignore`가 남았다). 이미 있는 추적 디렉터리를 그대로 봉인 루트로 줌(w12 문구 그대로의 사례) → 종료 2, 남은 파일 0, git 상태 불변(c7 F2).
- **수정 3:** `--git-check require`(기본)에서 공개 디렉터리가 git에서 무시되면 거부한다(약속값이 푸시되지 않으므로). `warn`이면 끝까지 가고 `warning_public`을 보고한다. 결과(c3c): 공개 루트에 `*` `.gitignore`를 두면 종료 2, 봉인 루트 항목 불변, 공개 실행 디렉터리 만들지 않음; `warn`은 성공 + 경고.
- 스크래치 git 저장소의 나머지 시험(정직한 prepare, autosync가 봉인 자료를 하나도 올리지 않음, 공격자 관점 분석, 개봉, 다른 변조 6종, 체인 R·T 통합)은 w12와 같이 모두 통과(c3 8/8).

### 1.4 수정 4 — 강화 ISA 감사 CLI (`audit_tests/referee_isa_audit.py`)

- `--campaign` + `--campaign-sha256`(또는 `--campaign-sha256-file`, `--campaign`을 주면 필수), `--manifest`(+ `--manifest-base`; `circuits` 목록의 `id`, `file`, `sha256`)와 그 실행의 `--sealed`를 받는다. CAL 회로는 manifest에 있으면 거기서, 없으면 등록의 calibration 블록(고정값 확인)에서 읽는다. 등록 감사 모듈(벤더 사본)은 주어진 등록이 같은 바이트를 고정할 때만 쓴다. 인자가 없으면 w12와 같게 rev 1 + w8 manifest.
- 결과(c3b, 재블라인드 스크래치 실행): 파생 등록 + 운영자 manifest + 새 봉인 지도로 Job A 7/7, Job B 17/17 `SUBMIT_ALLOWED`(종료 0). 틀린 sha256, sha256 없는 `--campaign`, rev 1 manifest와 파생 등록, rev 1 봉인 지도와 파생 등록 → 모두 거부. KF ISA의 CZ 하나 삭제 → `DO_NOT_SUBMIT`(C1, C2, S). 인자 없는 호출은 새 ID 파일을 찾지 못해 여전히 거부(의도대로).

### 1.5 수정 5 — 실행 파일 목록 기록·공개 (`guide/ref/hwlib.py`, `s0_preflight.py`)

- 사전 점검이 참조 스크립트 전부와 체인 R이 실행하거나 읽는 패키지 파일(강화 감사 코드·설정·벤더 사본·출처 파일, KF-G 모듈, 보정 사전 job 블록과 회로; 리허설에서 28개)의 sha256을 `preflight.json`에 기록하고 `publish/RUN_FILES.sha256`(등록 sha256 + 그 파일들)을 쓴다. 안내서 §0.1은 이 파일을 등록 sha256과 함께 **데이터 전에** 공개하게 한다.
- 이후 모든 단계(`load_config`)가 파일을 다시 해시해 다르면 거부한다. 첫 QPU job(사전 job 제출)과 모든 캠페인 제출은 `--public-run-files <공개 기록에서 다시 읽은 sha256>`을 요구한다.
- 결과(c4b): 사전 점검 뒤 참조 스크립트 한 줄을 고침 → 감사·제출 모두 거부(미러에서 고치고 되돌림), RUN_FILES를 공개 뒤 고침 → 제출 거부, 공개되지 않은 값 → 제출 거부.

### 1.6 약속값은 공개 기록에서 (두 체인)

- 체인 R: `s4g_referee.py gate/final`은 `--public-commitment JOB=HEX`(심판이 공개 기록에서 읽은 값)를 요구하고, 그 값 = 작업 공간 사본 = decode 약속값 = 재계산 값이어야 판정한다. 옛 `--i-published-the-commitments` 플래그만으로는 거부한다.
- 체인 T: `referee_hw.py` 설명과 CLI 도움말에 "commitments 파일은 공개 기록에서 내려받은 것"을 적고, 선택 인자 `--public-commitment JOB=HEX`가 파일 값과 다르면 입력을 읽기 전에 종료 2. `TOOLS_MANIFEST.json`(s9_results.py)의 제안 절차 문장도 같게 고쳤다.
- 결과: c4 A20(값 없음 → 거부), c4b G3(decode 변조), H12(공개 값 불일치 → 거부), c7 F6(체인 T 불일치 → 종료 2, 일치 → 검사 통과).

## 2. 강화 ISA 감사 의무화

- `s4c_audit.py`가 job마다 (1) 등록 감사(고정 `circuit_audit.py`)와 (2) 패키지 `audit_tests/isa_audit.py` 강화 감사를 **둘 다** 돌린다. 강화 감사의 필수 검사: 구문, 네이티브 게이트, E1 배치한 5개 큐비트만, E2 T5 엣지 위 CZ만, E3 제어에서만 측정, C1 CZ 수, C2 CZ 골격, R 등록 감사, L1 기대 법칙(KF: 고정 회로 법칙과 곱 법칙, CAL: 패턴 셀), L2 고정 회로 법칙, S 계기 동일성.
- 영수증에 두 감사의 판정, 역할별 개수, 실패한 검사 이름, 감사 코드 sha256이 들어간다. `s4d_submit.py`는 두 감사가 모두 깨끗하고 감사 코드가 공개 목록과 같은 영수증만 받는다.
- 보정 사전 job 회로 네 개도 `s3c_calib.py build`에서 같은 강화 감사 라이브러리로 감사한다(KF0는 KF형, 나머지는 CAL형).
- 결과: 건식 실행 A 7/7(cal 4, kat 2, kf 1), B 17/17(target 10 포함) 깨끗. 자체 시험 변조: KAT CZ 삭제 → 두 감사 경보, **KF CZ 삭제 → 등록 감사는 통과, 강화 감사 경보(C1, C2, S)**, CAL 회로에 배치 밖 큐비트 x;x → 강화 감사 경보(E1, S); 모두 제출 거부. c4b: 영수증의 강화 판정을 경보로 바꿈·강화 블록을 지움 → 제출 거부.
- 독립 재구현 대조(c2, 고친 감사 사본): 회로 300개에서 정상 102개 오경보 0(자체·등록·강화), 법칙을 바꾸는 오류 132개를 자체·강화 감사가 모두 잡음, 등록 감사는 키 회로 110/110, 법칙 불변 이탈 66개 중 강화 47·자체 43·등록 0(w12와 같다).

## 3. v4.1 운영 안내서

`guide/OPERATOR_GUIDE_KO.md`와 `guide/CHECKLIST_KO.md`를 다시 썼다. 바뀐 흐름: 사전 점검과 RUN_FILES 공개 → 프로브 → **보정 사전 job PRE**(START여야 함) → ISA 준비 → **PUB 순서 뽑기·약속값 공개** → 감사(등록 + 강화) → Job A(사전 job 판정 뒤 2시간 안) → 관문(**KF-G** 포함) → **순서 공개(RUN_B 뒤)** → Job B(섞어 제출) → 등록 순서로 내보내기·제출 기록 공개 → 최종 판정(KF-G, **PUB 순서 검증**) → 순서 개봉 → 반환 묶음. 새 참조 스크립트 세 개와 바뀐 스크립트는 다음과 같다.

| 기능 | 스크립트 | 내용 |
|:--|:--|:--|
| 보정 사전 job (H-D6 3) | `s3c_calib.py`(새), `calib/` | KF0, CALZ, CALT, CALZXT × 2,048샷, cap 30 s, 캠페인 밖. build(구조 검사 + 강화 감사) → submit(`--confirm PRE --public-run-files`, 남은 사용량 ≥ 509 s) → fetch(고정 내보내기 job "PRE" → 규칙 P0–P5 → START/DO_NOT_START, 공개). Job A는 같은 백엔드·배치의 START가 2시간 안에 있어야 제출됨 |
| KF-G (H-D6 1) | `kfg_v41.py`(새), `s4g_referee.py` | kf_gap/mitigation `m2_mc.kfg`를 복사(원본 sha256 기록). 관문: Job A KF에서 log E ≥ ln 1000 → STOP. 최종: Job B KF 복제 경보 → Job B 무효(결론 없음, 표적 NOT_ANALYZED). 막기만 함 |
| PUB 순서 (H-D6 2) | `s4p_order.py`(새), `s4d_submit.py`, `s4e_fetch.py`, `s4g_referee.py` | 심판이 OS 난수로 Job B 17개 PUB를 섞고 salt 약속값을 데이터 전에 공개(draw), RUN_B 뒤에만 운영자에게(release), `--public-order-commitment` 확인 뒤 섞어 제출, 결과를 메타데이터 ID로 등록 순서로 되돌려 고정 내보내기(샷 파일·분석자 불변), 제출 기록 공개, 최종 판정에서 검증(불일치·봉인 없음 → Job B 무효), 판정 뒤 개봉 |
| 설정 | `v41_config_template.json`, `v41_rehearsal_config.json` | 동결 등록용 틀(`<...>` 자리), 리허설 설정(rev 1 등록 + v4.1 운영 기능) |

### 3.1 protocol 파트 초안과의 관계

- **사전 job:** 회로 네 개는 이 패키지(`calib/build_calib.py`: w8 KF 빌더로 KF0를 만들기 전에, 같은 빌더·출력기가 납품 KF 파일을 바이트 그대로 다시 만드는지 확인)와 protocol 초안이 따로 만들었고 **주석 줄을 빼면 같다**(c7 P1). 판정 규칙은 초안 블록(`calibration_prejob`)을 복사한 리허설 블록에서 읽고(`calib/calib_prejob_block_rehearsal.json`, 초안 sha256 기록), 평가기는 독립 구현이다. 합성 내보내기 400개(START 126, DO_NOT_START 274; 이유 9종)에서 초안 평가기(`prejob_v41.py`, sha256 `d015a0e3…`)와 판정·이유·계수가 **400/400 같다**. 초안에 나중에 더해진 `P0_EXPORTER_NOT_PINNED`는 `s3c_calib.py`가 고정 내보내기로 직접 내보내므로 구성상 만족한다(독립 평가기 함수 자체는 이 검사를 하지 않는다).
- `calib/calib_manifest.json`의 `thresholds`(경계 모형값을 점추정 문턱으로 쓴 이 패키지의 처음 제안: 누설 S_leak 율 2.55e-2, c_ab 0.361, CALT 끈적한 셋 1.94e-3, CALZ 기본 오류 2.50e-2)는 판정에 쓰지 않는다. 판정은 초안의 계수 문턱(S_leak > 92, S_q0 > 193, S_q1 > 192)을 따른다. 경계 모형값(`boundary_values_K_median`)은 문서용으로 남겼다.
- **KF-G:** 식이 같다(c7 K1: 이 모듈 = `m2_mc.kfg` 차이 0, = kf_gap/check `clib.kfg_log_e` 차이 3.6e-12, = 초안 `kfg_v41.kfg_log_e` 차이 0). 초안은 분석자 감싸개가 KF-G 파일과 약속값을 만들고 심판이 다시 계산한다. 이 패키지의 체인 R은 심판 재계산만 구현했다(분석자 쪽 파일은 동결 감싸개의 몫, §5).
- **PUB 순서:** 초안은 시드와 약속값을 등록 안에 둔다(HMAC Fisher–Yates). 이 패키지는 실행 때 심판이 뽑는 리허설 판이다. 운영 단계(약속 공개 → RUN_B 뒤 공개 → 섞어 제출 → 메타데이터로 되돌림 → 판정 때 검증, 불일치면 Job B 무효)는 초안과 같다.

### 3.2 v4.1 기능의 시험 결과

- **KF-G (c7 K2):** W8 KF의 잡음 법칙(dmsim)에서 표 2,000개씩: K-median, K-layered, K-median ×1.5 모두 경보 0(최대 log E −28.8, −20.1, −23.5; 문턱 6.9). u ← v 복사 5 %: 498/500 경보, 10 %: 500/500. 끝에서 끝까지(자체 시험): Job A KF의 10 %에 키 무관 기록 사상 u ← (7v + 3) mod 16 → 등록 KF 규칙은 통과(시드 40개 중 경보 0), KF-G log E 447 → 관문 STOP(사유 KFG_ALARM). 처음 쓴 "u ← v 복사 5 %"는 무잡음 KF에서 문턱 근처(log E −11 ~ 71, 시드에 따라)라 시험 사례로 바꿨다.
- **사전 job:** 무잡음 Aer에서 START(계수 0/0/0, 최빈 셀 4/4). 주입 결함 8종 모두 DO_NOT_START: KF0 끈적한 1(S_leak 108 > 92), CALZ 고립 오류(S_q0 222), CALT 0 자리 고립 오류(S_q1 255), 메타데이터 미확인, CALT 최빈 셀 이동, 사용량 35.5 s > 35, 사용량 미보고, 사용 뒤 남은 사용량 478 < 479. Job A는 DO_NOT_START, 2시간 초과, 다른 배치, 보고 없음, 오프라인 보고로 실제 제출 → 모두 거부(c4b H5–H8, c4 A17).
- **PUB 순서:** 건식 실행에서 B가 섞여 제출되고 등록 순서로 내보내졌으며 제출 기록·개봉이 공개되고 판정에서 검증 통과. 순서 공개 전 제출, 공개 약속값 없이·틀린 값 → 거부. **풀린 순서 파일을 운영자가 고쳐 제출하면 제출 전에는 잡지 못한다**(salt는 심판 쪽에만 있음). 판정에서 잡혀 Job B 무효·결론 없음·표적 NOT_ANALYZED(c4b H9). job 기록의 제출 순서를 고쳐도 같다(H11).

## 4. 점검 묶음 재실행과 건식 실행

점검은 저장소 밖 바이트 동일 미러 두 개(A: 파트 자체 시험, B: 건식 실행·변조)에서 돌렸다(c6: 네 파트와 w7–w11의 미러 코드 = 실제 코드). 판정은 `check/results.json`, 숫자는 `check/out/*.json`.

| 점검 | 결과 |
|:--|:--|
| tools 자체 시험 | t1–t5, t7 모두 all_ok, t8 무잡음·프레임·잡음 성공, 변조 17/17씩 |
| secrets 자체 시험 | t1–t4 모두 ALL_OK |
| audit 자체 시험 | t0, t1(등록 범위 447개, 등록·강화 오경보 13개 = `id` 게이트), t2, t4(불일치 0), t5가 w12 출력과 같은 판정. t4는 w12 점검처럼 이번에 다시 돌리지 않은 t2 묶음 셋(targets_b, targets_c, placement_extra)의 w12 출력을 입력으로 썼다 |
| guide 자체 시험 | 오프라인 rev 1 절차(30단계) ok, 오프라인 v4.1 리허설(39단계) ok, 스텁 rev 1(28단계)·v4.1(35단계) ok, 모두 성공 10/10 |
| c1 tools 추가 변조 | 14/14(수정 1 사례 E3 포함) |
| c2 독립 감사 재구현 | §2 |
| c3 secrets 스크래치 git | 8/8 |
| c5 ID 위생 | 패키지 파일 208개(재실행 출력 포함)에서 등록·옛·새 ID 0, 점검 파트 고정 leakscan 0건 |
| **c4 건식 실행(부록 A, v4.1)** | 44단계 모두 기대대로: IBM 명령 7개는 로컬 검사를 모두 통과한 뒤 qiskit-ibm-runtime import에서 멈춤(제출 직전), 의도한 거부 13개, Aer 대역 제출 A·B. 사전 job START, 감사 A 7/7·B 17/17, 결과 success 10/10·거짓 0, KF-G log E A −100.9·B −82.0(문턱 6.9), PUB 순서 섞어 제출·되돌림·검증·개봉. `$WS` 밖 쓰기 0, publish 12개 leakscan 0건, ID–키 쌍 0 |
| c4b 변조 | w12 G 사례 9개 그대로(G5 사본 변경은 설계대로 허용, 나머지 거부), 새 H 사례 14개 모두 기대대로, 트레이스백 0 |

- 작업 도중 안내서 파트 파일 두 개(KF-G 시험 사례, 안내서 문장)를 고쳤다. 고친 뒤 안내서 자체 시험, c3·c3b·c3c·c4·c4b·c5·c7을 바이트 동일 미러에서 다시 돌렸고, 그 뒤 두 번째 스냅숏 쌍에서 패키지 파트가 바뀌지 않았다(c0). 읽기 전용 트리(w7–w12, verification, kf_gap)는 점검 전체 동안 바뀌지 않았다.

## 5. 한계와 남은 일

1. **v4.1 등록이 동결되지 않았다.** 리허설은 rev 1 등록에 v4.1 운영 기능을 얹은 것이다. 동결 뒤: 설정을 동결 등록과 고정 모듈로 채우고, 분석자 감싸개(KF-G 파일·약속값), 등록된 PUB 순서 시드, 동결 사전 job 블록에 참조 스크립트를 맞춘 다음 리허설·건식 실행을 다시 해야 한다. 이 패키지는 그 결합을 시험하지 않았다.
2. 체인 T(tools)에는 v4.1 기능의 연결 코드가 없다. 체인 T로 v4.1을 돌리려면 연결 코드가 먼저 필요하다.
3. 모든 시험은 시뮬레이션이다(가짜 heavy-hex 백엔드, 무잡음 Aer, 흉내 런타임). IBM의 결과 형식, 메타데이터 반환, 섞어 제출한 PUB의 결과 순서, 사용량 보고, 실제 kingston ISA 표현은 확인하지 못했다. 사전 job의 통계 기준값은 모형 값이고 하드웨어 기준값은 다를 수 있다(정지는 언제나 안전).
4. KF-G의 헛된 STOP ≤ α_KF는 정확한 곱 법칙에서만 정리다. 잡음 있는 KF는 몬테카를로로만(표 6,000개 경보 0) 뒷받침된다. KF-G는 막기만 하고 키당 상한은 그대로다.
5. 풀린 PUB 순서를 운영자가 바꾸면 제출 전에는 막지 못하고 판정에서 Job B 무효가 된다(데이터를 쓰고 결론 없음).
6. 강화 감사는 등록 범위의 정상 트랜스파일 변형 447개 중 13개(`id` 게이트)를 등록 감사와 같이 경보한다. 안전 쪽이지만 그날 제출이 막힐 수 있다. `s4b_prepare.py`는 `id`가 든 ISA 묶음을 먼저 거부한다(Job A 전 `--force`로 다시 트랜스파일).
7. RUN_FILES와 약속값의 "공개 기록에서 다시 읽은 값"은 사람이 옮겨 적는다. 스크립트는 공개 기록 자체에 접속하지 않는다.
8. w12 점검의 사소한 주의(사용량으로 bool·숫자 문자열 허용, 심판 `--out` 경로 검사, 저장소 `.gitignore`의 `referee_sealed` 규칙 없음)는 다섯 건 범위 밖이라 그대로다.
9. 같은 모델의 에이전트가 쓰고 점검했다. 독립성은 코드 경로(독립 감사 재구현, 독립 사전 job 평가기, 스크래치 git)로만 확보했다. 사람 검토는 없다.

## 6. 파일과 재현

| 경로 | 내용 |
|:--|:--|
| `tools/`, `secrets/`, `audit_tests/` | 고친 w12 파트 사본 |
| `guide/OPERATOR_GUIDE_KO.md`, `guide/CHECKLIST_KO.md` | v4.1 운영 안내서·점검표 |
| `guide/ref/` | 참조 스크립트(새: `s3c_calib.py`, `s4p_order.py`, `kfg_v41.py`) |
| `guide/calib/` | 사전 job 회로·생성기·리허설 블록 |
| `guide/v41_config_template.json`, `guide/v41_rehearsal_config.json` | 설정 틀, 리허설 설정 |
| `check/` | 고친 점검 묶음(c0–c9), `results.json`, `out/`(파트 자체 시험의 재실행 출력은 `out/rerun_parts/`), `logs/`, `COMMANDS.md` |
| `PROVENANCE_COPY.json`, `PROVENANCE.json`, `provenance_reasons.json`, `p0_provenance.py` | 복사 출처와 바뀐 파일 |
| `results.json`, `COMMANDS.md` | 요약, 재현 명령 |


# V-eval6 PART H1H2 — 독립 검증 결과 (동결 캠페인 v4.3, 2026-12-08)

- **대상 동결 등록**: `w15_campaign_v4_3/campaign_v4_3.json`
  - 시작·끝 SHA-256 모두 `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` (불변 확인).
- **단일 사용자 패키지**: `w15_campaign_v4_3/USER_PACKAGE/` (고정 정규 파일 36개, 트리 다이제스트 `2a839499f49d9335f9d6924be61d46dceedd4bf0f09759e05030ec2fe51e40ff`).
- **최종 판정**: **H1 = MET (충족)**, **H2 = MET (충족)**. V-eval5에서 미충족이었던 H2-c2(바이트코드 `.pyc` 우회)와 H2-f(멈춘 시도 반환 묶음의 평문 매니페스트 해시 누설, 종료 시 SIGMA 개봉, 인스턴스 재사용)가 결정 H-D8의 수정으로 모두 닫혔음을 동결 바이트 위에서 독립적으로 확인했다.
- **검증 범위 및 준수 사항**:
  - 시뮬레이션 및 STUB 런타임 전용. IBM 호출 0건, 자격 증명 미접근, `git` 명령 0건.
  - `w8`–`w15`, 이전 `verification/*`, `kf_gap/` 수정 0건. 모든 산출물은 `verification/v_eval6_parts/H1H2/` 안에만 작성했다.
  - 저장소 `referee_sealed/`를 직접 읽지 않았다(고정된 `w10_tools/leakscan.py`만 호출). 어떤 파일 ID → 키 대응표도 저장소 안에 기록하지 않았다.
  - 모든 임시 작업 디렉터리(`/tmp/v43_eval6_h1h2_*`)를 검증 직후 완전히 삭제했고, `w15_campaign_v4_3/` 및 `verification/v_eval6_parts/H1H2/`에 `__pycache__`·`.pyc`·`.pyo` 잔여물 0건을 확인했다.
  - 검증자는 별도 세션의 AI 에이전트이며 사람 검토자가 아니다.

---

## 1. 판정 요약

| 기준 | 판정 | 결정 수치 및 근거 |
|:--|:--|:--|
| **H1** (납품 및 회로 고정값 연속성) | **MET** | v4.2(`6a727dda…`) → v4.3(`668b8444…`) 납품 블록·고정값 17/17 동일(Job A 7 PUB, Job B 17 PUB, 보정 사전 job 4회로, 탐침 4회로, 카나리아 4회로, `w8` 컴파일러·라이브러리·매니페스트). `w8` 매니페스트 13/13 회로(표적 10, KAT 2, KF 1) 디스크 SHA-256·단일 ID 줄·QASM3 파싱 일치. 고정 `compile_hdirect.py`로 `d=1..10` 새로 컴파일 후 `qiskit.qasm3.loads` 재파싱 + 자체 5큐비트 정확 분기 상태벡터 시뮬레이터로 검증: **최대 무잡음 TVD = `1.7707e-15` (≤ `1e-12`, 10/10 통과)**. `referee_sealed/` 미열람 상태에서 표적 10/10·KAT 2/2 라벨 불변 전단사 일치. KF 회로 정확 곱 법칙(`TVD = 0.0`, CZ 330). 카나리아 4/4·사전 job 4/4(KF0 CZ 330)·탐침 4/4 모두 QASM3 깨끗하게 파싱 및 기대 무잡음 분포 일치. |
| **H2-a** (동결 등록·단일 패키지 고정·누설 검사) | **MET** | `campaign_v4_3.json` SHA-256 = `campaign_v4_3.sha256` = `668b8444…`. `pins` **76/76** 전원 디스크 일치(누락 0, 불일치 0) + 부가 파일 주장(`design_screens`·`fragments`·`fix_files`·`theory`·`from_draft`) **71/71** 일치. Job B ID 다이제스트·`rule_canonical_sha256`·동결 시드 약속값 재계산 일치. `USER_PACKAGE/` 정규 파일 정확히 **36개**(심링크 0, `.pyc`/`.pyo` 0, `__pycache__` 0, 36/36 고정, 트리 다이제스트 `2a839499…` 정확 일치). `THEOREM_v4_3.md`(`3763be90…`) 및 `analyst_allowlist_v4_3.json`(`d865c36b…`) 일치. v4.2 `campaign_v4_2.json`(`6a727dda…`)·`THEOREM_v4_2.md`(`68c9b361…`) 미변경 확인. `check_user_package.py`: v4.3 정상 통과(`PACKAGE OK`, `--show`, 빈 `pycache_prefix`), **v4.2 등록 거부**, **구형 `w14_campaign_v4_2/package` 거부(v4.3·v4.2 모두)**, 잘못된 SHA-256·`pycache_prefix` 누락/비어 있지 않음 거부. 고정 `w10_tools/leakscan.py` 실행(등록·허용목록·개정이력·`THEOREM_v4_3.md`·`USER_PACKAGE/` 총 40파일): **발견 0건(exit 0)**. |
| **H2-b** (결정 상수의 등록 참조) | **MET** | `budget_v42.rules`가 `limit_s`·`cap A`·`tolerance_s`·`capB_min_s` 변경을 정확히 추종하고 불일치 cap·NaN·PRE cap 불일치 3/3 거부. `hwlib.window_days`(28→21 추종)·`hwlib.settings`(등록 블록 직접 반환)·`s3_probe.probe_constants`(F8 문턱 41→42 추종, NaN 거부) 확인. 등록 내부 반복 상수 8/8 일치. |
| **H2-c** (바이트코드 `.pyc` 및 변조 내성) | **MET** | 공격 하네스 양성 대조: 위조 timestamp 및 unchecked-hash `.pyc`가 비보호 `python -I -B`에서 카나리아를 실제 실행함(2/2). 동결 v4.3 미러(`/tmp/v43_eval6_h1h2_tamper/`) 시험 **36/36 전원 방어, 카나리아 실행 0건**: `hwlib.py`, `s3_probe.py`, `s4c_audit.py`, `referee_v42.py`, `budget_v42.py`, `rule_v42_extras.py`, `verified_run.py`의 timestamp·unchecked-hash 위조 `.pyc` 및 loose `.pyc` **100% 거부**; `isa_audit.py` 위조 `.pyc`는 C2 검증 바이트 실행으로 무시(카나리아 0); 심링크 치환(동일 내용 포함) 거부; 변조 `REBLIND_V4X_RULE.json` 거부(`preflight`/`reblind`/`derive_check`/`circuit_bound_keys` 직접 호출); 변조 `isa_audit.py` 거부(`preflight`/`s4c_audit`/`load_hardened` 직접 호출); `USER_PACKAGE` 내 비고정 추가 파일·`.pth` 거부; `$WS/__pycache__` 및 `$WS/analyst_A/__pycache__` 거부. |
| **H2-d** (PSI/SIGMA 봉인 분리 및 인스턴스 소진 규칙) | **MET** | 동결 v4.3에 대해 `reblind_v4x.py prepare` 실행(봉인 권한 `0600`/`0700`), `derive_check.py --mode public` 및 `--mode psi --mode operator`(SIGMA `chmod 000`) 모두 PASS. **멈춘 시도(`ws_stopped`)**: `referee_sigma/*`를 전 구간 `chmod 000`으로 잠근 채 `s0_preflight` → `s2_backend` → `s4a_layout` → `s4b_prepare`(A/B) → `s4c_audit`(A/B) → `s4p_order check` → `P1` → `PRE` → `Job A` → `refetch` → `gate (RUN_B)` → 종료 `s4g_referee final` → `s6_package`까지 전부 성공(`outcome: no-conclusion`, `sigma_seal: closed`, `opened_map` 미생성, `verdict_due: false`, `hygiene_findings: 0`, `leakscan_exit: 0`, `instance.burned: false`, S1/S2/S5 충족). 비소진 인스턴스 재사용(`s0_preflight --prior-attempt-ws ws_stopped`) 허용(exit 0). **정상 경로(`ws_happy`)**: `final` 직전까지 SIGMA `chmod 000` 전 단계 통과; Job B 제출 의도 직후 `USE_LEDGER.jsonl`(모드 `0600`, ID 0건)에 `targets_job_submission_intent` 소진 기록 → 신규 시도 `s0_preflight` **거부**; SIGMA 잠금 상태 `final`은 `dupblock_B.json` 공개 및 `sigma_seal_opened` 소진 기록 이후 SIGMA 읽기에서만 `PermissionError`; SIGMA 잠금 해제 후 `final` 성공(`success`, 10/10 정답 인증, 거짓 0, `p = 1/3628800`), `s6_package` clean(`hygiene_findings: 0`, `leakscan_exit: 0`); SIGMA 개봉 후 `s0_preflight` 거부(원장 기반 및 원장 제거 시 `--prior-attempt-ws` 심층 방어 모두 거부). 별도 인스턴스의 `s6_package --record-burn` 후에도 `s0_preflight` 거부. |
| **H2-e / H2-f** (전수 7,257,600 σ-열거 및 반환 묶음 위생) | **MET** | 자체 2스레드 C++ CommonCrypto SHA-256 열거기(`v5_sigma_enum.cpp`)로 **`10! × 2! = 7,257,600` 결합 배정 × 5개 해시 계열 + `3,628,800` 표적 배정 × 2개 계열 = 총 43,545,600회 SHA-256 평가**(19.84초, 전체 64-hex 및 12-hex 이상 접두어 검사): ① 재블라인드 인스턴스 공개 파일(5파일, 174개 hex 토큰) **0건**; ② 멈춘 시도 공개 반환 묶음(41파일, 324개 hex 토큰) **0건**; ③ 정상 경로 공개 반환 묶음(51파일, 522개 hex 토큰) **0건**. **양성 대조 6/6**(`op_dump`, `op_dump` 16-hex 접두어, `op_canon`, v4.2형 평문 `inventory_digest`, `sigma_dump`, `sigma_canon`)은 모두 **정확히 1/1 유일 복원**. 비공개/ID별 회로·ISA·QPY·`referee_sealed` 해시 156개 대조에서도 공개 3개 군 모두 **0건**. 인스턴스 공개 파일 64-hex 토큰 **157/157 전수 분류**(동결 v4.3 148, 공개 파생/ID 5, 솔트·시드 약속값 4, **미분류 0**). |

---

## 2. 세부 검증 방법 및 결과

### 2.1 H1 — 납품 연속성 및 무잡음 재검증 (`v1_h1_delivery.py`)
- 동결 `campaign_v4_3.json`(`668b8444…`)과 동결 `campaign_v4_2.json`(`6a727dda…`)의 모든 납품 관련 블록(`design`, `registers`, `calibration`, `kat_key_set`, `N_T`, `jobs`, `paths`, `rule`, `kf_g`, `gate`, `job_b_validity`, `order_guard`, `calibration_prejob.{pubs,rules,module_sha256}`)과 납품·사전·탐침 회로 핀이 모두 일치함을 확인했다.
- 고정 `w8_hdirect/compile_hdirect.py`를 곡선 좌표 `(7, 2, 6), G=(1, 3), Q=[d]G`로 `d=1..10`에 대해 새로 실행하고, 생성된 OpenQASM 3 문자열을 `qiskit.qasm3.loads`로 재파싱한 뒤 자체 작성한 5큐비트 정확 분기 상태벡터 시뮬레이터로 256-cell 분포를 계산해 이론 Fejér Shor 분포와 비교했다:
  - `d=1..10` 모두 `TVD ∈ [1.305e-15, 1.771e-15]` (기준 `≤ 1e-12` 대비 500배 이상 여유).
  - 주석/ID 줄 제거 비교로 납품된 `w8_hdirect/qasm/` 표적 10개·KAT 2개가 새로 컴파일한 회로와 정확히 일대일 대응됨을 `referee_sealed/`를 읽지 않고 확인했다.
  - 납품 KF 회로는 CZ 330개이며 무잡음 곱 분포 편차 `TVD = 0.0`.
  - 카나리아 `CALA..CALD`(기대 칸 43, 212, 141, 78), 사전 보정 `KF0`/`CALZ`/`CALT`/`CALZXT`(기대 칸 0, 0, 85, 0; `KF0` CZ 330), 탐침 `PRB_ALIGN`/`PRB_PAT`/`PRB_PATC`/`PRB_MEMORY` 모두 OpenQASM 3 파싱 및 무잡음 검증을 통과했다.

### 2.2 H2-a / H2-b — 고정값·단일 패키지·누설 검사 (`v2_h2_pins_leakscan.py`)
- `campaign_v4_3.json`의 `pins` 76개 전수 및 `design_screens`·`fragments`·`fix_files_sha256`·`theory`·`from_draft` 71개 부가 파일 주장 전수가 디스크 바이트 SHA-256과 일치했다.
- `USER_PACKAGE/` 전수 탐색 결과 정규 파일 36개, 심링크 0, `.pyc`/`.pyo` 0, `__pycache__` 0이며 `r6_m4_redesign` 기준 경로로 계산한 트리 다이제스트가 `2a839499f49d9335f9d6924be61d46dceedd4bf0f09759e05030ec2fe51e40ff`로 등록과 정확히 일치했다.
- `tools/check_user_package.py`는 동결 v4.3에 대해 `PACKAGE OK`를 반환했고, v4.2 등록, 구형 `w14_campaign_v4_2/package`(임시 미러에서 v4.3·v4.2 모두 시험), 잘못된 SHA-256, `-X pycache_prefix` 누락, 비어 있지 않은 `pycache_prefix`를 모두 `PACKAGE REFUSED`(exit 1)로 거부했다.
- 고정 `w10_tools/leakscan.py`(`19c98152…`)를 `campaign_v4_3.json`, `analyst_allowlist_v4_3.json`, `campaign_v4_3_revisions.json`, `THEOREM_v4_3.md`, `USER_PACKAGE/` 전체(40파일)에 실행해 `n_findings: 0`(exit 0)을 확인했다.

### 2.3 H2-c — 바이트코드 `.pyc` 및 변조 내성 (`v3_h2c_tamper.py`)
- 비보호 모듈에 대한 양성 대조에서 timestamp(bitfield=0)와 unchecked-hash(bitfield=1) 위조 `.pyc` 둘 다 `python -I -B` 실행 시 실제로 로드·실행되어 카나리아 파일을 작성함을 먼저 증명했다(`-B`는 쓰기만 막고 읽기는 막지 않음).
- 이어 동결 v4.3의 정규 파일 미러(`/tmp/v43_eval6_h1h2_tamper/`)에서 위조 `.pyc`(7개 핵심 패키지 모듈 × 2형식 + `check_user_package` 검증 + loose `.pyc` + C2 `isa_audit.py` 위조 `.pyc`), 심링크 치환, `REBLIND_V4X_RULE.json` 변조, `isa_audit.py` 변조, `USER_PACKAGE` 추가 파일/훅, `$WS/__pycache__` 및 `$WS/analyst_A/__pycache__` 등 총 36개 공격 시나리오를 실행했다. 결과는 **36/36 방어, 카나리아 실행 0건**이었다.

### 2.4 H2-d / H2-e / H2-f — 봉인 분리, 소진 규칙, 전수 7,257,600 σ-열거 (`v4_h2def_seals_burn_enum.py`, `v5_sigma_enum.cpp`)
- 동결 `campaign_v4_3.json`에서 `reblind_v4x.py prepare`로 버리는 인스턴스를 생성하고 `referee_sigma/*`를 `chmod 000`으로 잠근 상태에서 멈춘 시도(`ws_stopped`: Job A 관문 `RUN_B` 통과 후 Job B 없이 종료 + `s6_package`)를 완주했다. S1(공개 형식 `preflight.json`), S2(공개 감사 영수증과 비공개 `audit_binding_{A,B}.json` 분리), S3(SIGMA 닫힘 유지), S5(최상위 `SHA256SUMS`와 비공개 `SHA256SUMS` 분리 및 위생 검사 0건) 모두 충족됐다.
- 소진되지 않은 인스턴스의 재사용(`s0_preflight --prior-attempt-ws ws_stopped`)이 허용됨을 확인한 뒤, 정상 경로(`ws_happy`)에서 Job B 제출 의도 시점·SIGMA 개봉 시점·별도 인스턴스 `--record-burn` 시점 모두 `USE_LEDGER.jsonl`(모드 `0600`, ID 미포함)에 소진이 기록되고 후속 `s0_preflight`가 즉시 거부됨을 확인했다(원장 파일이 없더라도 `--prior-attempt-ws` 심층 방어로 거부됨).
- 독립 C++ CommonCrypto 열거기(`v5_sigma_enum.cpp`, 2스레드)가 전체 `10! × 2! = 7,257,600` 결합 배정(총 43,545,600회 SHA-256)을 19.84초 만에 전수 검사했다. 인스턴스 공개 파일, 멈춘 시도 공개 반환 묶음, 정상 경로 공개 반환 묶음 모두 **0건**이었고, 합성 비솔트 양성 대조 6종(`op_dump`, 16-hex 접두어, `op_canon`, v4.2형 `inventory_digest`, `sigma_dump`, `sigma_canon`)은 모두 **1/1 유일 복원**에 성공했다.

---

## 3. 비차단(Non-blocking) 관찰 사항

아래 항목은 H1·H2 충족을 바꾸지 않는 기록·구현 세부 관찰 사항이다.

1. **동결 메타데이터 개수 표기**: `campaign_v4_3.json`의 `freeze.pins_rehashed.n_pins`는 `75`로 적혀 있으나 실제 `pins` 딕셔너리에는 `76`개 항목이 들어 있다(`analyst_allowlist_v4_3.json` 추가 전 집계로 추정; 76/76 전원 디스크 SHA-256 일치).
2. **초안 문구 잔존**: `amendment.id`가 `"v4.3-DRAFT"`이고 `amendment.h_d8_items["5"]` 설명에 `"pending main-session application + Freeze re-hash"` 문구가 남아 있으나, 실제 `theory.supplement`와 `freeze.theory_supplement`에는 동결된 `THEOREM_v4_3.md`(`3763be90…`)가 정상 고정되어 있다.
3. **`hwlib.sigma_dependent_digests`의 CAL pin 포함**: `isa_manifest.json`의 모든 행에서 `delivered_sha256`를 수집하므로 동결 등록의 공개 고정값인 `CALA..CALD` QASM 해시 4개도 금지 집합에 포함된다. `s6_package.py`는 `return/public/`에 `campaign_reblinded.json` 대신 `campaign.sha256`만 넣으므로 오탐은 발생하지 않는다(실제 0건 확인).
4. **비코드 디렉터리 추가 파일 검사 주체**: `hwlib.package_tree_problems`는 코드 디렉터리(`.py`가 고정된 디렉터리)의 비고정 추가 파일과 패키지 전역의 바이트코드·심링크·네이티브/장착 훅(`.so`/`.pyd`/`.dylib`/`.pth`)을 거부하며, 비코드 디렉터리(`USER_PACKAGE/guide/`)의 일반 텍스트 추가 파일은 `tools/check_user_package.py`(R3)가 거부한다.

---

## 4. 산출물 및 근거 파일

- 스크립트: [v1_h1_delivery.py](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/v1_h1_delivery.py), [v2_h2_pins_leakscan.py](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/v2_h2_pins_leakscan.py), [v3_h2c_tamper.py](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/v3_h2c_tamper.py), [v4_h2def_seals_burn_enum.py](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/v4_h2def_seals_burn_enum.py), [v5_sigma_enum.cpp](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/v5_sigma_enum.cpp)
- 결과 데이터(`out/*.json`): [v1_h1_delivery.json](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/out/v1_h1_delivery.json), [v2_h2_pins_leakscan.json](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/out/v2_h2_pins_leakscan.json), [v2_leakscan_v43.json](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/out/v2_leakscan_v43.json), [v3_h2c_tamper.json](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/out/v3_h2c_tamper.json), [v4_h2def_seals_burn_enum.json](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/out/v4_h2def_seals_burn_enum.json)
- 구조화 요약 및 실행 명령: [results.json](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/results.json), [COMMANDS.md](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/COMMANDS.md)

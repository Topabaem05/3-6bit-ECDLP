> **w13 사본 주의 (2026-12-07):** 아래는 w12 `w12_hw_package/check/`의 점검 기록을 그대로 복사한 것이다(그 점검이 찾은 FAIL 다섯 건이 이 패키지에서 고친 대상이다). 고친 사본으로 다시 돌린 점검 결과는 `results.json`, `out/`과 패키지 `../RESULTS.md`에 있다.

# w12 하드웨어 패키지 — PART check: 네 파트(tools, audit_tests, secrets, guide)의 독립 점검

- 작성일: 2026-12-07 · 디렉터리 `research/r6_m4_redesign/w12_hw_package/check/` · 작성: check 파트(Claude 에이전트, 같은 모델, 사람 검토 없음)
- **시뮬레이션만 했다.** IBM에 아무것도 제출하지 않았다. IBM 서비스에 연결하지 않았다. 자격 증명을 쓰지 않았다. qiskit-ibm-runtime을 설치하거나 불러오지 않았다(연구 venv에 없으므로 안내서의 IBM 쪽 명령은 로컬에서 멈춘다). 실제 저장소에서는 git을 실행하지 않았다. git은 저장소 밖 스크래치 저장소에서만(GIT_CEILING_DIRECTORIES, 별도 HOME, 전역 설정 없음) 실행했다.
- w8–w11, `verification/`, 다른 w12 파트의 파일을 쓰지 않았다. 네 파트의 시험은 저장소 밖 **바이트 동일 미러**에서 다시 돌렸다(코드 동일 확인: `out/c6_rerun_summary.json` `mirror_code_identical`). 작업 전후 스냅숏: 등록 rev 1(`6763d569…1d1a`)과 고정값 20/20, design_screens 3/3이 그대로이고, w7–w11·verification·네 파트 트리가 점검 동안 바뀌지 않았다(`out/c0_compare_before_after.json`).
- 봉인 자료(합성·재블라인드 대응표, salt, ISA 회로, 심판 출력)는 스크래치 디렉터리에만 생겼다. 이 디렉터리의 파일에는 파일 ID도, ID–키 대응도 없다(`c5`: 다섯 파트 모두 0건, 고정 leakscan 0건).
- 지식 저장소: llm-wiki CLI(`…/llm-wiki-drive/.venv/bin/llm-wiki`)가 없고 Hindsight MCP 끝점은 연결 거부였다. 저장소 파일만 근거로 썼다.

## 0. 결론

**HW PACKAGE PREP: NOT READY** — 이유는 두 묶음이다.

1. **실행 전에 고칠 작은 결함 5개**(모두 안전 쪽 수정, 판정 코드와 무관): (가) tools `budget_hw`가 등록 cap보다 큰 "제출 cap"을 받아 "U_A > cap_A + 5 s이면 B 미제출" 문턱을 옮긴다. (나) secrets `reblind.py`가 거부한 prepare 뒤에 추적 디렉터리에 `.gitignore`(`*`)를 남기고, (다) 공개 디렉터리가 git에서 무시될 때 거부하지 않아 공약이 조용히 푸시되지 않는다. (라) audit 파트의 강화 감사 CLI가 재블라인드(또는 v4.1) 실행을 감사하지 못한다(라이브러리는 된다). (마) 안내서 참조 스크립트의 sha256이 실행 기록에도, 데이터 전 공개 목록에도 없다. 덧붙여 심판이 약속값을 **공개 기록에서** 읽어야 한다는 문장이 두 체인의 절차에 없다.
2. **사용자·오케스트레이터 결정이 남음**: kf_gap 결론과 v4.1 여부(개정 훅은 합성 개정으로만 시험됨), 파생(재블라인드) 등록의 지위, 체인 T를 쓸 때의 rev 2.

같은 점검에서 **문서화된 경로(안내서 체인 R, 재블라인드 있음·없음 모두)는 Aer 대역으로 모든 명령을 끝까지 통과했고, 실패하거나 새는 단계가 없었다.** 네 파트의 주장은 모두 재현되었다.

| # | 점검 | 결과 | 근거 파일 |
|--:|:--|:--|:--|
| 1 | 등록·고정 트리 무결성 | PASS | `out/c0_*` |
| 2 | tools 자체 시험 재실행(t1–t5, t7, t8 무잡음·프레임·잡음) | PASS | `out/c6_rerun_summary.json` |
| 3 | tools 개정 훅 부정 경로(tools 파트가 쓰지 못한 시험) | PASS | `out/c1_tools_extra.json` A1–A7 |
| 4 | tools 추가 변조(심판, 실행기, 내보내기, 예산 입력, 고정값) | PASS(주의 4개) | 같은 파일 B–F |
| 5 | tools 예산 "U_A > cap_A + 5 s → B 없음" 규칙 | **FAIL** | 같은 파일 E2 |
| 6 | audit 자체 시험 재실행(t0, t1, t2 일부, t4, t5) | PASS | `out/c6_rerun_summary.json` |
| 7 | audit 독립 재구현(자체 백엔드·배치·오류·시뮬레이터·해석적 법칙) | PASS | `out/c2_own_audit.json` |
| 8 | audit 강화 감사를 재블라인드·v4.1 실행에 쓸 수 있는가 | **FAIL** | `out/c3b_hardened_audit_reblinded.json` |
| 9 | secrets 자체 시험 재실행(t1–t4) | PASS | `out/c6_rerun_summary.json` |
| 10 | secrets 스크래치 git 저장소 + autosync 사본 | PASS | `out/c3_secrets_check.json` S1–S3, S5 |
| 11 | secrets 공개 파일의 공격자 관점 분석 | PASS | 같은 파일 S4 |
| 12 | secrets 추가 prepare 변조 | **FAIL** | 같은 파일 S6(T2) |
| 13 | secrets 공개 디렉터리가 무시될 때 | **FAIL** | `out/c3c_public_ignored.json` |
| 14 | 통합: 파생 등록 + 안내서 체인 R, 파생 등록 + tools 체인 T | PASS | `out/c3_secrets_check.json` I1, I2 |
| 15 | guide 자체 리허설 재실행(오프라인, 스텁) | PASS | `out/c6_rerun_summary.json` |
| 16 | guide 부록 A 건식 실행(IBM 대신 Aer) | PASS | `out/c4_guide_dryrun.json` |
| 17 | guide 추가 변조 | PASS | `out/c4b_guide_tampers.json` |
| 18 | guide 참조 스크립트의 출처 고정 | **FAIL** | §3-5 |
| 19 | 다섯 파트의 ID 위생 | PASS | `out/c5_id_hygiene.json` |
| 20 | 안전 제약(IBM·자격 증명·런타임·git) | PASS | 이 문서 머리 |

## 1. 방법

- **재실행:** `research/r6_m4_redesign` 전체를 저장소 밖으로 복사(rsync, `__pycache__` 제외)하고 루트 `.gitignore`와 `tools/autosync.sh`도 복사했다. 각 파트의 재현 명령을 미러 경로에서 그대로 돌렸다(`rerun/*.sh`). 결과를 원래 출력과 비교했다(시간 필드 제외, 감사 행은 판정 다중집합으로 비교).
- **독립 구현:** 감사는 자체 QASM3 줄 파서, 자체 분기 상태벡터 시뮬레이터, 자체 **해석적** 이상 법칙 P(u,v) = (1/11) Σ_k |F_16(k/11 − u/16)|² |F_16(k·d/11 − v/16)|², 자체 백엔드(qiskit `CouplingMap.from_heavy_hex(7)`, 115큐비트)와 자체 T5 배치 탐색, 자체 텍스트 수준 오류 생성기로 만들었다. 감사 파트의 `hwmodel.py`·`faults.py`는 쓰지 않았다.
- **추가 변조:** 각 파트가 시험하지 않은 경우를 새로 만들었다(§2).
- **git 시험:** 저장소의 필요한 부분을 스크래치 git 저장소로 복사해 전부 커밋하고(실제 저장소처럼 모두 공개된 상태) 로컬 bare origin에 푸시한 뒤, `reblind.py`를 실제 CLI로, `autosync.sh` 사본을 `once`로 돌리고 **원격에 간 것**을 셌다.
- **건식 실행:** 안내서 부록 A의 명령을 순서대로 하위 프로세스로 실행했다. IBM이 필요한 명령은 그대로 불러 깨끗이 멈추는지 보고, 제출 호출 자리에는 안내서 자신의 오프라인 대역(`--fake`, `--offline`, 가짜 heavy-hex + qiskit-aer 무잡음)을 넣었다.

## 2. 파트별 결과

### 2.1 tools

- **재실행:** t1 14/14 등 모든 `all_ok` 참. t7 216/216 같은 결정. t8 무잡음·잡음 변조 17/17, 정직한 캠페인 success. t8 프레임 F = 2 success(PUB별 판정 20개 동결과 같음).
- **개정 훅(tools 파트 §7-1의 빈틈을 이 파트가 시험):**
  - 비활성 블록 8종(없음, null, {}, false, frames 비활성, frames {}, kf 빈 값, note만) 모두 `amendment_config() = None`. 비활성 블록이 든 합성 등록과 블록 없는 등록의 결정이 같다(success, 같은 서명).
  - 스키마 오류 17종 모두 `AmendmentError`(F = 1, 11, 2.0, True, 다른 규칙, gate job, 빈 jobs, 모르는 키, KF 음수 샷·모르는 job·ID 없음, 예산 배수 < 1·음수·bool, 객체 아님).
  - `frame_report`: 단위 6종과 F = 2의 모든 (ℓ₁, ℓ_f, c) 990개에서 보고·경보가 정의와 같다.
  - `apply_amendment`(초안만): 프레임 ID 개수 틀림·기존 ID와 충돌 거부, F = 2이면 Job B PUB 27개, 표적 블록 정렬, cap A 90 s / B 379 s(합 469 s), F = 10은 하드 예산으로 거부, KF 샷 증가 + KF PUB 추가는 cap A 134 / B 335.
  - 법칙 수준 프레임 캠페인(F = 2): 정직 → success 10/10. **키와 무관한 라벨 상수 장치**(모든 표적 역할 PUB가 같은 라벨) → FRAME_ALARM, Job B 무효, 결론 없음, 보고 거짓 인증 0. 같은 장치에서 개정 없는 동결·강화 사슬은 **failure-false-certification(거짓 9)**. 프레임 하나만 틀린 키 → 경보, 결론 없음. 프레임 하나가 균등 법칙 → 그 표적 NOT_CERTIFIED, partial 9/10, 경보 없음.
  - 봉인 프레임 지도 불일치 7종(키 ≠ c·d, 없는 표적, c = 1, c가 문자열, 프레임 누락, 두 프레임이 같은 표적·같은 c, 프레임을 표적으로 바꿈) 모두 판정 전에 `RefereeInputError`. 수정하지 않은 지도는 success.
- **추가 변조(거부됨):** 같은 job의 서로 다른 공개 약속값, A·B 샷 파일 맞바꿈, 공개 약속값과 다른 decode 위조, 분석자 디렉터리의 FIFO(멈추지 않고 거부)·동형 문자 파일 이름, 적대적 PYTHONPATH·PYTHONSTARTUP·PYTHONUSERBASE(심은 코드 실행 0, decode 바이트 동일), 5비트 레지스터, 공백을 붙인 메타데이터 ID, 사용량 inf·NaN·음수·None, sha256 앞부분만, 변조된 동결 사본.
- **주의(코드 결함은 아님 또는 사소):**
  1. decode와 **심판에게 건네는 약속값 파일을 함께** 고치면 받아들인다(거짓 인증 1). 신뢰의 뿌리는 공개 기록이다(tools §7-4). 그런데 TOOLS_MANIFEST의 제안 절차는 "commitments.json을 공개한다"고만 쓰고, 심판이 **공개된 사본**을 읽으라고 쓰지 않는다. 체인 R도 `$WS/publish/commitment_<job>.txt`(로컬 파일)와 사람의 확인 플래그를 쓴다.
  2. `referee_hw.py`의 `--out` 검사는 경로에 `referee_sealed` 이름이 있는지만 본다. git 작업 트리 안의 `referee_sealed/`도 받아들인다. 저장소 `.gitignore`에는 `referee_sealed` 규칙이 없다.
  3. 사용량으로 `True`나 `"21.0"`을 받아들인다(값은 같은 수).
  4. 샷 파일을 dict로 주면 TypeError(tools 파트가 이미 적은 사소한 문제).
- **FAIL — 예산 규칙(§3-1).**

### 2.2 audit_tests

- **재실행:** t0, t1(작업자 8), t2 prescreen·targets_a·others, t4, t5의 판정이 원래와 같다(t1: 등록 범위 안 447개, 등록 감사 오경보 13개 모두 `id`; t4: 357개 불일치 0; t5: 종료 코드 기대대로).
- **독립 재구현(`c2`):** ISA 회로 300개(정상 102, 법칙 변화 오류 132, 법칙 불변 이탈 66).

| 분류 | n | 자체 감사 | 강화 감사(audit 파트) | 등록 감사 |
|:--|--:|--:|--:|:--|
| 정상(level 0·1, x;x, rz 2π, barrier, sx⁴) | 102 | 경보 0 | 경보 0 | 경보 0 |
| 법칙 변화 — 표적 | 92 | 92 | 92 | 92 |
| 법칙 변화 — KAT | 18 | 18 | 18 | 18 |
| 법칙 변화 — KF | 6 | 6 | 6 | **2** |
| 법칙 변화 — CAL | 16 | 16 | 16 | 검사 없음 |
| 법칙 불변(배치·레벨 3·KF CZ 삭제 등) | 66 | 43 | 47 | **0** |

  - 자체 해석적 법칙이 납품 표적·KAT 12개와 TVD 6.3e-15로 같다(규약 8개 중 k → −k 대칭으로 같은 4개만 맞음, 나머지 0.75). 납품 KF 곱 법칙 TVD 4.7e-16, CAL 패턴 질량 1.
  - 자체 법칙과 등록 감사의 TVD 차이 최대 4.6e-15, 강화 감사와 4.6e-15(표적·KAT 전부).
  - 자체 감사와 강화 감사의 불일치 4건은 모두 법칙 불변 "조건부 X 삭제"다. 강화 감사의 전체 계기 비교는 잡고 자체 감사의 계기 근사(무작위 입력 4개의 법칙)는 못 잡는다(설계상 예상).
  - 결론: audit 파트의 주장(표적·KAT 법칙 변화 오류는 등록 감사가 모두 잡음, KF·CAL·배치는 등록 감사가 못 봄, 강화 감사는 모두 잡음)이 독립 코드·다른 백엔드·다른 오류 생성기에서 재현되었다.
  - CPU 중앙값(회로 하나): 자체 0.16 s, 등록 감사 2.8 s(표적·KAT), 강화 감사(등록 감사 포함) 3.4 s.
- **FAIL — 강화 감사 CLI(§3-4).**

### 2.3 secrets

- **재실행:** t1 14/14, t2 8/8, t3 5/5, t4 7/7.
- **스크래치 git 저장소:** `prepare --blinding analyst-blinded --leakscan require` 성공(13개 재블라인드). autosync 사본 실행 뒤 원격의 `hw_sealed/` 경로 0개, 봉인 **값**(salt, 새 이름 QASM sha256 13개, 봉인 파일 sha256, 무염 지도 다이제스트)을 담은 blob 0개, 공개 파일 6개 푸시. `verify-public` 통과. `open`은 `--confirm-unblind` 없이 거부, 정직한 개봉과 `verify-opening --deep` 통과, 표적 두 개의 키 교환과 다른 실행의 개봉은 거부.
- **공격자 관점(공개 파일 + 공개 저장소 전체):** 공개 파일 속 64자리 다이제스트 31개가 모두 공개 저장소로 설명된다(설명 안 되는 것 0). 봉인 파일 다이제스트 0, 새 이름 회로 다이제스트(169개 후보) 0, 옛 ID 0, 봉인 문자열 0. 파생 등록에서 ID를 역할 기호로 바꾸면 job 목록이 rev 1과 같고, 다른 최상위 항목은 `analyst`, `pins`, `reblinding`뿐이다. 역할 블록 안은 새 ID로 정렬되어 있다.
- **추가 prepare 변조:** 경로 이탈 라벨, 추적 디렉터리를 가리키는 심볼릭 봉인 루트, PATH에 git 없음, 봉인 루트 안의 공개 루트, 라벨 재사용 모두 거부. `--git-check off`(작업 트리 안)와 부정 규칙이 든 상위 `.gitignore`에서도 실행 수준 `*` 덕분에 봉인 파일이 원격에 0개. **FAIL 2건(§3-2, §3-3).**
- **통합(중요):** 파생 등록·운영자 manifest·봉인 지도·파생 허용 목록으로 안내서 설정 틀을 만들어 `s0_preflight.py`(pins 20/20, 회로 17/17, CAL 4/4)와 `selftest_offline.py`(안내서 명령 전체)를 돌렸다: **ok, success 10/10, 거짓 0.** 안내서 §0.4가 "확인하지 못했다"고 적은 운영자 manifest 형식 호환을 이것으로 확인했다. tools의 `run_analyst.py --check-only`도 파생 패키지를 받아들인다(캠페인 파일을 파생 이름 그대로 둘 때; `campaign_v4.json`으로 이름을 바꾸면 `CAMPAIGN_FILE_MISSING`).

### 2.4 guide

- **재실행:** `selftest_offline` ok, success 10/10, 거짓 0(146 s). `selftest_stub_runtime` ok, success, 인스턴스 식별자 0(133 s).
- **부록 A 건식 실행(`c4`, 31단계, 모두 기대대로):**
  - IBM 쪽 명령 5개(`--list`, `--backend`, 프로브 build, `s4b_prepare --backend`)는 "qiskit-ibm-runtime is not installed" 한 줄로 멈춘다(트레이스백 없음).
  - 거부가 기대인 단계: 저장소 안 `$WS`(디렉터리도 안 생김), `--confirm` 없는 프로브 제출, 두 번째 ISA 묶음, 관문 전 Job B, 시뮬레이션 영역 밖 배치를 플래그 없이 제출, 공개 확인 플래그 없는 관문, 두 번째 반환 묶음.
  - 제출 호출 자리: `s4d_submit --offline`(Aer)로 A·B. 최종 success 10/10, 거짓 0.
  - 누설: `$WS` 밖 쓰기 0(미러 트리 비교), `publish/` 6개 파일 고정 leakscan 0건, 자체 ID–키 쌍 검사 0, 분석자 디렉터리 = 허용 목록 파일 6개 + `out/`.
- **추가 변조(`c4b`):** 분석자 디렉터리에 심은 json.py, 공개된 sha256 뒤 바뀐 샷 파일, 약속값 뒤 바뀐 decode, U_A = 140 s(관문 STOP → B 제출 거부, 이유 "the gate file says STOP"), QPY 맞바꿈(manifest 그대로 / manifest까지 고침), 선언 sha256은 그대로인 변조 등록, B 두 번째 제출 — 모두 거부, 트레이스백 없음. ISA `.qasm` 사본만 고치면 제출은 진행된다. 이것은 설계대로다: 제출되는 것은 QPY이고, QPY는 감사한 텍스트 해시와 영수증에 묶여 있다.
- **FAIL — 참조 스크립트 출처(§3-5).**

## 3. 발견(FAIL) — 무엇이 틀리고 어떻게 고치나

1. **tools `budget_hw.next_job_cap`: 등록 cap보다 큰 제출 cap을 받는다.** A를 200 s로 제출했다고 기록하고(`record_usage`가 값을 검사하지 않음) U_A = 150 s이면 B를 허용한다(cap 325 s). 등록 규칙은 cap_A = 133 s 기준이므로 B를 내면 안 된다(등록 cap을 쓰면 `CAP_NOT_HONOURED:A`로 멈춤). 예산 합은 475 s 이하로 지켜지고, 앞선 운영자 편차가 있어야 생기며, 체인 T에만 해당한다. 고침: 제출 cap > 등록 cap이면 거부(또는 등록 cap으로 판정).
2. **secrets `reblind.py prepare`: 거부한 실행이 `.gitignore`를 남긴다.** 이미 있는(추적되는) 디렉터리를 `--sealed-root`로 주면 git 검사 **전에** `ensure_gitignore`가 `*` 파일을 쓰고, 거부 뒤 되돌리기는 이번에 만든 디렉터리만 지운다. 그 디렉터리의 새 파일은 이후 조용히 푸시되지 않는다. 고침: git 검사를 먼저 하거나, 이번에 만든 `.gitignore`도 되돌리기 목록에 넣는다.
3. **secrets `reblind.py prepare`: 공개 디렉터리가 git에서 무시되어도 성공한다.** `public_dir_ignored: true`를 보고만 하고, autosync는 공개 파일 5개 중 0개를 푸시한다. 그러면 "실행 전 공약 공개"가 조용히 일어나지 않는다(secrets COMMANDS §2.1의 GitHub 수동 확인만이 잡는다). 2번의 남은 파일이 이 상황을 만들 수 있다. 고침: `--git-check require`에서 공개 디렉터리가 무시되면 거부.
4. **audit `referee_isa_audit.py`(CLI): 재블라인드·개정 실행을 감사하지 못한다.** `common.campaign()`과 `delivered_texts()`가 rev 1 등록과 w8 manifest를 고정 경로로 읽으므로, 새 ID 이름의 ISA 파일을 찾지 못해 "an ISA file of the job is missing"로 끝난다. 라이브러리 `isa_audit.audit_job`에 새 ID 입력(봉인 지도, 이름 바꾼 납품 회로, 파생 등록)을 직접 주면 Job A 7/7, Job B 17/17 SUBMIT_ALLOWED. audit 파트는 강화 감사를 **필수**로 권하고 "설정만 바꿔 개정에 맞출 수 있다"고 적었지만, CLI에는 등록·회로·봉인 경로 인자가 필요하다.
5. **guide: 참조 스크립트의 sha256이 기록·공개되지 않는다.** `ref/*.py`(거부 규칙, ISA 준비, 샘플러 옵션, 관문의 B 미제출 규칙)는 판정 경로 밖이지만 실행 내용을 정한다. `preflight.json`과 반환 묶음에 이 해시가 없고, 안내서는 등록 sha256과 함께 공개하라고 하지 않는다. tools 파트는 자기 감싸개 도구에 rev 2(절차 개정)가 필요하다고 보는데, 안내서는 체인 R에 개정이 필요 없다고 본다. 두 판단의 차이는 고정 파일의 **경로**뿐이고, 둘 다 등록 밖 감싸개 코드를 더한다. 고침: `s0_preflight.py`가 `ref/*.py`의 sha256을 기록하고, 안내서 §0.1이 등록 sha256과 함께 이 목록을 데이터 전에 공개하게 한다(감싸개 코드의 지위는 오케스트레이터가 두 체인에 같은 기준으로 정한다).

이 다섯 가지는 모두 막기만 하는 수정이다. 판정 코드, 등록 상수, 키당 상한 논증은 바뀌지 않는다.

## 4. 하드웨어 실행 전에 남은 결정 (점검 결과가 아니라 결정 항목)

1. **kf_gap / v4.1:** 조사가 아직 진행 중이다. 이 점검은 개정 훅을 합성 개정으로만 시험했다(tools 프레임 F = 2, secrets 설정 확장점, audit `frame` 역할). 실제 v4.1 파일이 나오면 tools t8 frames, 이 파트의 c1 A6–A7, 안내서 `--config-template` 리허설, secrets 설정, audit CLI(§3-4 수정 뒤)를 v4.1 파일로 다시 돌려야 한다. F = 2 개정에서는 Job A cap이 133 s에서 90 s로 바뀐다(`c1` A4) — 프로브·예산 표도 다시 봐야 한다.
2. **파생(재블라인드) 등록의 지위:** campaign sha256이 바뀐다. 구조 동일성(이 파트 S4와 `verify-public`)과 체인 R 통합(I1)은 확인했다. 등록 개정으로 볼지 "등록의 인스턴스"로 볼지는 검증 규칙(§4.1)에 따라 오케스트레이터와 사용자가 정한다.
3. **도구 체인:** 체인 R(안내서)은 제출까지 완결되어 있고 재블라인드와도 맞는다. 체인 T(tools)는 제출·ISA 도구와 연결 코드가 없고 rev 2 제안이 필요하다. 체인 T를 쓰려면 연결 코드와 §3-1 수정이 먼저다.
4. 안내서 U-1–U-11, M4R·M4H 자동승인 결정의 사용자 확인.

## 5. 한계

- 모든 시험은 시뮬레이션이다. 실제 IBM Runtime의 결과 형식, `circuit_metadata` 반환, 행 순서, 사용량 보고, `max_execution_time` 최솟값, 실제 kingston ISA 표현은 확인할 수 없었다(안내서의 프로브 P1과 당일 감사가 처음 확인한다).
- 독립 감사(`c2`)의 계기 검사는 무작위 입력 4개의 법칙 비교다. 전체 크라우스 비교보다 약하다(법칙 불변 이탈 66개 중 43개 검출, 강화 감사 47개). 법칙 변화 오류의 정답은 이 파트의 시뮬레이터이며, 등록 감사와 강화 감사의 TVD와 4.6e-15 안에서 일치함으로 교차 확인했다.
- 오류 표본은 유한하다(회로마다 유형별 1개, 위치는 시드 고정 무작위). 두 회로 동시 오류와 다단계 오류는 넣지 않았다.
- 체인 R의 스텁 시험은 guide 파트의 흉내 모듈을 다시 돌린 것이다. 실제 qiskit-ibm-runtime API 이름은 확인하지 못했다.
- 작성자와 점검 대상 모두 같은 모델의 에이전트다. 독립성은 코드 경로(자체 파서·시뮬레이터·해석적 법칙·백엔드·오류 생성기, 스크래치 git)의 분리로만 확보했다.

## 6. 파일과 재현

| 파일 | 내용 |
|:--|:--|
| `c0_integrity.py` | 등록 고정값과 트리 스냅숏·비교(파일별 목록은 스크래치에만) |
| `rerun/*.sh`, `c6_rerun_summary.py` | 네 파트 시험의 미러 재실행과 원래 출력 비교 |
| `c1_tools_extra.py` | tools 개정 훅 부정 경로와 추가 변조 |
| `c2_own_audit.py` | 독립 ISA 감사 재구현과 오류 표본 |
| `c3_secrets_check.py`, `c3b_hardened_audit_reblinded.py`, `c3c_public_ignored.py` | 스크래치 git 저장소의 재블라인드, 공격자 분석, 추가 변조, 체인 R/T 통합, 강화 감사 호환, 공개 디렉터리 무시 |
| `c4_guide_dryrun.py`, `c4b_guide_tampers.py` | 안내서 부록 A 건식 실행과 추가 변조 |
| `c5_id_hygiene.py` | 다섯 파트의 ID 위생과 고정 leakscan |
| `c9_results.py` | `results.json`(점검별 PASS/FAIL과 결론 줄) |
| `out/*.json`, `logs/` | 결과(개수·판정만) |
| `COMMANDS.md` | 재현 명령 |

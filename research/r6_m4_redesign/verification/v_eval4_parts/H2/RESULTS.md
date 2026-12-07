# V-eval4 / 파트 H2 — 캠페인 v4.1 등록의 독립 검증 (M4H 기준 H2)

- 작성일: 2026-12-07 · 역할: 독립 검증자 · 디렉터리: `research/r6_m4_redesign/verification/v_eval4_parts/H2/`
- 대상: `w13_campaign_v4_1/campaign_v4_1.json`(v4.1, 결정 H-D6). sha256 작업 시작 `ef50bd3b…4a56487`, 작업 끝 `ef50bd3b…4a56487`(같음, `sha256_start.txt`, `sha256_end.txt`). 공개 파일 `campaign_v4_1.sha256`과 같습니다.
- 코드는 모두 이 디렉터리에서 새로 썼습니다(QASM 해석기·분기 시뮬레이터 `h2truth.py`, 누설 검출기 `h2leak.py`, 해시·상수·변조·누설 스크립트). 생산자 모듈은 변조 시험의 **시험 대상**으로만 실행했고, 공개 컴파일러 `compile_hdirect.py`는 해시 복원 시험(h2_06)의 도구로만 썼습니다(sha256 확인 뒤).
- 시뮬레이션만 했습니다. IBM에는 아무것도 보내지 않았고 자격 증명, 네트워크, git을 쓰지 않았습니다. w8–w12, 앞 회차 verification, kf_gap, w13은 읽기만 했습니다. 임시 사본은 스크래치 패드와 이 디렉터리의 임시 폴더에 두고 지웠습니다.
- 파일 ID와 키의 관계는 메모리 안에서만 만들었습니다(자체 시뮬레이션). 봉인 manifest는 메모리 안에서 한 번 비교해 **개수만** 적었습니다(13/13). 강화 감사 변조 시험에서도 고정 CLI가 봉인 manifest를 메모리로 읽었고, ID와 키를 잇는 출력은 버렸습니다. 봉인 순서 시드도 메모리 안에서 약속값 확인에만 썼고, 시드와 순서는 어디에도 적지 않았습니다. 이 디렉터리의 파일 27개(results.json 제외)를 자체 검출기로 다시 검사해 발견 0건입니다.
- llm-wiki와 Hindsight는 쓰지 않았습니다(과제 지시, Hindsight 끝점 연결 거부).

## 0. 판정

| 기준 | 판정 | 판정을 정한 수치 |
|:--|:--|:--|
| **H2 등록(v4.1)** | **MET** (주의 사항 있음, §6의 1–4번) | 해시 필드 88개 모두 해석(미해석 0), 해시 확인 90/90 일치. 봉인 시드가 등록 약속값을 엶(파일 0600, 디렉터리 0700, 저장소 밖). 상수 일관성 44/44, 모듈 내장 상수 5/5. 변조 시험 45/45가 기대대로 나옴(분석자 21, 심판 16, 사전 job 7, 기준선 1). 분석자는 자기 디렉터리 밖 파일을 0개 열었고, 심판 Ctx가 연 저장소 파일 5개는 모두 고정 파일. 누설 검사: 파일 6,796개, 생산자 공개 파일 6,144개와 분석자 파일 11개에서 LEAK·REVIEW·회로 해시 연결 0건. 삽입 순서 사건 14건(≥ 4개 키 ID)이 모두 정준 순서, 키 순서·CZ 순서 0건. 수열 40,995개에서 ID 순서 일치 0건, 파일 간 순열 일치 0건. 검출기 대조: 양성 20/20, 음성 8/8. |

- 주의 사항 요약: (1) 강화 ISA 감사 파일(isa_audit.py, common.py, audit_config.json, referee_isa_audit.py)은 고정돼 있지만 **불러올 때 등록 고정값과 대조하지 않습니다**. 변조한 isa_audit.py로 SUBMIT_ALLOWED가 나왔습니다. (2) 심판은 decode의 입력 해시를 대조하지 않습니다(악의적 분석자의 조작 KF-G 파일로 통과, R16). (3) 진행 중인 다른 검증자(H8)의 공개 파일에 ID별 회로 파일 해시가 있고, 공개 컴파일러로 키 12/12를 복원할 수 있습니다. (4) 봉인 대응표가 저장소 안에 있습니다(등록 자신의 규칙과 어긋남). 판정은 생산자 등록과 생산자 공개·분석자 파일에 대한 것입니다.

## 1. 방법

| 구성 | 이 파트의 코드 | 생산자 코드의 쓰임 |
|:--|:--|:--|
| 해시 고정값 | `h2_01_pins.py`: 등록 안의 64자리 16진 값을 모두 열거해 규칙별로 해석. 파일은 바이트 해시, 비파일 해시(rule 정준 해시, Job B ID 목록 해시, 패키지 트리 집계 해시, 순서 약속값)는 자체 구현 | 없음 |
| 상수 | `h2_02_consts.py`: 중복·유도 상수 재계산, 모듈 내장 상수(ast), 정적 읽기 지도, 자체 시뮬레이션으로 패턴 칸·사전 job 칸·CZ 확인 | 없음(소스는 텍스트로만 읽음) |
| 불러올 때 해시 검사 | `h2_03_tamper.py`: 자체 샷 파일 작성기, 자체 이상 법칙에서 뽑은 데이터, 메모리 안 가짜 키, 시험용 시드 사본 등록(TESTCOPY) | analyst_v41, referee_v41, prejob_v41, referee_isa_audit, hwlib을 **시험 대상**으로 실행 |
| 참값 | `h2truth.py`: 자체 QASM 해석기와 분기 상태벡터 시뮬레이터 | 없음 |
| 누설 검사 | `h2leak.py`, `h2_04_leak.py`(저장소 전체), `h2_05_leak_controls.py`(대조) | 없음 |
| 해시 복원 | `h2_06_hash_recovery.py` | compile_hdirect.py를 도구로 실행(고정값 확인 뒤) |

- 자체 시뮬레이터 확인: E(F_7): y² = x³ + 2x + 6, G = (1, 3)의 위수 11. 납품 키 회로 12개는 자체 Fejér 법칙과 TVD 최대 1.6e-15, 두 번째로 가까운 키와 0.714 이상 차이. KAT 키 집합 {2, 3}(등록과 같음), 표적은 키 1..10을 덮음. 봉인 manifest와 13/13 일치(개수만 기록). L-direct 예비 회로 12개도 같은 방식(12/12).
- KF 회로의 무잡음 법칙은 δ(u = 0) × F16(1/32 − v/16)과 TVD 5.1e-16입니다(H-D6 (5)의 정정 서술과 같음, 곱 법칙과 TVD 5.4e-16). KF0는 칸 0의 점질량(1 − 1e-15), CALZ 0, CALT 85, CALZXT 0, CALA–CALD 43, 212, 141, 78로 등록값과 같습니다. KF0의 CZ는 330입니다.

## 2. 해시 고정값 (`out/h2_01_pins.json`)

| 묶음 | 일치 | 내용 |
|:--|--:|:--|
| base_registration | 1/1 | rev 1 `6763d569…` = 파일 = `campaign_v4.sha256` = 개정 기록의 old_sha256 |
| amendment.fragment | 1/1 | protocol 조각 |
| rule | 5/5 | rule_s_v3.py와 prereg v3(w9·w10 두 위치), rule 정준 해시(자체 계산 = prereg 필드) |
| analyst | 4/4 | analyst.py, analyst_view.json, 허용 목록 v4.1, 진입점 analyst_v41.py |
| kf_g | 2/2 | kfg_v41.py, analyst_v41.py |
| job_b_pub_order | 4/4 | 등록 Job B ID 목록 해시(자체 계산), 순서 약속값(봉인 시드로 자체 계산), pub_order_v41.py, operator_v41.py |
| calibration_prejob | 5/5 | KF0, CALZ, CALT, CALZXT 회로와 prejob_v41.py |
| hardware_package | 10/10 | 수정 파일 9개 항목, 패키지 트리 집계 해시(자체 구현, 파일 208개) |
| pins | 38/38 | rev 1 고정 20개 + v4.1 모듈·회로 10개 + 허용 목록 + 강화 감사 7개 |
| design_screens | 17/17 | 동결 전 시뮬레이션 근거 파일 |
| theory | 3/3 | THEOREM_v4.md, THEOREM.md, V-proof2 RESULTS.md |
| **합계** | **90/90** | 해시 필드 88개 중 미해석 0. 텍스트 안 해시 참조 1/1(rev 1 sha) |

교차 확인(모두 참, 한 가지 예외는 아래):
- 허용 목록 구성원 6개가 원본과 같고 모두 등록 pins에 있음. 초안 허용 목록과 구성원이 같음(초안 파일 해시 일치).
- 강화 감사 파일 7개, gate·job_b_validity·outcome_table의 code 필드 파일, v4.1 블록의 모듈·회로 파일이 모두 pins에 있음.
- 벤더 사본 circuit_audit_w10.py = 등록 audit 고정값. 패키지 frozen 사본 9개 = pins.
- 운영자 manifest: 회로 13/13 해시 일치(합계만 기록), ID 집합과 역할이 등록과 같음. analyst_view ID 집합과 KAT 키 집합이 등록과 같음.
- 조각의 pins_add 10개가 등록과 같음. 초안 허용 목록은 최종 파일로 바뀌어 고정되지 않음(동결 문서에 적힌 대로).
- rev 1 pins 20/20과 design_screens 3/3이 그대로 이어짐. prereg 내부 참조 9/9(파일 8 + v2 정준 해시 1), w9 *.sha256 2/2.
- 내장 상수: analyst.py의 RULE_S_V3/PREREG_V3, rule_s_v3.py의 PREREG_V3, analyst_v41.py의 ANALYST_SHA256이 등록과 같음.
- 예외: 패키지 안내서 `guide/calib/*.qasm` 4개는 등록 회로와 **주석 줄만** 다릅니다(바이트 해시 다름, 코드 줄 같음). 체인 R의 s3c_calib는 등록 블록의 경로(`protocol/circuits/`)를 sha256 확인 뒤 읽으므로 이 사본은 쓰지 않습니다.
- 봉인 시드: 저장소 밖, 파일 0600, 디렉터리 0700, 약속값을 엶, 봉인 파일에 ID 없음.

## 3. 상수 (`out/h2_02_consts.json`, `out/h2_03_tamper.json`)

- 등록 안의 중복·유도 상수 44/44가 맞습니다. 예: N_T와 job별 샷, CAL 샷, 순서 가드 z·frac, 예산 480 s, 이동 상한 여유 5 s, KAT 키, α_KF = 1e-3 = constants.v4_1, 문턱 ln 1000 = 6.907755278982137, KF-G 분할 [2, 8] = prereg 분할, λ, 사전 job 샷 2,048·cap 30 s·여유 5 s, c* = 350/159,744 s = 2.191006 ms, cap A 133 = ⌊5·7 + 45,056 c*⌋, cap B 336 = ⌊5·17 + 114,688 c*⌋, 합 469 ≤ 470, 사전 job 전 509 s = 30 + 469 + 10, 후 479 s, 600 s 계획 최악 552.7 s, 사전 job R5 비용(기준·비관, PUB별·job별), 사전 job 규칙의 분모·비율 문턱(92/2,048, 193/12,288, 192/6,144), 통계량 정의 문장 = prejob_v41.py 코드, 패턴 칸과 기대 칸 = 자체 시뮬레이션, CALA·CALC·CALD 비트 서명 8개가 서로 다름, F-C 꺼짐, 두 번째 시도·탐침 없음.
- 모듈 내장 상수 5/5: kfg_v41의 LAMBDAS·ALPHA_KF·SPLIT, pub_order_v41의 DOMAIN, analyst_v41의 ANALYST_SHA256이 등록과 같습니다. kfg_v41의 기본값은 분석자·심판이 등록값을 넘기므로 쓰이지 않습니다. 남은 숫자 상수는 정의(누설 칸 {8,12,14,15}, 시드 32바이트, 재계산 허용오차 1e-9 = 등록 fail_closed 문장)뿐입니다.
- 등록에서 읽는다는 동적 증거(사본 등록을 자기 sha256과 함께 줌): α_KF = 1e100 → 문턱 ln 1e-100 = −230.3, A·B 모두 KF-G 경보(A09). 순서 가드 z = 0, frac = 0 → 가드 경보(A18). KAT 샷 4,096 → job A 미완료, KF-G 실패 폐쇄 경보(A19). 사전 job 문턱 −1 → P2, 기대 칸 84 → P1, cap 4 s → P5_CAP, 필요 잔여 600 s → P5_USAGE_WINDOW(P02–P05).
- 등록과 모듈이 어긋나면 거부: λ 변경(A11), 분할 변경(A12), kf_g 비활성(A15).
- `constants.v4_1` 블록은 어떤 코드도 읽지 않는 기록용 사본입니다. 값은 실제로 읽히는 블록과 모두 같습니다.

## 4. 불러올 때의 해시 검사 (`out/h2_03_tamper.json`)

| 경로 | 결과 | 내용 |
|:--|:--|:--|
| analyst_v41.analyze_v41 | 21/21 기대대로 | 등록 sha 없음·틀림 거부(A01, A02, A10). analyst_v41.py, kfg_v41.py, analyst.py, rule_s_v3.py, prereg, analyst_view 변조 거부(A03–A08). 등록의 고정값 변경(모듈, 래퍼, analyst, view) 거부(A13, A14, A16, A17). 샷 셀 1비트 변조, 다른 등록용 샷 파일 거부(A20, A21). 기준선: A에서 KAT 2개, B에서 12개 인증, KF-G log E −106.6 / −102.6(문턱 6.91), 경보 없음. 분석자가 자기 디렉터리 밖에서 연 파일 0개 |
| referee_v41.Ctx | 6/6 | 등록 sha 틀림 거부(R01). referee_v4.py, referee.py, kfg_v41.py, pub_order_v41.py 변조 거부(R02–R05). 변조 없는 사본 적재(R06). Ctx가 연 저장소 파일 5개(등록 + 고정 모듈 4개) 모두 고정 |
| 심판 경로 | 10/10 | TESTCOPY 정직 실행 success(정답 10, 거짓 0)(R07). 등록 순서로 제출(PUB_ORDER_MISMATCH), 제출 기록 없음, 봉인 없음, 다른 등록에 묶인 기록, 공개 기록 없음 → 모두 결론 없음(R08–R12). 동결 등록 + 시험 순서 → PUB_ORDER_COMMITMENT_MISMATCH(R13, 음성 대조). 다른 등록의 KF-G 파일, 바꾼 등록에서 정직하게 만든 decode·KF-G → KF_G_FILE_INCONSISTENT(R14, R15). log E 변조 + 약속값 재계산 → KF_G_RECHECK_MISMATCH(R17) |
| prejob_v41.evaluate | 7/7 | 정직 데이터 START(P01). 등록 상수 변경이 판정을 바꿈(P02–P05). 고정되지 않은 내보내기 → P0_EXPORTER_NOT_PINNED(P06). evaluate()는 등록 dict를 그대로 믿습니다(P07, 호출자가 해시를 확인해야 함) |
| 강화 ISA 감사 CLI | 일부만 | 등록 sha 틀림·없음 거부. 벤더 사본 변조 거부. **isa_audit.py를 바꿔(audit_job이 늘 통과) 쓰레기 ISA 파일로 job A를 실행하면 SUBMIT_ALLOWED.** 공개 영수증의 isa_audit sha256은 고정값과 다르게 기록됨 |
| 체인 R hwlib.load_hardened | 검사 없음 | 같은 변조 사본을 거부 없이 적재. 체인 R은 사전 점검(s0_preflight)에서 pins 38개를 모두 대조하지만, 그 결과(ok)는 뒤 단계가 확인하지 않습니다. 뒤 단계는 "사전 점검 이후 파일이 그대로인지"(RUN_FILES)만 확인합니다 |

- 자체 순서 도출(등록 문장의 Fisher-Yates/HMAC 서술로 구현)이 고정 모듈의 derive_order·commitment와 같습니다.
- R16(보고용): 바꾼 등록에서 만든 decode에, 동결(TESTCOPY) 등록 sha를 적은 KF-G 파일을 조작해 붙이면 심판이 success를 냅니다. referee_v41은 decode.inputs.campaign_sha256과 decode 약속값의 입력을 등록과 대조하지 않습니다. rev 1의 같은 지적이 정직한 분석자 경로에서는 KF-G 파일 묶음으로 막혔지만, 악의적 분석자에게는 남아 있습니다. decode와 KF-G 약속값이 공개되므로 사후에 검출할 수 있습니다.

## 5. 자체 누설 검사 (`out/h2_04_leak.json`, `out/h2_05_leak_controls.json`, `out/h2_06_hash_recovery.json`)

범위: 저장소 `양자연구` 전체(.git, .venv, __pycache__ 제외), 마지막 실행에서 파일 6,796개.

| 분류 | 파일 | 등록 ID가 있는 파일 | LEAK / REVIEW / 회로 해시 연결 |
|:--|--:|--:|:--|
| 분석자(허용 목록 원본 + 등록·sha·허용 목록 + w9 사본) | 11 | 2 | 0 / 0 / 0 |
| 생산자 공개(보고서, results, 로그, out, 스크립트, paper, 앞 회차 검증) | 6,144 | 9 | 0 / 0 / 0 |
| 운영자 쪽(qasm, ops, ID 이름 npz, aer, manifest) | 96 | 29 | 허용 항목만: manifest의 ID별 회로 해시, ID 이름 npz 2개 |
| 봉인(경로에 sealed) | 13 | 내용 읽지 않음 | — |
| 진행 중 다른 검증자(v_eval4_parts/H1, H4, H8 …) | 509 | 9 | **회로 해시 연결 1개 파일**(H8 `out/t0_snapshot_before.json`) |
| 이 디렉터리 | 27 | 0 | 0 |

검사 종류: 명시적 쌍(f ∈ {d, −d, d⁻¹, −d⁻¹}), 경로·파일 이름에 ID가 든 열쇠, 병렬 목록, 역방향(키 → ID), ID별 256칸 법칙의 최대우도 키, ID별 CZ, ID별 회로·ops 파일 해시(텍스트 어디에서든), 점 [d]G, 줄 단위 쌍(포아송-이항 p ≤ 1e-3), 키 구문 한 줄, 마크다운 표 열, **삽입 순서**(JSON 목록, dict 열쇠 순서, 텍스트 첫 등장 순서: 정준/정렬/역할 블록이면 깨끗함, 키 정렬·CZ 정렬이면 LEAK, |τ| ≥ 0.8이면 REVIEW), ID 없는 수열(길이 10/12/13)이 정준 ID 순서의 키·CZ와 같은지, 파일 간 순열 일치(한 파일의 ID 순서 목록을 키 순서로 바꾸면 다른 파일의 목록과 같은지), npz 멤버 이름.

- 삽입 순서: ID가 4개 이상인 순서 사건은 생산자 공개 9건, 분석자 3건, 운영자 2건이 모두 정준 순서(정렬, 등록 순서, 역할 블록 정렬)입니다. 키 정렬·CZ 정렬 0건. 정준이 아닌 순서 10건은 모두 진행 중 검증자 파일(H1 KF 먼저 + 정렬, H8 경로 순서)이고, 키·CZ와 상관이 없었습니다(|τ| < 0.8).
- 수열: 40,995개(생산자·분석자·이 디렉터리·진행 중 파일)에서 ID 순서 키·CZ 일치 0건, 파일 간 순열 일치 0건.
- 등록 파일 자체: ID는 jobs 안에만 있고 역할 안에서 정렬, PUB 필드는 id·role·shots뿐, ID별 회로 해시 없음(등록 pins_note와 같음).
- L-direct 예비 ID(v4.1 등록 밖)도 같은 검사로 생산자 공개·분석자 파일에서 0건입니다.
- 대조: 가짜 ID(WQ…)와 가짜 키로 만든 양성 20/20을 기대한 검사로 검출했고, 음성 8/8은 깨끗했습니다(등록과 같은 jobs 목록, 키 순서 표, 정렬 ID, 무작위 순서, [1..10] 등).
- 해시 복원 시험: 납품 회로 파일 텍스트는 (ID, Q)의 결정적 함수이므로, ID별 회로 파일 sha256 목록과 공개 컴파일러만으로 키 12개 중 **12개**를 복원했습니다(개수만 기록). 그래서 ID별 회로 해시는 누설로 다뤘습니다.

## 6. 문제와 주의 사항

1. **강화 ISA 감사의 적재 시 해시 검사 없음.** 등록은 isa_audit.py, referee_isa_audit.py, common.py, audit_config.json을 판정 경로 pins로 고정하고 감사를 필수로 정했습니다. 그러나 CLI(referee_isa_audit.py, `import isa_audit`/`import common`)와 체인 R(hwlib.load_hardened)은 이 파일을 등록 고정값과 대조하지 않습니다. 변조한 isa_audit.py로 쓰레기 ISA 파일에 SUBMIT_ALLOWED가 나왔습니다. 완화: 체인 R 사전 점검이 pins 38개를 대조하고, 영수증에 감사 코드 sha256이 남고, RUN_FILES가 데이터 전에 공개됩니다. 그러나 사전 점검 실패(ok = false)를 뒤 단계가 막지 않습니다. 등록 감사(벤더 사본)는 고정값을 확인하므로 rev 1 수준의 감사는 남습니다. 권고: 두 적재기에 등록 pins 대조를 넣고, verify_inventory가 사전 점검 ok를 요구하게 하십시오. 하드웨어 실행 전 맞춤(alignment_required)에 넣을 일입니다.
2. **심판이 decode 입력 해시를 대조하지 않음**(R16). 권고: referee_v41.kfg_check 또는 Ctx에서 decode.inputs.campaign_sha256 = 등록 sha, 분석자·prereg·rule 모듈 sha = pins를 확인하십시오.
3. **진행 중 검증자 H8의 공개 파일** `verification/v_eval4_parts/H8/out/t0_snapshot_before.json`에 ID 이름 파일(qasm/ops, H-direct 13개와 L-direct 12개)의 파일별 sha256이 있습니다. 공개 컴파일러로 키 12/12를 복원할 수 있으므로 공개용 파일로는 누설입니다. 생산자 등록 파일은 아니지만, 봉인 디렉터리로 옮기거나 집계 해시로 바꿔야 합니다(동결 파트 flib.tree_digest처럼). 저장소 자동 푸시 대상이라는 점도 같습니다.
4. **봉인 대응표가 저장소 안에 있음.** `w8_hdirect/referee_sealed/`(sealed_manifest.json, ldirect_sealed_manifest.json, ID별 법칙·aer 파일)는 저장소 안에 있고 .gitignore 규칙이 없습니다(루트 .gitignore와 .git/info/exclude 확인, git 명령은 쓰지 않음). 등록의 operator_procedure는 "ID → 키 대응은 저장소 **밖** referee_sealed/에만"이라고 적었습니다. 지금의 등록 ID는 이 규칙을 지키지 않으며, 동결 문서와 안내서(U-6)도 재블라인드가 필요하다고 적었습니다. reblind.py는 아직 v4.1을 지원하지 않습니다. 원격 저장소의 공개 여부는 확인하지 않았습니다(네트워크 사용 안 함). 시뮬레이션 판정에는 영향이 없지만, 하드웨어 실행에서 블라인드를 주장하려면 재블라인드와 새 순서 시드·약속값이 데이터 전에 필요합니다. 운영자 쪽 qasm·ops·npz도 같은 저장소에 있습니다.
5. **H-D6 항목 (5)가 등록에 없음.** 등록(`theory.item_5.status = NOT DONE`)과 개정 기록이 그렇게 적었고, THEOREM_v4_1.md는 없습니다. 판정 경로 파일이 아니므로 H2 해시·상수 판정과는 무관합니다. 다만 H-D6를 다 구현하려면 데이터 전에 등록 개정이 필요합니다. 참고로 자체 시뮬레이션은 정정 서술(δ(u = 0) × F16(1/32 − v/16))을 TVD 5.1e-16으로 확인했습니다.
6. prejob_v41.evaluate()는 등록 dict를 받으므로 그 안에서 해시를 검사하지 않습니다(설계상 호출자 책임). 체인 R의 s3c_calib는 아직 이 고정 모듈이 아니라 자체 evaluate를 씁니다(등록 alignment_required에 적힘).
7. 판정은 가정 잡음 모형과 시뮬레이션 안의 결론입니다. 진행 중 검증자 파일은 이 작업 동안 바뀌고 있었습니다(마지막 실행 기준).

## 7. 파일

| 파일 | 내용 |
|:--|:--|
| `h2lib.py`, `h2truth.py`, `h2leak.py` | 공용 함수, 자체 QASM 시뮬레이터·이상 법칙·곡선, 자체 누설 검출기 |
| `h2_01_pins.py` → `out/h2_01_pins.json` | 등록 해시 88개 필드 전수 확인, 교차 확인, 봉인 시드 약속값 |
| `h2_02_consts.py` → `out/h2_02_consts.json` | 상수 일관성, 내장 상수, 정적 읽기 지도 |
| `h2_03_tamper.py` → `out/h2_03_tamper.json` | 변조 시험(분석자, 심판, 사전 job, 강화 감사) |
| `h2_04_leak.py` → `out/h2_04_leak.json` | 저장소 전체 누설 검사(ID–키 정보 없음, 개수와 파일 이름만) |
| `h2_05_leak_controls.py` → `out/h2_05_leak_controls.json` | 검출기 양성·음성 대조 |
| `h2_06_hash_recovery.py` → `out/h2_06_hash_recovery.json` | ID별 회로 해시로 키 복원 가능성(개수만) |
| `h2_09_results.py` → `results.json` | 요약, 자기 디렉터리 재검사, 끝 sha256 |
| `sha256_start.txt`, `sha256_end.txt`, `logs/`, `COMMANDS.md` | 등록 sha256(시작·끝), 실행 기록, 재현 명령 |

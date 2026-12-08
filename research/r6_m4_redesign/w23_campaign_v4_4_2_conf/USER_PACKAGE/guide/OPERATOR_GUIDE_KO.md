# 운영자 안내서 — 캠페인 v4.4 하드웨어 실행 (IBM Open Plan, 사용자 본인 계정)

- 작성일: 2026-12-08 · 위치: `research/r6_m4_redesign/w21_campaign_v4_4_2/USER_PACKAGE/guide/` · 결정: M4H v4.4 개정(Wave 1-A 초안, 아직 동결 전; v4.3.2 패키지에서 파생; `research/r6_m4_redesign/MILESTONE_H.md` 결정 H-D8, H-D8a, H-D8b).
- **작성·인수인계 및 검토 공시 (L3-M3):** 캠페인 v4.1/v4.2와 v4.3 초기 수정은 **Claude Opus 5.5**가 작성했다. 2026-12-08 03:03 KST에 Claude 주간 사용량 한도에 도달한 뒤 **Antigravity (Gemini 4)**로 인수인계되어 v4.3·v4.3.1·v4.3.2 패치를 완료했다. **v4.3 / v4.3.1 / v4.3.2에 대한 Fable 5.2 Max 재검토는 없으며, 사람 검토도 없다(no human review).** **v4.4 개정(결함 A1·C6·C7·C8·B5)은 Wave 1-A(Claude Sonnet 5.5) 작성, Wave 2 교차 검증, Wave 3 수정(Gemini)을 거쳤으며 사람 검토는 없다.** 결정 H-D1–H-D8b는 자동승인 잠정 결정이며 사용자 사후 확인이 필요하다.
- **이 디렉터리(`w21_campaign_v4_4_2/USER_PACKAGE/`)가 사용자가 쓰는 유일한 패키지다(결정 H-D8 (4), H-D8a, H-D8b).** 동결될 v4.4 등록이 이 디렉터리의 **모든 파일(45개)**을 sha256으로 고정한다. 첫 단계(§0.6)의 `check_user_package.py`가 이것을 확인하고, 모든 체인 R 스크립트는 검증 실행기 `guide/ref/verified_run.py`를 거쳐 고정 바이트에서만 실행된다(H-D8 (2)).
- **쓰지 않는 것(낡은 사본, 부록 D):** `w16_campaign_v4_3_1/USER_PACKAGE/`(이전 v4.3.1 사본; `V7-L2-M1` fail-open 버그가 있었으며 v4.4 등록이 고정하지 않으므로 거부), `w15_campaign_v4_3/USER_PACKAGE/`(이전 v4.3 사본), `w14_campaign_v4_2/package/`(고정되지 않은 통합 전 사본: v1 재블라인드 도구가 공개 파일로 σ를 드러냄), `w14_campaign_v4_2/integrate/chain/`(v4.2 고정 사본), 그 밖의 옛 안내서. 그 디렉터리의 명령은 하나도 실행하지 않는다.
- 출처: 동결 v4.3.2 패키지 `w17_campaign_v4_3_2/USER_PACKAGE/`(37파일)를 복사해 v4.4 결함 8건 중 A1·C6·C7·C8·B5를 반영했다(분석자 5파일은 `w21_campaign_v4_4_2/analyst/`, 사전 job 회로 7개는 `protocol44/circuits/`). 바뀐 것은 §0.0, 이전 개정의 내용은 §0.1(이력).
- 대상 독자: 자기 IBM Open Plan 계정으로 직접 제출할 사용자. 운영자·분석자·심판 역할을 **한 기계에서 디렉터리로 나누어** 함께 맡는 경우를 기본으로 적었다(§0.2). 별도 분석자는 선택이다.
- 범위: 준비, 제출 명령, 결과 처리, 종료. 이 안내서와 스크립트를 만든 에이전트는 IBM에 아무것도 제출하지 않았고, 자격 증명을 쓰지 않았고, IBM 계정에 접속하지 않았다. **사용자만 하는 일은 §0.7에 모았다.**
- **숫자.** 캡, 허용 오차, α_KF, 시간 창, 샘플러 옵션, 배치 필터, 시뮬레이션 영역(T1 ≥ 176.6 µs, T2 ≥ 90.6 µs), 프로브 F8 정확 계수 문턱은 모두 **등록에서** 온다. 스크립트에는 숫자를 고정하지 않았다. 이 안내서 표의 숫자는 **v4.4 기준 값**이며, `check_user_package.py --show`(§0.6)의 출력이 정본이다. 둘이 다르면 출력과 스크립트를 따른다.
- 판정 근거와 한계: M4H 기준 H1–H8은 가정 잡음 모형 안에서 조건부로 판정된다. 하드웨어 성공을 보장하지 않는다(모형 밖 위험 요약은 §0.0). 이 연구는 하드웨어 벤치마크($r=11$)이고 암호해독이 아니다.
- 한 장 요약: `CHECKLIST_KO.md`.

## 표기

| 표시 | 뜻 |
|:--|:--|
| **[등록 규칙]** | 등록 파일에 고정된 규칙. 데이터를 본 뒤 바꿀 수 없다. 스크립트가 강제한다. |
| **[스텁 확인]** | 예행연습(`ref/rehearsal_v44.py`)에서 가짜 `qiskit_ibm_runtime`(흉내 모듈, qiskit-aer로 실행)으로 흐름과 실패 분기를 확인했다. 실제 IBM 동작은 보장하지 않는다. |
| **[API 사실]** | PART api가 공식 문서·릴리스 노트·소스에서 확인한 사실(`w14_campaign_v4_2/api/API_FACTS.md`, 조회일 2026-12-07). |
| **[미확인-IBM]** | 계정이나 실제 job 없이는 확인할 수 없는 것. 프로브와 스모크 시험이 잰다. |
| **[사용자만]** | 사용자 본인만 하는 일(§0.7). 에이전트는 하지 않았다. |

## 바뀌지 않는 원칙 (먼저 읽기)

1. **API 키를 저장소 안의 어떤 파일에도 쓰지 않는다.** 계정은 `getpass`로 입력해 `~/.qiskit/qiskit-ibm.json`에만 저장한다(§1.3).
2. **작업 공간 `$WS`, 시도 공개본 내려받기 디렉터리 `$RB`, 재블라인드 인스턴스 `$INST`, 인스턴스 내려받기 디렉터리 `$RB0`, 예행연습 디렉터리 `$RH`는 모두 저장소와 모든 git 작업 트리 밖에 둔다.** `tools/autosync.sh`가 저장소 변경을 즉시 푸시한다. 스크립트가 거부한다 [스텁 확인].
3. **모든 파이썬 명령은 `r6py`로 실행한다**(§0.5). `r6py`는 `"$PY" -I -B -X pycache_prefix=<빈 디렉터리>`다. 또한 모든 체인 R 진입점(18개 CLI)은 검증 실행기 `guide/ref/verified_run.py`를 거쳐 매 실행마다 새 빈 0700 `pycache_prefix`에서 등록 핀과 대조한 바이트만 컴파일·실행하며, 패키지·작업 공간·인스턴스의 바이트코드(`.pyc`/`__pycache__`)·심볼릭 링크·비고정 파일을 거부한다(H-D8 (2)). `$PY -I ...`를 직접 쓰지 않는다.
4. **작업 공간 하나 = 시도 하나; 소각된 인스턴스는 다시 쓰지 않는다.** 설정은 첫 사전 점검이 고정한다. 인스턴스 재사용·소각 규칙은 §2를 따른다(SIGMA 개봉, Job B 제출 의도, 비공개 자료 공개 `--record-burn` 시 즉시 소각되며 같은 시도 안에서도 `--record-burn`이나 SIGMA 개봉이 기록되면 Job B 제출이 거부된다, L1-N3; 새 시도는 새 `R6_TAG`로 새 `$INST`와 새 `$WS`를 만드는 것이 가장 안전하다, §2·§9).
5. **등록된 job 하나 = IBM job 하나.** 제출 전에 의도 기록을 남긴다. 오류가 나면 다시 제출하지 말고 `reconcile`을 쓴다(§5.3) [등록 규칙].
6. **데이터 전에 공개하고, `$WS`·`$INST` 밖의 `$RB`(인스턴스는 `$RB0`)로 공개본을 다시 내려받아 sha256을 확인한 독립 사본만 쓴다**(§0.4). 로컬 `publish/` 사본이나 로컬과 하드링크된 파일은 모든 `--public-file`(`commitments_*`, `shots_*`, `submission_*`)과 `readback`에서 거부된다(`L2-M2`, `V7-L2-N1`).
7. **봉인은 둘이다.** PSI 봉인(`$INST/referee_psi/`: KAT 키, KF, Job B 순서 시드)은 감사·관문·Job B 유효성·순서 도구가 데이터 전에 읽는다. SIGMA 봉인(`$INST/referee_sigma/`: 표적 ID → 키)은 **표적 데이터(Job B)가 내보내지고 분석되었으며 C1/F13(`refetch["match"] is True` 및 공개 `submission_B.json` sha256·`ibm_job_id` 결합 포함, `V7-L2-M1`)을 통과하고 PSI 단계에서 `VALID` 판정을 받은 경우에 한해**, 분석자 약속값(decode와 KF-G)이 공개되고 `final`이 공개 `decode_B`에서 `dupblock_B.json`을 계산·기록한 뒤 최종 판정 명령 안에서만 열린다. 멈춘 시도의 종료 기록, Job B가 C1/F13 실패(또는 `refetch` 실패·교체)나 PSI 단계에서 `INVALID`인 최종 판정(`L1-N4`, `V7-L2-M1`), 그리고 `s6_package.py`는 SIGMA를 절대 열지 않는다(S3).
8. **심판은 판정 전에 IBM job을 다시 가져온다(내보내기 충실도, §6.3).** 순서는 `refetch` → `gate`(Job A), `verify` → `refetch --job B` → `final` → `open`(Job B)이다. `refetch` 기록이나 내려받은 공개 `submission_B.json`(`--public-file $RB/submission_B.json`, `L2-M2`/`V7-L2-M1`)이 없거나 로컬·`operator/job_B.json`과 다르면(`PUBLIC_SUBMISSION_B_MISMATCH` / `PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH`) 아무것도 쓰지 않고 거부하며, `refetch` 실패(`match != True`) 또는 `refetch` 뒤 `submission_B.json` 교체 시 `final`은 `no-conclusion`으로 차단하고 SIGMA를 열지 않는다.
9. **ID와 키를 잇는 정보는 봉인 디렉터리에만 있다.** 회로 파일, ID별 회로 해시, 운영자 매니페스트의 sha256은 최종 판정 전에 공개하지 않는다. 공개 파일에 있는 σ 관련 값은 비밀 솔트(32바이트)가 든 약속값뿐이다. 이 규칙은 **멈춘 시도와 데이터 없는 종료 기록을 포함한 모든 시도의 반환 묶음**에 적용된다(S1, S2, S5): `preflight.json`·실행 파일 목록(`r6-hw-run-files/3`)·이벤트·감사 영수증·공개 `SHA256SUMS`에도 솔트 없는 σ 의존 값이 없다.
10. 결과는 등록된 분류(성공 / 거짓 인증 / 부분 / 부분(DUPLICATE_KEY) / 결론 없음) 중 하나와 중복 키 표지, 무작위화 p-값(또는 "계산 안 됨")으로만 보고한다(§7.4).

## 실행 순서 (이 순서대로 한다; 절 번호는 내용의 위치)

| 순서 | 무엇 | 절 | QPU |
|--:|:--|:--|:--|
| 1 | 환경 변수와 `r6py` 설정 | §0.5 | 없음 |
| 2 | 등록 sha256 확인, 패키지 확인(`check_user_package.py`), 등록 숫자 보기(`--show`) | §0.6 | 없음 |
| 3 | 사용자 결정 U-1–U-5 | §0.3 | 없음 |
| 4 | 운영 venv 설치 **[사용자만]** | §1.1 | 없음 |
| 5 | 필수 예행연습 → `"ok": true` | §1.2 (a) | 없음 |
| 6 | 재블라인드 **[사용자만]** → 인스턴스 공개 4파일 공개·다시 내려받기 → 봉인 백업 | §2, §0.4 | 없음 |
| 7 | 사전 점검 → `RUN_FILES.sha256` 공개·다시 내려받기 | §1.4, §0.4 | 없음 |
| 8 | API 스모크(계정 없이) → 계정 저장 **[사용자만]** → API 스모크(계정) | §1.2 (b), §1.3, §1.2 (c) | 없음 |
| 9 | 백엔드, 배치, ISA 준비, 감사, 순서 시드 확인 | §3 | 없음 |
| 10 | 프로브 선언·공개 → P1(→ P1b → P2) **[사용자만: 제출]** | §4 | 수 초 |
| 11 | 사전 job PRE → START | §5 | 수 초 |
| 12 | Job A → 분석 A → 공개 → 심판 다시 가져오기 → 관문 | §6 | cap 107 s |
| 13 | Job B → 분석 B → 공개 → 순서 확인 → 심판 다시 가져오기 → 최종 판정 | §7 | cap ≤ 260 s |
| 14 | 반환 묶음, 공개, 계정 정리, 임시 디렉터리 정리 | §10 | 없음 |

중간에 시도가 멈추면 §9의 종료 기록(`final` 약속값 없이 → `s6_package.py`)으로 끝낸다.

---

## 0. 전제

### 0.0 모형 밖 물리 위험 요약 (`research/r9_robustness/REPORT_R9.md`, L3-M1)

> **하드웨어 실행 전 반드시 읽을 것 (시뮬레이션 전용, 모델 기반 독립 검증 결과):**
> M4H 기준 H1–H8은 가정 잡음 모형(SPEC §6·§8, R5 비용 모형) 안에서의 조건부 판정이다. 모형 밖 물리 잡음 4대 가족(결맞음 오차·누화·드리프트·소자 비균질성)을 독립 검증한 종합 보고서 `research/r9_robustness/REPORT_R9.md`의 핵심 경고는 다음과 같다.
>
> 1. **현실 IBM Heron r2 1차 시도 성공 확률 추정(모델 기반 구간, 실측 아님):**
>    - **양호·선별일** (당일 배치 선택 + Plausible 이하 누화 $f_{\mathrm{eq}} \le 1.16$ + 양호 보정 $|\phi| \le 0.04$ rad, $|\varepsilon| \le 0.03$ rad + 완만한 A→B 드리프트): **~65–85%**
>    - **전형·미선별일** (무작위 배치 + Plausible~중간 누화 + 잔여 결맞음 + 전형적 A→B 드리프트): **~35–65%**
>    - **열악일** (Pessimistic 누화 $f_{\mathrm{eq}} \ge 1.42$ 또는 미보정 CZ 위상 $|\phi| \ge 0.08$ rad 또는 불량 커플러 노출): **< 5–30%**
>    → 기본 비결맞음 여유는 누화·결맞음 잔차와 곱셈적으로 잠식되므로, 첫 시도 실패 시 다른 날·다른 배치로 재시도할 가능성을 현실적으로 전제해야 한다.
> 2. **모형 밖 국소 판독 판별기 고장 혼합($e_{01} \ge 0.45$):** 그 가정(부류 (ii)) 밖이므로 키당 상한 9.0×10⁻⁷은 이를 덮지 않는다. v4.3.2는 규칙 (a) 뒤에도 0.20–0.80%를 남겼다. v4.4는 순서 가드(데드존 제거), `R3-SW`(표 안 블록 균질성), `R3-MG`(제어 큐빗 극단 주변분포 붕괴)를 더했고, 시뮬레이션에서 $e_{01} \in \{0.45, \ldots, 0.9\}$의 스트레스 표 360,000개 이상에서 가드 뒤 잘못된 인증이 0건이었다(`integrate/out/guards_calibration_v44.json`). 이것은 **증거이지 상한이 아니다**(가드 문턱은 SPEC 모서리 기반 정상 범위이며 실제 Heron r2 값이 다를 수 있다).
> 3. **사전 보정 잡(PRE):** v4.4의 PRE는 `KF0`, `CALZ`, `CALT`, `CALZXT`에 R4(KF0 P(셀 0))와 경량 탐침 R5(`$23`·커플러, `AUC=1.0`), R6(CP·OR, `AUC=1.0`), R7(30 kHz 이웃 ZZ 및 `p_md=0.05`, `JointBranchDM(..., spec_plus=True)` 2,048샷 `AUC=1.0`, `TPR=1.0`)을 더했다. 남은 사각지대: 레지스터 의존 기제, 큐트릿 누설(별도 트랙).

### 0.0 v4.4 Wave 1-A에서 바뀐 것 (v4.3.2 패키지에서 파생; 동결 완료 (v4.4.2))

| # | 변경 | 결함 |
|--:|:--|:--|
| 1 | `hwlib.score_layout`가 모든 매핑 큐빗의 `t1_us`, `t2_us`, `sx_error`, 제어·비제어 `measure_error`와 모든 간선 오류를 **실패-닫힘**으로 검사한다(`None`, `bool`, `NaN`, `inf`, `<= 0`, `>= 1`(오류율)은 `ok=False`, `inside_simulated_region=False`). 무효 배치는 순위에 오르지 않는다. | A1 |
| 2 | **qiskit-ibm-runtime `>= 0.52.0`**: 등록된 job마다 모든 PUB가 같은 shots(옵션 (a) 샷 통일). `budget_v44.py`가 `c* = 1.2614 ms/샷`, cap 합 458 s를 계산한다. 스텁은 섞인 shots를 항상 거부한다. P1 문턱은 1,024샷으로 정확 법칙 재보정했다(`integrate/tools/f8_calibrate_v44.py`). | A1 |
| 3 | `s4b_prepare.py`가 항등 게이트 `id`를 허용하고 회로별 `id_gate_count`를 기록한다. `s4p_order.py verify/open`은 `operator/job_B.json`이 없으면 `PUBLIC_SUBMISSION_B_RECORD_MISSING`으로 **거부**한다(v4.3.2는 건너뛰었다). 안내서에서 개인 절대경로와 잘못된 기록 파일 이름 표기를 없앴다. | A1 |
| 4 | 분석자: `rule_s_v4.py`(θ 격자 K = 16, [0.005, 0.95]; α₂ = 9.0e-7; **E_I는 4-겹 연속 교차적합 평균**), `kfg_v44.py`(**분할 없는, 행 순서에 불변인** 디리클레-다항 KF-G), `rule_v44_guards.py`(순서 가드 **데드존 제거**, `R3-SW` 블록 균질성, `R3-MG` 제어 큐빗 극단 주변분포 붕괴 가드), 진입점 `analyst_v44.py`. 허용 목록 고정 구성원이 바뀌었다(§분석자). | C6, C7, C8 |
| 5 | `prejob_v44.py`/`s3c_calib.py`: `R4`(`KF0` P(셀 0) 게이트 `P6_KF0_LOW_P0`, 문턱 0.31)와 SPEC+ 보정 `R5`–`R7`(`PRE_Q23`, `PRE_CPOR`, `PRE_ZZ`; 술어 개수 규칙); 문턱·QASM은 등록 `calibration_prejob`에서 읽고 독립 평가기가 동일하게 판정한다. spec_plus 회로에서 `PRE_Q23`·`PRE_CPOR`는 제어 큐빗만 측정하도록 바꿨고(재보정), `id`는 `delay[32ns]`로, 게이트 뒤에는 `barrier`를 넣어 컴파일러 소거를 막는다. | B5 |

> 아래 0.1 이후의 표·서술에는 v4.3.2 시점의 값이 남아 있을 수 있다. **정본은 등록과 `check_user_package.py --show` 출력**이다.

### 0.1 v4.3 / v4.3.1 안내서에서 바뀐 것 (v4.3.2, 결정 H-D8a + H-D8b, V-eval6 / V-eval7 `AUDIT` + `REHEARSE`)

| # | 바뀐 것 | 근거 |
|--:|:--|:--|
| 1 | **(이력, v4.3.2) 단일 고정 패키지 37파일 (v4.4는 45파일):** v4.3.1 패키지(37파일)를 기반으로 V-eval7 감사·리허설 지적 전수를 반영(`w16`·`w15` 패키지는 구버전으로 거부) | H-D8a, H-D8b |
| 2 | **`V7-L2-M1` fail-open 차단 및 `submission_B.json` 완전 결합:** `referee_v44.export_check()`가 `refetch["match"] is True`, `public_submission_sha256` 일치, `sub["ibm_job_id"] == refetch["ibm_job_id"]`를 강제하고 `s4g_referee.py final`이 이를 전달해 `refetch` 실패·교체 시 `no-conclusion`과 SIGMA 비개봉을 보장. `s4p_order.py` (`verify`, `open`)도 `submission_B.json`의 `ibm_job_id`를 `operator/job_B.json`과 대조(`PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH`). 예행연습 분기 **`B44_refetch_mismatch_and_submission_swap_refused`** 추가(총 **41분기**: B01–B44, `package_all` 39개) | H-D8b, V-eval7 AUDIT `V7-L2-M1`, `V7-L2-N2` |
| 3 | **전 `--public-file` 경로·하드링크 차단 (`V7-L2-N1`) 및 `s5_publish.py list` 정비:** `s4g_referee.py`의 모든 `--public-file`(`commitments_*`, `shots_*`, `submission_*`), `s4p_order.py`, `s5_publish.py` (`readback`, `readback-instance`)가 `$WS`·`$INST` 내부 경로와 로컬 파일 하드링크(`os.path.samefile`)를 모두 거부; `s5_publish.py list`에 `shots_A`/`shots_B`의 `refetch` 용도 표시 추가 | H-D8b, V-eval7 AUDIT `V7-L2-N1`, REHEARSE N1 |
| 4 | **`budget_v44.py` 사후 방어심층 (`H4-F1`) 및 `prejob_v44.py` 수정 (v4.3.1 승계):** 비유한·음수·bool·`NaN`·상한 초과 `submitted_cap` 거부 및 문턱 절단(`budget_v44.py`); `CALZXT_minus_CALZ_err` 복원 및 `remaining_after_s`·`usage_s` `isfinite` 가드(`prejob_v44.py`) | H-D8a, V-eval6 H4-F1, R9 |
| 5 | **소각 가드·SIGMA 비개봉 정밀화 (`L1-N3`, `L1-N4`, `V7-L2-M1`):** `hwlib.submit_job`이 같은 시도 안의 `--record-burn`·`sigma_seal_opened`에서도 Job B 제출 거부(`L1-N3`); `referee_v44.unseal`과 `s4g_referee.py final`이 Job B C1/F13 실패(위조 `ibm_job_id`·`refetch` 후 교체 포함) 또는 PSI 단계 `INVALID` 시 `open_sigma()`를 호출하지 않고 SIGMA 봉인을 닫힌 채로 유지(`L1-N4`, `V7-L2-M1`; 죽은 코드 제거 `V7-L2-N2`) | H-D8a, H-D8b |
| 6 | **문서·정직성·`dupblock_B` 시점 정합화 (`L3-M1`, `L3-M3`, `V7-L1-N2`, `V7-L2-N3`):** §0.0 R9 모형 밖 위험 요약 박스, Claude Opus 5.5 → Antigravity(Gemini 4) 인수인계·Fable 미재검토·사람 검토 없음 공시, `dupblock_B.json` 시점 문구 통일(`final`이 SIGMA 개봉 전 공개 `decode_B`에서 계산·기록 후 `outcome.json`과 함께 공개), 패키지 내 구 버전/초안 독스트링 일소 | H-D8a, H-D8b, V-eval7 AUDIT |

### 0.2 역할 (한 기계, 디렉터리로 구분)

| 역할 | 디렉터리 | 하는 일 | 열면 안 되는 것 |
|:--|:--|:--|:--|
| 운영자 | `$WS/operator/`, `$WS/handoff/`, `$INST/operator/` | 사전 점검, 백엔드, 배치, ISA 준비, 제출, 결과 가져오기, 내보내기 | `$INST/referee_psi/`(심판이 순서를 내주기 전), `$INST/referee_sigma/` |
| 분석자 | `$WS/analyst_<job>/` | 허용 목록 파일과 샷 파일만으로 분석, 약속값 기록 | 회로, 봉인 파일, IBM 계정, 다른 `$WS` 파일 |
| 심판 | `$WS/referee_sealed/`, `$WS/referee_check/`, `$INST/referee_psi/`, `$INST/referee_sigma/` | 제출 전 감사(PSI만), 시드 보관·공개, 다시 가져오기(§6.3), 관문(PSI만), 최종 판정(여기서만 SIGMA) | 최종 판정 전의 SIGMA 봉인 |

- 운영자는 회로를 가지므로 σ를 계산할 수 있다(r = 11; 정리 문서 §B4 요구 10). 그래서 운영자의 재량(재시도, 취소, 데이터 고르기)은 등록 규칙으로만 한다. 감사도 회로를 읽지만 표적 키는 기록하지 않는다(§3).
- 한 사람이 세 역할을 모두 하면 캠페인 이름은 "사전 등록, **비블라인드**"다. 이 경우에도 디렉터리 구분과 순서는 지킨다(스크립트가 순서를 강제한다).
- **별도 분석자(선택, U-4):** `s4f_analyst.py pack`이 만든 tar 파일만 건넨다. 분석자는 압축을 푼 디렉터리에서 출력된 명령 한 줄을 실행하고 `out/decode_<job>.json`, `out/kfg_<job>.json`을 돌려준다. 운영자는 `s4f_analyst.py record`로 받는다(§6.2). 분석자가 약속값을 직접 공개하면 더 좋다.

### 0.3 남은 사용자 결정 (이것만 정한다) [사용자만]

| 번호 | 결정 | 기본값 (따로 정하지 않으면) |
|:--|:--|:--|
| U-1 | 백엔드 | `ibm_kingston`(가정 모형의 근거). 쓸 수 없으면 같은 Heron r2인 `ibm_fez`, `ibm_marrakesh`. `ibm_torino`는 퇴역 [API 사실 F15]. Job A 전에 기록·공개 |
| U-2 | 선택 프로브 P1b, P2를 선언할지 | 남은 허용량이 499 s 이상이면 P1 + P1b + P2, 아니면 P1만(465 s 이상). 표는 §4.1 |
| U-3 | 공개 장소 | 선택지 1(공개 gist) 또는 선택지 2(사용자가 고른 공개 저장소). §0.4 |
| U-4 | 별도 분석자 | 없음(비블라인드 표기). §0.2 |
| U-5 | 자동승인 결정 H-D1–H-D8b의 확인 | `research/r6_m4_redesign/MILESTONE_H.md`의 표. 하나라도 바꾸면 등록 개정과 재검증 |

운영 중 판단은 남기지 않았다. 배치 필터와 시뮬레이션 영역, 시간 창, 재시도, 사용량 미보고, 중복 제출, 대기 중 job, 데이터 없는 종료는 모두 등록 규칙과 스크립트가 정한다(§9).

### 0.4 공개 (데이터 전, 그리고 단계마다) [사용자만]

공개는 사용자가 고른 장소(U-3)에 한다. 연구 저장소(이 저장소)는 비공개일 수 있고 자동 푸시되므로 공개 장소가 아니다. `$WS` 전체를 커밋하지 않는다. 공개하는 것은 아래 표의 파일 사본뿐이다.

**(1) 사전 점검 전 — 인스턴스 공개 4파일** (`$WS`가 아직 없다. 내려받기 디렉터리는 `$RB0`):

선택지 1(gist): 인스턴스용 gist를 하나 만든다.
```bash
gh gist create --public -d "r6-v442-instance-$R6_TAG" $INST/public/campaign_reblinded.json   # gist id를 적어 둔다
gh gist edit <gist-id> --add $INST/public/analyst_view.json
gh gist edit <gist-id> --add $INST/public/analyst_allowlist.json
gh gist edit <gist-id> --add $INST/public/COMMITMENTS.txt
mkdir -p $RB0
for f in campaign_reblinded.json analyst_view.json analyst_allowlist.json COMMITMENTS.txt; do
  curl -fsSL "https://gist.githubusercontent.com/<user>/<gist-id>/raw/$f" -o "$RB0/$f"
done
```
선택지 2(공개 저장소, 연구 저장소 밖 clone): 디렉터리 `r6-v442-instance-$R6_TAG`에 네 파일을 복사·커밋·푸시하고, 커밋 고정 raw URL로 `$RB0/`에 내려받는다(아래 (2)의 명령과 같은 모양).

다시 내려받기 확인(네 파일 모두):
```bash
for f in campaign_reblinded.json analyst_view.json analyst_allowlist.json COMMITMENTS.txt; do
  r6py $G/s5_publish.py readback-instance --instance $INST --downloaded "$RB0/$f"
done
#   -> READ-BACK OK ... ; campaign_reblinded.json 에서는 "s0_preflight.py takes: --campaign-sha256 <hex>"
export INST_SHA=<위 출력의 64자리 값>          # §1.4 사전 점검에 쓴다
```

**(2) 사전 점검 뒤 — 시도의 파일** (시도마다 gist 하나 또는 디렉터리 하나; 이름은 `r6py $G/s5_publish.py --ws $WS list`가 출력하는 `r6-v442-<attempt id>`. 접두어 `"r6-v442-"`는 v4.4 시도 공개 이름 형식이다. 내려받기 디렉터리 **`$RB`는 `$WS`와 `$INST` 밖에 둔다**):

선택지 1 — 공개 gist:
```bash
gh gist create --public -d "<list가 출력한 이름>" $WS/publish/RUN_FILES.sha256      # 첫 파일; gist id를 적어 둔다
gh gist edit <gist-id> --add $WS/publish/<파일>                                     # 다음 파일마다
mkdir -p $RB
curl -fsSL https://gist.githubusercontent.com/<user>/<gist-id>/raw/<파일> -o $RB/<파일>
```
선택지 2 — 사용자가 고른 공개 저장소 (저장소 밖에 clone; 커밋 시각이 기록):
```bash
mkdir -p <clone>/<이름> && cp $WS/publish/<파일> <clone>/<이름>/
git -C <clone> add <이름> && git -C <clone> commit -m "<이름>: <파일>" && git -C <clone> push
mkdir -p $RB
curl -fsSL https://raw.githubusercontent.com/<user>/<repo>/$(git -C <clone> rev-parse HEAD)/<이름>/<파일> -o $RB/<파일>
```
다시 내려받기 확인 (두 선택지 공통):
```bash
r6py $G/s5_publish.py --ws $WS readback --downloaded $RB/<파일>
#   -> READ-BACK OK ... 다음 단계가 받을 값(--public-run-files <hex> 또는 --public-file <경로>) 또는 "record only"
r6py $G/s5_publish.py --ws $WS list       # 공개할 파일, 순서, 지금 상태(READY sha256 / not yet)
```

| 파일 | 언제 | 다시 읽어 쓰는 곳 |
|:--|:--|:--|
| 인스턴스 공개 4파일(`$INST/public/`) | 재블라인드 직후, 사전 점검 전 | `readback-instance` → `s0_preflight.py --campaign-sha256 $INST_SHA` |
| `RUN_FILES.sha256` | 사전 점검 직후, 첫 QPU job 전 | 모든 제출의 `--public-run-files $RF` |
| `probe_declaration.json` | P1 전 | 기록 |
| `probe_P1.json`(`P1b`, `P2`) | 프로브마다(출력 `PUBLISH NOW`의 sha256과 비교) | 기록 |
| `calib_report.json`, `shots_PRE.sha256` | 사전 job 판정 뒤, Job A 전 | 기록 |
| `shots_A.sha256`, `commitments_A.txt` | A 분석 뒤, 다시 가져오기·관문 전 | `refetch --job A`, `gate --public-file` |
| `refetch_A.json` | 다시 가져오기 뒤, 관문 전 | 기록(관문은 로컬 기록을 읽음) |
| `gate_A.json` | 관문 뒤, B 전 | 기록 |
| `shots_B.sha256`, `submission_B.json`, `commitments_B.txt` | B 분석 뒤, 순서 검증·다시 가져오기·최종 판정 전 | `verify --public-file $RB/submission_B.json`, `refetch --job B`, `final --public-file`, `open --public-file` |
| `refetch_B.json` | 다시 가져오기 뒤, 최종 판정 전 | 기록 |
| `dupblock_B.json`, `outcome.json`, `PUB_ORDER_B.opening.json` | 최종 판정 뒤 | 기록 |
| SIGMA·PSI 봉인 열기(`$INST/referee_sigma/`, `referee_psi/`의 사상과 솔트) | **유효한 표적 판정이 있는** 최종 판정과 `outcome.json` 공개 뒤. 멈춘 시도나 Job B가 C1/F13/PSI 무효인 시도에서는 열지도 공개하지도 않는다(§2 재사용 규칙, L1-N4) | 누구나 약속값을 다시 계산 |
| 반환 묶음의 공개 부분(`return/public/`, `return/SHA256SUMS`, `return/leakscan_public.json`, `return/sigma_hygiene.json`) | `s6_package.py` 뒤, 누설·σ 위생 두 검사가 깨끗할 때(모든 시도) | 기록 |

### 0.5 환경 설정 (터미널마다 한 번, 모든 명령 앞)

```bash
export R6PKG=<repo>/research/r6_m4_redesign/w21_campaign_v4_4_2/USER_PACKAGE   # <repo> = 이 저장소의 루트(자신의 경로로 바꾼다)
export R6_TAG=20261215a                  # 시도 하나에 태그 하나(영문·숫자). 새 시도 = 새 태그
export PY=$HOME/r6_hw_venv/bin/python    # 운영 venv(§1.1). 생략하면 이 값
source $R6PKG/tools/r6env.sh
#   -> r6env: PKG=..., REG=..., PY=..., INST=..., WS=..., RB0=..., RB=..., RH=..., BK=...
```
- `r6env.sh`가 정하는 것: `R6`(연구 디렉터리), `PKG`(이 패키지), `G=$PKG/guide/ref`(참조 스크립트), `REG`(동결 v4.4 등록 `w21_campaign_v4_4_2/campaign_v4_4_2.json`), `REG_SHA_FILE`(그 sha256 기록), `INST=$HOME/r6_v442_inst_$R6_TAG`, `RB0=$HOME/r6_v442_inst_${R6_TAG}_readback`, `WS=$HOME/r6_v442_ws_$R6_TAG`, `RB=$HOME/r6_v442_ws_${R6_TAG}_readback`(`$WS`·`$INST` 밖), `RH=$HOME/r6_v442_rehearsal_tmp`, `BK=ibm_kingston`(U-1; 바꾸려면 `source` 전에 `export BK=...`), 그리고 함수 `r6py`.
- `r6py`는 `"$PY" -I -B -X pycache_prefix=$HOME/.r6_empty_pycache`다. 함수이므로 bash와 zsh에서 똑같이 동작한다(zsh는 따옴표 없는 변수를 낱말로 나누지 않으므로 플래그를 변수에 담지 않는다).
- 터미널을 새로 열면 위 네 줄을 **같은 `R6_TAG`로** 다시 실행한다. 그다음 `export REG_SHA=...`, `export INST_SHA=...`, `export RF=...`(각각 §0.6, §0.4, §1.4에서 확인한 값)도 다시 넣는다.
- 설정 파일을 손으로 고치지 않는다(고치면 다음 단계가 거부한다).

### 0.6 등록과 패키지 확인 (첫 단계, QPU 없음)

```bash
cat $REG_SHA_FILE                                  # 동결 기록의 sha256 (64자리)
shasum -a 256 $REG                                 # 같은 값이어야 한다
#   research/r6_m4_redesign/MILESTONE_H.md 의 v4.4 동결 기록(동결 단계가 적은 sha256)과도 같은지 눈으로 확인한다
export REG_SHA=<확인한 64자리 값>
r6py $PKG/tools/check_user_package.py --registration $REG --registration-sha256 $REG_SHA --show
#   -> PACKAGE OK: this is the registered user package; every file equals its pin; no bytecode  (45/45 파일)
#   -> REGISTERED NUMBERS ...  (cap, 허용 오차, 필요 남은 허용량, 프로브 규칙, 배치 필터·시뮬레이션 영역, 사용량 읽기, 시간 창, 버전)
```
- `PACKAGE REFUSED`면 멈춘다. 사유 코드: R1 등록 sha256 불일치, R2 이 디렉터리가 등록된 패키지가 아님(예: 옛 사본에서 실행), R3 고정되지 않았거나 다른 파일, R4 `__pycache__`·.pyc·링크, R5 `r6py`가 아닌 실행 또는 `R6_PYCACHE` 비어 있지 않음. 파일을 고쳐서 통과시키지 않는다(등록 개정이 필요하다).
- 이 확인은 검증 실행기 `$G/verified_run.py` 자체의 sha256도 등록 핀과 대조한다(루트 오브 트러스트 확인).

### 0.7 사용자만 하는 일 [사용자만]

| # | 일 | 절 |
|--:|:--|:--|
| 1 | 결정 U-1–U-5(백엔드, 선택 프로브, **공개 장소**, 별도 분석자, 결정 확인) | §0.3 |
| 2 | **운영 venv 설치**: qiskit 2.6.3, qiskit-aer 0.18.4, qiskit-qasm3-import 0.6.0, numpy 2.4.6, **qiskit-ibm-runtime >= 0.52.0**(PyPI 내려받기) | §1.1 |
| 3 | **재블라인드**(저장소 밖 `$INST`), 봉인 오프라인 백업, SIGMA 봉인은 최종 판정까지 열지 않음 | §2 |
| 4 | **공개와 다시 내려받기**(gist 또는 공개 저장소: `gh`, `git push`, `curl`) | §0.4 |
| 5 | **IBM 자격 증명 저장**(`getpass`, `~/.qiskit/`만) | §1.3 |
| 6 | **QPU 제출**(`submit ... --confirm <J>`가 든 모든 명령), IBM 대시보드 확인(`reconcile --dashboard-shows-none`, `--remaining-s`) | §4–§7, §5.3 |
| 7 | 계정 정리, 이 실행 전용 API 키 삭제·교체 | §10.2 |
| 8 | (권장) 낡은 사본 `w14_campaign_v4_2/package/` 삭제 또는 보관 이동 결정(이 연구의 에이전트는 w8–w14를 고치지 않는다) | 부록 D |

### 0.8 스크립트 메시지의 절 번호 대응

일부 스크립트 메시지는 옛 안내서의 절 번호를 쓴다. 아래 표로 읽는다.

| 메시지 | 이 안내서 |
|:--|:--|
| `guide 0.3`, `guide 0.4`(RUN_FILES 머리말, s5_publish, s4g_referee) | §0.4 공개 |
| `guide 1.1`, `guide section 1.1` | §1.1 운영 venv |
| `guide 1.2 (d)` | §1.2 (d) 스텁으로 손으로 따라 하기 |
| `guide 1.4` | §1.4 사전 점검(새 작업 공간) |
| `guide section 2` | §2 재블라인드·소각 규칙 |
| `guide section 3` (`s4a_layout`) | §3 QPU 없는 준비(배치 필터) |
| `guide section 4` (`api_smoke`) | §4 프로브 |
| `OPERATOR_GUIDE_KO.md section 9`(s4b_prepare, s4d_submit, s4g_referee) | §9 실패와 재시도 |
| `guide 6.3`(s4g_referee) | §6.3 다시 가져오기 |
| `guide 6.3`(s6_package의 자격 증명 거부) | §10.1–§10.2 |
| `guide section 6.4` | §6.4 관문 STOP 사유표 |
| `guide 10.3` | §10.3 임시 디렉터리 정리 |

---

## 1. 환경 (QPU 없음)

### 1.1 운영 venv (연구 venv와 분리) [사용자만]

```bash
uv venv --python 3.11 $HOME/r6_hw_venv
uv pip install --python $HOME/r6_hw_venv/bin/python \
    "qiskit==2.6.3" "qiskit-aer==0.18.4" "qiskit-qasm3-import==0.6.0" "numpy==2.4.6" "qiskit-ibm-runtime>=0.52.0"
r6py -c "import sys, qiskit, qiskit_aer, numpy, qiskit_ibm_runtime as R; print(sys.version.split()[0], qiskit.__version__, qiskit_aer.__version__, numpy.__version__, R.__version__)"
#   기대: 3.11.x 2.6.3 0.18.4 2.4.6 0.52.x 이상
```
- 이 설치는 PyPI에서 내려받는다. 에이전트는 내려받지 않았고 실제 >= 0.52.0으로 시험하지 않았다(스텁만). 실제 버전의 확인은 §1.2 (b)(c) 스모크 시험과 P1이 한다.
- **qiskit-ibm-runtime는 0.52.0 이상이어야 한다** [등록 규칙(v4.4), API 사실 M01]. 0.52.0부터 한 job 안에서 PUB마다 다른 shots를 쓰면 제출 전에 거부된다. 그래서 v4.4는 **등록된 job마다 모든 PUB가 같은 shots**를 쓴다(예산 §8: P1 3 × 1,024, P1b 1 × 2,048, P2 1 × 16,384, PRE 7 × 2,048, A 7 × 8,192, B 17 × 8,192). 스크립트(`hwlib.runtime_check`, `s0_preflight.py`)는 버전을 의미 있는 숫자 비교(`>= 0.52`)로 검사하고, 읽을 수 없거나 0.52 미만이면 시작하지 않는다. 스텁은 섞인 shots를 항상 거부한다.
- 설치한 qiskit-ibm-runtime(>= 0.52.0)이 qiskit 2.6.3과 함께 설치되지 않으면(의존성 충돌) 실행하지 않는다. 임의의 다른 조합으로 바꾸지 않는다(등록 개정과 재검증 필요).
- 사전 점검, 프로브, 사전 job, 캠페인 사이에 버전을 바꾸지 않는다. 스크립트는 설치 버전이 고정값과 다르면 거부한다.
- **예행연습(§1.2 (a))은 설치 전에도 할 수 있다.** 예행연습은 가짜 런타임을 경로 맨 앞에 두므로 실제 패키지가 없어도, 있어도 같은 스텁을 쓴다. 설치 전이면 qiskit 2.6.3, qiskit-aer 0.18.4, qiskit-qasm3-import 0.6.0, numpy 2.4.6이 있는 다른 Python 3.11로 `export PY=<그 python>` 뒤 `source $R6PKG/tools/r6env.sh`를 다시 하고 돈다. 하드웨어 단계(§1.4부터)는 반드시 운영 venv(`$HOME/r6_hw_venv/bin/python`)로 한다.

### 1.2 스모크 시험과 예행연습

**(a) 필수 예행연습 — 동결 등록 + 스텁 런타임으로 안내서 전체와 실패 분기 (저장소 밖 `$RH`)**
```bash
rm -rf "$RH"                                      # 앞선 예행연습이 있으면 지운다 ($RH = $HOME/r6_v442_rehearsal_tmp)
r6py $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 $REG_SHA --out $RH/inst
#   예행연습 전용 재블라인드 인스턴스 (하드웨어용 $INST와 별개; 자기 시드를 가짐)
r6py $G/rehearsal_v44.py --base $RH/run --registration $REG --registration-sha256 $REG_SHA \
    --instance $RH/inst --phase all --out $RH/rehearsal.json
```
- **기대 출력(마지막 JSON):** `"ok": true`, `"happy": "success"`, `"n_branches_ok"`가 `"n_branches"`와 같음(이 패키지는 **분기 41개: B01–B44**), `"n_package_all_ok"`가 `"n_package_all"`과 같음(39개 분기 작업 공간의 종료·반환 묶음을 SIGMA chmod 000에서 검증), `"failed": []`, `"errors": []`. 종료 코드 0.
- 걸리는 시간: 이 기계에서 약 10분(사용량 미보고 분기 B10·B15·B25가 등록 상한 `max_reads`(30)까지 다시 읽는다. 예행연습은 읽기 사이에 기다리지 않는다).
- `"ok": false`면 하드웨어로 가지 않는다. `"failed"`와 `"errors"`의 이름을 그대로 보고한다. 결과 파일 `$RH/rehearsal.json`은 실패해도 쓰인다.
- 예행연습은 IBM에 접속하지 않는다. 가짜 런타임은 `$RH/run/stubs/`에만 쓰이고, 실제 실행의 import 경로에는 없다. 예행연습 작업 공간은 스텁에만 제출할 수 있다(실제 런타임이면 거부) [스텁 확인].
- 삭제 보호: 예행연습은 `--base` 안에 있고, 비예행연습 설정이나 실제 IBM job 기록이 없는 디렉터리만 지운다. **실제 `$WS`를 `--base`로 주지 않는다.**
- 끝나면 `rm -rf "$RH"`(봉인 대응표 사본이 들어 있다; §10.3).

**(b) API 스모크 시험 — 계정 없이 (사전 점검 §1.4 뒤)**
```bash
r6py $G/api_smoke.py --ws $WS offline
#   버전 >= 0.52.0, SamplerV2 = qiskit_ibm_runtime.executor_sampler.sampler, 모든 cap의 옵션 이름, 가짜 백엔드 로컬 모드에서
#   P1·PRE·A·B의 등록 shots 목록 실행(클라이언트 쪽 섞인 shots 검사), 사용량 파서 -> PASS
```
**(c) API 스모크 시험 — 계정 저장(§1.3) 뒤, job 없음**
```bash
r6py $G/api_smoke.py --ws $WS account --backend $BK
#   service.usage()의 키 이름(식별자는 저장하지 않음), usage_remaining_seconds를 이름으로 읽기, 백엔드 target의
#   if_else, 실제 백엔드 객체로 모든 cap의 sampler 생성 -> PASS
```
- 첫 QPU job(P1)은 두 스모크 기록이 모두 PASS여야 제출된다.
- `usage_fields`가 FAIL이면(시간 필드 없음, RU만 있음) 남은 허용량을 IBM 대시보드에서 읽어 모든 제출에 `--remaining-s <초>`로 넘긴다. 스크립트는 서비스 값과 대시보드 값 중 **작은 값**을 쓴다. RU 값은 초로 읽지 않는다 [API 사실 M03].

**(d) (선택) 스텁으로 안내서 단계를 손으로 따라 하기**

필수가 아니다(필수 예행연습 (a)가 모든 단계를 자동으로 돈다). 손으로 따라 해 보고 싶을 때만 별도 인스턴스 `$RH/inst_manual`과 별도 내려받기 디렉터리 `$RH/manual_rb`(`$RH/manual_ws`·`$RH/inst_manual` 밖)로 실행한다:
```bash
r6py $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 $REG_SHA --out $RH/inst_manual
r6py $G/rehearsal_v44.py --base $RH/manual --registration $REG --registration-sha256 $REG_SHA --phase stubenv
#   -> 출력된 한 줄 "r6stub() { "$PY" -I -B .../verified_run.py --stub-path ... "$@"; }" 을 그대로 터미널에 붙여 넣는다
r6stub $G/s0_preflight.py --ws $RH/manual_ws --rehearsal --instance $RH/inst_manual --campaign-sha256 <$RH/inst_manual의 파생 sha256>
#   이후 이 안내서의 명령에서 r6py 를 r6stub 으로, $WS 를 $RH/manual_ws 로, $RB 를 $RH/manual_rb 로 바꿔 실행한다
```
- `$RH/inst_manual`의 파생 sha256은 `r6py -c "import json; print(json.load(open('$RH/inst_manual/INSTANCE.json'))['derived_sha256'])"`로 읽는다.
- 스텁 작업 공간은 반드시 `--rehearsal`로 만든다. `--rehearsal` 없이 스텁으로 사전 점검하면 "the imported qiskit_ibm_runtime is the rehearsal STUB ..."로 거부된다(정상). 반대로 하드웨어 작업 공간에는 `--rehearsal`을 쓰지 않는다.
- 공개는 흉내만 낸다: `mkdir -p $RH/manual_rb && cp $RH/manual_ws/publish/<파일> $RH/manual_rb/<파일>` 뒤 `readback --downloaded $RH/manual_rb/<파일>`.

### 1.3 계정 (사용자 본인, 저장소 밖) [사용자만]

```bash
r6py -c "from getpass import getpass; from qiskit_ibm_runtime import QiskitRuntimeService as S; \
S.save_account(channel='ibm_quantum_platform', token=getpass('IBM Cloud API key: '), \
instance=input('instance (CRN or name): '), name='r6-open', overwrite=False)"
chmod 600 ~/.qiskit/qiskit-ibm.json
```
- `set_as_default`를 쓰지 않는다(기존 기본 계정을 바꾸지 않음). 스크립트에는 `--account-name r6-open`을 사전 점검 때 한 번 준다. 같은 이름이 이미 있으면 저장이 실패한다(`overwrite=False`): 다른 이름을 쓰고, 사전 점검의 `--account-name`도 그 이름으로 준다.
- 키를 명령줄 인자, 환경 변수, 저장소, `$WS`에 쓰지 않는다. 스크립트는 토큰 인자를 쓰지 않는다 [스텁 확인].
- channel 이름과 인자는 >= 0.52.0 문서와 같다 [API 사실 F03, F04].

### 1.4 사전 점검 (작업 공간 = 시도 하나)

§2의 재블라인드와 §0.4 (1)의 인스턴스 공개·다시 내려받기가 끝난 뒤:
```bash
r6py $G/s0_preflight.py --ws $WS --instance $INST --campaign-sha256 $INST_SHA \
    --account-name r6-open [--prior-attempt-ws <같은 등록의 앞선 $WS> ...]
#   -> PREFLIGHT OK, run files N hashed, "PUBLISH NOW: publish/RUN_FILES.sha256 ..."
```
- 하는 일: `$WS`가 저장소·git 밖인지 → `verified_run.py` 검증 바이트 실행 및 패키지·작업 공간·인스턴스 바이트코드/링크/핀 검사(H-D8 (2)) → 인스턴스가 소각(BURNED)되지 않았는지(`$INST/USE_LEDGER.jsonl` + `--prior-attempt-ws`, S4) → 등록 sha256 → v4.x 블록, 예산 블록 해석 → 모든 모듈 고정값 → 강화 감사 파일 고정값(C2) → 분석자 보기·허용 목록·운영자 매니페스트 결합 → 납품 회로 → 사전 job·프로브 회로 → 봉인 대응표와 시드가 저장소 밖이고 모드 600인지 → 버전(qiskit-ibm-runtime >= 0.52.0, qiskit 2.6.3) → **실행 파일 전부가 등록 고정값과 같은지** → **인스턴스가 등록된 재블라인드 규칙·도구로 만들어졌는지와 derive_check 공개 검사** → **문제가 하나라도 있으면 아무것도 쓰지 않고 거부.** 통과하면 설정을 쓰고 공개 전용 실행 파일 목록(`r6-hw-run-files/3`, S1: 운영자 매니페스트는 솔트 약속값만)으로 `operator/preflight.json`과 `RUN_FILES.sha256`을 만든다.
- 거부 문구 "the imported qiskit_ibm_runtime is the rehearsal STUB"는 스텁 경로가 섞인 것이다(운영 venv로 직접 실행). "qiskit-ibm-runtime is not installed"는 `$PY`가 운영 venv가 아닌 것이다(§1.1).
- 같은 `$WS`에서 다른 인자로 다시 부르면 거부한다("needs a new workspace") [스텁 확인]. 확인만 하려면 `r6py $G/s0_preflight.py --ws $WS --recheck`.
- 같은 등록의 앞선 시도가 28일 창 안에 있으면 그 `$WS`를 `--prior-attempt-ws`로 모두 준다. 그 사용량이 예산 규칙 H에 들어간다(§8).
- 이어서 §0.4 (2)대로 `RUN_FILES.sha256`을 공개하고 다시 내려받아 `readback`으로 확인한다. 출력의 값을 `export RF=<hex>`로 적고, 이후 모든 제출에 `--public-run-files $RF`를 준다.

---

## 2. 재블라인드 (하드웨어 직전, 사용자가 직접) [사용자만] [H-D7 (4), H-D8 (3)]

기존 ID와 봉인 대응표는 자동 푸시된 저장소에 있었으므로 노출된 것으로 본다. 하드웨어에는 **재블라인드 인스턴스만** 쓴다(사전 점검이 다른 경우를 거부한다).

```bash
r6py $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 $REG_SHA --out $INST
#   -> 출력 JSON의 leak_scan.n_unkeyed_sigma_dependent 가 0 이어야 한다
r6py $PKG/secrets/derive_check.py --instance $INST --mode public                  # 공개 검사 -> PASS
r6py $PKG/secrets/derive_check.py --instance $INST --mode psi --mode operator     # PSI 봉인 + 운영자 쪽 -> PASS
#   --mode sigma 는 쓰지 않는다: SIGMA 봉인은 최종 판정(§7.3)만 연다
```
- 등록된 파생 규칙: `$PKG/secrets/REBLIND_V4X_RULE.json`(형식 `r6-reblind-v4x-rule/2`). 새 ID(OS 난수, 노출된 ID와 겹치지 않음), σ = 키 → 표적 ID의 균등 무작위 전단사(`secrets.SystemRandom().shuffle`), KAT 키도 따로 균등 배정, 새 Job B 순서 시드와 약속값. 파생 등록은 동결 등록과 **ID, ID에서 나온 해시, Job B 순서 약속값, `reblinding` 블록 하나만** 다르다. `reblinding` 블록에는 σ 약속값, PSI 약속값, 운영자 매니페스트 약속값이 있고, 셋 모두 봉인 파일에 든 32바이트 솔트로 만든다. **운영자 매니페스트의 솔트 없는 sha256은 어디에도 공개하지 않는다**(v1 도구는 이것을 공개했고, 가능한 배정 10! × 2!개를 해시하면 σ가 나왔다: 정리 문서 §B4). 도구는 쓰기 전에 누설 검사를 한다. `reblind_v4x.py`는 등록과 다른 규칙·도구면 거부하고, `derive_check.py`는 `rule_is_the_registered_rule`, `tool_is_the_registered_tool`을 확인한다.
- `$INST`가 저장소나 git 작업 트리 안이면 거부한다. 봉인 파일은 모드 600, 디렉터리 700이다.
- 이어서 §0.4 (1)대로 `$INST/public/`의 네 파일(파생 등록, 분석자 보기, 허용 목록, `COMMITMENTS.txt`)을 공개하고, `$RB0`에 다시 내려받아 `readback-instance`로 확인하고, `INST_SHA`를 적는다.
- **봉인 파일 백업(심판):** `$INST/referee_psi/` 세 파일(KAT 사상, 솔트, Job B 시드)과 `$INST/referee_sigma/` 두 파일(표적 사상, 솔트)을 오프라인 두 번째 장소에 복사한다. SIGMA 백업은 열지 않은 채로 둔다. 잃으면 Job B를 검증할 수 없다(무효).
- **인스턴스 재사용·소각 규칙 [등록 규칙, H-D8 (3) S4; 정리 문서 §B4 요구 3, 6, 12]:** 인스턴스는 다음 중 하나가 일어나는 순간 **소각(BURNED)**된다.
  - (a) SIGMA 봉인을 열었다(`s4g_referee.py final`이 표적 데이터가 있는 판정에서만 연다; 열기 **전에** 기록).
  - (b) σ에 의존하는 자료가 운영자 쪽을 떠났다: Job B(표적 job) 제출 의도 기록(표적 회로가 ID와 함께 IBM으로 감; `sampler.run` **전에** 기록), 또는 사용자가 반환 묶음의 비공개 부분 `operator_side/`·`referee_sealed/`, 회로·ISA 파일, ID별 파일을 공개하거나 넘김(`r6py $G/s6_package.py --ws $WS --record-burn "<무엇>"`으로 기록).
  - 기록은 `$INST/USE_LEDGER.jsonl`(모드 600, ID·키 없음)에 남는다. **소각된 인스턴스로는 새 시도를 할 수 없다**: `s0_preflight.py`가 새 `$WS`를 거부하고(`--prior-attempt-ws` 기록도 함께 검사), `hwlib.submit_job`은 같은 시도 안의 `--record-burn`·`sigma_seal_opened` 또는 다른 시도의 소각 기록이 하나라도 있으면 Job B 제출을 거부한다(L1-N3). 소각된 뒤의 새 시도에는 반드시 **새 `R6_TAG`와 새 재블라인드**(위 명령, 새 `$INST`)가 필요하다.
  - Job B 제출 전에 멈춘 시도(프로브·사전 job DO_NOT_START, 감사 경보, 관문 STOP, 규칙 U2·H, Job B 창 지남, A 끊김 등)는 SIGMA를 열지 않고 종료되며(§9), 반환 묶음 공개 부분에 솔트 없는 σ 의존 값이 없다(`s6_package.py` 출력 `instance: not burned`). 비공개 부분(`operator_side/`, `referee_sealed/`)을 공개하지 않은 한 같은 인스턴스를 다시 쓸 수 있으나, 운영 단순화를 위해 새 `R6_TAG`로 새 인스턴스를 만드는 것도 언제나 허용·권장된다(판단이 애매하면 새 인스턴스를 만들며, 재블라인드 결정은 봉인 내용을 보지 않고 이 규칙으로만 한다).

---

## 3. QPU 없는 준비 (백엔드, 배치, ISA, 감사, 시드)

```bash
r6py $G/s2_backend.py --ws $WS --list
r6py $G/s2_backend.py --ws $WS --backend $BK                       # -> "snapshot -> <경로> ..." 와 BACKEND CHECK OK
r6py $G/s4a_layout.py --ws $WS --snapshot <위 출력의 snapshot 경로>  # = $WS/operator/calib_${BK}_<UTC>.json -> 배치 선택 (exit 0)
r6py $G/s4b_prepare.py --ws $WS --backend $BK                      # -> PREPARE OK (level 1)
r6py $G/s4c_audit.py --ws $WS --job A                              # 심판: 등록 감사 + 강화 감사
r6py $G/s4c_audit.py --ws $WS --job B
r6py $G/s4p_order.py --ws $WS check                                # 심판: 봉인 시드가 등록 약속값을 여는가 -> SEED OK
```
- 스냅샷 경로는 `s2_backend.py` 출력의 `snapshot -> …` 줄에 있다. 놓쳤으면 `ls -t $WS/operator/calib_${BK}_*.json`의 첫 줄(가장 최근)을 쓴다.
- **백엔드 점검:** operational, `if_else`, CZ, T5 배치 수, 기본 rep_delay ≤ 등록 한도(v4.4 기준 값 1.18 ms; 이보다 크면 비관 모형에서 B가 cap에 끊김 → 시작 안 함), 모든 등록 cap으로 sampler 생성.
- **배치 [등록 규칙]:** 등록 필터(`--show`의 `layout`: CZ ≤ 5e-3, 제어 판독 ≤ 3e-2, T1 ≥ 100 µs, T2 ≥ 50 µs)를 통과하고 **시뮬레이션 영역 안**(`layout.sim_region`: CZ ≤ 3.35e-3, 판독 ≤ 5e-2, **T1 ≥ 176.6 µs, T2 ≥ 90.6 µs**, sx ≤ 3.75e-4; x1.5 경계 내림, H-D8 (1))이어야 한다. 아니면 그날은 실행하지 않는다(덮어쓰기 옵션 없음). `--pick 2` 등으로 다른 순위를 고를 수는 있다.
- **ISA 준비가 구조 검사에서 실패하면** `r6py $G/s4b_prepare.py --ws $WS --backend $BK --force --level 0`으로 한 번 더 준비하고 감사(A, B)를 다시 한다(등록이 0과 1을 허용). Job A를 제출한 뒤에는 다시 준비할 수 없다.
- **감사 경보**(등록 감사 또는 강화 감사)면 제출하지 않는다. 시도가 끝난다(결론 없음, 고친 뒤 재등록) [등록 규칙]. §9의 종료 기록을 만든다.
- **감사의 키:** KAT·KF 키는 PSI 봉인에서 읽는다. 표적 키는 봉인에서 읽지 않는다. 표적 회로마다 노출된 기반 회로 중 ID 주석 줄만 다른 것을 찾아 그 키로 감사하고(라벨 불변 결합), 표적 키들이 1..10의 전단사인지 확인한다. 최종 판정은 SIGMA를 연 뒤 이 결합이 SIGMA와 같은지 확인한다(다르면 결론 없음, `AUDIT_BINDING_NOT_SIGMA`).
- 감사 파일은 불러올 때마다 등록 고정값과 대조한다. 바뀐 파일은 거부한다(C2) [스텁 확인].

---

## 4. 프로브 (QPU 수 초, 480 s 안에 들어감)

### 4.1 선언

```bash
r6py $G/s3_probe.py --ws $WS declare --set P1,P1b,P2     # 또는 --set P1 / P1,P1b / P1,P2
#   -> PUBLISH NOW: publish/probe_declaration.json (sha256 ...)  -> §0.4 (2)대로 공개·다시 내려받기
```
선언을 공개한 뒤 바꿀 수 없다. 첫 job 전 필요한 남은 허용량(v4.4 기준 값; 정본은 `--show`의 `required_remaining_s`, 스크립트도 출력):

| 선언 | P1 전 | P1b 전 | P2 전 | PRE 전 | A 전 | B 전 |
|:--|--:|--:|--:|--:|--:|--:|
| P1 | 465 | – | – | 439 | 377 | 265 |
| P1 + P1b | 480 | 454 | – | 439 | 377 | 265 |
| P1 + P2 | 484 | – | 458 | 439 | 377 | 265 |
| P1 + P1b + P2 | 499 | 473 | 458 | 439 | 377 | 265 |

### 4.2 명령 [사용자만: submit]

```bash
r6py $G/s3_probe.py --ws $WS build  --job P1 --backend $BK
r6py $G/s3_probe.py --ws $WS submit --job P1 --backend $BK --confirm P1 --public-run-files $RF [--remaining-s <대시보드>]
r6py $G/s3_probe.py --ws $WS fetch  --job P1
#   exit 0 또는 1: 판정이 났다(아래 4.3). exit 3: IBM에서 대기 중(PENDING) -> 몇 분 뒤 fetch를 다시
#   exit 4: 결과는 받았고 사용량 집계를 기다림 -> 아래 usage 반복
for i in $(seq 1 30); do r6py $G/s3_probe.py --ws $WS usage --job P1; rc=$?; [ $rc -ne 4 ] && break; sleep 60; done; echo "exit $rc"
#   사용량은 60초마다 다시 읽는다(등록 usage.read_interval_s, 최대 usage.max_reads = 30번; fetch가 첫 번째 읽기).
#   30번째 읽기에서도 보고가 없으면 판정이 난다(P1: 시작 안 함 P1_USAGE_NOT_REPORTED)
# 선언했으면 P1b, P2도 같은 build / submit / fetch (/ usage)
```
- 판정 출력의 `PUBLISH NOW: publish/probe_<J>.json (sha256 …)`가 공개할 파일과 그 sha256이다. 공개본을 내려받아 `readback`하면 같은 값이 나와야 한다(`operator/probe/<J>_report.json`의 sha256은 운영자 쪽 보고서의 값이라 다르다).

### 4.3 판정 [등록 규칙: operator_chain.probe_rules]

F5 문턱(0.5), F8 계수 문턱(`F8_expected_shots`, `F8_do_not_start_counts`, `F8_other_placement_counts`), F13 문턱(π1 ≥ 0.05, p11 < π1²/3), PAT/PATC 기대 패턴은 등록 `operator_chain.probe_rules.thresholds`, `expected_patterns`에서 읽는다(F3, H-D8 (1); 정본은 `--show` 출력). 보고서의 `constants_source`가 "registration operator_chain.probe_rules"여야 한다.

| 항목 | 통과 기준 | 실패하면 |
|:--|:--|:--|
| F1 완료, F2 레지스터·shots | DONE, ca·cb 4비트, shots = 등록 | 시작 안 함 |
| F3 메타데이터 반환, F4 고정 내보내기 | 모든 PUB의 `circuit_metadata.id` = ID | 시작 안 함(Job B 순서 되돌리기와 내보내기가 이것에 기댄다) |
| F5 행 맞춤, F6 순서 가드, F7 비트 규약 | u = v ≥ 문턱(0.5), 경보 없음, PAT 30 / PATC 225 | 시작 안 함 |
| F8 회로 속 측정 오류 | PRB_PAT(1,024샷)+PRB_PATC(1,024샷) 6개 정확 계수 ≤ 시뮬레이션 영역 모서리 문턱(α = 0.01): `first_1` ≤ 73/1,024, `first_0` ≤ 73/1,024, `pooled_0` ≤ 798/7,168, `pooled_1` ≤ 826/7,168, `fresh_0` ≤ 413/7,168, `fresh_1` ≤ 446/7,168 | 하나라도 초과 → 시작 안 함. 배치 통제 문턱(e_ro = 0.03 모서리, α = 0.01: 49 / 48 / 518 / 550 / 274 / 311) 초과 → PRE 전 다른 배치 권고(배치를 바꾸면 ISA 준비·감사 다시) |
| F9 사용량 | **보고되어야 함**(아니면 사전 job이 P5로 끝나므로 시작 안 함). 사용량 ÷ 비관 예측 ≤ 등록 최대비 | 시작 안 함 |
| F11 cap 수락 | P1이 등록 cap으로 제출됨 | P1 거부 → 시작 안 함(등록 개정). P1b·P2 거부 → `reconcile`(§5.3) 뒤 `r6py $G/s3_probe.py --ws $WS skip --job <J>`(0 s, 기록·공개) |
| F12 cap 준수(P2) | P2가 cap으로 끊기고 사용량 ≤ cap + P2 허용 오차 | 시작 안 함(규칙 U2) |
| F13 획득 순서(P1b) | 기록만 | – |

- "시작 안 함"이면 그 시도는 끝난다. §9의 종료 기록을 만든다.
- 사용량 규칙(U1): 끝내 보고되지 않은 사용량은 cap + 5 s로 센다(P2만 시작 안 함). U2: 사용량 > cap + 5 s(P2: + 1 s)면 그 시도의 다음 QPU job은 없다.

---

## 5. 보정 사전 job PRE (QPU 수 초, cap 57 s, 7 PUB × 2,048샷, 480 s 안)

### 5.1 명령 [사용자만: submit]

```bash
r6py $G/s3c_calib.py --ws $WS build --backend $BK [--level 0]     # 배치는 layout_choice.json
r6py $G/s4c_audit.py --ws $WS --job PRE                            # 심판: KF0 = KF형, CALZ/CALT/CALZXT/PRE_Q23/PRE_CPOR/PRE_ZZ = CAL형(점질량 셀)
r6py $G/s3c_calib.py --ws $WS submit --backend $BK --confirm PRE --public-run-files $RF [--remaining-s <대시보드>]
r6py $G/s3c_calib.py --ws $WS fetch          # 결과를 한 번만 내보냄; exit 3 대기(fetch 다시), exit 4 사용량 집계 대기
for i in $(seq 1 30); do r6py $G/s3c_calib.py --ws $WS usage; rc=$?; [ $rc -ne 4 ] && break; sleep 60; done; echo "exit $rc"
r6py $G/s3c_calib.py --ws $WS evaluate [--remaining-after-s <대시보드>]   # -> START / DO_NOT_START
```
- fetch가 exit 0이면(사용량이 이미 집계됨) usage 반복 없이 evaluate로 간다.
- 판정은 **등록 모듈 `protocol44/prejob_v44.py`의 `prejob_v44.evaluate`**가 내린다(`prejob_v41` L82의 `CALZXT_minus_CALZ_err` 누락 버그 및 `remaining_after_s` `NaN`/`inf` 가드 수정; 유한 입력 문턱 92/193/192와 P0–P5 판정 논리는 v4.1과 동일; v4.4는 R4–R7과 균일 shots 검사를 더했다). 패키지 평가기는 교차 확인이고, 둘이 다르면 DO_NOT_START다.
- 사용량이 집계될 때까지 evaluate는 거부한다("usage still pending"). 등록된 횟수(30)만큼 읽어도 보고되지 않으면 evaluate가 DO_NOT_START(P5_USAGE_NOT_REPORTED)를 낸다 [스텁 확인].
- 남은 허용량은 규칙 W 값(서비스 값, 대시보드 값, 시작 값 − 센 사용량 중 가장 작은 값)이 들어간다. NaN이나 없는 값은 넘기지 않는다(C5).
- START는 **판정 시각부터 2시간 안에** Job A를 제출할 때만 유효하다 [등록 규칙]. 지나면 시도가 끝난다.
- 공개: `calib_report.json`, `shots_PRE.sha256` (Job A 전; 출력의 report sha256 = 공개할 `calib_report.json`의 sha256).

### 5.2 판정 규칙(요약, 등록 블록 calibration_prejob)

P0 무결성(등록된 7개 PUB, **모든 PUB가 같은 shots**) · P1 최빈 셀(KF0·CALZ·CALZXT·PRE_* → 0, CALT → 85) · P2 누설(KF0, 92/2,048 초과) · P3 비QND q0(CALZ, 193/12,288 초과) · P4 비QND q1(CALT, 192/6,144 초과) · P5 사용량(cap 57 + 5 s 초과, 미보고, 남은 허용량 < A 전 요구량 377 s) · **P6 R4**(KF0의 셀 0 개수 < 635/2,048, 즉 P(셀 0) < 0.31; 일일 이질성·불량 커플러) · **P7 R5**(`PRE_Q23`: 제어 큐빗 판독 ca[0]=1 개수 > 140; `$23`·`$16` 결맞음·판독, 커플러 `$16–$23`·`$3–$16` CZ) · **P8 R6**(`PRE_CPOR`: ca[0]=1 개수 > 180; CZ 조건부 위상·sx 과회전) · **P9 R7**(`PRE_ZZ`: 두 번 읽은 제어 비트 ca[0]≠ca[1]인 샷 > 305; p_md/판독). 문턱은 모두 등록 `calibration_prejob.rules`에서 읽고, SPEC+ 정확 법칙 모형(2,048샷, 정상일 오경보 ≤ 0.01)으로 보정했다. 모든 탐침은 **제어 큐빗만 측정**한다(강화 ISA 감사가 다른 큐빗의 측정을 거부하므로 `$16`·`$4`의 상태는 CNOT으로 제어에 옮긴다). **알려진 한계:** 30 kHz 이웃 ZZ에 대한 `PRE_ZZ` 민감도는 보정 시뮬레이션이 재현하지 못했다(등록 `R7_ZZ_PMD.calibration.note`). v4.4.2는 Heron r2 측정 시간 2.18 µs로 R5–R7 문턱을 140 / 180 / 305로 다시 잡았다: `p_md = 0.05`는 더 이상 감지되지 않고(TPR 0.0), CZ 조건부 위상 0.08 rad의 TPR은 0.26이며, R6의 최악 코너 오정지는 0.14다(막기만 하는 규칙; 유효성에는 영향 없음). 상세는 등록 `calibration_prejob.rules.*.protects`와 `integrate/out/probe_calibration_2048.json`. 하나라도 걸리면 DO_NOT_START.

### 5.3 제출이 애매할 때 (모든 job 공통)

```bash
# 제출 명령이 오류로 끝나면 같은 명령을 다시 내지 않는다 (의도 기록이 막는다)
r6py $G/<s3_probe.py|s3c_calib.py|s4d_submit.py> --ws $WS reconcile --job <J>      # PRE도 --job PRE
#   ADOPTED                        -> IBM에 job이 있었다; 그 job을 채택. 그대로 fetch
#   NONE_FOUND_CHECK_DASHBOARD     -> [사용자만] IBM 대시보드에서 태그 r6v442 / job-<J> 의 job이 없는지 직접 확인한 뒤:
r6py $G/<같은 스크립트> --ws $WS reconcile --job <J> --dashboard-shows-none          # -> VOID: 다시 제출 가능
#   ADOPTED_EARLIEST_DUPLICATES_PRESENT -> 가장 먼저 만들어진 job이 등록 job; 나머지는 취소하고 쓰지 않음:
r6py $G/<같은 스크립트> --ws $WS reconcile --job <J> --cancel-duplicates
```
- 태그 접두어는 등록 `operator_chain.settings.job_tags.prefix`(`--show`의 `job_tags`)다.
- 중복 규칙은 결과를 보기 전에 정해진 규칙이다(만든 시각). 중복 job의 사용량도 예산 규칙 H에 들어간다 [등록 규칙] [스텁 확인].
- 클라이언트가 제출 전에 거부한 경우(예: 버전 문제)도 `reconcile`로 "없음"을 확인한 뒤 다시 낸다.

---

## 6. 캠페인 Job A와 관문

### 6.1 Job A [사용자만: submit]

```bash
r6py $G/s4d_submit.py --ws $WS plan   --job A                          # 점검만
r6py $G/s4d_submit.py --ws $WS submit --job A --confirm A --public-run-files $RF [--remaining-s <대시보드>]
r6py $G/s4e_fetch.py  --ws $WS fetch  --job A       # exit 3: 대기 중(결론 없음이 아님) -> 기다렸다 다시
#   출력 "... usage ... final True" 이면 다음으로. "final False" 이면 사용량을 60초마다 다시 읽는다(최대 30번):
for i in $(seq 1 30); do out=$(r6py $G/s4e_fetch.py --ws $WS usage --job A); echo "$out"; echo "$out" | grep -q "final True" && break; sleep 60; done
```
- 거부 조건: 시도 정지, RUN_FILES 불일치, ISA·감사 영수증 불일치, PRE START 없음·만료·다른 배치, 배치가 필터·영역 밖, 예산 규칙(H, W), 버전 불일치.
- cap에 끊기면(ERROR, 코드 1305) 결론 없음. 다른 오류·취소도 결론 없음. 다시 돌리지 않는다(§9 종료 기록).
- 공개: `shots_A.sha256`(fetch 출력의 shots sha256과 같은 값).
- 관문은 사용량이 final이어야 돈다(30번 읽어도 보고가 없으면 final이 되고 cap + 5 s로 센다, 규칙 U1).

### 6.2 분석 A

```bash
r6py $G/s4f_analyst.py --ws $WS prepare --job A     # 허용 목록 파일 + 등록 + shots_A.json만 복사
r6py $G/s4f_analyst.py --ws $WS run     --job A     # C3 검사 -> python -I -B analyst_v44.py -> C3 검사
#   -> PUBLISH NOW: publish/commitments_A.txt (decode, KF-G 약속값)
# 별도 분석자: pack -> (분석자가 실행) -> record --decode ... --kfg ...
```
- 분석자 디렉터리에 다른 파일, 하위 디렉터리, `__pycache__`, .pyc가 있거나 파일 해시가 다르면 실행 전후 모두 거부한다 [스텁 확인].
- 이어서 `shots_A.sha256`, `commitments_A.txt`를 §0.4 (2)대로 공개하고 `$RB/`(`$WS`·`$INST` 밖)에 다시 내려받아 `readback`으로 확인한다.

### 6.3 심판 다시 가져오기(내보내기 충실도)와 관문 [등록 규칙 `operator_chain.export_fidelity`]

**반드시 이 순서다: 공개·다시 내려받기 → `refetch` → `gate`.**
```bash
r6py $G/s4g_referee.py --ws $WS refetch --job A --public-file $RB/shots_A.sha256
#   -> EXPORT FIDELITY job A: re-fetched DONE, re-exported sha256 X, published Y -> MATCH
#      ...; publish publish/refetch_A.json (sha256 ...)       -> refetch_A.json 공개 (record only)
r6py $G/s4g_referee.py --ws $WS gate --public-file $RB/commitments_A.txt --public-file $RB/shots_A.sha256
#   -> GATE A: RUN_B [] -> next job B: SUBMIT  gate RUN_B; cap_B' = ... s       -> gate_A.json 공개
r6py $G/s4p_order.py --ws $WS release               # SUBMIT일 때만: 봉인 순서를 운영자에게
```
- **무엇을 하나:** 심판이 자기 세션에서, 제출 때 기록된 `ibm_job_id`로 IBM job을 다시 가져오고(상태 먼저), 고정 내보내기(`export_shots`)로 `$WS/referee_check/`에 다시 내보내고, 그 sha256을 **공개본에서 다시 내려받은** `$RB/shots_A.sha256`과 비교한다. 결과는 `publish/refetch_A.json`(ID 없음)에 남는다. 운영자가 공개 전에 샷 파일을 바꾸면 여기서 잡힌다(C1 재현 검사는 이것을 보지 못한다).
- **`refetch` 없이 `gate`를 부르면** "REFUSED (nothing written; the attempt continues): the referee's re-fetch ... has not been run. Run first: ..."로 거부된다. 아무것도 기록되지 않고 시도도 멈추지 않는다. 출력된 `refetch` 명령을 실행한 뒤 `gate`를 다시 부른다.
- **`refetch`가 MISMATCH를 내면:** 출력의 상태가 DONE이 아니거나 오류가 적혀 있으면(IBM에서 job을 읽지 못함) 몇 분 뒤 `refetch`만 다시 한다. 마지막 기록이 쓰인다. 상태가 DONE인데 sha256이 다르면 다시 해도 같다. 그대로 `gate`를 부르면 관문은 STOP이다(결론 없음, 공개).
- 한 사람이 모든 역할을 하면 같은 계정으로 다시 가져온다. 이것은 운영자의 로컬 파일을 신뢰 경로에서 빼지만 계정 소유자를 빼지는 못한다(보고에 적는다).
- 관문 = 내보내기 충실도 → C1(decode 재계산·입력·공개값·재현) → 등록 관문(rev 1 + KF-G, **PSI 봉인만**) → U_A 규칙 U2 → 규칙 H로 `cap_B' = min(260, floor(480 − S_L − 5))`, `cap_B' ≥ 256`(v4.4 기준 값). S_L은 이 창의 셈한 사용량(프로브, PRE, A, 앞선 시도, 중복 job 포함). 고정된 w10 예산 도구와 교차 확인한다.
- `gate`가 실행 전에 거부하는 경우(기록 없음, 시도 계속): 공개 파일을 주지 않음(`--public-file` 두 개 필요), A의 사용량이 아직 final이 아님(§6.1 반복), `refetch` 기록 없음. 거부 문구에 다음 명령이 있다.

### 6.4 관문 STOP 사유표 (`GATE A: STOP [...]` 또는 `next job B: STOP ...`)

STOP은 시도의 끝이다(결론 없음). `gate_A.json`을 공개하고 §9의 종료 기록을 만든다. B는 제출하지 않는다. 사유를 바꾸려고 다시 실행하지 않는다.

| 사유(출력의 코드) | 뜻 |
|:--|:--|
| `EXPORT_FIDELITY_MISMATCH` | 다시 내보낸 샷 파일 sha256 ≠ 공개된 `shots_A.sha256` |
| `EXPORT_FIDELITY_REFETCH_FAILED` | 마지막 `refetch`가 IBM job을 DONE으로 읽지 못함(§6.3: 관문 전에 `refetch`만 다시 할 수 있음) |
| `EXPORT_FIDELITY_JOB_ID`, `EXPORT_FIDELITY_RECORD_OF_ANOTHER_JOB` | 다시 가져온 job id나 기록의 job이 제출 기록과 다름 |
| `EXPORT_FIDELITY_NOT_CHECKED` | `refetch` 기록 없음. v4.3.2에서는 `gate`가 먼저 거부하므로 정상 절차에서는 나오지 않는다 |
| `EXPORT_FIDELITY_MATCH_FALSE`, `EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH`, `EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH` | `refetch`가 `match: true`가 아니거나, Job B의 공개 `submission_B.json` sha256·`ibm_job_id`가 `refetch_B.json`과 불일치(`V7-L2-M1`; `final`에서 SIGMA 비개봉·`no-conclusion` 차단) |
| `DECODE_INTEGRITY_*` (C1) | decode 약속값이 공개값·재계산·고정 분석자 재현과 다름, 입력 해시·형식·샷 파일 불일치 |
| `KAT_NOT_CERTIFIED`, `CANARY_FAILURE`, `CANARY_FAILURE_REFEREE_RECHECK`, `SWAP_ALARM`, `ORDER_GUARD`, `KF_MISSING`, `INCOMPLETE_OR_MALFORMED_JOB`, `PIPELINE_ERROR` | 등록 관문(rev 1)이 B를 허락하지 않음 |
| `KF_G_ALARM`, `KF_G_*` | KF-G 경보 또는 KF-G 파일·약속값 문제 |
| `rule U2 after A: ...` | A의 사용량 > cap + 5 s |
| `rule H: B_CAP_BELOW_MIN` | 남은 창 예산으로 `cap_B' < 256 s` |
| `rule H: OUT_OF_ORDER`, `REMAINING_NOT_GIVEN` | 원장 순서 문제(중복 job 포함), 남은 허용량 값 없음 |
| `pinned w10 budget: rolled cap below the pessimistic cost of B` | 고정 w10 예산 도구가 B를 막음 |

---

## 7. Job B와 최종 판정

### 7.1 Job B (A 결과 수신 2시간 안) [등록 규칙] [사용자만: submit]

```bash
r6py $G/s4c_audit.py --ws $WS --job B        # (권장) 제출 직전에 한 번 더
r6py $G/s4d_submit.py --ws $WS submit --job B --confirm B --public-run-files $RF [--remaining-s <대시보드>]
r6py $G/s4e_fetch.py  --ws $WS fetch --job B      # exit 3이면 기다렸다 다시
#   "final False"면 §6.1과 같은 반복으로 usage --job B 를 final True까지
```
- PUB는 봉인 시드로 정해진 순서(`pub_order_v41.derive_order`)로 제출된다. 결과는 메타데이터 ID로 등록 순서로 되돌려 내보낸다(고정 `operator_v41`). 공개: `shots_B.sha256`, `submission_B.json`.
- 2시간이 지나면 B를 내지 않는다(결론 없음).

### 7.2 분석 B

```bash
r6py $G/s4f_analyst.py --ws $WS prepare --job B && r6py $G/s4f_analyst.py --ws $WS run --job B
#   -> 공개: commitments_B.txt  (그리고 shots_B.sha256, submission_B.json을 §0.4 (2)대로 공개·다시 내려받기)
```

### 7.3 최종 판정 (심판)

**순서: 공개·`$RB/`에 다시 내려받기 → `verify` → `refetch --job B` → `final` → `open`.**
```bash
r6py $G/s4p_order.py --ws $WS verify --public-file $RB/submission_B.json
r6py $G/s4g_referee.py --ws $WS refetch --job B --public-file $RB/shots_B.sha256 --public-file $RB/submission_B.json   # MATCH; refetch_B.json 공개
r6py $G/s4g_referee.py --ws $WS final \
    --public-file $RB/commitments_A.txt --public-file $RB/shots_A.sha256 \
    --public-file $RB/commitments_B.txt --public-file $RB/shots_B.sha256 \
    --public-file $RB/submission_B.json
r6py $G/s4p_order.py --ws $WS open --public-file $RB/submission_B.json
```
- **공개 `submission_B.json` 검증 및 `V7-L2-M1`·`V7-L2-N1` 차단(v4.3.2):** `verify`, `refetch --job B`, Job B 데이터가 있는 `final`, `open` 모두 `$WS`·`$INST` 밖 `$RB/submission_B.json`(로컬과 하드링크 아님)을 `--public-file`로 필수로 요구하고, 로컬 `publish/submission_B.json`과 sha256이 같음을 확인한 뒤 내려받은 공개 사본에서만 제출 기록을 읽는다(`verify`/`open`은 `ibm_job_id == operator/job_B.json job_id`도 추가 검증: `PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH`). 누락·불일치·하드링크·`$WS`/`$INST` 내부 경로는 모든 `--public-file`(`commitments_*`, `shots_*`, `submission_*`)에서 아무것도 쓰지 않고 거부된다.
- `refetch --job B` 없이 `final`을 부르면 기록 없이 거부된다(§6.3과 같음). `refetch`가 MISMATCH(DONE인데 sha256 또는 `ibm_job_id` 다름, `match: false`)이거나 `refetch` 뒤 `submission_B.json`이 교체된 경우 그대로 `final`을 불러도 `referee_v44.export_check()`가 `EXPORT_FIDELITY_MATCH_FALSE` / `EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH` / `EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH`로 Job B를 무효(`no-conclusion`)로 차단하며 SIGMA를 절대 열지 않는다(`V7-L2-M1`).
- 순서: 내보내기 충실도와 C1(모든 job) → 공개 decode에서 중복 키 차단 계산·`dupblock_B.json` 기록 → **PSI 봉인만으로** 관문과 Job B 유효성을 정한다(`outcome.json`의 `psi_phase`) → **Job B가 C1/F13을 통과하고 PSI 단계에서 `VALID`일 때만** SIGMA 봉인을 연다(약속값 확인; L1-N4) → 합친 대응표로 `referee_v41`을 다시 돌려 PSI 단계와 같은지 확인 → 감사의 라벨 불변 결합 = SIGMA 확인 → 표적 상태·중복 키 차단·분류를 먼저 정하고 **마지막에** 무작위화 p-값을 계산한다(계산이 안 되면 p = "NOT COMPUTED", 분류는 그대로).
- 출력: `referee_sealed/referee_final.json`(ID–키, 심판만), `referee_sealed/opened_map.json`(열린 사상, 심판만; SIGMA를 열었을 때만 생성), `publish/outcome.json`(ID 없음: 키 순서로 정렬한 표적별 결과, 분류와 표지, 중복 정보, p-값 또는 "NOT COMPUTED", C1·내보내기 충실도 결과, PSI 단계, `sigma_seal`).
- **SIGMA는 유효한 표적 판정이 필요할 때만 열린다(S3 + L1-N4).** Job B 데이터가 없거나(관문 STOP, 규칙 U2·H, Job B 창 지남, B 미제출·끊김) Job B가 C1/F13 실패 또는 PSI 단계 `INVALID`로 판정되면 `final`은 `open_sigma()`를 호출하지 않고 PSI 봉인만으로 `no-conclusion`을 기록하며 `opened_map.json`을 만들지 않는다(`outcome.json`의 `sigma_seal`이 `closed`). SIGMA를 열면 인스턴스가 소각된다(§2).
- **p 계산 예외 보호(H-D8 (5)):** `rule_v44_extras.py` v3와 `referee_v44.unseal`의 이중 보호로 p 계산에서 어떤 예외가 나도 `p = "NOT COMPUTED"`(예외 형 기록)로 두고 표적 상태·중복 키 차단·캠페인 분류는 절대 바뀌거나 중단되지 않는다.

### 7.4 보고하는 것

| 결과 | 조건 |
|:--|:--|
| 성공 | Job B 유효, 표적 10개 모두 정답 인증(중복 차단 뒤), 거짓 0 |
| 거짓 인증 = 실패 | Job B 유효, 거짓 인증 ≥ 1(중복 차단 뒤) |
| 부분 | Job B 유효, 정답 1–9개, 거짓 0, 차단 없음 |
| 부분(DUPLICATE_KEY) (`partial (DUPLICATE_KEY)`) | Job B 유효, 정답 1–9개, 거짓 0(중복 차단 뒤), 차단 ≥ 1. 남은 인증에는 조건부 키당 보장이 없다 |
| 결론 없음 | 프로브·사전 job DO_NOT_START, 감사 경보, 관문 STOP, Job B 무효(KF-G, PUB 순서, 내보내기 충실도 포함), cap으로 끊김, 내보내기 거부, C1 실패, 감사 결합 ≠ SIGMA, 유효하지만 인증 없음 |

- 중복 키 표지(DUPLICATE_KEY), 차단 수, 봉인을 연 뒤 센 지운 거짓·정답 인증 수는 모든 보고에 싣는다. 무작위화 p-값(10개 모두 정답이면 1/10! ≈ 2.76 × 10⁻⁷)은 설계 기반 결합 진술이고, 키별 보장이 아니다. p ≤ 10⁻⁶(미리 정한 읽기 J)이면 중복 차단 **뒤** 인증에는 거짓이 없다. J와 DUPLICATE_KEY가 함께 나오면 규칙 (a)가 지운 거짓 인증 1개와 정답 인증 1개가 있다(정리 문서 따름정리 B2.2). 이 경우 J, 표지, 지운 거짓 인증 1개를 함께 보고한다(`$PKG/rule/RULE_V44_NOTE.md` §3.3, 정리 문서 §B3 보고 틀). p가 "NOT COMPUTED"이면 p에 대해서는 아무것도 주장하지 않는다.
- 한 사람이 모든 역할을 했으면 (FIX)와 내보내기 충실도가 절차로만 지켜졌다고 적는다(정리 문서 §B3).
- 하지 않는 것: 등록 밖 재분석, 샷 추가, 다른 α·N으로 다시 계산.

---

## 8. 예산 (v4.4 기준 값; 정본은 `--show`, 스크립트는 등록에서 읽음)

| job | PUB | shots | cap (s) | 예약 (s) | 비관 PUB별 R5 비용 (s) | 손익분기 (ms/샷) |
|:--|--:|--:|--:|--:|--:|--:|
| P1 | 3 | 3,072 (3 × 1,024) | 21 | 21 | 16.63 | 1.953 |
| P1b (선택) | 1 | 2,048 | 10 | 10 | 6.09 | 2.441 |
| P2 (선택) | 1 | 16,384 | 3 | 14 | 13.68 | cap 준수 시험 |
| PRE | 7 | 14,336 (7 × 2,048) | 57 | 57 | 아래 `--show` | 1.535 |
| A | 7 | 57,344 (7 × 8,192) | 107 | 107 | `--show` | 1.256 |
| B | 17 | 139,264 (17 × 8,192) | 260 (최소 256) | 260 | `--show` | 1.257 |

- v4.4 예산 산식: `c* = (480 − 10 − Σ 예약(P1, P1b, P2, PRE) − 5 × 24) / 196,608 = 1.2614 ms/샷`, `cap_j = floor(5 n_PUB + shots_j c*)`(j = A, B). 캠페인 PUB 24개가 모두 8,192샷이고 PRE에 R5–R7 탐침이 들어 있으므로 v4.3.2의 `c* ≥ 1.5 ms`는 480 s 안에서 대수적으로 불가능하다. v4.4의 시험은 **최악 경로 cap 합 ≤ 480 s, 예약 합 ≤ 480 s, `c* ≥ 1.20 ms/샷`, P2를 뺀 모든 job의 비관 손익분기 ≥ 1.20 ms/샷**이다.

- 하드 예산 480 s 안에 프로브·사전 job·A·B가 모두 들어간다(최악 cap 합 458 s, 예약 합 469 s; 등록과 `check_user_package.py --show`가 정본). 600 s 허용량에서 최악 시도는 480 s다.
- 규칙 H(창 회계): 앞선 시도와 중복 job까지 센 S_L로 판단한다. **같은 28일 창에서 실패한 사전 job 뒤의 재시도는 불가능하다**(사전 job 실패 시 이미 102 s(P1 21 + P1b 10 + P2 14 + PRE 57)가 사용·산입되어 B 최소 cap을 지킬 수 없음) [스텁 확인]. 창에서 그 사용량이 빠질 때까지 기다린다.
- `max_execution_time`은 정확한 상한이 아니다(문서: 정확히 그 시각에 취소하지 못할 수 있음) [API 사실 M04]. 그래서 +5 s 허용 오차와 U2 규칙을 둔다. P2가 이것을 잰다.

---

## 9. 실패와 재시도 (모든 분기는 예행연습에서 시험함)

| 상황 | 스크립트 동작 | 같은 날 재시도 | 공개할 것 |
|:--|:--|:--|:--|
| 패키지 확인 거부(§0.6) | 아무것도 안 함 | 아니오(패키지·등록 문제; 보고) | 없음 |
| 예행연습 `"ok": false` | 결과 JSON | 아니오(보고) | 없음 |
| 사전 점검 거부 | 아무것도 쓰지 않음 | 원인 고친 뒤 **새 `R6_TAG`**(새 `$INST`, 새 `$WS`) | 없음 |
| 백엔드 점검 실패, 배치가 필터·영역 밖 | exit 1 | 다른 백엔드(U-1)·다른 날, 새 `R6_TAG` | 없음 |
| ISA 준비 구조 실패 | exit 1 | `s4b_prepare.py --force --level 0` → 감사 다시 | 없음 |
| 감사 경보 | 시도 정지 | 아니오(고친 뒤 재등록) | 종료 기록(아래) |
| 스모크 시험 FAIL | 제출 거부 | 설치 고친 뒤 새 `R6_TAG`(파일이 바뀌면 RUN_FILES도 바뀜) | 없음 |
| 제출 오류(애매) | 의도 기록 | `reconcile`(§5.3) | 기록 |
| P1 실패, P1 사용량 미보고, P2 cap 미준수 | 시도 정지 | 규칙 H·W가 허락할 때만, 새 `R6_TAG` + `--prior-attempt-ws` | 프로브 보고 + 종료 기록 |
| 선택 프로브가 cap 때문에 거부 | 0 s | `reconcile` → `skip` → 계속 | 기록 |
| PRE DO_NOT_START, PRE 사용량 미보고, START 만료 | 시도 정지 | 같은 창에서는 불가(§8). 다음 창에 새 `R6_TAG` | `calib_report.json` + 종료 기록 |
| 남은 허용량 부족, 규칙 H 거부 | 제출 거부, 시도 정지 | 창이 지난 뒤 | 종료 기록 |
| A·B 대기 중 | exit 3 | 기다렸다 fetch | – |
| A·B가 cap에 끊김, 오류, 취소, 내보내기 거부 | 시도 정지 | 아니오 | 종료 기록 |
| `refetch` 전에 `gate`·`final`을 부름 | 거부(기록 없음, 시도 계속) | 바로 `refetch` 뒤 다시 | – |
| `refetch`가 job을 읽지 못함(상태 DONE 아님) | 기록(MISMATCH) | `refetch`만 몇 분 뒤 다시(관문·최종 판정 전) | `refetch_<job>.json` |
| 내보내기 충실도 불일치(DONE, sha256 다름) | A: 관문 STOP; B: 무효 → 결론 없음 | 아니오 | `refetch_<job>.json`, 결과 |
| U_A > cap + 5 s, 관문 STOP(§6.4) | 관문이 B를 막음 | 아니오 | `gate_A.json`, 종료 기록 |
| B 2시간 창 지남 | B 거부 | 아니오 | 결과 |
| C1 실패(decode가 공개 뒤 바뀜 등) | 판정 없음 → 결론 없음 | 아니오 | 결과 |
| SIGMA를 최종 판정 전에 열려 함 | 스크립트 거부 | – | – |
| 감사 결합 ≠ SIGMA(인스턴스 회로가 봉인 키와 다름) | 결론 없음, p 계산 안 함 | 아니오(새 인스턴스) | 결과 |
| PUB 순서를 잘못 냄 | Job B 무효 | 아니오 | 결과 |

**종료 기록 (데이터가 없거나 시도가 멈췄을 때):**
```bash
r6py $G/s4g_referee.py --ws $WS final       # 약속값 없이: outcome.json "no-conclusion" + 기록된 정지 사유
r6py $G/s6_package.py --ws $WS              # 반환 묶음
```
- A 데이터가 있는 시도(관문 STOP 뒤 등)의 종료 기록은 `final`에 A의 공개 파일 두 개(`--public-file $RB/commitments_A.txt --public-file $RB/shots_A.sha256`)를 준다. `refetch_A.json`이 없으면 먼저 `refetch --job A`를 한다.
- 모든 시도를 공개한다(등록: 사전 job의 모든 시도 공개). 공개하는 것은 반환 묶음의 **공개 부분**뿐이다(§10.1).
- **종료 기록, Job B C1/F13/PSI 무효 최종 판정, 반환 묶음은 SIGMA를 열지 않는다(S3 + L1-N4).** `s6_package.py`가 `instance: not burned`를 출력하고 비공개 부분을 공개하지 않았다면 같은 인스턴스로 새 시도를 할 수 있다(새 `$WS` + `--prior-attempt-ws`, 예산 규칙이 허락할 때). `BURNED`면 반드시 새 `R6_TAG`로 §2(새 재블라인드)부터 다시 하며, 애매하면 언제나 새 `R6_TAG`·새 인스턴스를 만든다(§2). 앞선 `$WS`는 `--prior-attempt-ws`로 넘긴다.

---

## 10. 끝내기

### 10.1 반환 묶음

```bash
r6py $G/s6_package.py --ws $WS      # $WS/return/{public, operator_side, referee_sealed}, 분리된 SHA256SUMS, 누설·σ 위생 검사
```
- **공개 부분:** `return/public/`, `return/SHA256SUMS`(공개 파일만 나열), `return/leakscan_public.json`, `return/sigma_hygiene.json`. **비공개 부분:** `return/operator_side/`, `return/referee_sealed/`(각자 안에 자기 `SHA256SUMS`). 비공개 부분을 공개하거나 넘기면 인스턴스가 소각된다(`r6py $G/s6_package.py --ws $WS --record-burn "<무엇>"`, §2).
- `s6_package.py`는 SIGMA 봉인을 열지 않는다(S3). 누설 검사(`w10_tools/leakscan.py`, `verified_run.py` 검증 바이트 실행)는 최종 판정이 쓴 `opened_map.json`이 있으면 그것을, 없으면 PSI 봉인 + 라벨 불변 표적 결합으로 만든 임시 사상(`referee_sealed/` 안 0700 디렉터리, 검사 뒤 바로 삭제)을 쓴다.
- **σ 위생 검사(S5):** 운영자·심판 쪽이 가진 솔트 없는 σ 의존 값 전부(운영자 매니페스트·ISA 매니페스트의 파일/정규형 sha256, ID별 회로·ISA·QPY 해시, v4.2 형식 실행 파일 다이제스트, `referee_sealed/` 파일의 sha256)를 공개 부분 전체에서 찾는다(전체 64-hex와 12자 이상 접두). 하나라도 있으면 exit 1이다: 공개하지 말고 보고한다. 결과는 `sigma_hygiene.json`(개수와 종류만, 값·ID 없음).
- public에는 decode·KF-G 파일이 들어간다(인증 키와 ID를 짝짓는 파일; 최종 판정 뒤라 공개, 누설 검사 대상에서 제외). 표적 데이터가 없는 시도에는 decode B가 없다.
- 회로와 ISA는 `operator_side/`에 둔다(KAT = 키 2·3 표적과 같은 회로). 공개 여부는 판정 뒤 사용자가 정한다(공개 시 `--record-burn`).
- 자격 증명처럼 보이는 파일이 있으면 거부한다: 그 파일을 `$WS`에서 지우고 다시 실행한다. API 키가 한 번이라도 파일에 쓰였다면 키를 바꾼다(§10.2).

### 10.2 계정 정리 [사용자만]

```bash
r6py -c "from qiskit_ibm_runtime import QiskitRuntimeService as S; S.delete_account(name='r6-open')"   # [미확인-IBM: >= 0.52.0의 이름]
ls -l ~/.qiskit/qiskit-ibm.json        # 남은 계정 항목 확인 (내용을 화면에 출력하지 않는다)
```
- `delete_account`가 없으면 `~/.qiskit/qiskit-ibm.json`에서 `r6-open` 항목을 편집기로 지운다.
- 이 실행 전용 API 키를 만들었다면 IBM Cloud 콘솔에서 삭제하거나 교체한다.

### 10.3 임시 디렉터리 정리

- 예행연습 `$RH`는 지운다(봉인 대응표 사본이 있다): `rm -rf "$RH"` — 지우기 전에 `echo $RH`가 `$HOME/r6_v442_rehearsal_tmp`인지 확인한다.
- `$WS`, `$RB`, `$INST`, `$RB0`는 반환 묶음과 공개가 끝난 뒤에도 오프라인 장소에 보관한다(감사 가능성). 저장소에 넣지 않는다.
- `$HOME/.r6_empty_pycache`는 비어 있어야 한다(`ls -A $HOME/.r6_empty_pycache`가 아무것도 출력하지 않음).

### 10.4 절대 커밋하지 않을 것

API 키, `~/.qiskit/`, `$WS`(공개 표의 사본 제외), `$INST/operator`, `$INST/referee_psi`, `$INST/referee_sigma`, `$INST/USE_LEDGER.jsonl`, 반환 묶음의 `operator_side/`·`referee_sealed/`(공개하면 인스턴스 소각: `--record-burn`), 예행연습 디렉터리.

---

## 부록 A. 명령 모음 (실행 순서대로)

```bash
# 0. 환경과 확인 (§0.5, §0.6)
export R6PKG=<repo>/research/r6_m4_redesign/w21_campaign_v4_4_2/USER_PACKAGE   # <repo> = 이 저장소의 루트(자신의 경로로 바꾼다)
export R6_TAG=<태그>; export PY=$HOME/r6_hw_venv/bin/python; source $R6PKG/tools/r6env.sh
cat $REG_SHA_FILE; shasum -a 256 $REG; export REG_SHA=<값>
r6py $PKG/tools/check_user_package.py --registration $REG --registration-sha256 $REG_SHA --show     # PACKAGE OK (45/45)
# 1. 전날까지: §1.1 설치 [사용자만] -> §1.2 (a) 예행연습 ("ok": true, 41/41 분기) -> §0.3 결정
r6py $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 $REG_SHA --out $RH/inst
r6py $G/rehearsal_v44.py --base $RH/run --registration $REG --registration-sha256 $REG_SHA --instance $RH/inst --phase all --out $RH/rehearsal.json
rm -rf "$RH"
# 2. 재블라인드 [사용자만] (§2)
r6py $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 $REG_SHA --out $INST
r6py $PKG/secrets/derive_check.py --instance $INST --mode public && r6py $PKG/secrets/derive_check.py --instance $INST --mode psi --mode operator
#   공개 + $RB0에 다시 내려받기 (§0.4 (1)), 네 파일 모두:
r6py $G/s5_publish.py readback-instance --instance $INST --downloaded $RB0/<파일>      # -> export INST_SHA=<값>
#   봉인 백업(오프라인)
# 3. 사전 점검, 스모크, 계정 (§1.4, §1.2 (b), §1.3, §1.2 (c))
r6py $G/s0_preflight.py --ws $WS --instance $INST --campaign-sha256 $INST_SHA --account-name r6-open [--prior-attempt-ws ...]
#   공개 + $RB에 다시 읽기: RUN_FILES.sha256 -> r6py $G/s5_publish.py --ws $WS readback --downloaded $RB/RUN_FILES.sha256 -> export RF=<값>
r6py $G/api_smoke.py --ws $WS offline
#   §1.3 계정 저장 [사용자만]
r6py $G/api_smoke.py --ws $WS account --backend $BK
# 4. 당일 준비 (§3)
r6py $G/s2_backend.py --ws $WS --backend $BK
r6py $G/s4a_layout.py --ws $WS --snapshot $WS/operator/calib_${BK}_<UTC>.json
r6py $G/s4b_prepare.py --ws $WS --backend $BK
r6py $G/s4c_audit.py --ws $WS --job A && r6py $G/s4c_audit.py --ws $WS --job B
r6py $G/s4p_order.py --ws $WS check
# 5. 프로브 (§4) [사용자만: submit]
r6py $G/s3_probe.py --ws $WS declare --set P1,P1b,P2          # 공개
r6py $G/s3_probe.py --ws $WS build --job P1 --backend $BK
r6py $G/s3_probe.py --ws $WS submit --job P1 --backend $BK --confirm P1 --public-run-files $RF
r6py $G/s3_probe.py --ws $WS fetch --job P1                   # exit 3: fetch 다시 / exit 4: usage 반복 (§4.2)
#   probe_P1.json 공개; 선언했으면 P1b, P2도 같은 순서
# 6. 사전 job (§5) [사용자만: submit]
r6py $G/s3c_calib.py --ws $WS build --backend $BK
r6py $G/s4c_audit.py --ws $WS --job PRE
r6py $G/s3c_calib.py --ws $WS submit --backend $BK --confirm PRE --public-run-files $RF
r6py $G/s3c_calib.py --ws $WS fetch                           # exit 4면 usage 반복 (§5.1)
r6py $G/s3c_calib.py --ws $WS evaluate                        # START; calib_report.json, shots_PRE.sha256 공개 (2시간 안에 A)
# 7. Job A와 관문 (§6) [사용자만: submit]
r6py $G/s4d_submit.py --ws $WS submit --job A --confirm A --public-run-files $RF
r6py $G/s4e_fetch.py --ws $WS fetch --job A                   # final True까지 usage 반복 (§6.1)
r6py $G/s4f_analyst.py --ws $WS prepare --job A && r6py $G/s4f_analyst.py --ws $WS run --job A
#   공개 + $RB에 다시 읽기: shots_A.sha256, commitments_A.txt
r6py $G/s4g_referee.py --ws $WS refetch --job A --public-file $RB/shots_A.sha256      # MATCH; refetch_A.json 공개
r6py $G/s4g_referee.py --ws $WS gate --public-file $RB/commitments_A.txt --public-file $RB/shots_A.sha256
r6py $G/s4p_order.py --ws $WS release                         # gate_A.json 공개
# 8. Job B와 최종 판정 (§7) [사용자만: submit]  (A 결과 후 2시간 안)
r6py $G/s4d_submit.py --ws $WS submit --job B --confirm B --public-run-files $RF
r6py $G/s4e_fetch.py --ws $WS fetch --job B                   # final True까지 usage 반복
r6py $G/s4f_analyst.py --ws $WS prepare --job B && r6py $G/s4f_analyst.py --ws $WS run --job B
#   공개 + $RB에 다시 읽기: shots_B.sha256, submission_B.json, commitments_B.txt
r6py $G/s4p_order.py --ws $WS verify --public-file $RB/submission_B.json
r6py $G/s4g_referee.py --ws $WS refetch --job B --public-file $RB/shots_B.sha256 --public-file $RB/submission_B.json   # refetch_B.json 공개
r6py $G/s4g_referee.py --ws $WS final --public-file $RB/commitments_A.txt --public-file $RB/shots_A.sha256 \
    --public-file $RB/commitments_B.txt --public-file $RB/shots_B.sha256 --public-file $RB/submission_B.json   # SIGMA는 유효한 B 판정에서만 열린다
r6py $G/s4p_order.py --ws $WS open --public-file $RB/submission_B.json
r6py $G/s6_package.py --ws $WS                                # 공개: outcome.json 등; §10.2 계정 정리 [사용자만]
```

## 부록 B. 파일 지도 (`$PKG` = `w21_campaign_v4_4_2/USER_PACKAGE`; 45개 전 파일이 등록에 고정됨)

| 경로 | 무엇 |
|:--|:--|
| `guide/OPERATOR_GUIDE_KO.md`, `guide/CHECKLIST_KO.md` | 이 안내서와 한 장 체크리스트 |
| `guide/ref/verified_run.py` | 검증 바이트 실행기(18개 CLI 진입점과 패키지 모듈을 핀 대조 바이트에서만 컴파일·실행, H-D8 (2)) |
| `guide/ref/hwlib.py` | 공통 함수(설정, 사용량, 제출 멱등성, 원장, 감사 로더, 무결성·σ 위생·소각 원장) |
| `guide/ref/s0_…s6_*.py`, `api_smoke.py`, `s5_publish.py` | 단계별 명령(전 `--public-file` 경로·하드링크 거부, `submission_B` `ibm_job_id` 검증 포함) |
| `guide/ref/rehearsal_v44.py`, `stub_runtime_src.py` | 예행연습(필수 §1.2 (a) 41분기 B01–B44, `package_all` 39개, 선택 `--phase stubenv`)과 가짜 런타임 소스 |
| `guide/probe_circuits/` | 프로브 회로 4개 + 매니페스트 + 생성 스크립트 |
| `protocol44/circuits/` | 사전 job 회로 7개(KF0, CALZ, CALT, CALZXT, `PRE_Q23`, `PRE_CPOR`, `PRE_ZZ`)와 `make_pre_probes.py`(spec_plus 회로를 물리 큐빗 형으로 변환) |
| (분석자, 고정) `w21_campaign_v4_4_2/analyst/` | `analyst_v44.py`, `rule_s_v4.py`, `prereg_rule_s_v4.json`, `kfg_v44.py`, `rule_v44_guards.py` (+ `w11_campaign_v4/analyst_view.json`; 허용 목록 `analyst_allowlist_v4_4_2.json`) |
| `protocol44/budget_v44.py`, `protocol44/referee_v44.py`, `protocol44/prejob_v44.py` | 판정 경로 모듈(예산 규칙 H4-F1, 심판 감싸개 L1-N4·V7-L2-M1, 사전 job 평가기 L82/NaN 수정) |
| `secrets/reblind_v4x.py`, `derive_check.py`, `REBLIND_V4X_RULE.json` | 재블라인드 v2(누설 검사, 봉인 둘)와 검사(모드 public / psi / operator / sigma), 파생 규칙 v2 |
| `rule/rule_v44_extras.py`, `rule/RULE_V44_NOTE.md` | 중복 키 차단·무작위화 p-값 모듈(판 3)과 그 설명 |
| `tools/r6env.sh` | 환경 변수(`$WS`, `$RB`, `$INST`, `$RB0`, `$RH`)와 `r6py` 함수(§0.5) |
| `tools/check_user_package.py` | 패키지·등록 확인(45/45)과 등록 숫자 출력(§0.6) |
| (w8–w13, 고정) `w13_campaign_v4_1/package/audit_tests/`, `w13_campaign_v4_1/protocol/`(PRE 회로·KF-G·순서·심판), `w10_tools/`, `w11_campaign_v4/`, `w8_hdirect/` | 강화 ISA 감사, v4.1 판정 모듈, 분석자·심판·예산 도구, 납품 회로(등록이 그 경로를 고정; 패키지가 읽기만 함) |

## 부록 C. 시뮬레이션·스텁으로 확인하지 못한 것 [미확인-IBM]

- (v4.4에서 닫음) 모든 job이 PUB 전체에서 같은 shots를 쓰므로 0.52 이상의 '같은 shots' 규칙에 걸리지 않는다. 서버가 그 규칙을 실제로 그렇게 적용하는지는 P1이 확인한다.
- 실제 job의 `metrics()['usage']` 키, `status`가 complete가 되는 시간(P1이 기록).
- Open Plan 인스턴스의 `service.usage()` 실제 키(api_smoke account가 기록).
- `max_execution_time`의 서버 최솟값, 초과량, 동적 회로와의 관계(P1·P2가 일부 확인).
- BitArray 행이 획득 순서인가(P1b), 회로 메타데이터가 결과로 돌아오는가(P1 F3).
- `service.jobs(job_tags=…)`가 막 제출한 job을 바로 보여 주는가(reconcile의 전제; 대시보드 확인을 함께 요구하는 이유).
- 심판의 `refetch`가 실제 서비스에서 완료된 job의 결과를 다시 돌려주는가(예행연습은 스텁이 기록된 결과를 돌려준다).
- `delete_account`의 >= 0.52.0 이름.
- 실제 잡음, 크로스토크, 누설, 드리프트(모형 밖). 표적에만 걸리는 키 무관 잡음은 v4.x 관문이 막지 못하며, 국소 판독 판별기 고장 혼합($e_{01} \ge 0.45$)은 v4.3.2에서 0.20–0.80% 잔여 거짓 인증이 남았으나 v4.4 가드(`order_guard frac=0`, `R3-SW`, `R3-MG`)는 시뮬레이션 스트레스 360,000표에서 0건(`/ 360,000`, 규칙-3 상한 $\le 8.33\times 10^{-6}$)으로 차단했다(§0.0, `integrate/out/guards_calibration_v44.json`; 무작위화 p-값은 결합 진술만 준다).

## 부록 D. 쓰지 않는 사본 (낡음)

| 경로 | 왜 쓰지 않는가 |
|:--|:--|
| `w16_campaign_v4_3_1/USER_PACKAGE/` | 이전 v4.3.1 사본(37파일). v4.4 등록은 이 경로를 고정하지 않으므로 `check_user_package.py`·`s0_preflight.py`가 거부한다(V-eval7 `V7-L2-M1` fail-open `export_check` 결함 및 `V7-L2-N1` 경로/하드링크 비대칭 수정 전 이전 판) |
| `w15_campaign_v4_3/USER_PACKAGE/` | 이전 v4.3 사본(36파일). v4.4 등록은 이 경로를 고정하지 않으므로 `check_user_package.py`·`s0_preflight.py`가 거부한다(공개 `submission_B.json` 검증 L2-M2, `budget_v44` H4-F1, `prejob_v44` L82 수정, L1-N3/L1-N4, R9·인수인계 고지가 없는 이전 판) |
| `w14_campaign_v4_2/package/guide/`, `package/secrets/` | 고정되지 않은 통합 전 사본. v1 재블라인드(`REBLIND_V4X_RULE.json` 380ca6be…)는 솔트 없는 운영자 매니페스트 sha256을 공개해 σ를 복원하게 한다. 안내서에 `refetch` 단계가 없어 관문 A가 늘 `EXPORT_FIDELITY_NOT_CHECKED`로 STOP하고, `s4g_referee.py final`이 `TypeError`로 끝난다(V-eval5 REHEARSE B1–B4) |
| `w14_campaign_v4_2/integrate/chain/` | v4.2 등록이 고정한 사본. v4.4 등록은 이 경로를 고정하지 않으므로 그 스크립트의 사전 점검이 거부한다. 필수 예행연습이 `"ok": false`(B10·B15·B25) |
| `w13_campaign_v4_1/package/guide/`, `w12_hw_package/` | 앞선 캠페인의 안내서와 도구 |

이 사본들은 연구 기록으로 남아 있다(에이전트는 w8–w16을 고치지 않는다). 지우거나 옮길지는 사용자가 정한다(§0.7 항목 8).

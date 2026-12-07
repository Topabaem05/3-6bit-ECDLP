# V-eval6 독립 검증 보고서 — H4 (예산 하드 상한) 및 H6 (분석자 격리)

- **검증일 (UTC):** 2026-12-08
- **검증 대상 (읽기 전용, 동결 Campaign v4.3):**
  - 동결 등록: `w15_campaign_v4_3/campaign_v4_3.json` (sha256 `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48`)
  - 동결 분석자 허용 목록: `w15_campaign_v4_3/analyst_allowlist_v4_3.json` (sha256 `d865c36b03d4f004667b4c0f0c72d305f110d71262ddb91c45851c6bab561004`)
  - 단일 사용자 패키지: `w15_campaign_v4_3/USER_PACKAGE/`
  - 판정 기준: `MILESTONE_H.md` (H4, H6)
- **실행 범위:** 시뮬레이션 및 스텁 전용. IBM 접속·자격증명 읽기·제출·git 명령 없음. `w8`–`w15` 및 기존 검증 디렉터리 미수정. 모든 임시 디렉터리(`/tmp/v43_eval6_h4h6_*`) 삭제 완료(`0`건 잔존), `w15_campaign_v4_3/` 및 `verification/v_eval6_parts/H4H6/` 내 `__pycache__`/`.pyc`/`.pyo` `0`건(본 검증 중 생성된 바이트코드 `0`건).
- **산출물:** `verify_h4.py`, `verify_h6.py`, `h4_raw.json`, `h6_raw.json`, `results.json`, `RESULTS.md`, `COMMANDS.md`

---

## 판정 요약

| 기준 | 판정 | 핵심 수치 및 근거 | 조건·소견 |
|:--|:--|:--|:--|
| **H4 (예산 하드 상한)** | **MET** | 최악 경로(`P1→P1b→P2→PRE→A→B`) 상한 합 **458 s ≤ 480 s** (`PRE` 35 s 내부 산입: `outside_campaign=false`, `counted_in_480=true`), 예비량+안전여유 **479 s ≤ 480 s**, R5 최악 비용(`pess_per_pub`) **273.128 s ≤ 480 s**, 허용량 **600 s** (최대 요구 잔여 **499 s**), 28일 창, 50,000회 무작위 시뮬레이션 480 s·600 s 위반 **0건** | **필수 가정:** IBM이 `max_execution_time`을 등록 오차(5 s; P2 1 s) 안에서 지킴 및 등록 Chain R 제출 스크립트 사용. **비차단 방어깊이 소견 H4-F1** 기록(§1.5 참조). |
| **H6 (분석자 격리)** | **MET** | 허용 목록 6개 고정 구성원 SHA-256 6/6 일치; 빈 디렉터리에서 Job A·B `analyst_v41.py` 종료 코드 0(바이트 동일 출력), `__pycache__`/`.pyc` **0건**; `sys.addaudithook` import 폐포(stdlib+`numpy`+격리 모듈만)·open 폐포(저장소 비-venv·봉인·키·`dmsim`·`qiskit`·`USER_PACKAGE` 열기 **0건**, 네트워크/서브프로세스 **0건**); `s4f_analyst.py` C3 시험 **56/56** 변조 + K25/K26 등 **6/6** 회귀 전부 거부 | 소견 없음 |

---

## 1. H4 — 예산 하드 상한 (독립 재계산 및 적대적 시험)

### 1.1 등록 파일 무결성 및 내부 정합성

동결 `campaign_v4_3.json`의 `budget`, `jobs`, `paths`, `calibration_prejob`, `operator_chain.settings.probe_jobs`, `constants`, `pins`를 직접 파싱해 교차 확인했다(`verify_h4.py`).

- 등록 및 예산 모듈 핀 검증:
  - `campaign_v4_3.json`: `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` (일치)
  - `USER_PACKAGE/protocol42/budget_v42.py`: `a4d6b47ee3a1d788c0562f089defed8cc8ff8e8f462ba06366031262ba958823` (`pins` 및 `operator_chain.modules.budget_v42.sha256` 모두 일치)
  - `w10_tools/budget/budget.py`: `291c789c3bb54d44343b2e049054ca722002e1e1aaf3e92acb2c96a3c41b2481` (`pins` 일치)
- 핵심 상수 및 회계 일관성(전 항목 `True`):
  - `budget.limit_s = 480.0`, `budget.allowance_s = 600.0 ≤ 600.0`, `budget.allowance_window_days = 28`
  - `budget.safety_s = 10.0`, `budget.tolerance_s = 5.0`, `budget.p2_tolerance_s = 1.0`, `budget.variant.chosen = "S"`, `second_attempt.registered = false`
  - **보정 사전 job(`PRE`) 480 s 내부 산입 확인:** `calibration_prejob.outside_campaign = false`, `budget.jobs.PRE.counted_in_480 = true`, 6개 job(`P1`, `P1b`, `P2`, `PRE`, `A`, `B`) 모두 `counted_in_480 = true`
  - `PRE`(35 s), `A`(111 s), `B`(278 s) 및 `P1`(21 s), `P1b`(10 s), `P2`(3 s) 상한이 `budget.caps`, `budget.jobs`, `jobs[*]`, `calibration_prejob.budget`, `constants.v4_2` 전체에서 일치
  - 모든 job의 PUB 수·총 샷 수가 원천 블록(`operator_chain.settings.probe_jobs`, `calibration_prejob.pubs`, `jobs[*].pubs`)과 `budget.jobs[*]`에서 일치

### 1.2 Job별 독립 R5 비용·예비량·상한·손익분기 재계산

원천 PUB 목록과 R5 모형 매개변수(base: 오버헤드 2 s, `rep_delay` 250 μs; pess: 오버헤드 5 s, `rep_delay` 500 μs; 회로 길이 `durations_us` / `durations_us_by_id`)로부터 독립 재계산한 결과:

| Job | PUBs | 샷 수 | `cap_s` | `reserve_s` | `continue_bound_s` | R5 `base_per_job` (s) | R5 `base_per_pub` (s) | R5 `pess_per_job` (s) | R5 `pess_per_pub` (s) | 손익분기 `pess_5s_per_pub` (ms/shot) | 등록 일치 |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--|
| `P1` | 3 | 3,584 | 21 | 21 | 26.0 | 2.9677 | 6.9677 | 6.8995 | 16.8995 | 1.674107 | 일치 |
| `P1b` | 1 | 2,048 | 10 | 10 | 15.0 | 2.5530 | 2.5530 | 6.0854 | 6.0854 | 2.441406 | 일치 |
| `P2` | 1 | 16,384 | 3 | 14 | 4.0 | 6.4237 | 6.4237 | 13.6835 | 13.6835 | -0.122070 | 일치 |
| `PRE` | 4 | 8,192 | 35 | 35 | 40.0 | 4.1969 | 10.1969 | 9.4519 | 24.4519 | 1.831055 | 일치 |
| `A` | 7 | 45,056 | 111 | 111 | 116.0 | 14.5182 | 26.5182 | 30.2445 | 60.2445 | 1.686790 | 일치 |
| `B` | 17 | 114,688 | 278 | 278 | 283.0 | 35.3013 | 67.3013 | 71.7632 | 151.7632 | 1.682826 | 일치 |

- `caps_rule` 정확 유리수 재계산:
  - 고정 예비량 합(`P1+P1b+P2+PRE`) = `21 + 10 + 14 + 35 = 80 s`
  - `c* = (480 - 10 - 80 - 5 × 24) / 159,744 = 270 / 159,744 = 45/26624 s/shot ≈ 1.6902043269 ms/shot` (등록 `c_star_rule_s_per_shot` 일치)
  - `cap_A = floor(5 × 7 + 45,056 × 45/26624) = 111 s`, `cap_B = floor(5 × 17 + 114,688 × 45/26624) = 278 s` (일치)
  - `capB_min = floor(480 - 5 - (26 + 15 + 4 + 40 + 116)) = floor(480 - 206) = 274 s` (일치)
- 파생 한계 교차 검증:
  - `rep_delay_max_s = 1.600698 ms` (구속 Job `B`, 독립 계산 차 `0.0`)
  - `f9_ratio_max = 1.431379` (구속 Job `PRE`, 독립 계산 차 `1.33e-15`)
- `P2`는 설계상 상한 준수 시험(F12)이므로 `cap = 3 s < pess_per_pub (13.6835 s)`이며, 예비량은 `ceil(13.6835) = 14 s`로 보수 산정된다.

### 1.3 허용된 전체 경로(18개) 열거 검증

선언 가능한 탐침 집합 4종(`{P1}`, `{P1, P1b}`, `{P1, P2}`, `{P1, P1b, P2}`)의 `탐침 → PRE → A → B` 및 모든 접두사 16개와, 캠페인 그래프 경로 `paths`(`A`, `A→B`) 2개를 합쳐 **총 18개 허용 경로**를 전수 열거했다.

| 경로 | 상한 합 (s) | 예비량 합 (s) | 예비량+안전여유 (s) | R5 `base_per_job` (s) | R5 `base_per_pub` (s) | R5 `pess_per_job` (s) | R5 `pess_per_pub` (s) | ≤ 480 s |
|:--|--:|--:|--:|--:|--:|--:|--:|:--|
| `P1` | 21 | 21 | 31.0 | 2.968 | 6.968 | 6.900 | 16.900 | PASS |
| `A` | 111 | 111 | 121.0 | 14.518 | 26.518 | 30.244 | 60.244 | PASS |
| `A→B` | 389 | 389 | 399.0 | 49.819 | 93.819 | 102.008 | 212.008 | PASS |
| `P1→P1b` | 31 | 31 | 41.0 | 5.521 | 9.521 | 12.985 | 22.985 | PASS |
| `P1→P2` | 24 | 35 | 45.0 | 9.391 | 13.391 | 20.583 | 30.583 | PASS |
| `P1→PRE` | 56 | 56 | 66.0 | 7.165 | 17.165 | 16.351 | 41.351 | PASS |
| `P1→P1b→P2` | 34 | 45 | 55.0 | 11.944 | 15.944 | 26.668 | 36.668 | PASS |
| `P1→P1b→PRE` | 66 | 66 | 76.0 | 9.718 | 19.718 | 22.437 | 47.437 | PASS |
| `P1→P2→PRE` | 59 | 70 | 80.0 | 13.588 | 23.588 | 30.035 | 55.035 | PASS |
| `P1→PRE→A` | 167 | 167 | 177.0 | 21.683 | 43.683 | 46.596 | 101.596 | PASS |
| `P1→P1b→P2→PRE` | 69 | 80 | 90.0 | 16.141 | 26.141 | 36.120 | 61.120 | PASS |
| `P1→P1b→PRE→A` | 177 | 177 | 187.0 | 24.236 | 46.236 | 52.681 | 107.681 | PASS |
| `P1→P2→PRE→A` | 170 | 181 | 191.0 | 28.106 | 50.106 | 60.279 | 115.279 | PASS |
| `P1→PRE→A→B` | 445 | 445 | 455.0 | 56.984 | 110.984 | 118.359 | 253.359 | PASS |
| `P1→P1b→P2→PRE→A` | 180 | 191 | 201.0 | 30.659 | 52.659 | 66.365 | 121.365 | PASS |
| `P1→P1b→PRE→A→B` | 455 | 455 | 465.0 | 59.537 | 113.537 | 124.445 | 259.445 | PASS |
| `P1→P2→PRE→A→B` | 448 | 459 | 469.0 | 63.408 | 117.408 | 132.043 | 267.043 | PASS |
| **`P1→P1b→P2→PRE→A→B`** | **458** | **469** | **479.0** | **65.961** | **119.961** | **138.128** | **273.128** | **PASS** |

- 규칙 W 최소 잔여 허용량(`minimum_remaining_allowance_s`) 4개 탐침 집합 전체가 등록 표와 정확히 일치하며, 최댓값은 `P1+P1b+P2` 시작 전 **499.0 s ≤ 600.0 s** (`PRE` 전 439.0 s, `A` 전 399.0 s, `B` 전 283.0 s).
- 고정된 `w10_tools/budget/budget.py` 교차 검증도 `A`(111 s), `A→B`(389 s ≤ 480 s)로 일치.

### 1.4 `USER_PACKAGE/protocol42/budget_v42.py` 경계·적대적 시험 및 50,000회 스윕

- **등록 파싱 변조 검사(5/5 거부):** `caps.A` 불일치, `jobs[A]` 불일치, `PRE` cap 불일치, `limit_s=NaN`, `order` 누락 모두 `BudgetError` 발생.
- **비정상 usage / 잔여 허용량(9종 × 전 함수, 9/9 안전 실패):** `None`, `NaN`, `+inf`, `-inf`, `-0.001`, `True`, `False`, `"10"`, `{}` 입력 시:
  - `counted_usage`는 절대 숫자로 신뢰하지 않고 `max(submitted_cap, reserve) + 5.0` (A: `116.0 s`, P2: `19.0 s`)으로 보수 계상(`reported=False`).
  - `after`는 `PRE`에 `P5_USAGE_NOT_REPORTED`, `P2`에 `P2_USAGE_NOT_REPORTED`로 즉시 중단.
  - `before`는 `R_reported`, `R_start`, `prior_S_L` 중 어느 하나라도 비정상이면 `submit=False, reason="REMAINING_NOT_GIVEN"`.
- **상한 준수 경계(15/15 통과):** `A` 116.0(계속) / 116.001(`CAP_NOT_HONOURED`), 하향 cap 100 → 105.0 / 105.001(`CAP_NOT_HONOURED`), `PRE` 40.0 / 40.001(`P5_CAP_NOT_HONOURED`), `P1` 26.0 / 26.001, `P1b` 15.0 / 15.001, `P2` `cut=True` 4.0 / 4.001 및 `cut=False` 3.0(`P2_F12_CAP_NOT_HONOURED`), `B` 굴림 cap 274 → 279.0 / 279.001.
- **정확한 `capB_min = 274 s` 경계 및 굴림 cap(11/11 통과):**
  - `S_L = 201.0 s` → `capB' = 274 s`, `submit=True, reason="OK"`.
  - `S_L = 201.001 s` → `capB' = 273 s < 274`, `submit=False, reason="B_CAP_BELOW_MIN"`.
  - `A` 사용량 미보고(`None`) 시 116.0 s로 계상되어 `S_L = 201.0 → 274 s OK`, `prior_S_L = 0.01 s` 추가 시 `273 s B_CAP_BELOW_MIN`.
- **허용량 고갈·하드 예산·순서·중복 경계(15/15 통과):**
  - `P1+P1b+P2` 시작 전 `R=499.0` 허용 / `498.999` 거부(`ALLOWANCE`), `prior_S_L=0.001` 거부(`HARD_BUDGET`).
  - `P1` 단독 시작 전 `R=465.0` 허용 / `464.999` 거부, `prior_S_L=19.0` 허용 / `19.001` 거부(`HARD_BUDGET`).
  - `PRE` 전 439.0 / 438.999, `A` 전 399.0 / 398.999, `B(278)` 전 283.0 / 282.999, `B(274)` 전 279.0 / 278.999, 지연 보고(`R_reported=470`이지만 `R_start - sum(cnt) < 439`) 거부(`ALLOWANCE`), 미선언 `P2`(`JOB_NOT_IN_DECLARED_PLAN`), 순서 위반(`OUT_OF_ORDER`), 중복 `A` 원장 항목(`OUT_OF_ORDER`) 모두 안전 실패.
- **50,000회 무작위·적대적 시뮬레이션(IBM 상한 준수 가정 하):** 4개 탐침 집합, 무작위 `prior_S_L`, 지연·하향 `R_reported`, 15% 사용량 미보고(`None`/`NaN`), 상한+허용오차 포화 적대 사용량 포함 → **480 s 초과 0/50,000 (관측 최댓값 480.0 s), 600 s 허용량 초과 0/50,000**.
- **상한 절단 처리 확인:** `s4e_fetch.py`와 `s4g_referee.py`에서 `CUT_BY_CAP`은 `attempt_stop` 이벤트를 기록하고 `outcome="no-conclusion"`으로 종결된다.

### 1.5 IBM 실행 상한 가정 및 비차단 방어깊이 소견 (H4-F1)

1. **IBM 실행 상한 가정 (필수 전제):** 모든 480 s 하드 예산 보장은 IBM Runtime이 제출된 `max_execution_time`을 등록 오차(일반 job 5 s, `P2` 1 s) 이내에서 강제한다는 가정에 의존한다. 단일 job이 이 오차를 초과하면 규칙 U2(`CAP_NOT_HONOURED` / `P5_CAP_NOT_HONOURED` / `P2_F12_CAP_NOT_HONOURED`)가 후속 job 제출을 즉시 차단하지만, 이미 실행 중인 해당 단일 job의 초과 과금은 소프트웨어로 차단할 수 없다.
2. **소견 H4-F1 (Minor — `budget_v42.py` 사후 `submitted_cap` 방어깊이 및 레거시 Chain T 문구 불일치, H4 비차단):**
   - **관측 사실:** `campaign_v4_3.json`의 `hardware_package.fixes[0]`는 *"a submitted cap above the registered cap is refused (`SUBMITTED_CAP_ABOVE_REGISTERED`); the cap-not-honoured test uses `min(submitted, registered) + 5 s`"*를 기재하고 있고 `outcome_table.campaign.no-conclusion`에도 *"submitted cap above the registered cap"*이 포함되어 있다. 그러나 `fix_files_sha256["1"]`이 가리키는 파일은 미등록 레거시 Chain T 파일 `w13_campaign_v4_1/package/tools/budget/budget_hw.py`(v4.3 `USER_PACKAGE/` 밖이며 v4.3 `amendment` 키로 인해 `AmendmentError` 발생)이다.
   - **Chain R (`USER_PACKAGE/protocol42/budget_v42.py`)의 실제 동작:**
     - **제출 전(pre-submission):** 안전함. `budget_v42.before()`는 결코 등록 상한보다 큰 `cap_s`를 반환하지 않으며, `s4d_submit.py:194`(`if cap > int(plan["registered_cap_s"])`), `s3_probe.py:459`, `hwlib.make_sampler:751`(양의 정수 검사)이 제출 전에 차단한다.
     - **사후 직접/적대 호출(post-hoc):** `budget_v42.honoured()`/`after()`/`before()`에 등록 상한(`cap_A = 111`)보다 큰 위조 `submitted_cap = 200`을 직접 전달하면:
       - `honoured(job_A, 200, 150.0)` → `True` (`min(200, 111)+5 = 116`이 아니라 `200+5 = 205`와 비교)
       - `after(R, "A", 200, 150.0)` → `"continue"`, `after(R, "A", 200, 30.0)` → `"continue"` (`SUBMITTED_CAP_ABOVE_REGISTERED` 미반환)
       - `before(R, p1_plan, "B", [..., ("A", 200, 30.0)], ...)` → `submit=True, cap_s=278`
       - 또한 `submitted_cap`에 `valid_number()` 검증이 없어, 비-B job `before(R, p1_plan, "A", [("P1", float("nan"), None), ("PRE", 35, 10.0)], ...)` 호출 시 `S_L = NaN`이 되어 `NaN > 480`이 `False`로 평가되고 `submit=True`를 반환한다(Job B에서는 `math.floor(NaN)`이 `ValueError`로 안전 실패).
     - 부수 메모: 고정 모듈 `w13_campaign_v4_1/protocol/prejob_v41.py:152`를 직접 `remaining_after_s=float("nan")`으로 호출하면 `nan < 399.0`이 `False`가 되어 `START`를 반환하지만, Chain R `s3c_calib.py:208`이 `valid_number(R_rule)`로 사전 정제하고 `independent_evaluate()`와 교차 검증하므로 Chain R 실행 경로에서는 안전하게 거부된다.
   - **H4 판정 근거:** 정상적인 등록 Chain R 절차(`s3_probe.py`, `s3c_calib.py`, `s4d_submit.py`, `hwlib.make_sampler`)에서는 등록 상한을 초과하거나 비유한 `cap_s`가 제출·기록될 수 없고, `MILESTONE_H.md` H4의 모든 기준(허용 경로 상한 합 458 s ≤ 480 s, R5 비용 ≤ 273.128 s ≤ 480 s, 절단 시 결론 없음 및 480 s 내 통제)이 충족되므로 **H4는 MET**로 판정하되, 향후 개정 시 `budget_v42.py`에 `valid_number(submitted_cap)`·`submitted_cap > job["cap_s"]` 거부·`min(submitted_cap, job["cap_s"])` 적용과 `hardware_package.fixes[0]` 문구 정리를 권고한다.

---

## 2. H6 — 분석자 격리 (빈 디렉터리 + Import/Open 폐포 감사 + C3 강제)

### 2.1 허용 목록 및 고정 구성원 SHA-256 검증

- `analyst_allowlist_v4_3.json`: `d865c36b03d4f004667b4c0f0c72d305f110d71262ddb91c45851c6bab561004` — 기대값, `campaign_v4_3.json` `analyst.allowlist_sha256`, `pins` 모두 일치.
- 고정 구성원 6/6 전부 디스크 실측 해시 = `analyst_allowlist_v4_3.json` = `campaign_v4_3.json` `pins` = 등록 의미 블록(`analyst`/`rule`/`kf_g`):

| 파일명 | 원천 경로 | SHA-256 | 일치 |
|:--|:--|:--|:--|
| `analyst.py` | `w10_tools/analyst/analyst.py` | `08e870bb4ed45db521185d19e4e69b1c9ffecfaf544ad7d4c1ef2f69bb74f191` | PASS |
| `rule_s_v3.py` | `w10_tools/analyst/rule_s_v3.py` | `b1f699dd1fc60b7bbaa7f4c7d4dc9dab6710a6f695962893c754b7a385672fc9` | PASS |
| `prereg_rule_s_v3.json` | `w10_tools/analyst/prereg_rule_s_v3.json` | `f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d` | PASS |
| `analyst_view.json` | `w11_campaign_v4/analyst_view.json` | `b9c31ea2ad30e9673778e9db13d4559f3386d9aa0e8225b6fbc03981b8bd859f` | PASS |
| `kfg_v41.py` | `w13_campaign_v4_1/protocol/kfg_v41.py` | `e4ecfae1323be93f14a5a6fd6ff7c09e3f59ed3bb15d6ede5c091351c2dd14f4` | PASS |
| `analyst_v41.py` | `w13_campaign_v4_1/protocol/analyst_v41.py` | `071ae9f79834df9e13ab97980a134a19f7eb40ec31a1725d19842976ab94334c` | PASS |

### 2.2 빈 디렉터리 격리 실행 및 `sys.addaudithook` Import/Open 폐포 감사

각 Job(A, B)마다 깨끗한 빈 디렉터리(`/tmp/v43_eval6_h4h6_analyst/job_{A,B}`)에 위 6개 고정 구성원 + `campaign_v4_3.json` + 합성 `shots_{A,B}.json` **정확히 8개 파일만** 복사하고(봉인 맵 미참조), `python -I -B -X pycache_prefix=/tmp/v43_eval6_h4h6_pyc/job_{A,B}` 환경에서 `sys.addaudithook` 하네스(`import`, `open`, `os.scandir`, `os.listdir`, `subprocess.*`, `os.system`, `socket.*` 전수 기록)로 `analyst_v41.py`를 실행했다. 추가로 하네스 없는 순수 CLI 실행도 병행해 출력 바이트 동일성을 확인했다.

| 항목 | Job A | Job B | 판정 |
|:--|:--|:--|:--|
| 종료 코드 (감사 하네스 / 순수 CLI) | `0` / `0` | `0` / `0` | PASS |
| 출력 파일(`out/decode_*.json`, `out/kfg_*.json`) 유효 및 바이트 동일 | 예 (`complete=True`, `canary_ok=True`, `kf_alarm=False`, `kfg.alarm=False`, KAT 2/2 인증) | 예 (`complete=True`, `canary_ok=True`, `kf_alarm=False`, `kfg.alarm=False`, 표적+복제KAT 12/12 인증) | PASS |
| 생성된 `__pycache__`/`.pyc` (격리 디렉터리 / `pycache_prefix`) | `0` / `0` | `0` / `0` | PASS |
| Import 폐포 (실제 로드 모듈) | stdlib + `numpy` + 격리 허용 모듈(`analyst_v41`, `analyst_pinned_v41`, `kfg_pinned_v41`, `rule_s_v3_pinned`)만; 비허용 **0건** | 동일; 비허용 **0건** | PASS |
| 실패한 추정 import 시도(미로드) | `numpy._distributor_init_local`, `org`, `org.python`, `org.python.core` (stdlib `pickle`/numpy 내부 Jython 확인) | 동일 | PASS |
| 격리 디렉터리 내 open/scandir | 24건 (허용 8개 파일 + `out/decode_A.json`, `out/kfg_A.json`만) | 24건 (허용 8개 파일 + `out/decode_B.json`, `out/kfg_B.json`만) | PASS |
| 빈 `pycache_prefix` 읽기 조회 | 121건 (모두 읽기 전용, 쓰기 0건 — 소스 옆 `.pyc` 미읽기 실증) | 121건 (모두 읽기 전용, 쓰기 0건) | PASS |
| `.venv` 내 open (비-`numpy` 패키지) | 89건 중 비-`numpy` **0건** (`qiskit`/`scipy`/`dmsim` 0건) | 89건 중 비-`numpy` **0건** | PASS |
| 저장소 비-`.venv` 파일 open/scandir | **0건** | **0건** | PASS |
| 봉인/키/`dmsim`/`qiskit`/`USER_PACKAGE` 열기 | **0건** | **0건** | PASS |
| 서브프로세스·네트워크 이벤트 | **0건** | **0건** | PASS |

### 2.3 `USER_PACKAGE/guide/ref/s4f_analyst.py` C3 강제 (`pack`, `run`, `record`) 및 K25/K26 회귀 시험

리허설 임시 작업공간(`/tmp/v43_eval6_h4h6_c3/`, 저장소 외부)에서 `s0_preflight.py --rehearsal`로 동결 `campaign_v4_3.json` 기준 작업공간을 구성한 뒤, 실제 `verified_run.py` 런처를 경유해 `s4f_analyst.py`를 시험했다.

1. **정상 경로:** `prepare`(A, B) → `pack`(A, 정확히 8개 파일 tar) → `run`(A) → `record`(B `out/` 없음, A `out/` 있음) 모두 종료 코드 0 및 `publish/commitments_{A,B}.txt` 정상 생성.
2. **C3 변조 행렬 (14종 × 4명령 = 56/56 전부 거부, 산출물 미생성):**
   - 대상 명령: `pack`, `run`, `record`(로컬 `out/` 없음), `record`(로컬 `out/` 있음)
   - 대상 변조 14종:
     1. 추가 파일(`extra_injected.txt`)
     2. 추가 심볼릭 링크(`sym_extra.txt`)
     3. 허용 목록 파일을 심볼릭 링크로 교체(`analyst_view.json`)
     4. `__pycache__/` 디렉터리 주입
     5. `.pyc` 파일 주입(`analyst.pyc`)
     6. `__pycache__/analyst.cpython-311.pyc` 주입
     7. 허용 목록 `analyst.py` 1줄 변조
     8. 허용 목록 `kfg_v41.py` 1줄 변조
     9. 허용 목록 `analyst_view.json` 1바이트 변조
     10. `campaign_v4_3.json` 1바이트 변조
     11. `shots_A.json` 1바이트 변조
     12. 추가 하위 디렉터리(`sneaky_dir/`)
     13. 특수 파일 FIFO(`pipe_entry`)
     14. 고정 구성원 삭제(`kfg_v41.py` 누락)
   - **결과:** 56/56 전부 `returncode != 0`, `REFUSED` 출력, tar·약속 파일 생성 0건.
3. **V-eval5 K25/K26 및 추가 회귀 (6/6 전부 거부):**
   - `K25_tampered_prepared_cmd_pack` (`operator/analyst_A_prepared.json` 명령 변조 후 `pack`): 거부
   - `K25_tampered_prepared_cmd_run` (`operator/analyst_A_prepared.json` 명령 변조 후 `run`): 거부
   - `K26_extra_file_in_out_record` (`analyst_A/out/extra.json` 주입 후 `record`): 거부
   - `K26_symlink_in_out_record` (`analyst_A/out/decode_A.json` 심볼릭 링크 교체 후 `record`): 거부
   - `prepare_nonempty_refused` (비어있지 않은 `analyst_A/`에 `prepare`): 거부
   - `record_mismatched_pair_refused` (Job A decode + Job B kfg 불일치 쌍 `record`): 거부
4. **`c3_check()` 직접 단위 검증 (6/6 통과):** `verified_run.py` 부팅 가드를 거치지 않고 `s4f_analyst.c3_check()`를 직접 호출해도 정상 디렉터리 0문제, `__pycache__`·`.pyc`·추가 파일·심볼릭 링크·`analyst.py` 변조 모두 탐지함을 확인(이중 방어 실증).

---

## 3. 사후 정리 및 위생 확인

- `/tmp/v43_eval6_h4h6_*` 임시 디렉터리 전부 삭제 확인(`TMP_LEFTOVERS=0`).
- `w15_campaign_v4_3/` 및 `verification/v_eval6_parts/H4H6/` 하위 `__pycache__`/`.pyc`/`.pyo` 0건(`W15_H4H6_PYC=0`), 본 검증 실행 중 저장소 전체에서 신규 생성된 바이트코드 0건(`RECENT_PYC_30MIN=0`).
- `w8`–`w15`, `kf_gap/`, 기존 `verification/` 디렉터리 무변경(대상 파일 SHA-256 재확인 일치).

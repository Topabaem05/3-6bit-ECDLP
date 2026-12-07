# V-eval5 H4 — 하드 예산 재계산 (캠페인 v4.2)

- 검증자: V-eval5 H4. 독립 검증자이지만 생산자와 같은 모델(Claude)의 별도 세션이다. 사람 검증자가 아니다.
- 날짜: 2026-12-08. 시뮬레이션과 산술만 했다. IBM에 아무것도 제출하지 않았고, 자격 증명이나 IBM 계정 호출을 쓰지 않았다.
- 대상 등록: `w14_campaign_v4_2/campaign_v4_2.json`
  - 시작 sha256: `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3`
  - 끝 sha256: 같은 값(작업 중 바뀌지 않음).
- 수치는 모두 등록 파일 하나에서 읽었다. 내 코드는 Fraction으로 정확히 계산한다. 생산자 코드(`protocol42/budget_v42.py`, sha256이 등록 고정값 `a4d6b47e…`와 같음)는 비교와 U1 시험에만 불러왔다.
- 가정 HONOUR: IBM이 max_execution_time을 5 s 안에서 지킨다. 등록의 `budget.worst_totals.assumption`과 같은 가정이며, 이 가정은 공식 문서로 확인하지 않았다.

## 판정

| 기준 | 판정 | 결정 수치 |
|:--|:--|:--|
| H4-a 모든 허용 경로의 상한 합 ≤ 480 s (사전 job, 탐침 포함) | **충족** | 경로 16개(선언 집합 4개 × 모든 앞부분). 최악은 P1→P1b→P2→PRE→A→B, 21+10+3+35+111+278 = **458 s**. 예비 합 469 s. PRE+A+B는 424 s. 허용 오차 5 s를 넣으면 규칙 H가 B 상한을 줄인다. 그래서 최악 실제 사용량은 **480.0 s**다(DFS 110,752개 끝점, 480 s 초과 0건). |
| H-D7 (2) 사전 job을 480 s 안에서 셈 | **충족** | `budget.jobs.PRE.counted_in_480 = true`, `calibration_prejob.outside_campaign = false`, PRE 상한 35 s. v4.1의 30 + 469 = 499 s는 v4.2에서 상한 합 458 s, 계산 사용량 480.0 s가 되었다. |
| H4-b R5 기준·비관 예상 비용 ≤ 480 s | **충족** | 최악 경로: 기준 job당 65.961 s, 기준 PUB당 119.961 s, 비관 job당 138.128 s, 비관 PUB당 **273.128 s**. 등록된 job별 비용 24개를 모두 재현했다(최대 차이 < 1e-4 s). 비관 PUB당 비용은 P1, P1b, PRE, A, B에서 상한 이하다. P2는 설계대로 13.684 s > 3 s다. |
| H4-c 샷당 손익분기 (보고 항목, 1.5 ms 문턱, R5 기록 1.03–1.28 ms) | **충족** | 비관 PUB당 5 s 기준: B 1.6828 ms, A 1.6868 ms, PRE 1.8311 ms, P1 1.6741 ms. 최소 B 상한 274 s에서 B는 **1.6479 ms**이고, 이것은 1.28 ms의 1.287배다. PRE는 v4.1의 1.2207 ms에서 1.8311 ms로 올랐다. 1.28 ms에 PUB당 5 s를 더해도 B는 231.8 s로 274 s 안이다. |
| H4-d 600 s 허용량 대비 최악 합 | **충족** | HONOUR 아래 시도 하나와 창 전체의 최악 사용량은 480.0 s다(600 s 중). 규칙 W에 따라 P1 전에 남은 허용량이 499 s 있어야 한다(P1만 선언하면 465 s). HONOUR 밖 계산: B 상한이 무시되고 A 사용량이 116 s 이하로 보고된 경우에도 시도 합은 498.8 s 이하로 600 s 안이다(480 s는 넘음). |
| H4-e 사용량 미보고 규칙 (U1, 조건 C5) | **충족** (문서 불일치 1건) | 고정 도구를 시험했다. 잘못된 값 10종 × job 6개가 모두 "보고 없음"으로 처리되었다. 계산값은 max(cap, reserve)+5로 P1 26, P1b 15, P2 19, PRE 40, A 116, B 283 s다. PRE는 P5_USAGE_NOT_REPORTED, P2는 P2_USAGE_NOT_REPORTED로 멈춘다. 등록 값이 NaN, 누락, inf이면 거부한다. v4.1 형식은 받는다. 내 규칙 구현과의 결정 불일치는 32,530건 중 0건이다. 음성 대조: 미보고를 상한 그대로(+5 없이) 세면 484 s가 된다. |
| 등록 안 상한 값의 일치 | **충족** (Nit 1건) | budget.caps, budget.jobs, jobs[], constants.v4_2, calibration_prejob.budget가 모두 같다(P1 21, P1b 10, P2 3, PRE 35, A 111, B 278). 다른 값은 `operator_chain.settings.probe_caps_v41.P1 = 20` 하나다. 이것은 v4.1 대체값이고, v4.2에서 `s3_probe.py:66`은 budget 값을 쓴다. 다시 유도한 값: c* = 45/26624 s/샷(1.6902 ms), capA 111, capB 278, capB_min 274. |

**종합:** H4는 가정 잡음·과금 모형 안에서, 가정 HONOUR 아래 **충족**이다(최악 사용량 480.0 s, 상한 합 458 s, 비관 비용 273.1 s). 아래 문제를 함께 기록한다.

## 방법

1. `h4_recompute.py`: 등록 파일만 읽는다.
   - job별 PUB 목록을 1차 블록(`jobs[]`, `calibration_prejob.pubs`, `operator_chain.settings.probe_jobs`)에서 만들고 `budget.jobs` 요약과 대조한다.
   - R5 비용(overhead × sub-job + Σ shots × (rep_delay + duration))을 계산한다.
   - 허용 경로를 모두 늘어놓고 상한 합, 예비 합, 계속 한계 합, 비용을 구한다.
   - 손익분기, caps_rule의 c*·capA·capB·capB_min, 선언 집합별 규칙 W 표, 음성 대조 N1–N3(모두 484 s, 검출력 확인)을 계산한다.
2. `h4_rules_sim.py`: 등록 문장(규칙 U1, U2, H, W)을 보고 규칙을 내가 다시 구현했다.
   - 시도 하나: 모든 job 행동(사용량 {0, 1, cap, cap+tol, cap+5}, 보고 여부, cut, 다른 이유의 중단)을 DFS로 모두 훑는다.
   - 여러 시도가 있는 창: 무작위 창 160,000개를 만든다.
   - 그다음 고정 생산자 도구와 결정을 비교하고, U1/C5 탐침을 돌린다.
3. `h4_extra.py`: HONOUR 밖의 상한(B 상한이 무시되는 경우)과 R5 기록 비율에서의 경로 합을 계산한다.

## 문제 (판정을 뒤집지는 않음)

1. **U1 문장과 고정 도구의 불일치 (P2).**
   - `budget.rules.U1_unreported_usage`는 미보고 사용량을 "cap + 5 s"로 센다고 쓴다.
   - `operator_chain.budget_C5`와 고정 `budget_v42.py`는 max(submitted cap, reserve) + 5를 쓴다.
   - 차이는 P2에서만 생긴다(8 s 대 19 s).
   - 문장 그대로 따르면 반례가 있다. P1이 3 s를 쓰고, P2가 잘리지 않아 실제 14 s를 쓰고 사용량이 보고되지 않아 멈춘다. 같은 창에서 P1만 선언한 새 시도를 끝까지 하면 실제 합이 **482 s**다(무작위 탐색에서는 483 s).
   - 고정 도구로는 위반이 0건이다. 문장을 도구에 맞춰 고쳐야 한다.
2. **한 창 안의 반복 시도.**
   - 제출한 상한의 단순 합은 480 s로 묶이지 않는다. 앞선 시도가 사용량을 거의 0으로 보고하면 무작위 창에서 1,348 s까지 나왔다.
   - 하드 보증은 계산 사용량에 대한 규칙 H다. HONOUR 아래 480 s 이하이고, 무작위 창 160,000개에서 위반이 0건이었다.
   - 이 보증은 운영자가 앞선 시도의 작업공간을 빠짐없이 `--prior-attempt-ws`로 넘겨야 성립한다. 자동으로 찾는 장치는 없다.
3. **창 나이 기준.** `s0_preflight.prior_attempts`는 창 나이를 `submit_time_utc`로 잰다. IBM의 28일 창이 실행·과금 시각으로 센다면, 항목이 대기 시간만큼 일찍 S_L에서 빠진다. 이것은 보수적이지 않은 방향이고, IBM 문서로 확인하지 않았다.
4. **손익분기 여유가 작다.**
   - 최소 B 상한 274 s에서 손익분기는 1.648 ms/샷이다. 이것은 R5 기록 상단 1.28 ms의 1.287배다. R5 기록은 측정값이 아니라 R5 패키지의 계획값이고 출처를 모른다.
   - v4.1의 B 손익분기는 2.19 ms였다.
   - 실제 샷당 비용이 1.648 ms를 넘으면 B가 잘리고 "결론 없음"으로 끝난다. 이때도 예산은 넘지 않는다.
5. **Nit.** `budget.variant.reason`은 묶는 손익분기를 PRE, A, B 중 B의 1.683 ms로 적는다. 필수 탐침 P1은 1.674 ms로 조금 더 낮다. 둘 다 1.5 ms 문턱은 넘는다.
6. **Nit.** `budget.rules.repeat_and_expiry`는 탐침 없는 시도(PRE→A→B, S_L ≤ 45 s)를 언급한다. 그러나 `paths.rule`은 P1을 필수로 두고, `budget_v42.before`는 P1이 없으면 OUT_OF_ORDER를 낸다. 해는 없다(상한 합 424 s).
7. **HONOUR 밖.**
   - B 상한이 무시되고 A 사용량이 116 s 이하로 보고된 경우: B를 자르지 않은 R5 비용은 297.8 s 이하이고, 시도 합은 498.8 s 이하다(480 s 초과, 600 s 미만).
   - A 사용량이 보고되지 않고(U1에 따라 116 s로 세고 계속) P2를 선언하지 않은 경우: 상한이 무시되면 시도 안에서 B를 묶을 근거가 없다.
8. **Nit.** 고정 `prejob_v41.evaluate`는 remaining_after_s가 NaN이면 통과시킨다(NaN < 399가 거짓). +inf 사용량은 P5_CAP_NOT_HONOURED로 처리한다. 체인(`s3c_calib.py`)은 유한하지 않은 R_rule을 None으로 바꾸고, 독립 평가기와 일치를 요구하며, BV.before(A)가 다시 검사한다. 그래서 예산에는 영향이 없다.

## 거부된 도구 호출

없음.

## 파일

- `h4_recompute.py`, `h4_rules_sim.py`, `h4_extra.py`: 내 코드.
- `out/h4_recompute.json`, `out/h4_rules_sim.json`, `out/h4_extra.json`: 전체 결과.
- `out_*.log`: 실행 출력.
- `results.json`: 판정 요약.
- `COMMANDS.md`: 실행 명령.

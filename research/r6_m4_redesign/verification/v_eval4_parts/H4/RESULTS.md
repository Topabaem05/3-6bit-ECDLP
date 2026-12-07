# V-eval4 파트 H4 — 하드 예산 (campaign v4.1) 독립 검증 결과

- 날짜: 2026-12-07. 시뮬레이션과 산술만 했다. IBM에는 아무것도 보내지 않았다. 자격 증명과 봉인 파일은 쓰지 않았다.
- 대상 등록: `w13_campaign_v4_1/campaign_v4_1.json`
  - 시작 sha256 `ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487` (18:57:15 +0900)
  - 끝 sha256 `ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487` (19:04:17 +0900). 검증 중 바뀌지 않았다.
- 기준(MILESTONE_H H4): 허용된 모든 경로에서 job별 max_execution_time의 합이 480 s 이하다. R5 기준·비관 모형의 예상 비용도 480 s 이하다(SPEC_v4 §4: 각 job의 예상 비용은 그 job의 cap 이하). 상한에 걸려 끊긴 job은 "결론 없음"으로 끝난다.

## 판정: **충족 (MET)**

결정 수치:
- 허용 경로는 `A`와 `A→B` 두 개다(두 번째 시도와 프로브는 등록되지 않음). cap 합은 133 s와 **469 s**다. 최악 경로의 여유는 11 s다.
- R5 예상 비용의 최댓값(경로 A→B, 비관·PUB마다)은 **212.008 s**다. 이 값은 480 s와 cap 합 469 s보다 작다. job별 예상 비용은 4가지 변형 모두 cap 이하다(비관·PUB마다 비용/cap: A 0.453, B 0.452).
- 롤링 cap: U_A > 138 s이면 B를 내지 않는다. 그렇지 않으면 cap_B' = min(336, floor(475 − U_A))다. 최악 합은 **474 s**(U_A = 138 s)다. B가 허용 오차 5 s만큼 넘어도 479 s다.
- 끊긴 job: 등록 결과표에 "job cut by max_execution_time → no-conclusion"이 있다. 고정된 referee 코드에 불완전 job을 넣으면 Job A는 STOP, Job B는 INVALID가 된다. 사전 job은 DO_NOT_START가 된다.
- 보정 사전 job(PRE)은 H-D6에 따라 캠페인 밖이다. 480 s가 아니라 600 s 허용량에 센다. 아래에 따로 보고한다.

## 1. 방법

| 스크립트 | 내용 | 생산자 코드 |
|:--|:--|:--|
| `h4_budget.py` | 등록 파일만 읽는다(sha256 검사). job 그래프(`after`)에서 경로를 직접 만들고 등록 `paths`와 대조한다. cap 합, R5 비용(기준/비관 × job마다/PUB마다), caps 규칙과 c*, 손익분기, 롤링 cap(U_A를 0–200 s, 1 ms 간격으로), 사전 job, 600 s 허용량을 계산한다. 정확한 유리수 산술(`fractions`)을 쓴다. | 없음 |
| `h4_duration.py` | 자체 OpenQASM 3 줄 파서와 ASAP 스케줄러로 회로 길이를 다시 추정한다(SPEC §6 시간값). 보고용 교차 확인이다. 표적·KAT는 역할별 최솟값·최댓값만 적는다. | 없음 |
| `h4_compare.py` | 생산자 출력(`protocol/out/p6_budget.json`), 고정 `w10_tools/budget/budget.py`, 패키지 `budget_hw.py`, `prejob_v41.evaluate`, 고정 `referee.py`의 gate/validity와 비교한다. 생산자 코드는 등록 핀과 sha256이 같은지 확인한 뒤 원위치에서 import했다. 바이트코드 쓰기를 껐다(`-B`). | 비교용만 |
| `h4_results.py` | 종합, rev 1과 job 목록 비교, 끝 해시 | 없음 |

R5 모형(SPEC §6, 가정): 사용량 = sub-job 수 × 오버헤드 + Σ 샷 × (rep_delay + 회로 길이). 기준 2 s / 250 µs, 비관 5 s / 500 µs다. 회로 길이는 H-direct·KAT·KF 42.7 / 86.2 µs, CAL 10.0 / 29.2 µs다(등록값).

## 2. 경로와 cap 합 (판정 핵심)

| 경로 | job cap | cap 합 | ≤ 480 s |
|:--|:--|--:|:--:|
| A | 133 | 133 s | 예 |
| A → B | 133 + 336 | **469 s** | 예 (여유 11 s) |

- 그래프에서 만든 경로 = 등록 `paths`의 모든 접두 경로. `second_attempt.registered = false`, `probes.registered = false`, 사전 job은 `jobs`에 없고 `outside_campaign = true`다.
- v4.1의 job 목록(이름, cap, PUB ID·역할·샷, 순서, `after`)은 rev 1(sha256 6763d569…)과 같다. 예산 블록의 limit, 모형, 회로 길이, c*도 같다. v4.1은 A와 B에 PUB와 샷을 더하지 않았다(KF-G와 PUB 순서 무작위화는 QPU 0 s).
- caps 규칙: c* = (470 − 5 × 24) / 159,744 s = 350/159,744 s = **2.191005608974 ms**(등록값 2.191005608974359와 같음). cap_j = floor(5 n_j + shots_j c*)는 A 133, B 336으로 등록값과 같다.

## 3. R5 예상 비용 (s)

| job | 샷 | PUB | 기준·job | 기준·PUB | 비관·job | 비관·PUB | cap | 비관·PUB / cap |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|
| A | 45,056 | 7 | 14.518 | 26.518 | 30.244 | 60.244 | 133 | 0.453 |
| B | 114,688 | 17 | 35.301 | 67.301 | 71.763 | 151.763 | 336 | 0.452 |

| 경로 | 기준·job | 기준·PUB | 비관·job | 비관·PUB | ≤ 480 s | ≤ cap 합 |
|:--|--:|--:|--:|--:|:--:|:--:|
| A | 14.518 | 26.518 | 30.244 | 60.244 | 예 | 예 |
| A → B | 49.819 | 93.819 | 102.008 | **212.008** | 예 | 예 |

생산자 값(`p6_budget.json`, 등록 `budget.v4_1_caps.paths`)과 1 ms 안에서 같다(생산자는 소수 셋째 자리로 반올림). 고정 `budget.py`의 값과는 1e-9 s 안에서 같다.

## 4. 샷당 손익분기 (함께 보고)

정의: 오버헤드 + 샷 × c = cap이 되는 샷당 비용 c. 실제 샷당 비용이 이 값을 넘으면 그 job은 max_execution_time에 끊긴다(결론 없음, 예산은 지켜짐).

| 오버헤드 구조 | Job A | Job B | 묶는 값 | 경로 A→B가 480 s에 닿는 값(cap 없을 때) |
|:--|--:|--:|--:|--:|
| 2 s / job | 2.9075 | 2.9122 | 2.9075 (A) | 2.9798 |
| 5 s / job | 2.8409 | 2.8861 | 2.8409 (A) | 2.9422 |
| 2 s / PUB | 2.6412 | 2.6332 | 2.6332 (B) | 2.7043 |
| 5 s / PUB | **2.1751** | 2.1885 | **2.1751 (A)** | 2.2536 |
| 오버헤드 포함 단가(오버헤드 0) | 2.9519 | 2.9297 | 2.9297 (B) | — |

(단위 ms/샷.) R5 모형의 샷당 비용은 H-direct 기준 0.2927 ms, 비관 0.5862 ms다(CAL 0.26 / 0.5292 ms). 비관·PUB마다 모형에서 cap에 닿으려면 샷당 비용이 A 3.88배, B 3.76배가 되어야 한다. R5 기록값 1.03–1.28 ms/샷(출처 미상, `r5_context/RESULTS.md` §2)에서는 4가지 오버헤드 구조 모두 A와 B가 끊기지 않는다(최대: B 1.28 ms + 5 s/PUB = 231.8 s ≤ 336 s).

- 등록 `c_star_ms` 2.1910은 floor 전 값이다. floor 뒤 실제로 묶는 값은 Job A의 2.1751 ms다(0.0159 ms 낮다). 문구 문제이고 판정과는 무관하다.

## 5. 롤링 cap과 "끊김 = 결론 없음"

- 등록 문장: B 전에 cap_B' = min(cap_B, floor(480 − U_A − 5)). U_A > cap_A + 5 = 138 s이면 B를 내지 않는다(결론 없음).
- U_A를 0–200 s(1 ms 간격)로 훑었다. 최악 합 U_A + cap_B'는 **474 s**(U_A = 138 s)다. B가 5 s 허용 오차만큼 넘어도 479 s ≤ 480 s다.
- 고정 `budget.next_job_cap`(U_A 10개 값)은 내 문장 계산과 같다. 안내서 체인 R(`guide/ref/s4g_referee.py`)은 이 함수와 "U_A > cap_A + 5 → B 미제출" 규칙을 쓰고, `s4d_submit.py`는 등록 cap보다 큰 cap 제출을 거부한다(코드 읽기로 확인).
- 끊긴 job: 등록 결과표의 no-conclusion 목록에 "job cut by max_execution_time"이 있다. per-target은 NOT_ANALYZED(job not run, cut or invalid)다. 고정 `referee.gate_decision`에 불완전 job(`complete = false`, KAT 2개 PASS)을 넣으면 STOP(INCOMPLETE_OR_MALFORMED_JOB)이 된다. `job_b_validity`는 INVALID가 된다. 대조(완전한 job)는 RUN_B / VALID다.

## 6. 보정 사전 job (캠페인 밖, 따로 보고)

PUB 4개(KF0, CALZ, CALT, CALZXT) × 2,048샷 = 8,192샷, cap 30 s, 초과 허용 5 s.

| 모형 | PUB마다 합 | job마다 | 비/cap (PUB마다) |
|:--|--:|--:|--:|
| 기준 | 10.197 s | 4.197 s | 0.340 |
| 비관 | **24.452 s** | 9.452 s | 0.815 |
| 비관, 네 PUB 모두 H-direct 길이로 둔 상한 | 24.802 s | — | 0.827 |

- 사전 job PUB의 역할 "prejob"에는 등록된 회로 길이가 없다. 등록 비용은 KF0 = H-direct, CAL* = CAL 길이로 계산했다. 내 ASAP 추정이 이를 뒷받침한다: KF0 42.344 µs(KF와 같음, CZ 330), CALZ/CALT/CALZXT 9.86–9.98 µs(CALA–CALD 9.98 µs). 등록 사전 job 비용(PUB별, 합계)은 내 값과 1e-6 s 안에서 같다.
- 손익분기(ms/샷): 2 s/job 3.418, 5 s/job 3.052, 2 s/PUB 2.686, **5 s/PUB 1.221**, 오버헤드 포함 단가 3.662.
- 600 s 허용량: 사전 job 전 필요량 30 + 469 + 10 = **509 s**(등록값과 같음). 등록 목록의 프로브 항목(43.7 s)을 더하면 552.7 s다. 두 값 모두 600 s 이하다. Job A 전 필요량은 469 + 10 = 479 s다. 모두 cap을 지킬 때 최악 합 PRE + A + B = 35 + 474 = **509 s**(B 허용 오차 포함 514 s) ≤ 600 s다.
- 만약 사전 job을 480 s 예산에 넣으면 최악 cap 합은 30 + 469 = **499 s > 480 s**다. 따라서 H4 충족은 H-D6의 회계(사전 job은 캠페인 밖, 600 s 허용량 안)에 기댄다. 등록 파일(`calibration_prejob.budget.counted`)이 이 회계를 명시한다.
- 고정 `prejob_v41.evaluate`에 합성 export를 넣어 확인했다: 깨끗한 export와 사용량 24.45 s / 35.0 s → START. 35.01 s → DO_NOT_START(P5_CAP_NOT_HONOURED). 남은 허용량 478.9 s → P5_USAGE_WINDOW. 사용량 미보고 → P5_USAGE_NOT_REPORTED. KF0 샷 절반(끊긴 job) → P0_SHOTS_MISMATCH.

## 7. 발견 사항 (H4 판정은 바꾸지 않음)

1. **사전 job의 손익분기가 R5 기록 범위 안에 있다.** 비관 5 s/PUB 오버헤드에서 1.221 ms/샷이다. 이것은 1.03–1.28 ms 범위 안이다. H-D6은 F-C를 기각할 때 손익분기 1.24 ms가 이 범위와 겹친다는 이유를 들었다. 같은 기준을 쓰면 사전 job의 cap 30 s도 빠듯하다. 1.28 ms/샷 + 5 s/PUB이면 사전 job은 30.49 s로 cap을 넘어 끊기고 DO_NOT_START가 된다. 안전한 실패(캠페인 없음, 초과 지출 없음)이지만 실행 가능성이 떨어진다. 예: cap 35 s이면 손익분기는 1.831 ms이고, 허용량 필요량은 514 s(≤ 600 s)가 된다(제안일 뿐, 등록을 바꾸지 않았다).
2. **패키지 강화 예산 도구가 동결된 v4.1 등록을 거부한다.** `package/tools/budget/budget_hw.py`(수정 1의 파일, `hardware_package.fix_files_sha256`에 고정)는 v4.1 등록에서 `AmendmentError: unknown key(s) in amendment: ['decision', 'fragment', 'items']`를 낸다. 원인: 동결 단계(`freeze/f3_freeze.py`)가 amendment 블록에 이 키 3개를 더했는데, 패키지 스키마(`tools/common/amendment.py`의 `_TOP`)는 이 키를 모른다. protocol 파트는 이 키가 없는 조각에서만 "amendment_config() → None"을 시험했다. 결과는 닫힌 쪽 실패이므로 초과 지출은 없다. 등록 운영 체인 R(`s4d_submit` + `s4g_referee` + 고정 `budget.py`)은 이 함수를 부르지 않고 등록 문장을 그대로 구현한다. 키 3개만 뺀 진단용 사본(`out/diag/`, 등록 아님, sha256 ca4d98ce…)에서는 이 도구의 예산 논리가 맞다: 641개 U_A 점에서 문장 cap보다 큰 cap 0건, 문장보다 적은 STOP 0건, 최악 U_A + cap_B 474 s, 수정 1 사례(등록보다 큰 제출 cap → STOP, 제출 cap 100 s에 106 s 사용 → STOP, 104 s → 진행) 정상. `package/tools/referee/referee_hw.py`도 `amendment_config`를 부른다(여기서 실행하지 않음). 체인 T나 budget_hw를 쓸 계획이면 하드웨어 전에 고쳐야 한다(H8·패키지 파트 확인 권고).
3. **c* 문구**: 등록 `c_star_ms` 2.191은 floor 전 값이다. 실제로 묶는 손익분기는 2.175 ms(Job A)다.
4. **허용량의 사각 구간**: "사전 job 전 남은 양 ≥ 509 s" 규칙은 사전 job의 5 s 초과 허용을 넣지 않았다. 남은 양이 509–514 s일 때 사전 job이 35 s까지 쓰면 479 s 미만이 남아 Job A 전 규칙이 캠페인을 멈춘다(안전한 쪽).
5. **프로브 문구**: `calibration_prejob.timing`은 "after the probes"라고 하고 `budget.allowance_600s`는 프로브 P1/P1b/P2(43.7 s)를 센다. 그러나 `probes.registered = false`다. 허용량 계산에서는 보수적일 뿐이다.
6. 내 ASAP 추정에서 표적 회로 길이 최댓값은 42.716 µs로 등록값 42.7 µs보다 0.016 µs 길다(Job B에서 약 1.3 ms). 무시할 수 있다. 비관 길이 86.2 µs는 K-slow ASAP 값(최대 61.9 µs)보다 넉넉하다.
7. 하드 cap은 플랫폼이 max_execution_time을 지킨다는 가정에 기댄다(등록 가정, rev 1과 같음). "cap 미준수" 규칙은 다음 job만 막는다.

## 8. 생산자와의 비교 요약

| 항목 | 결과 |
|:--|:--|
| `p6_budget.json`(sha256 = design_screens 핀) | 모든 값 1 ms 안에서 같음, hard_budget_ok 둘 다 true |
| 고정 `budget.py`: 경로, 최악 cap 합, job·경로 비용, 손익분기 | 같음(비용 1e-9 s, 손익분기는 내 반올림 1e-6 ms 안) |
| 고정 `budget.next_job_cap` | 등록 문장과 같음 |
| `budget_hw.py` on 동결 v4.1 | **실행 안 됨(AmendmentError)** — 발견 사항 2 |
| `budget_hw.py` on 진단용 사본 | 등록 문장보다 느슨한 경우 0건 |
| `prejob_v41.evaluate` | 6개 합성 사례 모두 예상대로 |
| 고정 referee gate / validity | 끊긴 job → STOP / INVALID, 대조 → RUN_B / VALID |
| 이전 검증(v_eval3_parts/H2_H4, rev 1) | job 비용·손익분기·회로 길이가 같다(rev 1과 v4.1의 job 목록이 같으므로) |

## 9. 산출물

- `results.json` (판정, 결정 수치, 발견 사항, 모든 검사), `out/h4_budget.json`, `out/h4_duration.json`, `out/h4_compare.json`, `out/diag/DIAGNOSTIC_NOT_A_REGISTRATION_v4_1_amendment_schema_reduced.json`(진단용, 등록 아님)
- `logs/` (시작·끝 해시, 단계별 로그), `COMMANDS.md`
- 독립 검사 31/31 참. 비교 검사 25개 중 24개 참(거짓 1개 = 발견 사항 2).
- 이 결과는 R5 가정 모형 안의 산술이다. 실제 IBM 과금과 sub-job 분할 규칙은 확인하지 않았다.

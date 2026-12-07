# V-eval6 독립 검증 보고서 — H3 (끝에서 끝까지 성능) 및 H5 (거짓 인증 통제)

- **검증 대상(읽기 전용 동결본):**
  - 동결 등록: [`campaign_v4_3.json`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/campaign_v4_3.json) (`sha256: 668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48`)
  - 단일 사용자 패키지: [`USER_PACKAGE/`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/USER_PACKAGE/) (`rule_v42_extras.py` v3 `19da1351…`, `referee_v42.py` `adea84c2…`, `s3_probe.py` `3ad98705…`, `s4a_layout.py` `bbb1723c…`)
  - 이론 보충 문서: [`THEOREM_v4_3.md`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/theory/THEOREM_v4_3.md) (`sha256: 3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0`)
  - 마일스톤 기준: [`MILESTONE_H.md`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/MILESTONE_H.md) (H3, H5) 및 [`SPEC.md`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/SPEC.md) §6·§8
- **검증일:** 2026-12-08
- **작업 디렉터리:** [`verification/v_eval6_parts/H3H5/`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H3H5/)
- **규칙 준수:** 시뮬레이션 전용(IBM 접속·자격 증명 읽기·제출·git 실행 없음), `referee_sealed/` 디렉터리 미열람(회로는 `w8_hdirect/compile_hdirect.py` 및 `kf_build.py`에서 키별로 직접 컴파일하고 탐침·사전 job·CAL은 고정 QASM에서 직접 파싱), `w8`–`w15`·기존 `verification/*`·`kf_gap/` 미수정, 모든 Python 실행 `-I -B` + `PYTHONDONTWRITEBYTECODE=1` + 2스레드 제한, 저장소 내 새 `__pycache__`/`.pyc` 0건.
- **적용 범위 주의:** 모든 잡음 수치는 SPEC §6·§8의 **가정 잡음 모형**(ibm_kingston 근사 가산형 모형) 안의 결과이며, 하드웨어 실행 성공이나 실제 장치의 `(C_τ)`·`(H_σ)` 성립을 보장하지 않는다.

---

## 0. 최종 판정 요약

| 기준 | 최종 판정 | 핵심 검증 근거 |
|:--|:--|:--|
| **H3 (끝에서 끝까지 성능)** | **MET** | 동결 `campaign_v4_3.json` 기준 전체 절차 90,000 캠페인(9시나리오 × 10,000회, 전 PUB 행 순서 시뮬레이션)에서 **`K-median` 1.0000 (≥ 0.99)**, **`K-layered` 1.0000 (≥ 0.95)**, **`K-median ×1.5` 0.9999 (≥ 0.90)**. 90,000 캠페인 전체 거짓 인증 **0건**(보고 0 / 원시 표적 0 / 원시 KAT 0 / KF 0). F8 12개 문턱 독립 재보정 100% 일치, `sim_corner_slow` 정확 합집합 상한 **0.009098 ≤ 0.01** (10만회 MC 0.00796), 영역 밖 검출력 `e_ro=0.070` **0.99998**, `p_reset_fail=0.10` **1.00000**. |
| **H5 (거짓 인증 통제)** | **MET** | `(C_τ)`·`(INT)` 아래 키당 분석 상한 **`max(α2, 9·α1) = 9.0 × 10⁻⁷ ≤ 10⁻⁶`**, 캠페인 상한 **`9.0 × 10⁻⁶`**, 막기 단조성 및 무작위화 상한 **`2/10!`** 독립 3중 확인(`0` 위반). 4대 귀무 계열 총 **418,000표**(각 계열 ≥ 100,000표)에서 거짓 인증 **0건**(전체 95% 단측 Clopper-Pearson 상한 **`7.17 × 10⁻⁶`**), KF 잡음 귀무 118,000표에서 Rule S 인증 **0건** 및 KF-G 경보 **0건**. `rule_v42_extras.py` v3 및 `referee_v42.unseal` 예외 주입 시험에서 모든 `Exception`이 표적 판정을 바꾸지 않고 **`p = NOT COMPUTED`**로 닫힘 확인. |

---

## 1. 독립 정확 법칙 구축, F8 재보정 및 `s4a_layout` 점검 (`v1_laws_and_f8.py`)

### 1.1 독립 1큐비트 Kraus 추적기 및 5큐비트 정확 법칙 교차 검증

- 1큐비트 탐침(`PRB_ALIGN`, `PRB_PAT`, `PRB_PATC`)과 보정·카나리아(`CALZ`, `CALT`, `CALA`–`CALD`)에 대해 `dmsim.py`와 완전히 독립된 2×2 명시적 Kraus 연산자 분기 밀도행렬 추적기(`Exact1QKraus`: 진폭감쇠 + 순수위상감쇠 합성 Kraus, 균일 파울리 탈분극, 비대칭/대칭 판독 오류, 조건부 `X` 리셋 실패율 `p_reset_fail`, 초기 오류 `p_init`)를 새로 구현했다.
- **교차 검증 결과:** 13개 잡음 환경(SPEC 9개 + 4개 모서리 `sim_corner`, `sim_corner_slow`, `ctrl_corner`, `ctrl_corner_slow`) × 9개 1큐비트 회로 = **117개 정확 법칙**에서 `Exact1QKraus` 대 `dmsim.BranchDM` 최대 절대 차이 = **`2.998 × 10⁻¹⁵`**.
- **5큐비트 회로:** `referee_sealed/`를 전혀 열지 않고 `w8_hdirect/compile_hdirect.py`로 키 `d = 1..10`(`Q = [d]G`)을 직접 컴파일(10개 모두 무잡음 이상 Fejér 법칙과 `TVD < 10⁻¹²`), `kf_build.build_kf()`로 납품 `KF`(명제 A1과 `TVD = 5.66 × 10⁻¹⁶`)와 `KF0`(`KF0.qasm`과 연산 목록 비트-동일 확인)를 구성해 SPEC 9개 설정의 정확 법칙을 [`out/laws_independent.npz`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H3H5/out/laws_independent.npz)에 저장했다(`CALZXT` 대 `CALZ` 가산형 모형 최대 차이 `1.11 × 10⁻¹⁶`).

### 1.2 F8 통계량 구현 교차 확인 및 정확 합성곱(`conv_power`) 재보정

- 고정 [`s3_probe.py`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/USER_PACKAGE/guide/ref/s3_probe.py)의 `probe_constants(campaign)`가 동결 `campaign_v4_3.json`의 `operator_chain.probe_rules`에서 12개 정수 문턱과 샷 수(`512`, `1024`), 패턴을 그대로 읽음을 확인했다.
- **500회 무작위 표본 교차 검증:** 독립 벡터화 F8 계수기 대 `s3_probe.f8_counts` 불일치 **`0 / 500`**, 고정 `analyst.cal_check` 불일치 **`0 / 500`**.
- **독립 정확 합성곱 거듭제곱(`conv_power`) 재보정 (`α_total = 0.01`, 통계량당 `α_each = 0.01 / 6`):**
  - `F8_do_not_start_counts`: `{'first_1': 41, 'first_0': 73, 'pooled_0': 583, 'pooled_1': 659, 'fresh_0': 303, 'fresh_1': 357}` — 동결 등록과 **6/6 정확 일치**.
  - `F8_other_placement_counts`: `{'first_1': 28, 'first_0': 48, 'pooled_0': 381, 'pooled_1': 442, 'fresh_0': 202, 'fresh_1': 250}` — 동결 등록과 **6/6 정확 일치**.

### 1.3 F8 모서리 오차 중단 확률 및 영역 밖 검출력 (정확 합집합 상한 + 100,000회 결합 MC)

| 시나리오 | 영역 구분 | 정확 합집합 상한 `P(DNS)` | 10만회 MC `P(DNS)` [95% CP 양측] | 정확 합집합 상한 `P(ADV)` | 10만회 MC `P(ADV)` |
|:--|:--|--:|:--|--:|--:|
| `K-good` (`e_ro=0.010`) | 영역 안 | `2.34 × 10⁻²⁴` | **0.00000** [0, 3.69e-5] | `3.56 × 10⁻¹³` | 0.00000 |
| `K-median` (`e_ro=0.015`) | 영역 안 | `4.36 × 10⁻¹⁸` | **0.00000** [0, 3.69e-5] | `3.58 × 10⁻⁹` | 0.00000 |
| `K-layered` (`e_ro=0.015`) | 영역 안 | `4.36 × 10⁻¹⁸` | **0.00000** [0, 3.69e-5] | `3.58 × 10⁻⁹` | 0.00000 |
| `K-slow` (`e_ro=0.015`, 느림) | 영역 안 | `4.36 × 10⁻¹⁸` | **0.00000** [0, 3.69e-5] | `3.58 × 10⁻⁹` | 0.00000 |
| `K-median-x1.5` (`e_ro=0.0225`) | 영역 안 | `3.02 × 10⁻¹²` | **0.00000** [0, 3.69e-5] | `1.36 × 10⁻⁵` | 0.00001 |
| `K-mcm3` (`e_ro=0.030`) | 영역 안 | `1.07 × 10⁻⁸` | **0.00000** [0, 3.69e-5] | `0.002623` | 0.00277 |
| `ctrl_corner_slow` (`e_ro=0.03, x1.5, 느림`) | 통제 모서리 | `1.25 × 10⁻⁸` | **0.00000** [0, 3.69e-5] | **`0.008344`** (≤ 0.01) | **0.00691** |
| `K-mcm5` (`e_ro=0.050`) | sim 영역 안* | `0.003210` | **0.00322** [0.00288, 0.00359] | `1.000000` | 1.00000 |
| `sim_corner` (`e_ro=0.05, 176.6/90.6 µs`) | 영역 모서리 | `0.003476` | **0.00326** [0.00292, 0.00363] | `1.000000` | 1.00000 |
| **`sim_corner_slow`** (`e_ro=0.05, 느림`) | **최악 모서리** | **`0.009098`** (≤ 0.01) | **0.00796** [0.00742, 0.00853] | `1.000000` | 1.00000 |
| `K-median` + `e_ro = 0.060` | 영역 밖 | `1.000000` | **0.64602** [0.64305, 0.64898] | `1.000000` | 1.00000 |
| `K-median` + `e_ro = 0.065` | 영역 밖 | `1.000000` | **0.98921** [0.98855, 0.98984] | `1.000000` | 1.00000 |
| **`K-median` + `e_ro = 0.070`** | **영역 밖** | `1.000000` | **0.99998** [0.99993, 1.00000] | `1.000000` | 1.00000 |
| `K-median` + `e_ro = 0.080` | 영역 밖 | `1.000000` | **1.00000** [0.99996, 1.00000] | `1.000000` | 1.00000 |
| `K-median` + `p_reset_fail = 0.08` | 영역 밖 | `0.947693` | **0.94752** [0.94612, 0.94889] | `1.000000` | 1.00000 |
| **`K-median` + `p_reset_fail = 0.10`** | **영역 밖** | `1.000000` | **1.00000** [0.99996, 1.00000] | `1.000000` | 1.00000 |
| `K-median` 비대칭 `e01=0.015, e10=0.080` | 영역 밖 | `1.000000` | **0.99988** [0.99979, 0.99994] | `1.000000` | 1.00000 |
| `K-median` 비대칭 `e01=0.080, e10=0.015` | 영역 밖 | `1.000000` | **1.00000** [0.99996, 1.00000] | `1.000000` | 1.00000 |
| `K-median` + `p_init = 0.10` | 영역 밖 | `1.000000` | **1.00000** [0.99996, 1.00000] | `1.000000` | 1.00000 |

### 1.4 `s4a_layout` / `hwlib.score_layout` 시뮬레이션 영역 검사 (`T1 ≥ 176.6 µs, T2 ≥ 90.6 µs`)

- `K-good`, `K-median`, `K-layered`, `K-slow`, `K-mcm3`, **`K-median-x1.5`**(`T1=176.67 µs ≥ 176.6`, `T2=90.67 µs ≥ 90.6`, `sx=3.75e-4 ≤ 3.75e-4`, `cz=3.0e-3 ≤ 3.35e-3`, `ro=2.25e-2 ≤ 3.0e-2`): **`ok = True`, `inside_simulated_region = True` → 통과**.
- `K-mcm5`: `inside_simulated_region = True`이나 `control readout 0.05 > 0.03`으로 배치 통제 필터 `ok = False`.
- `K-median-x2`: `ok = True`이나 CZ(`4.0e-3 > 3.35e-3`), T1(`132.5 < 176.6`), T2(`68.0 < 90.6`), sx(`5.0e-4 > 3.75e-4`)로 **`inside_simulated_region = False`** → P1 이전 차단.
- `K-median-x2.5`: `ok = False`(`ro=0.0375 > 0.03`) 및 **`inside_simulated_region = False`**(CZ `5.0e-3`, T1 `106.0`, T2 `54.4`, sx `6.25e-4`) → P1 이전 차단.

---

## 2. H3 — 전체 등록 절차 끝에서 끝까지 OC 검증 (`v2_h3_full_oc.py`)

### 2.1 시뮬레이션 구성 및 검증

- **전 단계 구현:** 배치 검사(`s4a_layout`) → **P1 탐침**(F5 행 정렬, F6/F6b 순서 가드, F7 최빈 셀, F8 6개 정확 정수 계수) → **PRE 사전 job**(`KF0`/`CALZ`/`CALT`/`CALZXT` 각 2,048샷, P1 최빈 셀, P2 `S_leak > 92`, P3 `S_q0 > 193`, P4 `S_q1 > 192`) → **Job A 관문**(KAT 2·3, 납품 KF, `CALA`–`CALD`, 전 7개 PUB 순서 가드, Rule S v3, KF-G `α_KF=1e-3`) → **Job B 표적**(표적 10개 + 복제 KAT 2개 + KF 복제 + `CALA`–`CALD`, 비표적/표적 순서 가드, 엄격 복제 규칙, KF-G 복제, 매 Job B마다 `pub_order_v41` HMAC-SHA256 Fisher-Yates 유도·검증) → **v4.3 심판**(`dup_key_block` + `target_statuses_v42` + 정확 순열 `p`-값).
- **진짜 행 순서 표본기 (`row_sampler.c` → `out/librow_sampler.so`):** Vose alias + `xoshiro256++`로 모든 PUB의 개별 샷을 실제 행 순서로 생성해 `t mod 8 < 2` 분할과 `order_guard(z=8.0, frac=0.01)`를 수행. Python `analyst.order_guard` + `rule_s_v3.counts_from_cells`와 **500회 비트-동일 교차 검증(`0` 불일치)** 및 1,000,000샷 적합도 검정(`χ² = 271.68, df = 255, p = 0.2258`) 통과.

### 2.2 전체 9개 시나리오 끝에서 끝까지 OC 결과 (시나리오당 10,000 캠페인, 총 90,000 캠페인)

| 시나리오 | 목표 | `s4a_layout` (`ok` / `sim_reg`) | `P(성공)` (배치 차단 제외) [Wilson 95%] | `P(성공)` (`sim_region` 차단 포함) | `P(성공)` (전체 배치 차단 포함) | P1 DNS / ADV | PRE DNS | 관문 A STOP | Job B 무효 | 부분 | 거짓 인증 (보고 / 원시표적) | 최소 정답 쌍 여유 | 최대 오답 `log E` | 최대 `log E_KFG` | 판정 |
|:--|:--|:--:|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--|
| **`K-median`** | **≥ 0.99** | O / O | **1.0000** [0.9996, 1.0000] | **1.0000** | **1.0000** | 0 / 0 | 0 | 0 | 0 | 0 | **0 / 0** | +114.79 | −29.25 | −20.18 | **MET** |
| **`K-layered`** | **≥ 0.95** | O / O | **1.0000** [0.9996, 1.0000] | **1.0000** | **1.0000** | 0 / 0 | 0 | 0 | 0 | 0 | **0 / 0** | +36.49 | −19.00 | −21.87 | **MET** |
| **`K-median-x1.5`** | **≥ 0.90** | O / O | **0.9999** [0.9994, 1.0000] | **0.9999** | **0.9999** | 0 / 0 | 0 | 0 | 0 | 1 | **0 / 0** | −1.81 | −11.87 | −17.27 | **MET** |
| `K-good` | 보고 | O / O | **1.0000** [0.9996, 1.0000] | 1.0000 | 1.0000 | 0 / 0 | 0 | 0 | 0 | 0 | **0 / 0** | +415.27 | −54.83 | −24.03 | 보고 |
| `K-slow` | 보고 | O / O | **1.0000** [0.9996, 1.0000] | 1.0000 | 1.0000 | 0 / 0 | 0 | 0 | 0 | 0 | **0 / 0** | +59.76 | −21.31 | −21.08 | 보고 |
| `K-mcm3` | 보고 | O / O | **1.0000** [0.9996, 1.0000] | 1.0000 | 1.0000 | 0 / 24 | 0 | 0 | 0 | 0 | **0 / 0** | +86.68 | −26.07 | −21.76 | 보고 |
| `K-mcm5` | 보고 | X* / O | **0.9954** [0.9939, 0.9965] | 0.9954 | 0.0000* | 46 / 10,000 | 0 | 0 | 0 | 0 | **0 / 0** | +44.14 | −20.47 | −20.39 | 보고 |
| **`K-median-x2`** | 보고 | O / **X** | **0.0000** [0.0000, 0.0004] | **0.0000** (전건 사전차단) | **0.0000** | 0 / 35 | 0 | 9,762 | 232 | 6 | **0 / 0** | −17.15 | −4.48 | −19.49 | 보고 |
| **`K-median-x2.5`** | 보고 | X / **X** | **0.0000** [0.0000, 0.0004] | **0.0000** (전건 사전차단) | **0.0000** | 0 / 6,471 | 0 | 10,000 | 0 | 0 | **0 / 0** | — | — | −17.98 | 보고 |

- **전체 합계 (90,000 캠페인):**
  - 보고된 거짓 인증 캠페인 **`0 / 90,000`** (정확 95% Clopper-Pearson 단측 상한 `3.33 × 10⁻⁵`, 양측 `[0, 4.10 × 10⁻⁵]`).
  - 원시 거짓 인증: 표적 **`0 / 701,920`표**, KAT **`0 / 320,292`표**, KF 인증 **`0 / 160,146`표**, KF-G 경보 **`0 / 160,146`표**(최대 `log E_KFG = -17.27`, 문턱 `+6.91` 대비 24.18 nats 여유), 순서 가드 경보 **`0`건**, 중복 키 차단 발동 **`0`건**, Job B PUB 순서 검증 **`70,192 / 70,192` 통과**.
  - `K-median-x1.5`의 유일한 비성공 1건은 유효 Job B에서 9/10 정답·0 거짓(`partial`, `p = 1/10!`)이었다. 따라서 `p = 1/10! ≤ 10⁻⁶` 달성률은 `10,000/10,000`이다.
  - `K-median-x2` 및 `K-median-x2.5`는 `s4a_layout` 사전 `sim_region` 차단을 적용하면 **10,000/10,000 전건이 P1 실행 전 차단(QPU 0초)**되며, 차단을 끄고 실행해도 `x2`는 관문 A가 97.62%(9,762건)를 막고 나머지 중 232건은 Job B 엄격 복제 KAT 규칙으로 무효, 6건은 유효 부분(거짓 0)으로 끝나며 `x2.5`는 관문 A가 100%(10,000건)를 막아 거짓 인증은 **0건**이다.
  - \* `K-mcm5`는 `sim_region`(`ro ≤ 0.05`) 안이지만 운영자 배치 필터(`readout_error_max_control = 0.03`)를 넘는다. 배치 필터를 제외하고 실행하면 `P(성공) = 0.9954`(P1 F8 중단 46건 = 0.46%, `ADV = 100%`)다.

**H3 판정: `MET`.**

---

## 3. H5 — 거짓 인증 통제 검증 (`v3_h5_analytic_and_not_computed.py`, `v4_h5_nulls_mc.py`)

### 3.1 분석적 상한·단조성·무작위화 정리 독립 검증 (`THEOREM_v4_3.md` + 동결 등록)

| 점검 항목 | 독립 검증 결과 | 비고 |
|:--|:--|:--|
| 키당·캠페인 분석 상한 | **`max(α2, 9·α1) = max(10⁻⁷, 9 × 10⁻⁷) = 9.0 × 10⁻⁷ ≤ 10⁻⁶`**, 캠페인 **`9.0 × 10⁻⁶`** | 동결 `prereg_rule_s_v3.json` & `campaign_v4_3.json` 일치 |
| 쌍 초마팅게일 구조 | `min_{j≠i, x} Y_ji(x) = -1.0`, `min(1 + θ_k·Y_ji) = 0.05 > 0`, `θ ∈ [0.05, 0.95]` | 모든 항 양수 보장 |
| 독립성 `Q̂` 정규화·`D0` 한정 | Rule S `|Σ Q̂_c − 1| ≤ 5.55 × 10⁻¹⁶`, `min Q̂_c ≥ 3.91 × 10⁻⁵`; KF-G `|Σ Q̂_λ − 1| ≤ 5.55 × 10⁻¹⁶`, `min Q̂_λ = 2.3031 × 10⁻⁵` (이론 하한 (A4.8)과 일치); `D1` 교란 시 `D0` 적합 불변 | `THEOREM_v4_3` §A3.2, §A4.2 일치 |
| 독립 구현 대 동결 코드 교차 확인 | 2,000개 다양한 표(균일·이상·Dirichlet·퇴화·`u → −u` 대칭 동률)에서 판정 불일치 **`0`**, `max|ΔPair| = 0.0`, `max|ΔKFG| = 0.0`, `max|Δlog E_I| = 7.01 × 10⁻⁹` | `B2` 1-ULP 차이에 따른 Newton 이분법 경계 미세차 |
| 소격자 정확 열거 검증 | 2×2 곱 법칙(균일·치우침·퇴화) 분할 KF-G `max E[E|D0] = 0.4850 ≤ 1` vs 비분할 음성 대조 **`1.3729 > 1`**; `N=10` 경계 초마팅게일 `E[E_N] = 1.00000000000000`, Ville 부등식 `c ∈ {2,5,10,20}` 전원 성립 | 분할 필수성·유한표본 타당성 확인 |
| 막기 전용 단조성 정적·동적 감사 | `s3_probe`(PASS/DNS), `prejob_v41`(START/DNS), `referee_v41`(cert_key/certified 미수정), `referee_v42`(PSI 우선·C1·F13), `second_attempt=false`, `frames=false` 모두 단조 막기 확인 | `FC'_t ⊆ FC_t`, 재분석 없음 |
| 중복 키 차단(`dup_key_block`) 전수 검증 | `n=4` 전수 15,000쌍, `n=5` 전수 933,120쌍, `n=10` 중복 편중 무작위 50,000쌍(중복 49,517건): **`0` 위반** (`FC' ⊆ FC`, `A = A'`, `지운 거짓 ≥ 지운 정답`, `DUP ⇒ 원시 거짓 ≥ 1`) | 보조정리 B1.1–B1.5 확인 |
| 무작위화 상한 `2/10!` 독립 3중 확인 | 독자 비트마스크 DP 대 루크 다항식 대 Ryser 영구식: `r=0..10` 전체 + 중복 포함 무작위 50개에서 불일치 **`0`**. 도달 가능 65개 `(r, M)` 전원 `p ≤ 10⁻⁶ ⇔ (F'=0, r≥8)`, `F'≥1 ⇒ p ≥ 10/10! = 2.756 × 10⁻⁶`, `max P_σ(p ≤ 10⁻⁶) = 2/10! = 5.511 × 10⁻⁷`, 모든 `α` 초균일성 성립. `J ∩ DUP` 전수 4,601개 중 90/90건 `(r=8, g_k=2, 지운 거짓=1, 지운 정답=1, p=2/10!)` 위반 **`0`** | 정리 B2, 따름정리 B2.1·B2.2 확인 |
| 클래스 (ii) 여유 및 납품 KF 분석 | 9개 설정 × 10개 키 = **90/90 전원 클래스 (ii) 소속**(최소 여유 `9.485 × 10⁻³`, `×2.5` 키 7). 납품 KF는 전 9개 설정에서 `MI ∈ [5.81 × 10⁻⁷, 2.23 × 10⁻⁶]` nats/샷, `f`-최대자 키 1(`여유 ∈ [4.58 × 10⁻⁶, 1.65 × 10⁻⁵]`) → `d_τ ≠ 1`은 클래스 (i)/(ii) 밖(몬테카를로 진술) | `THEOREM_v4_3` §A1.3–A1.5 정직한 한계 확인 |

### 3.2 4대 귀무 계열 독립 몬테카를로 (계열당 ≥ 100,000표, 총 418,000표)

동결 `rule_s_v3.py` + `kfg_v41.py` + `rule_v42_extras.py` v3 및 행 순서 `order_guard`로 실행했다(`N = 8,192`).

| 귀무 계열 | 시행 표 수 | Rule S 거짓 인증 | `order_guard` 후 거짓 | `indep_reject` | 쌍 통과(오답) | KF-G 경보 | 최대 `log E_I` (문턱 16.12) | 최대 오답 `pair_min` (문턱 16.12) | 최대 `log E_KFG` (문턱 6.91) | 95% CP 단측 상한 | 95% CP 양측 구간 |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--|
| **1. 균일 귀무** | 100,000 | **0** | **0** | 0 | 0 | 0 | −3.07 | +3.28 | −16.61 | `3.00 × 10⁻⁵` | `[0, 3.69 × 10⁻⁵]` |
| **2. 주변분포 곱 귀무** (4종 혼합*) | 100,000 | **0** | **0** | 0 | 10,773† | 0 | −17.19 | +122.64† | −18.72 | `3.00 × 10⁻⁵` | `[0, 3.69 × 10⁻⁵]` |
| **3. 다른 키 잡음 회로 귀무** (9설정×10키) | 100,000 | **0** | **0** | 84,085‡ | 0 | 75,205‡ | +1677.75‡ | **−0.30** | +1494.72‡ | `3.00 × 10⁻⁵` | `[0, 3.69 × 10⁻⁵]` |
| **4a. KF 잡음 회로 (주 3설정)** (`median`/`layered`/`×1.5`) | 100,000 | **0** | **0** | **0** | 0 | **0** | −16.50 | +8.78 | **−18.60** | `3.00 × 10⁻⁵` | `[0, 3.69 × 10⁻⁵]` |
| 4b. KF 잡음 회로 (나머지 6설정) | 18,000 | **0** | **0** | **0** | 0 | **0** | −23.39 | +7.07 | **−23.84** | `1.66 × 10⁻⁴` | `[0, 2.05 × 10⁻⁴]` |
| **4. KF 잡음 회로 합계** | **118,000** | **0** | **0** | **0** | **0** | **0** | **−16.50** | **+8.78** | **−18.60** | **`2.54 × 10⁻⁵`** | **`[0, 3.13 × 10⁻⁵]`** |
| **4대 귀무 전체 합계** | **418,000** | **0** | **0** | — | — | — | — | — | — | **`7.17 × 10⁻⁶`** | **`[0, 8.83 × 10⁻⁶]`** |

- \* 주변분포 곱 귀무 세부(각 25,000표, 모두 거짓 인증 0 / KF-G 경보 0): 이상 Shor 주변분포 곱(`max_EI=-17.19`), 납품 KF 무잡음 곱(`max_EI=-105.84`), 비대칭 비트 편향 `p1=(0.2, 0.8)` 곱(`max_EI=-19.80`), 무작위 Dirichlet `α=0.25` 뾰족한 곱 25종(`max_EI=-43.86`).
- † 뾰족한 비균일 곱 법칙에서는 쌍 검정만으로는 10,773표가 통과하지만(`max_pair=+122.64`), 독립성 e-값 `E_I`가 100%(0/100,000 기각, 33.31 nats 여유) 차단했다.
- ‡ 다른 키 잡음 회로 귀무는 실제 키 `d`의 잡음 회로 표본이므로 정답 키 `d` 자체는 81,962/100,000표 인증되었으나 **다른 키(`j ≠ d`) 거짓 인증은 0/100,000**, 다른 키 쌍 통과도 0건(`max_wrong_pair = -0.30`, 문턱 대비 16.42 nats 여유)이었다.
- **KF 통합 표본 (H5 귀무 4 118,000표 + H3 전체 절차 KF 160,146표 = 278,146표):** Rule S 인증 **0건**, KF-G 경보 **0건** (단측 95% CP 상한 **`1.08 × 10⁻⁵`**, 양측 `[0, 1.33 × 10⁻⁵]`, 전체 최대 `log E_KFG = -17.27`).
- 각 귀무 계열에서 1,000캠페인(10,000표)을 묶어 `rule_v42_extras.dup_key_block` 및 `target_statuses_v42`에 통과시킨 결과 거짓 인증 **0건**.

### 3.3 `p = NOT COMPUTED` 예외 주입 독립 검증 (`rule_v42_extras.py` v3 & `referee_v42.py`)

1. **`rule_v42_extras.py` v3 (`19da1351…`) 단위 예외 주입 (60건 + `BaseException` 2건):**
   - 10종 예외(`ValueError`, `ZeroDivisionError`, `OverflowError`, `RuntimeError`, `TypeError`, `MemoryError`, `RecursionError`, `KeyError`, `AssertionError`, 사용자 정의 `Exception`) × 5종 캠페인 결과(`success`, `partial`, `partial (DUPLICATE_KEY)`, `failure-false-certification`, `no-conclusion`) = 50건 + 루크/영구식 불일치 5건 + 합≠10! 5건 = **총 60건** 모두:
     - 예외 중단 없이 `computed=False`, **`p="NOT COMPUTED"`**, `p_float=None`, `log10_p=None`, `error_type=<예외형>` 반환.
     - 표적 상태·`dup_key_block`·`n_correct`·`n_false`·`outcome`·`flags` 변화 **`0 / 60`건**.
     - `ValueError`/`ArithmeticError` 이외의 예외에 삽입한 비밀 표지 문자열(`SECRET_SENTINEL_*`) 공개 누출 **`0`건**.
     - `KeyboardInterrupt`, `SystemExit` (`BaseException`)은 삼키지 않고 정상 전파 확인.
2. **`referee_v42.py` (`adea84c2…`) `unseal()` 끝에서 끝까지 예외 주입 (3종 결과 × 3계층 + 음성 대조):**
   - 임시 합성 작업 공간(봉인 파일 미열람, 합성 테스트 씨앗 사용)에서 유효 Job A/B(`success`, `partial`, `partial (DUPLICATE_KEY)`) 3종에 대해:
     - **1계층 (`ctx.RX.perm_pvalue` 5종 예외 주입):** 15/15건 `p="NOT COMPUTED"`, 표적 판정·`public_summary` 불변, 비밀 메시지 미누출.
     - **2계층 (`ctx.RX.target_statuses_v42(compute_p=True)` 직접 예외 → `compute_p=False` 폴백):** 9/9건 `p="NOT COMPUTED"`, `reason="P_COMPUTATION_RAISED_IN_target_statuses_v42"`, 표적 판정 불변.
     - **2b계층 (`target_statuses_v42` 예외 + `not_computed_record(..., exc=exc)` 2차 예외):** 3/3건 `referee_v42.py` 327–330행 내부 폴백 정상 동작, `p="NOT COMPUTED"`, 표적 판정 불변.
     - **음성 대조 (`dup_key_block` 자체 예외):** 3/3건 닫힌 쪽 실패(예외 발생, 불완전 판정 미출력) 확인.
   - *경미한 구현 관찰(Nit, 기능 결함 아님):* `rule_v42_extras.target_statuses_v42(..., compute_p=False)`는 내부 315행에서 `not_computed_record`를 먼저 호출하므로, 만약 `not_computed_record` 자체가 `exc=None`일 때도 실패하도록 변조된 극단적 상황이라면 `referee_v42.py` 322행에서 바로 중단된다. 정상 고정 코드에서는 `not_computed_record`의 모든 필드가 `_safe()`로 감싸져 있어 예외를 내지 않는다.

**H5 판정: `MET`** (조건부 범위: 키당 상한 `9.0 × 10⁻⁷`은 `(C_τ)`·`(INT)` 아래, 무작위화 `2/10!`은 `(U_σ)`·`(H_C)` 아래, 납품 KF 귀무(`d_τ ≠ 1`)와 KF-G 헛된 STOP은 몬테카를로 근거).

---

## 4. 산출물 및 무결성

- 종합 기계 판독 결과: [`results.json`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H3H5/results.json)
- 재현 명령어 모음: [`COMMANDS.md`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H3H5/COMMANDS.md)
- 세부 JSON 및 정확 법칙:
  - [`out/v1_laws_and_f8.json`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H3H5/out/v1_laws_and_f8.json)
  - [`out/v2_h3_full_oc.json`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H3H5/out/v2_h3_full_oc.json)
  - [`out/v3_h5_analytic_and_not_computed.json`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H3H5/out/v3_h5_analytic_and_not_computed.json)
  - [`out/v4_h5_nulls_mc.json`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H3H5/out/v4_h5_nulls_mc.json)
  - [`out/laws_independent.npz`](file:///Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H3H5/out/laws_independent.npz)

# 마일스톤 M4H 독립 재검증 종합 판정 보고서 (`V-eval7`, 캠페인 v4.3.1)

- **작성일:** 2026-12-08
- **대상 등록:** `w16_campaign_v4_3_1/campaign_v4_3_1.json` (SHA-256 `17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8`, `campaign_v4_3_1.sha256` 일치, 총 **77핀**, 단일 패키지 `w16_campaign_v4_3_1/USER_PACKAGE/` 37파일 `tree_digest = cbcc728770bd246a097aa9f6e1d248f168e4f2082b00ed7243872c9bb76846f0`)
- **정리 보충 문서:** `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md` (SHA-256 `29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043`)
- **시뮬레이션 한정·계보 고지:** IBM 제출·자격 증명 읽기·`git` 실행 0건. 3개 독립 검증 서브에이전트 및 종합 판정 모두 **Antigravity (Gemini 4)** 세션에서 수행했다(v4.3/v4.3.1에 대한 Fable 5.2 Max 재검토 및 사람 검토 없음). 이 연구는 $r=11$ 하드웨어 벤치마크이고 암호해독이 아니다.

## 1. 종합 판정

- **마일스톤 M4H 판정:** **`REACHED` (모형 안 조건부 충족)** · **`package_ready: true` (조건부 — 아래 `V7-L2-M1` 수정 권고)**
- **3렌즈 적대적 감사 (`AUDIT`):** **`SOUND WITH ISSUES`** (**Blocker 0 / Major 2 / Nit 7**)
- **소박한 운영자 리허설 (`REHEARSE`):** **`PASS`** (Blocker 0 / Major 0 / 추측 0건 / Cosmetic Nit 1건; 의무 리허설 `ok: true`, 40/40 분기, 38/38 `package_all`)
- **후속 결정:** V-eval7 감사가 직전 V-eval6의 26건 중 23건을 완전 해소했음을 확인하는 한편, v4.3.1 수정 과정에서 노출된 실제 코드 결함 **`V7-L2-M1`**(`referee_v42.export_check()`가 `refetch_B["match"]` 및 `public_submission_sha256`을 무시하는 fail-open 결함)과 동결 이론 문서 시제 과장 **`V7-L3-M1`**(미실행 V-eval7 과거형 서술) 2건을 적발했다. 이에 본 `w16_campaign_v4_3_1/`과 `verification/v_eval7/`을 100% 불변 보존한 채, 초소형 후속 패치 **결정 H-D8b (`w17_campaign_v4_3_2/`, 캠페인 v4.3.2)** 로 2건 Major와 8건 Nit를 전수 닫고 **V-eval8** 재감사를 진행한다.

## 2. 기준별 판정 요약

| 기준 / 트랙 | 판정 | 근거 보고서 | 핵심 수치 |
|:--|:--|:--|:--|
| **H1** | **MET** | `v_eval7_parts/H134567/RESULTS.md` | 77/77 핀, 37/37 패키지, 13/13 H-direct/KF·4/4 카나리아·4/4 사전 job·4/4 탐침 핀 v4.3과 100% SHA-256 동일 |
| **H2** | **MET** | `v_eval7_parts/REHEARSE_H2H8/RESULTS.md` | 77/77 핀(`pins_rehashed.n_pins==77`), 누설 `0/41`, 변조·`.pyc` **66/66 차단**(카나리아 0), C++ `10!×2!` σ-열거 **333,849,600** SHA-256 **실제 적중 0건**(합성 대조군 42/42 복원), `L1-N3` 4/4·`L1-N4` 11/11 |
| **H3** | **MET** | `v_eval7_parts/H134567/RESULTS.md` | 동결 v4.3.1 직접 30,000캠페인 — `K-median` **1.0000**, `K-layered` **1.0000**, `×1.5` **1.0000**, 거짓 인증 **0/30,000** |
| **H4** | **MET** (HONOUR 조건) | `v_eval7_parts/H134567/RESULTS.md` | 18경로 최악 상한 합 **458 s ≤ 480 s** (`PRE=35 s` 포함), 예비+안전 479 s, R5 비관 273.1 s, 50,000회 적대적 모의 위반 0건, **`H4-F1` 86/86 완전 차단**, **`prejob_v431.py` 10,000회 패리티 0차이·`CALZXT_minus_CALZ_err` 정확·15/15 비유한 차단** |
| **H5** | **MET** (`C_τ, INT` 조건) | `v_eval7_parts/H134567/RESULTS.md` | 키당 $9.0\times 10^{-7}$, 캠페인 $9.0\times 10^{-6}$, 무작위화 $2/10!$; `p=NOT COMPUTED` 25/25 + 10/10 통과; 40,000표 귀무 거짓 0건(`v_eval6` 418,000표 연속) |
| **H6** | **MET** | `v_eval7_parts/H134567/RESULTS.md` | 빈 디렉터리 `sys.addaudithook` 금지 열기/import/바이트코드 0건; `s4f_analyst.py` C3 변이 **26/26 차단** |
| **H7** | **MET** | `v_eval7_parts/H134567/RESULTS.md` | 전 회로·규칙 핀 `v_eval6`·`v_h7plus_check`(`CONFIRMED`, `max |Δη|=0.000472`, `max |ΔP|=0.01435`, `92/193/192`)과 100% 동일 |
| **H8** | **MET** | `v_eval7_parts/REHEARSE_H2H8/RESULTS.md` | 핵심 H8 9모듈·공유 39핀 v4.3과 동일 + `L2-M2` 29/29·`L1-N3` 4/4·`L1-N4` 11/11·`prejob_v431`·`budget_v42` 독립 검증 *(단, `refetch` 실패 뒤 `final` 호출 fail-open 구멍은 `V7-L2-M1` 참조)* |
| **REHEARSE** | **PASS** | `v_eval7_parts/REHEARSE_H2H8/RESULTS.md` | Blocker 0 / Major 0 / 추측 0건 / Cosmetic Nit 1건(`s5_publish.py list` 라벨); 의무 리허설 `ok: true` 40/40분기·38/38 `package_all`, 안내서 전문 수동 스텁 `10/10` 인증·거짓 0 |
| **AUDIT** | **SOUND WITH ISSUES** | `v_eval7_parts/AUDIT/RESULTS.md` | **Blocker 0 / Major 2 / Nit 7** (`V7-L2-M1` fail-open `export_check`, `V7-L3-M1` `THEOREM_v4_3_1.md` L55/L764/L1399 V-eval7 과거형 오기, Nit 7건) |

## 3. 심판 독립 점검 (`j_checks.py`)

`out/j_checks.json`: 동결 `campaign_v4_3_1.json` (`17bec9b8…`), 77/77 핀, 37/37 패키지 파일(`cbcc7287…`), `THEOREM_v4_3_1.md` (`29dc689a…`), 불변 `w15_campaign_v4_3/` (`668b8444…`) 및 `THEOREM_v4_3.md` (`3763be90…`), 예산 최악 상한 458 s ≤ 480 s, 3개 파트 결과 해시, 바이트코드 0건 모두 확인 완료.

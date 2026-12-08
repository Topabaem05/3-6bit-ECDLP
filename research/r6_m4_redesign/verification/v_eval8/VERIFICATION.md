# 마일스톤 M4H 독립 재검증 종합 판정 보고서 (`V-eval8`, 캠페인 v4.3.2)

- **작성일:** 2026-12-08
- **대상 등록:** `w17_campaign_v4_3_2/campaign_v4_3_2.json` (SHA-256 `cfc2a6b2474ea91d4bc5b63d76334729d1d7905868db3eccb0b7b76e413fda95`, `campaign_v4_3_2.sha256` 일치, 총 **78핀**, 단일 패키지 `w17_campaign_v4_3_2/USER_PACKAGE/` 37파일 `tree_digest = a40e48ce20ebb116efd63205b6d12f8a732178423c59142d5f1a4d5a848d6265`)
- **정리 보충 문서:** `w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md` (SHA-256 `7285321b9669f6999bc301b37257586582446241f6e1162523f00dd304a589ab`)
- **시뮬레이션 한정·계보 고지:** IBM 제출·자격 증명 읽기·`git` 실행 0건. 독립 검증 및 3렌즈 적대적 감사는 **Antigravity (Gemini 4)** 독립 서브세션에서 수행했다(v4.3/v4.3.1/v4.3.2에 대한 Fable 5.2 Max 재검토 및 사람 검토 없음). 이 연구는 $r=11$ 하드웨어 벤치마크이고 암호해독이 아니다.

## 1. 최종 종합 판정

- **마일스톤 M4H 판정:** **`REACHED` (모형 안 조건부 충족)** · **`package_ready: true`**
- **3렌즈 적대적 감사 (`AUDIT`):** **`SOUND`** (**Blocker `0` / Major `0` / Nit `3`** — 3개 렌즈 전원 `SOUND`, 직전 V-eval7 지적 **10/10 완전 해소**)
- **소박한 운영자 리허설 (`REHEARSE`):** **`PASS`** (**Blocker `0` / Major `0` / Nit `0` / 추측 `0`건**; 의무 리허설 `ok: true` **41/41분기 `B01`–`B44`** + **39/39 `package_all` SIGMA `chmod 000`**; 안내서 전문 수동 스텁 `10/10` 인증·거짓 0·`p = 1/3628800`)

## 2. 기준별 판정 요약

| 기준 / 트랙 | 판정 | 근거 보고서 | 핵심 수치 |
|:--|:--|:--|:--|
| **H1** | **MET** | `v_eval8_parts/REHEARSE_H1H8/RESULTS.md` | 78/78 핀, 37/37 패키지, 13/13 H-direct/KF·4/4 카나리아·4/4 사전 job·4/4 탐침 핀 v4.3/v4.3.1과 100% SHA-256 동일 |
| **H2** | **MET** | `v_eval8_parts/REHEARSE_H1H8/RESULTS.md` | 78/78 핀(`pins_rehashed.n_pins==78`), 188/188 내장 파일 해시 일치, 누설 `0/41`, 변조·`.pyc` **45/45 차단**(카나리아 0), `V7-L2-N1` 경로·하드링크 **30/30 차단**, C++17 `10!×2!` σ-열거 **500,774,436** SHA-256(실제 1.67억 + 대조군 3.34억) **실제 적중 0건**·대조군 **82/82 복원** |
| **H3** | **MET** | `v_eval8_parts/REHEARSE_H1H8/RESULTS.md` + `v_eval7` 연속 | F8 문턱(`41/73/583/659/303/357`)·`sim_region`(`176.6/90.6`)·`s3_probe.py` v4.3/v4.3.1과 바이트 동일(`v_eval7` 30,000캠페인 `1.0000`/`1.0000`/`1.0000`, `v_eval6` 90,000캠페인 거짓 0) |
| **H4** | **MET** (HONOUR 조건) | `v_eval8_parts/REHEARSE_H1H8/RESULTS.md` + `v_eval7` 연속 | 최악 상한 합 **458 s ≤ 480 s** (`PRE=35 s` 포함), 예비+안전 479 s; `budget_v42.py`(`H4-F1` 86/86 차단) 및 `prejob_v431.py`(10,000회 패리티 0차이) 바이트 동일 |
| **H5** | **MET** (`C_τ, INT` 조건) | `v_eval8_parts/REHEARSE_H1H8/RESULTS.md` + `v_eval7`/`v_eval6` 연속 | 키당 $9.0\times 10^{-7}$, 캠페인 $9.0\times 10^{-6}$, 무작위화 $2/10!$; `rule_s_v3.py`·`rule_v42_extras.py` v3 바이트 동일(65/65 도달 가능 $(r,M)$, 7/7 예외 `NOT COMPUTED`, 귀무 418,000+40,000표 거짓 0) |
| **H6** | **MET** | `v_eval8_parts/REHEARSE_H1H8/RESULTS.md` | 동결 `campaign_v4_3_2.json` + `analyst_allowlist_v4_3_2.json` 빈 디렉터리 `sys.addaudithook` 금지 열기/import/바이트코드 0건; `s4f_analyst.py` 바이트 동일(C3 변이 26/26 차단) |
| **H7** | **MET** | `v_eval8_parts/REHEARSE_H1H8/RESULTS.md` | 전 회로·규칙 핀 `v_h7plus_check`(`CONFIRMED`, 9/9 입력 일치, `max |Δη|=0.000472`, `max |ΔP|=0.01435`, `92/193/192`)과 100% 동일 |
| **H8** | **MET** | `v_eval8_parts/REHEARSE_H1H8/RESULTS.md` + `v_eval8_parts/AUDIT/RESULTS.md` | 핵심 H8 9모듈 바이트 동일 + **`V7-L2-M1` 익스플로잇 전수 차단**(위조 `ibm_job_id`·재조회 후 교체·복원 미재조회 모두 `final`에서 `no-conclusion` + SIGMA `chmod 000` 비개봉, `s4p_order` exit 1, 17/17 단위 공격 차단) |
| **REHEARSE** | **PASS** | `v_eval8_parts/REHEARSE_H1H8/RESULTS.md` | **Blocker 0 / Major 0 / Nit 0 / 추측 0건**; 의무 리허설 `ok: true` 41/41분기(`B01–B44`)·39/39 `package_all`·수동 스텁 `10/10` 인증·`s5_publish list` 라벨 4/4 확인 |
| **AUDIT** | **SOUND** | `v_eval8_parts/AUDIT/RESULTS.md` | **Blocker 0 / Major 0 / Nit 3** (Lens 1 `SOUND` 0B/0M/1N, Lens 2 `SOUND` 0B/0M/2N, Lens 3 `SOUND` 0B/0M/0N; 직전 V-eval7 10/10 완전 해소; 잔여 Nit 3건은 비악용 문서/문구 미세 사항 `V8-L1-N1`, `V8-L2-N1`, `V8-L2-N2`) |

## 3. 심판 독립 점검 (`j_checks.py`)

`out/j_checks.json`: 동결 `campaign_v4_3_2.json` (`cfc2a6b2…`), 78/78 핀, 37/37 패키지 파일(`a40e48ce…`), `THEOREM_v4_3_2.md` (`7285321b…`), 불변 `w16` (`17bec9b8…`)·`w15` (`668b8444…`), 예산 최악 상한 458 s ≤ 480 s, 파트 결과 해시, 바이트코드 0건 모두 확인 완료.

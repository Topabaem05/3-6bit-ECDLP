# Campaign v4.3.1 독립 3-렌즈 적대적 감사 보고서 (`V-eval7 / AUDIT`)

> **감사자 및 출처 고지 (정직성 기록):** 이 감사는 동결된 **Campaign v4.3.1** (`w16_campaign_v4_3_1/campaign_v4_3_1.json`, SHA-256 `17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8`)에 대해 **Antigravity (Gemini 4) 독립 서브세션**이 수행한 3-렌즈(이론·증명 정합성 / 하드웨어 패키지·운영 준비성 / 범위·주장·정직성) 적대적 감사다. **사람 검토자는 없으며**, v4.3/v4.3.1 판에 대한 Fable 5.2 Max 재검토는 수행되지 않았다. 모든 대상 파일(`w7..w16`, `kf_gap`, `verification/v_eval1..6*`, `MILESTONE_H.md`, `REPORT_R9.md`)은 **읽기 전용**으로만 점검했으며 1바이트도 수정하지 않았다. IBM 호출·자격 증명 읽기·`git` 실행·저장소 내 `referee_sealed/` 직접 읽기는 0건이다.

---

## 1. 총괄 요약 및 렌즈별 판정

**최종 종합 판정: `SOUND WITH ISSUES` (Blocker 0 / Major 2 / Nit 7)**

- 직전 **V-eval6 AUDIT (`Blocker 0 / Major 9 / Nit 12`)** + `H4-F1` + `prejob_v431` + `REHEARSE N1–N3` (총 **26건**) 대비 **23건 완전 해소(CLOSED)**, **2건 부분 해소(PARTIALLY CLOSED)**(`L2-M2`, `L1-N2`), **1건 범위 외 유지(UNCHANGED)**(`L3-N2`, 비수정 `REPORT_R9.md`).
- 핵심 수학적 상한($9.0\times 10^{-7}$/키, $9.0\times 10^{-6}$/캠페인, 무작위화 $2/10!$), 77/77 핀 및 56/56 `design_screens`, 37/37 단일 패키지(`tree_digest = cbcc7287…`), `THEOREM_v4_3.md`→`THEOREM_v4_3_1.md` 23건 편집 바이트 재현, `H4-F1` 예산 방어심층, `prejob_v431.py` L82 수정·`NaN` 가드, `L1-N3`·`L1-N4` 봉인·소각 위생, `MILESTONE_H.md` 해시·현황, `REPORT_R9.md` 모형 밖 위험 공시(5개 핵심 문서 전원)는 모두 건전하게 확인되었다.
- 그러나 **v4.3.1 수정 과정에서 2건의 실제 Major 결함이 새로 노출/도입되었다:**
  1. **[`V7-L2-M1`, Lens 2 Major — `L2-M2`/F13 집행 우회 코드 결함]:** `s4g_referee.py refetch --job B`가 공개 `submission_B.json`의 `ibm_job_id` 불일치를 감지해 `match: false`, `exit 1`, `"MISMATCH (job has no verdict)"`를 기록하더라도, `s4g_referee.py final` → `referee_v42.export_check()`가 `refetch["match"]`와 `refetch["public_submission_sha256"]`를 **전혀 검사하지 않아** `export.B = {"ok": true, "reasons": []}`로 통과시키고 **SIGMA 봉인을 개봉한 뒤 `CAMPAIGN OUTCOME: success`를 출력**한다(독립 실증 재현 완료). 또한 `refetch` 통과 뒤 `final` 전에 `submission_B.json`(로컬·`$RB` 양쪽)을 교체해도 `final`이 `public_submission_sha256`을 대조하지 않는다.
  2. **[`V7-L3-M1`, Lens 3 Major — 동결 `THEOREM_v4_3_1.md`의 V-eval7 사후 완료 허위 과거형 서술]:** V-eval7 착수 전에 동결된 `THEOREM_v4_3_1.md` (`29dc689a…`)의 `§0.1` L12는 `"V-eval7에서 수식·코드·범위를 재감사한다"`(예정)로 정확히 적었으나, 같은 문서의 **핵심 결과 1(L55)**·**§A6 항목 14(L764)**·**§B5 항목 7(L1399)** 세 곳은 과거형으로 `"V-eval5/V-eval6/V-eval7 스텁·Aer 시험에서 확인되었다"` / `"V-eval6/V-eval7 검증은 … 수행했다"`라고 주장한다. 특히 L55는 본 감사에서 결함(`V7-L2-M1`)이 발견된 바로 그 `F13(s4g_referee.py refetch + 공개 submission_B.json)`이 V-eval7에서 이미 확인되었다고 단정해, 문서 내부 자기모순이자 검증 상태 과장이다.

| 렌즈 | 감사 대상 | 판정 | Blocker | Major | Nit | 핵심 요약 |
|:--|:--|:--|--:|--:|--:|:--|
| **Lens 1** | 이론·증명 vs 동결 코드·등록 (`THEOREM_v4_3_1.md`, `campaign_v4_3_1.json`, `f3_freeze.json`, `revisions`, `allowlist`) | **`SOUND`** *(문서 시제 모순은 Lens 3 `V7-L3-M1`에 일원 계상)* | 0 | 0 | 3 | 수학 상한($9.0\times 10^{-7}$, $9.0\times 10^{-6}$, $2/10!$), `L1-M1`~`L1-M4`, `L1-N1`/`N3`/`N4`/`N5`, 77/77 핀, 56/56 `design_screens`, `THEOREM_v4_3.md`→`THEOREM_v4_3_1.md` 23건 편집 100% 바이트 재현, 74/74 디스크 축약 해시 일치, 65/65 도달 가능 $(r,M)$ 및 `p="NOT COMPUTED"` 예외 안전성, F8 $\mathcal{F}_0$-가측성 모두 건전. 다만 §A6 항목 번호 `17` 중복(`V7-L1-N1`), `dupblock_B.json` "공개 뒤 개봉" 잔여 문구(`V7-L1-N2`), 소수 구문구·필드 참조 어긋남(`V7-L1-N3`) 존재. |
| **Lens 2** | 하드웨어 실행 패키지 (`USER_PACKAGE/` 37파일 vs 동결 `campaign_v4_3_1.json`, `MILESTONE_H.md`) | **`SOUND WITH ISSUES`** | 0 | 1 | 3 | 37/37 단일 패키지(`cbcc7287…`), `check_user_package.py --show` `PACKAGE OK`(0 `.pyc`), `r6env.sh` bash/zsh 문법·소싱 정상, 18/18 CLI 진입점 `verified_run.py` 부트스트랩, 92/92 안내서 CLI 명령어 플래그 일치, 40분기(`B01–B43`), `H4-F1` 2,000회 패리티 0건 및 위조/비유한 `submitted_cap` 완전 차단, `prejob_v431.py` L82 수정·121/121 경계 일치·500회 패리티 0건, `MILESTONE_H.md` 12/12 해시 일치, 심볼릭 링크 차단 정상. 그러나 **`V7-L2-M1`** (`referee_v42.export_check()`가 `refetch_B["match"]` 및 `public_submission_sha256`을 무시해 `ibm_job_id` 불일치 실패 `refetch` 후에도 `final`이 SIGMA를 열고 `success` 반환) 1건 Major와 3건 Nit 존재. |
| **Lens 3** | 범위·주장·정직성 (`campaign_v4_3_1.json`, `THEOREM_v4_3_1.md`, `OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md`, `MILESTONE_H.md`, `REPORT_R9.md`) | **`SOUND WITH ISSUES`** | 0 | 1 | 1 | `L3-M1`~`L3-M3`, `L3-N1` 모두 충실히 반영됨(`REPORT_R9.md` `~65–85%`/`~35–65%`/`<5–30%`, `e01 ≥ 0.45` `0.20–0.80%` 잔존 FC, 14/14 R9 원시 해시 일치, Claude Opus 5.5→Antigravity Gemini 4 인수인계, Fable 미재검토·사람 검토 없음·H-D1–H-D8a 미확인·암호해독 아님 공시 5대 핵심 문서 전원 완비). 그러나 동결 `THEOREM_v4_3_1.md` L55·L764·L1399가 미실행 V-eval7을 과거형으로 완료·확인 서술한 **`V7-L3-M1`** (Major) 및 §B3 보고 문장 틀 L1287 잔여 `"같은 모델"` 문구(`V7-L3-N1`, Nit) 존재. |
| **합계** | **Campaign v4.3.1 전체** | **`SOUND WITH ISSUES`** | **0** | **2** | **7** | **차단 결함 0건**, 실질적 코드·정직성 Major 2건(`V7-L2-M1`, `V7-L3-M1`), 경미한 Nit 7건. |

---

## 2. 대상 무결성 및 기존 기준선 불변 검증

감사 전후 모든 동결 대상 및 기존 기준선(w13/w14/w15)은 1바이트도 변경되지 않았으며, 저장소 내 `__pycache__`/`.pyc`/`.pyo`는 **0건**이다.

| 대상 파일 / 디렉터리 | 기대 SHA-256 / 기준 | 감사 확인 |
|:--|:--|:--|
| `w16_campaign_v4_3_1/campaign_v4_3_1.json` | `17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8` | **일치 (불변)** (`campaign_v4_3_1.sha256` 일치) |
| `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md` | `29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043` | **일치 (불변)** (`THEOREM_v4_3.md` + 23편집 100% 바이트 재현) |
| `w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json` | `c89d9212a92ab35b22099e33c921f11889f58b58a9cdb83843cc477664154b3d` | **일치 (불변)** |
| `w16_campaign_v4_3_1/USER_PACKAGE/` (37파일 `tree_digest`) | `cbcc728770bd246a097aa9f6e1d248f168e4f2082b00ed7243872c9bb76846f0` | **일치** (`pins` **77/77**, `design_screens` **56/56**, 특수파일/심볼릭 링크/바이트코드 **0건**) |
| `w15_campaign_v4_3/campaign_v4_3.json` | `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` | **일치 (기존 동결 불변)** |
| `w15_campaign_v4_3/theory/THEOREM_v4_3.md` | `3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0` | **일치 (기존 동결 불변)** |
| `w14_campaign_v4_2/theory/THEOREM_v4_2.md` | `68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb` | **일치 (원본 불변)** |
| `w13_campaign_v4_1/protocol/prejob_v41.py` | `d015a0e3f9e457e6f5e230f85dfd96757e2db9b7ec84498d32bd28d7c37365d1` | **일치 (원본 불변)** |
| `research/r9_robustness/REPORT_R9.md` 원시 JSON 14건 | 본문 표의 14개 SHA-256 | **14/14 일치** |

- `w15_campaign_v4_3/USER_PACKAGE/`(36파일) vs `w16_campaign_v4_3_1/USER_PACKAGE/`(37파일) 전체 파일 대조 결과: **추가 1건**(`protocol42/prejob_v431.py`), **수정 20건**, **삭제 0건**, **불변 16건**. 추가·수정된 21개 파일 **전수**를 직접 열람·검증했다.

---

## 3. 직전 V-eval6 지적 사항 전수 해소 대조표 (총 26건)

| 이전 ID | 출처 | 요약 | v4.3.1 판정 | 직접 검증 근거 |
|:--|:--|:--|:--|:--|
| `L1-M1` | V-eval6 AUDIT L1 | `campaign_v4_3.json` DRAFT 잔여·핀 수 오기(`75` vs `76`)·`pins_note` 자기모순 | **CLOSED** | `campaign_v4_3_1.json`: `amendment.id=="v4.3.1"`, `campaign_version=="v4.3.1"`, `freeze.pins_rehashed.n_pins==77==len(pins)` (`0` 불일치), 활성 메타필드 내 `DRAFT`/`pending` **0건**, `theory.v4_2_rule_note.scope`→`THEOREM_v4_3_1.md` |
| `L1-M2` | V-eval6 AUDIT L1 | `THEOREM`의 `load_isa_audit`·`sealed_map_commitment_sha256`·`AUDIT_BINDING_NOT_SIGMA`·F13 불일치 | **CLOSED** | `THEOREM_v4_3_1.md`: `load_isa_audit` **0건**; `hwlib.load_hardened`(7/5/3) L12·L766·L850; v2 약속값 4종 및 금지 안내 L818; `AUDIT_BINDING_NOT_SIGMA` L12·L824·L1231; F13 L55·L765·L823 |
| `L1-M3` | V-eval6 AUDIT L1 | `THEOREM`에 H-D8 (1)(6-통계량 F8 및 $\mathcal{F}_0$-가측성, `sim_region` 176.6/90.6 µs) 누락 | **CLOSED** | `THEOREM_v4_3_1.md` §0.1(L12)·§B0(L823)·§B0.1(L845)에 6개 정확 정수 통계량(`first_1/0`, `pooled_0/1`, `fresh_0/1`), `sim_region`, $\mathcal{F}_0$-가측성 명시; `s3_probe.PROBE_DEFAULTS`와 등록 `probe_rules.thresholds` 일치 |
| `L1-M4` | V-eval6 AUDIT L1 | `THEOREM` 본문 `"등록하지 않은 초안"`/`"실행하지 않은 C1"`/`"등록 초안"` 잔존 | **CLOSED** | 4개 표적 구문 모두 **0건** *(경미한 잔여 역사 문구 `"v4.2 초안"` 3곳은 `V7-L1-N3`에 기록)* |
| `L1-N1` | V-eval6 AUDIT L1 | `THEOREM` §0.1 작성일·개정 이력 어긋남 | **CLOSED** | `THEOREM_v4_3_1.md` L6–12가 v4.2(2026-12-07)와 v4.3/v4.3.1(2026-12-08) 계보를 정확히 분리 |
| `L1-N2` | V-eval6 AUDIT L1 | `dupblock_B.json` 공개 시점("공개 뒤 개봉" vs `final` 단일 명령) | **PARTIALLY CLOSED** | L1237–1238(`V16`)·L1364(`V21`)는 수정되었으나 `THEOREM_v4_3_1.md` L829·L1362 및 `campaign_v4_3_1.json` 5곳·코드 주석에 구 표현 잔존 → **`V7-L1-N2`** |
| `L1-N3` | V-eval6 AUDIT L1 | `hwlib.submit_job`이 같은 시도 `--record-burn`·`sigma_seal_opened`를 미차단 | **CLOSED** | `hwlib.py` L814–820이 동일 시도 `targets_job_submission_intent` 재시도 외 모든 burn 기록에서 Job B 제출 거부; 4/4 단위 테스트 통과 |
| `L1-N4` | V-eval6 AUDIT L1 | `referee_v42.unseal`이 Job B C1/F13/PSI 실패에도 SIGMA를 개봉 | **CLOSED** | `referee_v42.py` L284–314·`s4g_referee.py` L394–412: 4/4 센티넬 시험(B C1, B F13 해시 불일치, B PSI 순서 무효, B PSI 시드 누락) 전부 `sigma_called=0`, `sigma_opened_after=False`, `no-conclusion` *(단 `V7-L2-M1`의 `ibm_job_id` 불일치 경로는 별도 Major)* |
| `L1-N5` | V-eval6 AUDIT L1 | `pins_note` 자기모순(`75`/`76`, 구 allowlist 문구) | **CLOSED** | `campaign_v4_3_1.json` `pins_note`가 77핀·37패키지 파일·활성 `analyst_allowlist_v4_3_1.json`을 일관되게 기술 |
| `L2-M1` | V-eval6 AUDIT L2 | `MILESTONE_H.md`에 동결 등록 SHA-256 미기재 | **CLOSED** | `MILESTONE_H.md` L3·L199에 `campaign_v4_3_1.json` `17bec9b8…` 및 관련 12개 64-hex 해시 100% 일치 기재 |
| `L2-M2` | V-eval6 AUDIT L2 | `s4g_referee.py`/`s4p_order.py`가 공개 `submission_B.json` 대신 로컬 사본 사용 | **PARTIALLY CLOSED** *(회귀·불완전 → **`V7-L2-M1`** Major + **`V7-L2-N1`** Nit)* | `$WS`/`$INST` 밖 `--public-file $RB/submission_B.json` 강제(심볼릭 링크 차단 확인), SHA-256 대조(`PUBLIC_SUBMISSION_B_MISMATCH`), 안내서·체크리스트 명령 반영, `B43` 추가는 구현됨. **그러나** `referee_v42.export_check()`가 `refetch_B["match"]`와 `public_submission_sha256`을 무시해 `ibm_job_id` 불일치·재조회 후 교체 시 `final`이 SIGMA를 열고 `success`를 내는 치명적 집행 구멍 존재(`V7-L2-M1`) |
| `L2-N1` | V-eval6 AUDIT L2 | `OPERATOR_GUIDE_KO.md` L580 오역(`"85 s가 남았으므로"`) | **CLOSED** | `OPERATOR_GUIDE_KO.md` L598 `"이미 85 s가 사용·산입되어"`로 정확히 수정 |
| `L2-N2` | V-eval6 AUDIT L2 | `RULE_V42_NOTE.md`·`REBLIND_V4X_RULE.json` DRAFT 헤더 | **CLOSED** | 두 파일 헤더 모두 동결 v4.3.1·`THEOREM_v4_3_1.md`·인수인계 고지 반영 *(본문 3곳 잔여 구문구는 `V7-L2-N3`)* |
| `L2-N3` | V-eval6 AUDIT L2 | `hwlib.py` 구 `CHAIN`/탐침 경로 및 `s4d_submit.py` 힌트 | **CLOSED** | `hwlib.py` L68(`r6-chain-R/v4.3.1`)·L89(`w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits`); `s4d_submit.py` L230 `fetch --job` 수정 |
| `L2-N4` | V-eval6 AUDIT L2 | `OPERATOR_GUIDE_KO.md` 구 버전/파일 수/분기 수 표기 | **CLOSED** | `w16_campaign_v4_3_1`, 37파일, 40분기(`B01–B43`), `$RB`, `v4.3.1 기준 값` 반영, 92/92 CLI 플래그 검증 통과 *(L520 1곳 `"v4.3에서는"`은 `V7-L2-N3`)* |
| `L2-N5` | V-eval6 AUDIT L2 | `verified_run.py`/`api_smoke.py`/`s4a_layout.py` 구 독스트링 | **CLOSED** | `api_smoke.py`·`s4a_layout.py` 정리 완료, `verified_run.py` 본문 `w16` 갱신 *(L1 `"campaign v4.3"` 잔여는 `V7-L2-N3`)* |
| `H4-F1` | V-eval6 H4H6 | `budget_v42.py` 직접 방어심층(위조·비유한 `submitted_cap` 미차단) | **CLOSED** | `protocol42/budget_v42.py`: `NaN`/`inf`/bool/음수/문자열 `SUBMITTED_CAP_INVALID` 거부, `submitted_cap > reg_cap` 시 `SUBMITTED_CAP_ABOVE_REGISTERED` 거부, U2 문턱 `min(submitted_cap, reg_cap) + tol` 클램프; 2,000회 무작위 패리티 차이 0건; `hardware_package.fixes[0]`·`fix_files_sha256["1"]` 핀 일치 |
| `prejob_v431` | H-D8a (`prejob_v41` L82 + `NaN`) | `CALZXT_minus_CALZ_err` 누락 및 `remaining_after_s`/`usage_s` `NaN` 미차단 | **CLOSED** | `protocol42/prejob_v431.py` L90–91 수정으로 `CALZXT_minus_CALZ_err` 정확 산출(`prejob_v41` 미출력 재확인), L156–165 `isfinite`+비불리언 가드(`P5_REMAINING_INVALID`, `P5_USAGE_MALFORMED`), `s3c_calib.independent_evaluate`와 121/121 경계 조합 불일치 0건, `w13/prejob_v41.py` 불변 및 500회 유한 패리티 차이 0건 |
| `REHEARSE N1` | V-eval6 REHEARSE | 안내서 §1.2(d) `$RH/inst` 재사용 충돌 | **CLOSED** | `OPERATOR_GUIDE_KO.md` L292 `$RH/inst_manual`로 수정 |
| `REHEARSE N2` | V-eval6 REHEARSE | 안내서 `MILESTONE_H.md` 상대 경로 미기재 | **CLOSED** | `research/r6_m4_redesign/MILESTONE_H.md`로 명시 |
| `REHEARSE N3` | V-eval6 REHEARSE | `s4d_submit.py` 출력에 `fetch --job` 누락 | **CLOSED** | `s4d_submit.py` L230 `s4e_fetch.py --ws $WS fetch --job <J>`로 수정 |
| `L3-M1` | V-eval6 AUDIT L3 | `REPORT_R9.md` 모형 밖 위험·`e01 ≥ 0.45` (`0.20–0.80%` 잔존 FC) 공시 누락 | **CLOSED** | 5대 핵심 문서(`OPERATOR_GUIDE_KO.md` §0.0, `CHECKLIST_KO.md`, `THEOREM_v4_3_1.md` §A6·§B1, `campaign_v4_3_1.json` `status`·`out_of_model_caveats`, `MILESTONE_H.md`) 전원에 핵심 구간(`~65–85%`, `~35–65%`, `<5–30%`, `e01 ≥ 0.45`, `0.20–0.80%`) 명시 |
| `L3-M2` | V-eval6 AUDIT L3 | `MILESTONE_H.md` 구 상태(v4.1/v4.2) 정체 | **CLOSED** | v4.3 V-eval6, R9, H-D8a v4.3.1 동결(`17bec9b8…`) 및 V-eval7 대기 상태까지 최신화 완료 |
| `L3-M3` | V-eval6 AUDIT L3 | Claude Opus 5.5→Antigravity Gemini 4 인수인계·Fable 미재검토·사람 검토 없음 공시 누락 | **CLOSED** | `OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md`, `THEOREM_v4_3_1.md` §0.1/§A6/§B5, `campaign_v4_3_1.json`, `MILESTONE_H.md`, `RULE_V42_NOTE.md`, `REBLIND_V4X_RULE.json` 전원에 공시 *(단, 신규 과거형 과장 `V7-L3-M1` 및 L1287 틀 문구 `V7-L3-N1` 별도 지적)* |
| `L3-N1` | V-eval6 AUDIT L3 | `campaign_v4_3_1.json` 내 `REPORT_R9.md` 수치 직접 수록 | **CLOSED** | `campaign_v4_3_1.json` `status` 및 `out_of_model_caveats`에 R9 수치 직접 내장 |
| `L3-N2` | V-eval6 AUDIT L3 | 단독 문서 `REPORT_R9.md` 내 사람 검토 없음/벤치마크 문구 부재 | **UNCHANGED** | `research/r9_robustness/REPORT_R9.md`는 v4.3.1 범위 밖으로 미수정(상위 v4.3.1 문서는 모두 포함) |

---

## 4. 렌즈별 상세 감사 결과 및 신규 발견 사항

### 4.1 Lens 1 — 이론, 증명 및 동결 등록 무결성 (`SOUND`: Blocker 0 / Major 0 / Nit 3)

*(참고: `THEOREM_v4_3_1.md` L55·L764·L1399의 미실행 V-eval7 과거형 서술과 L12의 자기모순은 중복 계상을 피하기 위해 Lens 3 Major **`V7-L3-M1`** 에 일원 계상했다.)*

#### 건전성 확인 핵심
1. **편집 바이트 재현성 및 축약 해시 전수 검증:** 불변 `w15_campaign_v4_3/theory/THEOREM_v4_3.md` (`3763be90…11fcb0`)에 `w16_campaign_v4_3_1/theory/apply_v431_theory_edits.py`의 23개 편집(`V01`–`V23`)을 메모리에서 재생 적용한 결과 `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md` (`29dc689a…f56043`)와 **100% 바이트 일치**한다. 본문의 축약 SHA-256 토큰 76개 중 74개가 현재 디스크/핀 해시와 일치하며, 나머지 2개(L12, L1438)는 모두 `THEOREM_v4_2.md` V-theory42 이전 역사 초판 해시(`2c9eb27e…df1459`)다.
2. **핵심 수학적 상한·증명 불변:** 정리 A3.3·정리 B0(키당 $9.0\times 10^{-7}$, 캠페인 $9.0\times 10^{-6}$), 보조정리 A3.1(막기 보조정리), 명제 2, 따름정리 B2.1·정리 B2(무작위화 상한 $2/10!$)의 수식과 증명은 훼손되지 않았다. `rule_v42_extras.py` v3의 도달 가능 65개 $(r,M)$ 조합 전수 검증에서 $p \le 10^{-6} \iff (F'=0 \land r \ge 8)$ 65/65 일치 및 7종 예외 주입(`ValueError`~`RecursionError`) 전부 `computed=False, p="NOT COMPUTED"` 확인.
3. **동결 메타데이터 (`L1-M1`, `L1-N5`) 및 소각·비개봉 (`L1-N3`, `L1-N4`):** `campaign_v4_3_1.json`의 `pins` **77/77**(`freeze.pins_rehashed.n_pins == 77`)·`design_screens` **56/56** 전수 일치, 활성 메타데이터 내 `DRAFT`/`pending` **0건**. `hwlib.submit_job` 4/4 소각 시험 및 `referee_v42.unseal` 4/4 SIGMA 비개봉 센티넬 시험(`sigma_called == 0`) 전원 통과.

#### Lens 1 발견 사항

- **Blocker:** 0건.
- **Major:** 0건 *(문서 시제 자기모순은 `V7-L3-M1` 참조)*.
- **Nit (3건):**
  - **[`V7-L1-N1`] `THEOREM_v4_3_1.md` §A6 표의 항목 번호 `17` 중복 (상호 참조 모호성)**
    - **위치:** `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md` L767–L768.
    - **근거:** 편집 `V04_secA6_items13_to_17`이 `| 17 | 모형 밖 국소 판독 판별기 고장 혼합과 현실 성공률 한계 (REPORT_R9.md) |`를 L767에 삽입하면서, 기존 `| 17 | 레지스터에 의존하는 기제(판독 크로스토크 M7, Stark 위상 M8) |`(L768)을 `18`로 올리지 않아 두 행이 모두 번호 `17`을 갖는다(`sec_a6_nums = [1..16, 17, 17]`). 이로 인해 `THEOREM_v4_3_1.md` L986 및 `campaign_v4_3_1.json` L1292·L1788의 `"§A6 항목 17"`(R9 지칭)과 `THEOREM_v4_3_1.md` L1461의 `"새 항목 17(레지스터 의존 기제)"`(L768 지칭)가 같은 번호를 서로 다른 행으로 가리킨다.
  - **[`V7-L1-N2`] 이전 `L1-N2` 부분 해소 — `dupblock_B.json` "공개 뒤 개봉" 잔여 표현 다수 잔존**
    - **위치:** `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md` L829·L1362(바로 아래 L1364와 상충), `w16_campaign_v4_3_1/campaign_v4_3_1.json` L923·L1200·L1350·L1366·L1380, `USER_PACKAGE/guide/ref/s4g_referee.py` L6–7, `protocol42/referee_v42.py` L29–30, `secrets/REBLIND_V4X_RULE.json` L84, `secrets/reblind_v4x.py` L21–22·L356–357.
    - **근거:** 실제 `s4g_referee.py final`은 로컬 `publish/dupblock_B.json`을 쓴 직후 같은 명령 안에서 `open_sigma()`를 호출하고 사용자는 `final` 뒤 함께 공개한다. `THEOREM_v4_3_1.md` L1237–1238과 L1364만 고쳐졌고 위 11곳은 여전히 "공개된 뒤(published before opening/unsealing)"라고 적고 있다. (`dup_key_block`은 이미 공개된 `decode_B`의 결정적 함수이므로 정리 B2의 안전성은 훼손되지 않는다.)
  - **[`V7-L1-N3`] `THEOREM_v4_3_1.md` 및 `campaign_v4_3_1.json`의 경미한 구문구·필드 참조 어긋남**
    - **위치 및 근거:**
      1. `THEOREM_v4_3_1.md` L229(`"v4.2 초안은"`), L445(`"v4.2 초안의 내용이다"`), L1650(`"v4.2 caps(초안)"`)에 비역사적 문맥의 구 `"초안"` 문구 잔존.
      2. `THEOREM_v4_3_1.md` L1231은 `C1`/`F13`/`AUDIT_BINDING_NOT_SIGMA`의 $p$ 비계산이 `"동결 등록 randomisation_statistic.computed_by와 일치한다"`고 적었으나, `campaign_v4_3_1.json` L1363(`computed_by`)은 `"gate STOP, invalid, cut or refused jobs"`만 나열한다(해당 3항목은 `outcome_table.campaign.no-conclusion` L365에 기재).
      3. `campaign_v4_3_1.json` L1059(`"refused by v4.3 check_user_package.py"`, `v4.3.1` 미갱신), L1740(`"design_assumption (R)"`, 정식 기호 `(U_sigma)`와 불일치), `freeze.changes_from_draft` 목록에서 최상위 추가 키 `"freeze"` 자체 누락(v4.2/v4.3 승계).

---

### 4.2 Lens 2 — 하드웨어 패키지 및 운영 준비성 (`SOUND WITH ISSUES`: Blocker 0 / Major 1 / Nit 3)

#### 건전성 확인 핵심
1. **단일 패키지·쉘·CLI·리허설:** `w16_campaign_v4_3_1/USER_PACKAGE/` 37개 파일 전원 정규 파일(심볼릭 링크 0, 바이트코드 0, 핀 37/37 일치, `tree_digest` 일치). `check_user_package.py --show` `PACKAGE OK` + 빈 `pycache_prefix` 파일 0건. `tools/r6env.sh` `bash -n`/`zsh -n` exit 0 및 zsh 소싱 시 `$REG`, `$REG_SHA_FILE`, `$INST`, `$WS`, `$RB0`, `$RB` 정확 설정. 18/18 CLI 진입점 `verified_run.py` 부트스트랩 확인. `OPERATOR_GUIDE_KO.md`의 92개 `r6py`/`$PY` 명령어 플래그 미일치 **0건**, Job B `verify`/`refetch`/`final`/`open` 전수 `--public-file $RB/submission_B.json` 전달. `rehearsal_v42.py` **40분기**(`B01–B43`) 존재 확인.
2. **`H4-F1` 예산 모듈 방어심층 (`protocol42/budget_v42.py`):** `NaN`, `±inf`, `True`/`False`, 음수, 문자열 `submitted_cap` 전원 차단(`SUBMITTED_CAP_INVALID`/`False`/`BudgetError`); `submitted_cap > registered_cap` 시 `SUBMITTED_CAP_ABOVE_REGISTERED` 차단 및 U2 문턱 `min(submitted_cap, reg_cap) + tol` 클램프 확인; 유한 `submitted_cap <= reg_cap` 2,000회 무작위 패리티 차이 **0건**; `min_remaining_table` (`499/473/458/439/399/283`, `465/439/399/283`), `rep_delay_max_s = 1.6007 ms`, `f9_ratio_max = 1.4314` 모두 등록 JSON과 정확 일치; `hardware_package.fixes[0]` 및 `fix_files_sha256["1"]` 핀 일치.
3. **`prejob_v431.py` 수정 및 정합성:** `CALZXT_minus_CALZ_err` 정확 산출(`CALZXT_err_rate - CALZ_err_rate` 일치, 불변 `w13/prejob_v41.py` 미출력 대조 확인), `remaining_after_s`/`usage_s`의 `NaN`/`±inf`/bool/문자열 121개 조합에서 `s3c_calib.independent_evaluate`와 불일치 **0건**(`P5_REMAINING_INVALID`, `P5_USAGE_MALFORMED`), 500회 무작위 유한 입력에서 `prejob_v41.py`와 패리티 차이 **0건**.
4. **심볼릭 링크 차단:** `$RB/submission_B.json → $WS/publish/submission_B.json` 심볼릭 링크를 `s4p_order.py verify` 및 `s4g_referee.py refetch --job B`에 전달 시 `H.inside()`의 `realpath` 판정으로 둘 다 `exit 1` 무기록 거부 확인.

#### Lens 2 발견 사항

- **Blocker:** 0건.
- **Major (1건):**
  - **[`V7-L2-M1`] `L2-M2`/F13 집행 실패-열림(fail-open) 코드 결함: `referee_v42.export_check()`가 `refetch_B["match"]` 및 `public_submission_sha256`을 완전히 무시해, `submission_B.json`의 `ibm_job_id` 불일치로 `refetch`가 실패해도 `final`이 SIGMA를 열고 `success` 판정을 내림**
    - **위치:**
      - `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4g_referee.py` L202–203, L233–241 (`refetch`), L358, L364–365 (`final`)
      - `w16_campaign_v4_3_1/USER_PACKAGE/protocol42/referee_v42.py` L184–198 (`export_check`), L201–215 (`preseal`)
      - `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4p_order.py` L124–128 (`verify`/`open`도 `ibm_job_id`를 `record_B.json`과 대조하지 않음 — `MILESTONE_H.md` L194 서술과 괴리)
    - **결함 메커니즘:**
      1. `s4g_referee.py refetch --job B` (L203, L233–235)는 공개 `submission_B.json`의 해시를 `out["public_submission_sha256"]`에 저장하고, `sub_pub.get("ibm_job_id") == jid`를 `out["match"]` 조건에 포함해, `ibm_job_id`가 다르면 `out["match"] = False`, `"-> MISMATCH (job has no verdict)"`를 출력하고 `publish/refetch_B.json`을 쓴 뒤 `exit 1`로 실패한다.
      2. **그러나** `s4g_referee.py final`이 호출하는 `referee_v42.export_check(job, refetch, published_shots_sha256)` (L184–198)는 오직 `job`, `state == "DONE"`, `reexport_sha256 == published_shots_sha256`, `ibm_job_id == recorded_ibm_job_id` 네 항목만 검사하며, **`refetch.get("match")`를 전혀 확인하지 않고**, **`sub.get("ibm_job_id") == refetch.get("ibm_job_id")`도 확인하지 않으며**, **`refetch.get("public_submission_sha256")`과 `final`에 전달된 `pub["B"]["submission_sha256"]`의 일치도 확인하지 않는다.** (`pub_order_v41.verify()` 역시 `submitted_ids`와 `returned_metadata_ids`만 검사한다.)
    - **독립 실증 재현 (`audit_v431_probe.py` `l2m2_exploit`, `l2m2_swap`):**
      - *실증 1 (`wrong_submission_B_ibm_job_id_bypass`):* 정상 완료된 스텁 작업 공간에서 로컬 `publish/submission_B.json`과 공개 `$RB/submission_B.json`의 `ibm_job_id`를 `"FORGED_IBM_JOB_999"`로 바꾼 뒤 실행한 결과:
        - `s4g_referee.py refetch --job B --public-file $RB/shots_B.sha256 --public-file $RB/submission_B.json` → **`exit 1`**, `publish/refetch_B.json`에 **`"match": false`**, 출력 `... -> MISMATCH (job has no verdict)`.
        - 직후 `s4g_referee.py final --public-file ×5` → **`exit 0`**, `export.B = {"ok": true, "reasons": []}`, **SIGMA 봉인 개봉(`opened_map.json` 생성, `sigma_seal: "opened by this final verdict"` — `L1-N4` 위반)**, 최종 출력 **`CAMPAIGN OUTCOME: success`** (`10/10` certified)!
      - *실증 2 (`post_refetch_submission_B_swap_unchecked`):* 정상 `refetch --job B` (`exit 0`, `match: true`) 통과 이후 로컬·`$RB`의 `submission_B.json` `ibm_job_id`를 `"POST_REFETCH_SWAP_888"`로 교체한 뒤 `s4g_referee.py final` 실행 → **`exit 0`**, **`CAMPAIGN OUTCOME: success`**.
    - **영향 및 등급 근거:** 정상 비조작 `s4d_submit.py` 실행의 수학적 상한이나 `submitted_ids` 순서 검증 자체를 무너뜨리지는 않으므로 Blocker는 아니나, v4.3.1의 핵심 신규 수정(`L2-M2`/F13)에서 `refetch`가 명시적으로 `MISMATCH (job has no verdict)`로 실패시킨 기록을 `final`이 자동으로 통과시켜 SIGMA를 열고 `success`를 내는 명백한 **실패-열림(fail-open) 코드 결함**이며, 신규 리허설 분기 `B43`이 이 경로를 시험하지 않아 누락되었다.
    - **권고 수정:** `referee_v42.export_check()`에 `if refetch.get("match") is not True: reasons.append("EXPORT_FIDELITY_MISMATCH")` 및 `public_submission_sha256` / `sub["ibm_job_id"] == refetch["ibm_job_id"]` 검증을 추가하고, `B43`에 `ibm_job_id` 불일치 `submission_B.json` → `refetch` exit 1 → `final` `no-conclusion` + SIGMA 비개봉 검증을 추가해야 한다.

- **Nit (3건):**
  - **[`V7-L2-N1`] `s4g_referee.py` `public_values()`의 `$WS`/`$INST` 경로 제한 비대칭 및 하드링크 우회**
    - **위치:** `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4g_referee.py` L27, L69–106; `s4p_order.py` L43–74.
    - **근거:** `H.inside(fp, ws)` / `H.inside(fp, inst)` 검사가 `submission_<job>.json`에만 적용되고 `commitments_<job>.txt`·`shots_<job>.sha256`(L92–106)에는 적용되지 않아, 직접 `--public-file $WS/publish/shots_A.sha256`을 넘긴 `refetch --job A`가 `exit 0`으로 통과했다(독스트링 L27 `"Local publish/ copies are never used"`와 불일치; `s5_publish.py readback` 경유 시에는 `$RB` 강제됨). 또한 동일 파일시스템 하드링크(`os.link($WS/publish/submission_B.json, $RB/submission_B.json)`)는 `realpath`가 달라 `os.path.samefile(fp, local)` 검사 부재로 `s4p_order.py verify`를 `exit 0`으로 통과한다.
  - **[`V7-L2-N2`] `protocol42/referee_v42.py` L332–342 도달 불가능한 죽은 코드(dead code)**
    - **위치:** `w16_campaign_v4_3_1/USER_PACKAGE/protocol42/referee_v42.py` L296–305 vs L332–342.
    - **근거:** `L1-N4` 구현으로 `if second in bad: return ...`이 `open_sigma()`(L316) 앞의 L296–305로 앞당겨지면서, L332–342의 기존 `if second in bad and tr and tr[-1].get("job") == first:` 블록은 영원히 실행될 수 없는 죽은 코드로 남았다.
  - **[`V7-L2-N3`] `USER_PACKAGE/` 내부 잔여 구 버전·초안 문구 및 독스트링**
    - **위치:** `rule/RULE_V42_NOTE.md` L26(`"v4.2 초안 체인"`), L57(`"등록 초안은"`), L76(`"판 2의 target_statuses_v42"` vs L9 `"판 3"`); `guide/ref/s4g_referee.py` L14(`THEOREM_v4_3`); `guide/ref/verified_run.py` L1(`campaign v4.3`); `protocol42/referee_v42.py` L1–3(`campaign v4.2`, `"to be pinned"`); `guide/ref/s0_preflight.py` L236(`v4.2 DRAFT` 주석); `guide/OPERATOR_GUIDE_KO.md` L520(`"v4.3에서는"`).

---

### 4.3 Lens 3 — 범위, 주장 및 정직성 (`SOUND WITH ISSUES`: Blocker 0 / Major 1 / Nit 1)

#### 핵심 공시 매트릭스 (직접 전수 검사)

| 공시 항목 | `campaign_v4_3_1.json` | `THEOREM_v4_3_1.md` | `OPERATOR_GUIDE_KO.md` | `CHECKLIST_KO.md` | `MILESTONE_H.md` | `RULE_V42_NOTE.md` | `REBLIND_V4X_RULE.json` |
|:--|:--:|:--:|:--:|:--:|:--:|:--:|:--:|
| `REPORT_R9.md` 인용 | **O** | **O** | **O** | **O** | **O** | **O** | — |
| R9 현실 성공률 `~65–85%` / `~35–65%` / `<5–30%` | **O** | **O** | **O** | **O** | **O** | — | — |
| R9 국소 판독 판별기 `e01 ≥ 0.45`, 잔여 FC `0.20–0.80%` | **O** | **O** | **O** | **O** | **O** | **O** | — |
| Claude Opus 5.5 → Antigravity (Gemini 4) 인수인계 | **O** | **O** | **O** | **O** | **O** | **O** | **O** |
| v4.3/v4.3.1 Fable 5.2 Max 재검토 없음 | **O** | **O** | **O** | **O** | **O** | **O** | **O** |
| 사람 검토 없음 | **O** | **O** | **O** | **O** | **O** | **O** | **O** |
| 암호해독 아님($r=11$ 하드웨어 벤치마크) | **O** | **O** | **O** | **O** | **O** | — | — |
| 자동승인 결정 `H-D1–H-D8a` 사용자 미확인 | **O** | **O** | **O** | **O** | **O** | — | — |
| 동결 v4.3.1 등록 해시 `17bec9b8…` (`MILESTONE_H.md`) | (자기 자신) | — | §0.6 대조 지시 | 대조 지시 | **O** (L3, L199) | — | — |

#### Lens 3 발견 사항

- **Blocker:** 0건. (실제 IBM 하드웨어 성공 보장, 암호해독 과장, 사람 검토/Fable v4.3+ 재검토 사칭은 없음.)
- **Major (1건):**
  - **[`V7-L3-M1`] 동결 `THEOREM_v4_3_1.md` 세 곳의 V-eval7 사후 완료·확인 허위 과거형 서술 (문서 내부 자기모순 및 검증 상태 과장)**
    - **위치:** `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md` (`29dc689a…`) **L55** (`V02_sec03_core_result1`), **L764** (`V04_secA6_items13_to_17`), **L1399** (`V22_secB5_item7`).
    - **근거:** 같은 문서의 `§0.1` **L12**는 `"별도 모델 계열(Gemini 4) 독립 세션이 V-eval7에서 수식·코드·범위를 재감사한다"`로 정확히 미래/예정형을 썼고, `campaign_v4_3_1.json` L7/L1774·`MILESTONE_H.md` L3/L204·`freeze/RESULTS.md` L31 모두 동결 시점에 V-eval7이 아직 완료되지 않았음을 명시한다. 그럼에도 아래 세 곳은 동결 전에 이미 V-eval7이 완료·확인된 것처럼 과거형으로 단정한다:
      1. **L55 (§0.3 핵심 결과 1):** `"...C1(referee_v42.check_decode), F13(s4g_referee.py refetch + 공개 submission_B.json), 그리고 적재 시 검증 바이트 실행기(verified_run.py)로 구현되어 V-eval5/V-eval6/V-eval7 스텁·Aer 시험에서 확인되었다"`
      2. **L764 (§A6 항목 14):** `"v4.3/v4.3.1 개정(THEOREM_v4_3.md, THEOREM_v4_3_1.md) 및 V-eval6/V-eval7 검증은 별도 모델 계열인 Antigravity(Gemini 4)가 수행했다"`
      3. **L1399 (§B5 확인하지 않은 것 항목 7):** `"v4.3/v4.3.1 개정과 V-eval6/V-eval7 검증은 Antigravity(Gemini 4)가 교차 모델로 수행했다"`
    - **영향 및 등급 근거:** 암호학적으로 동결된 이론 문서가 아직 수행되지 않은 독립 검증(V-eval7)의 결과를 선제적으로 과거형 "확인되었다"로 기정사실화한 것은 명백한 정직성·사실 기록 결함이며, 특히 L55가 "V-eval7에서 확인되었다"고 단정한 바로 그 `F13(s4g_referee.py refetch + 공개 submission_B.json)`에서 본 V-eval7 감사가 실제 Major 코드 결함(`V7-L2-M1`)을 발견했다.
- **Nit (1건):**
  - **[`V7-L3-N1`] `THEOREM_v4_3_1.md` §B3 필수 보고 문장 틀(L1287)의 구 `"같은 모델"` 문구 잔존 (및 `REPORT_R9.md` 단독 헤더 `L3-N2` 유지)**
    - **위치:** `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md` L1287; `research/r9_robustness/REPORT_R9.md` (미수정).
    - **근거:** `THEOREM_v4_3_1.md` L1287의 모든 보고서 필수 삽입 문구 틀이 여전히 `"이론과 코드는 같은 모델이 쓰고 확인했고 사람 검토는 없다."`로 남아 있어, §0.1·§A6 항목 14·§B5 항목 7의 Claude Opus 5.5 → Antigravity (Gemini 4) 교차 모델 계보 공시와 충돌한다(운영자가 §B3 문장 틀을 그대로 인용하면 부정확한 단일 모델 진술이 된다). 아울러 v4.3.1 범위 밖 파일인 `REPORT_R9.md`의 이전 `L3-N2`도 그대로 유지된다.

---

## 5. 종합 의견 및 조치 권고

1. **현재 동결본(`campaign_v4_3_1.json` `17bec9b8…`)에 대한 평가:**
   - **Blocker 0건.** 직전 V-eval6의 26개 지적 중 23건을 완전히 닫았고, 핵심 수학 상한($9.0\times 10^{-7}$, $9.0\times 10^{-6}$, $2/10!$), `H4-F1`, `prejob_v431.py`, `L1-N3`/`L1-N4`(일반 경로), `MILESTONE_H.md`, `REPORT_R9.md` 위험 공시 모두 건전하다.
   - 그러나 **`V7-L2-M1`** (`referee_v42.export_check()`가 `refetch_B["match"]`와 `public_submission_sha256`을 무시하는 실패-열림 버그)과 **`V7-L3-M1`** (`THEOREM_v4_3_1.md` L55·L764·L1399의 미실행 V-eval7 과거형 단정) 2건의 실제 Major가 존재하므로 최종 판정은 **`SOUND WITH ISSUES`** 다.
2. **하드웨어 실행 전 선택지:**
   - **(권장) 초소형 v4.3.2 패치 및 재동결:**
     1. `protocol42/referee_v42.py`: `export_check()`에서 `refetch.get("match") is True` 필수 검사 + Job B `public_submission_sha256` 및 `sub["ibm_job_id"] == refetch["ibm_job_id"]` 대조 추가, L332–342 죽은 코드 제거(`V7-L2-M1`, `V7-L2-N2`).
     2. `guide/ref/s4g_referee.py` & `s4p_order.py`: `commitments_*`/`shots_*` 경로에도 `H.inside` 적용 + `os.path.samefile` 하드링크 거부, `B43`에 `ibm_job_id` 불일치 → `refetch` exit 1 → `final` `no-conclusion`·SIGMA 비개봉 분기 추가(`V7-L2-M1`, `V7-L2-N1`).
     3. `THEOREM_v4_3_1.md`: L55·L764·L1399를 동결 시점 사실("v4.3 V-eval6까지 확인; v4.3.1은 독립 재감사 예정")로 정정(`V7-L3-M1`), L767/L768 중복 `17` 번호 정리(`V7-L1-N1`), L1287 `"같은 모델"` 틀 수정(`V7-L3-N1`), 잔여 `dupblock_B`/구문구 정리(`V7-L1-N2`, `V7-L1-N3`, `V7-L2-N3`).
   - **(v4.3.1 동결본을 그대로 사용할 경우 필수 운영 주의):** 운영자는 `s4g_referee.py refetch --job B`가 반드시 **`exit 0` 및 `MATCH`** 를 출력한 경우에만 `s4g_referee.py final`을 실행해야 하며(`MISMATCH` 시 절대 `final` 진행 금지), `refetch` 이후 `submission_B.json`을 변경하지 않아야 한다. 또한 `THEOREM_v4_3_1.md` L55·L764·L1399의 "V-eval7 확인" 문구는 본 `verification/v_eval7_parts/AUDIT/RESULTS.md`로 정정·해석해야 한다.

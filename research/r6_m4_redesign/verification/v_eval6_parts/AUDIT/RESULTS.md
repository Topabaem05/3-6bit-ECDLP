# Campaign v4.3 독립 적대적 감사 보고서 (`V-eval6 / AUDIT`)

> **감사자 및 출처 고지 (정직성 기록):** 이 감사는 Claude Opus 5.5 / Fable 5.2 Max가 2026-12-08 03:03 KST 주간 사용량 한도에 도달한 뒤, **별도 모델 계열인 Antigravity (Gemini 4) 독립 세션**이 수행한 3-렌즈(이론·증명 정합성 / 하드웨어 패키지 건전성 / 범위·정직성·모형 외 위험) 적대적 감사다. **사람 검토자는 없으며**, v4.3 판에 대한 Fable 5.2 Max 재검토는 수행되지 않았다. 모든 대상 파일(`campaign_v4_3.json`, `THEOREM_v4_3.md`, `USER_PACKAGE/`, `REPORT_R9.md`, `MILESTONE_H.md`)은 **읽기 전용**으로만 점검했으며 1바이트도 수정하지 않았다.

---

## 1. 총괄 요약 및 렌즈별 판정

**최종 종합 판정: `SOUND WITH ISSUES` (Blocker 0 / Major 9 / Nit 12)**

| 렌즈 | 감사 대상 | 판정 | Blocker | Major | Nit | 핵심 요약 |
|:--|:--|:--|--:|--:|--:|:--|
| **Lens 1** | 이론·증명 vs 동결 코드·등록 (`THEOREM_v4_3.md`, `campaign_v4_3.json`, `provenance.json`) | **`SOUND WITH ISSUES`** | 0 | 4 | 5 | 핵심 수학적 상한($9.0\times 10^{-7}$/키, $9.0\times 10^{-6}$/캠페인, 무작위화 $2/10!$), 6-통계량 F8의 $\mathcal{F}_0$-가측성, `p="NOT COMPUTED"` 이중 폴백, σ 위생 S1–S5, 76개 핀/52개 screen, `THEOREM_v4_2.md`→`THEOREM_v4_3.md` 바이트 재현 모두 건전. 다만 동결 `campaign_v4_3.json`의 잔여 DRAFT/핀 수 오기(`75` vs `76`), `THEOREM_v4_3.md`의 비존재 심볼(`hwlib.load_isa_audit`)·구 v1 필드명(`sealed_map_commitment_sha256`)·`AUDIT_BINDING_NOT_SIGMA` 및 H-D8 (1) 누락·잔여 초안 문구 등 4건의 Major 존재. |
| **Lens 2** | 하드웨어 실행 패키지 (`USER_PACKAGE/` 36파일 vs 동결 `campaign_v4_3.json`) | **`SOUND WITH ISSUES`** | 0 | 2 | 5 | 단일 36파일 고정 패키지, 심볼릭 링크/바이트코드/미고정 파일/v1 도구 모두 0건, `check_user_package.py --show` 통과, `r6env.sh` bash/zsh 문법 통과, 18개 CLI 진입점 `verified_run.py` 부트스트랩 및 94개 안내서 CLI 명령 argparse 100% 일치, `sim_region`(`176.6`/`90.6` µs), `max_reads=30`, 예산표·39개 예행연습 분기 모두 정확. 다만 `OPERATOR_GUIDE_KO.md` §0.6·`CHECKLIST_KO.md`가 존재하지 않는 `MILESTONE_H.md` v4.3 동결 해시 대조를 요구하고, `s4g_referee.py`가 공개 복사본 대신 로컬 `publish/submission_B.json`을 읽는 2건의 Major 존재. |
| **Lens 3** | 범위·정직성·모형 외 위험 (`campaign_v4_3.json`, `THEOREM_v4_3.md`, `OPERATOR_GUIDE_KO.md`, `MILESTONE_H.md`, `REPORT_R9.md`) | **`SOUND WITH ISSUES`** | 0 | 3 | 2 | 시뮬레이션 전용·벤치마크($r=11$)·사람 검토 없음·자동승인 H-D1–H-D8·`REPORT_R9.md` 원시 해시(14/14 일치) 등은 정직하며 과장·허위 주장은 없음. 그러나 `OPERATOR_GUIDE_KO.md`와 `THEOREM_v4_3.md`가 `REPORT_R9.md`의 핵심 모형 외 위험(현실 성공 확률 ~35–65%/~65–85%, 국소 판독 판별기 혼합 $e_{01}\ge 0.45$의 부류 (ii) 붕괴 및 v4.2 차단 후 `0.20–0.80%` 잔존 FC, PRE 사각지대 및 확인된 `prejob_v41.report()` 버그)을 전혀 반영하지 않고, `MILESTONE_H.md`가 v4.1/v4.2 시점에 멈춰 있으며, 안내서·체크리스트에 Claude→Gemini 인수인계 및 v4.3 Fable 미재검토가 빠져 있는 3건의 Major 존재. |

### 대상 무결성 재확인 (감사 전후 불변)

| 대상 파일 | 기대 / 동결 SHA-256 | 감사 확인 |
|:--|:--|:--|
| `w15_campaign_v4_3/campaign_v4_3.json` | `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` | **일치 (불변)** |
| `w15_campaign_v4_3/theory/THEOREM_v4_3.md` | `3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0` | **일치 (불변)** |
| `w14_campaign_v4_2/theory/THEOREM_v4_2.md` | `68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb` | **일치 (원본 불변 보존)** |
| `w15_campaign_v4_3/USER_PACKAGE/` (36파일 `package_tree.digest`) | `2a839499…` (`pins` 76/76, `design_screens` 52/52 일치) | **일치 (0 미스매치, 0 `.pyc`/`__pycache__`)** |

---

## 2. Lens 1 — 이론·증명 정합성 감사 (`SOUND WITH ISSUES`)

### 2.1 검증된 건전 핵심 (수학적·암호학적 유효성 유지)

1. **편집 계보 및 바이트 재현성 (`audit_targeted_deepchecks.py`):**
   - 변경되지 않은 `THEOREM_v4_2.md` (`68c9b361…ccdb`)에 `w15_campaign_v4_3/integrate/out/theory_edits_unified.json` (`b06c7857…`)의 23개 편집(`U01`–`U23`, `apply_v43_theory_edits.py` L40–44의 `U23` 동결 경로 패치 포함)과 3개 머리말 편집(`H01`–`H03`)을 메모리에서 적용한 결과가 디스크의 `THEOREM_v4_3.md` (`3763be90…fcb0`) 및 `provenance.json`과 **바이트 단위로 100% 일치**한다.
   - `U01`–`U23`, `H01`–`H03`에 인용된 축약 SHA-256 토큰 44개를 전수 대조한 결과, 현행 v4.3 고정 파일·역사적 v4.2/v1 파일과 모두 일치하며(역사적 초판 해시 `2c9eb27e…df1459`도 `verification/v_theory42/round1_record.json`에서 확인), 본문에 잔여 `package/guide`, `package/draft`, `campaign_v4_3_DRAFT.json`(U23의 역사적 설명 제외) 깨진 경로는 없다.
   - `campaign_v4_3.json`의 `pins` **76/76**과 `design_screens` **52/52**가 디스크와 0건 불일치로 일치한다.

2. **6-통계량 F8 프로브 규칙의 $\mathcal{F}_0$-가측성 (`s3_probe.py` vs 정리 A3.3 / B0):**
   - `s3_probe.py`의 F8 규칙(`first_1/0`, `pooled_0/1`, `fresh_0/1`)은 표적 회로·표적 키 $\sigma$와 무관한 단일 큐비트 사전 프로브(`PRB_PAT`, `PRB_PATC`)만 읽으며, 분모(`512/1024/5120/5632/5120/5632`)와 `PROBE_DEFAULTS`가 동결 `campaign_v4_3.json`과 정확히 일치하고, `fresh` 통계량이 carry-over를 정확히 제거함을 확인했다(`all_err_fresh == 0`).
   - F8은 데이터 전(pre-data) 차단 전용(blocking-only) 관문이므로 엄밀히 $\mathcal{F}_0$-가측이다. 따라서 `THEOREM_v4_3.md` 정리 A3.3 및 B0의 거짓 인증 상한(키당 $b = 9.0 \times 10^{-7}$, 캠페인당 $9.0 \times 10^{-6}$)이 그대로 유지된다.

3. **`rule_v42_extras.py` v3 + `referee_v42.unseal` 폴백의 정리 B0·B2 보존 (`audit_lens1_theory.py`, `audit_targeted_deepchecks.py`):**
   - `MODULE_VERSION == "3"`, 도달 가능한 65개 $(r, M)$ 조합 전수 검증에서 $p \le 10^{-6} \iff (F' = 0 \land r \ge 8)$ 및 $J \cap \mathrm{DUP}$($r=8, F'=0, n_{\text{blocked}}=2, n_{\text{false\_removed}}=1, n_{\text{correct\_removed}}=1, p = 1/1814400 = 2/10!$, `outcome = "partial (DUPLICATE_KEY)"`)이 정확히 일치한다.
   - `perm_pvalue_or_not_computed`에 `ValueError`, `ArithmeticError`, `ZeroDivisionError`, `RuntimeError`, `TypeError`, `MemoryError`, `RecursionError`를 주입하면 모두 `computed=False, p="NOT COMPUTED", p_float=None`을 반환하고 비등록 예외 문구는 형 이름으로만 축약(redact)되며 `KeyboardInterrupt`(`BaseException`)는 전파된다.
   - `referee_v42.unseal` 호출 중 `target_statuses_v42`가 `compute_p=True`에서 `RuntimeError("SECRET_INTERNAL_PATH_12345")`를 발생시키도록 직접 주입한 테스트에서도, `compute_p=False` 폴백이 표적 상태·`n_correct=8`·`n_false=0`·`outcome="partial (DUPLICATE_KEY)"`을 정상 경로와 완전히 동일하게 유지하면서 `randomisation.p = "NOT COMPUTED"`, `reason = "P_COMPUTATION_RAISED_IN_target_statuses_v42"`를 기록하고 내부 문자열을 노출하지 않았다. 반면 `compute_p=False` 자체(표적 상태 계산)가 실패하면 예외를 전파해 안전 쪽으로 닫힌 실패(fail-closed)를 지킨다.
   - 따라서 정리 B0(차단 전용)와 정리 B2($(U_\sigma), (H_C)$ 아래 $P(\text{computed} \land p \le \alpha \mid \mathrm{Rep}) \le \alpha$, `NOT COMPUTED`에서 $J$를 주장하지 않음)가 모두 보존된다.

4. **σ 위생(S1–S5) 및 `USE_LEDGER.jsonl` 소각 규칙 (`§B4` 요구 3·6·8·10·12):**
   - 서로 다른 `// file id:`를 가진 회로의 `Q3.dumps(transpiled)` 출력이 바이트 동일함을 확인해 `audit_receipt_{A,B}.json`의 `job_isa_digest`가 σ-불변임을 검증했다.
   - `hwlib.sigma_dependent_digests` + `hygiene_scan`은 공개 가능 파일(`return/public/`, `return/SHA256SUMS`, `return/leakscan_public.json`)에서 연산자/ISA 매니페스트 평문·정규 해시, ID별 회로/ISA/QPY 해시, v4.2 전체 런파일 해시, `referee_sealed/` 파일 해시의 전체값 및 12-hex 이상 접두어를 전수 차단한다.
   - `hwlib.load_sigma_checked`와 `s6_package.py`는 표적 데이터 없는 종료·패키징에서 SIGMA 봉인을 열지 않으며(`s6_package.py`는 임시 0700 디렉터리에 PSI + 라벨 불변 결합만 만들고 즉시 삭제), `USE_LEDGER.jsonl`에 `sigma_seal_opened`, `targets_job_submission_intent`, `user_recorded_release`가 행동 직전에 기록(fsync)된다.

### 2.2 Lens 1 발견 사항

#### Blocker (0건)
- 없음.

#### Major (4건)

- **[L1-M1] 동결 `campaign_v4_3.json` (`668b8444…`) 내부에 DRAFT 표기, 미적용 문구, 핀 개수 오기(`75` vs 실제 `76`) 및 자기모순 서술이 그대로 동결됨**
  - **근거:**
    - `w15_campaign_v4_3/campaign_v4_3.json` L18: `"id": "v4.3-DRAFT"` (동결 등록임에도 DRAFT ID 유지).
    - `campaign_v4_3.json` L29 (`amendment.h_d8_items["5"]`): `"theory edits collected & dry-verified in integrate/out/theory_edits_unified.json pending main-session application + Freeze re-hash"` — `THEOREM_v4_3.md`는 이미 적용·동결되었음에도 "미적용(pending)"으로 남아 있음.
    - `campaign_v4_3.json` L1810 (`freeze.pins_rehashed.n_pins`): **`75`**로 기록되었으나 실제 `pins` 항목 수는 **`76`**개임. 원인 확인(`w15_campaign_v4_3/freeze/f3_freeze.py` L639–651): `rehash_claims(d)`가 75핀 DRAFT 상태에서 먼저 실행된 뒤 `build()`가 `analyst_allowlist_v4_3.json`을 76번째 핀으로 추가했기 때문(`checks_after` L535는 76핀 전수를 실제로 검증함).
    - `campaign_v4_3.json` L1184 (`pins_note`): `f3_freeze.py` L331의 문자열 이어붙이기 때문에 `"the active analyst allow-list is ... (v4.2, pinned at the freeze); active analyst allow-list is w15_campaign_v4_3/analyst_allowlist_v4_3.json (pinned at v4.3 freeze)"`로 한 문장 안에서 자기모순됨.
    - `campaign_v4_3.json` L1289 (`theory.v4_2_rule_note.scope`): `"the theory document is THEOREM_v4_2.md (registration theory.supplement)"`로 적어 같은 파일의 `theory.supplement.file = THEOREM_v4_3.md`와 충돌하며, L1043은 `"chain R v4.2"`, L1371은 `"chain R v4.3"`으로 엇갈림.
  - **영향:** 실행 코드의 무결성이나 수학 상한은 깨지 않으나, 동결 등록 JSON 자체가 외부 감사자에게 "초안이 실수로 동결되었거나 핀 1개가 누락되었다"는 오해를 유발하는 메타데이터 결함이다.

- **[L1-M2] `THEOREM_v4_3.md` (`3763be90…`)의 비존재 함수명(`hwlib.load_isa_audit`), 금지된 v1 필드명(`sealed_map_commitment_sha256`), 그리고 `AUDIT_BINDING_NOT_SIGMA`·F13 명세 누락**
  - **근거:**
    - `THEOREM_v4_3.md` `§A6` 항목 16 (L766, 편집 `U05`): 존재하지 않는 함수 **`hwlib.load_isa_audit`** 와 "감사 파일 5종"을 인용함. 실제 함수는 `USER_PACKAGE/guide/ref/hwlib.py` L1208 **`hwlib.load_hardened`** 이며, `hardware_package.hardened_audit.files`는 **7개 파일**을 고정하고 그중 필수 5종(`need`: `isa_audit.py`, `referee_isa_audit.py`, `common.py`, `audit_config.json`, `circuit_audit_w10.py`) 중 3종(`isa_audit.py`, `audit_config.json`, `circuit_audit_w10.py`)을 검증 바이트에서 직접 `exec`/`json.loads`하고 `common.py`·`kf_build.py`는 해시 검증 후 일반 import한다.
    - `THEOREM_v4_3.md` `§B0` 사영 1 (L817): 여전히 v1 필드명 **`sealed_map_commitment_sha256`** 을 인용함. 이 필드는 v2/v4.3에서 `derive_check.py` L207에 의해 명시적으로 **금지(forbidden)** 되었으며 실제 파생 등록은 `sigma_commitment_sha256`, `psi_commitment_sha256`, `operator_manifest_commitment_sha256`, `job_b_pub_order_commitment_sha256`을 사용한다.
    - `referee_v42.py` L312–317(`unseal`)은 SIGMA 개봉 *직후* `binding != true_map`이면 `outcome="no-conclusion", p="NOT COMPUTED", reason="AUDIT_BINDING_NOT_SIGMA"`를 돌려주지만, `THEOREM_v4_3.md` 전체에서 `AUDIT_BINDING_NOT_SIGMA` 언급은 **0건**이다(`§B0` L822의 $\mathrm{Rep}$ 정의와 `§B3` 항목 7 L1228의 $p$ 비계산 목록에서 `AUDIT_BINDING_NOT_SIGMA`와 F13 `export_fidelity` 실패가 모두 빠져 있음).
  - **수학적 평가:** `AUDIT_BINDING_NOT_SIGMA`는 $p$를 억제할 뿐 $p \le \alpha$를 만들지 않으므로 PSI-기반 $\mathrm{Rep}$ 위의 $P(\text{computed} \land p \le \alpha \mid \mathrm{Rep}) \le \alpha$와 정리 B0는 유지된다. 다만 $\{ \text{binding} = \sigma \}$에 *조건부*로 바꾸면 $(H_C)$가 깨지므로, 이론 보충 문서가 이 분기와 그 비조건부 취급을 명시하지 않은 것은 증명-코드 명세 누락이다.

- **[L1-M3] 결정 H-D8 항목 (1)(6-통계량 F8 프로브 재설계 및 `sim_region` 176.6/90.6 µs)이 `THEOREM_v4_3.md`에 완전히 누락됨**
  - **근거:** `THEOREM_v4_3.md` `§0.1` L13은 이 문서를 명시적으로 `결정 H-D8 항목 (2)–(5)`의 보충으로만 한정했고, `§B0.1` L852도 `"탐침 규칙 F1–F12"`만 언급하며 v4.3에서 새로 도입된 `s3_probe.py` F8 6-통계량 정확 계수 규칙(`first_1/0`, `pooled_0/1`, `fresh_0/1`, $\alpha=0.01$)과 그 $\mathcal{F}_0$-가측성을 문서화하지 않았다.
  - **영향:** 본 감사에서 독립적으로 $\mathcal{F}_0$-가측성과 정리 A3.3/B0 불변을 확인했으나, v4.3 동결 등록의 유일한 `theory.supplement`가 v4.3의 핵심 개정 5개 항목 중 첫 번째(H-D8 (1))를 다루지 않는 범위 공백이다.

- **[L1-M4] `THEOREM_v4_3.md` 본문에 "등록하지 않은 초안 / 실행하지 않은 C1" 구문구가 다수 잔존해 H01–H03·U01·U08과 정면 모순됨**
  - **근거:**
    - `§0.3` 핵심 결과 1 (L55): `"v4.2(등록하지 않은 초안)"`, `"이 문서가 실행하지 않은 C1 코드에 기댄다"`.
    - `§B0.1` (L839): `"v4.2 초안의 추가 요소를 보조정리 A3.1의 조건으로 점검한다. 모든 요소는 초안이다(등록 아님, 동결되지 않음)."`
    - `§B1` L945, `§B2` L1007·L1097, `§B3` L1228: `"등록 초안"`, `"등록 초안 조각"` 잔존.
  - **영향:** `§0.1`(H02–H03)과 `U04`/`U08`/`U22`에서 이미 동결·실행 검증되었다고 서술한 내용과 같은 문서 안에서 충돌한다.

#### Nit (5건)

- **[L1-N1]** `THEOREM_v4_3.md` L7이 `"작성일은 2026-12-07이다"`로 남아 있고, `§A6` 항목 14(L764) 및 `§B5` 항목 7(L1396)이 `"같은 모델(Claude)"` 단일 모델 작성 문구를 유지해 `§0.1`의 2026-12-08 Antigravity(Gemini 4) v4.3 개정 이력과 부분적으로 어긋남.
- **[L1-N2]** `dupblock_B.json` 공개 시점 표현의 미세 불일치: `THEOREM_v4_3.md` L1234·L1361 및 `campaign_v4_3.json` L1333은 `dupblock_B.json`이 *공개된 뒤* SIGMA를 연다고 서술하나, 실제 `s4g_referee.py final` (L295–324)은 로컬 `publish/dupblock_B.json`을 기록한 직후 같은 명령 안에서 `open_sigma()`를 호출하고 사용자는 `final` 뒤 `dupblock_B.json`과 `outcome.json`을 함께 공개한다. (`decode_B` 약속값이 이미 공개되어 있고 `dupblock`이 그 결정적 함수이며 SIGMA 공개 열기는 `final` 뒤이므로 암호학적 안전성에는 문제 없음.)
- **[L1-N3]** `hwlib.py` L810(`submit_job`)의 소각 가드는 `u.get("burn") and u.get("attempt_id") != cfg.get("attempt_id")`만 검사하므로, 사용자가 **같은 작업 공간에서** Job B 제출 전에 `s6_package.py --record-burn`을 호출한 경우 같은 시도 안의 Job B 제출을 막지 않는다(`u.get("attempt_id") != ... or u.get("kind") != "targets_job_submission_intent"`가 더 엄격함).
- **[L1-N4]** `s4g_referee.py` L305–334 및 `referee_v42.py` L281: `verdict_due == True`(로컬 `decode_B.json`+`shots_B.json` 존재)이지만 Job B가 C1/F13 실패 또는 `psi_phase`에서 `INVALID`인 경우에도 `unseal()`이 `open_sigma()`를 호출하고 `opened_map.json`을 기록한다. (이미 Job B 제출 시점에 `$INST`가 소각되었고 `Rep`은 PSI 단계에서 확정되므로 보안·이론 위반은 아니나 불필요한 SIGMA 개봉임.)
- **[L1-N5]** `campaign_v4_3.json` 내부에 `THEOREM_v4_2` 인용이 약 22곳(L355, L1296–1297, L1334, L1345, L1348, L1350, L1351, L1630, L1659, L1741 등) 남아 있음(핵심 수학이 불변이므로 치명적은 아니나 v4.3 보충 문서 이름과 혼용됨).

---

## 3. Lens 2 — 하드웨어 실행 패키지 건전성 감사 (`SOUND WITH ISSUES`)

### 3.1 검증된 건전 핵심 (`audit_lens2_package.py`, `audit_targeted_deepchecks.py`)

1. **단일 패키지 위생 및 무결성:**
   - `w15_campaign_v4_3/USER_PACKAGE/`에 정확히 **36개 일반 파일**만 존재(심볼릭 링크 0, 특수 파일 0, `__pycache__`/`.pyc` 0, 미고정 파일 0, 구 v1 재블라인드 도구 0; `REBLIND_V4X_RULE.json` 형식 `r6-reblind-v4x-rule/2`).
   - `check_user_package.py --registration $REG --registration-sha256 $REG_SHA --show` 종료 코드 0 (`PACKAGE OK`, 실행 후 `pycache_prefix` 빈 디렉터리 유지).
   - `tools/r6env.sh`는 `bash -n` 및 `zsh -n` 모두 종료 코드 0.
   - 18개 CLI 진입점 전원이 최상단에 `verified_run.py` 검증 바이트 부트스트랩을 가짐.

2. **CLI 명령 및 수치 전수 교차 검증:**
   - `OPERATOR_GUIDE_KO.md`에서 추출한 **94개 CLI 명령 전수**가 `USER_PACKAGE/guide/ref/*.py`·`secrets/*.py`·`tools/*.py`의 실제 `argparse` 플래그 및 서브커맨드와 **100% 일치**(실패 0건).
   - **시뮬레이션 영역(`sim_region`):** `T1 >= 176.6 µs`, `T2 >= 90.6 µs`, `cz_error_max = 0.00335`, `readout_error_max = 0.05`, `sq_error_max = 0.000375` — `OPERATOR_GUIDE_KO.md`와 `CHECKLIST_KO.md`에서 낡은 숫자(`176.7`, `90.7`, `177`, `91`, 구 cap `133`/`336`/`20`/`30`) **0건**.
   - **사용량 폴링 상한:** 등록 `usage.max_reads = 30`, `read_interval_s = 60`이 안내서의 `seq 1 30` / `sleep 60`과 정확히 일치.
   - **예산·한도 수치:** `budget_v42.py` 계산값과 등록 및 안내서 §4.1/§8/체크리스트 전수 일치 — `rep_delay_max = 1.6007 ms` (안내서 `1.60 ms`, 결합 job `B`), `f9_ratio_max = 1.4314` (`PRE`), 4개 프로브 조합 `min_remaining_table` (`P1`: 465 s, `P1+P1b`: 480 s, `P1+P2`: 484 s, `P1+P1b+P2`: 499 s), 6개 job PUB/shots/cap/예약/비관비용/손익분기 (`P1` 21/21, `P1b` 10/10, `P2` 3/14, `PRE` 35/35, `A` 111/111, `B` 278/278 최소 274; 최악 cap 합 458 s, 예약 합 469 s, 하드 예산 480 s).
   - **예행연습 분기 수:** `rehearsal_v42.py`의 실제 `R.B(...)` 등록 분기 수가 정확히 **39개**(B01–B42)로 안내서(L251)·체크리스트(L13)와 일치.
   - **[사용자만] 작업 분리:** `OPERATOR_GUIDE_KO.md` §0.7 및 `CHECKLIST_KO.md`에서 결정 U-1–U-5, venv 설치, 재블라인드, 공개·재다운로드, IBM 자격 증명, QPU `submit`, 대시보드 확인, API 키 삭제가 명확히 분리됨.

### 3.2 Lens 2 발견 사항

#### Blocker (0건)
- 없음.

#### Major (2건)

- **[L2-M1] `OPERATOR_GUIDE_KO.md` §0.6 (L184) 및 `CHECKLIST_KO.md` (L7)가 존재하지 않는 `MILESTONE_H.md`의 v4.3 동결 해시 대조를 필수 절차로 지시함**
  - **근거:**
    - `OPERATOR_GUIDE_KO.md` L184: `# MILESTONE_H.md의 v4.3 동결 기록(동결 단계가 적은 sha256)과도 같은지 눈으로 확인한다`
    - `CHECKLIST_KO.md` L7: `- [ ] cat $REG_SHA_FILE = shasum -a 256 $REG = MILESTONE_H.md의 v4.3 동결 기록 → export REG_SHA=<값> (§0.6)`
    - 실제 `research/r6_m4_redesign/MILESTONE_H.md`에는 v4.3 동결 기록도, `668b8444…` 해시도 **전혀 존재하지 않는다**(`milestone_has_v43_freeze_sha = false`).
  - **영향:** 운영자가 시작 단계(체크리스트 0장 2번째 항목)를 그대로 수행할 때 체크박스를 완료할 수 없고, 동결 등록이 진짜 정본인지 혼란을 겪게 된다.

- **[L2-M2] `s4g_referee.py` (`refetch` L154, `final` L322) 및 `s4p_order.py` (L74)가 공개 다운로드 복사본이 아닌 로컬 `publish/submission_B.json`을 읽어 등록 명세 및 독스트링과 모순됨**
  - **근거:**
    - `campaign_v4_3.json` L1639 (`operator_chain.export_fidelity.rule`) 및 `s4g_referee.py` 독스트링 L14–15: `"Job B: re-ordered by circuit-metadata ID through the pinned operator_v41, against the PUBLIC submission record"`, L21: `"Local publish/ copies are never used as the public value."`
    - 실제 `s4g_referee.py:public_values()` (L56–83)는 `commitments_<J>.txt`와 `shots_<J>.sha256`만 허용하고 `submission_B.json`을 넘기면 `REFUSED: unknown public file submission_B.json`으로 거부한다. 대신 `refetch()` L154, `final()` L322, `s4p_order.py` L74 모두 로컬 `P["publish"]/submission_B.json`을 직접 읽는다.
  - **보안·정합성 영향 평가:** Job A 이전에 약속된 `seed`(`job_b_pub_order.commitment_sha256`)로 `derive_order(seed, reg)`가 유일하게 고정되고, `refetch`가 IBM 서버 반환 `circuit_metadata.id` 순서를 검증하며 재내보낸 샷 해시를 **공개** `shots_B.sha256`과 대조하므로, 악의적 운영자가 순서를 속여 정리 B0/B2를 깨뜨리는 것은 불가능하다. 그러나 운영자가 공개 장소(gist/저장소)에 올린 `submission_B.json`이 로컬 파일과 다르거나 손상된 경우 심판이 이를 감지하지 못해 사후 제3자 검증(`PUB_ORDER_B.opening.json` 대조)과 불일치할 수 있으며, 등록 규칙·독스트링과 코드가 직접 충돌한다.

#### Nit (5건)

- **[L2-N1]** `OPERATOR_GUIDE_KO.md` L580 오역/산술 방향 반전: `campaign_v4_3.json` `budget.rules` 원문은 `"after a failed pre-job (85 s counted)"`(85초가 이미 **사용·계산됨**)인데, 안내서 L580은 `"약 85 s가 남아 B 최소 cap을 지킬 수 없음"`(**남아 있음**)으로 정반대로 번역함.
- **[L2-N2]** 동결 `USER_PACKAGE/` 안의 고정 문서 2건에 v4.2 DRAFT 문구 잔존:
  - `USER_PACKAGE/rule/RULE_V42_NOTE.md` L3–8: `"상태: 초안(DRAFT)"`, `"작성일 2026-12-07"`, `"코드: rule_v42_extras.py 판 2"`(실제 v4.3은 판 3), `"THEOREM_v4_2.md(v4.2 초안 등록)"`.
  - `USER_PACKAGE/secrets/REBLIND_V4X_RULE.json` L4, L92: `"status": "DRAFT rule for the v4.2 freeze..."`, `"regression_test": "integrate/tools/t_sigma_leak_enum.py"`.
- **[L2-N3]** `USER_PACKAGE/guide/ref/hwlib.py` L1, L68 (`CHAIN = "chain R v4.2 (w14 PART chain)"`), L89 (`DEFAULT_SETTINGS["probe_circuits"]["dir"] = "w14_campaign_v4_2/package/guide/probe_circuits"`)에 구 v4.2 문자열/폴백 경로가 남아 있음(런타임에 `campaign_v4_3.json`의 `operator_chain.settings`로 덮어쓰므로 동작 오류는 없음).
- **[L2-N4]** `OPERATOR_GUIDE_KO.md` L349, L366, L492, L568 및 `CHECKLIST_KO.md` L35에서 v4.3과 동일한 예산·한도 수치를 `"v4.2 값"` / `"v4.2:"`으로 표기함(값 자체는 정확하지만 v4.3 실행자에게 버전 혼선을 줄 수 있음).
- **[L2-N5]** `verified_run.py` L22 독스트링은 `--instance`/`--out`에서 기본 등록 sha256을 출력한다고 적었으나 실제 출력하지 않음; 또한 `api_smoke.py` L13(`guide section 3`)과 `s4a_layout.py` L8(`guide 4.1`)의 구 절 번호 독스트링 참조 2건이 `OPERATOR_GUIDE_KO.md` §0.8 대응표에 누락됨(표준 출력 메시지가 아니라 독스트링에만 존재).

---

## 4. Lens 3 — 범위·정직성·모형 외 위험 감사 (`SOUND WITH ISSUES`)

### 4.1 주요 문서별 정직성 공시 매트릭스 (`audit_lens3_scope.py`)

| 공시 항목 | `campaign_v4_3.json` | `THEOREM_v4_3.md` | `OPERATOR_GUIDE_KO.md` | `CHECKLIST_KO.md` | `MILESTONE_H.md` | `REPORT_R9.md` |
|:--|:--:|:--:|:--:|:--:|:--:|:--:|
| 시뮬레이션 전용 / 모형 안 조건부 | **O** (L7 등) | **O** | **O** | X | **O** (구 v4.1) | **O** |
| 벤치마크($r=11$), 암호해독 아님 | **O** | **O** | **O** | X | **O** | X (범위 특화) |
| 사람 검토 없음 | **O** | **O** | **O** | X | **O** | X (범위 특화) |
| H-D1–H-D8 자동승인·사용자 미확인 | **O** | **O** | **O** | **O** | **O** | X (범위 특화) |
| Claude Opus 5.5 → Antigravity (Gemini 4) 인수인계 | **O** (L7 등) | **O** (H02) | **X** | **X** | **X** | **O** |
| v4.3에 대한 Fable 5.2 Max 재검토 없음 | **O** (L1280) | **O** (H02) | **X** | **X** | **X** | X |
| `REPORT_R9.md` 인용 | **O** (L7, 1줄) | **X** | **X** | **X** | **X** | **O** (14/14 원시 해시 일치) |
| 현실 성공 확률 ~35–65% / ~65–85% | **X** | **X** | **X** | **X** | **X** | **O** |
| 국소 판독 판별기 혼합($e_{01}\ge 0.45$, 부류 (ii) 붕괴, v4.2 후 `0.20–0.80%` 잔존 FC) | **X** | **X** | **X** | **X** | **X** | **O** |
| 표적 전용 키 무관 잡음 한계 | **O** (간접/문서) | **O** | **O** | X | **O** | O (확장 분석) |
| `prejob_v41.report()` L82 `CALZXT_minus_CALZ_err` 누락 버그 | **X** | **X** | **X** | **X** | **X** | **O** |

### 4.2 독립 재현 확인
- **`REPORT_R9.md` 원시 데이터 해시:** `REPORT_R9.md`가 인용한 14개 원시 JSON 산출물의 SHA-256을 디스크에서 재계산한 결과 **14/14 일치(불일치 0건)**.
- **`w13_campaign_v4_1/protocol/prejob_v41.py` L82 버그 독립 재현:** `prejob_v41.report()`를 모의 샷으로 직접 호출한 결과, L82의 `if "CALZ" in out and "CALZXT" in out:` 조건이 실제 딕셔너리 키(`CALZ_err_rate`, `CALZXT_err_rate`)와 불일치하여 **`CALZXT_minus_CALZ_err`가 영원히 출력되지 않음**을 직접 확인했다(반환 키: `CALT_carry`, `CALT_err_rate`, `CALT_iso_at_1_positions`, `CALT_sticky3`, `CALZXT_carry`, `CALZXT_err_rate`, `CALZ_carry`, `CALZ_err_rate`, `KF0_c_ab`). 반면 `campaign_v4_3.json` L306 `calibration_prejob.report_only`는 `"CALZXT - CALZ error rate (crosstalk kappa)"`가 보고된다고 적고 있다.

### 4.3 Lens 3 발견 사항

#### Blocker (0건)
- 없음. (실제 IBM Heron r2 성공을 보장하거나 암호해독으로 과장하는 허위 주장은 어느 문서에도 없으며, `campaign_v4_3.json`·`THEOREM_v4_3.md`·`REPORT_R9.md`의 핵심 출처·범위·자동승인 공시는 정직함.)

#### Major (3건)

- **[L3-M1] `OPERATOR_GUIDE_KO.md`와 `THEOREM_v4_3.md`가 `REPORT_R9.md`의 핵심 모형 외 위험 발견(성공 확률 35–65%/65–85%, 국소 판독 판별기 혼합 $e_{01}\ge 0.45$의 부류 (ii) 붕괴 및 v4.2 후 `0.20–0.80%` 잔존 FC, PRE 사각지대·`prejob_v41.report()` 버그)을 전혀 반영하지 않음**
  - **근거:**
    - `OPERATOR_GUIDE_KO.md`에서 `REPORT_R9`, `35–65%`/`65–85%`, `e01 >= 0.45`, `0.20–0.80%`, `CALZXT_minus_CALZ_err` 버그 모두 **0건**. 실제 QPU 예산을 소비할 하드웨어 운영자가 가장 먼저 읽는 문서에 "시뮬레이션 모형 추정 성공 확률이 일반 날 ~35–65%, 선별 날 ~65–85% 수준"이라는 현실 기대치와 "KAT PASS 및 v4.2 중복 키 차단 이후에도 국소 판독 판별기 혼합($e_{01}\ge 0.45$)에서 `0.20–0.80%`의 거짓 인증이 남을 수 있다"는 경고가 빠져 있다.
    - `THEOREM_v4_3.md` 역시 `REPORT_R9.md` 인용 **0건**이며, `§A6`와 `§B1`에서 표적 전용 키 무관 잡음의 일반적 한계는 적었지만, R9에서 구체적으로 발견된 **국소 판독 판별기 혼합($e_{01}\ge 0.45$)이 부류 (ii)를 깨뜨리고 v4.2 중복 키 차단으로도 0이 되지 않는 구체적 반례(`0.20–0.80%`)**를 싣지 않았다.

- **[L3-M2] `MILESTONE_H.md`가 2026-12-07(v4.1/v4.2 초안) 시점에 멈춰 있어 v4.3 동결, `REPORT_R9.md`, Claude Opus 5.5 → Antigravity (Gemini 4) 인수인계를 전혀 기록하지 않음**
  - **근거:** `MILESTONE_H.md` L3 상단 배너가 여전히 `"현재 상태 (2026-12-07, Fable 5.2 Max 최종 평가 반영) ... 대상: 캠페인 v4.1 ... 결정 H-D7(캠페인 v4.2)에서 고치는 중이다 ... 모든 생산자·검증자·판정자는 같은 모델(Claude)의 별도 세션"`으로 남아 있고 L158(H-D8 결정)에서 끝난다. 프로젝트 마일스톤 정본이 v4.3 동결 상태와 모델 전환 이력을 반영하지 못하며, 이는 `[L2-M1]`의 깨진 해시 대조 지시와도 직결된다.

- **[L3-M3] 사용자 대면 패키지 문서(`OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md`, `RULE_V42_NOTE.md`)에 Claude Opus 5.5 → Antigravity (Gemini 4) 인수인계 및 v4.3 Fable 5.2 Max 미재검토 공시가 누락됨**
  - **근거:** `campaign_v4_3.json` (L7, L1280)과 `THEOREM_v4_3.md` (H02)에는 2026-12-08 03:03 KST 인수인계와 v4.3 Fable 미재검토가 정직하게 적혀 있으나, 사용자가 실제 실행 시 열어 보는 `USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md`, `RULE_V42_NOTE.md`에는 해당 공시가 **0건**이다(`RULE_V42_NOTE.md` L3은 `"작성: Claude 에이전트"`만 명시).

#### Nit (2건)

- **[L3-N1]** `campaign_v4_3.json` L7은 `REPORT_R9.md`를 한 문장으로 인용하지만, L306(`calibration_prejob.report_only`)에 `"CALZXT - CALZ error rate (crosstalk kappa)"`를 그대로 적어 두어 `prejob_v41.py` L82 버그로 인해 해당 지표가 실제 `calib_report.json`에 출력되지 않는다는 점을 명시하지 않았으며, R9의 핵심 수치(~35–65%/~65–85%, $e_{01}\ge 0.45$ `0.20–0.80%`) 요약도 빠져 있음.
- **[L3-N2]** `REPORT_R9.md` 자체는 모형 외 위험·시뮬레이션 한계·인수인계에 대해 매우 정직하나, 단독 문서로 읽을 때를 위한 "사람 검토 없음 / H-D1–H-D8 자동승인 / 암호해독이 아닌 $r=11$ 벤치마크" 문구는 생략되어 있음(다른 상위 문서들에는 포함됨).

---

## 5. 권고 조치 (v4.3 동결물 유지 시 vs v4.3.1 / 비동결 보완 시)

1. **즉시 가능한 비동결 문서 보완 (등록 재동결 없이 가능, `USER_PACKAGE/` 밖):**
   - `MILESTONE_H.md` 상단 배너와 말미에 **v4.3 동결 기록(sha256 `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48`)**, `THEOREM_v4_3.md` (`3763be90…`), `REPORT_R9.md` 요약, 그리고 2026-12-08 03:03 KST Claude Opus 5.5 → Antigravity (Gemini 4) 인수인계 및 v4.3 Fable 미재검토 이력을 추가하면 `[L2-M1]`과 `[L3-M2]`가 즉시 해소된다.
2. **하드웨어 실행 전 v4.3.1 소개정(선택적이지만 강력 권장 — 동결 재해시 필요):**
   - `campaign_v4_3.json`: `amendment.id` → `"v4.3.1"`, `h_d8_items["5"]` 완료 표기, `f3_freeze.py`의 `rehash_claims` 순서를 고쳐 `n_pins == len(pins)`, `pins_note` 자기모순 및 `theory.v4_2_rule_note.scope` 정리(`L1-M1`).
   - `THEOREM_v4_3.md`: `hwlib.load_isa_audit` → `hwlib.load_hardened` (7파일/5필수/3바이트실행), `sealed_map_commitment_sha256` → v2 4종 약속값, `AUDIT_BINDING_NOT_SIGMA`·F13·H-D8 (1) 6-통계량 F8 $\mathcal{F}_0$-가측성 추가, 잔여 초안 문구 제거, `REPORT_R9.md` 국소 판독 판별기 혼합 반례 반영(`L1-M2`, `L1-M3`, `L1-M4`, `L3-M1`).
   - `USER_PACKAGE/`: `s4g_referee.py`와 `s4p_order.py`가 다운로드된 공개 `submission_B.json`을 `--public-file`로 검증하도록 수정(`L2-M2`), `OPERATOR_GUIDE_KO.md`에 `REPORT_R9.md` 위험 요약·인수인계·L580 "85 s 사용" 오역 수정(`L3-M1`, `L3-M3`, `L2-N1`), `RULE_V42_NOTE.md`·`REBLIND_V4X_RULE.json` DRAFT 표기 정리(`L2-N2`), `hwlib.py` L810 같은 시도 소각 가드 보강(`L1-N3`).
   - (선택) `prejob_v41.py` L82의 `CALZ_err_rate`/`CALZXT_err_rate` 키 오타 수정(또는 `calibration_prejob.report_only`에서 `CALZXT_minus_CALZ_err` 미출력 주석 추가).

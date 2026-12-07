# FIXER sigma (캠페인 v4.3, 결정 H-D8 항목 (3)) — 결과 보고

- 작성일: 2026-12-08 · 역할: FIXER sigma · 디렉터리: `research/r6_m4_redesign/w15_campaign_v4_3/fix_sigma/`
- 기준 동결 등록: `w14_campaign_v4_2/campaign_v4_2.json` (sha256 `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3`)
- 기준 정리 문서(읽기 전용): `w14_campaign_v4_2/theory/THEOREM_v4_2.md` (sha256 `68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb`, 편집하지 않음)
- 범위와 제약: 시뮬레이션과 스텁 런타임만 사용했다. IBM에 아무것도 제출하지 않았고, 자격 증명·IBM 계정 호출·`git`을 쓰지 않았다. `w8`–`w14`, `verification/*`, `kf_gap/`, `w15_campaign_v4_3/`의 다른 형제 디렉터리는 수정하지 않았다. 임시 봉인 디렉터리(`/tmp/v43_fix_sigma_*`)는 시험 뒤 모두 삭제했다. `.pyc`·`__pycache__`는 0개다.
- 기계 판독 요약: `results.json` · 재현 명령: `COMMANDS.md` · 통합 패치: `patch.diff` · 등록 변경·§B4 수정안: `out/registration_changes.json`, `out/theorem_b4_edits.json`.

---

## 0. 결론

**결정 H-D8 항목 (3)(V-eval5 H2-f; `THEOREM_v4_2.md` §B4 요구 3, 6, 12)의 σ 위생 강화와 인스턴스 재사용·소각 규칙 구현·검증을 완료했다(`status: "DONE (simulation and stub only)"`).**

- **솔트 없는 σ 의존 값 0건:** 수정된 체인(`testchain/`, `tree/` 반영)에서 예행연습 전체 분기의 반환 묶음 33개와 인스턴스 공개 파일(총 **3개 인스턴스, 36개 공개 가능 집합, 1,588개 파일**)에 대해 **전체 10! × 2! = 7,257,600개 배정**을 열거했다(`out/t3_enum_fixed.json`). 모든 형판 검증 통과(`all_validation_ok = true`), **열거 일치 0건, ID별 적중 0건, σ 복원 가능 0건**이다.
- **v4.2 양성 대조 확인:** 같은 열거 시험을 고정된 v4.2 체인(`w14_campaign_v4_2/integrate/chain`, 읽기 전용)에 돌렸다(`out/t2_v42_control.json`, `out/t3_enum_v42.json`). v4.2에서는 멈춘 시도(`stopped_T1`)의 `return/public/preflight.json`과 `return/SHA256SUMS` 등에서 **열거 일치 3건**(`operator_manifest_v2_dump`, `run_files_digest_v42[0]`, `opened_map_s4g_hwdump`)과 **ID별 적중 52건**(작업 공간당 26건, `isa_hash_next_to_id`)이 검출되었고 **`recovered_equals_sealed = true`**로 봉인 배정이 유일 복원되었다. 또한 v4.2는 멈춘 시도 종료/패키징에서 SIGMA 봉인을 열었고 소각된 인스턴스 재사용을 `PREFLIGHT OK`(exit 0)로 허용했다.
- **단위·음성 대조 시험 8/8 통과(`out/t4_units.json`):** 주입한 10종(전체·16자 접두 20건) 금지 해시 전수 검출(U1), 표적 데이터 없는 상태의 SIGMA 개봉 거부(U2), 다른 시도가 소각한 인스턴스의 Job B 제출 거부(U3), 감사 영수증의 `isa_manifest_sha256` 분리(U4), ISA `.qasm`/`.qpy` 1,054개 파일 ID 미포함 확인(U5), 사전 점검 공개 형식 일치 34/34(U6), 인스턴스 원장 모드 `0600`·ID 미포함(U7), `outcome.json` `sigma_seal` 상태 33/33 일치(U8).
- **예행연습 종료·패키징 전 분기 통과(`logs/r1_rehearsal_all.log`, `out/r1_rehearsal_summary.json`):** `referee_sigma/*`를 모드 `000`으로 막은 상태에서 `package_all` **34/34 통과**(33개 패키징 완료: SIGMA 닫힘 27, 판정 대상 열림 6, 모두 `hygiene_findings = 0`, `leakscan_exit = 0`; 변조 설정 `b04` 1개 정상 거부). 분기 시험은 33/36 통과(v4.2에서 통과하던 32개 전부 + 신규 인스턴스 재사용·소각 분기 `B39` 통과; 실패한 3개 `B10`, `B15`, `B25`는 v4.2부터 있던 `max_reads = 30` 대 3회 읽기 불일치로 V-eval5 P3 / H-D8 (4) `fix_package` 소관).

---

## 1. 구현한 수정 S1–S5

| ID | 대상 파일 | 내용 |
|:--|:--|:--|
| **S1** | `hwlib.py`, `s0_preflight.py` | 실행 파일 목록 형식 `r6-hw-run-files/3`: `hwlib.inventory()`, `operator/preflight.json`, `publish/RUN_FILES.sha256`, `events.jsonl`은 운영자 매니페스트를 **현재 바이트에 대한 솔트 약속값(`manifest_commitment_now`)으로만** 기록한다. 평문 매니페스트 sha256과 그것을 넣은 v4.2식 다이제스트는 실행 기록에 계산·기록하지 않는다. |
| **S2** | `s4c_audit.py`, `s4d_submit.py` | Job A·B의 공개 감사 영수증(`operator/audit_receipt_{A,B}.json`)에서 솔트 없는 σ 함수인 `isa_manifest_sha256`을 제거하고 비공개 `operator/isa/audit_binding_{A,B}.json`(및 `referee_sealed/audit_{A,B}.json`)으로 옮겼다. `s4d_submit.py`는 제출 전 영수증과 `audit_binding_{job}.json`을 함께 검증한다. 영수증의 `job_isa_digest`는 ISA 파일에 새 ID가 없어 σ 불변이므로 유지한다(U5 확인). 공개 `calib_plan.json`을 쓰는 `PRE`는 유지한다. |
| **S3** | `hwlib.py`, `s4g_referee.py`, `s6_package.py` | `hwlib.verdict_due(campaign, ws)`(표적 job B의 `decode_B.json`과 `shots_B.json`이 모두 존재)가 참일 때만 SIGMA 봉인을 열 수 있다(`load_sigma_checked`가 그 외 거부). Job B 데이터가 없는 멈춘 시도의 `s4g_referee.py final`은 빈 SIGMA 사상으로 PSI만으로 판정하고(표적 단계에 닿으면 닫힌 쪽 실패), `opened_map.json`을 쓰지 않으며, `outcome.json`에 `"sigma_seal": "closed (...)"`를 적는다. `s6_package.py`는 SIGMA를 절대 열지 않으며 `opened_map.json`이 없을 때 `referee_sealed/` 안 `0700` 임시 디렉터리에 PSI + 라벨 불변 결합으로 임시 누설 검사 사상을 만들었다가 검사 직후 삭제한다. |
| **S4** | `hwlib.py`, `s0_preflight.py`, `s4d_submit.py`, `s6_package.py`, `OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md` | 명시적 **인스턴스 재사용·소각 규칙**과 사용 원장 `$INST/USE_LEDGER.jsonl`(모드 `0600`, ID·키 없음). 소각 사유(`BURN_KINDS`): `sigma_seal_opened`(개봉 **전** 기록), `targets_job_submission_intent`(Job B `sampler.run` **전** 기록), `user_recorded_release`(`s6_package.py --ws $WS --record-burn "<무엇>"`). `s0_preflight.py`는 소각된 인스턴스의 새 작업 공간을 쓰기 전에 거부하며(`USE_LEDGER.jsonl`과 `--prior-attempt-ws`의 이벤트·의도·job 기록·`opened_map.json`을 다층 검사), `hwlib.submit_job`은 다른 시도가 소각한 인스턴스로의 Job B 제출을 거부한다. |
| **S5** | `hwlib.py`, `s6_package.py`, `OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md` | 반환 묶음 분리: 최상위 `return/SHA256SUMS`는 공개 부분(`return/public/` + `return/leakscan_public.json`)만 나열하고, 비공개 `return/operator_side/`와 `return/referee_sealed/`는 각자 내부에 자기 `SHA256SUMS`를 둔다. `s6_package.py`는 `hwlib.sigma_dependent_digests()`(운영자·ISA 매니페스트의 파일/정규형 sha256, ID별 회로·ISA·QPY 해시, v4.2식 실행 파일 다이제스트, `referee_sealed/` 파일 sha256)를 공개 가능 파일 전체에서 전체 값과 12자 이상 16진 접두로 검색(`hygiene_scan`)하고 `return/sigma_hygiene.json`을 기록하며, 1건이라도 발견되거나 판정 대상 없이 SIGMA가 열렸으면 exit 1로 거부한다. |
| **회귀 도구·예행** | `rehearsal_v42.py`, `tools/t_sigma_leak_enum.py` | 예행연습에 `package` 단계(`package_all`: `referee_sigma/*` 모드 `000`에서 전 분기 종료·패키징 검증)와 `B39`(인스턴스 재사용·소각 규칙)를 추가하고 `B34`가 소각 거부를 확인한 뒤 새 인스턴스로 진행하게 갱신했다. `t_sigma_leak_enum.py` v2는 명명된 공개 집합, v4.2 2차 `run_files_digest_v42` 형판, `opened_map_{s4g,s6v42}` 형판, `isa_hash_next_to_id`, 12자 이상 접두 일치, 집합별 귀속 및 실제 값 대비 형판 검증을 지원한다. |

---

## 2. 검증 결과

### 2.1 출처와 테스트 체인 (`out/p0_provenance.json`, `testchain/BUILD.json`)

- `base/` 복사본 42/42개가 `w14_campaign_v4_2/` 원본과 sha256 일치. 등록 고정 파일 33/33개가 동결 등록 `6a727dda…6df3`의 핀과 일치.
- `testchain/campaign_v4_3_sigmatest.json` (sha256 `2d1851e68555aa89ab0d959b9883de56eff7a1fbc4457c3f7f8f364a0c4954ec`)은 시뮬레이션 전용 테스트 픽스처이며 동결 등록이 아니다.

### 2.2 전체 σ 열거 누설 시험 (10! × 2! = 7,257,600개 배정)

| 대상 | 인스턴스 | 패키징 작업 공간 | 공개 가능 집합 / 파일 | 형판 실행 수 | 전수 열거 | 형판 검증 | 열거 일치 | ID별 적중 | σ 복원 가능 | 비고 |
|:--|--:|--:|--:|--:|:--:|:--:|--:|--:|:--|:--|
| **수정 체인 (`out/t3_enum_fixed.json`)** | 3 | 33 (`b04` 변조 제외 전부) | 36 / 1,588 | 46 (15+15+16) | **true** | **true** | **0** | **0** | **false** | 171.9 s; `instance_0` 30 ws(61.2 s), `instance_1` `b34`(52.6 s), `instance_2` `b39_a1,a2`(58.0 s) |
| **v4.2 양성 대조 (`out/t3_enum_v42.json`)** | 1 | 2 (`happy`, `stopped_T1`) | 3 / 106 | 15 | **true** | **true** | **3** | **52** | **true** | 59.0 s; `recovered_equals_sealed = true`; `happy` 3건+26건, `stopped_T1` 2건+26건 |

- 수정 체인 33개 패키징 작업 공간 목록: `happy`, `b03`, `b06`, `b07`, `b08`, `b09`, `b10`, `b11`, `b12`, `b13`, `b14`, `b15`, `b16`, `b17`, `b18`, `b19`, `b20`, `b21`, `b23`, `b24`, `b25`, `b26`, `b27`, `b27b`, `b28`, `b29`, `b30`, `b31`, `b32`, `b34`, `b37`, `b39_a1`, `b39_a2` (`b04`는 변조된 `run_config.json`이 거부되어 반환 묶음 미생성).
- v4.2 양성 대조(`out/t2_v42_control.json`, `out/t3_enum_v42.json`)에서 확인된 v4.2 결함:
  1. 멈춘 시도(`stopped_T1`)의 `return/public/preflight.json`에 평문 운영자 매니페스트 sha256과 v4.2 전체 실행 파일 다이제스트가 노출(`operator_manifest_v2_dump`, `run_files_digest_v42[0]` 각 1건 일치).
  2. `happy`와 `stopped_T1`의 단일 `return/SHA256SUMS`가 `operator_side/isa/<ID>.{qasm,qpy}`(각 26건)와 `happy`의 `referee_sealed/opened_map.json`(`opened_map_s4g_hwdump` 1건 일치)을 노출.
  3. 멈춘 시도 종료/패키징에서 SIGMA 봉인을 개봉(`sigma_seal_opened_by_closeout_or_package = true`).
  4. 소각된 인스턴스 재사용을 `s0_preflight.py`가 허용(`v42_reuse_of_burned_instance_preflight_exit = 0`, `PREFLIGHT OK`).

### 2.3 단위·음성 대조 시험 (`out/t4_units.json`, 8/8 통과)

| 시험 | 결과 | 핵심 수치 |
|:--|:--:|:--|
| `U1_hygiene_scan_negative_controls` | PASS | 정상 `happy/return/public` 0건; 금지 값 60개·10종 대표 값의 전체(64-hex) 및 16자 접두 주입 20/20건 모두 검출 |
| `U2_sigma_refused_without_verdict_due` | PASS | 검사점 T3(Job A만 분석, Job B 미제출)에서 `load_sigma_checked` 거부(`no verdict is due`), 원장 변경 0 |
| `U3_targets_submission_refused_on_foreign_burn` | PASS | 다른 `attempt_id`로 Job B 제출 시도 시 거부(`BURNED by another attempt`), 더미 샘플러 호출 0, 의도 파일 미생성; 자기 `attempt_id`는 통과 |
| `U4_receipts_without_isa_manifest_hash` | PASS | A·B 영수증에 `isa_manifest_sha256` 없음, 비공개 `audit_binding_{A,B}.json` 존재·일치; PRE는 영수증에 유지 |
| `U5_isa_files_id_free` | PASS | 전체 작업 공간의 ISA `.qasm`·`.qpy` **1,054개** 파일에서 새 ID 출현 **0건** |
| `U6_preflight_public_form` | PASS | 34/34 작업 공간의 `preflight.json`에 절대 경로 키 0, 솔트 약속값 일치, `RUN_FILES.sha256` 공개 형식 다이제스트 일치 |
| `U7_instance_ledger` | PASS | `USE_LEDGER.jsonl` 모드 `0o600`, 새 ID 출현 `false`, `sigma_seal_opened`·`targets_job_submission_intent` 등 소각 기록 10건 확인 |
| `U8_outcome_sigma_seal` | PASS | 33/33 `outcome.json`: 판정 대상 6개(`happy`, `b27`, `b27b`, `b28`, `b29`, `b30`)는 `opened`, 나머지 27개는 모두 `closed` |

### 2.4 전체 예행연습 (`logs/r1_rehearsal_all.log`, `out/r1_rehearsal_summary.json`)

- `happy`: `success` (`steps_ok = true`).
- `branches`: **33/36 통과** (`B34`의 소각 인스턴스 거부 `burned_instance_refused = true` 후 새 인스턴스 진행 통과; 신규 `B39_instance_reuse_rule_sigma_closed_closeout` 통과).
  - 실패 3건(`B10_P1_usage_never_reported`, `B15_prejob_usage_never_DNS`, `B25_UA_unreported_counted_cap_plus_tol`)은 동결 v4.2부터 존재하는 기존 결함(등록 `max_reads = 30` 대 예행 스크립트 3회 읽기 가정, V-eval5 §4.1 P3 / H-D8 (4) `fix_package` 소관)이다.
- `package_all`: **34/34 통과** (`referee_sigma/*` 모드 `000` 상태에서 실행; 33개 패키징 완료, `hygiene_findings = 0`, `leakscan_exit = 0`, `sigma_opened == verdict_due`, `opened_map == verdict_due`; 변조 설정 `b04` 1개 정상 거부).

---

## 3. 변경 파일 목록과 `patch.diff`

`patch.diff` (sha256 `dd99950cdaba4335217eef539666153f3d9d0fb68dacd90906d65744dbb99e5a`, 10개 파일, 1,549행)는 `w14_campaign_v4_2/integrate/` 기준 `-p1`로 깨끗하게 적용되며 `tree/`와 바이트 단위 일치함을 검증했다.

| 대상 파일 (`w14_campaign_v4_2/integrate/` 기준) | 구분 | v4.2 sha256 (앞 12자) | 수정 sha256 (앞 12자) |
|:--|:--|:--|:--|
| `chain/guide/CHECKLIST_KO.md` | 고정 문서 | `34a60c1696c2` | `b1a7e6acc76a` |
| `chain/guide/OPERATOR_GUIDE_KO.md` | 고정 문서 | `d00d1021857a` | `6623b87a99e0` |
| `chain/guide/ref/hwlib.py` | 고정 스크립트 | `fd825c81637f` | `b6440a9468da` |
| `chain/guide/ref/rehearsal_v42.py` | 고정 스크립트 | `6957278dfddd` | `a46ed27aec93` |
| `chain/guide/ref/s0_preflight.py` | 고정 스크립트 | `28eee00be0eb` | `4bf9bbde20bd` |
| `chain/guide/ref/s4c_audit.py` | 고정 스크립트 | `42f86e6ccea8` | `4a046d252d1a` |
| `chain/guide/ref/s4d_submit.py` | 고정 스크립트 | `af67a886244b` | `c9c15bcc9440` |
| `chain/guide/ref/s4g_referee.py` | 고정 스크립트 | `ae19d58fc1c0` | `f426a2232bdc` |
| `chain/guide/ref/s6_package.py` | 고정 스크립트 | `6c9ba7706476` | `7ceaec7c7f5b` |
| `tools/t_sigma_leak_enum.py` | 비고정 회귀 도구 | `2050cd4696a3` | `d3554ebdb9c1` |

---

## 4. 등록 변경 사항 (`out/registration_changes.json`)

- **핀·문서 해시 변경 11건:** `pins.*` 9건(위 고정 파일 9개) + `operator_chain.documents.guide/OPERATOR_GUIDE_KO.md`, `operator_chain.documents.guide/CHECKLIST_KO.md` 2건. (`hardware_package.package_tree` 집계 다이제스트는 다른 H-D8 수정자와 합친 최종 v4.3 트리에서 다시 계산해야 한다; `chain/`에 새 파일은 추가하지 않았다.)
- **정책·규칙 문장 변경 10건:**
  1. `operator_procedure[8]` — 종료 기록의 SIGMA 비개봉 명시.
  2. `operator_procedure[9]` — 모든 공개 가능 파일의 σ 위생, 반환 묶음 분리, 인스턴스 소각 규칙(`USE_LEDGER.jsonl`) 명시.
  3. `operator_chain.run_files_rule` — `r6-hw-run-files/3` 공개 전용 실행 파일 목록과 소각 인스턴스 거부 추가.
  4. `operator_chain.attempt_rules` — 명시적 인스턴스 재사용·소각 규칙(S4) 추가.
  5. `operator_chain.close_out` — 표적 데이터 없는 종료의 SIGMA 비개봉(S3) 및 `s6_package` 임시 스캔 사상·σ 위생 검사(S5) 명시.
  6. `operator_chain.seals.sigma` — `verdict_due` 요건, 열기 전 소각 기록, 종료/패키징의 SIGMA 비개봉 명시.
  7. `operator_chain.sigma_hygiene` (신규 블록) — S1–S5 규칙 요약 구조화.
  8. `reblind_derivation.public_digest_policy` — 멈춘 시도·종료 기록 반환 묶음(`preflight.json`, `audit_receipt_{A,B}`, `SHA256SUMS` 등)과 12자 이상 접두까지 확장.
  9. `reblind_derivation.checks.regression_test` — `t_sigma_leak_enum.py` v2(전 분기 반환 묶음 + 2차 다이제스트·`opened_map`·`isa_hash_next_to_id`·접두 열거) 반영.
  10. `randomisation_statistic.requires_from_other_parts.item_4_reblind` — 공개 가능 파일 전체의 무누설과 소각 규칙 강제 반영.

---

## 5. `THEOREM_v4_2.md` §B4 수정안 (`out/theorem_b4_edits.json`)

주 세션이 H-D8 (5)에서 적용할 정확한 수정안 8건이다. 모든 `old_text`는 `w14_campaign_v4_2/theory/THEOREM_v4_2.md` (sha256 `68c9b361…ccdb`)에서 **정확히 1회** 일치함을 검증했다(정리 수식과 상한 `9.0e-7`, `9.0e-6`, `2/10!`는 변경하지 않는다). 원문 전체 `old_text` / `new_text`는 `out/theorem_b4_edits.json` 및 `out/registration_changes.json`에 있다.

| ID | 위치(행) | 요약 |
|:--|:--|:--|
| `B4-1` | §B4 두 도구 (1292) | 폐기된 판 1 초안과 등록된 판 2(`e3b11324…`)·v4.3 σ 위생 수정(S1–S5)을 구분해 기록 |
| `B4-2` | §B4 `reblind_v4x.py` (1303–1314) | 판 1 결함(V-theory42 B-1)은 역사로 남기고, 판 2 해소(F8·F9)와 v4.2 반환 묶음 누설(V-eval5 H2-f)→v4.3 S1–S5 해소를 정확히 서술 |
| `B4-3` | §B4 보조정리 B4.1 뒤 (1330) | 판 1 및 v4.2 반환 묶음의 위반과 판 2 + v4.3(S1–S5)의 공개 가능 파일 전체 무누설 검증 결과를 구분 서술 |
| `B4-4` | §B4 요구 조건 3 (1338) | 명시적 인스턴스 재사용·소각 규칙(SIGMA 개봉, Job B 제출 의도, `--record-burn` 시 소각; `$INST/USE_LEDGER.jsonl`, `s0_preflight`/`submit_job` 거부; 새 재블라인드 필수) 추가 |
| `B4-5` | §B4 요구 조건 6 (1345) | 적용 범위를 멈춘 시도·종료 기록 반환 묶음과 `preflight.json`·`audit_receipt_{A,B}`·`SHA256SUMS`·12자 접두까지 확장하고 구식 판 1 위반 문장을 v4.3 상태로 갱신 |
| `B4-6` | §B4 요구 조건 8 (1349) | 단일 봉인 읽기 문장을 PSI 봉인(`referee_psi/`, `_psi_only`, Rep 선고정) 구현으로 갱신 |
| `B4-7` | §B4 요구 조건 10 (1353–1354) | 관문·감사의 PSI 분리 및 라벨 불변 결합을 반영하되, 회로를 보유한 운영자·감사의 잔여 σ 계산 가능성(절차적 조건) 유지 |
| `B4-8` | §B4 요구 조건 12 (1360–1363) | 방법 (i) PSI/SIGMA 분리 구현과 `verdict_due` 없을 때 종료·`s6_package`의 SIGMA 비개봉(S3, 임시 `0700` 스캔 사상) 명시 |

---

## 6. 한계와 잔여 경계 (정직한 기록)

1. **시뮬레이션·스텁 한정:** 모든 시험은 스텁 IBM 런타임과 로컬 시뮬레이션에서 수행했으며 실제 IBM 제출은 없다.
2. **예행연습 기존 3분기(`B10`, `B15`, `B25`):** 동결 v4.2의 `max_reads = 30` 대 3회 읽기 불일치(V-eval5 P3)는 H-D8 (4) `fix_package` 소관이므로 이 수정자는 건드리지 않았다. 다만 해당 3개 작업 공간도 `package_all`에서 SIGMA 닫힘·위생 0건·열거 0건으로 모두 검증되었다.
3. **회로 보유자의 절차적 한계:** `r = 11`에서 회로를 가진 운영자·감사 주체는 여전히 키를 고전적으로 계산할 수 있으며, 사용자가 비공개 `operator_side/`·`referee_sealed/`를 실수로 공개한 경우 `--record-burn` 기록은 절차적 책임이다(`THEOREM_v4_2.md` §B4 요구 10).
4. **다른 H-D8 수정자와의 병합:** `hwlib.py`, `s0_preflight.py`, `s4c_audit.py`, `s4d_submit.py`, `s4g_referee.py`, `s6_package.py`, `rehearsal_v42.py`는 `fix_integrity`·`fix_package`와 겹치므로 v4.3 통합 단계에서 패치 병합 뒤 재검증이 필요하다.

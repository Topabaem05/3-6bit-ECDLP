# 캠페인 v4.3 통합 결과 보고서 (결정 H-D8)

- **작성일 (UTC):** 2026-12-07
- **대상 결정:** `MILESTONE_H.md` 결정 H-D8 (항목 1–5)
- **기반 등록(보존·미수정):** `w14_campaign_v4_2/campaign_v4_2.json` (`sha256: 6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3`)
- **이론 보충 문서(보존·미수정):** `w14_campaign_v4_2/theory/THEOREM_v4_2.md` (`sha256: 68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb`)
- **종합 판정:** **ALL PASS (`all_verifications_ok: true`)** — 단일 고정 사용자 패키지 `USER_PACKAGE/`(36개 파일) 및 초안 등록 `campaign_v4_3_DRAFT.json`을 완성하고 6대 필수 검증(V1–V6)과 23건 이론 편집안 순차 검증을 모두 통과했다.

---

## 1. 최종 통합 산출물과 SHA-256

| 산출물 | 경로 | 설명 / 수치 | SHA-256 |
|---|---|---|---|
| 단일 사용자 패키지 | `w15_campaign_v4_3/USER_PACKAGE/` | 정규 파일 **36개** (`guide/`, `protocol42/`, `secrets/`, `rule/`, `tools/`; `draft/` 제외; 바이트코드·심볼릭 링크 0) | tree digest `2a839499f49d9335f9d6924be61d46dceedd4bf0f09759e05030ec2fe51e40ff` |
| v4.3 초안 등록 | `w15_campaign_v4_3/campaign_v4_3_DRAFT.json` (`.sha256`) | `campaign_version: "v4.3-DRAFT"`, 총 **75개** 핀(패키지 36개 포함, 모두 디스크 대조 통과, 구 `w14` 활성 경로 0) | `0ac88bd3a413797b68ae34caad1e3d4e650e74ecd13516c16adb93d3dded3965` |
| 비고정 σ 전수 열거 도구 | `w15_campaign_v4_3/integrate/tools/t_sigma_leak_enum.py` | 패키지 밖에 배치(`USER_PACKAGE/` 미포함), 10! × 2! = 7,257,600 전수 열거 검증용 | — |
| 통합 이론 편집안 | `w15_campaign_v4_3/integrate/out/theory_edits_unified.json` | **23건** 충돌 없는 verbatim 편집안, 메모리 순차 적용 23/23 정확히 1회 일치, 구 `package/` 잔존 0, 원본 미수정 | dry-applied `e643a76223d826e63780de7b0369d6efaefd2078a7a29c1486ab5af9685440a2` |
| 병합 상세 기록 | `w15_campaign_v4_3/integrate/MERGE_LOG.md` | 11개 겹침 파일·분기 ID·도구 정합성·등록·이론 편집 병합 기록 | — |
| 기계 판독 요약 | `w15_campaign_v4_3/integrate/results.json` | V1–V6 및 빌드 보고서 수치 통합 JSON | — |

---

## 2. 4개 Fixer 병합 및 핵심 충돌 해소

4개 읽기 전용 fixer(`fix_probe`, `fix_integrity`, `fix_sigma`, `fix_package`)의 변경을 `w14_campaign_v4_2/integrate/{chain,rule}` 위에 줄 단위로 병합했다(세부 내용: `integrate/MERGE_LOG.md`).

1. **11개 겹침 파일 줄 단위 병합:** 예상된 8개(`hwlib.py`, `s3_probe.py`, `s0_preflight.py`, `s4g_referee.py`, `s5_publish.py`, `rehearsal_v42.py`, `OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md`)에 더해 `fix_integrity`와 `fix_sigma` 사이에서 추가로 겹친 3개(`s4c_audit.py`, `s4d_submit.py`, `s6_package.py`)까지 총 11개 파일을 줄 단위로 병합했다.
2. **`rehearsal_v42.py` 분기 ID 충돌 해소 (`B39`–`B42`):** `fix_package`의 `B39`–`B41`(refetch 및 관문 STOP 종료)을 유지하고, `fix_sigma`의 중복 `B39`를 **`B42_instance_reuse_rule_sigma_closed_closeout`**(`inst_b42`, `b42_a1`/`a2`/`a3`)으로 번호 분리해 총 **39개 실패 분기** + **37개 `package_all`(SIGMA `chmod 000`)**을 모두 보존했다.
3. **`r6env.sh` · `check_user_package.py` · `verified_run.py` · `--phase stubenv` 정합화:**
   - `check_user_package.py`는 표준 라이브러리 전용 사전 검사(루트 오브 트러스트)로 유지해 `verified_run.py` 핀을 포함해 36개 파일을 대조하고, `operator_chain.package_check` 및 `operator_chain.integrity.launcher` 경로(R2)와 비어 있지 않은 `pycache_prefix`(R5)까지 거부하도록 확장했다.
   - `rehearsal_v42.py --phase stubenv`는 `--registration`/`--registration-sha256`을 받아 `verified_run.py --stub-path`를 쓰는 `r6stub()` 함수를 출력하도록 통합해, 수동 리허설도 `_runner.py` 없이 검증 바이트와 새 빈 `0700` `pycache_prefix`로 실행되게 했다.
4. **V6 실측 중 발견한 기존 `s3_probe.py` `offline` CLI 버그 수정:** `s3_probe.py` 387행(`offline` 분기)이 `build()`가 반환한 딕셔너리 `circs`에 `zip(circs, pubs)`를 걸어 `QuantumCircuit` 대신 문자열 키를 `SamplerV2.run()`에 넘기는 기존 결함(`TypeError: circuit must be QuantumCircuit`)을 발견하고 `[(circs[cid], None, s) for cid, s in pubs]`로 수정했다. 수정 뒤 `campaign_v4_3_DRAFT.json`(`0ac88bd3…`)과 `theory_edits_unified.json`을 다시 생성하고 **V1–V6 전체를 새 해시 기준으로 처음부터 재검증**했다.

---

## 3. 6대 필수 검증 결과 (최종 `DRAFT` `0ac88bd3…` 기준)

모든 임시·봉인 작업 디렉터리는 저장소 밖 `/tmp/v43_integrate_*`에만 생성한 뒤 삭제했으며, 모든 Python 실행은 `/Users/topamini/code/양자연구/.venv/bin/python -I -B` (`PYTHONDONTWRITEBYTECODE=1`, 최대 3코어)로 수행했다. IBM 계정·자격 증명·네트워크·git에는 일절 접근하지 않았다.

| 검증 | 스크립트 / 출력 | 결과 | 핵심 지표 | 소요 |
|---|---|---|---|---:|
| **V1. 패키지 점검·읽기 되돌림·`stubenv` UX** | `tests/v1_package_and_ux.py`<br>`out/v1_package_and_ux.json` | **PASS (30/30)** | `check_user_package` 12/12(실제 `USER_PACKAGE` `--show` 통과 + `/tmp` 미러 R1–R5 음성 대조 8건 거부), `readback-instance` 9/9(공개 4파일 통과 + 음성 대조 5건 거부), `--phase stubenv`·`r6stub`·G3–G8·F8 6통계 9/9 | 7.4 s |
| **V2. 필수 리허설 (`r6env.sh`/`r6py`)** | `tests/v2_rehearsal.sh`<br>`out/v2_rehearsal.json` | **PASS (`ok: true`)** | Happy path **`success`** (58단계, **10/10 인증, 거짓 0**, `p = 1/3628800`, C1 A/B 통과, leakscan 통과), 실패 분기 **39/39 PASS** (`B01`–`B32`, `B34`, `B37`–`B42`; `usage_max_reads = 30`), `package_all` **37/37 PASS**(SIGMA `chmod 000`), `$R6_PYCACHE` 파일 0개, 임시 `r6_pyc_*` 잔존 0개 | 381.2 s |
| **V3a. 바이트코드·변조 방어** | `tests/v3_tamper.py`<br>`out/v3_tamper.json` | **PASS (`all_ok: true`)** | A: 26개 전체 `.py` × 2종 위조 `.pyc` **52/52 거부**(위조 실행 **0**), B: 36개 전체 파일 변조 **36/36 거부**(18개 CLI 직접 실행 **18/18 거부**), C: 심볼릭 링크 **9/9 거부**, D: 비고정 파일(`rule/`·`tools/` 포함) **20/20 거부**, E: 작업 공간/인스턴스 바이트코드 **5/5 거부**(`load_config` 4/4), F: 실행기 음성 대조 **8/8 거부**(임시 디렉터리 잔존 0), G: `Guard` 단위 **6/6**, H: v4.2 대조 H2-c2 재현 및 v4.3 차단 확인, I: 적재 시 검증(`protocol42`·`REBLIND_V4X_RULE.json`·K25/K26) **5/5** | 15.5 s |
| **V3b. `p = NOT COMPUTED` 예외 폴백** | `tests/v3_pvalue.py`<br>`out/v3_pvalue.json` | **PASS (`all_ok: true`)** | J1: 19종 예외 × 3깊이 **57/57 `NOT COMPUTED`**(중단 0, 비등록 예외 문구 노출 0, `KeyboardInterrupt`/`SystemExit` 전파, v2 대조 42/42 중단), J2: 5개 캠페인 × 57 **285/285 판정 불변**, J3: `referee_v42.unseal` 폴백 **35/35 판정 불변**(상태 계산 `dup_key_block` 실패는 5/5 안전 중단, v4.2 대조 30/35 중단), J4: 무작위 10,000캠페인 v2=v3 불일치 **0** | 65.4 s |
| **V4. 10! × 2! = 7,257,600 σ 전수 열거** | `tests/v4_sigma_enum.py`<br>`out/v4_sigma_enum.json` | **PASS (`ok: true`)** | 통합 리허설 3개 인스턴스(`inst`, `inst_b34`, `inst_b42`)·패키징된 **36개 전체 작업 공간**(happy + 모든 실패 분기 반환 묶음; `b04`는 변조 `run_config.json`으로 패키징 거부됨) 대상 전수 열거: `all_every_assignment_enumerated: true`, `all_validation_ok: true`, **`total_enumerated_matches: 0`**, **`total_per_id_hits: 0`**, **`sigma_recoverable_anywhere: false`** | 165.3 s |
| **V5. 전체 절차 OC 점검 (통합 `s3_probe.py` + `DRAFT`)** | `tests/v5_oc_check.py`<br>`out/v5_oc_check.json` | **PASS (`ok: true`)** | `laws_own.npz` 정확 법칙, 각 **10,000캠페인**(총 30,000캠페인 / 300,000 표적 표), 통합 `s3_probe.f8_counts` 200회 교차 대조 불일치 **0**:<br>• `K-median`: **1.0000** (목표 ≥ 0.99)<br>• `K-layered`: **1.0000** (목표 ≥ 0.95)<br>• `K-median-x1.5`: **0.9999** (목표 ≥ 0.90; 9,999 success, 1 partial)<br>• 보고 거짓 인증 **0**, ruleS 거짓 **0**, KAT/KF 원시 거짓 **0** | 194.3 s |
| **V6. 실제 오프라인 Qiskit Aer P1 + 회로 스모크** | `tests/v6_aer_smoke.py`<br>`out/v6_aer_smoke.json` | **PASS (`ok: true`)** | `verified_run.py` 경유 실제 Qiskit Aer 검증: `s2_backend --fake` 통과, `s4a_layout` 통과(원시 fake T1 143.5 < 176.6 거부 메시지 확인 포함), **`s3_probe offline --job P1` PASS**(F8 6통계 0/6), **`s3c_calib offline` PRE START**, `s4b_prepare --fake`(17개 전체 회로 `n_bad=0`) + `s4c_audit A/B` `SUBMIT_ALLOWED`(경보 0), Job A ISA QPY 7개 PUB Aer 실행 통과, `hwlib.score_layout` `176.6/90.6` 경계 통과, pycache/tmp 잔존 0 | 145.3 s |

---

## 4. `THEOREM_v4_2.md` 통합 편집안 (`theory_edits_unified.json`)

- `fix_integrity` 16건(`T01`–`T16`), `fix_sigma` 8건(`B4-1`–`B4-8`), `fix_package` 경로 제안(`§0.3`, `§A6` 항목 13·15, `PART B` 머리말, `§B2` 1206행, `§B4`, `§E` 행 47)을 충돌 없이 통합해 **23건(`U01`–`U23`)**으로 정리했다.
- 겹친 구간(1292행, 1303–1314행, 1330행, 1338–1363행)을 병합·세분화하고, 통합 `USER_PACKAGE/` 실제 경로와 최종 `campaign_v4_3_DRAFT.json`(`0ac88bd3…`)의 핀 sha256을 동적으로 주입했다.
- `w14_campaign_v4_2/theory/THEOREM_v4_2.md`를 수정하지 않고 메모리에서 순차 dry-apply하여 **23/23건 모두 원본 및 순차 적용 시 정확히 1회 일치**, 활성 구 `package/` 잔존 0건, 디스크 파일 미수정(`68c9b361…ccdb`)을 확인했다.

---

## 5. 위생 확인 및 Freeze 전 남은 작업

- **저장소 위생:** `w15_campaign_v4_3/` 내 `__pycache__` / `*.pyc` / `*.pyo` **0건** 확인.
- **임시 디렉터리 정리:** `/tmp/v43_integrate_*` 잔존 **0건** 확인.
- **읽기 전용 기준 보존:** `w14_campaign_v4_2/campaign_v4_2.json`(`6a727dda…7df3`), `w14_campaign_v4_2/theory/THEOREM_v4_2.md`(`68c9b361…ccdb`), 및 4개 fixer 디렉터리 모두 미수정.
- **Freeze 전 남은 항목(메인 세션 / Freeze 담당):**
  1. `w15_campaign_v4_3/integrate/out/theory_edits_unified.json`(23건)을 `w14_campaign_v4_2/theory/THEOREM_v4_2.md`에 순차 적용.
  2. 수정된 `THEOREM_v4_2.md`의 새 sha256을 `theory.supplement` 및 `pins`에 반영하고 `campaign_version`을 `"v4.3"`으로 올려 최종 `campaign_v4_3.json` / `.sha256` 동결(필요 시 `U23` 행 47의 등록 파일명 참조를 최종 동결본 이름으로 갱신).

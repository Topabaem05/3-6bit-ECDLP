# FIXER `package` — 캠페인 v4.3 단일 사용자 패키지 및 필수 예행연습 수정 (결정 H-D8 (4))

- 작성일: 2026-12-08 (KST, 2026-12-07 UTC) · 역할: FIXER `package` · 작업 디렉터리: `research/r6_m4_redesign/w15_campaign_v4_3/fix_package/`
- 기반 등록: `w14_campaign_v4_2/campaign_v4_2.json` (sha256 `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3`, `PROVENANCE_COPY_V42.json` 38개 복사·고정값 33/33 일치).
- 시뮬레이션과 스텁 런타임만 사용했다. IBM 제출 0건, 자격 증명 읽기 없음, 네트워크 내려받기 없음, git 명령 없음. `w8`–`w14`, `verification/*`, `kf_gap/`, 형제 FIXER 디렉터리는 수정하지 않았다. 임시·봉인 디렉터리(`/tmp/v43_fix_package_*`)는 모두 삭제했다.

---

## 0. 결론

**결정 H-D8 (4)의 모든 요구를 구현하고 시험(`t1`–`t4`)으로 검증했다 (`ok: true`).**

| 항목 | 결과 | 근거 |
|:--|:--|:--|
| 단일 사용자 패키지(`USER_PACKAGE/`) | 완료 (35개 파일 전부 등록 핀 고정; 낡은 `w14/package/`·v1 재블라인드 도구·`draft/`·`__pycache__` 배제) | `assemble_user_package.py`, `out/assemble_trial.json`, `trial/USER_PACKAGE/` |
| `t1` 필수 예행연습 (`--phase all`, §1.2 (a)) | **PASS** — `"ok": true`, `happy: "success"` (58/58단계, 정답 10/10, 거짓 0, `p = 1/3628800`), 분기 **38/38** (`B10`, `B15`, `B25` 모두 `max_reads=30` 일치; `B39`–`B41` 신규 통과), 전체 312/312단계, 391.2 s, rc 0, 빈 pycache 파일 0개 | `tests/t1_mandatory_rehearsal.sh`, `logs/t1_mandatory_rehearsal.log`, `out/t1_rehearsal.json` |
| `t2` 패키지·등록 검사 (`check_user_package.py`) | **PASS** — **10/10** (정상 C1–C3, 오류 N1–N7: R1 등록 해시, R2 옛 v4.2 등록, R3 미고정·변조 파일, R4 `__pycache__`/`.pyc`/심볼릭 링크, R5 `-B`/`pycache_prefix` 누락) | `tests/t2_package_check.py`, `logs/t2_package_check.log`, `out/t2_package_check.json` |
| `t3` 인스턴스 공개 파일 다시 내려받기 (`readback-instance`) | **PASS** — **9/9** (공개 4파일 OK + `derived_sha256` 일치, 변조·`$INST` 내부·저장소 내부·알 수 없는 파일명·`--instance` 누락 5건 거부) | `tests/t3_readback_instance.py`, `logs/t3_readback_instance.log`, `out/t3_readback_instance.json` |
| `t4` 스텁 수동 따라 하기·UX 검증 (`G3`/`G4`/`G5`/`m3`/`G7`/`G8`) | **PASS** — **9/9** (`--phase stubenv` `r6stub` 생성 및 `--rehearsal` preflight OK, 비예행 스텁·미설치 거부 문구, `s5_publish list`·`shots_PRE` record only, `s3_probe` `PUBLISH NOW` 공개 파일 sha256, pycache 0개) | `tests/t4_stubenv_and_ux.py`, `logs/t4_stubenv_and_ux.log`, `out/t4_stubenv_and_ux.json` |
| 통합 패치·등록 변경 사양 | 생성 및 임시 복사본 `patch -p1` 무결 적용(9/9 파일 바이트 일치) 검증 완료 | `patch.diff`, `out/registration_changes.json` |

---

## 1. 기준선 재현과 복사 출처

1. **원본 출처 검증 (`p0_provenance.py` → `PROVENANCE_COPY_V42.json`):**
   - `w14_campaign_v4_2/campaign_v4_2.json` sha256 `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3` 일치.
   - `w14_campaign_v4_2/integrate/{chain,rule}` 및 등록 파일 38개 복사 (`copy_v42/`), 원본·사본 불일치 0, 체인·규칙 핀 33/33 일치.
2. **v4.2 기준선 실패 재현 (`logs/baseline_v42_B10_B15_B25.log`, `logs/baseline_v42_reblind.log`):**
   - 동결 v4.2 등록 + 고정 `integrate/chain/`에서 `rehearsal_v42.py --only B10,B15,B25` 실행 시 `ok: false`, rc 1, 160.2 s:
     - `B10_P1_usage_never_reported`: `read 3/30`에서 exit 4(기대 1)로 실패.
     - `B15_prejob_usage_never_DNS`: 사용량 대기 중 평가 실패.
     - `B25_UA_unreported_counted_cap_plus_tol`: `job A's usage is not final yet`로 관문 거부.
   - 원인: v4.2 `rehearsal_v42.py`는 예행 등록(`max_reads=3`)을 가정해 3회만 읽었으나, 동결 등록 `operator_chain.settings.usage.max_reads`는 `30`이다.

---

## 2. 단일 사용자 패키지 구조 및 변경·추가 파일

### 2.1 단일 사용자 패키지 구조 (`w15_campaign_v4_3/USER_PACKAGE/`, 35개 핀 고정 파일)

`assemble_user_package.py`가 고정 `w14_campaign_v4_2/integrate/chain/`(31개)과 `integrate/rule/`(2개)에 오버레이를 적용해 아래 단일 디렉터리를 조립한다.

- `guide/`: `OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md`, `probe_circuits/`(6개), `ref/`(16개 스크립트)
- `protocol42/`: `budget_v42.py`, `referee_v42.py`
- `secrets/`: `REBLIND_V4X_RULE.json`(v2 `38ca4205…`), `reblind_v4x.py`(v2 `e3b11324…`), `derive_check.py`(`5d0950dc…`)
- `rule/`: `rule_v42_extras.py`, `RULE_V42_NOTE.md`
- `tools/`: `check_user_package.py`(신규), `r6env.sh`(신규)
- **배제 대상:** `w14_campaign_v4_2/package/**`(σ 누설 v1 재블라인드 도구·`refetch` 누락 안내서), `integrate/chain/draft/*`(미고정 초안 조각), `__pycache__`/`*.pyc`/`*.pyo`.

시험용 조립(`out/assemble_trial.json`):
- 패키지: `w15_campaign_v4_3/fix_package/trial/USER_PACKAGE` (35개 파일)
- 시험 등록: `w15_campaign_v4_3/fix_package/trial/campaign_v4_3_TRIAL.json` (sha256 `d1e4cc482711abbfc97966fb1fa68caaf943b636fbaad40d9aa5664eb74215f9`; 시험 전용, 실제 v4.3 등록은 통합 단계에서 조립).

### 2.2 수정된 파일 (7개, `copy_v42/chain/` 대비 `patch.diff` sha256 `c0e4f4ef0f45…`)

| 파일 (`tree/` 기준) | v4.2 sha256 (앞 12자리) | v4.3 sha256 (앞 12자리) | 핵심 변경 |
|:--|:--|:--|:--|
| `guide/OPERATOR_GUIDE_KO.md` | `d00d1021857a` | `42a02c433f14` | 단일 `USER_PACKAGE/` 선언 및 옛 사본 부록 D 폐기 안내, 실행 순서표, `r6env.sh`/`r6py`(§0.5), `check_user_package.py --show`(§0.6), 사용자만 하는 일 요약(§0.7), 옛 절 번호 대응표(§0.8), G1–G8 반영, `refetch` 절차 및 관문 STOP 사유표(§6.3–§6.4), 수동 스텁(`--phase stubenv`, §1.2 d), 시도당 새 재블라인드 인스턴스(§2·§9) |
| `guide/CHECKLIST_KO.md` | `34a60c1696c2` | `5db6864c2dc4` | `USER_PACKAGE/`, `r6env.sh`/`r6py`, `check_user_package.py --show`, `[사용자만]` 표기, `$RB0` `readback-instance`, `refetch` A/B, G8 `PUBLISH NOW`, 새 인스턴스, 빈 pycache 확인 반영 |
| `guide/ref/rehearsal_v42.py` | `6957278dfddd` | `bad2e12b25b2` | `max_reads()`를 등록에서 읽어 `reread()`로 B10·B15·B25 해결; 모든 자식 프로세스에 `-I -B -X pycache_prefix=<빈 디렉터리>` 강제; happy 경로 관문 결정 `SUBMIT` 검증(m5); 예외 시에도 결과 JSON 항상 기록(B4); `--phase stubenv` 추가(G3); 분기 B39·B40·B41 추가(총 38분기) |
| `guide/ref/s0_preflight.py` | `28eee00be0eb` | `07224a4f9c6b` | 비예행 작업 공간의 런타임 거부 문구를 스텁(`the imported qiskit_ibm_runtime is the rehearsal STUB … guide 1.1 / guide 1.2 (d)`), 미설치(`qiskit-ibm-runtime is not installed …`), 버전 불일치로 명확히 분리(G4·G2) |
| `guide/ref/s3_probe.py` | `17dc357d4e7f` | `3a0a1cf119ce` | `fetch`/`usage`와 `skip` 모두에서 운영자 보고서 해시와 별도로 공개 파일 `PUBLISH NOW: publish/probe_<J>.json (sha256 …)` 출력(G8·m2) |
| `guide/ref/s4g_referee.py` | `ae19d58fc1c0` | `65d51b55e4f6` | `require_refetch()` 추가: `refetch_<job>.json`이 없으면 아무것도 쓰지 않고(시도 정지 없이) `r6py $G/s4g_referee.py … refetch` 명령을 안내하며 거부(G6·B3); 관문 STOP 시 §6.4 표 안내 출력 |
| `guide/ref/s5_publish.py` | `07ba1114993c` | `74b48559acd0` | `readback-instance` 하위 명령 추가(사전 점검 전 `$INST/public/` 4파일 검증, `$INST`/저장소 내부 거부, `derived_sha256` 대조, G5·m1); `list`에 인스턴스 4파일·`refetch_{A,B}.json`·`r6py` 명령 표시; `shots_PRE.sha256` readback을 `record only`로 수정(m3) |

*(참고: 수정이 필요 없는 `s3c_calib.py`, `hwlib.py`, `s6_package.py`, `protocol42/*`, `secrets/*`, `rule/*` 등은 `tree/`에 두지 않아 형제 FIXER와의 불필요한 충돌을 막았다.)*

### 2.3 새로 추가된 파일 (3개)

| 파일 | 위치 | sha256 (앞 12자리) | 역할 |
|:--|:--|:--|:--|
| `tools/check_user_package.py` | `USER_PACKAGE/tools/` (등록 핀 고정, `patch.diff` 포함) | `7f45fb6e1ca2` | §0.6 패키지·등록 검증(R1 등록 sha256, R2 이 디렉터리가 `operator_chain.package`이며 모든 등록 경로가 내부에 위치, R3 모든 일반 파일이 등록 핀과 일치, R4 `__pycache__`/`.pyc`/심볼릭 링크 금지, R5 `-I -B -X pycache_prefix` 강제) + `--show`로 등록 정본 숫자 출력 |
| `tools/r6env.sh` | `USER_PACKAGE/tools/` (등록 핀 고정, `patch.diff` 포함) | `6a5792217c12` | §0.5 bash/zsh 공용 환경 스크립트(`PKG`, `G`, `REG`, `REG_SHA_FILE`, `PY`, `INST`, `RB0`, `WS`, `RH`, `BK`, `R6_PYCACHE`)와 `r6py()` 셸 함수 정의(zsh 단어 분리 문제 해결) |
| `assemble_user_package.py` | `w15_campaign_v4_3/fix_package/` (조립 도구) | `7c30ca2bfc08` | 고정 v4.2 `integrate/{chain,rule}` + 순서 있는 오버레이로 단일 `USER_PACKAGE/`를 결정적으로 조립하고, 등록 경로 재지정·핀 재계산 보고서 출력 |

---

## 3. V-eval5 결함(P1–P3, B1–B4, M1–M4, m1–m5) 및 G1–G8 대응표

| 항목 | V-eval5 지적 | v4.3 `fix_package` 조치 | 검증 |
|:--|:--|:--|:--|
| **P1 / B1** | 낡은 `package/guide/`와 고정 `integrate/chain/` 이중 존재, 미탐지 | 단일 `USER_PACKAGE/`로 통합, 옛 사본 부록 D 폐기 명시, `check_user_package.py` R2·R3가 비등록 사본·미고정·변조 파일 거부 | `t2` (C1–C3, N2–N4) |
| **P2 / B2** | `package/secrets/` v1 재블라인드 도구가 σ 누설 | `USER_PACKAGE/secrets/`는 v2 도구·규칙만 포함(`assemble_user_package.py`가 `w14/package/` 배제), 안내서 §2·부록 D에 v1 폐기 및 `--mode sigma` 사전 금지 명시 | `t1` (`reblind` + `B38`), `out/assemble_trial.json` |
| **P3 / B4 / m5** | 필수 예행연습 `ok: false`(B10·B15·B25 3/30 읽기 불일치), 예외 시 JSON 미작성, 관문 STOP exit 0 미탐지 | `rehearsal_v42.py`가 등록 `max_reads`(30)까지 반복 읽기, happy 관문 `SUBMIT` 직접 확인, 예외 시에도 `rehearsal.json` 기록 | `t1` (`ok: true`, 38/38, happy `success`) |
| **G1 (M2)** | 안내서에 동결 등록 위치·sha256 확인법 부재 | `r6env.sh`가 `REG`/`REG_SHA_FILE` 설정, §0.5–§0.6에 `shasum`·`MILESTONE_H.md` 대조 및 `check_user_package.py --show` 명시 | `t1`, `t2` (C1–C2, N1) |
| **G2 (M3)** | §1.1 운영 venv(PyPI 0.51.0)가 사용자 전용임과 예행 선행 가능 여부 불명확 | §0.7·§1.1·체크리스트에 `[사용자만]` 명시, 예행연습은 설치 전후 모두 실행 가능함을 설명, `s0_preflight.py` 미설치 문구 개선 | `t4` (`G4_missing_runtime_clear_refusal`) |
| **G3 (M1)** | 스텁으로 안내서 수동 따라 하기 방법 부재 | `rehearsal_v42.py --phase stubenv` 추가(`r6stub` 셸 함수 출력), 안내서 §1.2 (d)에 단계 문서화 | `t4` (`G3_*` 2건) |
| **G4 (M1)** | `--rehearsal` 플래그 미문서화, `STUB 0.51.0 != registered pin 0.51.0` 혼란 | `s0_preflight.py` 거부 문구를 스텁/미설치/버전 불일치로 분리하고 `guide 1.1`·`guide 1.2 (d)` 안내, §1.2 (d)·§1.4 문서화 | `t4` (`G4_*` 2건) |
| **G5 (m1, m3)** | 인스턴스 공개 4파일 공개 순서 모순·다시 내려받기 도구 부재, `shots_PRE` 오안내 | `s5_publish.py readback-instance` + `$RB0` 추가, `list`에 인스턴스 4파일·`refetch_{A,B}` 표시, `shots_PRE.sha256` `record only` 수정, §0.4 (1)/(2) 분리 | `t3` (9/9), `t4` (`G5_*`, `m3_*`) |
| **G6 (B3)** | 관문 A `EXPORT_FIDELITY_NOT_CHECKED` STOP 원인·`refetch` 절차 부재 | `s4g_referee.py` `require_refetch()`로 `refetch` 누락 시 기록 없이 거부 + 명령 출력, §6.3 `refetch` 상세·§6.4 관문 STOP 사유표·§7.3 Job B `refetch` 문서화, B39–B41 추가 | `t1` (happy refetch A/B, B39·B40·B41) |
| **G7 (M4)** | `-B` 누락으로 저장소 `.pyc` 생성, zsh 변수 분리 실패 | `r6env.sh`의 `r6py()` 셸 함수(`-I -B -X pycache_prefix=$R6_PYCACHE`), `check_user_package.py` R4·R5, `rehearsal_v42.py` `pycmd()`, `s5_publish.py` `r6py` 출력, 안내서 전 명령 `r6py` 통일 | `t1` (empty pycache 0), `t2` (N5, N7), `t4` (`G7_*`) |
| **G8 (m2)** | 프로브 출력 해시가 운영자 보고서 해시라 공개 파일 `probe_P1.json`과 불일치 | `s3_probe.py` `fetch`/`usage`/`skip`에 `PUBLISH NOW: publish/probe_<J>.json (sha256 …)` 출력 추가, §4.2·체크리스트 §5 반영 | `t4` (`G8_*` 2건) |

---

## 4. 시험 결과 요약

모든 시험은 `/tmp/v43_fix_package_*` 임시 영역에서만 실행했고 실행 직후 임시·봉인 디렉터리를 삭제했다.

1. **`t1_mandatory_rehearsal.sh` (`logs/t1_mandatory_rehearsal.log`, `out/t1_rehearsal.json`):**
   - 안내서 §0.5(`r6env.sh`) → §0.6(`check_user_package.py --show`: 35/35 `PACKAGE OK`, rc 0) → §1.2 (a)(`reblind_v4x.py prepare` rc 0 → `rehearsal_v42.py --phase all`)을 문자 그대로 실행.
   - 결과: **`"ok": true`**, 종료 코드 `0`, 소요 `391.2 s`, `usage_max_reads: 30`.
   - Happy 경로: **58/58단계 통과**, `outcome: "success"`, `n_certified_correct: 10`, `n_false_reported: 0`, `p = "1/3628800"`.
   - 실패 분기: **38/38 통과** (`failed: []`, `errors: []`, 전체 312/312단계 OK).
     - `B10_P1_usage_never_reported`: `usage_reads = 30 == max_reads`, `P1_USAGE_NOT_REPORTED` (21.2 s)
     - `B15_prejob_usage_never_DNS`: `usage_reads = 30`, `P5_USAGE_NOT_REPORTED`, `evaluators_agree = true` (22.2 s)
     - `B25_UA_unreported_counted_cap_plus_tol`: `usage_reads = 30`, `counted_A = 116.0 s` (111 + 5), `cap_B = 278` (7.6 s)
     - `B39_gate_before_refetch_refused_attempt_continues`: `refused_wrote_nothing = true`, 이후 `SUBMIT` (1.8 s)
     - `B40_final_before_refetch_refused_then_success`: `refused_wrote_nothing = true`, 이후 `success` (1.8 s)
     - `B41_gate_stop_closeout_with_A_data_and_package`: `gate_next = STOP`, `outcome = no-conclusion`, 반환 묶음 `SHA256SUMS` 생성 (7.3 s)
   - `files in empty pycache prefix: 0`.
2. **`t2_package_check.py` (`logs/t2_package_check.log`, `out/t2_package_check.json`):**
   - 별도 임시 패키지(`trial_neg/USER_PACKAGE`, 끝에 삭제)에서 **10/10 통과** (`ok: true`, `throwaway_package_deleted: true`): 정상 3건(C1–C3)과 거부 7건(N1 R1 등록 해시 불일치, N2 옛 v4.2 등록 R2, N3 미고정 파일 R3, N4 안내서 변조 R3, N5 `__pycache__`/`.pyc` R4, N6 심볼릭 링크 R4, N7 `-B`/`pycache_prefix` 누락 R5).
3. **`t3_readback_instance.py` (`logs/t3_readback_instance.log`, `out/t3_readback_instance.json`):**
   - **9/9 통과** (`ok: true`, `derived_sha256_matches_instance: true`, `inside_repo_probe_removed: true`): 인스턴스 공개 4파일 정상 확인(`campaign_reblinded.json`이 `INSTANCE.json`의 `derived_sha256`과 일치하는 `--campaign-sha256` 출력) + 오류 5건 거부(변경된 내려받기, `$INST` 내부 경로, 연구 저장소 내부 경로, 허용 외 파일명, `--instance` 누락).
4. **`t4_stubenv_and_ux.py` (`logs/t4_stubenv_and_ux.log`, `out/t4_stubenv_and_ux.json`):**
   - **9/9 통과** (`ok: true`): G3 `--phase stubenv` `r6stub` 생성 및 `--rehearsal` preflight 통과, G4 비예행 스텁 거부·미설치 거부 문구, G5 `s5_publish list`(인스턴스 4파일 + `refetch_{A,B}` + `r6py`), m3 `shots_PRE.sha256` record only, G8 `s3_probe` P1 fetch·P2 skip `PUBLISH NOW` 공개 파일 sha256 일치(운영자 보고서 해시와 구별), G7 빈 pycache prefix 확인.

---

## 5. v4.3 등록 변경 요약 및 형제 FIXER 통합 주의 (`out/registration_changes.json`)

- **경로 재지정 (19개 필드):** `operator_chain.package`, `operator_chain.modules.{budget_v42,referee_v42}.file`, `operator_chain.settings.probe_circuits.dir`, `operator_chain.reblind.{rule_file,tool,checker}`, `operator_chain.runtime.smoke_test`, `reblind_derivation.{rule_file,tool_file,check_file}`, `{duplicate_key_block,randomisation_statistic,outcome_table}.code`, `theory.v4_2_rule_note.note_file`, `hardware_package.source`, `hardware_package.package_tree`, `operator_procedure[0]`, `operator_chain.documents`를 모두 `w15_campaign_v4_3/USER_PACKAGE/...`로 가리킨다.
- **핀 교체:** 옛 `w14_campaign_v4_2/integrate/{chain,rule}/` 핀 33개 제거 → `w15_campaign_v4_3/USER_PACKAGE/` 35개 핀 추가 (`tools/check_user_package.py`, `tools/r6env.sh` 포함; 통합 후 최종 sha256 재계산).
- **권장 문구 갱신 (`out/registration_changes.json` `recommended_text_updates`):**
  1. `operator_chain.publication`: `guide table 0.3` → `guide section 0.4` 및 `readback-instance` 명시.
  2. `operator_chain.export_fidelity.on_failure`: `s4g_referee.py`의 `refetch` 누락 시 기록 없는 선행 거부(`require_refetch`) 설명 추가(`referee_v42.py`의 blocking-only 성질은 유지).
  3. `operator_chain.package_check` 신규 블록: `tools/check_user_package.py` 및 `tools/r6env.sh` 명시.
  4. `hardware_package.deprecated_copies` 신규 블록: `w14_campaign_v4_2/package/` 및 `w14_campaign_v4_2/integrate/chain/` 폐기 명시.
  5. `operator_chain.attempt_rules`: 시도당 새 재블라인드 인스턴스 규칙(H-D8 (3); `fix_sigma`의 사용/소각 문구와 최종 조율).
- **형제 FIXER 통합 주의:** `fix_package/tree/`는 `hwlib.py`, `s3c_calib.py`, `s4c_audit.py`, `s4d_submit.py`, `s6_package.py`, `protocol42/*`, `secrets/*`, `rule/*`를 건드리지 않는다. 반면 `OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md`, `rehearsal_v42.py`, `s0_preflight.py`, `s3_probe.py`, `s4g_referee.py`, `s5_publish.py` 7개 파일은 형제 FIXER(`fix_probe`, `fix_integrity`, `fix_sigma`)와 겹치므로 **오버레이로 덮어쓰지 말고 `patch.diff` 기준으로 줄 단위 병합**한 뒤 `assemble_user_package.py`로 단일 `USER_PACKAGE/`를 조립해야 한다.

---

## 6. `THEOREM_v4_2.md` 수정 제안 (주 세션 H-D8 (5) 반영용)

`w14_campaign_v4_2/theory/THEOREM_v4_2.md`는 읽기 전용이므로 직접 고치지 않았으며, 아래 경로·도구 인용 갱신을 제안한다(`out/registration_changes.json` `theorem_v4_2_suggestions`에 기계 판독 형식으로 수록):

| 행 | 절 | 현재 인용 | 제안 수정 |
|--:|:--|:--|:--|
| 65 | 머리말 이름 대응 | `w14_campaign_v4_2/rule/RULE_V42_NOTE.md` | v4.3 정본 경로 `w15_campaign_v4_3/USER_PACKAGE/rule/RULE_V42_NOTE.md`로 갱신(옛 경로는 v4.2 초안 이력으로 표기) |
| 765 | §A6 항목 13 | `package/guide/OPERATOR_GUIDE_KO.md` §9 | 낡은 비고정 경로를 `w15_campaign_v4_3/USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md` §9로 교체하고 v4.3 §2·§9의 시도당 새 인스턴스 원칙(H-D8 (3)) 반영 |
| 767 | §A6 항목 15 `(INT)` | `package/draft/campaign_v4_2_chain_fragment.json`; "(INT-E) 확인 코드 없음" | `USER_PACKAGE/guide/ref/s4g_referee.py refetch`와 `USER_PACKAGE/protocol42/referee_v42.py`가 `gate`/`final` 전 (INT-E) 다시 가져오기·다시 내보내기 대조를 강제함을 반영(한 사람 방식의 계정 소유자 한계는 유지) |
| 805 | PART B 머리말 | `w14_campaign_v4_2/rule/` v1 sha256 (`4857ba1e…`, `62f4793d…`) | `w15_campaign_v4_3/USER_PACKAGE/rule/` 및 v4.3 고정 sha256으로 갱신(H-D8 (5) / V-eval5 H3H5 지적과 합류) |
| 1329–1330, 1345, 1359, 1363, 1651 | §B4, §E 행 47 | v1 `reblind_v4x.py`(`5a939ec4…`)·`REBLIND_V4X_RULE.json`(`380ca6be…`)의 `operator_manifest_sha256` 누설 및 단일 봉인 서술 | 역사적 v1 초안(`w14/package/secrets/`, 폐기·거부됨)과 v4.3 단일 고정 패키지 `w15_campaign_v4_3/USER_PACKAGE/secrets/`의 v2(`38ca4205…`, `e3b11324…`, `5d0950dc…`: 솔트 약속값, 내장 누설 검사, PSI/SIGMA 이중 봉인 — 요구 12(i) 충족)를 구분해 기술(`fix_sigma`의 반환 묶음 σ 위생 수정과 함께 반영) |

---

## 7. 남은 사용자만 하는 일 및 한계

- **사용자만 하는 일 (`OPERATOR_GUIDE_KO.md` §0.7):** (1) 결정 U-1–U-5 확정, (2) 운영 venv 설치(`qiskit-ibm-runtime==0.51.0`, PyPI), (3) 저장소 밖 재블라인드 및 오프라인 봉인 백업, (4) gist 또는 공개 저장소 공개·다시 내려받기, (5) `getpass`로 IBM 자격 증명 저장(`~/.qiskit/`만), (6) 모든 QPU `submit --confirm <J>` 및 IBM 대시보드 확인, (7) 종료 후 계정 정리 및 API 키 교체, (8) 낡은 `w14_campaign_v4_2/package/` 삭제·보관 여부 결정.
- **한계:** 모든 시험은 스텁 런타임과 `qiskit-aer`로만 수행했다. 실제 `qiskit-ibm-runtime==0.51.0`과 IBM 서버의 혼합 shots 수락·사용량 키·`refetch` 동작은 하드웨어 단계(스모크 시험과 프로브 P1)에서 사용자가 처음 확인한다. 통합 v4.3 등록이 동결되면 병합된 `USER_PACKAGE/` 위에서 필수 예행연습과 초보 운영자 예행을 다시 수행해야 한다.

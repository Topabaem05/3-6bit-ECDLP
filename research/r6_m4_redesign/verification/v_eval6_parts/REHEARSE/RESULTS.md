# V-eval6 REHEARSE — 초보 운영자 예행 (캠페인 v4.3, `USER_PACKAGE`)

- 날짜: 2026-12-07 UTC (2026-12-08 KST) · 역할: 이 패키지를 처음 실행하는 초보 운영자(Fresh Naive Operator). 사람 검토 없음.
- 대상(읽기 전용, 수정 없음):
  - 동결 등록: `research/r6_m4_redesign/w15_campaign_v4_3/campaign_v4_3.json` (시작·끝 sha256 `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48`, `campaign_v4_3.sha256`과 일치)
  - 단일 사용자 패키지: `research/r6_m4_redesign/w15_campaign_v4_3/USER_PACKAGE/` (36개 고정 파일)
  - 안내서·체크리스트: `USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md` (sha256 `57b0962ab9414b4fe838fa58a4dd8f97c3e2df351489c0c663226aebd3b963ff`), `USER_PACKAGE/guide/CHECKLIST_KO.md` (sha256 `f1f5237342fe8c32706557a2b9c28065f20258084a3356d0db12c9b859d88c1a`)
- 엄격한 격리·청결 준수:
  - `w15_campaign_v4_3/fix_*`, `w15_campaign_v4_3/integrate/`는 전혀 읽지 않았다. `verification/v_eval5_parts/REHEARSE/` 및 `verification/v_eval5/VERIFICATION.md`는 본 예행 완주 **이후**에만 G1–G8 대조를 위해 읽었다.
  - 시뮬레이션·스텁 전용. IBM 접속, 자격 증명 읽기, 제출, 네트워크 내려받기, git 명령 모두 `0`건.
  - 모든 임시 작업 공간·봉인 인스턴스·예행 디렉터리·`R6_PYCACHE`는 `/tmp/v43_eval6_rehearse_*`에만 두었고 종료 시 전부 삭제했다(`0`개 잔류, `$HOME` 무오염).
  - 저장소 `w15_campaign_v4_3/` 및 `verification/v_eval6_parts/` 내 `__pycache__`/`.pyc` `0`개, `$R6_PYCACHE` 파일 `0`개.
- 상세 명령 로그: `COMMANDS.md` · 기계 판독 요약: `results.json`.

---

## 0. 판정 (Verdict)

**`PASS`**

- **Blocker: `0`건 · Major: `0`건 · 하드웨어 경로 추측 지점(remaining guess points): `0`건.**
- V-eval5 Blocker **B1–B4 전부 해결**, V-eval5 추측 지점 **G1–G8 전부 해결**(단, G2의 실제 PyPI `qiskit-ibm-runtime==0.51.0` 설치와 IBM 계정은 `[사용자만]` / `[미확인-IBM]` 범위로 안내서에 명확히 분리됨).
- 사전 하드웨어 단계(`r6env.sh` → 등록 sha256 확인 → `check_user_package.py --show` 36/36 핀 → `reblind_v4x.py` → `derive_check.py` → `s5_publish.py readback-instance`), 필수 예행연습(`rehearsal_v42.py --phase all`), 수동 스텁 워크스루(`--phase stubenv` → `r6stub`으로 `preflight`부터 `s6_package`까지 전 단계)가 **안내서 명령 그대로(verbatim) exit 0**으로 완주했다.
- 비차단 경미한 문서/힌트 관찰(Nit/Minor) `3`건(`N1`–`N3`)을 §5에 정직하게 기록했다. 모두 하드웨어 실행을 막지 않으며 운영자가 코드를 열어 추측할 필요가 없다.

---

## 1. 사전 하드웨어 단계 (Verbatim 실행 결과)

안내서 §0.5, §0.6, §2, §0.4(1) 명령을 그대로 실행했다(임시 경로만 `/tmp/v43_eval6_rehearse_*`로 지정).

| 단계 | 명령 요약 | 종료 코드 | 핵심 결과 |
|:--|:--|--:|:--|
| 환경 설정 (§0.5) | `source $R6PKG/tools/r6env.sh` (zsh, `R6_PYCACHE=/tmp/v43_eval6_rehearse_pyc`) | 0 | `PKG`, `G`, `REG`, `REG_SHA_FILE`, `BK=ibm_kingston`, `r6py()` 정상 정의 |
| 등록 해시 (§0.6) | `cat $REG_SHA_FILE` vs `shasum -a 256 $REG` | 0 | 둘 다 `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` 일치 |
| 패키지 확인 (§0.6) | `r6py $PKG/tools/check_user_package.py --registration $REG --registration-sha256 $REG_SHA --show` | 0 | `PACKAGE OK`: 36/36 정규 파일 핀 일치, 바이트코드 없음. 출력 숫자(`caps_s`, `required_remaining_s`, `sim_region` T1 ≥ 176.6 µs / T2 ≥ 90.6 µs, F8 6개 정확 계수 문턱 41/73/583/659/303/357, `usage_reads` 30×60s 등) 안내서 표와 전부 일치 |
| 재블라인드 (§2) | `r6py $PKG/secrets/reblind_v4x.py prepare ... --out /tmp/v43_eval6_rehearse_inst` | 0 | 파생 sha256 `3976a2cb...ddf6d0b`, `n_reblinded: {target: 10, kat: 2, kf: 1}`, `leak_scan.n_unkeyed_sigma_dependent: 0` (공개 잎 1,396개, 금지 다이제스트 29개) |
| 파생 검사 (§2) | `derive_check.py --mode public` 및 `--mode psi --mode operator` (`--mode sigma` 미사용) | 0 / 0 | 둘 다 `PASS`. `rule_is_the_registered_rule: True`, `tool_is_the_registered_tool: True`, `no_unsalted_operator_manifest_field: True`, `n_unclassified_hex: 0`, `psi_has_no_target: True` |
| 공개·다시 받기 (§0.4(1)) | 공개 4파일 `$RB0/` 모의 복사 후 `s5_publish.py readback-instance` × 4 | 0 × 4 | 4파일 모두 `READ-BACK OK`; `campaign_reblinded.json`이 `s0_preflight.py takes: --campaign-sha256 3976a2cb...ddf6d0b` 직접 출력 |
| pycache 점검 | `ls -A $R6_PYCACHE \| wc -l` | 0 | `0` 파일 |

---

## 2. 필수 예행연습 요약 (`rehearsal_v42.py --phase all`)

동결 `campaign_v4_3.json`(`668b8444...`)으로 §1.2(a) 두 명령(`reblind_v4x.py prepare --out $RH/inst` → `rehearsal_v42.py --base $RH/run ... --phase all --out $RH/rehearsal.json`)을 실행했다.

| 항목 | 기대값(안내서 §1.2(a)) | 실측값 | 판정 |
|:--|:--|:--|:--|
| 종료 코드 | `0` | `0` | PASS |
| `"ok"` | `true` | `true` | PASS |
| 소요 시간 | ~10분 | `386.6 s` (~6분 27초) | PASS |
| `"happy"` | `"success"` (10/10 인증, 거짓 0) | `"success"`, `steps_ok: true` (58단계), `n_certified_correct: 10`, `n_false_reported: 0`, `p = "1/3628800"` (`2.7557e-07`), `duplicate.flag: false`, `c1: {A: ok, B: ok}`, `leakscan: true` | PASS |
| 실패 분기 | `39/39` PASS (`B01`–`B42`) | **`39/39` PASS** (`B10` 30/30, `B15` 30/30, `B25` 30/30 포함; `B39`·`B40` refetch 전 거부, `B41` 관문 STOP 종료, `B42` 인스턴스 재사용·소각 규칙 전부 PASS) | PASS |
| `package_all` (SIGMA `chmod 000`) | `n_package_all_ok == n_package_all` | **`37/37` PASS** (36개 정상 패키징: `hygiene_findings: 0`, `leakscan_exit: 0`, 비표적 종료 전부 `sigma_opened: false`·`opened_map: false`; `b04`는 변조 설정 정상 거부 `tampered_config: true`) | PASS |
| `"failed"` / `"errors"` | `[]` / `[]` | `[]` / `[]` | PASS |
| `$R6_PYCACHE` 파일 수 | `0` | `0` | PASS |

---

## 3. 수동 스텁 워크스루 요약 (§1.2(d) `stubenv` → `r6stub`, 끝에서 끝까지)

안내서 §1.2(d)의 `rehearsal_v42.py --phase stubenv`가 출력한 `r6stub()` 함수를 정의하고, 1절에서 만든 새 비소각 인스턴스(`/tmp/v43_eval6_rehearse_inst`, 파생 sha256 `3976a2cb...`)와 작업 공간(`/tmp/v43_eval6_rehearse_manual_ws`)으로 안내서 §1.4–§10의 모든 CLI 명령을 **하나도 빠뜨리지 않고 verbatim 실행**했다.

| 순서 | 단계 (안내서 절) | 실행 명령 요약 (`r6stub`) | 종료 코드 | 핵심 출력 |
|--:|:--|:--|--:|:--|
| 1 | 사전 점검 (§1.4) | `s0_preflight.py --rehearsal ...` / `--recheck` | 0 / 0 | `PREFLIGHT OK` (60 run files, `RUN_FILES.sha256` `ebdfd93d...`), `RECHECK OK` |
| 2 | 공개 목록·다시 받기 (§0.4(2)) | `s5_publish.py list`, `readback RUN_FILES.sha256` | 0 / 0 | 인스턴스 4파일·`refetch_{A,B}.json` 포함 전체 목록 표시; `READ-BACK OK`, `--public-run-files ebdfd93d...` |
| 3 | API 스모크 (§1.2(b)(c)) | `api_smoke.py offline`, `account --backend $BK` | 0 / 0 | `PASS` (6/6), `PASS` (7/7) |
| 4 | 백엔드·배치 (§3) | `s2_backend.py --list`, `--backend $BK`, `s4a_layout.py --snapshot ...` | 0 / 0 / 0 | `BACKEND CHECK OK` (`rep_delay=0.00025 s ≤ 1.601 ms`), 92/92 배치 통과, rank 1 `(2, 38, 26, 1, 37)` `in-sim-region=True` |
| 5 | ISA 준비·감사·시드 (§3) | `s4b_prepare.py`, `s4c_audit.py --job A`, `--job B`, `s4p_order.py check` | 0 × 4 | `PREPARE OK` (17/17 level 1), A·B 등록 감사 clean + 강화 감사 `SUBMIT_ALLOWED` (alarms 0), `SEED OK` |
| 6 | 프로브 (§4) | `s3_probe.py declare --set P1,P1b,P2` + `P1`/`P1b`/`P2` 각각 `build`/`submit`/`fetch` + `readback` | 0 (전부) | 필요 허용량 `499/473/458/439/399/283 s`, 3개 프로브 모두 `PASS failed=[]`; `PUBLISH NOW: publish/probe_<J>.json` sha256이 `readback`과 3/3 일치 |
| 7 | 사전 job PRE (§5) | `s3c_calib.py build` → `s4c_audit.py --job PRE` → `submit` → `fetch` → `evaluate` + `readback` × 2 | 0 (전부) | 감사 clean, 사용량 `9.5 s`, `PRE VERDICT: START [] (evaluators agree True)`, `calib_report.json`·`shots_PRE.sha256` 모두 `READ-BACK OK` (`record only`) |
| 8 | Job A·분석 A (§6.1–6.2) | `s4d_submit.py plan/submit --job A` → `s4e_fetch.py fetch --job A` → `s4f_analyst.py prepare/run --job A` + `readback` × 2 | 0 (전부) | `DONE EXPORTED` (`26.0 s`, `final True`), 분석자 C3 8파일 통과, `shots_A.sha256`·`commitments_A.txt` `READ-BACK OK` |
| 9 | 다시 가져오기·관문·순서 공개 (§6.3) | `s4g_referee.py refetch --job A` (+ `readback refetch_A.json`) → `gate` (+ `readback gate_A.json`) → `s4p_order.py release` | 0 (전부) | `EXPORT FIDELITY job A: MATCH`, `GATE A: RUN_B [] -> next job B: SUBMIT` (`cap_B' = 278 s ≥ 274`), 17 PUB 순서 공개(`identity False`) |
| 10 | Job B·분석 B (§7.1–7.2) | `s4c_audit.py --job B` → `s4d_submit.py submit --job B` → `s4e_fetch.py fetch --job B` → `s4f_analyst.py prepare/run --job B` + `readback` × 3 | 0 (전부) | 재감사 clean, `DONE EXPORTED` (`61.0 s`, `final True`), C3 통과, `shots_B.sha256`·`submission_B.json`·`commitments_B.txt` `READ-BACK OK` |
| 11 | 순서 검증·다시 가져오기·최종 판정 (§7.3) | `s4p_order.py verify` → `s4g_referee.py refetch --job B` (+ `readback`) → `final` (4 `--public-file`) → `s4p_order.py open` + `readback` × 3 + `list` | 0 (전부) | `PUB ORDER verify: ok True`, `EXPORT FIDELITY job B: MATCH`, **`CAMPAIGN OUTCOME: success` (`10/10` CERTIFIED_CORRECT, 거짓 `0`, 중복 `0`, `p = 1/3628800`, `sigma_seal: opened by this final verdict`)**, `s5_publish list` 전 22개(인스턴스 4 + 시도 18) `READY` |
| 12 | 반환 묶음 (§10.1) | `s6_package.py --ws $WS` | 0 | `133 files; leakscan exit 0 (clean, 56 files / 0 findings); sigma hygiene 0 finding(s) over 60 forbidden values (63 files); instance: BURNED` |

### 거부 문구·음성 대조 직접 확인 (§1.2(d), §1.4, §2)

- **소각된 `$RH/inst` 재사용 시도**: `r6stub s0_preflight.py --rehearsal --instance $RH/inst` → exit `1`, `PREFLIGHT REFUSED (nothing written): the instance is BURNED ... make a NEW re-blinded instance (reblind_v4x.py prepare, guide section 2) and a new $WS`.
- **`r6stub`으로 `--rehearsal` 없이 사전 점검**: exit `1`, `PREFLIGHT REFUSED (nothing written): the imported qiskit_ibm_runtime is the rehearsal STUB ... a hardware workspace needs the real qiskit-ibm-runtime 0.51.0 (guide 1.1); a stub walk needs --rehearsal (guide 1.2 (d))` (디렉터리 미생성).
- **`r6py`(.venv, 런타임 미설치)로 `--rehearsal` 없이 사전 점검**: exit `1`, `PREFLIGHT REFUSED (nothing written): qiskit-ibm-runtime is not installed in this Python ... install the registered pin 0.51.0 in the operating venv (guide 1.1)` (디렉터리 미생성).

---

## 4. V-eval5 결함(B1–B4) 및 추측 지점(G1–G8) 대조표

### Blocker B1–B4 상태

| V-eval5 ID | 요약 | v4.3 상태 | 본 예행 검증 근거 |
|:--|:--|:--|:--|
| B1 | 고정되지 않은 `package/guide` 사본 미감지 | **RESOLVED** | 단일 `USER_PACKAGE/`(36파일) 전체 핀 고정; `check_user_package.py` 36/36 `PACKAGE OK`, 부록 D 낡은 사본 금지 명시 |
| B2 | v1 재블라인드 σ 누설 및 사전 SIGMA 개봉 | **RESOLVED** | `reblind_v4x.py` v2 `n_unkeyed_sigma_dependent: 0`, `derive_check --mode public / psi+operator` PASS(SIGMA 미개봉), `sigma_hygiene` 0건(수동 + 예행 36/36) |
| B3 | 관문 A 항상 STOP (`EXPORT_FIDELITY_NOT_CHECKED`) | **RESOLVED** | §6.3·§7.3 `refetch` 절차 명시, 수동 워크스루 `refetch A/B` MATCH → 관문 SUBMIT → 최종 `success`, 예행 `B39`·`B40` PASS |
| B4 | 종료 기록 `TypeError`, 반환 묶음 불가, 예행연습 예외 | **RESOLVED** | `rehearsal_v42.py --phase all` exit 0 `"ok": true`, 39/39 분기 PASS(`B10`·`B15`·`B25` 30/30 읽기), `package_all` 37/37 PASS, `rehearsal.json` 기록 |

### 추측 지점 G1–G8 상태

| V-eval5 ID | 단계 / 내용 | v4.3 상태 | 본 예행 검증 근거 |
|:--|:--|:--|:--|
| **G1** | `REG` 경로와 동결 sha256 미기재 (M2) | **RESOLVED** | `tools/r6env.sh`가 `REG`·`REG_SHA_FILE` 자동 설정; §0.6 `cat $REG_SHA_FILE` = `shasum -a 256 $REG` (`668b8444...`) + `check_user_package.py --show` 확인 |
| **G2** | §1.1 운영 venv PyPI 내려받기·미시험 (M3) | **RESOLVED (범위 명시)** | §0.7·§1.1이 운영 venv(`qiskit-ibm-runtime==0.51.0`) 설치를 `[사용자만]`으로 명확히 분리하고, 예행연습은 설치 전 다른 Python 3.11(`export PY=...`)로 가능함을 안내. 실제 0.51.0·IBM 동작은 부록 C `[미확인-IBM]`으로 정직히 잔류 |
| **G3** | 스텁으로 안내서 따라가기 방법 부재 (M1) | **RESOLVED** | §1.2(d) `rehearsal_v42.py --phase stubenv` → `r6stub()` 함수 문서화. 수동 워크스루 전 단계 verbatim 완주(선택 §1.2(d)의 경미한 경로 재사용 마찰은 §5 N1 참조) |
| **G4** | §1.4 `--rehearsal` 누락·혼란스러운 거부 문구 (M1) | **RESOLVED** | §1.2(d) `--rehearsal` 명시; 스텁/미설치 런타임 거부 문구 둘 다 원인과 절 번호(`guide 1.1`, `guide 1.2 (d)`)를 정확히 안내(§3 음성 대조 확인) |
| **G5** | §0.4 인스턴스 4파일 공개 순서·다시 받기 도구·`list` 누락 (m1) | **RESOLVED** | §0.4(1) `$RB0` + `s5_publish.py readback-instance` 4/4 `READ-BACK OK` (`campaign_reblinded.json`이 `--campaign-sha256` 출력); `s5_publish.py list`에 4파일 + `refetch_{A,B}.json` 모두 표시 |
| **G6** | 관문 A STOP 원인 안내서 진단 불가 (B3) | **RESOLVED** | §6.3 `refetch`→`gate` 순서·거부 동작 + §6.4 관문 STOP 사유 전체 표 제공 |
| **G7** | `-B` 누락·zsh 단어 분리로 저장소 `.pyc` 오염 (M4) | **RESOLVED** | `r6env.sh`의 bash/zsh 공용 `r6py()`(`-I -B -X pycache_prefix=...`) + `verified_run.py` 매 실행 새 빈 0700 `pycache_prefix`; 전 과정 후 `$R6_PYCACHE` `0`개, 저장소 `__pycache__`/`.pyc` `0`개 |
| **G8** | 프로브 fetch 출력 sha256이 공개본과 불일치 (m2) | **RESOLVED** | `s3_probe.py fetch`가 `PUBLISH NOW: publish/probe_<J>.json (sha256 ...)`를 별도 출력하며 `P1`·`P1b`·`P2` 3/3 모두 `readback`과 일치. (V-eval5 `m3` `shots_PRE.sha256` 힌트도 `record only`로 해결됨 확인) |

---

## 5. 새로 발견한 경미한 관찰 (비차단, 추측 지점 0건)

하드웨어 경로와 사전 점검 절차에서 남은 추측 지점은 **`0`건**이다. 초보 운영자 시선에서 포착된 비차단 경미한 마찰/문구 3건만 기록한다.

1. **N1 (Minor — 선택 §1.2(d) 수동 스텁 연습 경로 한정):** `OPERATOR_GUIDE_KO.md` §1.2(d)(279행)과 `rehearsal_v42.py --phase stubenv` 출력 첫 줄이 `--instance $RH/inst`를 가리키는데, 이는 §1.2(a) 필수 예행연습의 인스턴스 경로와 같다. §1.2(a) 직후 `$RH`를 삭제했으면(256행) `$RH/inst`가 없고, 삭제하지 않았으면 §1.2(a)가 `$RH/inst`를 소각(BURNED)했으므로 `s0_preflight.py`가 정상적으로 거부한다. 다만 (a) 하드웨어 경로가 아닌 선택적 연습 경로에 국한되고, (b) `s0_preflight.py`의 거부 문구가 해결 명령(`reblind_v4x.py prepare, guide section 2`)을 즉시 알려 주므로 운영자가 추측할 필요는 없다. (추후 문서 소폭 손질 시 §1.2(d)에 `reblind_v4x.py prepare ... --out $RH/inst_manual` 한 줄을 넣으면 더 매끄럽다.)
2. **N2 (Nit):** 안내서 §0.3(U-5)·§0.6(184행)이 `MILESTONE_H.md`를 언급하지만 상대 경로(`research/r6_m4_redesign/MILESTONE_H.md`)가 적혀 있지 않다. 등록 해시 대조는 `$REG_SHA_FILE`로 완결된다.
3. **N3 (Nit):** `s4d_submit.py submit` stdout 끝 힌트가 `next: s4e_fetch.py --job A` / `--job B`로 하위 명령 `fetch`를 생략했다. 안내서 §6.1·§7.1·부록 A에는 정확한 명령(`r6py $G/s4e_fetch.py --ws $WS fetch --job A/B`)이 기재되어 있어 안내서대로 실행하면 문제없다.

---

## 6. 정리, 청결, 등록 해시 및 한계

- **임시 디렉터리 삭제 완료:** `/tmp/v43_eval6_rehearse_*` (`walk`, `pyc`, `inst`, `rb0`, `rh`, `manual_ws`, `inst2`, `neg1`, `neg2`) 전부 삭제 확인(`REMAINING_TMP=0`). `$HOME/r6_v43_*` 및 `$HOME/.r6_empty_pycache` 미생성 확인(`HOME clean`).
- **바이트코드 청결:** 삭제 전 `$R6_PYCACHE` 파일 `0`개; 저장소 `w15_campaign_v4_3/` 및 `verification/v_eval6_parts/` 내 `__pycache__`·`.pyc` `0`개.
- **동결 등록 무결성:** 종료 시 `shasum -a 256 campaign_v4_3.json` = `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` (시작과 동일).
- **한계(안내서 부록 C와 동일):** 본 예행은 스텁 `qiskit_ibm_runtime`과 `qiskit-aer`로만 수행했다. 실제 PyPI `qiskit-ibm-runtime==0.51.0` 설치(§1.1), 계정 저장(§1.3), 실제 IBM Open Plan 서버의 혼합 shots 수락·사용량 필드·`refetch`·`max_execution_time` 준수는 시뮬레이션 범위 밖(`[사용자만]` / `[미확인-IBM]`)이다. 별도 분석자(U-4)와 공개 저장소 선택지 2는 별도 실행하지 않았다.

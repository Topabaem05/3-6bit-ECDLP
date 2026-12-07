# FIXER integrity (캠페인 v4.3, 결정 H-D8 (2)·(5)) — 결과 보고

- 작성일: 2026-12-08 · 역할: FIXER integrity · 디렉터리: `research/r6_m4_redesign/w15_campaign_v4_3/fix_integrity/`
- 기반 등록: `w14_campaign_v4_2/campaign_v4_2.json` (sha256 `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3`, 시작·끝 불변).
- 정리 문서: `w14_campaign_v4_2/theory/THEOREM_v4_2.md` (sha256 `68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb`, 읽기만 했으며 정정안은 `out/theorem_v4_2_edits.json` 및 §6에 수록).
- 시뮬레이션 전용. IBM 제출·계정 호출·자격 증명 읽기·git 명령 0회. `w8`–`w14`, `verification/*`, `kf_gap/`, 형제 fixer 디렉터리 수정 0건. 임시 스크래치(`/tmp/v43_fix_integrity_*`)는 실행 뒤 모두 삭제함.

## 0. 결론

**결정 H-D8 항목 (2)(바이트코드 우회 차단 및 적재 시 검증 바이트 실행)와 항목 (5)(p-값 계산의 모든 예외 격리 및 `THEOREM_v4_2.md` 정정안)의 모든 요건을 구현하고 검증을 마쳤다.**

| 검증 | 결과 | 핵심 수치 | 근거 |
|:--|:--|:--|:--|
| 변조·바이트코드 시험 (`t2_tamper.py`) | **PASS** (`all_ok: true`, 16.4 s) | A 48/48, B 32/32(직접 실행 18/18), C 7/7, D 17/17, E 5/5(load_config 4/4), F 8/8+대조 OK(잔여 임시 dir 0), G 6/6, H v4.2 H2-c2 재현·v4.3 차단, I 5/5 | `out/t2_tamper.json` |
| p-값 예외 격리 시험 (`t3_pvalue.py`) | **PASS** (`all_ok: true`, 74.8 s) | J1 57/57(v2 대조 42/42 중단), J2 285/285, J3 `unseal` 35/35(상태 실패 5/5는 계속 중단, v4.2 대조 30/35 중단), J4 정상 10,000/10,000 일치 | `out/t3_pvalue.json` |
| 최종 코드 리허설 스팟 (`rehearsal_v42.py`) | **PASS** (`ok: true`, 208.2 s) | happy `success`, 분기 6/6(`B05`, `B24`, `B26`, `B27`, `B30`, `B38`) 모두 `true` (`verified_run.py` 경유) | `out/t5_rehearsal_spot.json` |
| 패치 왕복 검증 (`patch -p1`) | **PASS** | `w14_campaign_v4_2/integrate/{chain,rule}` 사본에 `patch.diff` 적용 시 `work/`와 바이트 단위 완전 일치 | `patch.diff` (`3f641946…e3435`) |
| `THEOREM_v4_2.md` 정정안 검증 | **PASS** | 16건 모든 `old_text`가 원본에서 정확히 1회 유일 일치 | `out/theorem_v4_2_edits.json` |

## 1. 변경·추가 파일과 패치 (`tree/`, `patch.diff`)

`tree/`에는 `w14_campaign_v4_2/integrate/` 대비 변경된 21개 파일과 새로 추가된 1개 파일(`chain/guide/ref/verified_run.py`), 총 22개 파일만 `chain/`·`rule/` 구조대로 담았다(`__pycache__`, `.pyc` 없음).

| 구분 | 파일 (`w14_campaign_v4_2/integrate/` 기준) | 변경 요약 | 새 sha256 |
|:--|:--|:--|:--|
| 추가 | `chain/guide/ref/verified_run.py` | 2단계 무결성 실행기: stage 1(`-I`)이 저장소 밖 0700 빈 임시 디렉터리 생성 → stage 2(`-I -B -X pycache_prefix=<빈 dir>`)가 등록 sha256 검증, `sys.meta_path[0]`에 `Guard`(`VerifiedLoader`) 설치, `hwlib`·패키지·작업공간·인스턴스 점검 후 대상 스크립트를 검증 바이트에서 `compile()`+`exec()` | `fb4efe85…5dbb127` |
| 변경 | `chain/guide/ref/hwlib.py` | `bytecode_problems`, `package_tree_problems`, `boot_problems`, `integrity_problems`, `launcher_cmd`, `fresh_pycache_dir` 추가; `load_config` 매 단계 무결성 재검사; `circuit_bound_keys`의 `reblind_derivation.rule_file` 사용 시 핀 대조(V-eval5 H1H2-5) | `b5899374…d71560` |
| 변경 | `chain/guide/ref/s0_preflight.py` | 쓰기 전 `H.integrity_problems(cfg, campaign, ws)` 검사 및 `__r6_verified__` 부팅 필수화; `preflight.json`에 `verified_boot` 기록 | `8734f6ea…be9e55e` |
| 변경 | `chain/guide/ref/s4f_analyst.py` | 분석자 실행에 `-I -B -X pycache_prefix=<새 빈 0700 dir>` 적용 및 실행 후 빈 디렉터리 검증; `c3_check`의 `lstat` 정규파일/디렉터리 선검사(FIFO 정지 방지, H6 T13); `analyst_command()` 재구성 대조(`run`·`pack`, H6 K25); `record` 전 로컬 `analyst_<job>/` 존재 시 `c3_check` 강제(H6 K26) | `2734c179…ca821a7` |
| 변경 | `chain/guide/ref/s4g_referee.py` | 검증 실행 가드 + `rnd.get('M_obs'), rnd.get('p')` 안전 출력 | `da65316e…8039352` |
| 변경 | `chain/guide/ref/s6_package.py` | 검증 실행 가드 + `leakscan.py`를 `H.launcher_cmd`(`verified_run.py`) 경유 실행 | `a702af32…0d0d5aa` |
| 변경 | `chain/guide/ref/rehearsal_v42.py` | 검증 실행 가드 + 기존 `_runner.py`(`runpy`) 제거, 모든 단계를 `verified_run.py` (`--stub-path`) 경유 실행 | `254aa110…39492e4` |
| 변경 | 나머지 진입점 13개 (`api_smoke.py`, `s2_backend.py`, `s3_probe.py`, `s3c_calib.py`, `s4a_layout.py`, `s4b_prepare.py`, `s4c_audit.py`, `s4d_submit.py`, `s4e_fetch.py`, `s4p_order.py`, `s5_publish.py`, `secrets/derive_check.py`, `secrets/reblind_v4x.py`) | 최상단 검증 실행 가드 삽입(`__r6_verified__` 부재 시 `_os.path.abspath(__file__)` 기준으로 `verified_run.py` 재실행; 단독 실행 `derive_check.py`의 일반 import 우회 H1H2-4 동시 차단) | `out/t0_registration_changes.json` 참조 |
| 변경 | `chain/protocol42/referee_v42.py` | `unseal()`의 `target_statuses_v42` 호출을 `try`/`except Exception`으로 감싸 예외 누출 시 `compute_p=False`로 상태·분류 재계산 후 `p = "NOT COMPUTED"` + `error_type` + `reason` 기록; `public_summary`에 `error_type`, `reason` 필드 포함 | `adea84c2…92a8286` |
| 변경 | `rule/rule_v42_extras.py` | 버전 2 → 3(`MODULE_VERSION = "3"`): `not_computed_record` 신설, `perm_pvalue_or_not_computed`가 모든 `Exception` 포착(`ValueError`/`ArithmeticError` 외에는 예외 형 이름만 공개, `BaseException`은 전파), `target_statuses_v42(..., compute_p=True)` 지원 | `19da1351…c173f5` |

## 2. H-D8 (2) 바이트코드 차단 및 적재 시 검증 결과 (`t2_tamper.py`)

저장소 밖 스크래치 거울(`/tmp/v43_fix_integrity_t2`, 실행 후 삭제)에서 수행한 전체 시험(`out/t2_tamper.json`, `all_ok: true`, 16.4 s) 결과:

- **S (기초 정상 실행)**: `reblind_v4x prepare` → `s0_preflight --rehearsal` (`PREFLIGHT OK`, `verified_boot` 기록, `verified_run.py` 포함 `run_files` 60개) → `s0_preflight --recheck` (`RECHECK OK`) → `derive_check` (`PASS`).
- **A (심은 바이트코드 — 48/48 거부, 위조 실행 0)**: 패키지 내 고정 `.py` 24개 전체(`hwlib`, `protocol42/{budget_v42,referee_v42}`, `secrets/{reblind_v4x,derive_check}`, `guide/ref/*`, `make_probe_qasm`) × 2종(타임스탬프 pyc, 미검사 해시 pyc) = 48건 모두 `REFUSED (integrity)`, 마커 파일 생성 0건.
- **B (파일 변조 — 32/32 거부, 변조 진입점 직접 실행 18/18 거부)**: 패키지 내 모든 고정 파일 +1바이트 변조를 `--recheck`에서 32/32 거부, 그리고 CLI 진입점 18개(`guide/ref` 16개 + `secrets` 2개)를 직접 실행해도 18/18 거부.
- **C (심볼릭 링크 — 7/7 거부)**: 동일 바이트를 가리키는 링크로 교체(`hwlib.py`, `s0_preflight.py`, `referee_v42.py`, `reblind_v4x.py`, `verified_run.py`), 추가 링크, `__pycache__` 링크 모두 거부. (초기 실행에서 `s0_preflight.py` 가드가 `realpath`를 써서 외부 링크 시 `FileNotFoundError`로 빠지던 문제를 `abspath`로 수정하여 `REFUSED (integrity)` 7/7 달성.)
- **D (추가 파일·특수 파일 — 17/17 거부)**: stdlib/라이브러리 가림(`json.py`, `qiskit.py`), 네이티브 확장(`hwlib.cpython-311-darwin.so`), 패키지 디렉터리(`hwlib/`), `sitecustomize.py`, `.pth`, `.DS_Store`, `notes.txt`, 빈 `__pycache__/`, 대문자 `HWLIB.PYC`, FIFO, `secrets/`·`protocol42/`·`probe_circuits/`·`draft/__pycache__/` 추가 항목 전부 거부.
- **E (작업 공간·분석자·인스턴스 — 실행기 5/5, `load_config` 4/4 거부)**: `$WS/analyst_A/__pycache__/kfg_v41.cpython-311.pyc`, `$WS/operator/x.pyc`, `$WS/__pycache__/`, `instance/operator/__pycache__/`, 그리고 바이트코드가 있는 인스턴스의 신규 `s0_preflight`(쓰기 0건) 전부 거부.
- **F (실행기 조건 — 8/8 거부 + 대조 통과, 잔여 임시 디렉터리 0)**: `-I` 누락, stage 2 직접 호출(prefix 없음 / 비어있지 않은 prefix), 저장소 안 `TMPDIR`, 틀린 등록 sha256, 다른 패키지의 등록, 미고정 `draft/` 스크립트 모두 거부; 안내서 방식 `$PY -I s0_preflight.py --recheck` 대조 통과.
- **G (스캔 없이 계층 단독 단위 시험 — 6/6 기대 일치)**: 대조(일반 `-I -B` import)는 위조 `hwlib` pyc를 실제 실행함을 확인; 빈 `pycache_prefix` 단독 무시, `Guard` 단독 무시, `Guard`+`prefix` 무시, 설치 후 파일 변조(TOCTOU) 거부, 패키지 안 미고정 모듈 거부 모두 통과.
- **H (v4.2 양성 대조)**: 동일 위조 `hwlib` pyc가 v4.2 고정 체인(`w14_campaign_v4_2/integrate/chain`)에서는 `-I -B`로 실행됨(H2-c2 재현), v4.3 수정본에서는 실행 0·`REFUSED (integrity)`.
- **I (`protocol42` 적재 시 검증 + V-eval5 추가 마감 — 5/5 통과)**: `budget_v42`·`referee_v42`의 위조 pyc 무시 및 적재 시 TOCTOU 변조 거부(2/2), `hwlib.circuit_bound_keys`의 변조된 `REBLIND_V4X_RULE.json` 거부(H1H2-5), `s4f_analyst.py`의 변조 `analyst_A_prepared.json` 거부(`run`·`pack`, H6 K25) 및 C3 실패 디렉터리의 `record` 거부(H6 K26).

## 3. H-D8 (5) p-값 예외 격리 검증 결과 (`t3_pvalue.py`)

합성 ID(`T00`..`T09`, 봉인 파일·등록 파일 미열람)로 수행한 `out/t3_pvalue.json` (`all_ok: true`, 74.8 s):

- **J1 (예외 19종 × 호출 깊이 3곳 = 57건)**: `ValueError`, `ArithmeticError`, `ZeroDivisionError`, `OverflowError`, `RuntimeError`, `TypeError`, `MemoryError`, `RecursionError`, `KeyError`, `IndexError`, `AttributeError`, `AssertionError`, `NotImplementedError`, `OSError`, `UnicodeError`, `LookupError`, `StopIteration`, `Exception`, 사용자 정의 `Weird`를 `perm_pvalue` / `null_counts` / `hit_counts_permanent`에 주입.
  - v3: 57/57 `p = "NOT COMPUTED"`, 중단 0, `error_type` 일치 57/57, 미등록 예외의 메시지 문자열(`SECRET-...`) 공개 0/57, 요약 필드(`M_obs=8, r=8`) 채움 57/57.
  - `BaseException`(`KeyboardInterrupt`, `SystemExit`): 정상 전파(삼키지 않음).
  - 대조(v2): 미등록 예외 42/42 중단(V-eval5 H3H5 문제 3 재현).
- **J2 (캠페인 5종 × 예외 19종 × 깊이 3곳 = 285건)**: `success`, `partial_r8`, `J_and_DUP`, `two_false`, `none` 전 캠페인에서 표적 상태·중복 차단·개수·결과가 정상 실행과 285/285 동일, `p = "NOT COMPUTED"` 285/285, 중단 0.
- **J3 (`referee_v42.unseal` 통합 시험)**:
  - p 계산 실패 35건(내부 예외 5종 + `target_statuses_v42` 바깥으로 새는 예외 2종 × 캠페인 5종): v4.3 35/35 판정·표적 결과 동일, `p = "NOT COMPUTED"`, 중단 0, `error_type` 35/35 일치, 공개 요약 미등록 예외 문구 노출 0.
  - 상태 계산 자체 실패(`dup_key_block` 예외) 5/5: 안전 쪽 실패로 계속 중단.
  - 대조(v4.2 `referee_v42` + rule v2): 30/35 중단.
- **J4 (무결함 동등성)**: 무작위 캠페인 10,000건(중복 8,250, 비중복 1,750, seed `20261208`)에서 v2와 v3의 전체 결과 사전 차이 **0**.

## 4. 리허설 결과 확인 (`logs/t5_rehearsal_stdout.txt` 및 최종 스팟 리허설)

- 기존 로그 `logs/t5_rehearsal_stdout.txt` 확인 결과:
  - `B24_UA_above_cap_B_not_submitted`는 **실패가 아니라 통과(`true`, 6.3 s)**였다.
  - 실패한 분기 3건은 `B10_P1_usage_never_reported`, `B15_prejob_usage_never_DNS`, `B25_UA_unreported_counted_cap_plus_tol`이며, happy path는 `"success"`, 나머지 **32/35 분기가 모두 통과**했다.
  - 원인: `fix_integrity` 변경 때문이 아니라 **v4.2에 이미 존재하던 `rehearsal_v42.py`의 3회 읽기 가정 vs 동결 등록 `operator_chain.settings.usage.max_reads = 30` 불일치(V-eval5 P3)**다. 로그 10–11행(`waiting for the usage report (read 3/30)`), `w14_campaign_v4_2/integrate/i3_e2e.py`(17행)·`i3_suite.py`(5–6행)와 동일하며, 이 3개 분기 수정은 결정 H-D8 (4) `fix_package` 담당 범위(`fix_package/tree/guide/ref/rehearsal_v42.py`에서 `reread()`로 수정 완료)이므로 패치 충돌을 피하기 위해 `fix_integrity`에서는 중복 수정하지 않았다.
- 최종 코드(`abspath` 가드, `circuit_bound_keys`, `s4f_analyst` K25/K26, `verified_run.py` 모듈 import 수정)와 갱신된 테스트 등록(`d5b5d573…957`)으로 스팟 리허설(`out/t5_rehearsal_spot.json`)을 재실행해 `ok: true`, `happy: "success"`, `B05`·`B24`·`B26`·`B27`·`B30`·`B38` 6/6 통과를 확인했다.

## 5. 등록 변경 목록 (`out/t0_registration_changes.json`)

동결 v4.2 등록(`6a727dda…6df3`) 대비 이 fixer의 변경 사항:
- 필드 변경 **27건**:
  - `duplicate_key_block.module_sha256` → `19da13511ead6372fcafe1a03b83e8bff73157850c3a72e854d74e4520c173f5`
  - `randomisation_statistic.module_sha256` → `19da13511ead6372fcafe1a03b83e8bff73157850c3a72e854d74e4520c173f5`
  - `operator_chain.modules.referee_v42.sha256` → `adea84c2c4bbfe230299d267068cc017275260148e6aa41883329711292a8286`
  - `reblind_derivation.tool_sha256` → `b2f49c8c75ac863ea66b01f1717e1ef48f49173cab550a6fb0563b23d1326b84`
  - `reblind_derivation.check_sha256` → `5ac33980fa81525731595cec304293671473a15e0ed0eedc412cbf384fb10105`
  - `pins.<package>/guide/ref/verified_run.py` (신규 핀) → `fb4efe85a0a8c229404ea8662c618324d7f03f04dfa331b96a42844465dbb127`
  - 나머지 변경 파일 21개의 `pins.*` 항목 갱신(전문은 `out/t0_registration_changes.json` 참조)
- `hardware_package.package_tree`(`root`, `n_files`, `digest`): 최종 v4.3 패키지 조립 뒤 재계산 필요(`guide/ref/verified_run.py` 추가로 파일 수 +1).
- 다른 fixer(`fix_probe`, `fix_sigma`, `fix_package`)가 같은 파일(`hwlib.py`, `s0_preflight.py`, `s3_probe.py`, `s4g_referee.py`, `s6_package.py`, `rehearsal_v42.py` 등)을 함께 수정하므로, 최종 v4.3 등록 동결 시 통합본 파일의 최종 sha256과 최종 패키지 경로로 핀을 재계산해야 한다.

## 6. `THEOREM_v4_2.md` 정정안 (주 세션 적용용)

`w14_campaign_v4_2/theory/THEOREM_v4_2.md`(sha256 `68c9b361…ccdb`)는 읽기만 했으며 수정하지 않았다. 주 세션이 바로 적용할 수 있도록 총 **16건의 원문 `old_text` → `new_text`**를 `out/theorem_v4_2_edits.json`에 저장했고, 16건 모두 원본에서 정확히 1회만 나타남을 확인했다. 수학적 정리·상한(키당 $9.0\times 10^{-7}$, 캠페인 $9.0\times 10^{-6}$, 무작위화 $2/10!$)은 바뀌지 않는다.

| ID | 위치 | 행 | 요약 |
|:--|:--|--:|:--|
| `T01` | §0.1 상태 | 17 | 등록 개정 항목 (1)–(3)이 v4.2/v4.3 고정 사본에 반영됨을 명시 |
| `T02` | §0.3 이름 대응 | 65 | `RULE_V42_NOTE.md`(`8e6b14ff…`)·`rule_v42_extras.py` v3(`19da1351…`) 정합성 갱신 |
| `T03` | §A6 항목 15 `(INT)` | 767 | C1 + F13(`INT-E`) + v4.3 `verified_run.py`(`fb4efe85…`) 적재 시 검증 및 바이트코드 차단 반영 |
| `T04` | §A6 항목 16 `G_A` | 768 | C2 감사 코드 적재 시 검증 + v4.3 `verified_run.py` 반영 |
| `T05` | PART B 머리말 | 805 | `rule_v42_extras.py` v1(`62f4793d…`) 인용을 v3(`19da1351…`)·`RULE_V42_NOTE.md`(`8e6b14ff…`)로 갱신 |
| `T06` | §B0 기호 | 829 | 단일 봉인 서술을 PSI/SIGMA 2봉인 분리(고침 F9, V-eval5 H2-d)로 갱신 |
| `T07` | §B0.1 표 C1 행 | 848 | C1 + F13(`INT-E`) + v4.3 `verified_run.py` 코드 무결성 반영 |
| `T08` | §B2 따름정리 B2.2 아래 | 1160 | `r3_jdup.py` 실측(`J ∩ DUP` 15건, 15/15 (B2.23) 만족) 반영 |
| `T09` | **§B3 사전 등록 항목 3** | **1226** | **핵심(H-D8 (5))**: 구 초안 `ValueError` 중단 서술을 `rule_v42_extras.py` v3(모든 `Exception` → `NOT COMPUTED` + `error_type`) + `referee_v42.unseal` 이중 방어(`compute_p=False` 재계산)로 갱신 |
| `T10` | §B3 보고 문장 틀 | 1285 | F13 다시 가져오기(`INT-E`, 한 사람 계정 단서) 반영 |
| `T11` | §B4 두 도구 | 1292 | `reblind_v4x.py`, `REBLIND_V4X_RULE.json`, `derive_check.py` v2/v4.3 해시·폐기 v1 구분 |
| `T12` | §B4 `reblind_v4x.py` 서술 | 1307–1314 | v2 솔트 약속값·10!×2! 열거 0건·PSI/SIGMA 2봉인·v4.3 `fix_sigma` 위생 반영 |
| `T13` | §B4 보조정리 B4.1 아래 | 1330 | V-eval5 H2-e 변이 시험(6,282 변형 차이 0) 반영 |
| `T14` | §B4 요구 6·8·10·12 | 1345–1363 | 요구 6·8·10·12를 v2/v4.3 구현 상태(2봉인 분리, 라벨 불변 감사, σ 위생)에 맞게 갱신 |
| `T15` | §B5 확인하지 않은 것 1–2 | 1392–1393 | V-eval5 확인 완료 항목과 남은 한계(실제 IBM 재조회·v4.3 재검증) 구분 |
| `T16` | §E 표 행 47 | 1651 | 인용 sha256 표에 v4.3 `fix_integrity` 모듈 해시 추가(최종 동결 시 통합본 해시로 치환) |

> 참고: 최종 v4.3 조립 시 다른 fixer 변경이나 패키지 루트 이동이 반영되면 `T05`, `T11`, `T16`의 경로·sha256은 최종 통합·동결 값으로 치환해야 한다.

## 7. 한계 및 위생

- **로컬 루트 오브 트러스트**: `guide/ref/verified_run.py` 자체는 최초 실행 전 사용자가 `shasum -a 256`으로 공개 등록의 `pins[<package>/guide/ref/verified_run.py]`와 대조해야 한다(가이드·체크리스트에 반영 필요).
- **스텁 한계**: 모든 실행은 시뮬레이션·스텁 런타임 기준이며 실제 IBM Quantum Runtime API를 호출하지 않았다.
- **작업 위생**: `fix_integrity/` 내부 `__pycache__`·`.pyc` 0건, `w14_campaign_v4_2/campaign_v4_2.json` 및 `THEOREM_v4_2.md` 해시 불변, `/tmp/v43_fix_integrity_*` 잔여 디렉터리 0건.

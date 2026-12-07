# V-eval6 독립 검증 보고서 — H7 핀 연속성 및 H8 (도구·파이프라인 오류·내보내기 충실도)

- **검증 대상 (읽기 전용, 동결)**: `w15_campaign_v4_3/campaign_v4_3.json`
  - 시작 시 SHA-256: `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48`
  - 종료 시 SHA-256: `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` (**불변**, 76/76 등록 핀 및 36/36 `USER_PACKAGE` 파일·집계 다이제스트 `2a839499…` 시작·종료 일치)
- **검증자**: V-eval6 독립 검증 에이전트(Antigravity / Gemini 4; 시뮬레이션·스텁 전용, IBM 접근 0회, 자격증명 미사용, git 명령 미사용, 사람 검토 없음)
- **범위**: `MILESTONE_H.md` 기준 **H7**(핀 연속성에 따른 이월) 및 **H8**(도구·무결성·내보내기 충실도·강화 ISA 감사·P1 탐침 F8·파이프라인 오류 시뮬레이션·`p = NOT COMPUTED` 폴백·동결 v4.3 끝에서 끝까지 체인)
- **기계 판독 원자료**: `verification/v_eval6_parts/H8/results.json` (SHA-256: `b764e95c9f36bc6f64624028427e2ae804eb2ebfc1cbe3e086fbdb1de8fdd21d`)

---

## 최종 판정 요약

| 기준 | 판정 | 핵심 근거 |
|:--|:--|:--|
| **H7** (이월, 핀 연속성) | **MET** | 동결 `campaign_v4_3.json`(`668b8444…`)의 H-direct 13개 회로(표적 10 + KAT 2 + KF 1), 보정 카나리아 4개(`CALA`–`CALD`), 보정 사전 job 4개(`KF0`, `CALZ`, `CALT`, `CALZXT` 및 문턱 `92/193/192`), 핵심 규칙·컴파일러 모듈 6개가 `campaign_v4_1.json` 및 독립 확인 완료된 `verification/v_h7plus_check/results.json`(`CONFIRMED`)과 SHA-256 완전 일치. 재블라인드(`reblind_v4x.py`) 후에도 13/13 회로 본문은 `// file id:` 1줄만 제외하고 바이트 동일. |
| **H8** (도구·파이프라인 오류·내보내기 충실도) | **MET** | 샷 내보내기(4/4 + 거부 12/12), C1 복호 무결성(12/12), F13 내보내기 충실도(CLI 6/6 + API 6/6), 강화 ISA 감사·C2 모듈 핀(정상 3/3 + 오류 12/12 + C2 10/10), P1 탐침 F8(오프라인 Aer 2/2 + 6개 통계량 `thr`/`thr+1` 경계 전이 12/12 + 추가 3/3), 파이프라인 오류 시뮬레이션(8비트 순열 카나리아 누락 `0/40,319`, E2E 결정경로 22/22, 범위 내 MC 28,000 캠페인 **거짓 인증 0건**, `p = NOT COMPUTED` 예외 폴백 40/40 + 8/8), 동결 v4.3 E2E 정상(48/48)·중단(SIGMA `chmod 000`) 체인 모두 통과. *(알려진 `C_tau` 밖 한계인 표적 전용 거울 잡음은 별도 보고)* |

---

## 1. H7 핀 연속성 검증 (`t1_h7_continuity.py`, `t7_frozen_e2e.py`)

`campaign_v4_3.json`(`668b8444…`)과 `w13_campaign_v4_1/campaign_v4_1.json`, `verification/v_h7plus_check/results.json`(`CONFIRMED`) 사이의 모든 회로·규칙·사전 job 핀을 디스크 바이트에서 직접 재해시하여 대조했다.

1. **등록 및 단일 패키지 무결성**:
   - `campaign_v4_3.json` 전체 핀 **76/76 일치** (불일치 0건).
   - `w15_campaign_v4_3/USER_PACKAGE/` **36/36 파일** 모두 핀 일치, 집계 트리 다이제스트 `2a839499f49d9335f9d6924be61d46dceedd4bf0f09759e05030ec2fe51e40ff` 정확 일치, 바이트코드 0건.
2. **H-direct / KF 납품 회로 (13/13 완전 동일)**:
   - `w8_hdirect/qasm/manifest.json` SHA-256 (`6071e3fc…237a02`)이 디스크·v4.3·v4.1·`v_h7plus_check` 4곳 모두 동일.
   - 납품 QASM 13개(표적 10 + KAT 2 + KF 1) 전부 `manifest.json` SHA-256과 디스크 일치. Job A(7 PUB) 및 Job B(17 PUB)의 ID·역할·샷 수 목록이 v4.1과 완전 동일.
   - 고정 도구 `reblind_v4x.py`로 파생한 일회용 인스턴스에서 13/13 회로 모두 `// file id:` 주석 1줄만 다르고 회로 본문(게이트·측정·조건문)은 바이트 단위로 동일함을 독립 확인.
3. **보정 카나리아 4개 & 보정 사전 job 4개 (완전 동일)**:
   - `CALA`, `CALB`, `CALC`, `CALD` QASM 해시 및 8비트 패턴이 v4.1·v4.3·디스크 완전 일치.
   - `KF0`(`f7249580…`), `CALZ`(`3d92ebff…`), `CALT`(`cc67fc25…`), `CALZXT`(`06512821…`) 해시, 2,048샷, 기대 셀(`0/0/85/0`), 규칙 문턱(`S_leak=92`, `S_q0=193`, `S_q1=192`) 모두 v4.1과 완전 일치.
4. **공유 의사결정·컴파일러 모듈 (6/6 완전 동일)**:
   - `rule_s_v3.py`, `prereg_rule_s_v3.json`, `compile_hdirect.py`, `manifest.json`, `kfg_v41.py`, `prejob_v41.py` 모두 v4.3·v4.1·`v_h7plus_check` 일치.
5. **이월되는 `v_h7plus_check/results.json` 핵심 검증치 (`CONFIRMED`)**:
   - 39개 설정(1.8억 독자 Aer 샷): $\max |\Delta \eta| = 0.000472 \le 0.005$ (95% CI 상한 $0.000966 \le 0.005$).
   - 가파른 구간 58개 지점: $\max |\Delta P| = 0.01435 \le 0.05$ (95% CI 상한 $0.0311 \le 0.05$, 거짓 인증 0).
   - 캠페인 $N=8{,}192$ (36개 키 설정): $P(\text{dm}) = P(\text{Aer}) = 1.0000$, $\max |\Delta P| = 0.0000$, 거짓 인증 0, KF 알람 0.
   - 보정 사전 job(7,200만 Aer 샷): 모달 셀 72/72 일치, 정확 `PhysBranchDM` 재유도 문턱 `92/193/192` 정확 일치.

→ **H7 핀 연속성 판정: `MET` (이월 근거 완전 성립).**

---

## 2. H8 독립 검증 상세 결과

### 2.1 샷 내보내기 및 행 순서 보존 (`t2_export_shots.py`)
- **정상 검증 (4/4 통과)**:
  - 합성 비단조 시퀀스($N=512$, `v = (3u+5) mod 16`): `export_shots.py`가 `BitArray` 행 순서·행 단위 `ca/cb` 결합(`x = 16u + v`, LSB=`reg[0]`)·`cells_sha256` 및 `get_bitstrings()` 교차검증을 정확히 보존.
  - 실제 Qiskit Aer `SamplerV2`로 고정 `PRB_ALIGN.qasm`(1,024샷) 실행 시 행 단위 `u == v` 비율 **1.0000**, `order_guard` 플래그 `False`; `cb` 행만 독립 셔플하면 `u == v` 비율이 $0.0674 \approx 1/16$로 붕괴함을 확인.
  - `BitArray.from_counts`로 재그룹화된 행 및 정렬된 8,192행은 `analyst.order_guard`가 **모두 플래그(`flag=True`)**하여 인증을 차단.
  - 등록 샷 수보다 1샷 부족한 Job A를 내보낼 때 `analyst.py`가 해당 PUB을 `INCOMPLETE`, `job_flags.complete=False`로 표시하고 모든 인증을 차단.
- **거부 검증 (12/12 통과)**:
  - `ca`/`cb` 샷 수 불일치, 레지스터 이름 누락(`cb`→`cx`), 비트 폭 오류(5비트), 비-0D PUB 형상, `get_bitstrings()`와 `.array` 1비트 불일치(비트열 패킹 손상), `circuit_metadata.id` 불일치, 필수 메타데이터 ID 누락, 중복 ID, PUB/ID 개수 불일치, 등록된 Job A PUB 순서 뒤바뀜, `operator_v41.reorder_to_registered` 반환 메타데이터 순서 스왑, 내보낸 `cells_b64` 1비트 손상(`analyst.cells_from_b64` SHA-256 불일치) → **12/12 예외 거부**.

### 2.2 C1 복호 무결성 및 F13 내보내기 충실도 (`t3_c1_f13_integrity.py`)
동결 v4.3 등록에서 파생한 일회용 재블라인드 인스턴스로 실제 `s0_preflight`→`s4f_analyst`→`s4g_referee` 흐름과 `referee_v42` API를 모두 시험했다.

- **F13 내보내기 충실도 CLI (6/6 통과)**:
  1. `publish/refetch_A.json` 부재 시 `s4g_referee.py gate` 호출 → **종료코드 1 거부(`REFUSED (nothing written)`)**, `gate_A.json`·`next_cap_B.json` 미생성, `events.jsonl` 변경 0건.
  2. `refetch --job A` 일치(`match=True`) 후 `gate` → `RUN_B` / `SUBMIT` 통과.
  3. `publish/refetch_B.json` 부재 시 `s4g_referee.py final` 호출 → **종료코드 1 거부**, `outcome.json`·`opened_map.json` 미생성, `events.jsonl` 변경 0건(SIGMA 봉인 미개봉).
  4. `refetch --job B` 일치(`match=True`) 후 `final` → `success` (10/10 정답, 거짓 0, `p = 1/3628800`).
  5. **Job A 샷 파일 1비트 변조** (`shots_A.json` PUB 0 샷 0 1비트 반전 + `cells_sha256` 갱신 + `analyst_v41` 재실행 + 공개 해시 갱신으로 C1을 의도적으로 통과시킴) → `refetch --job A` **종료코드 1(`match=False`)**, 이어진 `gate`에서 **`STOP` (`EXPORT_FIDELITY_MISMATCH`)**!
  6. **Job B 샷 파일 1비트 변조** (동일하게 C1 자체 정합성 유지) → `refetch --job B` **종료코드 1(`match=False`)**, 이어진 `final`에서 **`no-conclusion` (Job B `INVALID`, `EXPORT_FIDELITY_MISMATCH`, 거짓 인증 0)**!
- **F13 `referee_v42.export_check` 단위 검증 (6/6 통과)**: 정상 일치 + 기록 없음(`EXPORT_FIDELITY_NOT_CHECKED`) / 다른 job / `state != DONE` / `ibm_job_id` 불일치 / `sha256` 불일치 전부 거부.
- **C1 복호 무결성 (`referee_v42.check_decode` / `gate` / `unseal`, 12/12 통과)**:
  - 정상 Job A·B 통과(`ok=True`).
  - 변조 사례 11종 전부 거부(`n_false_reported=0`): 복호 약속값 변조, 공개 후 `d_hat`/`cert_key` 변조, **위조 `d_hat`에 맞춰 약속값까지 재계산·재공개한 공격(핀 분석자 재현 검증 `DECODE_INTEGRITY_NOT_REPRODUCED`로 차단!)**, 디스크 및 공개 샷 파일 해시 불일치, 등록 해시(`campaign_sha256`) 불일치, 규칙 모듈 해시 불일치, 공개 약속값 누락, 위조 `kfg_A.json`(`log_E` 변조 후 약속값 재계산·재공개 → `KF_G_RECHECK_MISMATCH`로 `STOP`), `kfg_A.json` 약속값 변조, `kfg_B.json` 복호 약속값 불일치(`KF_REPLICA_KF_G_FILE_INCONSISTENT`로 Job B `INVALID`), `kfg_A.json` 누락(`KF_G_FILE_MISSING`).

### 2.3 강화 ISA 감사 (`s4c_audit.py`) 및 C2 모듈 해시 검증 (`t4_isa_audit.py`)
- **정상 Aer 트랜스파일 ISA 감사 (3/3 통과)**:
  - `PRE` (4회로), `A` (7회로), `B` (17회로) 모두 종료코드 0, `hardened.verdict == "SUBMIT_ALLOWED"`, `n_alarm == 0`, S2 영수증 위생(`audit_receipt_{A,B}.json`에 `isa_manifest_sha256` 미포함, `operator/isa/audit_binding_{A,B}.json` 분리) 확인.
- **오류 주입 검증 (12/12 거부)**:
  - Job B 표적 PUB 2개 스왑, Job A KAT PUB 2개 스왑, Job B 표적 CZ 1개 삭제, **Job A KF CZ 1개 삭제**, **PRE `KF0` CZ 1개 삭제**, **외부 큐비트 배치 오류(비-T5 물리 큐비트)**, 비-T5 엣지 CZ, 비-제어 큐비트 측정, 비-네이티브 게이트(`h`) 삽입, `CALC` 비트 반전, `CALT` 비트 반전 → 11/11 모두 `exit=1`, `CIRCUIT_KEY_MISMATCH`, `hardened.verdict == "DO_NOT_SUBMIT"`, 후속 `s4d_submit.py plan` 전부 거부!
  - 특히 **KF CZ 삭제, KF0 CZ 삭제, 외부 큐비트 배치 오류 3건**은 기존 등록 법칙 감사(`registered_ok=True`)를 통과했으나 **강화 감사(`C1_cz_count`, `C2_cz_sequence`, `E1_qubits`, `S_instrument`)가 정확히 차단**함을 재확인.
  - 매니페스트 갱신 없이 ISA QASM 파일 1바이트 직접 변조(12번째 사례) → 감사 진입 전 즉시 `exit=1` (`REFUSED: an ISA file changed after preparation`).
- **C2 `hwlib.load_hardened` 모듈 해시 변조 거부 (10/10 통과)**:
  - `/tmp` 격리 미러에서 정상 로드 확인 후, 등록된 강화 감사 파일 **7개 전부**(`isa_audit.py`, `referee_isa_audit.py`, `common.py`, `audit_config.json`, `circuit_audit_w10.py`, `PROVENANCE.json`, `kf_build.py`) 각각 1바이트 변조 → 7/7 `SystemExit("REFUSED: ...")`, 핀 누락 및 벤더 사본 핀 불일치 2건도 모두 거부.

### 2.4 P1 탐침 오프라인 Aer 실행 및 F8 정확 경계 문턱 전이 (`t5_probe_f8.py`)
- **오프라인 Qiskit Aer 실행 (2/2 통과)**:
  - `s3_probe.py offline --job P1` 및 `--job P1b` 모두 종료코드 0, `verdict == "PASS"`, `failed == []`, `constants_source == "registration operator_chain.probe_rules"`, `F5_row_alignment = 1.0`, `F8.cal_check_consistent = True`.
- **F8 6개 통계량 정확 경계 전이 (`threshold` vs `threshold + 1`, 12/12 정확 일치)**:

| 통계량 | 분모 | `DO_NOT_START` 문턱 (`thr` → `PASS` / `thr+1` → `DO_NOT_START`) | 다른 배치 권고 문턱 (`thr` → `False` / `thr+1` → `True`, 판정 `PASS` 유지) |
|:--|--:|:--|:--|
| `first_1` | 512 | `41` (`PASS`) → `42` (`DO_NOT_START`) | `28` (`False`) → `29` (`True`) |
| `first_0` | 1,024 | `73` (`PASS`) → `74` (`DO_NOT_START`) | `48` (`False`) → `49` (`True`) |
| `pooled_0` | 5,120 | `583` (`PASS`, `fresh_0=146`) → `584` (`DO_NOT_START`) | `381` (`False`) → `382` (`True`) |
| `pooled_1` | 5,632 | `659` (`PASS`, `fresh_1=165`) → `660` (`DO_NOT_START`) | `442` (`False`) → `443` (`True`) |
| `fresh_0` | 5,120 | `303` (`PASS`, `pooled_0=303`) → `304` (`DO_NOT_START`) | `202` (`False`) → `203` (`True`) |
| `fresh_1` | 5,632 | `357` (`PASS`, `pooled_1=357`) → `358` (`DO_NOT_START`) | `250` (`False`) → `251` (`True`) |

- **추가 Fail-Closed 검증 (3/3 통과)**: `PRB_PAT` 511샷(샷 수 부족 → `MISSING_OR_WRONG_SHOTS`), F5 행 비정렬(`frac=0.061` → `DO_NOT_START`), F7 `ca/cb` 스왑(`diagnosis=["registers_swapped"]` → `DO_NOT_START`).

### 2.5 파이프라인 오류 시뮬레이션 및 `p = NOT COMPUTED` 예외 폴백 (`t6_pipeline_faults.py`)
1. **8비트 레코드 순열 카나리아 전수 검증**:
   - 모든 비항등 8비트 순열 $8! - 1 = 40{,}319$개에 대해 `{CALA, CALC, CALD}`(및 4종 전체)가 누락하는 순열 **0개 (`0/40,319`)** (비교: `{CALA, CALB}`만 쓰면 575개 누락).
2. **동결 v4.3 실제 결정경로(`analyst_v41` + `referee_v42` + `rule_v42_extras` v3) E2E 오류 주입 (22/22 통과, 거짓 인증 0)**:
   - 정상 `K-median` 베이스라인: `RUN_B` → `success` (10/10, 거짓 0, `p = 1/3628800`).
   - KAT 오류 목록(8종): 전역 `G↔Q` 스왑(`SWAP_ALARM`), `ca↔cb` 스왑, 비트 역순, 인접 비트 `(0,1)` 스왑, 상수 키 시프트(`PIPELINE_ERROR`), 순수 잡음 KAT(`KAT_NOT_CERTIFIED`), 정렬된 행(`ORDER_GUARD`), 절단 Job A(`INCOMPLETE_OR_MALFORMED_JOB`) → **전부 `gate STOP`, 거짓 인증 0**.
   - 카나리아 실패(5종): Job A `CALA`/`CALB`/`CALC`/`CALD` 각 개별 손상 → `gate STOP`; Job B `CALC`만 손상(표적 전부 오키 주입 동반) → `Job B INVALID`, 거짓 인증 0.
   - 복제 KAT 불일치(2종, Job B 단독 오류): Job B 단독 `G↔Q` 스왑 → `REPLICA_KAT_WRONG_KEY`; Job B 복제 KAT 순수 잡음 + 표적 스왑(rev 0 결함 시나리오) → 엄격 규칙 **`REPLICA_KAT_NOT_CERTIFIED_STRICT`**로 `INVALID`, 거짓 인증 0.
   - Job B PUB 순서 오류(4종): `submitted_ids` 스왑, `returned_metadata_ids` 스왑, 제출 기록 누락, 봉인 시드 변조 → 전부 `Job B INVALID` (`PUB_ORDER_*`), 거짓 인증 0.
   - 중복 키 공통모드 복사 오류(2종): 전역 `copy_id`(`ε=0.20`) → `gate STOP` (`KF_G_ALARM`, `PIPELINE_ERROR`); 표적 전용 `copy_id`(`ε=0.30`, v4.1에서는 `failure-false-certification` 9건 거짓 인증) → v4.3 **`duplicate_key_block`이 중복 10개 전부 차단(`n_false_removed=9`, `n_false_reported=0`, `outcome=no-conclusion`)**!
3. **독립 몬테카를로 시뮬레이션 (14개 범위 내 시나리오 × 2,000회 = 28,000 캠페인)**:
   - 벡터화 KF-G와 고정 `kfg_v41.kfg_table` 교차 검증 최대 오차 $1.21 \times 10^{-11} < 10^{-9}$.

| 시나리오 (각 2,000 캠페인) | 잡음 설정 | v4.3 거짓 인증 | v4.1 반사실 거짓 인증 | rev 1 반사실 거짓 인증 | v4.3 비고 |
|:--|:--|--:|--:|--:|:--|
| 정상 베이스라인 (`honest_baseline`) | K-median | **0** | 0 | 0 | `success` 2,000/2,000 |
| KAT 전역 `G↔Q` 스왑 | K-median | **0** | 0 | 0 | Gate STOP 2,000/2,000 |
| KAT 전역 `G↔Q` 스왑 | K-layered | **0** | 0 | 0 | Gate STOP 2,000/2,000 |
| KAT 전역 `ca↔cb` 스왑 | K-median | **0** | 0 | 0 | Gate STOP 2,000/2,000 |
| KAT 전역 비트 역순 | K-median | **0** | 0 | 0 | Gate STOP 2,000/2,000 |
| 복제 KAT Job B 단독 `G↔Q` 스왑 | K-layered | **0** | 0 | 0 | Job B INVALID 2,000/2,000 |
| 복제 KAT Job B 미인증 + 표적 스왑 | K-layered | **0** | 0 | 0 | 엄격 규칙 INVALID 2,000/2,000 |
| 공통모드 `copy_id` (`ε=0.20`) | K-median | **0** | 0 | 0 | Gate STOP 2,000/2,000 |
| 공통모드 `copy_neg` (`ε=0.20`) | K-median | **0** | 0 | 0 | Gate STOP 2,000/2,000 |
| 공통모드 `copy_mul10` (`ε=0.4725`) | K-good | **0** | 0 | 29 | KF-G로 Gate STOP 2,000/2,000 |
| 공통모드 `map:2,8` (`ε=0.45`) | K-median | **0** | 0 | 0 | Gate STOP 2,000/2,000 |
| Job B 슬롯 0–4 `copy_id` (`ε=0.20`) | K-median | **0** | 572 | 874 | PUB순서+KF-G+중복차단(572회 발동) |
| Job B 슬롯 0–9 `copy_id` (`ε=0.20`) | K-median | **0** | 77 | 286 | PUB순서+KF-G+중복차단(77회 발동) |
| 표적 전용 `copy_id` (`ε=0.25`) | K-median | **0** | 2,000 | 2,000 | `dup_key_block` 2,000/2,000 차단 |
| **범위 내 합계 (28,000 캠페인)** | — | **0** | **2,649** | **3,189** | **v4.3 거짓 인증 0건** |

   - **알려진 문서화된 한계(별도 보고, `C_tau` 밖)**: 표적 전용 거울 잡음 `vneg` (`ε=0.62`, K-median, 500회)은 `MILESTONE_H.md` 및 `campaign_v4_3.json`에 명시된 바와 같이 관문·KF·중복 키 차단이 보지 못하는 순열형 표적 전용 잡음으로 `440/500` 거짓 인증 캠페인을 발생시킨다. 그러나 이 경우에도 무작위화 결합 주장 $J$ ($p \le 10^{-6}$)가 거짓 인증과 함께 발화한 횟수는 **`0/500`**이다.
4. **`p = NOT COMPUTED` 예외 폴백 검증 (H-D8 항목 5)**:
   - 8개 예외 클래스(`ValueError`, `ArithmeticError`, `ZeroDivisionError`, `RuntimeError`, `TypeError`, `MemoryError`, `RecursionError`, `KeyError`)를 `rule_v42_extras.null_counts`에 주입(5개 결과 유형 × 8예외 = **40/40 통과**) 및 `referee_v42.unseal`의 `target_statuses_v42(..., compute_p=True)`에 주입(**8/8 통과**): 단 한 번도 표적별 판정·캠페인 결과를 중단하거나 바꾸지 않고 `randomisation.p = "NOT COMPUTED"` 및 `error_type`을 기록.

### 2.6 동결 v4.3 끝에서 끝까지 체인 검증 (`t7_frozen_e2e.py`)
`/tmp/v43_eval6_h8_e2e/`의 일회용 재블라인드 인스턴스에서 동결 `campaign_v4_3.json` (`668b8444…`)과 `verified_run.py` + 스텁 런타임(Qiskit Aer 백엔드)으로 전체 운영 체인을 직접 실행했다.
- **`check_user_package.py`**: `-X pycache_prefix` 없이 호출 시 R5 규칙에 따라 `PACKAGE REFUSED` (exit 1); 빈 0700 디렉터리를 `-X pycache_prefix`로 지정 시 36/36 `PACKAGE OK` (exit 0, 디렉터리 종료 후에도 비어 있음).
- **재블라인드 & 사전 검증**: `reblind_v4x.py prepare`, `derive_check.py --mode public/psi/operator`, `s5_publish.py readback-instance`(공개 4파일 전부) 모두 종료코드 0.
- **정상 경로 (`s0_preflight` → `s6_package` → `--recheck`)**: **48/48 단계** 전부 기대 종료코드 일치(`P1`/`A` pending exit 3, `P1`/`PRE` usage pending exit 4, `PRE` usage 미완료 시 evaluate 거부 exit 1 포함), 롤링 `cap_B' = 278 s`, 최종 `outcome = "success"`, `10/10` 정답 인증, 거짓 인증 `0`, `p = "1/3628800"`, `sigma_hygiene` 발견 `0`, `leakscan` exit `0`. 최종 판정 후 동일 소진 인스턴스에 새 `s0_preflight` 시도 → **`BURNED` 거부(exit 1)**.
- **중단 오류 경로 (`inst2`, Job A `CALA` 카나리아 오류 주입)**: `gate` → `STOP` (`CANARY_FAILURE`, `CANARY_FAILURE_REFEREE_RECHECK`, `ORDER_GUARD`). 이후 `inst2/referee_sigma/*` 전체를 OS 수준에서 **`chmod 000`**(물리적 읽기 불가) 상태로 만든 채 `s4g_referee.py final` 및 `s6_package.py` 실행 → 둘 다 **exit 0 통과**, `outcome = "no-conclusion"`, `sigma_seal = "closed ..."`, `opened_map.json` 미생성, `sigma_hygiene` 발견 `0`, `leakscan` exit `0`. 중단 직후 `inst2` 재사용(`s0_preflight`) 허용(exit 0), `s6_package.py --record-burn` 기록 후 재사용 시 **`BURNED` 거부(exit 1)**.

---

## 3. 위생 및 무결성 최종 확인
- 일회용 스크래치 `/tmp/v43_eval6_h8_*` 전부 삭제 확인 (`NO_SCRATCH_LEFT`).
- `w15_campaign_v4_3/` 및 `verification/v_eval6_parts/H8/` 내 `__pycache__` / `.pyc` / `.pyo` **0건** 확인.
- 보호 경로(`w8`–`w15`, 기존 `verification/*`, `kf_gap/`) 미수정, 종료 시 `campaign_v4_3.json` (`668b8444…`) 및 76/76 핀 전부 불변 확인.
- 어떤 파일에도 ID↔키 대응표를 기록하지 않음(`id_key_mapping_written: false`).

# Campaign v4.3 독립 적대적 감사 실행 명령 및 검증 기록 (`AUDIT/COMMANDS.md`)

모든 파이썬 검증 스크립트는 작업 규칙에 따라 바이트코드 생성을 금지한 `PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B` 로만 실행했고, 모든 감사 대상 파일(`w15_campaign_v4_3/`, `w14_campaign_v4_2/`, `r9_robustness/`, `MILESTONE_H.md`)은 읽기 전용으로만 접근했다.

## 1. Lens 1 — 이론·증명 및 동결 등록·코드 전수 검증

```bash
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/AUDIT/audit_lens1_theory.py
```
- **종료 코드:** `0`
- **출력 파일:** `verification/v_eval6_parts/AUDIT/lens1_check.json`
- **검증 항목:**
  - `campaign_v4_3.json` (`668b8444…`) `pins` 76/76 및 `design_screens` 52/52 디스크 SHA-256 일치
  - `U01`–`U23`, `H01`–`H03` 내 44개 축약 해시 토큰 전수 대조
  - `s3_probe.py` 6-통계량 F8 규칙(`first_1/0`, `pooled_0/1`, `fresh_0/1`) 분모·임계값·`fresh` carry-over 제거·$\mathcal{F}_0$-가측성 검증
  - `rule_v42_extras.py` v3: 65개 도달 가능 $(r, M)$ 전수 검증, $J \cap \mathrm{DUP}$ (`p=1/1814400`), 7종 주입 예외의 `p="NOT COMPUTED"` 및 비등록 예외 문구 축약, `KeyboardInterrupt` 전파
  - `Q3.dumps(transpiled)`의 `// file id:` 불변성(σ-불변 `job_isa_digest`) 확인
  - `campaign_v4_3.json` 및 `THEOREM_v4_3.md`의 잔여 초안/불일치·심볼 대조(`hwlib.load_isa_audit`, `sealed_map_commitment_sha256`, `AUDIT_BINDING_NOT_SIGMA`, `n_pins=75 vs 76` 등)

## 2. Lens 2 — 하드웨어 실행 패키지(`USER_PACKAGE/`) 전수 검증

```bash
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/AUDIT/audit_lens2_package.py
```
- **종료 코드:** `0`
- **출력 파일:** `verification/v_eval6_parts/AUDIT/lens2_check.json`
- **검증 항목:**
  - `USER_PACKAGE/` 트리 위생(정확히 36 일반 파일, 심볼릭 링크 0, 바이트코드 0, 미고정 파일 0, v1 재블라인드 도구 0)
  - `check_user_package.py --registration $REG --registration-sha256 $REG_SHA --show` 실행 (exit 0, `PACKAGE OK`, `pycache_prefix` 비어 있음)
  - `tools/r6env.sh` `bash -n` (exit 0) 및 `zsh -n` (exit 0)
  - 18개 CLI 진입점의 `verified_run.py` 부트스트랩 전수 확인
  - `OPERATOR_GUIDE_KO.md`의 94개 CLI 명령 `argparse` 플래그/서브커맨드 교차 검증(94/94 통과)
  - `sim_region` (`176.6`/`90.6` µs; 낡은 `176.7`/`90.7`/`177`/`91` 0건), `max_reads = 30`, `budget_v42.py` 계산(`rep_delay_max = 1.6007 ms`, `f9_ratio_max = 1.4314`, 4개 조합 `min_remaining_table`), `MILESTONE_H.md` v4.3 동결 해시 유무, `s4g_referee.py`의 로컬 `publish/submission_B.json` 읽기 확인

## 3. Lens 3 — 범위·정직성·모형 외 위험 공시 검증

```bash
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/AUDIT/audit_lens3_scope.py
```
- **종료 코드:** `0`
- **출력 파일:** `verification/v_eval6_parts/AUDIT/lens3_check.json`
- **검증 항목:**
  - 8개 핵심 문서(`campaign_v4_3.json`, `THEOREM_v4_3.md`, `provenance.json`, `OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md`, `RULE_V42_NOTE.md`, `MILESTONE_H.md`, `REPORT_R9.md`)의 12개 정직성·위험 공시 매트릭스 산출
  - `w13_campaign_v4_1/protocol/prejob_v41.py` L82 `report()` 버그 직접 재현(`CALZXT_minus_CALZ_err` 누락 확인)
  - `REPORT_R9.md` 인용 원시 데이터 14개 파일 SHA-256 검증(14/14 일치)
  - `verification/v_theory42/round1_record.json`에서 역사적 초판 해시 `2c9eb27e…df1459` 일치 확인

## 4. 표적 심층 검증 (이론 바이트 재현, `unseal` 폴백 주입, 예산·분기 수, 무결성/청결 점검)

```bash
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/AUDIT/audit_targeted_deepchecks.py
```
- **종료 코드:** `0`
- **출력 파일:** `verification/v_eval6_parts/AUDIT/deepchecks.json`
- **검증 항목:**
  - `THEOREM_v4_2.md` (`68c9b361…ccdb`) + `theory_edits_unified.json` (23건) + `H01`–`H03` (3건) 메모리 재적용 → `THEOREM_v4_3.md` (`3763be90…fcb0`) 바이트 단위 100% 일치
  - `referee_v42.unseal()` 직접 호출 테스트: $J \cap \mathrm{DUP}$ (`partial (DUPLICATE_KEY)`, $r=8, M_{\text{obs}}=8, p=1/1814400$)에서 `target_statuses_v42` 예외 주입 → `compute_p=False` 폴백 성공(`outcome`·`n_correct`·`n_false`·표적 상태 불변, `p="NOT COMPUTED"`, 내부 예외 문구 비노출), 표적 상태 실패 시 fail-closed 예외 전파, `binding != true_map` 시 `AUDIT_BINDING_NOT_SIGMA` 반환
  - 4개 프로브 조합 `min_remaining_table` (`465/480/484/499 s`), `cap_sum=458`, `reserve_sum=469`, `capB_min=274`, `rehearsal_v42.py` 분기 수 `39`개, `OPERATOR_GUIDE_KO.md` L580 `"85 s가 남아"` 오역 확인
  - 대상 SHA-256 불변 확인 및 `w15_campaign_v4_3/`·`AUDIT/` 내 `__pycache__`/`.pyc` 0건 확인

## 5. 최종 청결성 및 읽기 전용 무결성 확인

```bash
find /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3 \
     /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/AUDIT \
     \( -name '__pycache__' -o -name '*.pyc' -o -name '*.pyo' \)
shasum -a 256 \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/campaign_v4_3.json \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/theory/THEOREM_v4_3.md \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w14_campaign_v4_2/theory/THEOREM_v4_2.md
```

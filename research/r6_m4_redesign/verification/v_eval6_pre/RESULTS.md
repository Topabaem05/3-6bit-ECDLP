# Campaign v4.3 DRAFT 동결 전 독립 스폿 검증 보고서 (`v_eval6_pre`)

- **최종 판정 (`verdict`)**: **`PASS`**
- **검증 대상**:
  - 등록 초안: `w15_campaign_v4_3/campaign_v4_3_DRAFT.json`
  - 등록 초안 SHA-256: `0ac88bd3a413797b68ae34caad1e3d4e650e74ecd13516c16adb93d3dded3965` (검증 전후 불변 확인)
  - 사용자 패키지: `w15_campaign_v4_3/USER_PACKAGE/` (고정 36파일)
- **검증 원칙 및 범위**:
  - 시뮬레이션 및 스텁 전용(IBM 미접속, 자격 증명 미접근, 제출 없음, git 명령 미실행).
  - `w8`–`w15`, 이전 `verification/*`, `kf_gap/` 무수정; 모든 작업은 `verification/v_eval6_pre/` 및 삭제된 임시 경로 `/tmp/v43_eval6_pre_*`에서만 수행.
  - 통합자(`integrate/tests/*`) 스크립트를 재실행하지 않고 항목 1–3에 대해 독립 검증 코드(`c1_probe_f8.py`, `c2_pyc_tamper.py`, `c3_sigma_enum.py` + `c3_sigma_enum_core.cpp`)를 새로 작성·실행.
  - 항목 4는 `USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md` §0–§1.2의 명령 그대로 `r6env.sh` + `r6py`로 실행.
  - 모든 수치는 가정 잡음 모형(SPEC §6·§8, 가산 모형) 및 스텁 런타임(`qiskit-aer`) 조건부 결과이며, 실제 IBM 하드웨어 동작은 별도 미확인 영역임.

---

## 요약표

| # | 독립 검증 항목 | 판정 | 핵심 수치 |
|--:|:--|:--:|:--|
| 1 | 프로브 F8 문턱값 & 모서리 OC 독립 유도 | **PASS** | 12/12 문턱값 정확 일치; 최악 모서리(`sim_corner_slow`) 정확 합집합 상한 `0.009097579926` (등록값과 차 `1.93e-14`, `<= 0.01`); MC `P(DO_NOT_START) = 0.008045` (`200,000`회); 영역 밖 검정력 `e_ro=0.070`에서 `0.999980`–`1.000000`, `p_reset_fail=0.10`에서 `1.000000` |
| 2 | 바이트코드 `.pyc` 변조 거부 독립 심기 | **PASS** | 양성 대조군(`timestamp`/`unchecked_hash`) 2/2 실행 확인; 클린 사본 전부 통과; 패키지 6모듈 × 2헤더 × 2위치 = **24/24** 거부 + 추가 3위치(**3/3**) 방어; **카나리 파일 0건** |
| 3 | 멈춘 시도(Gate STOP) 반환 묶음 전수 `7,257,600` σ-열거 | **PASS** | `referee_sigma/*` `chmod 000` 상태에서 `final` + `s6_package` 성공(`sigma_seal` closed, 위생 0건, 누설 0건); 소각 인스턴스 재사용 거부 확인; 양성 대조군 9/9 정확 σ 복원; 실제 공개 43파일(329개 12-hex 이상) 전수 `58,060,800`해시 + 129개 per-ID 검사 **복원 0건** |
| 4 | 운영자 안내서 §0–§1.2 필수 예행연습 | **PASS** | `check_user_package` rc=0(36/36), `reblind_v4x` rc=0, `rehearsal_v42 --phase all` rc=0(`"ok": true`, 382.4초), happy `success` **10/10** 인증 / **0** 거짓 인증 ($p = 1/3{,}628{,}800$), 실패 분기 **39/39**, `package_all` **37/37**, `$R6_PYCACHE` 파일 **0개** |

---

## 1. 프로브 F8 문턱값 및 모서리 OC 독립 유도 (`c1_probe_f8.py`)

### 1.1 회로 검증 및 1-큐빗 물리 모형 교차 검증
- `USER_PACKAGE/guide/probe_circuits/PRB_PAT.qasm` (`f48f39d8...e7ffe7a6`)과 `PRB_PATC.qasm` (`4d37b39e...39f80f9`)을 독립 OpenQASM 3 파서로 직접 파싱하여 `probe_manifest.json` 및 `campaign_v4_3_DRAFT.json` 핀과 SHA-256 일치를 확인함.
- 무잡음 결정적 출력 패턴: `PRB_PAT` = `10000111` (25 ops), `PRB_PATC` = `01111000` (25 ops) 정확 일치.
- SPEC §6·§8 가산 잡음 모형(`RL1 ∘ D1 ∘ U_X`, $p_1 = 1.5 e_1$, 측정 할당 오차 $e_{\text{ro}}$, 피드포워드 대기 `t_ff` 중 열이완 $\mathcal{R}(t_{\text{ff}})$)을 **독립 $2\times 2$ Kraus 밀도행렬 시뮬레이터**와 **독립 2-상태 고전 마르코프 추적기**로 각각 구현하고, 추가로 기준 구현(`dmsim.BranchDM`)과 교차 검증함:
  - 독립 Kraus vs 독립 Markov 최대 절대 오차: **`2.776e-15`** (밀도행렬 비대각 성분 최대값 `0.0`)
  - 독립 Kraus vs `dmsim.BranchDM` 최대 절대 오차: **`2.776e-15`**
  - 정확 이진거듭제곱 이산 합성곱(`np.convolve`) vs 독립 FFT 합성곱 최대 절대 오차: **`3.719e-15`**

### 1.2 6개 F8 통계량 정수 문턱값 재유도 ($\alpha = 0.01$, 통계량당 $\alpha/6 = 1/600$)
모서리 집합(`do_not_start`: 7개 SPEC 설정 + `sim_corner`, `sim_corner_slow`; `other_placement`: 6개 SPEC 설정 + `ctrl_corner`, `ctrl_corner_slow`)과 추가 상한 경계(`sim_corner_infT1`, `ctrl_corner_infT1`, 즉 $T_1 = T_2 = \infty$)까지 포함해 최소 정수 문턱값을 독립 계산함:

| 통계량 | 분모 | 등록 `DO_NOT_START` | 독립 재유도 (`infT1` 포함) | 등록 `other_placement` | 독립 재유도 (`infT1` 포함) | 일치 |
|:--|--:|--:|--:|--:|--:|:--:|
| `first_1` | 512 | **41** | 41 (41) | **28** | 28 (28) | 일치 |
| `first_0` | 1,024 | **73** | 73 (73) | **48** | 48 (48) | 일치 |
| `pooled_0` | 5,120 | **583** | 583 (583) | **381** | 381 (381) | 일치 |
| `pooled_1` | 5,632 | **659** | 659 (659) | **442** | 442 (442) | 일치 |
| `fresh_0` | 5,120 | **303** | 303 (303) | **202** | 202 (202) | 일치 |
| `fresh_1` | 5,632 | **357** | 357 (357) | **250** | 250 (250) | 일치 |

- **최악 모서리 정확 합집합 상한 비교**:
  - `DO_NOT_START` 최악 모서리 (`sim_corner_slow`): 독립 `0.009097579925500...` vs 등록 `0.009097579925519577` (차이 **`1.93e-14`**), 엄격히 `<= 0.01`.
  - `other_placement` 최악 모서리 (`ctrl_corner_slow`): 독립 `0.0083438430175...` vs 등록 `0.008343843017545014` (차이 **`1.65e-14`**), 엄격히 `<= 0.01`.
  - **물리적 단조성 확인 ($T_1, T_2 \to \infty$ 경계)**: 유한 $T_1$이 `t_ff` 구간에서 $|1\rangle \to |0\rangle$ 감쇠를 유발한 뒤 조건부 `x` 리셋이 $|0\rangle \to |1\rangle$로 뒤집어 다음 `0`-기대 주기의 오차까지 증가시키므로, `sim_corner_infT1`(`UB_dns = 0.003033`)보다 `sim_corner_slow`(`UB_dns = 0.009098`)가 6개 통계량 전부에서 엄격히 최악임. 즉 `sim_region` 내부 전역에서 $P(\text{DO\_NOT\_START}) \le 0.01$ 성립.

### 1.3 시나리오별 정확 합집합 상한 및 독립 몬테카를로 OC (`200,000`회/시나리오)

| 시나리오 | 정확 `UB(DNS)` | 독립 MC `P(DNS)` [95% Wilson CI] | 정확 `UB(ADV)` | 독립 MC `P(ADV)` |
|:--|--:|:--|--:|--:|
| `K-good` | `0.000000` | — | `0.000000` | — |
| `K-median` | `0.000000` | `0.000000` `[0.000000, 0.000019]` | `0.000000` | `0.000000` |
| `K-layered` | `0.000000` | `0.000000` `[0.000000, 0.000019]` | `0.000000` | `0.000000` |
| `K-slow` | `0.000000` | — | `0.000000` | — |
| `K-median-x1.5` | `0.000000` | `0.000000` `[0.000000, 0.000019]` | `0.000014` | `0.000000` |
| `K-mcm3` | `0.000000` | — | `0.002623` | — |
| `K-mcm5` | `0.003210` | — | `4.886028` | — |
| `sim_corner` ($e_{\text{ro}}=0.05$, nominal) | `0.003476` | `0.003380` `[0.003135, 0.003644]` | `4.912962` | `1.000000` |
| `sim_corner_slow` ($e_{\text{ro}}=0.05$, slow) | **`0.009098`** | **`0.008045`** `[0.007663, 0.008446]` | `4.933007` | `1.000000` |
| `sim_corner_infT1` ($T_1=T_2=\infty$) | `0.003033` | `0.003020` `[0.002789, 0.003270]` | `4.828301` | `1.000000` |
| `ctrl_corner` ($e_{\text{ro}}=0.03$, nominal) | `0.000000` | `0.000000` `[0.000000, 0.000019]` | `0.002832` | `0.002785` |
| `ctrl_corner_slow` ($e_{\text{ro}}=0.03$, slow) | `0.000000` | `0.000000` `[0.000000, 0.000019]` | **`0.008344`** | **`0.007045`** |
| `ctrl_corner_infT1` ($T_1=T_2=\infty$) | `0.000000` | `0.000000` `[0.000000, 0.000019]` | `0.002524` | `0.002585` |
| **영역 밖** `e_ro=0.070` (`K-median`) | `4.394020` | **`0.999980`** `[0.999949, 0.999992]` (`199,996/200,000`) | `5.904626` | `1.000000` |
| **영역 밖** `e_ro=0.070` (`sim_corner`) | `4.456122` | **`1.000000`** `[0.999981, 1.000000]` (`200,000/200,000`) | `5.906893` | `1.000000` |
| **영역 밖** `p_reset_fail=0.10` (조건부 X 누락, `K-median`) | `1.000000` | **`1.000000`** `[0.999981, 1.000000]` | `2.810661` | `1.000000` |
| **영역 밖** `q1=0.10` (비QND 리셋 실패, `K-median`) | `1.000000` | **`1.000000`** `[0.999981, 1.000000]` | `2.815040` | `1.000000` |
| **영역 밖** `p_reset_fail=0.10` (`sim_corner`) | `3.918376` | **`1.000000`** `[0.999981, 1.000000]` | `4.933213` | `1.000000` |

---

## 2. 바이트코드 `.pyc` 변조 거부 독립 검증 (`c2_pyc_tamper.py`)

`/tmp/v43_eval6_pre_tamper/`에 `USER_PACKAGE/`와 `campaign_v4_3_DRAFT.json`의 독립 복사본을 구성하고(저장소 무접촉, 완료 후 삭제), 실행 시 카나리 파일을 기록하는 위조 Python 3.11 `.pyc`를 직접 생성해 검증함:

- **양성 대조군 (위조 `.pyc`의 실제 실행 가능성 증명)**:
  - PEP 552 **타임스탬프 헤더 (`bitfield=0`)** 및 **비검증 해시 헤더 (`bitfield=1`, unchecked-hash)** 위조 `.pyc`를 일반 `python -I -B`(검증 실행기·`pycache_prefix` 없음)로 import했을 때 **2/2 모두 카나리 파일이 실제로 생성**됨을 확인.
- **클린 복사본 기준선**:
  - `check_user_package.py`(36/36), `reblind_v4x.py prepare`, `s0_preflight.py`(직접 및 `verified_run.py` 경유), `s3_probe.py offline`, `s4g_referee.py final` 모두 종료 코드 `0`으로 통과.
- **패키지 내부 `.pyc` 변조 심기 (`24/24` 전부 거부, 카나리 `0`건)**:
  - 대상 6개 모듈: `guide/ref/hwlib.py`, `protocol42/budget_v42.py`, `protocol42/referee_v42.py`, `rule/rule_v42_extras.py`, `guide/ref/s3_probe.py`, `guide/ref/verified_run.py`
  - 각 모듈에 대해 2종 헤더(`timestamp`, `unchecked_hash`) × 2종 배치(`__pycache__/<mod>.cpython-311.pyc`, 소스 옆 `<mod>.pyc`) = **24개 케이스**.
  - 모든 케이스에서 (a) `verified_run.py` 경유 실행, (b) 대상 CLI 스크립트 직접 실행(`s0_preflight.py`, `s3_probe.py`, `s4g_referee.py` — `-X pycache_prefix` 없이 자가 재실행 경로 검증), (c) `check_user_package.py` 모두 **비정상 종료(rc = 1)** 및 **카나리 파일 0건**.
- **추가 위치 변조 (`3/3` 통과, 카나리 `0`건)**:
  - `$WS/__pycache__/hwlib.cpython-311.pyc`: `verified_run.py` 및 직접 실행 모두 rc=1 거부, 카나리 0건.
  - `$INST/__pycache__/hwlib.cpython-311.pyc`: `verified_run.py` 및 직접 실행 모두 rc=1 거부, 카나리 0건.
  - 외부 오염 `R6_PYCACHE` 접두 디렉터리: `check_user_package.py`가 R5로 거부(rc=1), `verified_run.py` stage 1은 매 실행마다 새 빈 0700 `pycache_prefix`를 생성해 오염 디렉터리를 격리 무시(카나리 0건).
- 변조 제거 후 클린 재점검(`s0_preflight.py --recheck`): rc=0 통과.

---

## 3. 멈춘 시도(Gate STOP) 반환 묶음 전수 `7,257,600` σ-열거 (`c3_sigma_enum.py` + `c3_sigma_enum_core.cpp`)

### 3.1 멈춘 시도(Gate STOP) 실행, SIGMA 비개봉 및 소각 인스턴스 재사용 거부
- `/tmp/v43_eval6_pre_sigma/`에 `reblind_v4x.py prepare`로 일회용 재블라인드 인스턴스를 생성하고, 스텁 런타임(`rehearsal_v42.py --phase stubenv`)에서 Job A의 KF에 KAT 결과를 복사(`copy_pub`)하여 **P1 → PRE → ISA 준비(17회로) → A·B·PRE 감사 → Job A 제출·가져오기·분석·재가져오기 → Gate STOP (`KF_CERTIFIED`, `KF_G_ALARM`, `KF_INDEPENDENCE_REJECT`)**까지 실제 체인 R 스크립트로 진행함(Job B 미제출).
- `s4g_referee.py final` 및 `s6_package.py` 실행 직전 `$INST/referee_sigma/{sigma_map.json,sigma_secret.json}`에 **`chmod 000`**을 적용해 OS 커널 수준에서 SIGMA 읽기를 차단한 상태로 둘 다 종료 코드 `0` 성공 확인:
  - `publish/outcome.json`: `outcome == "no-conclusion"`, `sigma_seal == "closed (no verdict due: the targets job has no analysed data; w15 FIXER sigma S3)"`
  - `return/sigma_hygiene.json`: `verdict_due == false`, `sigma_seal_opened == false`, `hygiene.n_findings == 0`, `leakscan_exit == 0`
  - `referee_sealed/opened_map.json`: 미존재.
- **인스턴스 재사용 및 소각 거부**:
  - Gate STOP 후 미소각 상태: 새 작업 공간(`ws2`)의 `s0_preflight.py --prior-attempt-ws ws1` 허용(rc = `0`).
  - `s6_package.py --ws ws1 --record-burn ...` 실행 후: 새 작업 공간(`ws3`)의 `s0_preflight.py` 거부(rc = `1`, `ws3` 미생성).
  - 별도 인스턴스에서 `USE_LEDGER.jsonl` 기록 없이 `ws_b1/operator/intent_B.json`만 존재할 때(`--prior-attempt-ws` 심층 방어): `s0_preflight.py` 거부(rc = `1`, `ws_b2` 미생성).

### 3.2 독립 C++ 전수 `10! × 2! = 7,257,600` σ-열거 검증
- macOS CommonCrypto 하드웨어 SHA-256과 접두어 재사용 DFS로 독립 작성한 C++ 열거기(`c3_sigma_enum_core.cpp`, 2스레드)를 사용함.
- **양성 대조군 (합성 솔트 없는 다이제스트 9종, 25.07초)**:
  - 실제 인스턴스의 `operator/manifest.json`(dump·canonical), v4.2식 `run_files` 다이제스트(전체 경로 키·`INSTANCE:manifest.json` 키), `operator/isa/isa_manifest.json`(dump·canonical), `sigma_map.json`(dump·canonical), v1 통합 `joint_map`(canonical) 등 **9개 합성 다이제스트 전부에서 정확한 참 `sigma` (10/10 표적 + 2/2 KAT) 복원 성공 (`9/9`)**.
- **실제 공개 파일 + 멈춘 시도 반환 묶음 전수 스캔 (24.67초)**:
  - 스캔 대상: `$INST/public/`(4파일) + `$WS1/return/{public/, SHA256SUMS, leakscan_public.json, sigma_hygiene.json}` 총 **43파일**, 추출된 12-hex 이상 고유 토큰 **329개**(64-hex **203개**).
  - 전수 검사 결과:

| 템플릿 | 검사 배정 수 (리프 + 연쇄) | 실제 공개/반환 묶음 적중 | 양성 대조군 정확 σ 복원 |
|:--|--:|--:|:--:|
| `opman_dump` (+ `run_files_v42` 2종 연쇄) | `7,257,600` (+ `14,515,200`) | **0** | 성공 (3/3) |
| `opman_canonical` | `7,257,600` | **0** | 성공 |
| `isaman_dump` | `7,257,600` | **0** | 성공 |
| `isaman_canonical` | `7,257,600` | **0** | 성공 |
| `sigma_map_dump` | `3,628,800` | **0** | 성공 |
| `sigma_map_canonical` | `3,628,800` | **0** | 성공 |
| `joint_map_canonical` | `7,257,600` | **0** | 성공 |
| **합계** | **`58,060,800` 해시** | **0** | **9/9** |

- 추가로 모든 `(ID, 후보 키)` 납품 회로 해시(105종) 및 per-ID ISA QASM/QPY 해시(총 129개 후보)를 329개 12-hex 이상 토큰과 전수 대조한 결과 **0건 적중**. **총 복원 가능 건수: `0`**.

---

## 4. 운영자 안내서(`OPERATOR_GUIDE_KO.md` §0–§1.2) 필수 예행연습

`/tmp/v43_eval6_pre_reh/`에서 `source $R6PKG/tools/r6env.sh` + `r6py`로 안내서 §0.5–§1.2(a) 명령을 그대로 실행하고 완료 후 임시 디렉터리를 삭제함(동결 전 초안 테스트이므로 `source r6env.sh` 전 `export REG=.../campaign_v4_3_DRAFT.json`만 지정).

- `check_user_package.py --registration $REG --registration-sha256 $REG_SHA --show`: 종료 코드 **`0`**, `36/36` 고정 파일 확인, `PACKAGE OK`.
- `reblind_v4x.py prepare`: 종료 코드 **`0`**.
- `rehearsal_v42.py --phase all`:
  - 종료 코드 **`0`**, 소요 시간 **`382.4 s`**
  - `"ok": true`, `"failed": []`, `"errors": []`
  - 실패 분기: **`39/39` PASS** (`B01`–`B42` 전체)
  - 전 분기 종료·반환 묶음(`package_all`, SIGMA `chmod 000`): **`37/37` PASS**
  - Happy path (`--phase happy` 원문 재확인 포함, 58/58 단계 통과):
    - `outcome == "success"`
    - `n_certified_correct == 10` (`10/10`), `n_false_reported == 0`
    - 무작위화 검정: `M_obs = 10`, `r_certified = 10`, `p = "1/3628800"` (`2.755731922398589e-07`, `log10_p = -6.559763`)
    - `duplicate.flag == false`, `c1.{A,B}.ok == true`, `leakscan_exit == 0`, `hygiene_findings == 0`
- `$R6_PYCACHE` 잔여 파일 수: **`0`개** (`--phase all` 및 `--phase happy` 모두 `0`).

---

## 위생 점검 및 비차단 참고 사항

- **임시 디렉터리 정리**: `/tmp/v43_eval6_pre_*` 잔존 `0`건 확인.
- **바이트코드 위생**: `w15_campaign_v4_3/` 및 `verification/v_eval6_pre/` 내 `__pycache__`/`.pyc`/`.pyo` **`0`건**, `research/` 전체에서 신규 생성된 바이트코드 **`0`건**.
- **비차단 동결 전 참고 사항 (결함 아님)**:
  1. `r6env.sh`의 기본 `REG`는 동결 후 경로(`campaign_v4_3.json`)이므로, 동결 전 초안 검증 시 `export REG=.../campaign_v4_3_DRAFT.json` 선지정이 필요함(`r6env.sh`가 `: "${REG:=...}"`로 정상 지원).
  2. `campaign_v4_3_DRAFT.json`의 `theory.supplement`는 계획대로 본세션의 `THEOREM_v4_2.md` 편집 반영 및 동결 재해시 전 상태임(`status`/`revision_note`에 명시됨).
  3. 멈춘 시도의 `outcome.json` `sigma_seal` 필드는 `"closed"`로 시작하는 설명 문자열(`"closed (no verdict due: ...)"`)이며, 기계 판독용 불리언은 `sigma_hygiene.json`의 `sigma_seal_opened: false`로 제공됨.

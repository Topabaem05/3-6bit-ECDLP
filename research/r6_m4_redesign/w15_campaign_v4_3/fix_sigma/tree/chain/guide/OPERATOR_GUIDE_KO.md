# 운영자 안내서 — 캠페인 v4.2 하드웨어 실행 (IBM Open Plan, 사용자 본인 계정)

- 작성일: 2026-12-07 · 위치: `research/r6_m4_redesign/w14_campaign_v4_2/integrate/chain/guide/` · 작성: w14 PART chain(Claude 에이전트, 같은 모델, 사람 검토 없음), 통합 사본 수정: w14 PART integrate
- **통합 사본 (w14 PART integrate, 2026-12-07).** 이 안내서와 `$PKG` 아래 스크립트는 `w14_campaign_v4_2/package/`의 사본이다(복사 기록 `../../PROVENANCE_COPY_INTEGRATE.json`). 초안 등록 `w14_campaign_v4_2/integrate/campaign_v4_2_DRAFT.json`(동결 전)이 이 사본의 모든 파일을 고정한다. 통합 단계에서 고친 것(F1–F5, `../../out/i2_fixes.json`): 사전 점검이 실행 파일을 **등록 고정값**과 대조한다(F1); 재블라인드 규칙·도구가 등록된 것인지 확인하고 derive_check 공개 검사를 사전 점검이 돌린다(F2); 프로브 판정 상수(F5·F13 문턱, PAT/PATC 패턴)를 등록에서 읽는다(F3); 등록의 `paths`는 캠페인 job 그래프로 두었다(F4, 초안 조립); 이 문서의 경로(F5). 2회차(F6–F14, 정리 문서 `THEOREM_v4_2.md`의 검증 V-theory42 반영): 허용량 창 길이를 등록에서 읽음(F6); `reconcile --job PRE` 형식(F7); **재블라인드 v2 — 공개 파일에 σ에 의존하는 솔트 없는 값이 없다**(F8, §2); **봉인 둘 — PSI(KAT 키·KF·Job B 순서 시드)와 SIGMA(표적 배정). SIGMA는 최종 판정만 연다**(F9, §2, §7.3); p 계산 실패는 "계산 안 됨"으로 적고 판정은 그대로(F10); "부분(DUPLICATE_KEY)" 표지(F11, §7.4); **내보내기 충실도 — 심판이 IBM job을 다시 가져와 다시 내보내고 공개 샷 파일 sha256과 비교**(F13, §6.3, §7.3).
- **σ 위생 수정 (w15 FIXER sigma, 2026-12-08; V-eval5 H2-f, 결정 H-D8 (3)).** S1: `operator/preflight.json`과 모든 실행 기록은 실행 파일 목록을 **공개 형식으로만** 담는다(운영자 매니페스트는 솔트가 든 약속값으로만; 솔트 없는 sha256과 그것을 넣은 다이제스트는 계산하지 않는다). S2: 감사 영수증에서 ISA 매니페스트 sha256을 빼 운영자 쪽 파일 `operator/isa/audit_binding_<job>.json`으로 옮겼다. S3: SIGMA 봉인은 **판정할 표적 데이터가 있을 때만**(Job B가 내보내지고 분석됨) 최종 판정이 연다. 멈춘 시도의 종료 기록과 반환 묶음은 SIGMA를 열지 않는다. S4: 인스턴스 재사용 규칙과 사용 기록 `$INST/USE_LEDGER.jsonl`(§2). S5: 반환 묶음의 공개 부분을 운영자·심판 쪽의 솔트 없는 σ 의존 값 전부와 대조하는 σ 위생 검사, 공개용 `SHA256SUMS`와 비공개 부분의 분리(§10.1). 예행연습은 모든 실패 분기의 작업 공간을 종료 기록·반환 묶음까지 만든다(SIGMA 파일을 읽을 수 없게 둔 채로).
- 출처: `w13_campaign_v4_1/package/`를 복사해 고쳤다(복사 기록과 sha256: `../PROVENANCE_COPY_W14.json`, 바꾼 파일: `../PROVENANCE_W14.json`). 고친 이유는 Fable 5.2 Max 하드웨어 패키지 검토(`verification/fable_egm_v41/egm_v41_raw.json` reviews[2])와 V-eval4 조건 C1–C5, 결정 H-D7(`MILESTONE_H.md`)이다. 지적별 처리표는 `../RESULTS.md` §2.
- 대상 독자: 자기 IBM Open Plan 계정으로 직접 제출할 사용자. 운영자·분석자·심판 역할을 **한 기계에서 디렉터리로 나누어** 함께 맡는 경우를 기본으로 적었다(§0.2). 별도 분석자는 선택이다.
- 범위: 준비, 제출 명령, 결과 처리, 종료. 이 안내서와 스크립트를 만든 에이전트는 IBM에 아무것도 제출하지 않았고, 자격 증명을 쓰지 않았고, IBM 계정에 접속하지 않았다. 제출은 사용자가 한다.
- **등록 상태.** 이 패키지는 **v4.x 등록 파일을 그대로 읽는다.** 캡, 허용 오차, α_KF, 분할, 시간 창, 샘플러 옵션, 배치 필터, 프로브 계획은 모두 등록에서 온다(스크립트에 숫자를 고정하지 않았다). v4.2 등록은 아직 동결되지 않았다. PART integrate가 PART caps, PART rule, PART chain의 조각을 합친 초안 `../../campaign_v4_2_DRAFT.json`을 만들었다(동결은 아직). 이 안내서의 숫자(cap 21/10/3/35/111/278 s 등)는 그 초안의 값이다. 동결 등록의 값이 다르면 **스크립트가 등록 값을 따른다**. 하드웨어에는 동결된 v4.2 등록을 재블라인드한 인스턴스(§2)만 쓴다.
- 판정 근거와 한계: M4H 기준 H1–H8은 가정 잡음 모형 안에서 조건부로 충족되었다(v4.1, V-eval4). 하드웨어 성공을 보장하지 않는다. 이 연구는 하드웨어 벤치마크이고 암호해독이 아니다.
- 한 장 요약: `CHECKLIST_KO.md`.

## 표기

| 표시 | 뜻 |
|:--|:--|
| **[등록 규칙]** | 등록 파일에 고정된 규칙. 데이터를 본 뒤 바꿀 수 없다. 스크립트가 강제한다. |
| **[스텁 확인]** | 이 파트의 예행연습(`ref/rehearsal_v42.py`)에서 가짜 `qiskit_ibm_runtime`(흉내 모듈, qiskit-aer로 실행)으로 흐름과 실패 분기를 확인했다. 실제 IBM 동작은 보장하지 않는다. |
| **[API 사실]** | PART api가 공식 문서·릴리스 노트·소스에서 확인한 사실(`../../api/API_FACTS.md`, 조회일 2026-12-07). |
| **[미확인-IBM]** | 계정이나 실제 job 없이는 확인할 수 없는 것. 프로브와 스모크 시험이 잰다. |
| **[사용자 결정]** | 사용자가 정하는 항목. 이 안내서에는 §0.3의 몇 개만 남았다. |

## 바뀌지 않는 원칙 (먼저 읽기)

1. **API 키를 저장소 안의 어떤 파일에도 쓰지 않는다.** 계정은 `getpass`로 입력해 `~/.qiskit/qiskit-ibm.json`에만 저장한다(§1.3).
2. **실행 작업 공간 `$WS`, 재블라인드 인스턴스 `$INST`, 예행연습 디렉터리는 모두 저장소와 모든 git 작업 트리 밖에 둔다.** `tools/autosync.sh`가 저장소 변경을 즉시 푸시한다. 스크립트가 거부한다 [스텁 확인].
3. **작업 공간 하나 = 시도 하나.** 설정은 첫 사전 점검이 고정한다. 바꾸려면 새 `$WS`를 만든다(§1.4, §9).
4. **등록된 job 하나 = IBM job 하나.** 제출 전에 의도 기록을 남긴다. 오류가 나면 다시 제출하지 말고 `reconcile`을 쓴다(§5.3) [등록 규칙].
5. **데이터 전에 공개하고, 공개본을 다시 내려받아 sha256을 확인한 값만 쓴다**(§0.4). 로컬 사본의 값을 그대로 옮겨 적지 않는다.
6. **봉인은 둘이다.** PSI 봉인(`$INST/referee_psi/`: KAT 키, KF, Job B 순서 시드)은 감사·관문·Job B 유효성·순서 도구가 데이터 전에 읽는다. SIGMA 봉인(`$INST/referee_sigma/`: 표적 ID → 키)은 **분석자 약속값(decode와 KF-G)과 중복 키 차단 결과가 공개된 뒤, 최종 판정 명령 안에서만** 열린다. 그 전에는 열지 않는다(스크립트가 거부한다). 심판은 decode 약속값을 내용에서 다시 계산하고, 입력 해시와 공개값을 대조하고, 고정 분석자로 다시 재현한다(C1). 심판은 IBM job을 기록된 job id로 다시 가져와 고정 내보내기로 다시 내보내고 공개 샷 파일 sha256과 비교한다(내보내기 충실도, F13) [등록 규칙].
7. **ID와 키를 잇는 정보는 봉인 디렉터리에만 있다.** 회로 파일, ID별 회로 해시, 운영자 매니페스트의 sha256은 최종 판정 전에 공개하지 않는다. 공개 파일에 있는 σ 관련 값은 비밀 솔트(32바이트)가 든 약속값뿐이다(F8). KAT 회로는 키 2·3 표적 회로와 ID 주석 한 줄만 다르기 때문이다. 이 규칙은 **멈춘 시도와 데이터 없는 종료 기록을 포함한 모든 시도의 반환 묶음**에 적용된다(S1, S5): `preflight.json`·이벤트 기록·감사 영수증·`SHA256SUMS`에도 솔트 없는 σ 의존 값(운영자 매니페스트·ISA 매니페스트의 sha256, ID별 회로·ISA 해시, 그것들을 넣은 다이제스트, 심판 쪽 파일의 sha256)이 없다.
8. 결과는 등록된 분류(성공 / 거짓 인증 / 부분 / 부분(DUPLICATE_KEY) / 결론 없음) 중 하나와 중복 키 표지, 무작위화 p-값(또는 "계산 안 됨")으로만 보고한다(§7.4).

## 공통 환경 변수 (모든 명령 앞에 한 번)

```bash
export R6=/Users/topamini/code/양자연구/research/r6_m4_redesign
export PKG=$R6/w14_campaign_v4_2/integrate/chain     # 초안 등록이 고정한 통합 사본
export G=$PKG/guide/ref                          # 참조 스크립트(체인 R v4.2)
export PY=$HOME/r6_hw_venv/bin/python            # 운영 venv (§1.1)
export REG=<동결된 v4.2 등록 파일>                 # 동결 단계가 정함
export INST=$HOME/r6_instance_YYYYMMDD           # 재블라인드 인스턴스 (§2; 저장소 밖)
export WS=$HOME/r6_hw_run_YYYYMMDD               # 작업 공간 (저장소 밖; 시도 하나)
export BK=ibm_kingston                           # 백엔드 (§0.3 U-1)
```

모든 스크립트는 `$PY -I $G/<스크립트> --ws $WS ...`로 부른다. 설정 파일을 손으로 고치지 않는다(고치면 다음 단계가 거부한다).

---

## 0. 전제

### 0.1 w13 안내서에서 바뀐 것

| # | 바뀐 것 | 근거 |
|--:|:--|:--|
| 1 | 체인 R이 등록 모듈을 그대로 쓴다: Job B 순서는 등록 시드와 `pub_order_v41`(새로 뽑지 않음), 분석은 `analyst_v41`(decode + KF-G 파일), 사전 job 판정은 `prejob_v41`(패키지 평가기는 교차 확인), 심판은 `referee_v42`(→ `referee_v41`) | Fable Blocker 1 |
| 2 | 설정 템플릿이 없다. 사전 점검이 등록과 인스턴스에서 설정을 만들고, **쓰기 전에** 검사하고, 기존 설정과 다르면 거부하고, `run_config.json`을 `RUN_FILES.sha256`에 넣는다 | Fable Major 1, 2 |
| 3 | 심판 감싸개 `referee_v42.py`: decode 약속값 재계산, 입력 해시 대조, 공개값 대조, 고정 분석자 재현(C1). 중복 키 차단과 무작위화 p-값(H-D7 (3)) | C1, H-D7 (3) |
| 4 | 강화 감사 파일(`isa_audit.py`, `referee_isa_audit.py`, `common.py`, `audit_config.json` 등)을 불러올 때마다 등록 고정값과 대조한다 | C2 |
| 5 | 분석자 디렉터리는 허용 목록 파일만, `__pycache__`/.pyc 없음, 실행 전후 검사 | C3 |
| 6 | 예산 규칙 `protocol42/budget_v42.py`: v4.x 등록을 읽고, 사용량이 없거나 NaN이면 cap + 허용 오차로 센다. 사전 job과 프로브를 480 s 안에 넣는다 | C5, H-D7 (2) |
| 7 | 사용량은 `qpu_charge_time_seconds`(상태 complete일 때만), 남은 허용량은 `usage_remaining_seconds`를 이름으로 읽는다. qiskit-ibm-runtime **0.51.0 고정**, 스모크 시험 | H-D7 (5), API M01–M07 |
| 8 | 제출 멱등성(의도 기록, `reconcile`, 중복 규칙), 대기 중 job은 "기다림", 데이터 없는 시도의 종료 기록 | Fable Major 4–8 |
| 9 | 재블라인드 `reblind_v4x.py`와 검사기 `derive_check.py`: 하드웨어에는 재블라인드 인스턴스만 | H-D7 (4), C4 |
| 10 | 공개 장소 두 선택지와 다시 내려받기 확인(`s5_publish.py`) | Fable Major 12 |

### 0.2 역할 (한 기계, 디렉터리로 구분)

| 역할 | 디렉터리 | 하는 일 | 열면 안 되는 것 |
|:--|:--|:--|:--|
| 운영자 | `$WS/operator/`, `$WS/handoff/`, `$INST/operator/` | 사전 점검, 백엔드, 배치, ISA 준비, 제출, 결과 가져오기, 내보내기 | `$INST/referee_psi/`(심판이 순서를 내주기 전), `$INST/referee_sigma/` |
| 분석자 | `$WS/analyst_<job>/` | 허용 목록 파일과 샷 파일만으로 분석, 약속값 기록 | 회로, 봉인 파일, IBM 계정, 다른 `$WS` 파일 |
| 심판 | `$WS/referee_sealed/`, `$WS/referee_check/`, `$INST/referee_psi/`, `$INST/referee_sigma/` | 제출 전 감사(PSI만), 시드 보관·공개, 다시 가져오기(F13), 관문(PSI만), 최종 판정(여기서만 SIGMA) | 최종 판정 전의 SIGMA 봉인 |

- 운영자는 회로를 가지므로 σ를 계산할 수 있다(r = 11; 정리 문서 §B4 요구 10). 그래서 운영자의 재량(재시도, 취소, 데이터 고르기)은 등록 규칙으로만 한다. 감사도 회로를 읽지만 표적 키는 기록하지 않는다(§3).

- 한 사람이 세 역할을 모두 하면 캠페인 이름은 "사전 등록, **비블라인드**"다. 이 경우에도 디렉터리 구분과 순서는 지킨다(스크립트가 순서를 강제한다).
- **별도 분석자(선택, U-4):** `s4f_analyst.py pack`이 만든 tar 파일만 건넨다. 분석자는 압축을 푼 디렉터리에서 출력된 명령 한 줄을 실행하고 `out/decode_<job>.json`, `out/kfg_<job>.json`을 돌려준다. 운영자는 `s4f_analyst.py record`로 받는다(§6.2). 분석자가 약속값을 직접 공개하면 더 좋다.

### 0.3 남은 사용자 결정 (이것만 정한다)

| 번호 | 결정 | 기본값 (따로 정하지 않으면) |
|:--|:--|:--|
| U-1 | 백엔드 | `ibm_kingston`(가정 모형의 근거). 쓸 수 없으면 같은 Heron r2인 `ibm_fez`, `ibm_marrakesh`. `ibm_torino`는 퇴역 [API 사실 F15]. Job A 전에 기록·공개 |
| U-2 | 선택 프로브 P1b, P2를 선언할지 | 남은 허용량이 499 s 이상이면 P1 + P1b + P2, 아니면 P1만(465 s 이상). 표는 §4.1 |
| U-3 | 공개 장소 | 선택지 1(공개 gist) 또는 선택지 2(사용자가 고른 공개 저장소). §0.4 |
| U-4 | 별도 분석자 | 없음(비블라인드 표기). §0.2 |
| U-5 | 자동승인 결정 H-D1–H-D7의 확인 | `MILESTONE_H.md`의 표. 하나라도 바꾸면 등록 개정과 재검증 |

운영 중 판단은 남기지 않았다. 배치 필터와 시뮬레이션 영역, 시간 창, 재시도, 사용량 미보고, 중복 제출, 대기 중 job, 데이터 없는 종료는 모두 등록 규칙과 스크립트가 정한다(§9).

### 0.4 공개 (데이터 전, 그리고 단계마다)

**선택지 1 — 공개 gist** (시도마다 gist 하나, 고칠 때마다 시각이 남는 개정판):
```bash
gh gist create --public -d "r6-v42-<attempt>" $WS/publish/RUN_FILES.sha256      # 첫 파일; gist id를 적어 둔다
gh gist edit <gist-id> --add $WS/publish/<파일>                                  # 다음 파일마다
mkdir -p $WS/readback
curl -fsSL https://gist.githubusercontent.com/<user>/<gist-id>/raw/<파일> -o $WS/readback/<파일>
```
**선택지 2 — 사용자가 고른 공개 저장소** (저장소 밖에 clone; 시도마다 디렉터리 하나; 커밋 시각이 기록):
```bash
mkdir -p <clone>/r6-v42-<attempt> && cp $WS/publish/<파일> <clone>/r6-v42-<attempt>/
git -C <clone> add r6-v42-<attempt> && git -C <clone> commit -m "r6-v42-<attempt>: <파일>" && git -C <clone> push
curl -fsSL https://raw.githubusercontent.com/<user>/<repo>/$(git -C <clone> rev-parse HEAD)/r6-v42-<attempt>/<파일> \
     -o $WS/readback/<파일>
```
**다시 내려받기 확인 (두 선택지 공통):**
```bash
shasum -a 256 $WS/readback/<파일> $WS/publish/<파일>       # 두 값이 같아야 한다 (눈으로 확인)
$PY -I $G/s5_publish.py --ws $WS readback --downloaded $WS/readback/<파일>
#   -> READ-BACK OK ... 다음 단계가 받을 값(--public-run-files <hex> 또는 --public-file <경로>)을 출력
$PY -I $G/s5_publish.py --ws $WS list       # 지금 공개할 파일과 순서
```
- 연구 저장소(이 저장소)는 비공개일 수 있고 자동 푸시되므로 공개 장소가 아니다. `$WS` 전체를 커밋하지 않는다. 공개하는 것은 아래 표의 파일 사본뿐이다.
- `<attempt>`는 `s5_publish.py list`가 출력하는 `r6-v42-<attempt id>`다.

| 파일 | 언제 | 다시 읽어 쓰는 곳 |
|:--|:--|:--|
| 재블라인드 공개 파일 4개(`$INST/public/`) | 재블라인드 직후, 사전 점검 전 | `s0_preflight.py --campaign-sha256` |
| `RUN_FILES.sha256` | 사전 점검 직후, 첫 QPU job 전 | 모든 제출의 `--public-run-files` |
| `probe_declaration.json` | P1 전 | 기록 |
| `probe_P1.json`(`P1b`, `P2`) | 프로브마다 | 기록 |
| `calib_report.json`, `shots_PRE.sha256` | 사전 job 판정 뒤, Job A 전 | 기록 |
| `shots_A.sha256`, `commitments_A.txt` | A 분석 뒤, 관문 전 | `s4g_referee.py refetch --job A`, `gate --public-file` |
| `refetch_A.json` | 다시 가져오기 뒤, 관문 전(F13) | 관문이 읽음 |
| `gate_A.json` | 관문 뒤, B 전 | 기록 |
| `shots_B.sha256`, `submission_B.json`, `commitments_B.txt` | B 분석 뒤, 최종 판정 전 | `s4g_referee.py refetch --job B`, `final --public-file` |
| `refetch_B.json` | 다시 가져오기 뒤, 최종 판정 전(F13) | 최종 판정이 읽음 |
| `dupblock_B.json`, `outcome.json`, `PUB_ORDER_B.opening.json` | 최종 판정 뒤 | 기록 |
| SIGMA·PSI 봉인 열기(`$INST/referee_sigma/`, `referee_psi/`의 사상과 솔트) | **표적 데이터가 있는** 최종 판정과 `outcome.json` 공개 뒤. 멈춘 시도(Job B 데이터 없음)에서는 열지도 공개하지도 않는다(§2 재사용 규칙) | 누구나 약속값을 다시 계산 |
| 반환 묶음의 공개 부분(`return/public/`, `return/SHA256SUMS`, `return/leakscan_public.json`, `return/sigma_hygiene.json`) | `s6_package.py` 뒤, 두 검사가 깨끗할 때(모든 시도) | 기록 |

---

## 1. 환경 (QPU 없음)

### 1.1 운영 venv (연구 venv와 분리)

```bash
uv venv --python 3.11 $HOME/r6_hw_venv
uv pip install --python $HOME/r6_hw_venv/bin/python \
    "qiskit==2.6.3" "qiskit-aer==0.18.4" "qiskit-qasm3-import==0.6.0" "numpy==2.4.6" "qiskit-ibm-runtime==0.51.0"
```
- **qiskit-ibm-runtime는 0.51.0으로 고정한다** [등록 규칙, API 사실 M01]. 0.52.0부터 한 job 안에서 PUB마다 다른 shots를 쓰면 제출 전에 거부된다. Job A(8,192 × 5 + 2,048 × 2), Job B(8,192 × 13 + 2,048 × 4), P1(2,048/512/1,024)이 모두 해당한다. 0.51.0은 경고만 하고 최상위 `SamplerV2`가 서버 쪽 sampler다. **2026-12 서버가 섞인 shots를 아직 받는지는 [미확인-IBM]이다.** 프로브 P1(섞인 shots, cap 21 s)이 첫 QPU job으로 이것을 확인한다. 받지 않으면 P1 제출이 거부되고(사용량 0) 시도가 끝난다. 그러면 등록 개정(shots별로 job 나누기)이 필요하다.
- 0.51.0이 qiskit 2.6.3과 함께 설치되지 않으면 실행하지 않는다(다른 qiskit은 패키지 검사를 다시 해야 한다).
- 사전 점검, 프로브, 사전 job, 캠페인 사이에 버전을 바꾸지 않는다. 스크립트는 설치 버전이 고정값과 다르면 거부한다.

### 1.2 스모크 시험과 예행연습 (필수)

```bash
# (a) 예행연습: 동결 등록 + 스텁 런타임으로 안내서 전체와 실패 분기 (저장소 밖 임시 디렉터리)
export RH=$HOME/r6_rehearsal_tmp            # 저장소 밖; 끝나면 지운다 (§10.3)
# 예행연습 전용 재블라인드 인스턴스 (하드웨어용 $INST와 별개; 자기 시드를 가짐)
$PY -I -B $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 <동결 sha256> --out $RH/inst
$PY -I -B $G/rehearsal_v42.py --base $RH/run --registration $REG --registration-sha256 <동결 sha256> \
    --instance $RH/inst --phase all --out $RH/rehearsal.json            # 기대: "ok": true, happy "success"
# 동결 전 연습: $REG 자리에 초안 $R6/w14_campaign_v4_2/integrate/campaign_v4_2_DRAFT.json 을 그대로 쓴다
#   (PART integrate i3_e2e.py가 이 방법으로 안내서 전체를 돌렸다; draft/make_rehearsal_registration.py는 쓰지 않는다)
```
- 예행연습은 IBM에 접속하지 않는다. 가짜 런타임은 `$RH/run/stubs/`에만 쓰이고, 실제 실행의 import 경로에는 없다. 예행연습 작업 공간은 스텁에만 제출할 수 있다(실제 런타임이면 거부) [스텁 확인].
- 삭제 보호: 예행연습은 `--base` 안에 있고, 비예행연습 설정이나 실제 IBM job 기록이 없는 디렉터리만 지운다. **실제 `$WS`를 `--base`로 주지 않는다.**

```bash
# (b) API 스모크 시험 — 계정 없이 (사전 점검 뒤, §1.4)
$PY -I $G/api_smoke.py --ws $WS offline
#   버전 = 0.51.0, SamplerV2 = qiskit_ibm_runtime.sampler, 모든 cap의 옵션 이름, 가짜 백엔드 로컬 모드에서
#   P1·PRE·A·B의 등록 shots 목록 실행(클라이언트 쪽 섞인 shots 검사), 사용량 파서 -> PASS
# (c) API 스모크 시험 — 계정 저장 뒤, job 없음 (§1.3 뒤)
$PY -I $G/api_smoke.py --ws $WS account --backend $BK
#   service.usage()의 키 이름(식별자는 저장하지 않음), usage_remaining_seconds를 이름으로 읽기, 백엔드 target의
#   if_else, 실제 백엔드 객체로 모든 cap의 sampler 생성 -> PASS
```
- 첫 QPU job(P1)은 두 스모크 기록이 모두 PASS여야 제출된다.
- `usage_fields`가 FAIL이면(시간 필드 없음, RU만 있음) 남은 허용량을 IBM 대시보드에서 읽어 모든 제출에 `--remaining-s <초>`로 넘긴다. 스크립트는 서비스 값과 대시보드 값 중 **작은 값**을 쓴다. RU 값은 초로 읽지 않는다 [API 사실 M03].

### 1.3 계정 (사용자 본인, 저장소 밖)

```bash
$PY -I -c "from getpass import getpass; from qiskit_ibm_runtime import QiskitRuntimeService as S; \
S.save_account(channel='ibm_quantum_platform', token=getpass('IBM Cloud API key: '), \
instance=input('instance (CRN or name): '), name='r6-open', overwrite=False)"
chmod 600 ~/.qiskit/qiskit-ibm.json
```
- `set_as_default`를 쓰지 않는다(기존 기본 계정을 바꾸지 않음). 스크립트에는 `--account-name r6-open`을 사전 점검 때 한 번 준다. 같은 이름이 이미 있으면 저장이 실패한다(`overwrite=False`): 다른 이름을 쓴다.
- 키를 명령줄 인자, 환경 변수, 저장소, `$WS`에 쓰지 않는다. 스크립트는 토큰 인자를 쓰지 않는다 [스텁 확인].
- channel 이름과 인자는 0.51.0 문서와 같다 [API 사실 F03, F04].

### 1.4 사전 점검 (작업 공간 = 시도 하나)

```bash
$PY -I $G/s0_preflight.py --ws $WS --instance $INST --campaign-sha256 <공개본에서 다시 읽은 파생 등록 sha256> \
    --account-name r6-open [--prior-attempt-ws <같은 등록의 앞선 $WS> ...]
#   -> PREFLIGHT OK, run files N hashed, "PUBLISH NOW: publish/RUN_FILES.sha256 ..."
```
- 하는 일: `$WS`가 저장소·git 밖인지 → 등록 sha256 → v4.x 블록, 예산 블록 해석 → 모든 모듈 고정값 → 강화 감사 파일 고정값(C2) → 분석자 보기·허용 목록·운영자 매니페스트 sha256 → 납품 회로 → 사전 job·프로브 회로 → 봉인 대응표와 시드가 저장소 밖이고 모드 600인지 → 버전(0.51.0, qiskit 2.6.3) → **실행 파일 전부가 등록 고정값과 같은지**(`operator_chain.run_files_pinned`, F1) → **인스턴스가 등록된 재블라인드 규칙·도구로 만들어졌는지와 derive_check 공개 검사**(`reblind_derivation`, F2) → **문제가 하나라도 있으면 아무것도 쓰지 않고 거부.** 통과하면 설정을 쓰고 `RUN_FILES.sha256`을 만든다.
- 같은 `$WS`에서 다른 인자로 다시 부르면 거부한다("needs a new workspace") [스텁 확인]. 확인만 하려면 `--recheck`.
- 같은 등록의 앞선 시도가 28일 창 안에 있으면 `--prior-attempt-ws`로 모두 준다. 그 사용량이 예산 규칙 H에 들어간다(§8).
- 이어서 §0.4대로 `RUN_FILES.sha256`을 공개하고 다시 내려받아 sha256을 확인한다. 이후 모든 제출에 `--public-run-files <hex>`.

---

## 2. 재블라인드 (하드웨어 직전, 사용자가 직접) [H-D7 (4), C4]

기존 ID와 봉인 대응표는 자동 푸시된 저장소에 있었으므로 노출된 것으로 본다. 하드웨어에는 **재블라인드 인스턴스만** 쓴다(사전 점검이 다른 경우를 거부한다).

```bash
$PY -I $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 <동결 sha256> --out $INST
$PY -I $PKG/secrets/derive_check.py --instance $INST --mode public                  # 공개 검사 -> PASS
$PY -I $PKG/secrets/derive_check.py --instance $INST --mode psi --mode operator     # PSI 봉인 + 운영자 쪽 -> PASS
#   --mode sigma 는 쓰지 않는다: SIGMA 봉인은 최종 판정(§7.3)만 연다
```
- 등록된 파생 규칙: `$PKG/secrets/REBLIND_V4X_RULE.json`(형식 `r6-reblind-v4x-rule/2`). 새 ID(OS 난수, 노출된 ID와 겹치지 않음), σ = 키 → 표적 ID의 균등 무작위 전단사(`secrets.SystemRandom().shuffle`), KAT 키도 따로 균등 배정, 새 Job B 순서 시드와 약속값. 파생 등록은 동결 등록과 **ID, ID에서 나온 해시, Job B 순서 약속값, `reblinding` 블록 하나만** 다르다. `reblinding` 블록에는 σ 약속값, PSI 약속값, 운영자 매니페스트 약속값이 있고, 셋 모두 봉인 파일에 든 32바이트 솔트로 만든다. **운영자 매니페스트의 솔트 없는 sha256은 어디에도 공개하지 않는다**(v1 도구는 이것을 공개했고, 가능한 배정 10! × 2!개를 해시하면 σ가 나왔다: 정리 문서 §B4, V-theory42 B-1; F8). 도구는 쓰기 전에 누설 검사를 한다(금지 해시 목록 + 배정을 바꿔 다시 만든 공개 파일과의 비교). `RUN_FILES.sha256`도 운영자 매니페스트를 솔트가 든 약속값으로만 적는다. `derive_check.py`가 이것을 증명한다(캡을 바꾼 파생 등록, 바뀐 회로 파일은 FAIL) [스텁 확인]. 규칙·도구·검사기의 sha256은 등록 블록 `reblind_derivation`에 고정되어 있다. `reblind_v4x.py`는 등록과 다른 규칙·도구면 거부하고, `derive_check.py`는 `rule_is_the_registered_rule`, `tool_is_the_registered_tool`을 확인한다(F2).
- `$INST`가 저장소나 git 작업 트리 안이면 거부한다. 봉인 파일은 모드 600, 디렉터리 700이다.
- `$INST/public/`의 네 파일(파생 등록, 분석자 보기, 허용 목록, `COMMITMENTS.txt`)을 §0.4대로 공개하고, 파생 등록을 다시 내려받아 `shasum -a 256`으로 확인한 값을 사전 점검에 준다.
- **봉인 파일 백업(심판):** `$INST/referee_psi/` 세 파일(KAT 사상, 솔트, Job B 시드)과 `$INST/referee_sigma/` 두 파일(표적 사상, 솔트)을 오프라인 두 번째 장소에 복사한다. SIGMA 백업은 열지 않은 채로 둔다. 잃으면 Job B를 검증할 수 없다(무효).
- **인스턴스 재사용 규칙 [등록 규칙, S4; 정리 문서 §B4 요구 3, 6, 12].** 인스턴스는 다음 중 하나가 일어나는 순간 **소각**된다.
  - (a) SIGMA 봉인을 열었다(`s4g_referee.py final`이 표적 데이터가 있는 판정에서만 연다; 열기 **전에** 기록).
  - (b) σ에 의존하는 자료가 운영자 쪽을 떠났다: Job B(표적 job) 제출 의도 기록(표적 회로가 ID와 함께 IBM으로 감; `sampler.run` **전에** 기록), 또는 사용자가 반환 묶음의 `operator_side/`·`referee_sealed/`, 회로·ISA 파일, ID별 파일을 공개하거나 넘김(`s6_package.py --ws $WS --record-burn "<무엇>"`으로 기록).
  - 기록은 `$INST/USE_LEDGER.jsonl`(ID·키 없음, 모드 600)에 남는다. **소각된 인스턴스로는 새 시도를 할 수 없다**: `s0_preflight.py`가 새 `$WS`를 거부하고(`--prior-attempt-ws`로 준 앞선 작업 공간의 기록도 본다), 다른 시도가 소각한 인스턴스로는 Job B를 제출하지 않는다. 새 시도에는 **새 재블라인드**(위 명령, 새 `$INST`)가 필요하다.
  - Job B 제출 전에 멈춘 시도(프로브·사전 job DO_NOT_START, 감사 경보, 관문 STOP, 규칙 U2·H, Job B 창 지남, A 끊김 등)는 SIGMA를 열지 않고 종료되고(§9), 반환 묶음에도 솔트 없는 σ 의존 값이 없다. 그 인스턴스는 소각되지 않았으므로 다음 시도에 **다시 쓸 수 있다**(`s6_package.py` 출력 `instance: not burned`). 다만 `operator_side/`와 `referee_sealed/`는 공개하지 않는다.
  - 판단이 애매하면 새 인스턴스를 만든다. 재블라인드 결정은 봉인 사상의 내용을 보지 않고 이 규칙으로만 한다(정리 문서 §B4 요구 2).

---

## 3. QPU 없는 준비 (백엔드, 배치, ISA, 감사, 시드)

```bash
$PY -I $G/s2_backend.py --ws $WS --list
$PY -I $G/s2_backend.py --ws $WS --backend $BK                      # -> BACKEND CHECK OK
$PY -I $G/s4a_layout.py --ws $WS --snapshot $WS/operator/calib_${BK}_<UTC>.json   # -> 배치 선택 (exit 0)
$PY -I $G/s4b_prepare.py --ws $WS --backend $BK                     # -> PREPARE OK (level 1)
$PY -I $G/s4c_audit.py --ws $WS --job A                             # 심판: 등록 감사 + 강화 감사
$PY -I $G/s4c_audit.py --ws $WS --job B
$PY -I $G/s4p_order.py --ws $WS check                               # 심판: 봉인 시드가 등록 약속값을 여는가
```
- **백엔드 점검:** operational, `if_else`, CZ, T5 배치 수, 기본 rep_delay ≤ 등록 한도(초안 값 1.60 ms; 이보다 크면 비관 모형에서 B가 cap에 끊김 → 시작 안 함), 모든 등록 cap으로 sampler 생성.
- **배치 [등록 규칙]:** 필터(CZ ≤ 5e-3, 제어 판독 ≤ 3e-2, T1 ≥ 100 µs, T2 ≥ 50 µs)를 통과하고 **시뮬레이션 영역 안**(CZ ≤ 3.35e-3, 판독 ≤ 5e-2, T1 ≥ 177 µs, T2 ≥ 91 µs, sx ≤ 3.75e-4)이어야 한다. 아니면 그날은 실행하지 않는다(덮어쓰기 옵션 없음). `--pick 2` 등으로 다른 순위를 고를 수는 있다.
- **ISA 준비가 구조 검사에서 실패하면** `--force --level 0`으로 한 번 더 준비하고 감사를 다시 한다(등록이 0과 1을 허용). Job A를 제출한 뒤에는 다시 준비할 수 없다.
- **감사 경보**(등록 감사 또는 강화 감사)면 제출하지 않는다. 시도가 끝난다(결론 없음, 고친 뒤 재등록) [등록 규칙].
- **감사의 키(F9):** KAT·KF 키는 PSI 봉인에서 읽는다. 표적 키는 봉인에서 읽지 않는다. 표적 회로마다 노출된 기반 회로(v4.1 납품) 중 ID 주석 줄만 다른 것을 찾아 그 키로 감사하고(라벨 불변 결합), 표적 키들이 1..10의 전단사인지 확인한다. 표적 행은 키 없이 기록한다. 최종 판정은 SIGMA를 연 뒤 이 결합이 SIGMA와 같은지 확인한다(다르면 결론 없음, `AUDIT_BINDING_NOT_SIGMA`).
- 감사 파일은 불러올 때마다 등록 고정값과 대조한다. 바뀐 파일은 거부한다(C2) [스텁 확인].
- 이 단계들을 사전 job보다 먼저 한다(Fable Nit: 같은 날 QPU를 쓰기 전에 실패할 일을 먼저 확인).

---

## 4. 프로브 (QPU 수 초, 480 s 안에 들어감)

### 4.1 선언

```bash
$PY -I $G/s3_probe.py --ws $WS declare --set P1,P1b,P2     # 또는 --set P1 / P1,P1b / P1,P2
```
선언을 공개한 뒤 바꿀 수 없다. 첫 job 전 필요한 남은 허용량(초안 값; 스크립트가 등록에서 계산해 출력):

| 선언 | P1 전 | P1b 전 | P2 전 | PRE 전 | A 전 | B 전 |
|:--|--:|--:|--:|--:|--:|--:|
| P1 | 465 | – | – | 439 | 399 | 283 |
| P1 + P1b | 480 | 454 | – | 439 | 399 | 283 |
| P1 + P2 | 484 | – | 458 | 439 | 399 | 283 |
| P1 + P1b + P2 | 499 | 473 | 458 | 439 | 399 | 283 |

### 4.2 명령

```bash
$PY -I $G/s3_probe.py --ws $WS build  --job P1 --backend $BK
$PY -I $G/s3_probe.py --ws $WS submit --job P1 --backend $BK --confirm P1 --public-run-files <hex> [--remaining-s <대시보드>]
$PY -I $G/s3_probe.py --ws $WS fetch  --job P1      # exit 3: 대기 중 -> 기다렸다 다시; exit 4: 사용량 집계 대기 -> usage
$PY -I $G/s3_probe.py --ws $WS usage  --job P1      # 사용량만 다시 읽기 (등록된 횟수·간격)
# 선언했으면 P1b, P2도 같은 세 줄
```

### 4.3 판정 [등록 규칙: operator_chain.probe_rules]

F5 문턱(0.5), F13 문턱(π1 ≥ 0.05, p11 < π1²/3), PAT/PATC 기대 패턴은 등록 `operator_chain.probe_rules.thresholds`, `expected_patterns`에서 읽는다(F3). 보고서의 `constants_source`가 "registration operator_chain.probe_rules"여야 한다.


| 항목 | 통과 기준 | 실패하면 |
|:--|:--|:--|
| F1 완료, F2 레지스터·shots | DONE, ca·cb 4비트, shots = 등록 | 시작 안 함 |
| F3 메타데이터 반환, F4 고정 내보내기 | 모든 PUB의 `circuit_metadata.id` = ID | 시작 안 함(Job B 순서 되돌리기와 내보내기가 이것에 기댄다) |
| F5 행 맞춤, F6 순서 가드, F7 비트 규약 | u = v ≥ 0.5, 경보 없음, PAT 30 / PATC 225 | 시작 안 함 |
| F8 회로 속 측정 오류 | e ≤ 5e-2(시뮬레이션 영역) | 영역 밖 → 시작 안 함. 3e-2 초과면 다른 배치 권고(PRE 전, 배치를 바꾸면 ISA·감사 다시) |
| F9 사용량 | **보고되어야 함**(아니면 사전 job이 P5로 끝나므로 시작 안 함). 사용량 ÷ 비관 예측 ≤ 등록 최대비(초안 1.43, 묶는 job PRE) | 시작 안 함 |
| F11 cap 수락 | P1 cap 21 s로 제출됨 | P1 거부 → 시작 안 함(등록 개정). P1b·P2 거부 → `reconcile`(§5.3) 뒤 `skip --job P2`(0 s, 기록) |
| F12 cap 준수(P2) | P2가 cap으로 끊기고 사용량 ≤ 3 + 1 s | 시작 안 함(규칙 U2) |
| F13 획득 순서(P1b) | 기록만 | – |

- "시작 안 함"이면 그 시도는 끝난다. §9의 종료 기록을 만든다.
- 사용량 규칙(U1): 끝내 보고되지 않은 사용량은 cap + 5 s로 센다(P2만 시작 안 함). U2: 사용량 > cap + 5 s(P2: + 1 s)면 그 시도의 다음 QPU job은 없다.

---

## 5. 보정 사전 job PRE (QPU 수 초, cap 35 s, 480 s 안)

### 5.1 명령

```bash
$PY -I $G/s3c_calib.py --ws $WS build --backend $BK [--level 0]   # 배치는 layout_choice.json
$PY -I $G/s4c_audit.py --ws $WS --job PRE                          # 심판: KF0 = KF형, CALZ/CALT/CALZXT = CAL형
$PY -I $G/s3c_calib.py --ws $WS submit --backend $BK --confirm PRE --public-run-files <hex> [--remaining-s <대시보드>]
$PY -I $G/s3c_calib.py --ws $WS fetch          # 결과를 한 번만 내보냄; exit 3 대기, exit 4 사용량 집계 대기
$PY -I $G/s3c_calib.py --ws $WS usage          # 사용량만 다시 읽기
$PY -I $G/s3c_calib.py --ws $WS evaluate [--remaining-after-s <대시보드>]   # -> START / DO_NOT_START
```
- 판정은 **등록 모듈 `prejob_v41.evaluate`**가 내린다. 패키지 평가기는 교차 확인이고, 둘이 다르면 DO_NOT_START다.
- `fetch`는 내보내기만 한 번 하고, 사용량이 집계될 때까지 판정하지 않는다. 등록된 횟수만큼 읽어도 보고되지 않으면 `evaluate`가 DO_NOT_START(P5_USAGE_NOT_REPORTED)를 낸다(한 번에 끝나는 fetch 문제 해결: Fable Major 5) [스텁 확인].
- 남은 허용량은 규칙 W 값(서비스 값, 대시보드 값, 시작 값 − 센 사용량 중 가장 작은 값)이 들어간다. NaN이나 없는 값은 넘기지 않는다(C5).
- START는 **판정 시각부터 2시간 안에** Job A를 제출할 때만 유효하다 [등록 규칙]. 지나면 시도가 끝난다.
- 공개: `calib_report.json`, `shots_PRE.sha256` (Job A 전).

### 5.2 판정 규칙(요약, 등록 블록 calibration_prejob)

P0 무결성 · P1 최빈 셀 · P2 누설(KF0, 92/2,048 초과) · P3 비QND q0(CALZ, 193/12,288 초과) · P4 비QND q1(CALT, 192/6,144 초과) · P5 사용량(cap 35 + 5 s 초과, 미보고, 남은 허용량 < A 전 요구량). 하나라도 걸리면 DO_NOT_START.

### 5.3 제출이 애매할 때 (모든 job 공통)

```bash
# 제출 명령이 오류로 끝나면 같은 명령을 다시 내지 않는다 (의도 기록이 막는다)
$PY -I $G/<s3_probe.py|s3c_calib.py|s4d_submit.py> --ws $WS reconcile --job <J>
#   ADOPTED                        -> IBM에 job이 있었다; 그 job을 채택. 그대로 fetch
#   NONE_FOUND_CHECK_DASHBOARD     -> IBM 대시보드에서 태그 r6v42 / job-<J> 의 job이 없는지 직접 확인한 뒤:
$PY -I $G/<같은 스크립트> --ws $WS reconcile --job <J> --dashboard-shows-none   # -> VOID: 다시 제출 가능
#   ADOPTED_EARLIEST_DUPLICATES_PRESENT -> 가장 먼저 만들어진 job이 등록 job; 나머지는 취소하고 쓰지 않음:
$PY -I $G/<같은 스크립트> --ws $WS reconcile --job <J> --cancel-duplicates
```
- 중복 규칙은 결과를 보기 전에 정해진 규칙이다(만든 시각). 중복 job의 사용량도 예산 규칙 H에 들어간다 [등록 규칙] [스텁 확인].
- 클라이언트가 제출 전에 거부한 경우(예: 버전 문제)도 `reconcile`로 "없음"을 확인한 뒤 다시 낸다.

---

## 6. 캠페인 Job A와 관문

### 6.1 Job A

```bash
$PY -I $G/s4d_submit.py --ws $WS plan   --job A                          # 점검만
$PY -I $G/s4d_submit.py --ws $WS submit --job A --confirm A --public-run-files <hex> [--remaining-s <대시보드>]
$PY -I $G/s4e_fetch.py  --ws $WS fetch  --job A       # exit 3: 대기 중(결론 없음이 아님) -> 기다렸다 다시
$PY -I $G/s4e_fetch.py  --ws $WS usage  --job A       # 사용량이 final이 될 때까지 (관문이 요구)
```
- 거부 조건: 시도 정지, RUN_FILES 불일치, ISA·감사 영수증 불일치, PRE START 없음·만료·다른 배치, 배치가 필터·영역 밖, 예산 규칙(H, W), 버전 불일치.
- cap에 끊기면(ERROR, 코드 1305) 결론 없음. 다른 오류·취소도 결론 없음. 다시 돌리지 않는다.
- 공개: `shots_A.sha256`.

### 6.2 분석 A

```bash
$PY -I $G/s4f_analyst.py --ws $WS prepare --job A     # 허용 목록 파일 + 등록 + shots_A.json만 복사
$PY -I $G/s4f_analyst.py --ws $WS run     --job A     # C3 검사 -> python -I -B analyst_v41.py -> C3 검사
#   -> PUBLISH NOW: publish/commitments_A.txt (decode, KF-G 약속값)
# 별도 분석자: pack -> (분석자가 실행) -> record --decode ... --kfg ...
```
- 분석자 디렉터리에 다른 파일, 하위 디렉터리, `__pycache__`, .pyc가 있거나 파일 해시가 다르면 실행 전후 모두 거부한다 [스텁 확인].

### 6.3 관문 (심판)

```bash
# commitments_A.txt, shots_A.sha256을 공개하고 다시 내려받은 뒤
$PY -I $G/s4g_referee.py --ws $WS refetch --job A --public-file $WS/readback/shots_A.sha256
#   -> EXPORT FIDELITY job A: ... MATCH / MISMATCH   (publish/refetch_A.json 공개)
$PY -I $G/s4g_referee.py --ws $WS gate --public-file $WS/readback/commitments_A.txt --public-file $WS/readback/shots_A.sha256
#   -> GATE A: RUN_B / STOP; next job B: SUBMIT (cap_B') / STOP
$PY -I $G/s4p_order.py --ws $WS release               # SUBMIT일 때만: 봉인 순서를 운영자에게
```
- **다시 가져오기(내보내기 충실도, F13) [등록 규칙 `operator_chain.export_fidelity`]:** 심판이 자기 세션에서 제출 때 기록된 `ibm_job_id`로 IBM job을 다시 가져오고(상태 먼저), 고정 내보내기(`export_shots`)로 `$WS/referee_check/`에 다시 내보내고, 그 sha256을 **공개본에서 다시 내려받은** `shots_A.sha256`과 비교한다. 기록이 없거나 다르면 관문은 STOP이다(결론 없음). 운영자가 공개 전에 샷 파일을 바꾸면 여기서 잡힌다(C1은 이것을 보지 못한다). 한 사람이 모든 역할을 하면 같은 계정으로 다시 가져온다. 이것은 운영자의 로컬 파일을 신뢰 경로에서 빼지만 계정 소유자를 빼지는 못한다(보고에 적는다).
- 관문 = 내보내기 충실도(F13) → C1(decode 재계산·입력·공개값·재현) → 등록 관문(rev 1 + KF-G, **PSI 봉인만**) → U_A 규칙 U2 → 규칙 H로 `cap_B' = min(278, floor(480 − S_L − 5))`, `cap_B' ≥ 274`. S_L은 이 창의 셈한 사용량(프로브, PRE, A, 앞선 시도, 중복 job 포함). 고정된 w10 예산 도구와 교차 확인한다.
- 공개: `gate_A.json`.

---

## 7. Job B와 최종 판정

### 7.1 Job B (A 결과 수신 2시간 안) [등록 규칙]

```bash
$PY -I $G/s4c_audit.py --ws $WS --job B        # (권장) 제출 직전에 한 번 더
$PY -I $G/s4d_submit.py --ws $WS submit --job B --confirm B --public-run-files <hex> [--remaining-s <대시보드>]
$PY -I $G/s4e_fetch.py  --ws $WS fetch --job B && $PY -I $G/s4e_fetch.py --ws $WS usage --job B
```
- PUB는 봉인 시드로 정해진 순서(`pub_order_v41.derive_order`)로 제출된다. 결과는 메타데이터 ID로 등록 순서로 되돌려 내보낸다(고정 `operator_v41`). 공개: `shots_B.sha256`, `submission_B.json`.
- 2시간이 지나면 B를 내지 않는다(결론 없음).

### 7.2 분석 B

```bash
$PY -I $G/s4f_analyst.py --ws $WS prepare --job B && $PY -I $G/s4f_analyst.py --ws $WS run --job B
#   -> 공개: commitments_B.txt
```

### 7.3 최종 판정 (심판)

```bash
$PY -I $G/s4p_order.py --ws $WS verify
$PY -I $G/s4g_referee.py --ws $WS refetch --job B --public-file $WS/readback/shots_B.sha256   # F13; refetch_B.json 공개
$PY -I $G/s4g_referee.py --ws $WS final \
    --public-file $WS/readback/commitments_A.txt --public-file $WS/readback/shots_A.sha256 \
    --public-file $WS/readback/commitments_B.txt --public-file $WS/readback/shots_B.sha256
$PY -I $G/s4p_order.py --ws $WS open
```
- 순서: 내보내기 충실도(F13)와 C1(모든 job) → 공개 decode에서 중복 키 차단 계산·`dupblock_B.json` 기록 → **PSI 봉인만으로** 관문과 Job B 유효성을 정한다(Rep; `outcome.json`의 `psi_phase`) → **그 뒤에** SIGMA 봉인을 연다(약속값 확인) → 합친 대응표로 `referee_v41`(rev 1 판정, KF-G, PUB 순서 검증)을 다시 돌려 PSI 단계와 같은지 확인 → 감사의 라벨 불변 결합 = SIGMA 확인 → Job B가 유효하면 표적 상태·중복 키 차단·분류를 먼저 정하고 **마지막에** 무작위화 p-값을 계산한다(두 정확 계산이 다르면 p = "NOT COMPUTED", 분류는 그대로; F10).
- 출력: `referee_sealed/referee_final.json`(ID–키, 심판만), `referee_sealed/opened_map.json`(열린 사상, 심판만), `publish/outcome.json`(ID 없음: 키 순서로 정렬한 표적별 결과, 분류와 표지, 중복 정보, p-값, C1·F13 결과, PSI 단계, `sigma_seal`).
- **SIGMA는 표적 데이터가 있을 때만 열린다(S3).** Job B 데이터가 없으면(관문 STOP, 규칙 U2·H, Job B 창 지남, B 미제출·끊김) `final`은 PSI 봉인만으로 판정하고(고정 `referee_v42.unseal`에 빈 SIGMA를 준다: v4.1 판정 경로는 관문이나 "job B has no analysed data"에서 멈추고 표적 항목을 읽지 않는다) `opened_map.json`을 만들지 않는다. `outcome.json`의 `sigma_seal`이 `closed`다. SIGMA를 열면 인스턴스가 소각된다(§2).

### 7.4 보고하는 것

| 결과 | 조건 |
|:--|:--|
| 성공 | Job B 유효, 표적 10개 모두 정답 인증(중복 차단 뒤), 거짓 0 |
| 거짓 인증 = 실패 | Job B 유효, 거짓 인증 ≥ 1(중복 차단 뒤) |
| 부분 | Job B 유효, 정답 1–9개, 거짓 0, 차단 없음 |
| 부분(DUPLICATE_KEY) (`partial (DUPLICATE_KEY)`) | Job B 유효, 정답 1–9개, 거짓 0(중복 차단 뒤), 차단 ≥ 1. 남은 인증에는 조건부 키당 보장이 없다 |
| 결론 없음 | 프로브·사전 job DO_NOT_START, 감사 경보, 관문 STOP, Job B 무효(KF-G, PUB 순서, 내보내기 충실도 포함), cap으로 끊김, 내보내기 거부, C1 실패, 감사 결합 ≠ SIGMA, 유효하지만 인증 없음 |

- 중복 키 표지(DUPLICATE_KEY), 차단 수, 봉인을 연 뒤 센 지운 거짓·정답 인증 수는 모든 보고에 싣는다. 무작위화 p-값(10개 모두 정답이면 1/10! ≈ 2.76 × 10⁻⁷)은 설계 기반 결합 진술이고, 키별 보장이 아니다. p ≤ 10⁻⁶(미리 정한 읽기 J)이면 중복 차단 **뒤** 인증에는 거짓이 없다. J와 DUPLICATE_KEY가 함께 나오면 규칙 (a)가 지운 거짓 인증 1개와 정답 인증 1개가 있다(정리 문서 따름정리 B2.2). 이 경우 J, 표지, 지운 거짓 인증 1개를 함께 보고한다(`../../rule/RULE_V42_NOTE.md` §3.3, 정리 문서 §B3 보고 틀). p가 "NOT COMPUTED"이면 p에 대해서는 아무것도 주장하지 않는다.
- 한 사람이 모든 역할을 했으면 (FIX)와 내보내기 충실도가 절차로만 지켜졌다고 적는다(정리 문서 §B3).
- 하지 않는 것: 등록 밖 재분석, 샷 추가, 다른 α·N으로 다시 계산.

---

## 8. 예산 (초안 값; 스크립트는 등록에서 읽음)

| job | PUB | shots | cap (s) | 예약 (s) | 비관 PUB별 R5 비용 (s) | 손익분기 (ms/샷) |
|:--|--:|--:|--:|--:|--:|--:|
| P1 | 3 | 3,584 | 21 | 21 | 16.90 | 1.674 |
| P1b (선택) | 1 | 2,048 | 10 | 10 | 6.09 | 2.441 |
| P2 (선택) | 1 | 16,384 | 3 | 14 | 13.68 | cap 준수 시험 |
| PRE | 4 | 8,192 | 35 | 35 | 24.45 | 1.831 |
| A | 7 | 45,056 | 111 | 111 | 60.24 | 1.687 |
| B | 17 | 114,688 | 278 (최소 274) | 278 | 151.76 | 1.683 |

- 하드 예산 480 s 안에 프로브·사전 job·A·B가 모두 들어간다(최악 cap 합 458 s, 예약 합 469 s). 600 s 허용량에서 최악 시도는 480 s다.
- 규칙 H(창 회계): 앞선 시도와 중복 job까지 센 S_L로 판단한다. **같은 28일 창에서 실패한 사전 job 뒤의 재시도는 불가능하다**(약 85 s가 남아 B 최소 cap을 지킬 수 없음) [스텁 확인]. 창에서 그 사용량이 빠질 때까지 기다린다.
- `max_execution_time`은 정확한 상한이 아니다(문서: 정확히 그 시각에 취소하지 못할 수 있음) [API 사실 M04]. 그래서 +5 s 허용 오차와 U2 규칙을 둔다. P2가 이것을 잰다.

---

## 9. 실패와 재시도 (모든 분기는 예행연습에서 시험함)

| 상황 | 스크립트 동작 | 같은 날 재시도 | 공개할 것 |
|:--|:--|:--|:--|
| 사전 점검 거부 | 아무것도 쓰지 않음 | 원인 고친 뒤 **새 `$WS`** | 없음 |
| 백엔드 점검 실패, 배치가 필터·영역 밖 | exit 1 | 다른 백엔드(U-1)·다른 날. 새 `$WS` 권장 | 없음 |
| ISA 준비 구조 실패 | exit 1 | `s4b_prepare.py --force --level 0` → 감사 다시 | 없음 |
| 감사 경보 | 시도 정지 | 아니오(고친 뒤 재등록) | 종료 기록(아래) |
| 스모크 시험 FAIL | 제출 거부 | 설치 고친 뒤 **새 `$WS`**(파일이 바뀌면 RUN_FILES도 바뀜) | 없음 |
| 제출 오류(애매) | 의도 기록 | `reconcile`(§5.3) | 기록 |
| P1 실패, P1 사용량 미보고, P2 cap 미준수 | 시도 정지 | 규칙 H·W가 허락할 때만, 새 `$WS` + `--prior-attempt-ws` | 프로브 보고 + 종료 기록 |
| 선택 프로브가 cap 때문에 거부 | 0 s | `reconcile` → `skip` → 계속 | 기록 |
| PRE DO_NOT_START, PRE 사용량 미보고, START 만료 | 시도 정지 | 같은 창에서는 불가(§8). 다음 창에 새 `$WS` | `calib_report.json` + 종료 기록 |
| 남은 허용량 부족, 규칙 H 거부 | 제출 거부, 시도 정지 | 창이 지난 뒤 | 종료 기록 |
| A·B 대기 중 | exit 3 | 기다렸다 fetch | – |
| A·B가 cap에 끊김, 오류, 취소, 내보내기 거부 | 시도 정지 | 아니오 | 종료 기록 |
| U_A > cap + 5 s | 관문이 B를 막음 | 아니오 | `gate_A.json`, 결과 |
| B 2시간 창 지남 | B 거부 | 아니오 | 결과 |
| C1 실패(decode가 공개 뒤 바뀜 등) | 판정 없음 → 결론 없음 | 아니오 | 결과 |
| 내보내기 충실도 불일치·기록 없음(F13) | A: 관문 STOP; B: 무효 → 결론 없음 | 아니오 | `refetch_<job>.json`, 결과 |
| SIGMA를 최종 판정 전에 열려 함 | 스크립트 거부 | – | – |
| 감사 결합 ≠ SIGMA(인스턴스 회로가 봉인 키와 다름) | 결론 없음, p 계산 안 함 | 아니오(새 인스턴스) | 결과 |
| PUB 순서를 잘못 냄 | Job B 무효 | 아니오 | 결과 |

**종료 기록 (데이터가 없거나 시도가 멈췄을 때):**
```bash
$PY -I $G/s4g_referee.py --ws $WS final       # 약속값 없이: outcome.json "no-conclusion" + 기록된 정지 사유
$PY -I $G/s6_package.py --ws $WS              # 반환 묶음
```
- 모든 시도를 공개한다(등록: 사전 job의 모든 시도 공개). 공개하는 것은 반환 묶음의 공개 부분뿐이다(§10.1).
- **종료 기록과 반환 묶음은 SIGMA를 열지 않는다**(S3; Job B 데이터가 없을 때). `s6_package.py`가 `instance: not burned`를 출력하면 같은 인스턴스로 새 시도를 할 수 있다(새 `$WS` + `--prior-attempt-ws`, 예산 규칙이 허락할 때). `BURNED`면 새 재블라인드가 필요하다(§2).

---

## 10. 끝내기

### 10.1 반환 묶음

```bash
$PY -I $G/s6_package.py --ws $WS      # $WS/return/{public, operator_side, referee_sealed}, SHA256SUMS, 누설 검사
```
- **공개 부분**: `return/public/`, `return/SHA256SUMS`(공개 파일만 나열), `return/leakscan_public.json`, `return/sigma_hygiene.json`. **비공개 부분**: `return/operator_side/`, `return/referee_sealed/`(각자 안에 자기 `SHA256SUMS`). v4.2의 단일 `SHA256SUMS`는 비공개 파일(ID별 ISA, 열린 사상 등)의 sha256까지 나열했으므로 나누었다(S5).
- `s6_package.py`는 SIGMA 봉인을 열지 않는다(S3). 누설 검사(`w10_tools/leakscan.py`)는 최종 판정이 쓴 `opened_map.json`이 있으면 그것을, 없으면 PSI 봉인 + 감사의 라벨 불변 표적 결합으로 만든 임시 사상(`referee_sealed/` 안 0700 디렉터리, 검사 뒤 바로 지움)을 쓴다.
- **σ 위생 검사(S5):** 운영자·심판 쪽이 가진 솔트 없는 σ 의존 값 전부(운영자 매니페스트·ISA 매니페스트의 sha256(파일과 정규형), ID별 회로·ISA·QPY 해시, v4.2 형식 실행 파일 다이제스트, `referee_sealed/` 파일의 sha256)를 공개 부분의 모든 파일에서 찾는다(전체 값과 12자 이상 접두). 하나라도 있으면 exit 1이다: 공개하지 말고 보고한다. 결과는 `sigma_hygiene.json`(개수와 종류만, 값·ID 없음).
- public에는 decode·KF-G 파일이 들어간다(인증 키와 ID를 짝짓는 파일; 최종 판정 뒤라 공개, 누설 검사 대상에서 제외). 표적 데이터가 없는 시도에는 decode B가 없다.
- 회로와 ISA는 operator_side에 둔다(KAT = 키 2·3 표적과 같은 회로). 공개 여부는 판정 뒤 사용자가 정한다.
- 자격 증명처럼 보이는 파일이 있으면 거부한다: 그 파일을 `$WS`에서 지우고 다시 실행한다. API 키가 한 번이라도 파일에 쓰였다면 키를 바꾼다(§10.2).

### 10.2 계정 정리

```bash
$PY -I -c "from qiskit_ibm_runtime import QiskitRuntimeService as S; S.delete_account(name='r6-open')"   # [미확인-IBM: 0.51.0의 이름]
ls -l ~/.qiskit/qiskit-ibm.json        # 남은 계정 항목 확인 (내용을 화면에 출력하지 않는다)
```
- `delete_account`가 없으면 `~/.qiskit/qiskit-ibm.json`에서 `r6-open` 항목을 편집기로 지운다.
- 이 실행 전용 API 키를 만들었다면 IBM Cloud 콘솔에서 삭제하거나 교체한다.

### 10.3 임시 디렉터리 정리

- 예행연습 `$RH`는 지운다(봉인 대응표 사본이 있다): `rm -rf $RH` — 지우기 전에 `$RH`가 예행연습 디렉터리인지 확인한다.
- `$WS`와 `$INST`는 반환 묶음과 공개가 끝난 뒤에도 오프라인 장소에 보관한다(감사 가능성). 저장소에 넣지 않는다.

### 10.4 절대 커밋하지 않을 것

API 키, `~/.qiskit/`, `$WS`(공개 표의 사본 제외), `$INST/operator`, `$INST/referee_psi`, `$INST/referee_sigma`, 반환 묶음의 `operator_side/`·`referee_sealed/`(공개하면 인스턴스 소각: `--record-burn`), 예행연습 디렉터리.

---

## 부록 A. 명령 모음 (순서대로)

```bash
# 전날까지: §1.1 설치 -> §1.2 (a) 예행연습 -> §0.3 결정
$PY -I $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 <hex> --out $INST
$PY -I $PKG/secrets/derive_check.py --instance $INST --mode public && $PY -I $PKG/secrets/derive_check.py --instance $INST --mode psi --mode operator
#   공개 + 다시 읽기: $INST/public/*
$PY -I $G/s0_preflight.py --ws $WS --instance $INST --campaign-sha256 <hex> --account-name r6-open
#   공개 + 다시 읽기: RUN_FILES.sha256 -> <rf>
$PY -I $G/api_smoke.py --ws $WS offline
#   §1.3 계정 저장
$PY -I $G/api_smoke.py --ws $WS account --backend $BK
# 당일
$PY -I $G/s2_backend.py --ws $WS --backend $BK
$PY -I $G/s4a_layout.py --ws $WS --snapshot $WS/operator/calib_${BK}_<UTC>.json
$PY -I $G/s4b_prepare.py --ws $WS --backend $BK
$PY -I $G/s4c_audit.py --ws $WS --job A && $PY -I $G/s4c_audit.py --ws $WS --job B
$PY -I $G/s4p_order.py --ws $WS check
$PY -I $G/s3_probe.py --ws $WS declare --set P1,P1b,P2          # 공개
for J in P1 P1b P2; do
  $PY -I $G/s3_probe.py --ws $WS build --job $J --backend $BK
  $PY -I $G/s3_probe.py --ws $WS submit --job $J --backend $BK --confirm $J --public-run-files <rf>
  $PY -I $G/s3_probe.py --ws $WS fetch --job $J                  # exit 3/4면 기다렸다 fetch/usage 반복
done                                                              # probe_*.json 공개
$PY -I $G/s3c_calib.py --ws $WS build --backend $BK
$PY -I $G/s4c_audit.py --ws $WS --job PRE
$PY -I $G/s3c_calib.py --ws $WS submit --backend $BK --confirm PRE --public-run-files <rf>
$PY -I $G/s3c_calib.py --ws $WS fetch ; $PY -I $G/s3c_calib.py --ws $WS usage ; $PY -I $G/s3c_calib.py --ws $WS evaluate
#   공개: calib_report.json, shots_PRE.sha256  (START부터 2시간 안에 A)
$PY -I $G/s4d_submit.py --ws $WS submit --job A --confirm A --public-run-files <rf>
$PY -I $G/s4e_fetch.py --ws $WS fetch --job A ; $PY -I $G/s4e_fetch.py --ws $WS usage --job A
$PY -I $G/s4f_analyst.py --ws $WS prepare --job A && $PY -I $G/s4f_analyst.py --ws $WS run --job A
#   공개 + 다시 읽기: shots_A.sha256, commitments_A.txt
$PY -I $G/s4g_referee.py --ws $WS refetch --job A --public-file $WS/readback/shots_A.sha256      # refetch_A.json 공개
$PY -I $G/s4g_referee.py --ws $WS gate --public-file $WS/readback/commitments_A.txt --public-file $WS/readback/shots_A.sha256
$PY -I $G/s4p_order.py --ws $WS release                          # gate_A.json 공개
$PY -I $G/s4d_submit.py --ws $WS submit --job B --confirm B --public-run-files <rf>     # A 결과 후 2시간 안
$PY -I $G/s4e_fetch.py --ws $WS fetch --job B ; $PY -I $G/s4e_fetch.py --ws $WS usage --job B
$PY -I $G/s4f_analyst.py --ws $WS prepare --job B && $PY -I $G/s4f_analyst.py --ws $WS run --job B
#   공개 + 다시 읽기: shots_B.sha256, submission_B.json, commitments_B.txt
$PY -I $G/s4p_order.py --ws $WS verify
$PY -I $G/s4g_referee.py --ws $WS refetch --job B --public-file $WS/readback/shots_B.sha256      # refetch_B.json 공개
$PY -I $G/s4g_referee.py --ws $WS final --public-file ... (A, B 네 파일)   # SIGMA는 여기서만 열린다
$PY -I $G/s4p_order.py --ws $WS open
$PY -I $G/s6_package.py --ws $WS                                  # 공개: outcome.json 등; §10.2 계정 정리
```

## 부록 B. 파일 지도

| 경로 (`$PKG` = `w14_campaign_v4_2/integrate/chain` 기준) | 무엇 |
|:--|:--|
| `guide/ref/hwlib.py` | 공통 함수(설정, 사용량, 제출 멱등성, 원장, 감사 로더) |
| `guide/ref/s0_…s6_*.py`, `api_smoke.py`, `s5_publish.py` | 단계별 명령 |
| `guide/ref/rehearsal_v42.py`, `stub_runtime_src.py` | 예행연습과 가짜 런타임 소스 |
| `guide/probe_circuits/` | 프로브 회로 4개 + 매니페스트(등록 고정) |
| `protocol42/budget_v42.py`, `protocol42/referee_v42.py` | 판정 경로 모듈(등록 고정 예정) |
| `secrets/reblind_v4x.py`, `derive_check.py`, `REBLIND_V4X_RULE.json` | 재블라인드 v2(누설 검사, 봉인 둘)와 검사(모드 public / psi / operator / sigma), 파생 규칙 v2 |
| `draft/campaign_v4_2_chain_fragment.json` | PART chain의 등록 조각(참고용 사본; 초안은 `../campaign_v4_2_DRAFT.json`) |
| `draft/make_rehearsal_registration.py` | PART chain의 예행연습 등록 조합(참고용; 초안이 있으므로 쓰지 않음) |
| (w13) `w13_campaign_v4_1/package/audit_tests/` | 강화 ISA 감사(등록이 w13 경로를 고정) |

## 부록 C. 시뮬레이션·스텁으로 확인하지 못한 것 [미확인-IBM]

- 2026-12 서버가 0.51.0 클라이언트의 PUB별 다른 shots를 받는가(P1이 확인).
- 실제 job의 `metrics()['usage']` 키, `status`가 complete가 되는 시간(P1이 기록).
- Open Plan 인스턴스의 `service.usage()` 실제 키(api_smoke account가 기록).
- `max_execution_time`의 서버 최솟값, 초과량, 동적 회로와의 관계(P1·P2가 일부 확인).
- BitArray 행이 획득 순서인가(P1b), 회로 메타데이터가 결과로 돌아오는가(P1 F3).
- `service.jobs(job_tags=…)`가 막 제출한 job을 바로 보여 주는가(reconcile의 전제; 대시보드 확인을 함께 요구하는 이유).
- `delete_account`의 0.51.0 이름.
- 실제 잡음, 크로스토크, 누설, 드리프트(모형 밖). 표적에만 걸리는 키 무관 잡음은 v4.x 관문이 막지 못한다(무작위화 p-값은 결합 진술만 준다).

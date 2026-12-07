# 운영자 안내서 — 캠페인 v4.1 하드웨어 실행 (IBM Open Plan, 사용자 본인 계정)

- 작성일: 2026-12-07 · 위치: `research/r6_m4_redesign/w13_campaign_v4_1/package/guide/` · 작성: w13 PART fixes(Claude 에이전트, 같은 모델, 사람 검토 없음)
- 출처: `w12_hw_package/guide/`의 안내서를 복사해 고쳤다(출처와 sha256은 패키지 `PROVENANCE.json`). 바뀐 점은 §0.0에 모았다.
- 대상 독자: 자기 IBM Open Plan 계정으로 직접 제출할 사용자(운영자). 분석자·심판 역할도 함께 적었다.
- 범위: IBM 제출 **직전까지**의 준비와, 제출 뒤 결과 처리 절차. 이 문서와 참조 스크립트는 IBM에 아무것도 제출하지 않았고, 자격 증명을 쓰지 않았고, IBM 서비스에 접속하지 않았다. 실제 제출은 사용자가 한다.
- 등록: **캠페인 v4.1**(결정 H-D6, `MILESTONE_H.md`). v4.1은 v4 rev 1(`w11_campaign_v4/campaign_v4.json`, sha256 `6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a`)에 다음을 더한다: (1) KF-G, (2) Job B PUB 순서 무작위화, (3) 캠페인 밖 보정 사전 job(PRE), (4) 하드웨어 패키지 수정 5건과 강화 ISA 감사 의무화, (5) THEOREM_v4 명제 2 정정. 프레임 일치 검사(F-C)는 **채택하지 않았다**(개정 훅은 꺼 둔다).
- **이 안내서를 쓸 때 v4.1 등록 파일은 아직 동결되지 않았다.** 등록 블록 초안은 같은 회차의 protocol 파트(`w13_campaign_v4_1/protocol/campaign_v4_1_protocol_fragment.json`, DRAFT)에 있다. 하드웨어 실행에는 **동결된 v4.1 등록 파일과 그 sha256**을 `guide/v41_config_template.json`에 넣어 쓴다(§0.4). 그 전까지는 이 안내서의 상수(cap, 문턱 등) 중 v4.1 블록에서 오는 값은 초안 값이다.
- 판정 근거: M4H 도달(v4 rev 1, `MILESTONE_H.md` 판정 기록). 이 판정은 **가정 잡음 모형 안의 결론**이고 하드웨어 성공을 보장하지 않는다. v4.1은 동결 뒤 바뀐 기준(H1–H6, H8)을 다시 검증받아야 한다(H-D6).
- 한 장 요약: `CHECKLIST_KO.md`. 이 패키지의 작업 기록: `../RESULTS.md`, `../results.json`, `../COMMANDS.md`.

## 표기

| 표시 | 뜻 |
|:--|:--|
| **[미확인-IBM]** | 시뮬레이션·오프라인 시험으로 확인할 수 **없었던** 단계나 사실. 당일 관측이나 프로브로 확인해야 한다. |
| **[오프라인 확인]** | 이 패키지의 오프라인 리허설(가짜 heavy-hex 백엔드 + qiskit-aer, 무잡음)과 Aer 건식 실행에서 명령이 끝까지 돌았고 음성 대조가 기대대로 거부됨. IBM에서의 동작은 보장하지 않는다. |
| **[스텁 확인]** | IBM 쪽 코드 경로를 **가짜** `qiskit_ibm_runtime`(흉내 모듈)로 돌려 흐름만 확인함. 실제 API 이름·동작은 [미확인-IBM]이다. |
| **[등록 규칙]** | 등록 파일(v4 rev 1, 또는 동결될 v4.1)에 고정된 규칙. 데이터를 본 뒤에는 바꿀 수 없다. |
| **[v4.1 초안]** | 동결 전 v4.1 블록 초안(protocol 파트)의 값. 동결 등록의 값으로 바꿔 읽는다. |
| **[운영자 판단]** | 등록되지 않은 운영 기준(예: 배치 필터). 데이터 전에만 쓰고, 기록한다. |
| **[사용자 결정]** | 사용자가 정해야 하는 항목(§0.2 표). |

## 바뀌지 않는 원칙 (먼저 읽기)

1. **토큰·API 키를 저장소 안의 어떤 파일에도 쓰지 않는다.** 계정은 `QiskitRuntimeService.save_account`로 홈 디렉터리(`~/.qiskit/`)에만 저장한다(§1.3).
2. **실행 작업 공간(`$WS`)은 저장소 밖에 둔다.** `tools/autosync.sh`가 저장소의 모든 변경을 GitHub에 즉시 푸시한다. ISA 회로, 심판 출력, 원시 결과가 캠페인 도중 공개되면 블라인드가 깨진다. 참조 스크립트는 저장소 안의 작업 공간을 거부한다 [오프라인 확인].
3. **등록된 job 하나 = IBM job 하나.** 다시 돌리기, 샷 추가, 등록 밖 재분석은 하지 않는다. 표적 데이터를 본 뒤에는 N, 분할, α, 통계량, 관문 규칙, cap을 바꾸지 않는다 [등록 규칙].
4. **데이터 전에 공개한다:** 등록 sha256, 실행 파일 목록 `RUN_FILES.sha256`(§0.1), PUB 순서 약속값(§4.2b). 첫 QPU job(보정 사전 job)과 모든 캠페인 제출은 이 값들을 **공개 기록에서 다시 읽어** 인자로 넘겨야 진행된다.
5. **분석자의 약속값(commitment)을 공개한 뒤에만** 심판이 봉인 대응표를 연다. 심판은 약속값을 **공개 기록에서 읽어** `--public-commitment JOB=HEX`로 넘긴다. 작업 공간의 사본만으로는 판정하지 않는다 [등록 규칙 + w13 수정].
6. 파일 ID와 키를 잇는 정보는 `referee_sealed/`라는 이름의 디렉터리에만 둔다.
7. **제출 전 감사 두 가지(등록 감사 + 강화 ISA 감사)가 모두 깨끗해야 제출한다**(§4.3). 하나라도 경보면 제출하지 않는다(결론 없음).
8. 결과는 등록된 네 가지(성공 / 거짓 인증 = 실패 / 부분 / 결론 없음) 중 하나로만 보고한다(§4.10).

## 공통 환경 변수 (모든 명령 앞에 한 번)

```bash
export R6=/Users/topamini/code/양자연구/research/r6_m4_redesign
export G=$R6/w13_campaign_v4_1/package/guide/ref   # 이 안내서의 참조 스크립트
export PY=$HOME/r6_hw_venv/bin/python              # 운영 venv (§1.1; qiskit-ibm-runtime은 사용자가 설치)
export WS=$HOME/r6_hw_run_YYYYMMDD                 # 실행 작업 공간: 반드시 저장소 밖
export BK=ibm_kingston                             # 당일 백엔드 (사용자 결정 U-1)
export CFG=$R6/w13_campaign_v4_1/package/guide/v41_config_template.json   # 동결 v4.1 값으로 채운 사본 (§0.4)
```

참조 스크립트는 모두 `$PY -I $G/<스크립트> --ws $WS ...`로 부른다. 모든 경로·상수는 `$WS/run_config.json` 하나에서 읽는다.

---

## 0. 전제 조건

### 0.0 w12 안내서에서 바뀐 것 (이 패키지)

| # | 바뀐 것 | 이유 | 어디 |
|--:|:--|:--|:--|
| 1 | 사전 점검이 참조 스크립트·강화 감사·KF-G·보정 회로 파일의 sha256을 기록하고 `publish/RUN_FILES.sha256`을 만든다. 이후 모든 단계가 다시 해시하고 다르면 거부한다. 첫 QPU job부터 공개 기록의 sha256을 `--public-run-files`로 요구한다 | w12 점검 §3-5 (수정 5) | §0.1, §1.4 |
| 2 | 강화 ISA 감사(KF 고정 법칙, CAL 패턴, 배치 E1–E3, CZ 골격, 계기 동일성)를 `s4c_audit.py` 안에서 **필수로** 돌린다. 제출 스크립트는 두 감사가 모두 깨끗한 영수증만 받는다 | H-D6 (4), w12 audit_tests 권고 | §4.3 |
| 3 | 심판은 분석자 약속값을 공개 기록에서 읽어 `--public-commitment`로 넘긴다 | w12 점검 §2.1 주의 1 | §4.6, §4.10 |
| 4 | 보정 사전 job PRE(KF0, CALZ, CALT, CALZXT) 추가. 결과는 START 또는 DO_NOT_START뿐 | H-D6 (3) | §3A |
| 5 | KF-G 관문(α_KF = 1e-3, 막기만 함): Job A KF 경보 → STOP, Job B KF 복제 경보 → Job B 무효 | H-D6 (1) | §4.6, §4.10 |
| 6 | Job B PUB 순서 무작위화: 약속값은 데이터 전 공개, 순서는 관문 RUN_B 뒤에만 운영자에게, 내보내기는 등록 순서로 되돌림, 심판이 검증(불일치 → Job B 무효) | H-D6 (2) | §4.2b, §4.7, §4.10 |
| 7 | 체인 T 도구의 수정 4건(예산 cap 거부, 재블라인드 `.gitignore`·공개 디렉터리, 강화 감사 CLI, 공개 약속값 문장) | w12 점검 §3-1–§3-4 | 부록 B |

### 0.1 등록 확인과 데이터 전 공개 (QPU 없음)

```bash
shasum -a 256 <동결 v4.1 등록 파일>          # 기대값: v4.1 동결 문서가 공개한 sha256
$PY -I $G/s0_preflight.py --ws $WS --config-template $CFG
#   -> PREFLIGHT OK, pins n/n, delivered circuits 13/13, CAL circuits 4/4, run files N hashed
#   -> "PUBLISH NOW: publish/RUN_FILES.sha256 (sha256 <hex>) ..."
```

- `RUN_FILES.sha256`(shasum 형식)에는 등록 파일 sha256과, 체인 R이 실행하거나 읽는 패키지 파일 전부(참조 스크립트, 강화 감사 코드·설정·벤더 사본, KF-G 모듈, 보정 사전 job 블록과 회로)의 sha256이 들어 있다. **등록 sha256과 함께 이 파일을 데이터 전에 공개한다**(공개 장소: U-3).
- 공개한 뒤 그 파일의 sha256을 **공개 기록에서 다시 읽어** 적어 둔다. 보정 사전 job 제출(§3A)과 Job A·B 제출(§4.4, §4.7)이 `--public-run-files <hex>`로 이 값을 요구한다. 작업 공간의 파일과 다르면 거부한다 [오프라인 확인: 인자 없음 → 거부, 틀린 값 → 거부].
- 사전 점검 뒤 패키지 파일이 한 바이트라도 바뀌면 다음 단계가 거부한다("package file(s) differ from the preflight / published list") [오프라인 확인]. 감싸개 코드의 지위(등록 개정이 필요한지)는 이 공개 목록으로 덮는다. 등록 안에 고정할지는 동결 단계가 정한다(U-5).
- 등록을 다시 바꾸면 H2, H3, H4, H5(정적 사실), H6, H8을 다시 확인해야 한다.

### 0.2 아직 남은 사용자 결정

자동승인으로 내려진 결정을 사용자가 확인하거나 고친다. 하나라도 고치면 등록 개정과 재검증이 필요할 수 있다.

**M4R 해석 결정 7개** (`MILESTONE.md` "결정 보완" 표가 규범):

| # | 내용(요약) | 확인 |
|--:|:--|:--|
| 1 | 1차 미도달 뒤 판정 대상을 L-direct / T5 / (4,4)로 바꿈 | ☐ |
| 2 | 기준 A "Q 비교 없음"을 "G–Q 비교와 G·Q 혼합 연산 없음"으로 좁혀 읽음(라벨 조회는 허용) | ☐ |
| 3 | 기준 D·F의 인증 판정에 규칙 S를 씀(W2 디코더 대신) | ☐ |
| 4 | 기준 E에 보정 샷을 예산에 명시적으로 넣음 | ☐ |
| 5 | 기준 G의 P(인증) 기준값을 같은 법칙에 규칙 S를 적용한 값으로 둠 | ☐ |
| 6 | 머리말 "A–F"를 표의 G까지 일곱 기준으로 읽음 | ☐ |
| 7 | 기준 G의 "추천 설계"를 L-direct로 읽음(H-direct는 M4H H7에서 Aer 재시뮬레이션) | ☐ |

**M4H 자동승인 결정 6개** (`MILESTONE_H.md`):

| # | 내용 | 확인 |
|:--|:--|:--|
| H-D1 | 주 설계 H-direct / T5 / (4,4), 고정 N_T = 8,192 | ☐ |
| H-D2 | a-단계 R-변형 블록 허용(도달 가능 입력에서만 정확; 새는 효과는 32×32 블록으로 시뮬레이션) | ☐ |
| H-D3 | 예비 설계 L-direct 고정 N은 선택(등록 안 됨) | ☐ |
| H-D4 | prereg v3(D0 동률이면 작은 키) | ☐ |
| H-D5 | 보고서 §7.3 1·2단계의 사용자 결정을 위 결정들로 잠정 대신함 | ☐ |
| H-D6 | v4.1 개정: KF-G, Job B PUB 순서 무작위화, 보정 사전 job, 패키지 수정 5건 + 강화 감사 의무화, 명제 2 정정. F-C 채택 안 함 | ☐ |

**별도 분석자**: 둘지 정한다. 두지 않으면 캠페인 이름은 "사전 등록, **비블라인드**"이고 목표 문구의 "블라인드로"와 다르다. 두면 그 사람은 허용 목록 파일과 샷 파일만 받는다(§4.6).

**이 안내서가 요구하는 결정**:

| 번호 | 결정 | 권고 |
|:--|:--|:--|
| U-1 | 백엔드: ibm_kingston / ibm_fez / ibm_torino | kingston(가정 모형의 근거). fez는 같은 Heron r2 대안. torino(Heron r1)는 모형 밖이라 비권장. **Job A 전에 기록·공개** |
| U-2 | 프로브: P1(필수로 권함), P1b·P2(선택) | P1은 실행. 남은 사용량이 553 s 이상이면 P1b·P2도(§5.5) |
| U-3 | 공개 장소(등록 sha, RUN_FILES, PUB 순서 약속값, 샷 파일 sha, 분석자 약속값, 사전 job 보고): 시각이 남는 공개 기록 | 예: 공개 저장소 커밋, OSF 사전 등록. 저장소가 비공개이면 공개가 아니다 |
| U-4 | 역할: 운영자, 분석자, 심판 | 1인 겸임 가능(비블라인드 표기). 심판은 봉인 대응표와 PUB 순서 봉인을 연다 |
| U-5 | 도구 체인: R(이 안내서 참조 스크립트) 또는 T(패키지 tools, 부록 B). 그리고 감싸개 코드(체인 R 스크립트, 강화 감사, 사전 job 평가)를 동결 등록에 고정할지 | 한 캠페인 안에서 섞지 않는다. 체인 R의 감싸개 파일은 `RUN_FILES.sha256`으로 데이터 전에 공개·고정된다(§0.1). v4.1 동결 단계에서 같은 목록을 등록 안에 넣는 것을 권한다 |
| U-6 | 저장소 공개 여부와 봉인 파일 노출, secrets 파트의 재블라인드 채택 | 기존 ID는 노출된 것으로 본다. 별도 분석자의 블라인드를 주장하려면 재블라인드(`secrets/reblind.py prepare`)가 필요하다. 재블라인드는 등록 sha256이 바뀌는 파생 등록을 만든다 → 등록 개정으로 볼지 "등록의 인스턴스"로 볼지 결정. 설정은 `v41_config_template.json`의 `_reblinded` 설명 |
| U-7 | Job B cap: 등록 순차 cap 규칙만 쓸지, budget_hw.py의 예측 기반 추가 하향을 쓸지 | 등록 규칙만이 기본. 추가 하향은 등록 밖(막기만 함)이므로 쓰면 편차로 기록 |
| U-8 | 당일 보정값이 시뮬레이션 영역 밖이면(§4.1) 실행하지 않고 보고서 §7.3 4단계 재계산을 먼저 할지 | 권장: 영역 밖이면 실행하지 않는다 |
| U-9 | (해결됨) kf_gap 결론과 v4.1 | H-D6으로 v4.1 채택. 동결·재검증 뒤 실행 |
| U-10 | 논문에 IBM job ID를 공개할지 | 공개해도 비밀은 아니다. 계정 식별자(인스턴스 CRN)는 공개하지 않는다 |
| U-11 | 대기열에서 실행 전에 취소한 job의 재제출을 허용할지 | 데이터가 없으면 타당성에는 영향 없음. 등록 문구와 달라 편차로 기록 |
| U-12 | 보정 사전 job이 DO_NOT_START일 때 다른 날·다른 배치에서 다시 할지 | v4.1 초안은 허용(표적 데이터가 없으므로 표적에 대한 선택적 중단이 아님; 모든 시도를 공개). 동결 등록의 규칙을 따른다 |

### 0.3 검증의 열린 문제와 이 안내서의 처리

| 열린 문제 | 처리 |
|:--|:--|
| 등록이 검증 도중 바뀜 | 동결 v4.1 sha256과 `RUN_FILES.sha256`을 데이터 전에 공개(§0.1). 바꾸면 재검증 |
| ISA 감사는 합성 결합 지도에서만 시험 | job마다 그 job의 ISA 회로 그대로를 **등록 감사 + 강화 감사**로 감사(§4.3). 실제 kingston 타깃의 ISA 표현은 **[미확인-IBM]** |
| KF 감사의 약점(등록 감사는 KF의 CZ 삭제를 보지 못함) | 강화 감사가 KF 고정 법칙·곱 법칙·CZ 골격·계기 동일성을 본다. KF의 CZ 하나를 지운 ISA → 등록 감사 통과, 강화 감사 경보 → 제출 거부 [오프라인 확인] |
| 표적에만 생기는 기록 수준 a/b 교환 | 내보내기는 모든 PUB를 같은 코드로 처리. 프로브 F7이 비트 규약을 확인 |
| 등록 sha 검사 강제 | 분석자에 `--campaign-sha256`을 항상 넘기고, 심판이 봉인을 열기 전에 decode 입력 해시·샷 파일 해시·약속값 재계산과 **공개 약속값**을 대조 [오프라인 확인] |
| 봉인 파일의 GitHub 동기화 | `$WS`를 저장소 밖에 둠. 재블라인드 도구는 거부한 실행 뒤 `.gitignore`를 남기지 않고, 공개 디렉터리가 git에서 무시되면 거부한다(w13 수정) |
| 성능 절벽(×1.5 → ×1.75에서 0.28) | §4.1 필터와 "시뮬레이션 영역" 표시, U-8 |
| 키 무관 의존(kf_gap) | v4.1: KF-G(§4.6), PUB 순서 무작위화(§4.7), 보정 사전 job(§3A). 표적에만 걸리는 키 무관 잡음은 v4.1도 막지 못한다(F-C 채택 안 함; 논문 한계에 적는다) |
| IBM Runtime 동작 미확인 | §3 프로브 |
| 도구 기본값(require_metadata_id, B 미제출 분기, 무효 job 표기) | 내보내기 `require_metadata_id=True` 고정, "U_A > cap_A + 5 s면 B 미제출"을 `s4g_referee.py`가 적용, 무효 Job B의 표적은 공개 요약에서 NOT_ANALYZED [오프라인·스텁 확인] |

### 0.4 v4.1 설정 (등록 동결 뒤)

v4.1 등록이 동결되고 재검증(H1–H6, H8 + 개정 항목)이 끝나면 `guide/v41_config_template.json`을 복사해 `<...>` 자리를 동결 값으로 채운다.

| 키 | 넣을 값 |
|:--|:--|
| `campaign`, `campaign_sha256`, `revisions` | 동결 v4.1 등록 파일(r6 기준 상대 경로), 공개된 sha256, 개정 기록 |
| `allowlist`, `modules.referee` 등 | v4.1 등록이 고정한 허용 목록과 고정 모듈(바뀌지 않은 것은 rev 1 경로 그대로) |
| `v41.kfg.module` | 동결 등록이 고정한 KF-G 모듈(protocol 파트 초안: `w13_campaign_v4_1/protocol/kfg_v41.py`). 이 패키지의 `guide/ref/kfg_v41.py`와 식은 같다 |
| `v41.calib_prejob.block` | 동결 등록에 `calibration_prejob` 블록이 있으면 무시된다(스크립트가 등록 블록을 쓴다). 없을 때만 리허설 대역 `guide/calib/calib_prejob_block_rehearsal.json` |
| `v41.pub_order.jobs` | `["B"]` |

```bash
$PY -I $G/selftest_offline.py --ws /tmp/r6_rehearsal_v41 --config-template $CFG --out /tmp/r6_rehearsal_v41.json  # "ok": true
$PY -I $G/s0_preflight.py --ws $WS --config-template $CFG
```

- **동결 등록과 참조 스크립트의 관계.** protocol 파트 초안은 v4.1 판정 경로를 등록 모듈로 둔다: 분석자 감싸개(`analyst_v41.py`: rev 1 분석 + KF-G 파일과 그 약속값), 심판(`referee_v41.py`: 관문·Job B 유효성에 KF-G와 PUB 순서 검증을 더함), PUB 순서(`pub_order_v41.py`: 봉인 시드로 HMAC Fisher–Yates, 약속값은 등록 안), 운영자 순서 처리(`operator_v41.py`), 사전 job 판정(`prejob_v41.py`). 이 안내서의 참조 스크립트는 **같은 운영 단계**를 구현한 리허설 판이다: KF-G는 심판 단계가 샷 파일에서 다시 계산하고(초안의 "심판 재계산"과 같은 식), PUB 순서는 심판이 실행 때 뽑아 약속하고, 사전 job 판정은 블록의 규칙을 독립 구현한다(점검 c7이 초안 평가기와 같은 판정을 내는지 대조). **동결 뒤에는 설정의 `modules`가 동결 모듈을 가리키게 하고, 등록에 고정된 PUB 순서 시드·약속값을 쓰도록 스크립트를 맞춘 다음 리허설을 다시 통과시켜야 한다 [미확인: 동결 전]**. 분석자 쪽 KF-G 파일과 그 약속값 공개는 동결 분석자 감싸개가 만든다. 이 패키지의 `s4f_analyst.py`는 rev 1 분석자만 돌린다.
- 재블라인드(U-6)를 쓰면 설정의 `campaign`·`campaign_sha256`에 파생 등록, `manifest`·`manifest_base`에 `hw_sealed/<RUN>/operator/operator_manifest.json`과 그 디렉터리, `sealed`에 `hw_sealed/<RUN>/referee/sealed_map.json`, `allowlist`에 파생 허용 목록, `revisions`에 `null`을 넣는다. 이 조합은 체인 R 리허설(강화 감사 포함)을 통과했다 [오프라인 확인: 패키지 점검 c3 I1]. 저장소 루트 `.gitignore`에 `/research/r6_m4_redesign/hw_sealed/`를 더하는 일은 사용자가 한다.

---

## 1. 환경

### 1.1 운영 venv (연구 venv와 분리)

연구 venv(`/Users/topamini/code/양자연구/.venv`)는 바꾸지 않는다. qiskit-ibm-runtime을 시스템 전역에 설치하지 않는다.

```bash
uv venv --python 3.11 $HOME/r6_hw_venv
uv pip install --python $HOME/r6_hw_venv/bin/python \
    "qiskit==2.6.3" "qiskit-aer==0.18.4" "qiskit-qasm3-import==0.6.0" "numpy==2.4.6" qiskit-ibm-runtime
```

- 위 버전은 연구 venv와 같다(Python 3.11.16). 오프라인 리허설은 이 조합에서 통과했다.
- 최신 qiskit-ibm-runtime이 qiskit 2.6.3과 맞지 않으면 qiskit 고정을 풀고 설치기가 고른 버전을 기록한 뒤 §1.2 리허설을 다시 통과시킨다 **[미확인-IBM: 호환 버전 조합]**.
- **프로브(§3), 사전 job(§3A), 캠페인 사이에 qiskit-ibm-runtime 버전을 바꾸지 않는다.**

### 1.2 운영 venv에서 오프라인 리허설 (필수, QPU 없음)

```bash
$PY -I $G/selftest_offline.py --ws /tmp/r6_rehearsal --config-template $CFG --out /tmp/r6_rehearsal.json   # 5–20분
```

- 기대 결과: 마지막 출력의 `"ok": true`, `"outcome": "success"`(무잡음 가짜 장치이므로 성공이 정상), `calib_adversarial_ok`, `kfg_gate_test_ok`, `tamper_ok` 모두 참. 하나라도 실패하면 실행하지 않는다.
- 리허설은 음성 대조도 돈다: 공개 RUN_FILES 값 없음·틀림 → 제출 거부, KF ISA의 CZ 하나 삭제 → 강화 감사 경보(등록 감사는 통과) → 제출 거부, 배치 밖 큐비트 사용 → 강화 감사 E1 경보, 공개 약속값 없음·틀림 → 심판 거부, KF에 키 무관 기록 사상 의존(등록 KF 규칙은 통과) → KF-G 경보 → 관문 STOP, 사전 job의 끈적한 1·고립 오류·메타데이터 없음·사용량 초과 → DO_NOT_START, PUB 순서 공개 전 B 제출·관문 전 순서 공개 → 거부.

### 1.3 계정 설정 (사용자 본인이, 저장소 밖에서)

```bash
$PY -I -c "from getpass import getpass; from qiskit_ibm_runtime import QiskitRuntimeService as S; \
S.save_account(channel='ibm_quantum_platform', token=getpass('IBM Cloud API key: '), \
instance=input('instance (CRN or name): '), name='r6-open', set_as_default=True)"
chmod 600 ~/.qiskit/qiskit-ibm.json
```

- `getpass`라서 키가 화면과 셸 기록에 남지 않는다. 키를 명령줄 인자, 환경 변수 파일, 저장소 파일, 작업 공간에 쓰지 않는다.
- channel 이름과 인자 이름은 설치한 버전의 문서를 따른다 **[미확인-IBM]**.
- 참조 스크립트는 `QiskitRuntimeService()`(기본 계정) 또는 설정의 `account_name`으로만 계정을 쓰고, 토큰 인자를 절대 넘기지 않는다 [스텁 확인].

### 1.4 작업 공간과 사전 점검

```bash
$PY -I $G/s0_preflight.py --ws $WS --config-template $CFG
```

- 하는 일: `$WS`가 저장소와 git 작업 트리 밖인지 검사(안이면 거부, 디렉터리도 만들지 않음) → `$WS/run_config.json` 작성 → 버전 기록 → 등록 sha256, 개정 기록, 고정 파일, 납품 회로 13개, CAL 4개 해시 검사 → v4.1 블록 검사 → **실행 파일 목록 기록과 `publish/RUN_FILES.sha256` 작성**. 출력은 개수만.
- 기대: `PREFLIGHT OK`, `delivered circuits 13/13`, `CAL circuits 4/4`, `run files N hashed`, `PUBLISH NOW ...` [오프라인 확인].

---

## 2. 백엔드 점검 (QPU 없음)

### 2.1 쓸 수 있는 백엔드

```bash
$PY -I $G/s2_backend.py --ws $WS --list
```

- 계정이 쓸 수 있는 백엔드, 운영 상태, 대기 job 수, 남은 사용량을 기록한다. 숫자만 남기고 인스턴스 식별자는 버린다 [스텁 확인].
- Open Plan에서 ibm_kingston은 2026-03-16부터 열렸다(R5, 2026-12-06 조회). fez, torino의 Open Plan 제공 여부는 확인하지 못했다 **[미확인-IBM]**.
- 남은 사용량 필드 이름은 버전마다 다를 수 있다. 값이 없으면 IBM 대시보드에서 읽어 이후 명령에 `--remaining-s`로 넘긴다 **[미확인-IBM]**.

### 2.2 선택한 백엔드 점검과 보정값 스냅샷

```bash
$PY -I $G/s2_backend.py --ws $WS --backend $BK
```

| 점검 | 기준 | 실패하면 |
|:--|:--|:--|
| operational | 참 | 그날은 실행하지 않음 |
| `if_else` ∈ target.operation_names | 참(동적 회로 필수) | 그 백엔드를 쓰지 않음 |
| 2큐비트 게이트 | cz | 그 백엔드를 쓰지 않음 |
| T5 배치 수 | ≥ 1 | 그 백엔드를 쓰지 않음 |
| measure_2 존재 | 기록만. **measure_2로 바꾸지 않는다** [등록 규칙] | — |
| 기본 rep_delay | 기록. 500 µs 이하이면 비관 모형 안 | 500 µs 초과면 §5 손익분기로 다시 계산 |
| max_execution_time 133 / 336 / 30 s를 옵션에 넣을 수 있는가(클라이언트 쪽) | 모두 가능 | 등록 cap을 설정할 수 없으면 실행 불가 → 등록 개정 |

- max_execution_time의 **서버 쪽 최솟값·반올림·준수**는 제출해야만 드러난다 **[미확인-IBM]** → §3 P1(F11), P2(F12).

### 2.3 예비 배치 (프로브 대상 큐비트 정하기)

```bash
$PY -I $G/s4a_layout.py --ws $WS --snapshot $WS/operator/calib_${BK}_<UTC>.json
```

- 납품 회로는 물리 큐비트 $2,$3,$4,$16,$23(제어 = $3, 엣지 2–3, 3–4, 3–16, 16–23) 기준이다. 스크립트는 T5 나무 모양을 장치 결합 그래프에 놓는 모든 배치를 나열하고 §4.1의 필터와 점수로 고른다.

### 2.4 사용량 창

- Open Plan: 28일 이동 창에 QPU 10분(600 s). 창은 달력 월이 아니다(R5).
- **보정 사전 job 전 남은 시간 ≥ 509 s**(사전 job cap 30 + 캠페인 cap 합 469 + 10) [v4.1 초안], **Job A 전 ≥ 479 s** [등록 규칙]. 프로브를 모두 돌릴 계획이면 프로브 전 **553 s 이상**을 권한다(§5.5).

---

## 3. 프로브 (QPU 수 초) — 시뮬레이션이 확인하지 못한 것을 잰다

### 3.1 왜 필요한가

| 미확인 항목 | 캠페인에서 쓰이는 곳 | 틀리면 |
|:--|:--|:--|
| BitArray 행 순서가 결과와 무관한가 | 규칙 S 분할 t mod 8 < 2, 순서 가드, KF-G 분할 | 순서 가드 경보 → 관문 STOP(결론 없음) |
| ca와 cb의 같은 행이 같은 샷인가 | 행 단위 결합 x = 16u + v | 결합 법칙이 틀림 |
| `circuit_metadata`가 PubResult.metadata로 돌아오는가 | `require_metadata_id=True` 내보내기, **v4.1 PUB 순서 되돌리기** | 내보내기 거부 → 결론 없음 |
| 비트 규약(ca[i] → u의 i번째 비트) | 카나리아, 모든 표, 사전 job 통계 | 카나리아 STOP |
| 사용량 보고와 단위 | 순차 cap, 사전 job P5 | cap_B 계산에 최악값 사용 / 사전 job DO_NOT_START |
| sub-job 수 | R5 예산 변형 | 손익분기 변화 |
| max_execution_time의 최솟값·준수 | 하드 예산 H4 | cap 설정 불가 또는 하드 상한 주장 불가 |
| 회로 속 측정(MCM) 오류 | 잡음 여유(×1.5 절벽) | 성공 확률 하락 |

프로브는 **자기 전용 1큐비트 회로**만 쓴다. 등록에 들어 있지 않으며, 결과는 "시작하지 않음"이나 "cap을 낮춤"으로만 이어질 수 있다. 프로브 실행과 결과는 편차 기록에 남기고 공개한다.

### 3.2 설계

| job | PUB (회로 × 샷) | 옵션 | cap | R5 예측(기준 job당 / 비관 PUB마다) | 재는 것 |
|:--|:--|:--|--:|:--|:--|
| **P1** (권장 필수) | PRB_ALIGN × 2,048, PRB_PAT × 512, PRB_PATC × 1,024 | 캠페인과 같음 | 20 s | 2.97 / 16.90 s | F1–F11 |
| P1b (선택) | PRB_MEMORY × 2,048 | init_qubits=**False** | 10 s | 2.55 / 6.09 s | F13 행이 획득 순서인가 |
| P2 (선택) | PRB_ALIGN × 16,384 | 캠페인과 같음 | **3 s** | 6.42 / 13.68 s | F12 cap 준수 |

회로 설명(PRB_ALIGN, PRB_PAT/PATC, PRB_MEMORY)과 판정표 F1–F13은 w12 안내서와 같다(`s3_probe.py` 머리말).

### 3.3 명령

```bash
$PY -I $G/s3_probe.py --ws $WS build  --job P1 --backend $BK
$PY -I $G/s3_probe.py --ws $WS submit --job P1 --backend $BK --confirm P1 [--remaining-s <대시보드 값>]
$PY -I $G/s3_probe.py --ws $WS fetch  --job P1
```

### 3.4 판정 기준과 실패 시 행동 (요약)

| 항목 | 통과 기준 | 실패하면 |
|:--|:--|:--|
| F1 완료, F2 레지스터·샷 | DONE, ca·cb 4비트, 샷 = 계획 | 원인 파악 전 시작 안 함 |
| F3 메타데이터 반환, F4 고정 내보내기 | 모든 PUB에서 `circuit_metadata.id` = 기대 ID | **시작 안 함.** v4.1의 PUB 순서 되돌리기도 이것에 기댄다 |
| F5 행 맞춤, F6 순서, F7 비트 규약 | u = v 비율 ≥ 0.5, 순서 가드 경보 없음, PAT 30 / PATC 225 | **시작 안 함** |
| F8 회로 속 측정 오류(경고) | e ≤ 3e-2 | 3e-2 초과: 다른 배치. 5e-2 초과: 영역 밖 → U-8 |
| F9 사용량, F10 실행 구간 | 보고됨, 예측 + 1 s 이하 | 보고 안 됨: 순차 cap에 최악값 |
| F11 cap 수락, F12 cap 준수(P2), F13 획득 순서(P1b) | w12 안내서 §3.4와 같음 | 같음 |

- P1이 PASS가 아니면 시작하지 않는다.

### 3.5 프로브가 보여 주지 못하는 것

실제 잡음 법칙, 크로스토크, 누설, 드리프트, KF가 못 보는 키 무관 의존, 캠페인 회로의 ISA 표현. 누설·비QND·크로스토크는 §3A 보정 사전 job이 캠페인 배치에서 잰다.

---

## 3A. 보정 사전 job PRE (v4.1, 캠페인 밖, QPU 수 초) [H-D6 (3)]

### 3A.1 무엇을, 왜

납품 KF는 a→b 경계의 리셋 실패형 결합을 원리적으로 보지 못하고(b0 킥), 등록 KF 관문은 누설·복사형 의존을 거의 보지 못했다(`kf_gap/physics`). 그래서 v4.1은 **같은 날, 캠페인과 같은 백엔드·같은 T5 배치에서, Job A 전에** 키 없는 보정 회로 네 개를 돌려, 클래스 (ii)가 시뮬레이션으로 확인된 영역(제어 CZ 누설 pL_cz ≤ 1e-3(기본 누설 모형), 비QND q0 ≤ 1 %, q1 ≤ 2 %) 밖이면 시작하지 않는다.

| PUB | 회로 | 샷 | 기대 셀 | 재는 것 |
|:--|:--|--:|--:|:--|
| KF0 | 납품 KF에서 킥만 뺀 회로(330 CZ, 이상 법칙 (0,0) 점질량) | 2,048 | 0 | CZ 유발 제어 누설("끈적한 1": u ∈ {8,12,14,15}, v = 15), a→b 이월 c_ab(보고만) |
| CALZ | CAL 주기, 패턴 00000000 | 2,048 | 0 | 비QND q0(고립 오류) |
| CALT | 패턴 10101010 | 2,048 | 85 | 비QND q1(0 자리의 고립 오류), 측정 누설(보고만) |
| CALZXT | CALZ + 레지스터 이웃 세 개($2,$4,$16)를 \|1⟩로 | 2,048 | 0 | 판독 크로스토크 κ(CALZ와의 오류율 차이, 보고만) |

- 네 회로는 이 패키지(`guide/calib/build_calib.py`, w8 KF 빌더와 CAL 틀에서 생성)와 protocol 파트 초안이 따로 만들었고, 주석 줄을 빼면 바이트가 같다(점검 c7). 하드웨어에서는 동결 등록이 고정한 파일을 쓴다.
- 결과는 **START 또는 DO_NOT_START뿐**이다. cap을 높이거나, 관문을 풀거나, 캠페인 job을 바꾸지 않는다. 표적 데이터가 없을 때 돌므로 타당성에 영향이 없다.

### 3A.2 판정 규칙 [v4.1 초안; 동결 등록 값을 따른다]

| 규칙 | 내용 | 초안 문턱 | 지키는 것 |
|:--|:--|:--|:--|
| P0 무결성 | 등록 ID 4개가 등록 순서, 샷 2,048, 메타데이터 ID 확인, 셀 sha256 맞음, 고정 내보내기 통과 | — | 짝·형식 |
| P1 최빈 셀 | 모든 PUB의 최빈 셀 = 기대 셀 | — | 비트 순서·컴파일 |
| P2 누설 S_leak | KF0에서 u ∈ {8,12,14,15}, v = 15인 샷 수 | > 92 → DNS | pL_cz ≤ 1e-3 |
| P3 비QND S_q0 | CALZ 주기 1..6의 고립 오류 수(err_i = 1, 양옆 0) | > 193 → DNS | q0 ≤ 1 % |
| P4 비QND S_q1 | CALT 주기 1, 3, 5의 고립 오류 수 | > 192 → DNS | q1 ≤ 2 % |
| P5 예산 | U_PRE > 30 + 5 s, 사용량 미보고, 사전 job 뒤 남은 사용량 < 479 s | — | 하드 예산 |

- 문턱은 모형 값이다(SPEC 9개 설정에서 경계점의 2,048샷 계수 분포 0.995 분위, protocol 초안). 하드웨어 기준값은 모형과 다를 수 있다. 정지는 언제나 안전하다(데이터 없음, 결론 없음).
- 보고만 하는 값: CALZ·CALT 오류율과 이월, CALT 1 자리 고립 오류, CALT 끈적한 셋, CALZXT − CALZ, KF0 c_ab. 이 값들은 공개하고 논문에 적는다.

### 3A.3 명령

```bash
$PY -I $G/s3c_calib.py --ws $WS build  --backend $BK         # layout_choice.json 배치로 트랜스파일 + 구조 검사 + 강화 감사
$PY -I $G/s3c_calib.py --ws $WS submit --backend $BK --confirm PRE --public-run-files <공개 기록에서 읽은 hex> [--remaining-s R]
$PY -I $G/s3c_calib.py --ws $WS fetch  [--remaining-after-s <대시보드 값>]   # -> START / DO_NOT_START
```

- build: 캠페인과 같은 규칙(level 0/1, `qubits_initially_zero=False`, CZ 수 유지 — KF0 330, 배치 큐비트만, 네이티브 게이트, T5 엣지 위 CZ, 제어에서만 측정) + **강화 감사 라이브러리**로 ISA 회로마다 기대 셀 점질량, 고정 회로 법칙, 계기 동일성을 확인한다(KF0는 KF형, 나머지는 CAL형). 하나라도 실패하면 제출하지 않는다.
- submit: 남은 사용량 ≥ 509 s, 공개 RUN_FILES 값 확인, 옵션은 캠페인과 같다(트월링·DD 끔, init_qubits=True, 기본 rep_delay, cap 30 s), IBM job 하나.
- fetch: 고정 `export_shots(..., job="PRE", campaign_path=None, require_metadata_id=True)`로 `$WS/handoff/shots_PRE.json`을 쓰고 P0–P5를 판정한다. 출력 `$WS/operator/calib/calib_report.json`, 공개용 `publish/calib_report.json`과 `publish/shots_PRE.sha256`. **이 둘을 Job A 전에 공개한다.**
- `s4d_submit.py`는 같은 백엔드·같은 배치의 START 보고가 **2시간 안**에 없으면 Job A를 거부한다 [v4.1 초안; 오프라인 확인]. 오프라인 리허설 보고는 실제 제출에 쓸 수 없다.
- DO_NOT_START이면 그날 캠페인은 없다(결론 없음). 다시 하려면 U-12와 사용량 규칙을 따른다.

---

## 4. 캠페인 실행

### 4.0 당일 흐름

```
[전날 이전] 결정(§0.2) · v4.1 동결 sha + RUN_FILES 공개(§0.1) · 환경(§1) · 리허설 · 프로브 P1(§3)
[당일]      스냅샷 → 배치(4.1) → 보정 사전 job PRE(3A) → START?
            → ISA 준비(4.2) → PUB 순서 뽑기·약속값 공개(4.2b) → 감사 A, 감사 B(4.3, 등록+강화)
            → Job A 제출(4.4, 사전 job 판정 뒤 2시간 안) → 결과·내보내기(4.5)
            → 분석 A·약속값 공개 → 관문(KF-G 포함)·cap_B(4.6)
            → (RUN_B이면) PUB 순서 공개(운영자에게) → A 결과 수신 후 2시간 안에 Job B 제출(4.7)
            → 결과·내보내기·제출 기록 공개(4.8) → 분석 B·약속값 공개(4.9)
            → 심판 최종 판정(KF-G, PUB 순서 검증 포함)·보고(4.10) → PUB 순서 개봉 → 반환 묶음(§6)
```

- 대기열 시간은 알 수 없다 **[미확인-IBM]**. 2시간 규칙은 **제출 시각** 기준이다. A–B 실행 간격은 기록만 하고 타당성은 그것에 의존하지 않는다(THEOREM_v4 §6 항목 4).

### 4.1 당일 보정값으로 배치 고르기 [운영자 판단]

```bash
$PY -I $G/s2_backend.py --ws $WS --backend $BK
$PY -I $G/s4a_layout.py --ws $WS --snapshot $WS/operator/calib_${BK}_<UTC>.json [--pick 2 | --manual a,h,b,c,d]
```

- 필터: 네 엣지의 CZ 오류 ≤ 5e-3, 제어 판독 오류 ≤ 3e-2, T1 ≥ 100 µs, T2 ≥ 50 µs.
- "시뮬레이션 영역 안" 표시: CZ ≤ 3.35e-3(K-layered), 판독 ≤ 5e-2(K-mcm5), T1 ≥ 177 µs, T2 ≥ 91 µs, sx ≤ 3.75e-4(K-median ×1.5). 영역 밖이면 **실행하지 않고 보고서 §7.3 4단계를 권한다**(U-8).
- IBM 보정표의 판독 오류는 **끝 측정** 값이다. 회로 속 측정 오류는 몇 배 클 수 있다. 프로브 F8과 사전 job의 CALZ 오류율을 함께 본다 **[미확인-IBM]**.
- 이 배치가 보정 사전 job(§3A)과 캠페인의 배치다. 사전 job 뒤 배치를 바꾸면 사전 job을 다시 해야 한다.

### 4.2 ISA 준비 (한 번만)

```bash
$PY -I $G/s4b_prepare.py --ws $WS --backend $BK            # 기본 optimization_level 1 (0도 허용: --level 0)
```

- 모든 등록 회로(표적 10, KAT 2, KF, CALA–CALD)를 한 번에 트랜스파일한다 [등록 규칙]. 회로마다: CZ 수 그대로, 배치한 5개 큐비트만, ca[4]·cb[4] 보존, QPY의 QASM3 = 감사할 텍스트, 게이트 이름이 rz/sx/x/cz/measure/if_else/barrier뿐, CZ는 배치한 T5 엣지 4개 위에만, 측정은 제어에서만.
- 출력은 **운영자 쪽만**(`$WS/operator/isa/`). 분석자에게 주지 않는다. 이미 ISA 묶음이 있으면 거부한다.

### 4.2b PUB 순서 뽑기와 약속값 공개 (v4.1, 심판) [H-D6 (2)]

```bash
$PY -I $G/s4p_order.py --ws $WS draw --job B      # Job A 제출 전에 한 번
#   -> "PUBLISH NOW: publish/PUB_ORDER_B.commitment = <hex>"
```

- 심판이 OS 난수(secrets.SystemRandom)로 Job B의 등록 PUB 17개(표적·복제 KAT·KF 복제·CAL)를 섞고 32바이트 salt와 함께 약속값 C = sha256(TAG ‖ salt ‖ canonical({job, order}))을 만든다. 순서와 salt는 `referee_sealed/pub_order_B.json`에만 둔다. **C를 데이터 전에 공개한다.** 두 번째 뽑기는 거부한다(좋아 보이는 순서를 고르지 못하게).
- 동결 v4.1(초안)은 시드와 약속값을 **등록 안**에 둔다(HMAC Fisher–Yates, `pub_order_v41.py`). 그 경우 약속값은 등록 공개로 이미 공개되고, 순서는 등록 모듈로 만든다. 운영 단계(관문 뒤에만 운영자에게, 그 순서로 제출, 등록 순서로 내보내기, 심판 검증, 불일치면 Job B 무효)는 같다.
- 분석자는 순서와 무관하다: 샷 파일은 언제나 등록 순서다.

### 4.3 job마다 제출 직전 감사 (심판): 등록 감사 + 강화 감사 [등록 규칙 + H-D6 (4)]

```bash
$PY -I $G/s4c_audit.py --ws $WS --job A
$PY -I $G/s4c_audit.py --ws $WS --job B       # Job B의 ISA 회로 그대로. A 제출 전에 해 두면 2시간 창을 아낀다
```

- **(1) 등록 감사:** 고정 `circuit_audit.py`로 납품 QASM과 그 job의 ISA QASM 각각의 정확한 무잡음 법칙을 봉인 키의 이상 법칙과 비교(허용 오차 1e-9; KF는 곱 법칙). CAL은 무잡음 법칙이 등록 패턴 셀의 점질량인지 본다.
- **(2) 강화 ISA 감사(필수):** 패키지 `audit_tests/isa_audit.py` + `audit_config.json`(sha256은 RUN_FILES에 있음)을 같은 ISA 텍스트에 돌린다. 필수 검사: 구문, 네이티브 게이트, **E1 배치한 5개 큐비트만, E2 CZ는 T5 엣지 4개 위에만, E3 측정은 제어에서만**, C1 CZ 수, C2 CZ 골격(큐비트별 CZ 짝 순서), R 등록 감사(벤더 사본 = 고정값), L1 역할의 기대 법칙(**KF: 고정 회로 법칙과 곱 법칙 둘 다, CAL: 패턴 셀**), L2 고정 회로의 법칙, S 계기(크라우스) 동일성. 등록 감사가 보지 못하는 것(곱 법칙을 지키는 KF 오류, CAL 회로, 배치 이탈)을 잡는다.
- 둘 중 하나라도 경보면 판정은 `CIRCUIT_KEY_MISMATCH` → **제출하지 않는다**(결론 없음, 고쳐서 재등록).
- 전체 결과(ID–키)는 `$WS/referee_sealed/audit_<job>.json`에만. 운영자에게는 `audit_receipt_<job>.json`(두 감사의 판정, 역할별 개수, 실패한 검사 이름, 그 job의 ISA 묶음 요약 해시, 감사 코드 sha256)만 간다. 제출 스크립트는 이 영수증이 지금 ISA 파일과 정확히 맞고 **두 감사가 모두 깨끗할 때만** 제출한다.
- [오프라인 확인]: A·B 모두 두 감사 통과(강화 감사 7/7, 17/17). ISA 파일 한 줄 수정 → 거부. KAT의 CZ 하나 삭제 → 두 감사 경보 → 제출 거부. **KF의 CZ 하나 삭제 → 등록 감사 통과, 강화 감사 경보(C1, C2, S) → 제출 거부.** CAL 회로에 배치 밖 큐비트의 x;x → 강화 감사 E1 경보 → 제출 거부.
- 당일 실제 타깃으로 만든 ISA 회로를 이 감사에 통과시키는 것이 실제 kingston ISA 형식의 첫 확인이다 **[미확인-IBM]**. 강화 감사의 파서는 모르는 구문을 만나면 닫힌 쪽으로 실패한다(경보).
- 회로 하나에 CPU 약 3–4 s. Job B 17개는 1분 남짓.

### 4.4 Job A 제출 (cap 133 s)

```bash
$PY -I $G/s4d_submit.py --ws $WS --job A                                   # 시험 실행: 모든 검사, 계획만 출력
$PY -I $G/s4d_submit.py --ws $WS --job A --submit --confirm A --public-run-files <hex> [--remaining-s <대시보드 값>]
```

- 제출 전 검사: 실행 파일 목록 = 사전 점검(=공개 목록), 공개 RUN_FILES 값 = 작업 공간 파일, 등록 sha256, ISA 파일 = manifest, QPY 회로의 QASM3 = 감사한 텍스트, 감사 영수증(이 job, 이 ISA 묶음, **등록 감사와 강화 감사 모두 통과**), **보정 사전 job START(같은 백엔드·배치, 2시간 안)**, 남은 사용량 ≥ 479 s, 백엔드 operational, 배치가 시뮬레이션 영역 안(§4.1). PUB는 고정 `export_shots.prepare_pubs`가 등록 순서·샷 수·메타데이터 `{"id"}`로 만든다.
- 배치가 영역 밖이면 거부한다. 사용자가 U-8에서 그래도 실행하기로 정했으면 `--accept-outside-sim-region`(job 기록에 남음).
- Sampler 옵션 [등록 규칙]: 트월링 끔, DD 끔, 그 밖의 오류 완화 없음, `init_qubits=True`, rep_delay 기본값, `max_execution_time = 133`. job 태그 `r6-campaign-v4`, `A`. 이미 제출 기록이 있으면 거부한다.
- 출력: `$WS/operator/job_A.json`. **job ID를 바로 따로 적어 둔다.** 옵션 이름은 [스텁 확인], 실제 이름은 **[미확인-IBM]**.

### 4.5 Job A 결과와 내보내기

```bash
$PY -I $G/s4e_fetch.py --ws $WS --job A [--timeout-s 86400]
```

- 결과, `job.metrics()['usage']['quantum_seconds']`(U_A), 실행 구간, 원시 결과를 저장하고, 고정 `export_shots(..., campaign_path=등록, require_metadata_id=True)`로 `$WS/handoff/shots_A.json`을 쓴다. `get_counts()`는 쓰지 않는다.
- 내보내기가 거부되거나 job이 끝나지 않았으면 **결론 없음**. 다시 돌리지 않는다.
- `$WS/publish/shots_A.sha256`의 값을 공개한다. 분석자에게는 `shots_A.json`만 간다. job 기록·원시 결과·PUB별 실행 정보는 최종 판정 전까지 분석자에게 주지 않고 공개하지도 않는다.

### 4.6 분석 A → 약속값 공개 → 관문(KF-G 포함) → cap_B

```bash
# 분석자
$PY -I $G/s4f_analyst.py --ws $WS prepare --job A
$PY -I $G/s4f_analyst.py --ws $WS run     --job A      # -> publish/commitment_A.txt : 이 약속값을 공개한다 (U-3)

# 심판 (약속값을 공개 기록에서 읽은 뒤에만)
$PY -I $G/s4g_referee.py --ws $WS gate --public-commitment A=<공개 기록에서 읽은 hex>
```

- 별도 분석자를 두면 `prepare`가 만든 디렉터리(허용 목록 파일 + shots_A.json)만 그 사람에게 준다. 그 사람은 화면에 찍힌 명령을 실행하고, 약속값을 공개하고, decode를 돌려준다(`s4f_analyst.py record`).
- 동결 v4.1(초안)에서는 분석자가 등록 감싸개(`analyst_v41.py`)로 rev 1 분석과 KF-G 파일 `kfg_A.json`을 함께 만들고 **두 약속값을 모두 공개**한다(§0.4). 이 패키지의 `s4f_analyst.py`는 rev 1 분석자만 돌린다.
- 심판 단계는 봉인을 열기 **전에**: 공개 약속값 = 작업 공간 사본 = decode의 약속값, 약속값이 decode에서 재계산됨, decode의 입력 해시(등록, 분석자 모듈, 보기, prereg, 규칙 모듈, 샷 파일)가 등록·공개 해시와 같음을 확인한다. 다르면 판정하지 않는다(결론 없음) [오프라인 확인: 공개 약속값 없음·틀림, 입력 해시 변조, 표 변조 모두 거부].
- 관문 [등록 규칙]: job 불완전, 카나리아 실패, SWAP_ALARM, PIPELINE_ERROR, KF 없음·인증·독립성 e값 ≥ 1/α2·KF 순서 가드, 관문 job의 순서 가드 경보 중 하나라도 있으면 STOP. KAT 두 개 모두 PASS이면 RUN_B.
- **KF-G [v4.1, H-D6 (1)]:** Job A의 KF PUB에서 일반 대안 독립성 e-값을 샷 파일로 계산한다(분할 t mod 8 < 2 → D0, Q̂_l = l·Emp + (1 − l)·Prod, l ∈ {0.1, 0.3, 0.5, 0.8}, 분모는 D1 주변분포 곱의 최대우도). **log E ≥ ln 1000 = 6.908이면 STOP**(사유 KFG_ALARM). 막기만 하므로 키당 상한(9 × 10⁻⁷)은 그대로다(THEOREM_v4 명제 2). 정상 KF에서 헛된 STOP ≤ α_KF는 정확한 곱 법칙일 때만 정리로 성립하고, 잡음 있는 KF는 몬테카를로로만 뒷받침된다(kf_gap/check: 정상 90,000표에서 0, 최대 log E −15.1) [오프라인 확인: KF 행의 10 %에 키 무관 기록 사상 u ← (7v + 3) mod 16을 넣으면 등록 KF 규칙은 통과하지만(시드 40개 중 경보 0) KF-G는 log E 354–569로 경보 → STOP].
- cap_B [등록 규칙]: U_A > 133 + 5 = 138 s이면 **B를 내지 않는다**. 아니면 cap_B = min(336, floor(480 − U_A − 5)). U_A가 보고되지 않으면 U_A = 133으로 계산한다.
- 출력: `$WS/operator/next_cap_B.json`(SUBMIT/STOP, cap, 2시간 마감), `$WS/publish/gate_A.json`(ID 없는 관문 요약 + KF-G log E), `$WS/referee_sealed/referee_gate_A.json`, `$WS/referee_sealed/kfg_A.json`.

### 4.7 PUB 순서 공개(운영자에게) → Job B 제출 (A 결과 수신 후 2시간 안)

```bash
$PY -I $G/s4p_order.py --ws $WS release --job B    # 심판: 관문이 SUBMIT일 때만
$PY -I $G/s4d_submit.py --ws $WS --job B --submit --confirm B --public-run-files <hex> \
    --public-order-commitment <공개 기록에서 읽은 PUB_ORDER_B 약속값> [--remaining-s <대시보드 값>]
```

- `release`는 `next_cap_B.json`이 SUBMIT일 때만 순서를 운영자에게 준다(`operator/pub_order_B.json`) [오프라인 확인: 관문 전 → 거부].
- `s4d_submit.py`는 `next_cap_B.json`이 SUBMIT일 때만 제출한다. Job A에서 감사한 ISA 회로를 그대로 쓰고 Job B 감사 영수증(두 감사 모두 깨끗)이 있어야 한다. **PUB는 공개된 약속값에 묶인 순서로 제출한다.** 순서 파일에 적힌 약속값이 공개 기록의 값과 다르거나 순서가 등록 PUB 집합의 순열이 아니면 거부한다 [오프라인 확인: 순서 공개 전·공개 약속값 없이·틀린 값 → 거부]. 순서 자체는 salt가 심판 쪽에만 있으므로 운영자 쪽에서 약속값과 대조할 수 없다. 순서 파일을 잘못 고쳐 제출하면 심판이 최종 판정 때 잡아 Job B를 무효로 한다(결론 없음) [오프라인 확인: 점검 c4b H9].
- 마감을 넘기면 경고하고 간격을 기록한다(규칙 위반이 아니라 기록 항목).

### 4.8 Job B 결과와 내보내기

```bash
$PY -I $G/s4e_fetch.py --ws $WS --job B
```

- §4.5와 같다. 결과는 제출 순서로 돌아오므로, 스크립트가 job 기록의 제출 순서로 **등록 순서로 되돌린 뒤** 고정 내보내기에 넘긴다. 고정 내보내기가 PUB마다 `circuit_metadata.id`를 확인하므로 잘못 되돌리면 거부된다(조용히 내보내지 않음) [오프라인 확인: 섞어 제출한 B가 등록 순서 샷 파일로 내보내짐].
- `publish/shots_B.sha256`과 제출 기록 `publish/submission_B.json`(제출 순서, 돌아온 메타데이터 순서, job ID, 샷 파일 sha256; 키 없음)을 공개한다.

### 4.9 분석 B → 약속값 공개

```bash
$PY -I $G/s4f_analyst.py --ws $WS prepare --job B
$PY -I $G/s4f_analyst.py --ws $WS run     --job B       # -> publish/commitment_B.txt 공개
```

### 4.10 심판 최종 판정과 보고

```bash
$PY -I $G/s4g_referee.py --ws $WS final --public-commitment A=<hex> --public-commitment B=<hex>
$PY -I $G/s4p_order.py  --ws $WS open --job B          # 판정 뒤: PUB 순서 개봉(순서 + salt) 공개
```

- 고정 `referee_v4.campaign_referee`(엄격 복제 규칙 포함)가 등록 그래프를 걷는다. Job B 무효 조건 [등록 규칙]: job 불완전, 카나리아 실패, 복제 KAT의 틀린 키 인증, 복제 KAT 미인증, KF 복제 경보, 표적이 아닌 PUB의 순서 가드.
- **v4.1 추가 무효 조건(막기만 함):** (a) Job B KF 복제의 KF-G 경보, (b) 봉인 PUB 순서가 약속값으로 열리지 않거나, 제출 순서·돌아온 메타데이터 순서가 그 순서와 다르거나, 봉인이 없음. 이때 캠페인은 **결론 없음**이고 표적은 모두 NOT_ANALYZED다(원래 값은 `referee_sealed/referee_final.json`에만).
- 출력: `$WS/referee_sealed/referee_final.json`(ID–키, 심판 전용), `$WS/publish/outcome.json`(ID 없음; 표적 결과를 키 순서로; v4.1 KF-G log E와 PUB 순서 검증 결과).

**보고는 등록된 결과표 그대로** [등록 규칙]:

| 캠페인 결과 | 조건 | 보고 방식 |
|:--|:--|:--|
| 성공 (success) | Job B 유효, 표적 10개 모두 CERTIFIED_CORRECT, 거짓 인증 0 | "가정 모형에서 검증된 절차가 하드웨어에서 10개 키를 모두 인증". r = 11은 하드웨어 벤치마크이고 암호 해독이 아님을 함께 적는다 |
| 실패 — 거짓 인증 | Job B 유효이고 FALSE_CERTIFICATION ≥ 1 | **실패**로 보고. 다른 인증도 "미확정" |
| 부분 (partial) | Job B 유효, 정답 인증 1–9개, 거짓 0 | 키별 결과만 보고 |
| 결론 없음 | 사전 job DO_NOT_START, 제출 전 감사 경보(등록·강화), 관문 STOP(KF-G 포함), Job B 무효(KF-G, PUB 순서 포함), cap으로 끊긴 job, 내보내기 거부, 유효하지만 인증 없음 | 이유와 함께 "결론 없음" |

- 하지 않는 것: 등록 밖 재분석, 표적 데이터를 본 뒤 샷 추가, 다른 α·N으로 다시 계산해 보고, 모형 밖 주장.

### 4.11 문제가 생겼을 때

| 상황 | 행동 | 결과 |
|:--|:--|:--|
| 남은 사용량 < 509 s (사전 job 전) / < 479 s (A 전) | 시작하지 않음 | 캠페인 없음 |
| 사전 job DO_NOT_START | 그날 시작하지 않음. 보고 공개. 다시 하려면 U-12 | 결론 없음 |
| 사전 job 판정 뒤 2시간 안에 A를 못 냄 | 판정 만료. 사용량 규칙이 허락하면 사전 job부터 다시 | 편차 기록 |
| 패키지 파일이 사전 점검 뒤 바뀜 | 모든 단계가 거부. 원인 확인. 고친 파일로 실행하려면 새 RUN_FILES를 데이터 전에 다시 공개 | 데이터가 없으면 영향 없음 |
| 감사 경보(등록 또는 강화) | 제출하지 않음 | 결론 없음, 재등록 |
| A가 대기열에서 너무 오래 기다림 | 실행 전 취소는 데이터·사용량 없음. 재제출은 편차 기록(U-11) | 사용자 결정 |
| job 오류·시스템 취소·cap으로 중단 | 다시 돌리지 않음 | 결론 없음 |
| 내보내기 거부(메타데이터 없음·짝 틀림) | 다시 돌리지 않음. 원시 결과 보관 | 결론 없음 |
| 관문 STOP(KF-G 포함) | 이유 기록, 두 번째 시도 없음 | 결론 없음 |
| U_A > 138 s | B를 내지 않음 | 결론 없음 |
| PUB 순서를 잘못 씀 | 고치지 않는다. 심판이 Job B 무효로 판정 | 결론 없음 |
| A와 B 사이 보정 갱신 | 배치·ISA 그대로 B 제출, 스냅샷 둘 다 기록 | 타당성 그대로 |

---

## 5. 예산 (R5 모형, 하드 상한)

### 5.1 모형 [가정]

사용량 = sub-job 수 × 오버헤드 + Σ 샷 × (rep_delay + 회로 길이). 기준: 오버헤드 2 s, rep_delay 250 µs. 비관: 5 s, 500 µs. 길이: 표적·KAT·KF·KF0 42.7 / 86.2 µs, CAL형 10.0 / 29.2 µs.

### 5.2 job별 표 (v4.1은 A·B에 PUB·샷을 더하지 않으므로 rev 1과 같다)

| job | PUB | 샷 | 기준 job당 | 기준 PUB마다 | 비관 job당 | 비관 PUB마다 | **cap (하드)** |
|:--|--:|--:|--:|--:|--:|--:|--:|
| PRE (캠페인 밖) | 4 | 8,192 | 4.20 s | 10.20 s | 9.45 s | 24.45 s | **30 s** |
| A (관문) | 7 | 45,056 | 14.52 s | 26.52 s | 30.24 s | 60.24 s | **133 s** |
| B (표적) | 17 | 114,688 | 35.30 s | 67.30 s | 71.76 s | 151.76 s | **336 s** |
| 경로 A → B | 24 | 159,744 | 49.82 | 93.82 | 102.01 | 212.01 | **469 s ≤ 480** |

- 하드 상한: 허용된 모든 캠페인 경로에서 cap 합 ≤ 480 s(최악 469 s) [등록 규칙]. 사전 job은 캠페인 밖이라 480 s 하드 예산이 아니라 600 s 사용량 창에 센다 [v4.1 초안].
- 샷당 손익분기(이 값을 넘으면 job이 cap에 걸려 결론 없음): A·B 비관 PUB마다 2.18 / 2.19 ms. 모형의 샷당 비용은 약 0.29 ms(기준) / 0.59 ms(비관).

### 5.3 순차 cap 예

| U_A (보고값) | cap_B |
|--:|--:|
| 14.5 / 60.2 / 133 / 138 | 336 |
| > 138 | **B 제출 안 함** (등록 규칙; `s4g_referee.py`가 적용) |

### 5.4 28일 600 s를 쓰는 것과 쓰지 않는 것

- **쓰는 것:** 이 인스턴스에서 실행된 모든 job의 QPU 사용량 — 프로브, 사전 job, Job A, Job B, 같은 창의 다른 모든 작업.
- **쓰지 않는 것(문서 기준, 일부 [미확인-IBM]):** 대기열 시간, 로컬 트랜스파일·감사·분석·시뮬레이션, 백엔드 조회, 결과 다시 받기, 실행 전에 취소한 job, 제출 시 거부된 job.

### 5.5 전체 계획

| 항목 | 최악 |
|:--|--:|
| 프로브 P1 (cap) | 20 s |
| 프로브 P1b (cap) | 10 s |
| 프로브 P2 (cap을 안 지킬 때 비관 예측) | 13.7 s |
| 보정 사전 job PRE (cap) | 30 s |
| 캠페인 cap 합 | 469 s |
| 캠페인 안전 여유 | 10 s |
| **합** | **552.7 s ≤ 600 s** |

---

## 6. 논문을 위한 반환물, 그리고 절대 커밋하지 않을 것

### 6.1 반환 묶음 만들기 (최종 판정과 PUB 순서 개봉 뒤에만)

```bash
$PY -I $G/s6_package.py --ws $WS
```

- `$WS/return/`에 `public/`, `operator_side/`, `referee_sealed/`, `SHA256SUMS`, `leakscan_public.json`을 만든다. 자격 증명처럼 보이는 내용이 있으면 거부한다. public 부분은 고정 `leakscan.py`로 검사한다.

| 묶음 | 내용 | 공개 |
|:--|:--|:--|
| public/ | 등록 sha256, run_config, 사전 점검(실행 파일 목록), RUN_FILES.sha256, 백엔드 점검, 보정 스냅샷, 배치, 프로브 보고, **사전 job 계획·기록·보고, shots_PRE**, 감사 영수증(두 감사), job 기록, shots_A/B.json과 sha256, decode_A/B.json, 약속값, 관문 요약(KF-G), **PUB 순서 약속값·제출 기록·개봉**, outcome.json | 공개 |
| operator_side/ | ISA QASM·QPY·isa_manifest, 사전 job ISA, 원시 결과, 계획 파일, 운영자용 순서 파일, 분석 로그 | 캠페인 뒤 공개 가능 |
| referee_sealed/ | audit_A/B.json(두 감사 행), referee_gate_A.json, kfg_A.json, pub_order_B.json, referee_final.json | 최종 판정 뒤에만 |

- 저장소에 넣을 곳(최종 판정과 공개가 끝난 뒤): `research/r6_m4_redesign/w13_campaign_v4_1/hw_run_<YYYYMMDD>/`에 `$WS/return/`을 통째로 복사한다. autosync가 바로 푸시한다.
- 논문에 적을 것: 동결 v4.1 sha256과 개정 기록, RUN_FILES 공개 시각, 공개 시각들, 편차 기록, 프로브 결과, **사전 job 판정과 보고 값**, 백엔드·스냅샷·배치, 버전·옵션, job별 cap·사용량, A–B 간격, 샷 파일 sha256, 약속값, **KF-G log E**, **PUB 순서 검증**, 결과표와 키 순서 표, 그리고 한계: "가정 모형의 시뮬레이션 결과는 하드웨어 성공을 보장하지 않는다", "v4.1은 표적에만 걸리는 키 무관 잡음을 막지 못한다(F-C 채택 안 함)", "KF-G의 헛된 STOP 비율은 잡음 있는 KF에서 몬테카를로로만 뒷받침된다".

### 6.2 절대 커밋하지 않을 것

- IBM Cloud API 키·토큰, `~/.qiskit/qiskit-ibm.json`, 인스턴스 CRN, 계정 이메일, 계정 정보가 보이는 화면 캡처, `.env` 같은 환경 파일, 셸 기록.
- 캠페인 **도중**의 `$WS` 어느 부분도(특히 `operator/isa/`, `referee_sealed/`, 원시 결과, 운영자용 순서 파일). 약속값 공개 전의 분석자 디렉터리와 decode 파일. 재블라인드를 쓰면 `hw_sealed/` 전체(개봉 전).
- 파일 ID와 키를 잇는 정보를 `referee_sealed/` 밖의 어떤 파일에도.

---

## 부록 A. 명령 모음 (v4.1, 순서대로)

```bash
export R6=/Users/topamini/code/양자연구/research/r6_m4_redesign G=$R6/w13_campaign_v4_1/package/guide/ref
export PY=$HOME/r6_hw_venv/bin/python WS=$HOME/r6_hw_run_YYYYMMDD BK=ibm_kingston CFG=<동결 값으로 채운 v41_config_template.json 사본>
shasum -a 256 <동결 v4.1 등록 파일>                                                   # 공개된 sha256과 같음
$PY -I $G/selftest_offline.py --ws /tmp/r6_rehearsal --config-template $CFG --out /tmp/r6_rehearsal.json   # "ok": true
$PY -I $G/s0_preflight.py --ws $WS --config-template $CFG                            # RUN_FILES.sha256 공개 -> RF
$PY -I $G/s2_backend.py --ws $WS --list
$PY -I $G/s2_backend.py --ws $WS --backend $BK
$PY -I $G/s4a_layout.py --ws $WS --snapshot $WS/operator/calib_${BK}_<UTC>.json
$PY -I $G/s3_probe.py --ws $WS build  --job P1 --backend $BK
$PY -I $G/s3_probe.py --ws $WS submit --job P1 --backend $BK --confirm P1          # QPU 수 초
$PY -I $G/s3_probe.py --ws $WS fetch  --job P1                                      # PASS 아니면 멈춤
# --- 당일 ---
$PY -I $G/s2_backend.py --ws $WS --backend $BK
$PY -I $G/s4a_layout.py --ws $WS --snapshot $WS/operator/calib_${BK}_<UTC>.json
$PY -I $G/s3c_calib.py --ws $WS build  --backend $BK
$PY -I $G/s3c_calib.py --ws $WS submit --backend $BK --confirm PRE --public-run-files $RF   # QPU (cap 30 s)
$PY -I $G/s3c_calib.py --ws $WS fetch                                               # START? calib_report·shots_PRE.sha256 공개
$PY -I $G/s4b_prepare.py --ws $WS --backend $BK
$PY -I $G/s4p_order.py --ws $WS draw --job B                                        # PUB_ORDER_B.commitment 공개 -> OC
$PY -I $G/s4c_audit.py --ws $WS --job A                                             # 등록 + 강화 감사
$PY -I $G/s4c_audit.py --ws $WS --job B
$PY -I $G/s4d_submit.py --ws $WS --job A
$PY -I $G/s4d_submit.py --ws $WS --job A --submit --confirm A --public-run-files $RF  # QPU (cap 133 s), 사전 job 뒤 2시간 안
$PY -I $G/s4e_fetch.py --ws $WS --job A                                             # shots_A.sha256 공개
$PY -I $G/s4f_analyst.py --ws $WS prepare --job A
$PY -I $G/s4f_analyst.py --ws $WS run --job A                                       # commitment_A 공개 -> CA
$PY -I $G/s4g_referee.py --ws $WS gate --public-commitment A=$CA                   # RUN_B? KF-G? cap_B?
$PY -I $G/s4p_order.py --ws $WS release --job B
$PY -I $G/s4d_submit.py --ws $WS --job B --submit --confirm B --public-run-files $RF --public-order-commitment $OC   # QPU, 2시간 안
$PY -I $G/s4e_fetch.py --ws $WS --job B                                             # shots_B.sha256, submission_B.json 공개
$PY -I $G/s4f_analyst.py --ws $WS prepare --job B
$PY -I $G/s4f_analyst.py --ws $WS run --job B                                       # commitment_B 공개 -> CB
$PY -I $G/s4g_referee.py --ws $WS final --public-commitment A=$CA --public-commitment B=$CB
$PY -I $G/s4p_order.py --ws $WS open --job B                                        # PUB_ORDER_B.opening.json 공개
$PY -I $G/s6_package.py --ws $WS
```

- `RF`, `OC`, `CA`, `CB`는 **작업 공간 파일이 아니라 공개 기록에서 다시 읽은 값**을 넣는다.
- 이 순서는 패키지 점검 c4가 Aer 대역으로 끝까지 실행했다(IBM 쪽 명령은 연구 venv에 qiskit-ibm-runtime이 없어 로컬에서 멈추는 것을 확인; 제출 호출 자리에는 `--offline` Aer). 결과와 한계: `../RESULTS.md`.

## 부록 B. 도구 체인 R과 T

- **체인 R (이 안내서):** `guide/ref/`의 스크립트. 판정 경로는 고정 파일(w10_tools, w11 referee_v4.py)만 해시 확인 뒤 그대로 실행하고, v4.1의 막기만 하는 규칙(KF-G, PUB 순서, 사전 job)과 강화 감사를 더한다. 감싸개 파일은 RUN_FILES로 공개·고정한다.
- **체인 T (패키지 tools):** w12 tools 파트의 강화 도구 + w13 수정. 이 도구로 실행하려면 절차를 바꾸는 등록 개정이 필요하다(제안: `tools/TOOLS_MANIFEST.json`). 체인 T에는 v4.1 기능(KF-G, PUB 순서, 사전 job)의 연결 코드가 아직 없다. 체인 T로 v4.1을 돌리려면 protocol 파트의 동결 모듈과 연결 코드가 먼저 필요하다.

| 단계 | 체인 R | 체인 T | w13 수정 |
|:--|:--|:--|:--|
| 내보내기 | `s4e_fetch.py` → 고정 export_shots | `tools/operator/export_hw.py` | `record_usage`·`record_export`가 등록 cap보다 큰 제출 cap을 거부 |
| 예산 | `s4g_referee.py`(등록 규칙) | `tools/budget/budget_hw.py` | **제출 cap > 등록 cap이면 STOP(`SUBMITTED_CAP_ABOVE_REGISTERED`)**, 초과 판정은 min(제출 cap, 등록 cap) + 5 s 기준 |
| 심판 | `s4g_referee.py --public-commitment` | `tools/referee/referee_hw.py --commitments <공개 기록에서 내려받은 파일> --public-commitment JOB=HEX` | 두 체인 모두 약속값을 **공개 기록에서** 읽는다고 명시. 체인 T는 공개 값과 파일이 다르면 거부 |
| ISA 감사 | `s4c_audit.py`(등록 + 강화, 필수) | `audit_tests/referee_isa_audit.py --campaign <등록> --campaign-sha256-file <F> --manifest <운영자 manifest> --sealed <봉인 지도>` | **CLI가 파생(재블라인드)·개정 등록과 새 이름 회로를 받음**(w12에서는 rev 1·w8 manifest 고정 경로만). `--campaign`에는 sha256이 필수 |
| 비밀·공개, 재블라인드 | `s6_package.py` | `secrets/reblind.py` | **거부한 prepare가 `.gitignore`를 남기지 않음**(git 검사를 먼저, 만든 파일은 되돌림), **`--git-check require`에서 공개 디렉터리가 git에서 무시되면 거부**(`warn`이면 `warning_public`) |
| 실행 파일 출처 | `s0_preflight.py` → RUN_FILES.sha256 공개, 모든 단계가 재해시 | `TOOLS_MANIFEST.json`(제안 고정값) | **참조 스크립트 sha256을 기록·공개**(체인 R) |

- 두 체인은 파일 형식이 일부 다르다. **한 캠페인 안에서 섞지 않는다**(U-5).

## 부록 C. 시뮬레이션이 확인하지 못한 단계 (모아 보기)

| 단계 | 내용 | 어디서 확인 |
|:--|:--|:--|
| §1.1 | qiskit-ibm-runtime과 qiskit 2.6.3의 호환 | 설치 결과 + 리허설 |
| §1.3 | 계정 저장 API | 설치 버전 문서 |
| §2.1 | fez·torino의 Open Plan 제공, `service.usage()` 필드 | `--list` 출력, 대시보드 |
| §2.2 | max_execution_time 서버 쪽 최솟값 | P1 F11, P2 |
| §3 | 행 순서, 행 맞춤, 메타데이터 반환, 사용량 보고, sub-job 수, cap 준수, 회로 속 측정 오류 | 프로브 P1, P1b, P2 |
| §3A | 실제 장치의 누설·비QND·크로스토크 크기와 사전 job 통계의 기준값(모형 값과 다를 수 있음) | 사전 job 보고 자체 |
| §4.2–4.3 | 실제 kingston ISA 표현과 두 감사 통과 | 당일 s4b·s4c 출력 |
| §4.4 | SamplerV2 옵션 이름과 의미 | 제출 출력, 대시보드 |
| §4.7–4.8 | 섞어 제출한 PUB의 결과가 메타데이터와 함께 제출 순서로 돌아오는가 | B 내보내기, 제출 기록 |
| §5 | R5 사용량 모형 | job별 사용량 기록 |
| 전체 | 실제 잡음, 표적에만 걸리는 키 무관 의존(v4.1도 막지 못함) | 캠페인 데이터, 논문 한계 |
| §0.4 | 동결 v4.1 모듈(protocol 파트)과 이 참조 스크립트의 결합 | 동결 뒤 리허설 |

## 부록 D. 파일 지도

| 경로 | 역할 |
|:--|:--|
| 동결 v4.1 등록 파일(동결 뒤) / `w13_campaign_v4_1/protocol/` 초안 | v4.1 등록과 고정 모듈 |
| `w11_campaign_v4/campaign_v4.json`, `referee_v4.py` | rev 1 등록과 고정 심판 |
| `w10_tools/…` | 고정 내보내기·분석자·심판·감사·예산·누설 검사 |
| `w8_hdirect/qasm/*.qasm`, `manifest.json`, `referee_sealed/sealed_manifest.json` | 납품 회로, 봉인 대응표 |
| `w13_campaign_v4_1/package/guide/ref/` | 이 안내서의 참조 스크립트(`s3c_calib.py` 사전 job, `s4p_order.py` PUB 순서, `kfg_v41.py` KF-G 포함) |
| `w13_campaign_v4_1/package/guide/calib/` | 사전 job 회로(KF0, CALZ, CALT, CALZXT), 생성기, 리허설 블록 |
| `w13_campaign_v4_1/package/guide/v41_config_template.json`, `v41_rehearsal_config.json` | 하드웨어 실행용 설정 틀, 리허설 설정(rev 1 등록 + v4.1 운영 기능) |
| `w13_campaign_v4_1/package/audit_tests/` | 강화 ISA 감사(필수) |
| `w13_campaign_v4_1/package/tools/`, `secrets/` | 체인 T 도구, 재블라인드 |

# 운영자 안내서 — 캠페인 v4 rev 1 하드웨어 실행 (IBM Open Plan, 사용자 본인 계정)

- 작성일: 2026-12-07 · 위치: `research/r6_m4_redesign/w12_hw_package/guide/` · 작성: guide 파트(Claude 에이전트)
- 대상 독자: 자기 IBM Open Plan 계정으로 직접 제출할 사용자(운영자). 분석자·심판 역할도 함께 적었다.
- 범위: IBM 제출 **직전까지**의 준비와, 제출 뒤 결과 처리 절차. 이 문서와 참조 스크립트는 IBM에 아무것도 제출하지 않았고, 자격 증명을 쓰지 않았고, IBM 서비스에 접속하지 않았다. 실제 제출은 사용자가 한다.
- 등록: `w11_campaign_v4/campaign_v4.json` **rev 1**, sha256 `6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a`. 판정: M4H 도달(병렬 검증, `verification/v_eval3/VERIFICATION_PARALLEL.md`). 이 판정은 **가정 잡음 모형 안의 결론**이고 하드웨어 성공을 보장하지 않는다.
- 한 장 요약: `CHECKLIST_KO.md`. 이 파트의 작업 기록: `RESULTS.md`, `results.json`, `COMMANDS.md`.

## 표기

| 표시 | 뜻 |
|:--|:--|
| **[미확인-IBM]** | 시뮬레이션·오프라인 시험으로 확인할 수 **없었던** 단계나 사실. 당일 관측이나 프로브로 확인해야 한다. |
| **[오프라인 확인]** | 이 파트의 오프라인 리허설(가짜 heavy-hex 백엔드 + qiskit-aer, 무잡음)에서 명령이 끝까지 돌았고 음성 대조가 기대대로 거부됨(`out/selftest_offline.json`). IBM에서의 동작은 보장하지 않는다. |
| **[스텁 확인]** | IBM 쪽 코드 경로를 **가짜** `qiskit_ibm_runtime`(이 파트가 만든 흉내 모듈)로 돌려 오타·흐름만 확인함(`out/selftest_stub_runtime.json`). 실제 API 이름·동작은 [미확인-IBM]이다. |
| **[등록 규칙]** | campaign_v4.json에 고정된 규칙. 데이터를 본 뒤에는 바꿀 수 없다. |
| **[운영자 판단]** | 등록되지 않은 운영 기준(예: 배치 필터). 데이터 전에만 쓰고, 기록한다. |
| **[사용자 결정]** | 사용자가 정해야 하는 항목(§0.2 표). |

## 바뀌지 않는 원칙 (먼저 읽기)

1. **토큰·API 키를 저장소 안의 어떤 파일에도 쓰지 않는다.** 계정은 `QiskitRuntimeService.save_account`로 홈 디렉터리(`~/.qiskit/`)에만 저장한다(§1.3).
2. **실행 작업 공간(`$WS`)은 저장소 밖에 둔다.** `tools/autosync.sh`가 저장소의 모든 변경을 GitHub에 즉시 푸시하고, `.gitignore`는 봉인 파일을 빼지 않는다(검증 열린 문제 5). ISA 회로, 심판 출력, 원시 결과가 캠페인 도중 공개되면 블라인드가 깨진다. 참조 스크립트는 저장소 안의 작업 공간을 거부한다 [오프라인 확인].
3. **등록된 job 하나 = IBM job 하나.** 다시 돌리기, 샷 추가, 등록 밖 재분석은 하지 않는다. 표적 데이터를 본 뒤에는 N, 분할, α, 통계량, 관문 규칙, cap을 바꾸지 않는다 [등록 규칙].
4. **분석자의 약속값(commitment)을 공개한 뒤에만** 심판이 봉인 대응표를 연다 [등록 규칙].
5. 파일 ID와 키를 잇는 정보는 `referee_sealed/`라는 이름의 디렉터리에만 둔다.
6. 결과는 등록된 네 가지(성공 / 거짓 인증 = 실패 / 부분 / 결론 없음) 중 하나로만 보고한다(§4.10).

## 공통 환경 변수 (모든 명령 앞에 한 번)

```bash
export R6=/Users/topamini/code/양자연구/research/r6_m4_redesign
export G=$R6/w12_hw_package/guide/ref           # 이 안내서의 참조 스크립트
export PY=$HOME/r6_hw_venv/bin/python           # 운영 venv (§1.1; qiskit-ibm-runtime은 사용자가 설치)
export WS=$HOME/r6_hw_run_YYYYMMDD              # 실행 작업 공간: 반드시 저장소 밖
export BK=ibm_kingston                          # 당일 백엔드 (사용자 결정 U-1)
```

참조 스크립트는 모두 `$PY -I $G/<스크립트> --ws $WS ...`로 부른다. 모든 경로·상수는 `$WS/run_config.json` 하나에서 읽으므로, 프로토콜 개정(§0.4)은 설정만 바꾸면 된다.

---

## 0. 전제 조건

### 0.1 등록 확인 (QPU 없음)

```bash
shasum -a 256 $R6/w11_campaign_v4/campaign_v4.json
# 기대값: 6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a
cat $R6/w11_campaign_v4/campaign_v4_revisions.json     # rev 0 a3252589…18d2 -> rev 1 6763d569…1d1a
```

- rev 1은 rev 0 시뮬레이션 결과를 본 뒤(표적 데이터 없음) 엄격 복제 규칙과 job마다 제출 직전 ISA 감사를 더한 판이다. 이 sha256을 **어떤 데이터보다 먼저** 공개한다(공개 장소는 U-3).
- 다시 바꾸면 H2, H3, H4, H5(정적 사실), H6, H8을 다시 확인해야 한다(검증 열린 문제 1).
- 고정 파일 20개, 납품 회로 13개, CAL 4개의 해시는 §1.4의 `s0_preflight.py`가 한 번에 검사한다 [오프라인 확인].

### 0.2 아직 남은 사용자 결정

자동승인으로 내려진 결정을 사용자가 확인하거나 고친다. 하나라도 고치면 그에 따라 등록 개정과 재검증이 필요할 수 있다.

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

**M4H 자동승인 결정 5개** (`MILESTONE_H.md`):

| # | 내용 | 확인 |
|:--|:--|:--|
| H-D1 | 주 설계 H-direct / T5 / (4,4), 고정 N_T = 8,192 | ☐ |
| H-D2 | a-단계 R-변형 블록 허용(도달 가능 입력에서만 정확; 새는 효과는 32×32 블록으로 시뮬레이션) | ☐ |
| H-D3 | 예비 설계 L-direct 고정 N은 선택(등록 안 됨) | ☐ |
| H-D4 | prereg v3(D0 동률이면 작은 키) | ☐ |
| H-D5 | 보고서 §7.3 1·2단계의 사용자 결정을 위 결정들로 잠정 대신함 | ☐ |

**별도 분석자**: 둘지 정한다. 두지 않으면 캠페인 이름은 "사전 등록, **비블라인드**"이고 목표 문구의 "블라인드로"와 다르다. 두면 그 사람은 허용 목록 파일과 샷 파일만 받는다(§4.6).

**이 안내서가 새로 요구하는 결정**:

| 번호 | 결정 | 권고 |
|:--|:--|:--|
| U-1 | 백엔드: ibm_kingston / ibm_fez / ibm_torino | kingston(가정 모형의 근거). fez는 같은 Heron r2 대안. torino(Heron r1)는 모형 밖이라 비권장. **Job A 전에 기록·공개** |
| U-2 | 프로브: P1(필수로 권함), P1b·P2(선택) | P1은 실행. 남은 사용량이 524 s 이상이면 P1b·P2도 |
| U-3 | 공개 장소(등록 sha, 샷 파일 sha, 약속값): 시각이 남는 공개 기록 | 예: 공개 저장소 커밋, OSF 사전 등록. 저장소가 비공개이면 공개가 아니다 |
| U-4 | 역할: 운영자, 분석자, 심판 | 1인 겸임 가능(비블라인드 표기). 심판은 봉인 대응표를 연다 |
| U-5 | 도구 체인: R(이 안내서 참조 스크립트) 또는 T(w12 강화 도구, 부록 B) | 한 캠페인 안에서 섞지 않는다. 체인 R은 rev 1 `operator_procedure`가 이름으로 적은 고정 도구(w10/w11 경로)를 그대로 부르므로 등록 개정이 필요 없다. 체인 T는 tools/RESULTS.md에 따르면 **절차만 바꾸는 등록 개정(rev 2)**이 필요하다(제안: `tools/TOOLS_MANIFEST.json`) |
| U-6 | 저장소 공개 여부와 봉인 파일 노출(열린 문제 5), secrets 파트의 재블라인드 채택 | secrets 파트(`w12_hw_package/secrets/RESULTS.md`)는 옛 봉인 대응표가 이미 원격에 올라갔으므로 **기존 ID를 노출된 것으로 본다.** 별도 분석자의 블라인드를 주장하려면 재블라인드(`secrets/reblind.py prepare`)가 필요하다. 재블라인드는 campaign sha256이 바뀌는 파생 등록을 만든다 → 등록 개정으로 볼지 "등록의 인스턴스"로 볼지 결정, 설정은 §0.4 |
| U-7 | Job B cap: 등록 순차 cap 규칙만 쓸지, w12 budget_hw.py의 예측 기반 추가 하향을 쓸지 | 등록 규칙만이 기본. 추가 하향은 등록 밖(막기만 함)이므로 쓰면 편차로 기록 |
| U-8 | 당일 보정값이 시뮬레이션 영역 밖이면(§4.1) 실행하지 않고 보고서 §7.3 4단계 재계산을 먼저 할지 | 권장: 영역 밖이면 실행하지 않는다 |
| U-9 | kf_gap 결론을 기다릴지, v4.1을 채택할지(§0.4) | 권장: kf_gap 결론을 받은 뒤 실행 여부를 정한다 |
| U-10 | 논문에 IBM job ID를 공개할지 | 공개해도 비밀은 아니다. 계정 식별자(인스턴스 CRN)는 공개하지 않는다 |
| U-11 | 대기열에서 실행 전에 취소한 job의 재제출을 허용할지 | 데이터가 없으면 타당성에는 영향 없음. 등록 문구와 달라 편차로 기록 |

### 0.3 검증의 열린 문제와 이 안내서의 처리

`VERIFICATION_PARALLEL.md` §3·§4의 항목이다.

| 열린 문제 | 처리 |
|:--|:--|
| 1 등록이 검증 도중 바뀜 | rev 1 sha256을 공개(§0.1). 바꾸면 재검증 |
| 2 ISA 감사는 합성 결합 지도에서만 시험 | job마다 `s4c_audit.py`가 그 job의 ISA 회로 그대로를 감사, CZ 수 검사를 따로 함. 가짜 heavy-hex 타깃에서 17/17 통과, CZ 하나 삭제 경보 [오프라인 확인]. 실제 kingston 타깃의 ISA 표현은 **[미확인-IBM]**(audit_tests 파트가 다룸) |
| 3 표적에만 생기는 기록 수준 a/b 교환 | 내보내기는 모든 PUB를 같은 코드로 처리(고정 export_shots). 프로브 F7이 비트 규약을 확인. 회로의 레지스터 교환은 감사에서 d⁻¹ 법칙으로 경보될 것으로 본다(직접 시험한 검증자 없음) |
| 4 등록 sha 검사 강제 | 체인 R: 분석자에 `--campaign-sha256`을 항상 넘기고, 심판 단계가 봉인을 열기 전에 decode 입력 해시·샷 파일 해시·약속값 재계산을 등록과 대조 [오프라인 확인]. 체인 T: 도구가 의무화 |
| 5 봉인 파일의 GitHub 동기화 | `$WS`를 저장소 밖에 둠. 저장소 공개 여부 확인(U-6) |
| 6 성능 절벽(×1.5 → ×1.75에서 0.28) | §4.1 필터와 "시뮬레이션 영역" 표시, U-8 |
| 7 KF 약점, kf_gap 조사 중 | §0.4 개정 자리. KF는 CZ 수 검사로 지킴 |
| 8 IBM Runtime 동작 미확인 | §3 프로브 |
| §3-7 도구 기본값(require_metadata_id, B 미제출 분기, 무효 job 표기) | 체인 R: 내보내기 `require_metadata_id=True` 고정, "U_A > cap_A + 5 s면 B 미제출"을 `s4g_referee.py`가 적용, 무효 Job B의 표적은 공개 요약에서 NOT_ANALYZED [오프라인·스텁 확인] |

### 0.4 프로토콜 개정 자리 (v4.1, 미정)

`kf_gap/`(stress, physics, mitigation)이 키와 무관한 u–v 의존을 조사하고 있다. 지금까지의 문서(`kf_gap/mitigation/THEOREM_FRAME.md`, `kf_gap/physics/RESULTS.md`, 둘 다 미완성)는 납품 KF가 a→b 경계의 리셋 실패형 의존과 레지스터 상태 의존(크로스토크, Stark 위상)을 원리적으로 보지 못한다고 적고, 대책으로 **프레임 무작위화(F-C)**를 검토한다. 결론은 아직 없다.

- **개정이 나오면 바뀌는 것(예상):** 표적마다 프레임 PUB(봉인 승수 c_f로 컴파일한 [c_f]Q 회로, 새 ID) 추가 → Job B의 PUB·샷·cap, 분석자 보기, 봉인 대응표, 심판 규칙(프레임 일치), 예산 표, 고정 해시, 등록 sha256. THEOREM_FRAME §5는 F = 2, N_F = 8,192이면 표적 PUB 10개·81,920샷(비관 모형 +98 s)을 적는다. KF 샷 증가도 검토 대상이다(tools/common/amendment.py 스키마).
- **바뀌지 않는 것:** §1 환경, §2 백엔드 점검, §3 프로브(캠페인 회로를 쓰지 않음), §6 반환 원칙.
- **적용 방법:** 개정 등록이 동결되고 재검증(H2, H3, H4, H5, H6, H8 + 개정 항목)이 끝난 뒤, 개정 문서가 주는 경로와 sha256으로 설정 틀을 만든다. 이 안내서의 기대 sha256(6763d569…)을 그대로 쓰지 않는다.

```json
{
 "protocol": "campaign v4.1 (amendment id ...)",
 "campaign": "<개정 등록 파일, r6 기준 상대 경로>",
 "campaign_sha256": "<개정 등록이 공개한 sha256>",
 "revisions": "<개정 기록 파일>",
 "manifest": "<새 운영자 manifest>", "manifest_base": "<그 기준 디렉터리>",
 "sealed": "<새 봉인 대응표 (referee_sealed/ 안)>",
 "allowlist": "<새 허용 목록>",
 "modules": {"export_shots": "...", "circuit_audit": "...", "referee_x3": "...", "referee": "<프레임 규칙을 가진 고정 심판>",
             "budget": "...", "analyst": "...", "leakscan": "..."},
 "amendment": {"id": "v4.1", "source": "kf_gap/...", "re_verification": "<검증 문서 경로>"}
}
```

```bash
$PY -I $G/s0_preflight.py --ws $WS --config-template /path/to/v41_config.json
$PY -I $G/selftest_offline.py --ws /tmp/r6_rehearsal_v41 --config-template /path/to/v41_config.json   # 개정판 리허설
```

- 참조 스크립트는 job 이름, PUB 목록, 역할, cap을 모두 등록 파일에서 읽고, 감사는 봉인 대응표의 키(프레임이면 c·d mod 11)로 한다. 프레임 일치 판정은 설정의 `modules.referee`가 가리키는 고정 심판이 한다. 개정판에서 이 스크립트들이 그대로 맞는지는 개정판 리허설로 다시 확인해야 한다 **[미확인: 개정이 아직 없음]**.
- 재블라인드(secrets 파트)를 채택해 ID가 바뀌는 경우도 같은 방식이다. secrets/RESULTS.md(작성 시점)에 따르면 `reblind.py prepare`가 `research/r6_m4_redesign/hw_public/<RUN>/`(공개: `campaign_v4_reblinded.json`, `analyst_view.json`, `analyst_allowlist_reblinded.json`, `public_manifest.json`, `COMMITMENT.txt`)와 `research/r6_m4_redesign/hw_sealed/<RUN>/`(`.gitignore` = `*`; `operator/operator_manifest.json`과 새 이름 회로, `referee/sealed_map.json`과 salt)를 만든다. 설정 틀은 `campaign`·`campaign_sha256`에 파생 등록과 그 sha256, `allowlist`에 파생 허용 목록, `sealed`에 `hw_sealed/<RUN>/referee/sealed_map.json`, `manifest`·`manifest_base`에 운영자 manifest와 그 기준 디렉터리, `revisions`에 `null`을 넣는다. 그 운영자 manifest의 형식이 이 스크립트의 읽기 방식(`circuits` 목록의 `id`, `file`, `sha256`)과 맞는지는 **확인하지 못했다.** 맞지 않으면 `s0_preflight.py`가 멈춘다(안전한 실패). 재블라인드 설정으로 리허설을 다시 통과시킨 뒤에만 쓴다. 저장소 루트 `.gitignore`에 `/research/r6_m4_redesign/hw_sealed/`를 더하는 일은 사용자가 한다(secrets §2.2).

---

## 1. 환경

### 1.1 운영 venv (연구 venv와 분리)

연구 venv(`/Users/topamini/code/양자연구/.venv`)는 바꾸지 않는다. qiskit-ibm-runtime을 시스템 전역에 설치하지 않는다. 운영용 venv를 따로 만든다.

```bash
uv venv --python 3.11 $HOME/r6_hw_venv
uv pip install --python $HOME/r6_hw_venv/bin/python \
    "qiskit==2.6.3" "qiskit-aer==0.18.4" "qiskit-qasm3-import==0.6.0" "numpy==2.4.6" qiskit-ibm-runtime
```

- 위 버전은 연구 venv와 같다(qiskit 2.6.3, qiskit-aer 0.18.4, qiskit-qasm3-import 0.6.0, numpy 2.4.6, Python 3.11.16). 오프라인 리허설은 이 조합에서 통과했다.
- 최신 qiskit-ibm-runtime이 qiskit 2.6.3과 맞지 않으면 설치기가 알려 준다. 그때는 qiskit 고정을 풀고 설치기가 고른 버전을 기록한 뒤 §1.2 리허설을 다시 통과시킨다. ISA 회로는 어차피 제출 직전에 감사하므로 트랜스파일러 버전 차이는 감사가 잡는다 **[미확인-IBM: 호환 버전 조합]**.
- **프로브(§3)와 캠페인 사이에 qiskit-ibm-runtime 버전을 바꾸지 않는다.** 바꾸면 P1을 다시 돌린다.

### 1.2 운영 venv에서 오프라인 리허설 (필수, QPU 없음)

```bash
$PY -I $G/selftest_offline.py --ws /tmp/r6_rehearsal --out /tmp/r6_rehearsal.json      # 3–15분(기계 부하에 따라)
```

- 기대 결과: 마지막 출력의 `"ok": true`, `"outcome": "success"`(무잡음 가짜 장치이므로 성공이 정상). 하나라도 실패하면 실행하지 않는다.
- 리허설 작업 공간도 저장소 밖이어야 한다. 리허설은 봉인 대응표를 메모리에서 읽고, 심판 출력은 리허설 공간의 `referee_sealed/`에만 쓴다.

### 1.3 계정 설정 (사용자 본인이, 저장소 밖에서)

```bash
$PY -I -c "from getpass import getpass; from qiskit_ibm_runtime import QiskitRuntimeService as S; \
S.save_account(channel='ibm_quantum_platform', token=getpass('IBM Cloud API key: '), \
instance=input('instance (CRN or name): '), name='r6-open', set_as_default=True)"
chmod 600 ~/.qiskit/qiskit-ibm.json
```

- `getpass`라서 키가 화면과 셸 기록에 남지 않는다. 키를 명령줄 인자, 환경 변수 파일, 저장소 파일, 이 작업 공간에 쓰지 않는다.
- channel 이름(`ibm_quantum_platform`)과 인자 이름은 설치한 qiskit-ibm-runtime 버전의 문서를 따른다 **[미확인-IBM]**.
- 참조 스크립트는 `QiskitRuntimeService()`(기본 계정) 또는 설정의 `account_name`으로만 계정을 쓰고, 토큰 인자를 절대 넘기지 않는다 [스텁 확인]. 계정 정보를 출력하는 명령을 로그로 남기지 않는다.

### 1.4 작업 공간과 사전 점검

```bash
$PY -I $G/s0_preflight.py --ws $WS
```

- 하는 일: `$WS`가 저장소와 git 작업 트리 밖인지 검사(안이면 거부) → `$WS/run_config.json` 작성 → Python·패키지 버전 기록 → 등록 sha256, 개정 기록, 고정 파일 20개, 납품 회로 13개, CAL 4개 해시 검사. 출력은 개수만(회로별 해시와 키는 출력하지 않음).
- 기대: `PREFLIGHT OK`, `pins 20/20`, `delivered circuits 13/13`, `CAL circuits 4/4` [오프라인 확인].

---

## 2. 백엔드 점검 (QPU 없음)

### 2.1 쓸 수 있는 백엔드

```bash
$PY -I $G/s2_backend.py --ws $WS --list
```

- 계정이 쓸 수 있는 백엔드, 운영 상태, 대기 job 수, 남은 사용량(`service.usage()`)을 기록한다. `$WS/operator/backends_<UTC>.json`에는 숫자만 남기고 인스턴스 식별자는 버린다 [스텁 확인].
- Open Plan에서 ibm_kingston은 2026-03-16부터 열렸다(R5, 2026-12-06 조회). fez, torino의 Open Plan 제공 여부는 확인하지 못했다 **[미확인-IBM]**. 목록에 없으면 그 백엔드는 쓰지 않는다.
- 남은 사용량 필드 이름은 버전마다 다를 수 있다. 값이 없으면 IBM 대시보드에서 읽어 이후 명령에 `--remaining-s`로 넘긴다 **[미확인-IBM]**.

### 2.2 선택한 백엔드 점검과 보정값 스냅샷

```bash
$PY -I $G/s2_backend.py --ws $WS --backend $BK
```

| 점검 | 기준 | 실패하면 |
|:--|:--|:--|
| operational | 참 | 그날은 실행하지 않음 |
| `if_else` ∈ target.operation_names | 참(동적 회로 필수) | 그 백엔드를 쓰지 않음 |
| 2큐비트 게이트 | cz | 그 백엔드를 쓰지 않음(납품 회로가 CZ 기준) |
| T5 배치 수 | ≥ 1 | 그 백엔드를 쓰지 않음 |
| measure_2 존재 | 기록만. **measure_2로 바꾸지 않는다**(일반 measure = K-slow 시나리오, P(성공) 1.0000) [등록 규칙] | — |
| 기본 rep_delay | 기록. 500 µs 이하이면 비관 모형 안 | 500 µs 초과면 §5 손익분기로 다시 계산(2.18 ms/샷까지는 cap 안) |
| max_execution_time 133 / 336 s를 옵션에 넣을 수 있는가(클라이언트 쪽, job 없음) | 둘 다 가능 | 등록 cap을 설정할 수 없으면 실행 불가 → 등록 개정(사용자 결정) |

- 스냅샷 `$WS/operator/calib_<backend>_<UTC>.json`: 큐비트별 T1, T2, 판독 오류(measure), sx 오류, 엣지별 CZ 오류·시간, `backend.properties()` 원본과 갱신 시각. 공개 보정 자료이므로 반환물의 public에 들어간다.
- max_execution_time의 **서버 쪽 최솟값·반올림·준수**는 제출해야만 드러난다 **[미확인-IBM]** → §3 P1(F11), P2(F12).

### 2.3 예비 배치 (프로브 대상 큐비트 정하기)

```bash
$PY -I $G/s4a_layout.py --ws $WS --snapshot $WS/operator/calib_${BK}_<UTC>.json
```

- 납품 회로는 물리 큐비트 $2,$3,$4,$16,$23(제어 = $3, 엣지 2–3, 3–4, 3–16, 16–23) 기준이다. 스크립트는 그 나무 모양(T5)을 장치 결합 그래프에 놓는 모든 배치를 나열하고 §4.1의 필터와 점수로 고른다. 여기서 고른 제어 큐비트가 프로브 P1의 대상이다.

### 2.4 사용량 창

- Open Plan: 28일 이동 창에 QPU 10분(600 s). 창은 달력 월이 아니다(R5).
- 캠페인 시작(Job A) 전 남은 시간이 **479 s 이상**이어야 한다(cap 합 469 s + 10 s) [등록 규칙]. 프로브를 모두 돌릴 계획이면 프로브 전 **524 s 이상**(479 + 프로브 최악 45 s)을 권한다.

---

## 3. 프로브 (QPU 수 초) — 시뮬레이션이 확인하지 못한 것을 잰다

### 3.1 왜 필요한가

시뮬레이션과 오프라인 시험으로 확인하지 못한 IBM Runtime 동작이 캠페인 판정에 직접 쓰인다.

| 미확인 항목 | 캠페인에서 쓰이는 곳 | 틀리면 |
|:--|:--|:--|
| BitArray 행 순서가 결과와 무관한가(획득 순서인가) | 규칙 S 분할 t mod 8 < 2, 순서 가드 | 순서 가드 경보 → 관문 STOP(결론 없음) |
| ca와 cb의 같은 행이 같은 샷인가 | export_shots의 행 단위 결합 x = 16u + v | 결합 법칙이 틀림 |
| `circuit_metadata`가 PubResult.metadata로 돌아오는가 | `require_metadata_id=True` 내보내기 | 내보내기 거부 → 결론 없음 |
| 비트 규약(ca[i] → u의 i번째 비트) | 카나리아, 모든 표 | 카나리아 STOP |
| 사용량 보고(`job.metrics()['usage']['quantum_seconds']`)와 단위 | 순차 cap, 예산 기록 | cap_B 계산에 최악값 사용 |
| sub-job 수(job당 / PUB마다) | R5 예산 변형 | 손익분기 변화 |
| max_execution_time의 최솟값·준수 | 하드 예산 H4 | cap 설정 불가 또는 하드 상한 주장 불가 |
| 회로 속 측정(MCM) 오류(보정표의 판독 오류는 끝 측정 값) | 잡음 여유(×1.5 절벽) | 성공 확률 하락(거짓 인증은 관문이 막음) |

프로브는 **자기 전용 1큐비트 회로**만 쓴다. 캠페인 회로, 키, 표적 데이터와 무관하다. 등록에 들어 있지 않으며(`"probes": "registered": false`), 결과는 "시작하지 않음"이나 "cap을 낮춤"으로만 이어질 수 있다(높이지 않음). 프로브 실행과 결과는 편차 기록에 남기고 공개한다.

### 3.2 설계

| job | PUB (회로 × 샷) | 옵션 | cap | R5 예측(기준 job당 / 비관 PUB마다) | 재는 것 |
|:--|:--|:--|--:|:--|:--|
| **P1** (권장 필수) | PRB_ALIGN × 2,048, PRB_PAT × 512, PRB_PATC × 1,024 | 캠페인과 같음(트월링·DD 없음, init_qubits=True, 기본 rep_delay) | 20 s | 2.97 / 16.90 s | F1–F11 |
| P1b (선택) | PRB_MEMORY × 2,048 | init_qubits=**False** | 10 s | 2.55 / 6.09 s | F13 행이 획득 순서인가 |
| P2 (선택) | PRB_ALIGN × 16,384 | 캠페인과 같음 | **3 s** | 6.42 / 13.68 s | F12 cap 준수 |

회로(모두 제어 큐비트 하나, 레지스터 ca[4], cb[4]):

- **PRB_ALIGN**: 라운드 i = 0..3마다 H → 측정해서 ca[i] → 같은 큐비트를 다시 측정해서 cb[i] → cb[i]이면 X(리셋). 같은 샷 안에서 ca[i] = cb[i]이다(판독 오류만큼 어긋남). 행이 어긋나면 u = v인 비율이 1/16로 떨어진다. u는 16값에 고르게 퍼지므로 행이 결과별로 묶이면 순서 가드가 경보한다.
- **PRB_PAT / PRB_PATC**: CAL과 같은 구조의 결정적 패턴 10000111 / 01111000(ca[0..3], cb[0..3]). 기대 셀 x = 30 / 225. 최빈 셀이 225/30으로 바뀌면 레지스터 교환, 135이면 레지스터 안 비트 역순으로 진단한다. 회로 속 측정 오류 e01, e10도 여기서 추정한다.
- **PRB_MEMORY**: 측정해서 ca[0] → X(리셋 없음). init_qubits=False이면 다음 샷이 이 상태에서 시작한다. 획득 순서라면 "1 다음 1"이 거의 없다(1 뒤에는 0만 가능, T1 이완으로 0 뒤에는 약 0.4 확률로 1). 행이 섞여 있으면 "1 다음 1"의 비율이 π1²(약 0.08)이 된다.

### 3.3 명령

```bash
# 빌드 (트랜스파일 + 계획, job 없음): 제어 큐비트는 $WS/operator/layout_choice.json
$PY -I $G/s3_probe.py --ws $WS build  --job P1 --backend $BK
# 제출 (QPU 사용): 남은 사용량 >= 479 + max(cap, 비관 예측) 이 아니면 거부
$PY -I $G/s3_probe.py --ws $WS submit --job P1 --backend $BK --confirm P1 [--remaining-s <대시보드 값>]
# 결과 대기, 원시 결과 저장, 분석
$PY -I $G/s3_probe.py --ws $WS fetch  --job P1
# (선택) P1b, P2 도 같은 세 줄을 --job P1b / --job P2 로
```

- 출력: `$WS/operator/probe/P1_report.json`(판정과 F1–F13), `P1_record.json`(job ID, 옵션, 사용량, 실행 구간), `P1_raw.json`(RuntimeEncoder 원시 결과).
- 프로브는 하루 이상 먼저 돌려도 된다. 구조 항목(F1–F7, F9–F12)은 같은 백엔드·같은 Runtime 버전이면 유지된다. F8(회로 속 측정 오류)은 큐비트와 날짜에 따라 다르므로 참고값이다.
- 명령 흐름은 [스텁 확인], 판정 코드는 [오프라인 확인](정상 결과 PASS; 행 어긋남, 결과별 묶음, 메타데이터 없음, 레지스터 교환을 각각 정해진 항목에서 FAIL로 잡음; 획득 순서 지문은 합성 수열에서 순서 그대로 통과·섞으면 실패). **IBM에서 실제로 어떤 값이 나오는지는 [미확인-IBM]이다. 그래서 프로브를 돌린다.**

### 3.4 판정 기준과 실패 시 행동

| 항목 | 통과 기준 | 실패하면 |
|:--|:--|:--|
| F1 완료 | job DONE, PUB 결과 수 = 3 | 원인 파악 전 캠페인 시작 안 함 |
| F2 레지스터·샷 | data.ca, data.cb가 이름으로 있고 4비트, 샷 수 = 등록 | 트랜스파일·Runtime 버전 확인. 해결 전 시작 안 함 |
| F3 메타데이터 반환 | 모든 PUB에서 `metadata["circuit_metadata"]["id"]` = 기대 ID | **캠페인 시작 안 함.** 등록 내보내기(`require_metadata_id=True`)가 거부하게 된다. 대안(예: 위치 기반 짝짓기 + 구조 지문)은 등록 개정이고 H8 재검증이 필요(사용자 결정) |
| F4 고정 내보내기 | 고정 export_shots(`require_metadata_id=True`)가 프로브 결과를 받아들임 | F2·F3과 같은 처리 |
| F5 행 맞춤 | PRB_ALIGN에서 u = v 비율 ≥ 0.5 (어긋나면 약 0.0625) | **시작 안 함.** 행 단위 결합이 틀림. 연구 쪽에 결과 전달 |
| F6 순서 | 등록 순서 가드(z = 8, frac = 0.01)가 PRB_ALIGN·PAT·PATC에서 경보 없음 | **시작 안 함.** 캠페인은 관문 STOP(결론 없음)으로 끝날 것 |
| F7 비트 규약 | PAT 최빈 셀 30, PATC 225 | **시작 안 함.** 진단(레지스터 교환·비트 역순)을 기록하고 내보내기 규약을 확인 |
| F8 회로 속 측정 오류(경고) | 첫 주기·묶음 e ≤ 3e-2 | 3e-2 초과: 다른 배치를 고르고(§4.1) 필요하면 P1 재실행. 5e-2 초과: 시뮬레이션 영역 밖(K-mcm5) → U-8 |
| F9 사용량(경고) | 보고됨, ≤ P1의 비관 PUB마다 예측 + 1 s | 보고 안 됨: 순차 cap에 cap_A(133 s)를 최악값으로 씀(그래도 cap_B = 336). 예측 초과: 비율만큼 캠페인 비용을 늘려 §5 cap과 비교, cap을 넘으면 시작 안 함 |
| F10 실행 구간(기록) | `result.metadata["execution"]["execution_spans"]` 개수 | sub-job 수 추정에 기록만 |
| F11 cap 수락 | max_execution_time 20 s로 제출됨 | 거부되면 오류 문구의 최솟값을 기록. 최솟값 ≤ 133 s이면 `$WS/run_config.json`의 `probe.P1_cap_s`를 그 값으로 바꿔 P1을 다시 빌드·제출할 수 있다(편차 기록). **> 133 s이면 등록 cap을 설정할 수 없으므로 시작 안 함 → 등록 개정** |
| F12 cap 준수 (P2) | 취소·중단 상태이고 사용량 ≤ 3 s + 1 s | 지키지 않으면 하드 상한(H4)을 주장할 수 없다. 등록 규칙 "U_A > cap_A + 5 s이면 B 미제출"이 B를 막는다. 계속할지는 사용자 결정. P2가 3 s cap으로 거부되면(최솟값) 준수는 미확인으로 남는다 |
| F13 획득 순서 (P1b) | "1 다음 1" 비율 < π1²/3 | 실패: 행이 획득 순서는 아님. F6이 통과했으면 결과와 무관한 순서이므로 타당성 조건은 만족(기록). π1 < 0.05이면 판정 불가(init_qubits=False 무시 가능성) |

- P1이 PASS가 아니면 캠페인을 시작하지 않는다. 프로브 후 남은 사용량이 다시 479 s 이상인지 본다.

### 3.5 프로브가 보여 주지 못하는 것

실제 잡음 법칙, 크로스토크, 누설, 드리프트, KF가 못 보는 키 무관 의존(§0.4), 캠페인 회로의 ISA 표현. 이것들은 캠페인 데이터(KAT 관문, KF, 카나리아)와 kf_gap 조사의 몫이다.

---

## 4. 캠페인 실행

### 4.0 당일 흐름

```
[전날 이전] 결정(§0.2) · 등록 sha 공개 · 환경(§1) · 리허설 · 프로브 P1(§3)
[당일]      스냅샷 → 배치(4.1) → ISA 준비(4.2) → 감사 A, 감사 B(4.3)
            → Job A 제출(4.4) → 대기 → 결과·내보내기(4.5) → 분석 A·약속값 공개·관문·cap_B(4.6)
            → (RUN_B이면 A 결과 수신 후 2시간 안에) Job B 제출(4.7) → 대기 → 결과·내보내기(4.8)
            → 분석 B·약속값 공개(4.9) → 심판 최종 판정·보고(4.10) → 반환 묶음(§6)
```

- 대기열 시간은 알 수 없다(수 분–수 시간 이상) **[미확인-IBM]**. 2시간 규칙은 **제출 시각** 기준이다. A–B 실행 간격은 기록만 하고 타당성은 그것에 의존하지 않는다(THEOREM_v4 §6 항목 4). 검정력은 드리프트로 떨어질 수 있다.

### 4.1 당일 보정값으로 배치 고르기 [운영자 판단]

```bash
$PY -I $G/s2_backend.py --ws $WS --backend $BK                      # 당일 스냅샷 (새 calib_*.json)
$PY -I $G/s4a_layout.py --ws $WS --snapshot $WS/operator/calib_${BK}_<UTC>.json [--pick 2 | --manual a,h,b,c,d]
```

- 필터(통과 못 하면 후보에서 뺌): 네 엣지의 CZ 오류 ≤ 5e-3, 제어(허브) 판독 오류 ≤ 3e-2, T1 ≥ 100 µs, T2 ≥ 50 µs(w11 점검표 4번 기준).
- 점수: 네 엣지 CZ 오류를 납품 회로 전체의 엣지별 평균 CZ 수(집계, 회로별 값 아님)로 가중한 합 + 8 × 제어 판독 오류 + 42.7 µs 동안의 감쇠. 낮을수록 좋다.
- "시뮬레이션 영역 안" 표시: CZ ≤ 3.35e-3(K-layered), 판독 ≤ 5e-2(K-mcm5), T1 ≥ 177 µs, T2 ≥ 91 µs, sx ≤ 3.75e-4(K-median ×1.5). 영역 밖이면 등록 시뮬레이션이 다루지 않은 잡음이다. ×1.5에서 1.0000, ×1.75에서 0.2775, ×2에서 0이라는 절벽이 있으므로 **영역 밖이면 실행하지 않고 보고서 §7.3 4단계(장치 보정값으로 법칙·운용 특성 재계산)를 권한다**(U-8).
- IBM 보정표의 판독 오류는 **끝 측정** 값이다. 회로 속 측정 오류는 몇 배 클 수 있다(R5: Hothem 2025, 4–26배). 프로브 F8 값을 함께 본다 **[미확인-IBM]**.
- 결과 `$WS/operator/layout_choice.json`(물리 큐비트만, 회로·키 정보 없음).

### 4.2 ISA 준비 (한 번만)

```bash
$PY -I $G/s4b_prepare.py --ws $WS --backend $BK            # 기본 optimization_level 1 (0도 허용: --level 0)
```

- 모든 등록 회로(표적 10, KAT 2, KF, CALA–CALD)를 한 번에 트랜스파일한다: 납품 QASM(해시 확인) → `qiskit.qasm3.loads` → `transpile(backend, initial_layout = 배치, optimization_level 0 또는 1, qubits_initially_zero=False)` [등록 규칙].
- 회로마다 확인: CZ 수 그대로(level 2·3은 KF의 CZ를 지우므로 금지), 배치한 5개 큐비트만 사용, ca[4]·cb[4] 이름 보존, QPY로 저장한 회로의 QASM3이 감사할 텍스트와 같은 sha256. 강화 확인(막기만 함, audit_tests 파트 F1·F4 권고): 게이트 이름이 rz/sx/x/cz/measure/if_else/barrier뿐(`id`나 분수 게이트 `rx`·`rzz`가 있으면 등록 감사가 읽지 못해 경보로 끝난다), CZ는 배치한 T5 엣지 4개 위에만, 측정은 제어 큐비트에서만. 백엔드는 분수 게이트를 켜지 않은 기본값으로 불러온다.
- 출력은 **운영자 쪽만**: `$WS/operator/isa/<ID>.qasm`, `<ID>.qpy`, `isa_manifest.json`(회로별 sha256). 분석자에게 주지 않는다(회로에서 키를 계산할 수 있다).
- 이미 ISA 묶음이 있으면 거부한다. Job A 뒤 다시 트랜스파일하면 Job B 전에 새 감사가 필요하다 [등록 규칙].
- [오프라인 확인]: 가짜 heavy-hex(57큐비트)에서 17/17 CZ 그대로, QPY = QASM 17/17. 실제 kingston 타깃의 ISA 표현(측정 문법, 지연, 리셋)은 **[미확인-IBM]**.

### 4.3 job마다 제출 직전 감사 (심판) [등록 규칙]

```bash
$PY -I $G/s4c_audit.py --ws $WS --job A
$PY -I $G/s4c_audit.py --ws $WS --job B       # Job B의 ISA 회로 그대로. A 제출 전에 해 두면 2시간 창을 아낀다
```

- 고정 `circuit_audit.py`(해시 확인)로 납품 QASM과 그 job의 ISA QASM 각각의 정확한 무잡음 법칙을 봉인 키의 이상 법칙과 비교한다(허용 오차 1e-9; KF는 곱 법칙). CAL은 무잡음 법칙이 등록 패턴 셀의 점질량인지 본다.
- 하나라도 `CIRCUIT_KEY_MISMATCH`이면 **제출하지 않는다**(결론 없음, 고쳐서 재등록).
- 전체 결과(ID–키)는 `$WS/referee_sealed/audit_<job>.json`에만. 운영자에게는 `audit_receipt_<job>.json`(판정, 개수, 그 job의 ISA 묶음 요약 해시)만 간다. 제출 스크립트는 이 영수증이 지금 ISA 파일과 정확히 맞을 때만 제출한다.
- KF의 감사는 곱 법칙만 확인하고 CZ 삭제를 법칙에서 보지 못한다. KF는 §4.2의 CZ 수 검사로 지킨다. audit_tests 파트는 등록 감사가 법칙을 바꾸는 KF 오류의 대부분(40/48)과 배치 이탈을 보지 못한다고 보고하고, KF 고정 법칙 검사·CZ 골격·계기 동일성을 더한 강화 감사(`audit_tests/isa_audit.py`)를 필수로 넣을 것을 권한다. 그 권고를 필수로 만들려면 등록 개정이 필요하다(audit_tests/RESULTS.md §8). 개정 없이도 심판은 등록 감사에 더해 강화 감사를 **추가로** 돌려 경보 시 제출하지 않을 수 있다(막기만 함, 편차 기록).
- 당일 실제 타깃으로 만든 ISA 회로를 제출 전에 이 감사에 통과시키는 것이 실제 kingston ISA 형식의 첫 확인이다(audit_tests 권고 5) **[미확인-IBM]**.
- [오프라인 확인]: A·B 모두 판정 통과(최대 TVD 2.6e-15), ISA 파일 한 줄 수정 → 거부, KAT ISA 회로의 CZ 하나 삭제 → 경보 → 제출 거부.

### 4.4 Job A 제출 (cap 133 s)

```bash
$PY -I $G/s4d_submit.py --ws $WS --job A                                   # 시험 실행: 모든 검사, 계획만 출력
$PY -I $G/s4d_submit.py --ws $WS --job A --submit --confirm A [--remaining-s <대시보드 값>]
```

- 제출 전 검사: 등록 sha256, ISA 파일 = manifest, QPY 회로의 QASM3 = 감사한 텍스트, 감사 영수증(이 job, 이 ISA 묶음, 통과), **남은 사용량 ≥ 479 s**, 백엔드 operational, 배치가 시뮬레이션 영역 안(§4.1). PUB는 고정 `export_shots.prepare_pubs`가 등록 순서·샷 수·메타데이터 `{"id"}`로 만든다.
- 배치가 시뮬레이션 영역 밖이면 제출을 거부한다. 사용자가 U-8에서 그래도 실행하기로 정했으면 `--accept-outside-sim-region`을 붙이고, 이 선택은 job 기록에 남는다(논문의 편차 기록에 적는다) [오프라인 확인: 플래그 없이 거부].
- Sampler 옵션 [등록 규칙]: 트월링 끔, DD 끔, 그 밖의 오류 완화 없음, `init_qubits=True`, rep_delay 기본값(설정하지 않음), `max_execution_time = 133`. job 태그 `r6-campaign-v4`, `A`. 등록 job 하나 = `sampler.run` 한 번 = IBM job 하나. 이미 제출 기록이 있으면 거부한다.
- 출력: `$WS/operator/job_A.json`(IBM job ID, 제출 시각, 옵션, cap). **job ID를 바로 따로 적어 둔다.**
- 옵션 이름(`options.max_execution_time`, `dynamical_decoupling.enable`, `twirling.enable_gates`, `twirling.enable_measure`, `execution.init_qubits`, `environment.job_tags`)은 [스텁 확인]이고 실제 버전의 이름은 **[미확인-IBM]**. 설정 오류가 나면 제출되지 않는다(사용량 없음).

### 4.5 Job A 결과와 내보내기

```bash
$PY -I $G/s4e_fetch.py --ws $WS --job A [--timeout-s 86400]
```

- 결과(또는 최종 상태), `job.metrics()['usage']['quantum_seconds']`(U_A), 실행 구간, 원시 결과(`$WS/operator/raw_A.json`, RuntimeEncoder)를 저장하고, 고정 `export_shots(..., campaign_path=등록, require_metadata_id=True)`로 `$WS/handoff/shots_A.json`을 쓴다. `get_counts()`는 쓰지 않는다.
- 내보내기가 거부되거나 job이 끝나지 않았으면(취소, cap 초과 중단, 오류) **결론 없음**으로 끝난다. 다시 돌리지 않는다.
- `$WS/publish/shots_A.sha256`의 값을 공개한다.
- 분석자에게는 `shots_A.json`만 간다. job 기록(`job_A.json`: 실행 구간, 사용량), 원시 결과, IBM job ID, job 메타데이터는 최종 판정 전까지 분석자에게 주지 않고 공개하지도 않는다. PUB별 실행 정보는 회로 길이를 통해 키를 드러낼 수 있다(secrets 파트 §4). 개봉 전 공개는 job 단위 합계만.

### 4.6 분석 A → 약속값 공개 → 관문 → cap_B

```bash
# 분석자 (같은 기계에서)
$PY -I $G/s4f_analyst.py --ws $WS prepare --job A      # 빈 디렉터리 $WS/analyst_A/ 에 허용 목록 파일 + shots_A.json
$PY -I $G/s4f_analyst.py --ws $WS run     --job A      # 고정 analyst.py 를 python -I -B 로, --campaign-sha256 포함
#   -> $WS/publish/commitment_A.txt : 이 약속값을 공개한다 (U-3)

# 심판 (약속값 공개 뒤에만)
$PY -I $G/s4g_referee.py --ws $WS gate --i-published-the-commitments
```

- 별도 분석자를 두면: `prepare`가 만든 `$WS/analyst_A/` 디렉터리(파일 6개: analyst.py, rule_s_v3.py, prereg_rule_s_v3.json, analyst_view.json, campaign_v4.json, shots_A.json)만 그 사람에게 준다. 그 사람은 화면에 찍힌 명령(`python -I -B analyst.py ... --campaign-sha256 6763d569…`)을 그 디렉터리에서 실행하고, 약속값을 공개하고, `out/decode_A.json`을 돌려준다. 운영자는 `$PY -I $G/s4f_analyst.py --ws $WS record --job A --decode <받은 decode_A.json>`으로 결과와 약속값 기록을 남긴다(약속값이 실제로 공개되었는지 눈으로 확인한다).
- 심판 단계는 봉인을 열기 **전에** decode의 약속값이 공개 기록과 같고 재계산되는지, decode의 입력 해시(등록, 분석자 모듈, 보기, prereg, 규칙 모듈, 샷 파일)가 등록·공개 해시와 같은지 확인한다. 다르면 판정하지 않는다(결론 없음) [오프라인 확인: 입력 해시 변조와 표 변조 모두 거부].
- 관문 [등록 규칙]: job 불완전, 카나리아 실패(분석자 또는 심판 재계산), SWAP_ALARM, PIPELINE_ERROR, KF 없음·인증·독립성 e값 ≥ 1/α2·KF 순서 가드, 관문 job의 순서 가드 경보 중 하나라도 있으면 STOP. KAT 두 개 모두 PASS이면 RUN_B. 그 밖에는 STOP(두 번째 시도는 등록되지 않음).
- cap_B [등록 규칙]: U_A > 133 + 5 = 138 s이면 **B를 내지 않는다**(플랫폼이 cap을 지키지 않음, 결론 없음). 아니면 cap_B = min(336, floor(480 − U_A − 5)). U_A ≤ 138이면 항상 336이다. U_A가 보고되지 않으면 U_A = 133(최악)으로 계산한다. 고정 `budget.next_job_cap`과 같은 값인지도 확인한다 [오프라인·스텁 확인: U_A = 21 → 336, U_A = 140 → STOP 후 B 제출 거부].
- 출력: `$WS/operator/next_cap_B.json`(SUBMIT/STOP, cap, 2시간 마감 시각), `$WS/publish/gate_A.json`(ID 없는 관문 요약), `$WS/referee_sealed/referee_gate_A.json`.

### 4.7 Job B 제출 (A 결과 수신 후 2시간 안)

```bash
$PY -I $G/s4d_submit.py --ws $WS --job B --submit --confirm B [--remaining-s <대시보드 값>]
```

- `next_cap_B.json`이 SUBMIT일 때만 제출한다. Job A에서 감사한 ISA 회로를 그대로(같은 sha256) 쓰고, Job B 감사 영수증이 있어야 한다. 마감을 넘기면 경고하고 간격을 기록한다(규칙 위반이 아니라 기록 항목).
- 원하면 제출 직전에 `s2_backend.py --backend $BK`로 스냅샷을 하나 더 남긴다(배치는 바꾸지 않는다).

### 4.8 Job B 결과와 내보내기

```bash
$PY -I $G/s4e_fetch.py --ws $WS --job B
```

§4.5와 같다. `$WS/publish/shots_B.sha256`을 공개한다.

### 4.9 분석 B → 약속값 공개

```bash
$PY -I $G/s4f_analyst.py --ws $WS prepare --job B
$PY -I $G/s4f_analyst.py --ws $WS run     --job B       # -> $WS/publish/commitment_B.txt 공개
```

### 4.10 심판 최종 판정과 보고

```bash
$PY -I $G/s4g_referee.py --ws $WS final --i-published-the-commitments
```

- 고정 `referee_v4.campaign_referee`(엄격 복제 규칙 포함)가 등록 그래프를 걷는다. Job B 무효 조건 [등록 규칙]: job 불완전, 카나리아 실패, 복제 KAT의 틀린 키 인증, **복제 KAT 미인증(rev 1 엄격 규칙)**, KF 복제 경보, 표적이 아닌 PUB의 순서 가드.
- 출력: `$WS/referee_sealed/referee_final.json`(ID–키, 심판 전용), `$WS/publish/outcome.json`(ID 없음; 표적 결과를 키 순서로).

**보고는 등록된 결과표 그대로** [등록 규칙]:

| 캠페인 결과 | 조건 | 보고 방식 |
|:--|:--|:--|
| 성공 (success) | Job B 유효, 표적 10개 모두 CERTIFIED_CORRECT, 거짓 인증 0 | "가정 모형에서 검증된 절차가 하드웨어에서 10개 키를 모두 인증". r = 11은 하드웨어 벤치마크이고 암호 해독이 아님을 함께 적는다 |
| 실패 — 거짓 인증 (failure-false-certification) | Job B 유효이고 FALSE_CERTIFICATION ≥ 1 | **실패**로 보고. 다른 표적의 인증도 성공으로 내세우지 않고 "미확정"으로 적는다. 클래스 (i)·(ii) 위반이나 파이프라인 오류의 증거로 다룬다 |
| 부분 (partial) | Job B 유효, 정답 인증 1–9개, 거짓 0 | 키별 결과만 보고 |
| 결론 없음 (no-conclusion) | 제출 전 감사 경보, 관문 STOP, Job B 무효, max_execution_time으로 끊긴 job, 내보내기 거부, 유효하지만 인증 없음 | 이유와 함께 "결론 없음". 실패도 성공도 아니다 |

- 표적마다: CERTIFIED_CORRECT / FALSE_CERTIFICATION / NOT_CERTIFIED / NOT_ANALYZED(job 미실행·중단·무효).
- 하지 않는 것: 등록 밖 재분석, 표적 데이터를 본 뒤 샷 추가, 다른 α·N으로 다시 계산해 보고, 모형 밖 주장. 재실행이 필요하면 새 등록(α 분할 포함, THEOREM_v4 §4)을 먼저 한다.

### 4.11 문제가 생겼을 때

| 상황 | 행동 | 결과 |
|:--|:--|:--|
| 남은 사용량 < 479 s (A 전) | 시작하지 않음 | 캠페인 없음 |
| 감사 경보 | 제출하지 않음 | 결론 없음, 재등록 |
| A가 대기열에서 너무 오래 기다림 | 실행 전 취소는 데이터·사용량 없음. 재제출은 등록 문구와 달라 편차 기록(U-11). 참조 스크립트는 기록 파일을 옮겨야 재제출을 허용한다 | 사용자 결정 |
| job 오류·시스템 취소·cap으로 중단 | 다시 돌리지 않음. 사용량 기록 | 결론 없음 |
| 내보내기 거부 | 다시 돌리지 않음. 원시 결과는 보관 | 결론 없음 |
| 네트워크 끊김(제출 뒤) | job은 서버에서 계속된다. 나중에 `s4e_fetch.py`(job ID는 job_<job>.json) | — |
| 분석 프로그램 오류 | 같은 고정 코드·같은 샷 파일로만 다시 실행(환경 문제). 코드를 고쳐야 하면 결론 없음 | — |
| 관문 STOP | 이유 기록, 두 번째 시도 없음 | 결론 없음 |
| U_A > 138 s | B를 내지 않음 | 결론 없음, 하드 상한 미준수 기록 |
| A와 B 사이 보정 갱신 | 배치·ISA 그대로 B 제출, 스냅샷 둘 다 기록 | 타당성 그대로 |
| 2시간 마감 초과 | 제출은 가능(경고), 간격 기록 | 타당성 그대로 |

---

## 5. 예산 (R5 모형, 하드 상한)

### 5.1 모형 [가정]

사용량 = sub-job 수 × 오버헤드 + Σ 샷 × (rep_delay + 회로 길이). 기준: 오버헤드 2 s, rep_delay 250 µs. 비관: 5 s, 500 µs. 길이: 표적·KAT·KF 42.7 / 86.2 µs, CAL 10.0 / 29.2 µs. sub-job 수는 job당 1개 또는 PUB마다 1개(분할 규칙은 문서에 없음 **[미확인-IBM]**). 수치는 고정 `budget.py`로 등록 파일에서 다시 계산했다(이 파트, 2026-12-07).

### 5.2 job별 표

| job | PUB | 샷 | 기준 job당 | 기준 PUB마다 | 비관 job당 | 비관 PUB마다 | **cap (하드)** |
|:--|--:|--:|--:|--:|--:|--:|--:|
| A (관문) | 7 | 45,056 | 14.52 s | 26.52 s | 30.24 s | 60.24 s | **133 s** |
| B (표적) | 17 | 114,688 | 35.30 s | 67.30 s | 71.76 s | 151.76 s | **336 s** |
| 경로 A (A에서 STOP) | 7 | 45,056 | 14.52 | 26.52 | 30.24 | 60.24 | 133 |
| 경로 A → B | 24 | 159,744 | 49.82 | 93.82 | 102.01 | 212.01 | **469 s ≤ 480** |

- 하드 상한: 허용된 모든 경로에서 cap 합 ≤ 480 s(최악 469 s, 여유 10 s) [등록 규칙]. 순차 cap 규칙의 최악은 474 s다.
- 샷당 손익분기(실제 샷당 비용 = rep_delay + 길이가 이 값을 넘으면 job이 cap에 걸려 결론 없음): A 2.91 / 2.64 / 2.84 / **2.18 ms**, B 2.91 / 2.63 / 2.89 / **2.19 ms**(기준 job당 / 기준 PUB마다 / 비관 job당 / 비관 PUB마다). 경로가 480 s에 닿는 값은 최소 2.25 ms. 모형의 샷당 비용은 약 0.29 ms(기준) / 0.59 ms(비관)이다.

### 5.3 순차 cap 예

| U_A (보고값) | cap_B |
|--:|--:|
| 14.5 (기준 job당 예측) | 336 |
| 60.2 (비관 PUB마다 예측) | 336 |
| 133 (cap까지 씀) | 336 |
| 138 | 336 |
| > 138 | **B 제출 안 함** (등록 규칙; 고정 budget.py는 이 분기가 없어 325 등을 돌려주므로 `s4g_referee.py`가 따로 적용) |

### 5.4 28일 600 s를 쓰는 것과 쓰지 않는 것

- **쓰는 것:** 이 인스턴스에서 실행된 모든 job의 QPU 사용량 — 프로브, Job A, Job B, 그리고 **같은 창 안의 다른 모든 작업**(다른 연구 포함). 실행 중 취소된 job은 취소 시점까지, cap으로 끊긴 job은 대략 cap만큼. sub-job마다 약 2 s 오버헤드.
- **쓰지 않는 것(문서 기준, 일부 [미확인-IBM]):** 대기열 시간, 로컬 트랜스파일·감사·분석·시뮬레이션, 백엔드 목록·속성 조회, 결과 다시 받기, 실행 전에 취소한 job, 제출 시 검증 오류로 거부된 job.
- 사용량은 28일 뒤에 창에서 빠진다(이동 창). 프로모션(12개월 180분)은 가정하지 않았다. Open Plan에서는 dry-run으로 미리 잴 수 없다(R5).

### 5.5 전체 계획

| 항목 | 최악 |
|:--|--:|
| 프로브 P1 (cap) | 20 s |
| 프로브 P1b (cap) | 10 s |
| 프로브 P2 (cap을 안 지킬 때 비관 예측) | 13.7 s |
| 캠페인 cap 합 | 469 s |
| 캠페인 안전 여유 | 10 s |
| **합** | **약 523 s ≤ 600 s** |

---

## 6. 논문을 위한 반환물, 그리고 절대 커밋하지 않을 것

### 6.1 반환 묶음 만들기 (최종 판정 뒤에만)

```bash
$PY -I $G/s6_package.py --ws $WS
```

- `$WS/return/`에 `public/`, `operator_side/`, `referee_sealed/`, `SHA256SUMS`, `leakscan_public.json`을 만든다. 자격 증명·계정 식별자처럼 보이는 내용(api_key·token 필드, 인스턴스 CRN, qiskit-ibm.json)이 있으면 묶지 않고 거부한다. public 부분은 고정 `leakscan.py`(봉인 대응표 입력)로 검사한다. decode 파일은 설계상 ID와 **인증한** 키를 잇는 분석자 출력이라 검사에서 뺀다 [오프라인 확인: 검사 0건].

| 묶음 | 내용 | 공개 |
|:--|:--|:--|
| public/ | 등록 sha256, run_config, 사전 점검, 백엔드 점검, 보정 스냅샷, 배치, 프로브 보고, 감사 영수증, job 기록(job ID, cap, 사용량, 옵션), shots_A/B.json과 sha256, decode_A/B.json, 약속값, 관문 요약, outcome.json | 공개(U-10에 따라 job ID 포함 여부) |
| operator_side/ | ISA QASM·QPY·isa_manifest(회로별 해시), 원시 IBM 결과, 계획 파일, 분석 로그 | 캠페인 뒤 공개 가능. 캠페인 중에는 분석자에게 절대 주지 않음 |
| referee_sealed/ | audit_A/B.json, referee_gate_A.json, referee_final.json (ID–키) | 최종 판정 뒤에만, `referee_sealed/` 이름 그대로 |

- 저장소에 넣을 곳(최종 판정과 공개가 끝난 뒤): `research/r6_m4_redesign/w12_hw_package/hw_run_<YYYYMMDD>/`에 `$WS/return/`을 통째로 복사한다. autosync가 바로 푸시한다는 점을 기억한다.
- 논문에 적을 것: 등록 sha256(rev 1)과 개정 기록, 공개 시각들, 편차 기록(프로브 실행, 재제출 여부, 2시간 초과 등), 프로브 결과, 백엔드·프로세서 종류·스냅샷 sha256과 시각, 배치(물리 큐비트), 소프트웨어 버전, Sampler 옵션, job별 cap·사용량, A–B 간격, 샷 파일 sha256, 약속값, 결과표(§4.10)와 키 순서 표, 그리고 "가정 모형의 시뮬레이션 결과는 하드웨어 성공을 보장하지 않는다"는 한계.

### 6.2 절대 커밋하지 않을 것

- IBM Cloud API 키·토큰, `~/.qiskit/qiskit-ibm.json`, 인스턴스 CRN, 계정 이메일, 대시보드 화면 캡처(계정 정보가 보이는 것), `.env` 같은 환경 파일, 셸 기록.
- 캠페인 **도중**의 `$WS` 어느 부분도(특히 `operator/isa/`, `referee_sealed/`, 원시 결과, job 기록의 PUB별 실행 정보). 약속값 공개 전의 분석자 디렉터리와 decode 파일. 재블라인드를 쓰면 `hw_sealed/` 전체(개봉 전).
- 파일 ID와 키를 잇는 정보를 `referee_sealed/` 밖의 어떤 파일에도.
- 등록 밖 재분석의 결과(만들지 않는 것이 원칙).

---

## 부록 A. 명령 모음 (순서대로)

```bash
export R6=/Users/topamini/code/양자연구/research/r6_m4_redesign G=$R6/w12_hw_package/guide/ref
export PY=$HOME/r6_hw_venv/bin/python WS=$HOME/r6_hw_run_YYYYMMDD BK=ibm_kingston
shasum -a 256 $R6/w11_campaign_v4/campaign_v4.json                       # 6763d569...1d1a
$PY -I $G/selftest_offline.py --ws /tmp/r6_rehearsal --out /tmp/r6_rehearsal.json   # "ok": true
$PY -I $G/s0_preflight.py --ws $WS
$PY -I $G/s2_backend.py --ws $WS --list
$PY -I $G/s2_backend.py --ws $WS --backend $BK
$PY -I $G/s4a_layout.py --ws $WS --snapshot $WS/operator/calib_${BK}_<UTC>.json
$PY -I $G/s3_probe.py --ws $WS build  --job P1 --backend $BK
$PY -I $G/s3_probe.py --ws $WS submit --job P1 --backend $BK --confirm P1          # QPU 수 초
$PY -I $G/s3_probe.py --ws $WS fetch  --job P1                                      # PASS 아니면 멈춤
# --- 당일 ---
$PY -I $G/s2_backend.py --ws $WS --backend $BK
$PY -I $G/s4a_layout.py --ws $WS --snapshot $WS/operator/calib_${BK}_<UTC>.json
$PY -I $G/s4b_prepare.py --ws $WS --backend $BK
$PY -I $G/s4c_audit.py --ws $WS --job A
$PY -I $G/s4c_audit.py --ws $WS --job B
$PY -I $G/s4d_submit.py --ws $WS --job A
$PY -I $G/s4d_submit.py --ws $WS --job A --submit --confirm A                      # QPU (cap 133 s)
$PY -I $G/s4e_fetch.py --ws $WS --job A                                             # shots_A.sha256 공개
$PY -I $G/s4f_analyst.py --ws $WS prepare --job A
$PY -I $G/s4f_analyst.py --ws $WS run --job A                                       # commitment_A 공개
$PY -I $G/s4g_referee.py --ws $WS gate --i-published-the-commitments                # RUN_B? cap_B?
$PY -I $G/s4d_submit.py --ws $WS --job B --submit --confirm B                      # QPU (cap <= 336 s), 2시간 안
$PY -I $G/s4e_fetch.py --ws $WS --job B                                             # shots_B.sha256 공개
$PY -I $G/s4f_analyst.py --ws $WS prepare --job B
$PY -I $G/s4f_analyst.py --ws $WS run --job B                                       # commitment_B 공개
$PY -I $G/s4g_referee.py --ws $WS final --i-published-the-commitments               # 결과표대로 보고
$PY -I $G/s6_package.py --ws $WS
```

## 부록 B. 도구 체인 R과 T

- **체인 R (이 안내서):** `guide/ref/`의 스크립트. 판정 경로는 고정 파일(w10_tools, w11 referee_v4.py)만 해시 확인 뒤 그대로 실행한다. 오프라인 리허설과 스텁 시험을 통과했다.
- **체인 T (w12 강화 도구):** 같은 패키지의 tools 파트(`tools/RESULTS.md`)와 audit_tests 파트(`audit_tests/RESULTS.md`)가 이 안내서와 동시에 만든 도구다. 작성 끝 무렵 두 파트 모두 RESULTS.md를 냈다(동결 도구와 결정 동등, 변조 거부 시험 통과; 독립 검증자는 아직 없음). tools 파트는 이 도구로 실행하려면 절차만 바꾸는 등록 개정(rev 2)이 필요하다고 적는다(U-5). 아래 인자는 파일 머리말에서 읽은 것이고 바뀔 수 있으니 각 파트의 COMMANDS.md를 따른다.

| 단계 | 체인 R | 체인 T (경로, 작성 시점) | T가 더하는 것 |
|:--|:--|:--|:--|
| 내보내기 | `s4e_fetch.py` → 고정 export_shots(`require_metadata_id=True`) | `tools/operator/export_hw.py` (`inspect_result`, `export_shots(..., manifest_path)`) | 등록 sha 의무, 운영자 manifest 기록, 실패 시 파일 미생성 |
| 분석자 실행 | `s4f_analyst.py` | `tools/preflight/run_analyst.py --analyst-dir --allowlist --campaign-sha256-file --manifest --out` | 실행 전 디렉터리 전수 검사, 스테이징 실행, 열린 파일 감사 |
| 심판 | `s4g_referee.py` | `tools/referee/referee_hw.py --campaign --campaign-sha256(-file) --sealed --decode --shots --manifest --commitments --out <referee_sealed/…>` | 운영자 manifest와의 대조, 프레임 규칙(개정 시) |
| 예산 | `s4g_referee.py`(등록 규칙) + 고정 budget.py | `tools/budget/budget_hw.py <campaign> --next-job B --measured A=<U> --submitted-cap A=133 [--usage-window R]` | 예측 기반 추가 하향(등록 밖, U-7) |
| ISA 감사 | `s4b_prepare.py`(CZ 수, 게이트 이름, T5 엣지, 제어에서만 측정) + `s4c_audit.py`(등록 감사, CAL 패턴 점질량) | `audit_tests/isa_audit.py`(+ `audit_config.json`) | KF 고정 법칙, CZ 순서(잡음 골격), 계기(Kraus) 동일성. 체인 R에서도 추가 검사로 돌릴 수 있음(막기만 함) |
| 개정 | `run_config.json` 교체(§0.4) | `tools/common/amendment.py`(등록 파일 안의 "amendment" 블록) | 등록 sha가 개정 내용까지 덮음 |
| 비밀·공개 점검, 재블라인드 | `s6_package.py` 비밀 패턴 + leakscan | `secrets/reblind.py prepare / verify-public / open --confirm-unblind / verify-opening --deep`, `secrets/public_scan.py` (secrets/RESULTS.md 있음) | 새 ID와 salt 공약, gitignore된 봉인 디렉터리, 추가 누설 검사. 재블라인드는 체인 R·T 어느 쪽과도 설정(§0.4)으로 연결 |

- 두 체인은 파일 형식이 일부 다르다(예: 체인 T 심판은 체인 T 내보내기의 운영자 manifest를 요구). **한 캠페인 안에서 섞지 않는다**(U-5).
- 백엔드 점검, 프로브, 배치, ISA 준비, 제출은 체인 T에 대응 도구가 없다(작성 시점). 체인 T를 쓰더라도 §2–§4.4의 해당 스크립트를 쓴다. 그때 `s4e_fetch.py`의 내보내기 대신 export_hw를 쓰려면 같은 결과 객체를 넘기는 짧은 연결 코드가 필요하다(이 파트는 만들지 않았다).

## 부록 C. 시뮬레이션이 확인하지 못한 단계 (모아 보기)

| 단계 | 내용 | 어디서 확인 |
|:--|:--|:--|
| §1.1 | qiskit-ibm-runtime과 qiskit 2.6.3의 호환 | 설치 결과 + 리허설 |
| §1.3 | 계정 저장 API(channel 이름, instance 인자) | 설치 버전 문서 |
| §2.1 | fez·torino의 Open Plan 제공, `service.usage()` 필드 | `--list` 출력, 대시보드 |
| §2.2 | max_execution_time 서버 쪽 최솟값, measure_2 표기 | P1 F11, P2 |
| §3 전체 | 행 순서, 행 맞춤, 메타데이터 반환, 사용량 보고 단위, sub-job 수, cap 준수, 회로 속 측정 오류 | 프로브 P1, P1b, P2 |
| §4.1 | 회로 속 측정 오류 ≠ 보정표 판독 오류 | P1 F8 |
| §4.2–4.3 | 실제 kingston 타깃의 ISA 표현과 감사 통과 | 당일 s4b·s4c 출력, audit_tests 파트 |
| §4.4 | SamplerV2 옵션 이름과 의미, 한 job으로 제출됨 | 제출 출력, IBM 대시보드 |
| §4.5 | 결과 형식(SamplerPubResult, BitArray 이름), 원시 결과 직렬화 | s4e 출력, 프로브 F2 |
| §4.6 | U_A 보고, 순차 cap 계산의 입력 | s4e 출력 |
| §5 | R5 사용량 모형, sub-job 분할, rep_delay 영향 | job별 사용량 기록(논문에 보고) |
| 전체 | 실제 잡음(크로스토크, 누설, 결맞는 오류, 드리프트, Stark 위상), KF가 못 보는 의존 | 캠페인 데이터 자체, kf_gap |

## 부록 D. 파일 지도

| 경로 | 역할 |
|:--|:--|
| `w11_campaign_v4/campaign_v4.json` | 등록 rev 1 |
| `w11_campaign_v4/referee_v4.py` | 고정 심판(엄격 복제 규칙) |
| `w11_campaign_v4/analyst_view.json`, `analyst_allowlist_v4.json` | 분석자 보기(ID와 역할), 허용 목록 |
| `w10_tools/operator/export_shots.py` | 고정 내보내기 |
| `w10_tools/analyst/analyst.py`, `rule_s_v3.py`, `prereg_rule_s_v3.json` | 고정 분석자 |
| `w10_tools/referee/referee.py`, `circuit_audit.py` | 고정 심판 함수, 납품 감사 |
| `w10_tools/budget/budget.py`, `w10_tools/leakscan.py` | 고정 예산, 누설 검사 |
| `w8_hdirect/qasm/*.qasm`, `manifest.json` | 납품 회로(운영자 쪽) |
| `w8_hdirect/referee_sealed/sealed_manifest.json` | 봉인 대응표(심판만) |
| `w7_campaign/circuits/CALA.qasm`, `CALB.qasm`, `w11_campaign_v4/circuits/CALC.qasm`, `CALD.qasm` | 카나리아·판독 보정 회로 |
| `w12_hw_package/guide/ref/` | 이 안내서의 참조 스크립트 |

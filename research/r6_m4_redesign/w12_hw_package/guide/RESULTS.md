# w12 하드웨어 패키지 — guide 파트: 운영자 안내서와 점검표

- 작성일: 2026-12-07 · 디렉터리 `research/r6_m4_redesign/w12_hw_package/guide/` · 작성: guide 파트(Claude 에이전트, 같은 모델)
- 과제: 사용자가 자기 IBM Open Plan 계정으로 제출할 때 쓸 한국어 운영자 안내서(`OPERATOR_GUIDE_KO.md`)와 한 장 점검표(`CHECKLIST_KO.md`). IBM 제출 직전까지.
- **하지 않은 것:** IBM에 아무것도 제출하지 않았다. 자격 증명을 쓰지 않았다. IBM 서비스나 문서 사이트에 접속하지 않았다. qiskit-ibm-runtime을 설치하지 않았다(연구 venv에도 없다). git을 실행하지 않았다. w8–w11, verification/, 다른 w12 파트의 파일을 고치지 않았다.
- **복사한 파일 없음.** 고정 파일(w10_tools, w11 referee_v4.py, w8 회로·manifest, 봉인 대응표)은 제자리에서 읽기만 했고, 실행할 때는 sha256을 등록 고정값과 비교한 뒤 그 바이트를 실행했다(`ref/hwlib.py: load_pinned`). 읽은 문서의 sha256은 `results.json` `inputs_read_sha256`에 있다.
- 봉인 대응표는 오프라인 시험의 감사·심판 단계에서 메모리로만 읽었다. ID–키 출력은 저장소 밖 스크래치 작업 공간의 `referee_sealed/`에만 쓰였다. 이 디렉터리의 파일에는 ID도 키도 없다(고정 leakscan.py 검사, §4).
- 지식 저장소: Hindsight 끝점은 세션 시작 때 연결 거부(ECONNREFUSED)였다. llm-wiki는 쓰지 않았다(과제가 프로젝트 내부 문서로 충분했다).
- 증거 등급: **[실행]** 이 디렉터리 스크립트 · **[가정]** SPEC §6·R5 모형 · **[미확인-IBM]** 오프라인이라 확인할 수 없는 IBM 동작.

## 0. 요약

| # | 산출물·확인 | 결과 | 등급 |
|:--|:--|:--|:--|
| 1 | `OPERATOR_GUIDE_KO.md` | §0 전제(등록 rev 1 sha256, 자동승인 결정 7 + 5개, 별도 분석자, 새 결정 U-1–U-11, 열린 문제 처리, v4.1 개정 자리), §1 환경, §2 백엔드 점검, §3 프로브, §4 캠페인(배치 → ISA → job마다 감사 → A → 관문·cap_B → B → 분석·약속값 → 심판 → 보고), §5 예산, §6 반환물·커밋 금지, 부록 A–D. 확인하지 못한 단계마다 [미확인-IBM] 표시 | 문서 |
| 2 | `CHECKLIST_KO.md` | 한 장 점검표(준비, 백엔드·프로브, 당일, 끝난 뒤) | 문서 |
| 3 | 참조 스크립트 `ref/` 12개 | 안내서의 모든 명령. 고정 도구만 해시 확인 뒤 호출. IBM 쪽 import는 지연(함수 안). 모든 경로·상수는 `run_config.json`에서 읽어 개정판(v4.1, 재블라인드)은 설정만 바꾼다 | 실행 |
| 4 | 오프라인 리허설 `ref/selftest_offline.py` | 가짜 heavy-hex 백엔드(qiskit GenericBackendV2, 57큐비트, if_else) + qiskit-aer 무잡음으로 안내서 명령 전체를 하위 프로세스로 실행. 단계 TBD_OFF_STEPS, 모두 기대대로. 캠페인 결과 success(10/10, 거짓 인증 0) | 실행 |
| 5 | 스텁 시험 `ref/selftest_stub_runtime.py` | IBM 쪽 코드 경로를 가짜 `qiskit_ibm_runtime`(스크래치에 쓴 흉내 모듈)로 실행. TBD_STUB | 실행(흉내) |
| 6 | 예산 표 | 고정 budget.py로 등록 파일에서 다시 계산: A cap 133 s, B cap 336 s, 합 469 s ≤ 480 s, 경로 A→B 예측 49.8 / 93.8 / 102.0 / 212.0 s. 프로브 최악 약 45 s, 전체 최악 약 523 s ≤ 600 s | 산술+가정 |
| 7 | 누설 검사 | 고정 leakscan.py, 봉인 대응표 입력, 이 디렉터리 파일 전부: TBD_LEAK | 실행 |

## 1. 안내서의 주요 설계

### 1.1 저장소 밖 작업 공간
`tools/autosync.sh`가 저장소의 모든 변경을 GitHub에 즉시 푸시하고, `.gitignore`는 `referee_sealed/`, ISA 회로, 원시 결과를 빼지 않는다(검증 열린 문제 5). 그래서 실행 작업 공간 `$WS`를 저장소 밖에 두게 했고, `s0_preflight.py`는 저장소나 git 작업 트리 안의 경로를 거부한다(디렉터리도 만들지 않음) [실행]. 반환 묶음은 최종 판정과 공개가 끝난 뒤에만 `w12_hw_package/hw_run_<날짜>/`로 복사하게 했다.

### 1.2 프로브 (등록 밖, 막기만 함)
시뮬레이션이 확인하지 못한 IBM Runtime 동작을 캠페인 회로 없이 잰다. 등록은 프로브를 등록하지 않았고 "있다면 cap을 낮추기만"이라고 적으므로, 프로브 결과는 "시작하지 않음" 또는 "cap 하향"으로만 이어지게 했다.

| job | 회로 × 샷 | cap | R5 예측(기준 job당 / 비관 PUB마다) | 재는 것 |
|:--|:--|--:|:--|:--|
| P1 | PRB_ALIGN 2,048, PRB_PAT 512, PRB_PATC 1,024 | 20 s | 2.97 / 16.90 s | 레지스터 행 맞춤(같은 큐비트 두 번 측정 → ca[i] = cb[i]), 순서 가드, 메타데이터 반환, 고정 내보내기, 비트 규약(셀 30 / 225), 회로 속 측정 오류, 사용량 보고, 실행 구간, cap 수락 |
| P1b | PRB_MEMORY 2,048 (init_qubits=False) | 10 s | 2.55 / 6.09 s | 행이 획득 순서인가(이전 샷 상태가 남는 지문: "1 다음 1"이 거의 없음) |
| P2 | PRB_ALIGN 16,384 | 3 s | 6.42 / 13.68 s | max_execution_time 준수와 최솟값 |

- 샷 번호를 결과에 새기는 회로는 만들 수 없으므로(과제 문구), 행 맞춤은 "한 샷 안에서 두 레지스터가 같은 값"인 구조적 결정 회로로, 행 순서는 등록 순서 가드와 init_qubits=False의 샷 사이 기억으로 시험한다.
- 판정 코드의 검출력 [실행, 오프라인]: 정상 결과 PASS. cb 행만 섞기 → F5 실패. 두 레지스터를 결과별로 묶기 → F6(순서 가드) 실패. 메타데이터 제거 → F3·F4 실패(고정 내보내기 거부). 레지스터 교환 → F7 실패, 진단 "registers_swapped". 획득 순서 합성 수열(π1 = 0.29) → "1 다음 1" 0.011로 통과, 같은 수열을 섞으면 0.079로 실패.

### 1.3 IBM 쪽 비용 0 점검
등록 cap(133, 336 s)과 프로브 cap을 SamplerV2 옵션에 넣을 수 있는지를 job 없이 클라이언트 쪽에서 확인하게 했다(`s2_backend.py`). 서버 쪽 최솟값은 제출해야만 드러나므로 P1 F11과 P2로 본다. **서버 최솟값이 133 s보다 크면 등록 cap을 설정할 수 없어 rev 1은 실행할 수 없다**(그때는 등록 개정). 이 최솟값은 확인하지 못했다 [미확인-IBM].

### 1.4 검증 열린 문제의 처리(체인 R)
- 열린 문제 4: 분석자에 `--campaign-sha256`을 늘 넘기고, 심판 단계가 봉인을 열기 **전에** decode의 약속값을 재계산하고 입력 해시(등록, 분석자 모듈, 보기, prereg, 규칙 모듈, 샷 파일)를 등록·공개 해시와 대조한다. 입력 해시 변조와 표 변조 모두 거부 [실행].
- 검증 §3-7: 내보내기 `require_metadata_id=True` 고정, "U_A > cap_A + 5 s이면 B 미제출"을 심판 단계가 적용(고정 budget.next_job_cap에는 이 분기가 없음; U_A = 140이면 고정 도구는 cap을 돌려주지만 체인 R은 STOP) [실행], 무효 Job B의 표적은 공개 요약에서 NOT_ANALYZED.
- 열린 문제 2: job마다 그 job의 ISA 회로 그대로를 감사하고(CAL은 패턴 셀 점질량 확인을 더함), CZ 수 검사를 따로 한다. 감사 영수증의 ISA 묶음 요약 해시가 지금 파일과 맞을 때만 제출한다.

### 1.5 개정 대비
모든 스크립트가 job 이름, PUB, 역할, cap, 패턴, 모듈 경로를 등록 파일과 `run_config.json`에서 읽는다. v4.1(프레임 무작위화, KF 샷 증가)이나 재블라인드(새 ID)는 새 등록 sha256과 경로를 설정 틀로 넘기면 된다(안내서 §0.4). 다만 개정판에서 이 스크립트가 그대로 맞는지는 개정판 리허설(`selftest_offline.py --config-template`)로 다시 확인해야 한다. 개정은 아직 없다.

## 2. 오프라인 리허설 결과 (`out/selftest_offline.json`)

TBD_OFFLINE_SECTION

## 3. 스텁 시험 결과 (`out/selftest_stub_runtime.json`)

TBD_STUB_SECTION

## 4. 누설 검사

TBD_LEAK_SECTION

## 5. 다른 파트와 사용자에게 알릴 것

1. **두 도구 체인.** 같은 패키지의 tools 파트(`tools/operator/export_hw.py`, `tools/preflight/run_analyst.py`, `tools/referee/referee_hw.py`, `tools/budget/budget_hw.py`, `tools/common/amendment.py`)와 audit_tests 파트(`audit_tests/isa_audit.py`)가 이 파트와 동시에 강화 도구를 만들고 있었다(작성 시점 RESULTS.md 없음). 체인 T의 심판은 체인 T 내보내기의 운영자 manifest를 요구하는 등 파일 형식이 달라 **한 캠페인 안에서 섞을 수 없다**. 안내서 부록 B에 대응표를 두었다. 백엔드 점검·프로브·배치·ISA 준비·제출은 체인 T에 대응 도구가 없어(작성 시점) 어느 체인이든 이 파트 스크립트를 쓴다. 체인 T를 쓸 경우의 연결 코드(`sampler` 결과 → export_hw)는 만들지 않았다. 통합 단계에서 정해야 한다.
2. **budget_hw.py의 예측 기반 cap 하향**은 등록 문장(rev 1의 순차 cap 규칙)에 없다. 막기만 하므로 예산은 지키지만, 쓰면 등록 밖 절차가 된다. 사용자 결정 U-7로 올렸다.
3. **max_execution_time 서버 최솟값**이 133 s를 넘으면 rev 1을 실행할 수 없다. 사용자가 qiskit-ibm-runtime을 설치한 뒤 비용 없이 일부를 확인할 수 있게 했다(§1.3).
4. **kf_gap**이 아직 결론을 내지 않았다. 안내서는 kf_gap 결론 뒤 실행 여부를 정하라고 권한다(U-9).
5. 스텁 시험이 `s2_backend.py`의 반복 변수 겹침 버그(보정 스냅샷 파일 이름이 마지막 cap 이름으로 바뀜)를 찾아 고쳤다. 판정 경로에는 영향이 없었다(배치 스크립트는 파일 안의 백엔드 이름을 씀).

## 6. 한계

1. 오프라인 리허설은 **무잡음** 가짜 장치다. 명령 흐름, 해시·감사·관문·cap·결과표 논리, 음성 대조를 보였을 뿐 하드웨어 잡음, IBM의 결과 형식, 행 순서, 사용량을 보이지 않는다.
2. 스텁 시험은 흉내 모듈이 실제 API와 같은 이름을 갖는다고 **가정**했다. 실제 qiskit-ibm-runtime의 옵션·계정·job 메서드 이름이나 의미가 다르면 그 단계에서 오류가 난다(사용량 없음; 제출 전 단계에서 멈춤). 이름은 작성자의 기억에 기댄 것이고 문서로 확인하지 않았다 [미확인-IBM].
3. 배치 점수와 필터, "시뮬레이션 영역" 경계는 운영자 판단이다. 등록되지 않았고, 하드웨어 성공 확률을 보장하지 않는다.
4. 프로브 P1b의 획득 순서 지문은 init_qubits=False에서 이전 샷의 상태가 남는다는 물리 가정에 기댄다. 남지 않으면 판정 불가로 끝난다.
5. 실제 kingston 타깃에서의 ISA 표현(측정 문법, 지연, 리셋)과 감사 통과는 확인하지 못했다.
6. 이 파트의 시험은 작성자와 같은 모델이 만들고 돌렸다. 독립 검증자는 없다.

## 7. 재현

`COMMANDS.md`. 요약:

```bash
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w12_hw_package/guide/ref
P=/Users/topamini/code/양자연구/.venv/bin/python; S=<저장소 밖 스크래치>
OMP_NUM_THREADS=1 $P -I selftest_offline.py --ws $S/ws_selftest --out ../out/selftest_offline.json
OMP_NUM_THREADS=1 $P -I selftest_stub_runtime.py --ws $S/ws_stub --stub $S/stub_runtime --out ../out/selftest_stub_runtime.json
cd .. && $P -I s9_results.py
```

## 8. 파일

- 문서: `OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md`, `RESULTS.md`, `COMMANDS.md`, `results.json`
- 참조 스크립트 `ref/`: `hwlib.py`(공용), `s0_preflight.py`, `s2_backend.py`, `s3_probe.py`, `s4a_layout.py`, `s4b_prepare.py`, `s4c_audit.py`, `s4d_submit.py`, `s4e_fetch.py`, `s4f_analyst.py`, `s4g_referee.py`, `s6_package.py`, `selftest_offline.py`, `selftest_stub_runtime.py`
- 결과: `out/selftest_offline.json`, `out/selftest_stub_runtime.json`, `out/leakscan_guide.json`, `logs/`, `s9_results.py`

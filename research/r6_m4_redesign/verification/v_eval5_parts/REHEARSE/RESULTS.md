# V-eval5 REHEARSE — 초보 운영자 예행 (캠페인 v4.2, `package/guide`)

- 날짜: 2026-12-07 UTC (KST 2026-12-08). 역할: 이 프로젝트를 처음 보는 운영자. 사람 검토 없음(같은 모델의 Claude 에이전트).
- 쓴 안내서: `w14_campaign_v4_2/package/guide/OPERATOR_GUIDE_KO.md`(sha256 954553af…), `CHECKLIST_KO.md`(41647fcf…)와 이 안내서가 이름을 댄 파일.
- 등록: `w14_campaign_v4_2/campaign_v4_2.json`. 시작 sha256 `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3`(16:20:53Z). 끝 sha256은 §6.
- IBM에는 아무것도 보내지 않았다. 계정, 자격 증명, 네트워크 내려받기, git을 쓰지 않았다. 작업 공간은 모두 저장소 밖 세션 임시 영역(`/private/tmp/claude-501/s/460337186513/scratchpad/naive_op`)에 두었다.
- 명령과 종료 코드: `COMMANDS.md`, 전체 출력: `cmdlog.txt`. 기계 판독 요약: `results.json`.

## 0. 판정 (먼저 읽기)

**`package/guide`를 문자 그대로 따르면 동결 v4.2 등록으로 하드웨어를 실행할 준비가 되지 않았다.** Blocker 4개를 찾았다.

1. **B1 — 잘못된 안내서 사본.** 동결 등록이 고정한 안내서와 체인 R 스크립트는 `integrate/chain/guide/`(OPERATOR_GUIDE_KO.md d00d1021…)에 있다. `package/guide/`는 통합 전 사본이고 안내서 2개, 코드 파일 11개, 재블라인드 규칙 파일 1개의 sha256이 다르다. 패키지의 사전 점검과 재블라인드 검사기는 이 불일치를 잡지 못했다(PREFLIGHT OK, DERIVE CHECK PASS).
2. **B2 — 블라인드 누설.** 패키지 §2의 재블라인드 도구(v1 규칙 380ca6be…)로 만든 인스턴스는 공개 파일만으로 σ를 복구할 수 있다. 등록된 회귀 시험 `t_sigma_leak_enum.py`가 7,257,600개 배정 중 정확히 1개를 찾았고(16.3 s), 그것이 봉인 대응표와 같았다. 등록 자체가 v1을 "σ 복구 가능"으로 기록하고 있다.
3. **B3 — 관문 A가 항상 STOP.** 같은 흐름에서 관문 A가 `EXPORT_FIDELITY_NOT_CHECKED`로 멈춘다. 등록 규칙은 심판의 다시 가져오기(`s4g_referee.py refetch`)를 요구하지만 패키지 스크립트와 안내서에 그 단계가 없다. 하드웨어였다면 프로브·PRE·A의 QPU 시간을 쓴 뒤 결론 없음으로 끝난다.
4. **B4 — 종료 기록과 반환 묶음을 만들 수 없음.** 종료 기록 `s4g_referee.py final`이 `TypeError: unseal() missing 1 required positional argument: 'published'`로 죽고, `s6_package.py`는 그 때문에 거부한다. 안내서의 필수 예행연습(§1.2 (a))은 `"ok": false`도 아닌 처리되지 않은 예외(rc 1)로 끝나고 `rehearsal.json`을 쓰지 않는다.

보조 확인(범위 밖, "다른 곳 보기"로 표시, §5): 등록이 고정한 `integrate/chain/guide`의 같은 예행연습은 happy success, branches 32/35(B10·B15·B25 실패, `"ok": false`)였다. freeze 요약의 ISSUE와 같다. 그 v2 재블라인드 인스턴스는 같은 누설 시험에서 σ 복구 불가였다.

권고(하드웨어 전):
1. 사용자에게 줄 안내서를 하나로 정한다. `package/guide/`(그리고 `package/secrets/`의 v1 재블라인드 도구)를 쓰지 못하게 표시하거나 치우고, 고정 사본 `integrate/chain/guide/`만 가리킨다. 작업 지시와 MILESTONE 문서의 경로도 함께 고친다.
2. 체인 R의 모든 진입점(재블라인드, derive_check, 사전 점검)이 **자기 파일**을 등록 pins와 대조하고 다르면 거부하게 한다. 이번에는 낡은 사본이 모든 검사를 통과했다.
3. 고정 안내서로 B10·B15·B25를 해결한 뒤, 이 초보 운영자 예행을 고정 안내서로 다시 한다(경로 A 수동 단계 포함).
4. 안내서의 모든 `$PY -I` 명령에 `-B`를 넣는다(M4).

## 1. 한 일

| 경로 | 내용 | 결과 |
|:--|:--|:--|
| A. 하드웨어 경로 | §2 재블라인드 → §1.4 사전 점검 → §0.4 공개(모의) → §1.2 (b)(c) 스모크 → §3 백엔드·배치·ISA·감사·시드 → §4.1 선언 → §4.2 P1 build. **첫 제출(P1 submit) 직전에서 멈춤** | 연구 venv로는 사전 점검 거부(런타임 없음). 스텁 venv로도 비예행연습 작업 공간은 거부(정상). `--rehearsal`로만 진행(안내서에 없음, M1). 그 뒤 모든 단계 exit 0 |
| B. 문서화된 예행연습 | §1.2 (a) 두 명령 그대로 (`reblind_v4x.py prepare --out $RH/inst`, `rehearsal_v42.py --phase all`) | rc 1, 3분 22초. happy 경로가 관문 A에서 STOP, 이어지는 B 단계 6개 실패, `rehearsal.json` 없음. branches 단계는 실행되지 않음 |
| C. A를 스텁 반환으로 끝까지 | 같은 작업 공간에서 P1, P1b, P2, PRE, A, 분석 A, 관문, 종료 기록, 반환 묶음 | P1·P1b·P2 PASS, PRE START, A EXPORTED, 관문 STOP(B3), `final` 예외(B4), `s6_package` 거부 |
| 재블라인드 | §2 그대로, 저장소 밖 임시 봉인 디렉터리 | 생성 → derive_check 공개·심판 PASS → 누설 시험에서 σ 복구됨(B2) → 삭제(§6) |

모의 공개: gist나 저장소를 쓰지 않았다. 공개 장소 대신 `$SCR/pubsim/`에 복사하고, "내려받기"는 그 사본을 `$WS/readback/`에 복사했다. `s5_publish.py readback`은 모든 파일에 READ-BACK OK를 냈다.

## 2. 단계별 기록 (경로 A, C)

| 안내서 | 명령 | 결과 |
|:--|:--|:--|
| §1.1 | `uv venv` + `uv pip install …` | **실행 안 함**: PyPI 내려받기가 필요하고 uv 캐시에 qiskit 휠이 없다(M3) |
| §1.2 (a) | 예행연습 | 경로 B(실패, B4) |
| §2 | `reblind_v4x.py prepare --out $INST` | rc 0, 파생 sha256 e590c81b… |
| §2 | `derive_check.py --instance $INST` / `--referee` | PASS / PASS (B1, B2: 등록 규칙과 대조하지 않음) |
| §2 | 공개 4파일, 다시 받아 sha256 | e590c81b… 일치(모의). 내려받는 위치와 도구가 안내서에 없다(m1) |
| §2 | 봉인 3파일 오프라인 백업 | 임시 0700 디렉터리에 복사(모의), 끝에 삭제 |
| §1.4 | `s0_preflight.py … --account-name r6-open` (연구 venv) | rc 1 `qiskit-ibm-runtime None != registered pin 0.51.0` |
| §1.4 | 같은 명령 (스텁 venv) | rc 1 `qiskit-ibm-runtime STUB 0.51.0 != registered pin 0.51.0` (정상 거부; 문구는 혼란스러움) |
| §1.4 | `--rehearsal` 추가 (안내서에 없음) | PREFLIGHT OK, run files 58, RUN_FILES a15b1272… |
| §0.4 | `s5_publish.py list` / readback | attempt `r6-v42-6b94a7e5083a`, READ-BACK OK |
| §1.2 (b) | `api_smoke.py offline` | PASS (6/6) |
| §1.3 | `save_account` (getpass) | **실행 안 함**(자격 증명 금지) |
| §1.2 (c) | `api_smoke.py account --backend ibm_kingston` | PASS (7/7, 스텁 서비스) |
| §3 | `s2_backend.py --list`, `--backend` | rc 0, BACKEND CHECK OK (rep_delay 0.25 ms ≤ 1.601 ms) |
| §3 | `s4a_layout.py --snapshot …T162303Z.json` | rank 1 (2,38,26,1,37), 시뮬레이션 영역 안 |
| §3 | `s4b_prepare.py` | PREPARE OK level 1, 17/17 |
| §3 | `s4c_audit.py --job A`, `--job B` | 등록 감사 clean, 강화 감사 SUBMIT_ALLOWED |
| §3 | `s4p_order.py check` | SEED OK |
| §4.1 | `s3_probe.py declare --set P1,P1b,P2` | 필요 허용량 499/473/458/439/399/283 s (안내서 표와 같음) |
| §4.2 | `s3_probe.py build --job P1` | rc 0. **여기가 첫 실제 제출 직전** |
| §4.2 (스텁) | P1, P1b, P2 submit/fetch | PASS ×3. 스텁 사용량 4.2 / 3.1 / 3.3 s |
| §5 (스텁) | PRE build/audit/submit/fetch/usage/evaluate | START, 사용량 9.5 s, 두 평가기 일치 |
| §6.1 (스텁) | A plan/submit/fetch/usage | DONE EXPORTED, 26.0 s final |
| §6.2 (스텁) | 분석 A prepare/run | C3 통과(8파일), commitments_A 출력 |
| §6.3 (스텁) | `s4g_referee.py gate …` | **GATE A: STOP ['EXPORT_FIDELITY_NOT_CHECKED']** (B3) |
| §6.3 | `s4p_order.py release` | rc 1 REFUSED (관문이 SUBMIT가 아님; 정상) |
| §9 | `s4g_referee.py final` (약속값 없이) | **rc 1 TypeError** (B4) |
| §9, §10.1 | `s6_package.py` | rc 1 `REFUSED: package only after the final verdict or the close-out` |

## 3. 발견

### Blocker

**B1. `package/guide`는 동결 등록이 고정한 안내서·스크립트가 아니다. 패키지 자체 검사는 이것을 잡지 못한다.**
- 증거: 등록 `operator_chain.documents`와 pins는 `w14_campaign_v4_2/integrate/chain/guide/OPERATOR_GUIDE_KO.md`(d00d1021…), `CHECKLIST_KO.md`(34a60c16…), `integrate/chain/guide/ref/*`, `integrate/chain/secrets/{reblind_v4x.py e3b11324…, derive_check.py 5d0950dc…, REBLIND_V4X_RULE.json 38ca4205…}`를 고정한다. `package/` 쪽과 sha256이 다른 파일: 안내서 2개, `guide/ref/{hwlib, rehearsal_v42, s0_preflight, s3_probe, s3c_calib, s4c_audit, s4g_referee, s6_package}.py`, `protocol42/referee_v42.py`, `secrets/{reblind_v4x.py, derive_check.py, REBLIND_V4X_RULE.json}`.
- `package/guide/OPERATOR_GUIDE_KO.md` 머리말 7행은 "v4.2 등록은 아직 동결되지 않았다"라고 적고, `REG`는 자리표시자다. 이 안내서만 가진 운영자는 자기가 낡은 사본을 쓰고 있다는 것을 알 수 없다.
- 패키지 `s0_preflight.py`는 실행 중인 스크립트를 등록 고정값과 대조하지 않는다. `RUN_FILES.sha256`에 `package/guide/ref/*`를 "실행 파일"로 넣고 PREFLIGHT OK를 냈다(통합 사본의 수정 F1이 없음).
- 영향: B2–B4가 모두 이 불일치에서 나온다.
- 조치 제안: `package/guide/`를 지우거나 "대체됨, integrate/chain/guide 사용" 표지만 남긴다. 사전 점검이 자기 자신과 형제 스크립트를 등록 pins와 대조하도록 한다(통합 사본은 이미 그렇다고 적었다; 이 파트에서 확인하지 않음).

**B2. 패키지 §2 재블라인드(v1)는 공개 파일로 σ를 복구할 수 있게 만든다.**
- 증거: 파생 등록의 `reblinding` 블록이 `operator_manifest_sha256`(솔트 없는 운영자 매니페스트 sha256; 매니페스트에는 ID별 회로 sha256이 있다)를 공개한다. 등록된 회귀 시험 `integrate/tools/t_sigma_leak_enum.py --instance $INST --check-sealed --extra-public $WS/publish`: 공개 파일 14개, 배정 7,257,600개 모두 열거, 템플릿 `operator_manifest_v1_dump`에서 일치 1개, `sigma_recoverable: true`, `recovered_equals_sealed: true`, 16.3 s(6 worker). 복구된 대응은 봉인 디렉터리 안에만 썼고 끝에 지웠다.
- 등록 `reblinding.version_note`가 바로 이 v1(380ca6be…)을 "σ 복구 가능(V-theory42 B-1)"으로 기록한다. 그런데 패키지 `derive_check.py`는 자기 패키지 규칙과 대조해 `rule_sha256_matches: True`, PASS를 냈고, 패키지 사전 점검도 이 인스턴스를 받아들였다.
- 또 패키지 §2의 `derive_check.py --referee`는 하드웨어 전에 σ 대응표를 연다(`sealed_map_opens_commitment`, `sigma_is_bijection_onto_keys`). 등록은 최종 판정 전에 SIGMA 봉인을 열지 않도록 정한다("never sigma").
- 영향: 체크리스트대로 "`$INST/public/` 네 파일 공개"를 하면 데이터 전에 블라인드가 깨진다. 사전 등록 설계의 무작위화 p-값 전제가 무너진다.

**B3. 관문 A가 항상 `EXPORT_FIDELITY_NOT_CHECKED`로 STOP한다.**
- 증거: 경로 B(`run/ws/happy/publish/gate_A.json`: `c1_ok false`, `gate_reasons ["EXPORT_FIDELITY_NOT_CHECKED"]`)와 경로 C(`GATE A: STOP`) 모두. C1의 decode 재계산과 재현은 일치했다. 실패 사유는 내보내기 충실도 하나뿐이다.
- 원인(다른 곳 보기로 확인): 고정 모듈 `integrate/chain/protocol42/referee_v42.py`의 `export_check`가 심판의 다시 가져오기 기록이 없으면 `EXPORT_FIDELITY_NOT_CHECKED`를 낸다. 등록 `operator_chain.export_fidelity.code`는 `guide/ref/s4g_referee.py refetch`이다. 패키지 `s4g_referee.py --help`의 하위 명령은 `{gate,final}`뿐이고, 패키지 안내서와 체크리스트에 refetch가 없다.
- 영향: 하드웨어에서는 P1, P1b, P2, PRE, A를 실행한 뒤(최악 cap 합 180 s) 결론 없음으로 끝난다. 규칙 H 때문에 같은 28일 창에서 다시 할 여유도 없다.

**B4. 종료 기록과 반환 묶음을 만들 수 없고, 필수 예행연습은 예외로 끝난다.**
- `s4g_referee.py --ws $WS final`(§9 종료 기록): `TypeError: unseal() missing 1 required positional argument: 'published'`(패키지 `s4g_referee.py` 201행이 고정 `referee_v42.unseal`을 옛 인자로 부름). `outcome.json`이 생기지 않고, `s6_package.py`는 "package only after the final verdict or the close-out"로 거부한다. 안내서 §9의 "모든 시도를 공개한다"를 지킬 수 없다.
- §1.2 (a) 예행연습: rc 1, `rehearsal_v42.py` 245행(`pubfiles`)에서 `FileNotFoundError: …/publish/commitments_B.txt`. `$RH/rehearsal.json`이 없다. 안내서가 기대하는 `"ok": true`도, freeze 요약이 말한 `"ok": false`(32/35 분기)도 아니다. branches 단계는 시작되지 않았다.
- 예행연습은 관문의 STOP을 exit 0으로 받아들이고 넘어갔다. 실패는 그 뒤 B 단계 6개(`release`, `submit B`, `fetch B`, `analyst prepare/run B`, `order verify`)에서 처음 드러났다(m5).

### Major

**M1. 스텁으로 안내서 단계를 하나씩 따라 하는 방법이 안내서에 없다.**
- 비예행연습 작업 공간은 스텁 런타임을 정확히 거부한다(`STUB 0.51.0 != registered pin 0.51.0`; 같은 숫자를 두 번 쓰는 문구는 혼란스럽다). 그러나 예행연습 스크립트 밖에서 스텁을 쓰는 방법은 적혀 있지 않다.
- 내가 한 것(추측과 코드 작성): `$RH/run/stubs/happy/qiskit_ibm_runtime`을 복사하고, `control.json`을 직접 쓰고(스텁 `__init__.py`를 읽어 형식을 알아냄), `uv venv --offline`으로 임시 venv를 만들고 `.pth`로 연구 venv site-packages와 스텁을 붙이고, `--help`에서 찾은 `s0_preflight.py --rehearsal`을 썼다.

**M2. 동결 등록의 위치와 sha256을 안내서에서 찾을 수 없다.** `REG=<동결된 v4.2 등록 파일> # 동결 단계가 정함`, 체크리스트 "sha256이 공개되어 있다(동결 단계 기록)"만 있다. 나는 작업 지시의 freeze 요약 값을 썼다.

**M3. §1.1 운영 venv는 PyPI 내려받기가 필요하다.** 이 실행에서는 내려받기를 하지 않았다(uv 캐시에 qiskit 계열 휠 없음). 연구 venv에는 qiskit 2.6.3, aer 0.18.4, qasm3-import 0.6.0, numpy 2.4.6은 있으나 qiskit-ibm-runtime이 없다. 그래서 실제 0.51.0으로 `api_smoke.py offline`을 돌려 보지 못했다.

**M4. 안내서의 `-B` 없는 명령은 저장소 안에 .pyc를 쓴다.** §2 `derive_check.py`(reblind_v4x를 import), §1.4·§3 이후의 `s*.py`(hwlib를 import)를 `$PY -I`로 부르면 `package/secrets/__pycache__/`, `package/guide/ref/__pycache__/`가 생긴다. 자동 푸시(`tools/autosync.sh`)가 이것을 올릴 수 있다.
- **이 실행에서 실제로 일어났다.** 나는 `-X pycache_prefix=…`로 막으려 했지만 zsh가 따옴표 없는 `$PX`를 나누지 않아 옵션이 무시되었다. 그 결과 저장소에 파일 3개가 생겼다: `w14_campaign_v4_2/package/secrets/__pycache__/reblind_v4x.cpython-311.pyc`(90a932d5…), `package/guide/ref/__pycache__/hwlib.cpython-311.pyc`(d0df96a9…), `…/s4b_prepare.cpython-311.pyc`(0a3abd78…). 시작 목록에 없던 것을 확인하고 지웠다(빈 `__pycache__` 두 개도 지움). 파일 내용 목록은 시작과 같아졌다(§6). 두 디렉터리의 mtime은 바뀌었다. 자동 푸시가 그 사이에 올렸는지는 확인하지 않았다(git 금지).
- 임시 사본으로 재현: 사본에서 `$PY -I derive_check.py --help`, `$PY -I s4p_order.py --help`만으로 `__pycache__`가 생겼다.

### Minor / Nit

- **m1. 공개 순서 모순(§0.4).** gist는 `RUN_FILES.sha256`을 "첫 파일"로 만들지만 `$INST/public/` 네 파일은 그보다 먼저(사전 점검 전) 공개해야 한다. 이때는 `<attempt>` id도, `$WS/readback/`도, `s5_publish.py readback`도 쓸 수 없다. `s5_publish.py list`에도 네 파일이 없다("registration (published before preflight)" 한 줄뿐).
- **m2. 프로브 fetch 출력.** `PROBE P1: PASS … (report sha256 9c8af31e…)`는 `operator/probe/P1_report.json`의 값이다. 공개할 `publish/probe_P1.json`은 1fbf9498…이다. "PUBLISH NOW" 줄이 없어 운영자가 출력값과 공개본을 비교할 수 없다.
- **m3. (Nit)** `s5_publish.py readback`이 기록만 하는 `shots_PRE.sha256`에도 "referee steps take: --public-file …"을 출력한다.
- **m4. (Nit)** 체크리스트 §3 `s4a_layout.py --snapshot $WS/operator/calib_${BK}_<UTC>.json`의 `<UTC>`는 `s2_backend.py` 출력에서 읽으면 된다. 추측은 필요 없었다.
- **m5.** 예행연습은 종료 코드만 본다. 관문 STOP(exit 0)을 실패로 보지 않고, 하위 단계 실패 뒤 처리되지 않은 예외로 끝난다(B4).

## 4. 추측, 다른 곳 보기, 코드 작성 (초보 운영자 기준의 이탈 목록)

| # | 어디서 | 무엇을 | 왜 |
|--:|:--|:--|:--|
| 1 | `REG`, 동결 sha256 | 작업 지시의 freeze 요약 값 사용 | 안내서에 없음 (M2) |
| 2 | §1.1 | venv 설치 생략, 연구 venv 사용 | 내려받기 금지, 캐시 없음 (M3) |
| 3 | 스텁 | 스텁 복사, `control.json` 작성, 임시 venv + `.pth`, 스텁 `__init__.py` 일부 읽음 | 안내서에 방법 없음 (M1) |
| 4 | §1.4 | `--rehearsal` 플래그(`--help`에서 찾음) | 비예행연습 작업 공간은 스텁 거부 |
| 5 | §0.4 | 공개·내려받기를 로컬 복사로 모의, INST 공개본 읽는 위치 `$SCR/pubsim_readback/` | 공개 금지; INST 공개 위치 없음 (m1) |
| 6 | B3 원인 | 출력 기록(`gate_A.json`, `job_A.json`, events), `grep EXPORT_FIDELITY_NOT_CHECKED`, 고정 `referee_v42.py` 150–200행, 등록 grep | 진단만. 계속 진행에 쓰지 않음 |
| 7 | 심판 기록 | `referee_sealed/referee_gate_A.json`을 키·대응 필드를 걸러 요약 | B3 진단. 봉인 대응표는 열지 않음 |
| 8 | B2 | 등록된 누설 시험 `t_sigma_leak_enum.py` 실행(봉인 대응표는 그 코드만 읽음), 결과 JSON은 0700 봉인 디렉터리, 끝에 삭제 | 블라인드 확인 |
| 9 | M4 | `-X pycache_prefix` 시도(실패), 저장소에 생긴 .pyc 3개 삭제, 임시 사본으로 재현 | 저장소 보호 |
| 10 | §5 보조 | 등록이 고정한 `integrate/chain/guide`의 §1.2 (a) 실행 | B1–B4가 사본 문제인지 구분 |

빌더의 RESULTS 파일은 읽지 않았다. 코드 주석으로 모호함을 풀지 않았다(위 6, 8은 실패 원인 진단).

## 5. 보조 확인 — 등록이 고정한 안내서의 예행연습 (범위 밖)

B1–B4가 "사본 문제"인지 가리려고 `integrate/chain/guide/OPERATOR_GUIDE_KO.md` §1.2 (a)의 두 명령을 같은 방식(연구 venv, `-I -B`, 저장소 밖)으로 한 번 돌렸다. 이 결과는 초보 운영자 절차의 일부가 아니다.

| 항목 | 결과 |
|:--|:--|
| 재블라인드 (v2, `integrate/chain/secrets/reblind_v4x.py`) | rc 0, 도구 자체 누설 검사 `n_unkeyed_sigma_dependent 0` |
| 누설 회귀 시험 (같은 `t_sigma_leak_enum.py`) | 7,257,600개 열거, 일치 0, `sigma_recoverable false`(18.4 s) |
| happy | 58단계 모두 정상, refetch → 관문 RUN_B/SUBMIT, 결과 success(정답 10, 거짓 0, p = 1/10!) |
| branches | **32/35**, 실패 B10 `P1_usage_never_reported`, B15 `prejob_usage_never_DNS`, B25 `UA_unreported_counted_cap_plus_tol` |
| 전체 | `"ok": false`, rc 1, 349.7 s |

- freeze 요약의 ISSUE(32/35, B10·B15·B25)와 같다. 즉 freeze 요약이 말한 안내서는 `integrate/chain/guide`이고, 작업 지시가 준 `package/guide`가 아니다.
- 세 실패의 출력은 모두 "사용량을 아직 기다림"이다: B10 `PROBE P1: waiting for the usage report (read 3/30) … no decision yet`(exit 4, 기대 1), B25 `job A's usage is not final yet`(exit 1, 기대 0). 등록 `usage.max_reads`는 30이다. 분기 시험이 3번 읽은 뒤 결정을 기대하는 것으로 보인다(관찰만, 코드는 읽지 않음; 판정 경로 결함인지 시험 기대값 결함인지는 미확인).
- 이 보조 실행은 고정 안내서의 경로 A 수동 단계, 비예행연습 분기, M3·M4·m1 같은 안내서 문구 문제를 시험하지 않았다. 고정 안내서도 §2 `derive_check`와 §1.4 이후 명령을 `-B` 없이 적는다(같은 .pyc 문제 가능; 이 파트에서 실행으로 확인하지 않음).

## 6. 보호 트리, 정리, 등록 해시

- 등록 sha256: 시작 `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3`(2026-12-07T16:20:53Z), 끝 `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3`(16:38:23Z). 같다.
- 저장소 파일 목록(`research/r6_m4_redesign` 전체 sha256, 시작 6,678개 / 끝 6,997개): 끝 목록과 시작 목록의 차이는 `verification/v_h7plus/`(다른 세션이 동시에 씀, 차이 줄 325개)와 이 디렉터리(`verification/v_eval5_parts/REHEARSE/`)뿐이다. w8–w14, kf_gap, 이전 검증 디렉터리의 파일 내용은 시작과 같다.
- 단, 중간에 내가 저장소에 .pyc 3개를 썼고(M4) 지웠다. 그래서 `w14_campaign_v4_2/package/secrets/`, `package/guide/ref/`의 디렉터리 mtime은 바뀌었다. 지운 파일의 sha256은 `evidence.json`의 `pyc_written_then_removed`에 있다.
- 삭제한 것(모두 세션 임시 영역): 하드웨어 경로 재블라인드 인스턴스(`r6_instance_20261208`, 봉인 3파일), 그 모의 오프라인 백업, 예행연습 `$RH`(인스턴스 포함), 보조 확인 디렉터리(v2 인스턴스 포함), 누설 시험 출력(복구된 대응을 담은 봉인 디렉터리), 수동 작업 공간 `$WS`, 스텁 사본과 임시 venv, 모의 공개 사본. 남긴 것: 명령 로그, 파일 목록, 출력 요약(`evidence.json`, ID–키 쌍 없음).
- ID → 키 대응은 봉인 디렉터리 밖에 쓰지 않았다. 봉인 대응표는 예행연습·심판·누설 시험 코드만 읽었다. 내가 직접 읽은 심판 쪽 파일은 `referee_gate_A.json` 하나이고, 키·대응 필드를 걸러 요약했다.
- 안전 분류기가 거부한 도구 호출: 0. `THEOREM_v4_1.md`는 쓰지 않았다. IBM 제출, 자격 증명, 계정 호출, 네트워크 내려받기, git: 없음.

## 7. 한계

- 실제 qiskit-ibm-runtime 0.51.0과 실제 IBM 동작은 시험하지 않았다(스텁, Aer). 스텁 결과는 하드웨어 성공을 뜻하지 않는다.
- 경로 A의 사전 점검 이후 단계는 예행연습 작업 공간(`--rehearsal`)에서 돌았다. 실제 작업 공간에서만 다른 분기가 있다면 보지 못했다.
- `MILESTONE_H.md`와 빌더 RESULTS는 초보 운영자 조건 때문에 읽지 않았다.
- 별도 분석자(U-4)와 선택지 2(공개 저장소)는 시험하지 않았다.
- llm-wiki와 Hindsight는 쓰지 않았다(사용 불가 안내).

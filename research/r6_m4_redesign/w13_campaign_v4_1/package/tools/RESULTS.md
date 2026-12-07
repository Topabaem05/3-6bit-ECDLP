> **w13 사본 주의 (2026-12-07):** 이 문서는 w12 `w12_hw_package/tools/`의 실행 기록을 그대로 복사한 것이다. w13 PART fixes가 고친 점과 고친 사본으로 다시 실행한 결과는 패키지 `../RESULTS.md`에 있다. 아래 수치·경로는 w12 당시 값이다.

# w12 하드웨어 패키지 — PART tools: 검증자 지적을 닫은 분석자·운영자·심판 도구

- 작성일: 2026-12-07 · 디렉터리 `research/r6_m4_redesign/w12_hw_package/tools/` · 작성: Claude 에이전트(같은 모델, 사람 검토 없음)
- **시뮬레이션만 했다.** IBM에는 아무것도 제출하지 않았다. 자격 증명을 쓰지 않았다. qiskit-ibm-runtime을 설치하지 않았고 import하지 않는다. git을 실행하지 않았다.
- 지식 저장소: llm-wiki CLI가 없고(`.venv` 없음) Hindsight 끝점은 연결 거부였다. 저장소 파일만 근거로 썼다.
- w8–w11과 `verification/`은 읽기만 했다. 동결 등록 rev 1(`campaign_v4.json` sha256 `6763d569…1d1a`)과 그 고정값 20개가 작업 끝에도 디스크에서 같다(`results.json` `frozen_registration`).
- 파일 ID와 키를 잇는 정보는 이 디렉터리에 없다. 시험용 합성 봉인 지도는 임시 `referee_sealed/`에만 만들고 시험이 끝나면 지웠다. 출력은 집계값뿐이다. 실제 등록 ID 13개가 이 디렉터리의 어떤 파일에도 없음을 자동 검사했다.

## 0. 요약

| 항목 | 내용 | 결과 |
|:--|:--|:--|
| (1) 등록 sha256 의무화 | 내보내기·분석 실행기·심판·예산 모든 진입점이 sha256(명시 또는 고정 파일) 없이는 거부, 불일치면 거부 | `t1` 통과. CLI 반환값: 없음 2, 틀림 2, 디스크 변조 2, 고정 파일 0. 실제 rev 1 등록은 공개된 `campaign_v4.sha256`으로 수락 |
| (2) 심판의 입력 해시 대조 | decode 입력 해시(샷 파일, 등록, prereg, 분석자 패키지)를 등록·운영자 manifest·공개 commitment와 대조. **봉인 지도를 열기 전에** | `t2` 변조 25종 모두 거부(봉인 지도 경로가 없어도 거부 → 열기 전 판정). 같은 입력에서 동결 심판은 17종 중 15종을 받아들였고 그중 2종은 거짓 인증을 보고 |
| (3) export 메타데이터 의무 | `require_metadata_id=True` 기본, 메타데이터 없음·짝 바뀜·중복·개수 다름 거부. 거부하면 샷 파일이 남지 않음 | `t3` 거부 9/9. 메타데이터 없이 짝이 바뀐 캠페인: 동결 기본값 20/20 거짓 인증, 강화 20/20 내보내기 거부 |
| (4) 다음 job 상한 | U_A > cap_A + 5 s이면 B 미제출. cap_B = min(등록 cap, 동결 이동 cap, ⌈1.5 × 예측⌉, ⌊480 − 측정 사용량 − 5⌋) | `t4` 격자 801점에서 독립 재계산과 불일치 0. 멈춤은 U_A ≥ 138.25 s(초과 분기)에서만. 제출되는 경우 최악 합 474 s ≤ 475 s |
| (5) 실행 전 허용 목록 검사 | 분석자 디렉터리의 모든 파일을 실행 **전에** 해시하고, 확인한 바이트만 별도 디렉터리에서 실행 | `t5` 변조 18종 모두 거부, 심어 둔 코드 실행 0회. 대조: 동결 자기 검사 경로는 변조 코드를 먼저 실행함 |
| (6) 개정 훅 | `amendment` 블록(프레임 F-C, KF 샷 추가, 예산 매개변수). 없으면 동작 변화 없음 | Aer 프레임 F = 2 끝에서 끝까지 통과, 예산 매개변수 덮어쓰기 `t4(g)` 통과. **전용 단위 시험 파일은 쓰지 못함(§7-1)** |
| 동등성(법칙 수준) | 같은 결과를 동결 사슬·강화 사슬에 넣음, 데이터 오류 12종 × 설정 3종 | `t7` 216/216 캠페인 결정 같음, 샷 파일·commitment 같음, 강화 거부 0 |
| 끝에서 끝까지(Aer SamplerV2) | export → analyst → referee, 정직 데이터 + 변조 16종 | `t8` 무잡음·잡음 모두: 결정 같음, 샷·decode 파일 바이트 동일, success 10/10, 변조 16/16 거부. 프레임 F = 2: success, 프레임 일치 10/10 |

## 1. 설계: 결정 코드는 그대로, 강화는 거부만 더한다

- 동결 rev 1 도구 9개(analyst.py, rule_s_v3.py, prereg, export_shots.py, referee.py, circuit_audit.py, budget.py, leakscan.py, referee_v4.py)를 `frozen/` 아래에 **바이트 그대로** 복사했다(`PROVENANCE.json`: 원본 sha256 = 복사본 sha256 = rev 1 고정값, 9/9).
- 강화 도구는 이 복사본을 **고정 등록의 고정값과 해시를 대조한 뒤, 해시한 바이트만** 실행한다(`common/pinning.load_frozen`). 판정 논리는 새로 쓰지 않았다. 강화 코드가 하는 일은 (a) 입력이 맞지 않으면 거부, (b) 무효 job의 표적 행을 등록 결과표대로 NOT_ANALYZED로 적기(원래 값은 `raw_outcome`), (c) 선택적 개정 훅이다.
- 그래서 정직한 데이터에서는 동결 도구와 결정이 같고(§4, §5), 거부는 인증을 막기만 하므로 THEOREM_v4 명제 2의 단조성 논리로 키당 상한(9.0e-7)이 바뀌지 않는다. 개정 훅의 F-C 규칙도 막기만 한다(THEOREM_FRAME 정리 7F, 이 문서는 그 증명을 다시 하지 않았다).
- 분석자 패키지(analyst.py, rule_s_v3.py, prereg, analyst_view)는 rev 1 고정값 그대로다. 따라서 분석자 쪽 등록 고정값은 바꿀 필요가 없다. 다만 rev 1의 `operator_procedure`는 w10/w11 경로의 도구를 이름으로 적고 있으므로, 이 강화 도구로 실행하려면 **절차 개정(rev 2, 절차만)** 으로 등록해야 한다. 제안 고정값과 절차 문장은 `TOOLS_MANIFEST.json`에 있다(제안일 뿐 등록이 아니다).

### 파일

| 파일 | 역할 |
|:--|:--|
| `common/pinning.py` | sha256 의무 확인(`resolve_expected_sha256`, `load_campaign` → `PinnedCampaign`, `require_pinned`), 고정 코드 적재(`load_module_pinned`, `load_frozen`). 표준 라이브러리만 |
| `common/commitment.py` | 분석자 commitment 공식의 재계산(실행기와 심판이 공유) |
| `common/amendment.py` | 개정 훅: `amendment_config`, 등록 단계용 `apply_amendment`(초안만 만듦), 프레임 도우미 `draw_frames`·`seal_frames`·`frame_report` |
| `operator/export_hw.py` | `prepare_pubs`, `export_shots`(메타데이터 의무, 임시 파일 → 검사 뒤 이동, 덮어쓰기 거부), 운영자 manifest(`record_export`, `record_usage`), `inspect_result`(자기 계정 결과 점검용) |
| `preflight/run_analyst.py` | 실행 전 허용 목록 검사 + 검사한 바이트를 새 비공개 디렉터리에 써서 `python -I -B`로 실행 + 실행 뒤 확인 + 전부 아니면 무출력 |
| `referee/referee_hw.py` | 입력 해시 대조 → (통과하면) 봉인 지도 열기 → 동결 referee_v4 실행 → 행 표기·개정 훅. CLI는 `referee_sealed/` 아래에만 쓴다 |
| `budget/budget_hw.py` | 동결 예산 표, 새 `next_job_cap`, `next_job_cap_from_manifest`, `usage_window_check` |
| `frozen/…` | rev 1 고정 도구 바이트 복사본 9개 |
| `tests/hwlib.py`, `tests/t1…t5, t7, t8` | 시험. 합성 캠페인은 rev 1 등록을 틀로 삼아(같은 job 구조·샷·cap·규칙) 새 문자 ID와 합성 봉인 지도로 만든다 |
| `s9_results.py` | `results.json`, `PROVENANCE.json`, `TOOLS_MANIFEST.json` 생성, 등록 무결성·ID 위생 검사 |

## 2. 항목별 내용과 결과

### (1) 등록 sha256 의무화 — `t1_pinning`

- 모든 진입점이 `PinnedCampaign`만 받는다. 등록 파일은 한 번만 읽고, 그 바이트를 해시하고, 같은 바이트를 파싱한다. 불러온 뒤 메모리에서 바꾸면 거부한다. CLI는 `--campaign-sha256 HEX` 또는 `--campaign-sha256-file PATH`(shasum 형식) 중 하나가 반드시 있어야 하고, 둘 다 주면 같아야 한다.
- 결과: 기본 요소 14/14(없음·형식 오류·틀림·공백 변조·빈 파일·두 출처 불일치·일반 dict·메모리 수정 거부, 대문자·고정 파일 수락). 진입점: export(일반 dict, 메모리 수정, 내보내기 도중 디스크 변경 → 거부, 샷 파일 안 남음), 실행기(없음·틀림 거부, 거부 뒤 출력 없음), 심판 CLI(없음 2, 틀림 2, 변조 파일 2, 고정 파일 0, `referee_sealed/` 밖 출력 3), 예산 CLI(2, 2, 2, 0).
- 실제 rev 1 등록(읽기만): 공개 `campaign_v4.sha256`으로 수락, 다른 sha 거부, 예산 표가 동결 budget.py와 같음, 동결 분석자 패키지 + 실제 analyst_view + 실제 허용 목록이 `run_analyst --check-only`를 통과(반환 0), 허용 목록에 없는 파일 하나를 넣으면 거부.
- 대조: 동결 analyst는 sha 없이 부르면(샷 파일에도 등록 sha가 없을 때) 순서 가드 상수 z를 80으로 바꾼 등록을 받아들인다(H6 지적 T5c 재현). sha를 주면 거부한다.

### (2) 심판의 입력 해시 대조 — `t2_referee_inputs`

- 봉인 지도를 열기 **전에** 확인: decode의 `inputs`(campaign, prereg, rule, analyst, analyst_view sha256) = 등록; decode의 샷 파일 sha256 = 심판이 읽은 샷 파일 = 운영자 manifest; 샷 파일이 이 등록·job의 것이고, 모든 PUB의 메타데이터 ID가 확인됐고, PUB별 cells sha256이 다시 계산해도 맞고, PUB 순서 = 등록 = manifest; exporter가 고정된 것; decode commitment가 다시 계산되고 **공개된** commitment와 같음; 분석한 job = 내보낸 job(선택 보고 금지); 선택적으로 실행기 기록(허용 목록 sha256, 실행한 패키지 해시)과 일치; 등록 내부 고정값끼리 일치.
- 결과: 변조 25종(R01–R25) 모두 기대한 문제 코드로 거부. 봉인 지도 경로를 없는 경로로 줘도 25종 모두 같은 거부가 나고, 정직한 입력만 봉인 지도까지 간다(FileNotFoundError) → 대조가 봉인 지도보다 먼저다.
- 같은 입력에서 동결 referee_v4: 판정을 낼 수 있는 17종 중 15종을 받아들였다(success 13, **failure-false-certification 2**: decode 표의 cert_key를 바꾼 R14·R15). 나머지 2종은 no-conclusion.
- 무효 Job B의 표기: B에서만 카나리아 실패, B에서만 복제 KAT 미인증(엄격 규칙) 두 경우 모두 결정이 동결과 같고(INVALID, no-conclusion, 보고 거짓 인증 0), 표적 행은 전부 NOT_ANALYZED, `raw_outcome` = 동결 행.

### (3) export 메타데이터 의무 — `t3_export`

- Aer 장난감 동적 회로(반복 측정, if_else 피드포워드): 모든 샷에서 ca = cb(행 단위 결합), Aer 행 순서 유지, 동결 exporter의 파일과 바이트 동일, manifest에 샷 파일 sha256 기록, `inspect_result`가 메타데이터 반환을 확인(메타데이터를 지우면 False).
- 거부 9/9, 모두 샷 파일·임시 파일 없음: 메타데이터 없음(기본), PUB 하나만 메타데이터 없음, 짝 바뀜, 중복 ID, PUB 개수 다름, 등록 순서 아님, manifest 경로 없음, 기존 샷 파일 덮어쓰기, 같은 job 두 번째 내보내기(manifest 바뀌지 않음). 동결 기본값은 앞의 두 경우를 받아들인다.
- `require_metadata_id=False`를 명시하면 내보내기는 되지만 manifest에 표시되고, 실행기와 심판이 모두 `SHOT_FILE_METADATA_ID_NOT_VERIFIED`로 거부한다.
- 법칙 수준 캠페인(K-median), 표적 결과의 짝이 바뀌고 메타데이터도 없음: 동결 기본 사슬 20/20 failure-false-certification, 강화 사슬 20/20 job A 내보내기에서 거부.

### (4) 다음 job 상한 — `t4_budget`

규칙(`budget_hw.next_job_cap`):

1. 측정한 job이 제출 cap + 허용치(등록 `rolling_cap.margin_s` = 5 s)를 넘었으면 다음 job을 내지 않는다(`CAP_NOT_HONOURED`).
2. cap_next = min(등록 cap, 동결 이동 cap, ⌈1.5 × 예측⌉, ⌊480 − 측정 사용량 − 5 − 뒤 job의 최악 cap 합⌋).
3. 예측(중간값 부등식): R5 모형족에서 사용량은 job당 고정비, PUB당 고정비, 샷 수, 샷 × 회로 길이(기준·비관 길이)의 음이 아닌 결합이다. 따라서 U_B / U_A는 성분 비의 최솟값과 최댓값 사이에 있다. rev 1에서 성분 비는 1.0, 2.43, 2.55, 3.69, 3.47이다. 예측 = 최댓값 × U_A(상한), 바닥값 = B의 R5 기준 job당 비용 35.3 s(0이나 늦게 보고된 사용량 대비).
4. cap_next < 확실 사용량(최솟값 × U_A, 어떤 비용 구조에서도 잘림) 또는 < 1 s이면 멈춤. 중앙 예측(R5 비관 PUB마다) 아래면 경고만 한다.
5. 첫 job(측정 없음)에서는 예측이 등록 cap을 낮추지 않는다(A는 133 s 그대로).

결과(실제 rev 1 등록):

| 확인 | 값 |
|:--|:--|
| 동결 예산 표(경로·cap 합·예상 비용·손익분기) | 동결 budget.py와 같음 |
| U_A 0–200 s, 0.25 s 간격 801점, 독립 재계산과 불일치 | 0 |
| 새 cap이 동결 이동 cap 또는 등록 cap보다 큰 점 | 0 |
| 멈춤 | U_A ≥ 138.25 s의 248점, 모두 `CAP_NOT_HONOURED:A`(다른 이유의 멈춤 0) |
| 제출되는 점의 최악 U_A + cap_B | 474 s ≤ 475 s(480 − 5) |
| 예: U_A = 30 s | 예측 110.7 s → cap_B 167 s(동결 규칙이면 336 s) |
| 예: U_A = 60.24 s(A의 비관 PUB마다 예상) | cap_B 334 s |
| 제출 cap을 100 s로 낮춘 A, U_A = 106 s | 멈춤. 104 s면 초과 아님 |
| 검증 | 측정 job이 등록 경로 접두사가 아니면, 음수·NaN이면 거부 |
| manifest 경로(`record_usage` → `next_job_cap_from_manifest`) | 직접 계산과 같음 |
| 설정: 개정 `budget` 블록(배수 2.0, 예비 8 s) | 반영됨. 블록 없으면 1.5 / 5 s / 5 s |
| 사용 창(A 전 남은 사용량 ≥ cap 합 469 + 10 s) | 479 s 통과, 478 s 거부 |

- 새 규칙은 동결 이동 cap보다 항상 작거나 같다. 그러므로 rev 1의 예산 진술(모든 경로 cap 합 ≤ 480 s)은 그대로다. 대가로 B의 cap이 측정값에 맞춰 낮아지므로(예: U_A = 30 s이면 167 s), A와 B의 샷당 비용이 크게 다르면 B가 잘려 결론 없음으로 끝날 수 있다. 예산은 넘지 않는다.

### (5) 실행 전 허용 목록 검사 — `t5_preflight`

- `preflight/run_analyst.py`가 분석자 코드보다 먼저 돈다: 디렉터리에 일반 파일만(심볼릭 링크·하위 디렉터리·숨은 파일 거부), 허용 목록에 있는 파일만, 허용 목록 sha256 = 등록, 고정 구성원 sha256 = 허용 목록 = 등록 고정값, 등록 파일 = 기대 sha256, 샷 파일 = manifest·이 등록·확인된 메타데이터·등록 PUB 순서. 확인한 바이트를 새 비공개(0700) 디렉터리에 쓰고, 그 바이트만 `python -I -B`, 최소 환경 변수로 실행한다. 실행 안에서도 analyst.py를 다시 해시한 뒤 실행하고, 감사 훅으로 연 파일을 기록한다. 실행 뒤 입력 불변, decode 입력 해시, commitment 재계산을 확인하고, 모두 맞을 때만 decode, `commitments.json`(공개용), `preflight_record.json`을 한꺼번에 쓴다.
- 결과: decode가 동결 analyst 직접 실행과 바이트 동일(A, B). 감사: 열기 120회, 허용 범위 밖 0, 읽은 실행 디렉터리 파일 = 허용 목록 7개.
- 거부 18종, 심어 둔 코드 실행 0회, 출력 0: json.py·numpy.py·sitecustomize.py 심기, analyst.py에 코드 덧붙이기, rule 바꾸기, prereg·analyst_view 바꾸기, 심볼릭 링크, `__pycache__` 디렉터리, 숨은 파일, 등록되지 않은 job 이름의 샷 파일, manifest 뒤에 바뀐 샷 파일, 다른 등록의 샷 파일, 메타데이터 미확인 샷 파일, 등록 파일 변경, 패키지 파일 누락, 기존 출력, 허용 목록 변경.
- 대조: 덧붙인 analyst.py를 직접 import하면(동결 자기 검사 경로) 심어 둔 코드가 **먼저 실행되고** 그 뒤에 자기 검사가 거부한다(H6 지적 2).
- 전부 아니면 무출력: 두 번째 job에서 분석이 실패하면 첫 job의 decode도 공개하지 않는다(H6 지적 3).

### (6) 개정 훅

- 등록 파일의 선택적 최상위 블록 `amendment`(형식 `r6-campaign-v4-amendment/1`). 없음·null·{}·비활성이면 `amendment_config()`가 None이고 강화 도구는 훅 없이 동작한다.
  - `frames`(F-C, `kf_gap/mitigation/THEOREM_FRAME.md` §0.1): 프레임 PUB은 분석자에게 보이는 모든 파일에서 역할 `target`이다(동결 분석자가 그대로 분석하고, 어느 PUB가 어느 표적의 프레임인지 모른다). 봉인 지도만 `{"role": "frame", "target", "c", "key" = c·d mod 11}`로 잇는다. 심판은 동결 PUB별 판정 위에서, 모든 프레임이 인증하고 ℓ_f = c_f·ℓ_1이면 ℓ_1을 보고하고, `frame_alarm`이면 한 표적의 두 인증 프레임이 어긋날 때 Job B를 무효로 한다(막기만 함). 봉인 지도의 프레임 연결이 맞지 않으면 거부한다.
  - `kf`(`shots_by_job`, `extra_pubs`)와 `frames`는 **등록 단계**에서 `apply_amendment()`가 명시적 job 목록으로 펼친다(분석자·exporter·예산은 보통 PUB 목록만 읽는다). cap은 rev 1의 cap 규칙(c* 공통, 안전 여유 10 s)으로 다시 계산하고 하드 예산을 확인한다. 결과는 초안이며 등록이 아니다(회로 컴파일, 봉인, 고정값 갱신, 동결은 등록 단계의 일).
  - `budget`(`forecast_factor`, `reserve_s`, `overrun_tolerance_s`): `next_job_cap`의 매개변수.
- 확인한 것: Aer 끝에서 끝까지 프레임 F = 2(§4): 게이트·유효성 경로 같음, 프레임 포함 20개 PUB의 동결 판정이 강화 심판 안에서 그대로, F-C 보고 success 10/10, 일치 10/10, 프레임 경보 0. 예산 매개변수 덮어쓰기와 예산만 바꾸는 개정에서 cap 불변(`t4(g)`). 훅이 없는 모든 시험(t1–t5, t7, t8 무잡음·잡음)에서 결정이 동결과 같음.
- **확인하지 못한 것**: §7-1.

## 3. 동등성 — `t7_equivalence` (법칙 수준, 동결 사슬과 강화 사슬에 같은 결과)

| 데이터 오류(변조 아님) | 결과(3개 설정 × 6회, 두 사슬 같음) |
|:--|:--|
| none | success 18 |
| rows_sorted, transpose, one_register_reversed, gq_swap, truncated, kf_dependent, huge_readout | 각각 no-conclusion 18 |
| kat_uniform_Bonly, huge_readout_Bonly, transpose_Bonly | 각각 no-conclusion 18 |
| wrong_key_compile(표적 하나가 다른 키로 컴파일, 감사 없음) | failure-false-certification 18 — 두 사슬 같음. 데이터로 막을 수 없는 알려진 경우이며, 제출 전 납품 감사가 막는다(H8 §8-2) |

- 216/216 캠페인에서 결정 서명(결과, 게이트·유효성과 이유, 표적별 결과) 같음, 샷 파일 216/216 같음, commitment 216/216 같음, 강화 쪽 거부 0.

## 4. 끝에서 끝까지 — `t8_e2e_aer` (qiskit-aer 0.18.4 SamplerV2)

- 합성 캠페인: rev 1 등록을 틀로(Job A: KAT 2 + KF + CALA–D, Job B: 표적 10 + KAT 복제 + KF + CALA–D, 같은 샷·cap·규칙), 새 문자 ID, 임시 봉인 지도. 회로: 표적·KAT(·프레임) = 그 키의 W4 H-direct QASM3, KF = 납품 KF 회로(키 없음), CALA–D = 등록 회로. 등록 job마다 `sampler.run()` 한 번.
- 정직한 데이터:

| 모드 | Aer 시간(A / B) | 결과 | 동결과 비교 |
|:--|:--|:--|:--|
| 무잡음 | 20 s / 110 s | success, 정답 10/10, 거짓 0 | 결정 같음, 샷 파일 A·B 바이트 동일, decode A·B 바이트 동일 |
| 잡음(CZ 탈분극 3e-3, 1큐비트 3e-4, 판독 1.2 %) | 122 s / 413 s | success, 정답 10/10, 거짓 0, KAT 4/4 인증, KF 경보 0 | 결정 같음, 샷 파일 A·B 바이트 동일, decode A·B 바이트 동일, 변조 16/16 거부 |
| 프레임 F = 2(무잡음) | 21 s / 175 s(PUB 27개) | success, F-C 일치 10/10 | 경로 같음, PUB별 판정 20개 같음, 샷·decode 바이트 동일 |

- 변조(무잡음 결과에서; 잡음 모드도 같은 시험을 다시 돌림):

| # | 변조 | 강화 | 동결(대조) |
|:--|:--|:--|:--|
| T01 | 등록 sha 없음(API 4곳, CLI 3개) | 모두 거부, CLI 2 | — |
| T02 | 틀린 sha | 거부, CLI 2; 고정 파일로는 0 | — |
| T03 | 공개 뒤 등록 파일 변조(z 8 → 80) | 등록 적재에서 거부 | success로 끝까지 진행 |
| T04 | 결과에 회로 메타데이터 없음 | job A 내보내기 거부 | 기본값 success, 등록 플래그(True)면 거부 |
| T05 | 표적 결과 짝 바뀜, 메타데이터 있음 / 없음 | 둘 다 거부 | 있음: 거부 / 없음: **failure-false-certification(거짓 2)** |
| T06 | 내보낸 뒤 샷 셀 1개 변경(PUB sha 갱신) | 실행기 거부(manifest 불일치) | 분석자 수락 |
| T07 | 분석자 디렉터리에 json.py 심기 | 실행 전 거부, 심은 코드 실행 0 | — |
| T08 | analyst.py에 코드 덧붙이기 | 실행 전 거부, 실행 0 | — |
| T09 | commitment 뒤 decode 변조(파일 안 commitment 다시 계산) | 거부(공개 commitment 불일치) | **failure-false-certification(거짓 1)** |
| T10 | 등록 sha 없이 바뀐 등록으로 만든 decode(샷 파일에 등록 sha 없음) | 거부 | success |
| T11 | manifest 변조 | 거부 | — |
| T12 | decode B 숨김(선택 보고) | 거부 | no-conclusion |
| T13 | 샷 파일 job 바꿔치기 | 거부 | — |
| T14 | U_A = 139 s(> 133 + 5) / 137 s / 30 s / 제출 cap 100에 106 s | 멈춤 / 제출(cap 336) / 제출(cap 167, 최악 합 197 s) / 멈춤 | — |
| T15 | 다른 허용 목록의 실행기 기록 | 거부 | — |
| T16 | 다른 등록의 commitment 파일 | 거부 | — |
| T00 | 정직한 입력 다시 | 수락 success | — |

## 5. 등록과 다시 확인할 것

- 이 도구로 하드웨어를 돌리려면 rev 1의 `operator_procedure`를 바꾸는 **절차 개정**이 필요하다(도구 경로, sha256 의무 인자, manifest, 실행기, commitment 공개, 새 이동 cap 규칙). 판정 코드의 바이트와 분석자 패키지 고정값은 바뀌지 않는다. 검증 보고서 §4-1의 재확인 목록에 맞춰 보면: H2(새 고정값과 누설 검사), H4(이동 cap 규칙 — 새 규칙은 동결 cap 이하이므로 상한 진술은 그대로), H6(실행기를 통한 폐포 — 분석자 코드는 그대로), H8(도구 시험)을 다시 확인해야 하고, H3·H5는 판정 코드가 같으므로 정적 확인이면 된다고 본다(해석, 검증자가 판단할 일).
- 제안 고정값: `TOOLS_MANIFEST.json` `proposed_pins`(w12 강화 파일 7개). 개정 훅을 실제로 쓰면(v4.1) 등록 파일이 바뀌므로 위 목록 전체와 THEOREM_FRAME의 검토가 필요하다.

## 6. 하드웨어 실행 전에 사용자가 확인할 것 (이 작업은 IBM에 연결하지 않았다)

1. **IBM Runtime이 `circuit_metadata`를 돌려주는가.** 강화 export는 메타데이터가 없으면 모든 job을 거부한다. 캠페인 전에 자기 계정에서 작은 결과 하나로 `export_hw.inspect_result(result, ids)`를 실행해 `export_would_accept_pairing`이 True인지 보라. False이면 이 도구로는 캠페인을 진행할 수 없다(결론 없음으로 끝남). 그때는 짝 확인의 다른 방법을 등록해야 한다.
2. BitArray 행 순서, `max_execution_time` 최솟값·반올림·준수, 사용량 보고의 지연(이동 cap이 측정 사용량을 쓴다). 사용량이 늦게 보고되면 바닥값(35.3 s)이 cap을 정한다.
3. 제출 전 납품 감사(트랜스파일한 ISA 회로)는 이 도구들에 묶여 있지 않다. 운영 절차대로 따로 해야 한다(`wrong_key_compile`은 데이터로 막을 수 없음, §3).

## 7. 한계와 열린 문제

1. **개정 훅 전용 단위 시험을 쓰지 못했다.** 계획한 `tests/t6_amendment.py`(훅 없음·null·{}·비활성 변형의 결정 동일, 실제 rev 1 틀에 대한 `apply_amendment` 보고, F-C 단위 사례, 키 무관 라벨 상수 장치에서 FRAME_ALARM, KF 샷 추가 캠페인, 봉인 프레임 지도 불일치 거부, 스키마 오류)를 쓰는 도중 파일 쓰기가 안전 분류기에 의해 중단됐고, 그 내용을 다시 만들지 않았다. 따라서 F-C 규칙의 **부정 경로**(프레임 불일치·경보·무효)와 `apply_amendment`의 KF 추가, 봉인 지도 검사는 실행 시험이 없다. 긍정 경로(Aer 프레임 success)와 예산 매개변수만 시험했다. 개정 훅을 쓰기 전에 이 시험이 필요하다.
2. 새 이동 cap 규칙(예측 배수 1.5, 중간값 상한)은 rev 1 문장에 없는 새 규칙이다. cap을 낮추기만 하므로 예산 안전은 그대로지만, B가 잘릴 가능성은 동결 규칙보다 크다. 등록 개정에서 채택 여부를 정해야 한다.
3. 실행기의 감사 훅은 C 확장 내부의 파일 접근을 보지 못한다. H6처럼 sandbox-exec로 막지는 않았다.
4. 심판이 받는 운영자 manifest는 운영자의 진술이다. 운영자와 분석자가 함께 위조하면(샷 파일, manifest, decode, commitment를 모두 맞추면) 이 대조로는 잡을 수 없다. 공개된 등록 sha256과 commitment를 제3자에게 먼저 맡기는 것이 신뢰의 뿌리다.
5. 기계 부하(부하 평균 약 200)로 Aer 시간이 늘었다. 결과에는 영향이 없다.
6. (사소, 코드 그대로 둠) `referee_hw.campaign_referee`의 설명문은 샷 파일을 dict로도 줄 수 있다고 적지만, 샷 파일 sha256을 계산해야 하므로 경로나 바이트만 된다. dict를 주면 RefereeInputError가 아니라 TypeError로 끝난다(판정은 나오지 않음). 모든 시험이 지금 파일 해시로 돌았으므로 고치지 않았다. 다음 개정에서 설명문과 예외 처리를 고칠 것.

## 8. 재현

```sh
cd research/r6_m4_redesign/w12_hw_package/tools
sh commands.sh        # 시험 전부(잡음 Aer 포함 약 30분) + s9_results.py
```

개별 명령은 `commands.sh`에 있다. 출력: `out/t*.json`(집계), `logs/`, `results.json`, `PROVENANCE.json`, `TOOLS_MANIFEST.json`.

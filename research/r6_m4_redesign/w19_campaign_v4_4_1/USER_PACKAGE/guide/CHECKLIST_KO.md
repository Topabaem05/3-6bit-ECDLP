# 체크리스트 — 캠페인 v4.4 하드웨어 실행 (한 장)

상세: `OPERATOR_GUIDE_KO.md`(괄호 안 § 번호). 사용자 패키지는 `w19_campaign_v4_4_1/USER_PACKAGE/` **하나뿐**(45파일)이다(`w17_campaign_v4_3_2/USER_PACKAGE/`, `w16_campaign_v4_3_1/USER_PACKAGE/`, `w15_campaign_v4_3/USER_PACKAGE/`, `w14_campaign_v4_2/package/`, `integrate/chain/`은 쓰지 않는다, 부록 D). 모든 파이썬 명령은 `r6py`로 하며, 18개 CLI 진입점은 `guide/ref/verified_run.py` 검증 바이트 실행기를 거친다. 숫자의 정본은 `check_user_package.py --show` 출력이다. 모든 상자는 스크립트 출력으로 확인한다. **[사용자만]** = 사용자 본인만 하는 일(§0.7).

> **작성·인수인계·검토 공시 (L3-M3):** v4.1/v4.2 및 v4.3 초기 수정은 Claude Opus 5.5가 작성했고, 2026-12-08 03:03 KST 주간 한도 도달 이후 Antigravity(Gemini 4)로 인수인계되어 v4.3·v4.3.1·v4.3.2 패치를 완료했다. v4.4 개정은 Wave 1-A(Claude Sonnet 5.5) 작성, Wave 2 교차 검증, Wave 3 수정 반영(Gemini)을 거쳤으며 **사람 검토 없음** · H-D1–H-D8b 자동승인(사용자 확인 대기) · 시뮬레이션 전용 $r=11$ 벤치마크(암호해독 아님).
> **모형 밖 위험 요약 (`research/r9_robustness/REPORT_R9.md`, L3-M1):** Heron r2 모델 기반 1차 시도 성공률 추정 선별일 ~65–85% / 전형일 ~35–65% / 열악일 <5–30%; Job B 국소 판독 판별기 고장 혼합($e_{01}\ge 0.45$)은 v4.4 가드(`order_guard frac=0`, `R3-SW`, `R3-MG`) 적용 시 360,000개 스트레스 표에서 거짓 인증 0건(규칙-3 상한 $\le 8.33\times 10^{-6}$, 가드 문턱은 모형 기반); PRE `R5-R7`이 `$23/C34`·`CP/OR`·`30 kHz ZZ/p_md` 감시(상세: 안내서 §0.0).

## 0. 시작 (QPU 없음)
- [ ] `export R6PKG=…/w19_campaign_v4_4_1/USER_PACKAGE`, `export R6_TAG=<이 시도의 태그>`, `export PY=$HOME/r6_hw_venv/bin/python`, `source $R6PKG/tools/r6env.sh` (§0.5; `$WS`, `$RB`, `$INST`, `$RB0`, `$RH` 자동 설정). 새 터미널마다 같은 태그로 다시
- [ ] `cat $REG_SHA_FILE` = `shasum -a 256 $REG` = `research/r6_m4_redesign/MILESTONE_H.md`의 v4.4 동결 기록 → `export REG_SHA=<값>` (§0.6)
- [ ] `r6py $PKG/tools/check_user_package.py --registration $REG --registration-sha256 $REG_SHA --show` → **PACKAGE OK (45/45)** (§0.6)
- [ ] 결정 U-1–U-5: 백엔드, 선택 프로브, **공개 장소**(gist 또는 공개 저장소), 별도 분석자, H-D1–H-D8b 확인 **[사용자만]** (§0.3)

## 1. 전날까지 (QPU 없음)
- [ ] 운영 venv 설치: qiskit 2.6.3, qiskit-aer 0.18.4, qiskit-qasm3-import 0.6.0, numpy 2.4.6, **qiskit-ibm-runtime >= 0.52.0** → 버전 출력 확인 **[사용자만]** (§1.1)
- [ ] 필수 예행연습: `reblind_v4x.py prepare --out $RH/inst` → `rehearsal_v44.py --phase all` → **`"ok": true`, `"happy": "success"`, `"n_branches_ok" == 41`, `"n_package_all_ok" == "n_package_all"`, `"failed": []`** (약 10분) → `rm -rf "$RH"` (§1.2 (a))

## 2. 재블라인드와 공개 (QPU 없음) **[사용자만]**
- [ ] `reblind_v4x.py prepare --out $INST` → 출력 `leak_scan.n_unkeyed_sigma_dependent` 0 (§2)
- [ ] `derive_check.py --instance $INST --mode public` PASS, `--mode psi --mode operator` PASS (**`--mode sigma`는 쓰지 않음**)
- [ ] `$INST/public/` 네 파일 공개 → `$RB0`에 다시 내려받기 → 네 파일 모두 `s5_publish.py readback-instance` READ-BACK OK → `export INST_SHA=<값>` (§0.4 (1))
- [ ] 봉인 백업(심판): `referee_psi/` 세 파일, `referee_sigma/` 두 파일을 오프라인 두 번째 장소에(SIGMA는 열지 않음)

## 3. 사전 점검, 스모크, 계정 (QPU 없음)
- [ ] `s0_preflight.py --ws $WS --instance $INST --campaign-sha256 $INST_SHA --account-name r6-open [--prior-attempt-ws …]` → PREFLIGHT OK (§1.4)
- [ ] `RUN_FILES.sha256` 공개 → `$RB/`(`$WS`·`$INST` 밖)에 내려받기 → `s5_publish.py readback --downloaded $RB/RUN_FILES.sha256` → `export RF=<값>` (§0.4 (2))
- [ ] `api_smoke.py offline` PASS → 계정 저장(getpass) **[사용자만]** (§1.3) → `api_smoke.py account --backend $BK` PASS (§1.2)
- [ ] 같은 등록의 앞선 시도가 28일 안에 있으면 `--prior-attempt-ws`로 줬다

## 4. 당일 준비 (QPU 없음) (§3)
- [ ] `s2_backend.py --backend $BK` → BACKEND CHECK OK (rep_delay ≤ 등록 한도)
- [ ] `s4a_layout.py --snapshot $WS/operator/calib_${BK}_<UTC>.json` exit 0 (필터 통과, 시뮬레이션 영역 안: T1 ≥ 176.6 µs, T2 ≥ 90.6 µs 등; 아니면 그날 실행 안 함)
- [ ] `s4b_prepare.py` → PREPARE OK (실패하면 `--force --level 0` 한 번, 감사 다시)
- [ ] `s4c_audit.py --job A`, `--job B` → 두 감사 모두 깨끗
- [ ] `s4p_order.py check` → SEED OK

## 5. 프로브 (§4) **[사용자만: submit]**
- [ ] 남은 허용량 ≥ `--show`의 `required_remaining_s`(v4.4: 전체 선언 499 s, P1만 465 s)
- [ ] `s3_probe.py declare --set …` → 공개
- [ ] P1 build / submit / fetch(exit 3이면 fetch 다시, exit 4면 usage를 60초마다 최대 30번) → PASS(F8 6개 정확 계수 통과), budget after continue → 출력 `PUBLISH NOW`의 sha256으로 `probe_P1.json` 공개 확인
- [ ] (선언했으면) P1b, P2 → PASS 또는 cap 거부 시 `reconcile` → `skip`

## 6. 사전 job PRE (§5) **[사용자만: submit]**
- [ ] `s3c_calib.py build` → `s4c_audit.py --job PRE` 깨끗
- [ ] submit → fetch → (exit 4면 usage 반복) → evaluate(`prejob_v44`) → **START** (`CALZXT_minus_CALZ_err` 보고 확인)
- [ ] `calib_report.json`, `shots_PRE.sha256` 공개. START 시각: ______ (2시간 안에 A)

## 7. Job A와 관문 (§6) **[사용자만: submit]**
- [ ] `s4d_submit.py submit --job A` → fetch(대기면 기다림) → 출력 **`final True`**까지 usage 반복
- [ ] `s4f_analyst.py prepare/run --job A` (C3 통과) → `shots_A.sha256`, `commitments_A.txt` 공개 → `$RB/`에 내려받기 → readback
- [ ] 심판 **`s4g_referee.py refetch --job A --public-file $RB/shots_A.sha256` → MATCH** → `refetch_A.json` 공개 (§6.3; refetch 전에는 gate가 거부함)
- [ ] `s4g_referee.py gate --public-file $RB/commitments_A.txt --public-file $RB/shots_A.sha256` → RUN_B / SUBMIT, cap_B' ≥ 최소 → `gate_A.json` 공개 (STOP이면 §6.4 표 → 종료 기록)
- [ ] `s4p_order.py release`. A 결과 시각: ______ (2시간 안에 B)

## 8. Job B와 최종 판정 (§7) **[사용자만: submit]**
- [ ] (권장) `s4c_audit.py --job B` 다시 → `s4d_submit.py submit --job B` → fetch → `final True`까지 usage
- [ ] `shots_B.sha256`, `submission_B.json` 공개 → 분석 B → `commitments_B.txt` 공개 → 세 파일 모두 `$RB/`에 내려받기 → readback
- [ ] `s4p_order.py verify --public-file $RB/submission_B.json` (`ibm_job_id` 포함 검증) → 심판 **`s4g_referee.py refetch --job B --public-file $RB/shots_B.sha256 --public-file $RB/submission_B.json` → MATCH** → `refetch_B.json` 공개
- [ ] `s4g_referee.py final --public-file ×5` (`commitments_A/B`, `shots_A/B`, `submission_B`; 모든 `--public-file`은 `$WS`·`$INST` 밖 독립 사본이어야 하며 하드링크 거부; `refetch` 실패·교체 시 `no-conclusion`으로 차단되고 SIGMA는 유효한 Job B 판정에서만 열림) → `s4p_order.py open --public-file $RB/submission_B.json`
- [ ] `outcome.json`(분류: 성공 / 거짓 인증 / 부분 / 부분(DUPLICATE_KEY) / 결론 없음; p 또는 NOT COMPUTED), `dupblock_B.json`, `PUB_ORDER_B.opening.json` 공개 → 그 뒤 SIGMA·PSI 봉인 열기(사상과 솔트) 공개
- [ ] 보고: J(p ≤ 10⁻⁶)와 DUPLICATE_KEY가 함께면 지운 거짓 인증 1개를 함께 적음; 한 사람 방식이면 (FIX)·내보내기 충실도가 절차로만 지켜졌다고 적음

## 실패했을 때 (§9)
- [ ] 제출 오류 → 같은 명령 재실행 금지 → `reconcile --job <J>` (대시보드 확인 **[사용자만]** → `--dashboard-shows-none`; 중복 → `--cancel-duplicates`)
- [ ] `gate`·`final`이 "re-fetch … has not been run" 또는 `PUBLIC_SUBMISSION_B_MISMATCH`/`PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH`/하드링크로 거부 → 출력된 `refetch`/공개본 확인 → 다시 (기록 없음, 시도 계속)
- [ ] 시도가 멈추면 `s4g_referee.py final`(약속값 없이; A 데이터가 있으면 A 공개 파일 둘; B 데이터가 있으면 B 공개 파일 셋 포함) → Job B가 없거나 C1/F13/PSI 무효이면 SIGMA는 열리지 않음(`outcome.json` `sigma_seal: closed`) → 종료 기록 공개 → `s6_package.py` → 공개 부분만 공개
- [ ] 재시도는 예산 규칙이 허락할 때만(같은 창에서 PRE 실패 뒤는 이미 102 s가 사용·산입되어 불가) 새 `$WS` + `--prior-attempt-ws`. 인스턴스 재사용: `s6_package.py` 출력이 `instance: not burned`(Job B 제출 전 멈춤, SIGMA 닫힘, 비공개 부분 미공개)일 때만 같은 `$INST` 허용, `BURNED`(SIGMA 개봉·Job B 제출 의도·`--record-burn`)면 **반드시 새 `R6_TAG`로 새 재블라인드**(애매하면 언제나 새 `$INST`, §2)

## 끝내기 (§10)
- [ ] `s6_package.py` → 누설 검사 clean, **σ 위생 0건**(`sigma_hygiene.json`) → **공개 부분만 공개**(`return/public/`, `return/SHA256SUMS`, `leakscan_public.json`, `sigma_hygiene.json`); `operator_side/`·`referee_sealed/`는 비공개(공개 시 `--record-burn`, §10.1)
- [ ] 계정 정리(`delete_account` 또는 파일 항목 삭제), 전용 API 키 삭제·교체 **[사용자만]**
- [ ] 예행연습 `$RH` 삭제. `$WS`, `$RB`, `$INST`, `$RB0`는 오프라인 보관(저장소에 넣지 않음). `$HOME/.r6_empty_pycache`가 비어 있음

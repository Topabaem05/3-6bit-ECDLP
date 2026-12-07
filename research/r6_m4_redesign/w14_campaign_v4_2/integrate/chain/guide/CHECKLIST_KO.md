# 체크리스트 — 캠페인 v4.2 하드웨어 실행 (한 장)

상세: `OPERATOR_GUIDE_KO.md`(괄호 안 § 번호). 숫자는 초안 등록 `w14_campaign_v4_2/integrate/campaign_v4_2_DRAFT.json`의 값이고, 스크립트는 동결 등록 값을 따른다. 경로 `$PKG` = `w14_campaign_v4_2/integrate/chain`. 모든 상자는 스크립트 출력으로 확인한다.

## 전날까지
- [ ] v4.2 등록이 동결되었고, 그 sha256이 공개되어 있다(동결 단계 기록). H-D1–H-D7 확인 또는 기록(U-5) (§0.3)
- [ ] 공개 장소를 골랐다: 선택지 1(공개 gist) 또는 2(공개 저장소, 연구 저장소 밖 clone) (U-3, §0.4)
- [ ] 별도 분석자를 둘지 정했다(U-4). 없으면 "비블라인드"로 표기 (§0.2)
- [ ] 운영 venv: qiskit 2.6.3, qiskit-aer 0.18.4, qiskit-qasm3-import 0.6.0, numpy 2.4.6, **qiskit-ibm-runtime 0.51.0** (§1.1)
- [ ] 예행연습 `rehearsal_v42.py --phase all` → `"ok": true`, happy `success` (저장소 밖 `$RH`) (§1.2)

## 재블라인드와 사전 점검 (QPU 없음)
- [ ] `reblind_v4x.py prepare` → `$INST`(저장소·git 밖) (§2)
- [ ] `derive_check.py --instance $INST` PASS, `--referee` PASS
- [ ] `$INST/public/` 네 파일 공개 → 파생 등록을 내려받아 sha256 확인
- [ ] 봉인 파일 세 개를 오프라인 두 번째 장소에 백업(심판)
- [ ] `s0_preflight.py --instance ... --campaign-sha256 <다시 읽은 값> --account-name r6-open` → PREFLIGHT OK (§1.4)
- [ ] `RUN_FILES.sha256` 공개 → 내려받기 → `s5_publish.py readback` → `<rf>` 적음
- [ ] `api_smoke.py offline` PASS → 계정 저장(getpass, §1.3) → `api_smoke.py account` PASS
- [ ] 같은 등록의 앞선 시도가 28일 안에 있으면 `--prior-attempt-ws`로 줬다

## 당일 준비 (QPU 없음) (§3)
- [ ] `s2_backend.py --backend $BK` → BACKEND CHECK OK (rep_delay ≤ 등록 한도)
- [ ] `s4a_layout.py` exit 0 (필터 통과, 시뮬레이션 영역 안; 아니면 그날 실행 안 함)
- [ ] `s4b_prepare.py` → PREPARE OK (실패하면 `--force --level 0` 한 번)
- [ ] `s4c_audit.py --job A`, `--job B` → 두 감사 모두 깨끗
- [ ] `s4p_order.py check` → SEED OK

## 프로브 (§4)
- [ ] 남은 허용량 확인: 전체 선언 499 s, P1만 465 s 이상
- [ ] `s3_probe.py declare --set ...` → 공개
- [ ] P1 build / submit / fetch(exit 3·4면 기다림) → PASS, budget after continue → `probe_P1.json` 공개
- [ ] (선언했으면) P1b, P2 → PASS 또는 cap 거부 시 `reconcile` → `skip`

## 사전 job PRE (§5)
- [ ] `s3c_calib.py build` → `s4c_audit.py --job PRE` 깨끗
- [ ] submit → fetch → usage(complete까지) → evaluate → **START**
- [ ] `calib_report.json`, `shots_PRE.sha256` 공개. START 시각: ______ (2시간 안에 A)

## Job A와 관문 (§6)
- [ ] `s4d_submit.py submit --job A` → fetch(대기면 기다림) → usage final
- [ ] `s4f_analyst.py prepare/run --job A` (C3 통과) → `shots_A.sha256`, `commitments_A.txt` 공개 → 내려받기 확인
- [ ] `s4g_referee.py gate --public-file ...` → RUN_B / SUBMIT, cap_B' ≥ 274 → `gate_A.json` 공개
- [ ] `s4p_order.py release`. A 결과 시각: ______ (2시간 안에 B)

## Job B와 최종 판정 (§7)
- [ ] (권장) `s4c_audit.py --job B` 다시 → `s4d_submit.py submit --job B` → fetch → usage
- [ ] `shots_B.sha256`, `submission_B.json` 공개 → 분석 B → `commitments_B.txt` 공개 → 내려받기 확인
- [ ] `s4p_order.py verify` → `s4g_referee.py final --public-file ×4` → `s4p_order.py open`
- [ ] `outcome.json`, `dupblock_B.json`, `PUB_ORDER_B.opening.json` 공개

## 실패했을 때 (§9)
- [ ] 제출 오류 → 같은 명령 재실행 금지 → `reconcile` (대시보드 확인 → `--dashboard-shows-none`; 중복 → `--cancel-duplicates`)
- [ ] 시도가 멈추면 `s4g_referee.py final`(약속값 없이) → 종료 기록 공개 → `s6_package.py`
- [ ] 재시도는 새 `$WS` + `--prior-attempt-ws`, 예산 규칙이 허락할 때만(같은 창에서 PRE 실패 뒤는 불가)

## 끝내기 (§10)
- [ ] `s6_package.py` → 누설 검사 clean
- [ ] 계정 정리(`delete_account` 또는 파일 항목 삭제), 전용 API 키 삭제·교체
- [ ] 예행연습 `$RH` 삭제. `$WS`, `$INST`는 오프라인 보관(저장소에 넣지 않음)

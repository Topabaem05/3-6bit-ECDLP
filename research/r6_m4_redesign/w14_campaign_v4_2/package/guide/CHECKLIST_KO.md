# 한 장 점검표 — 캠페인 v4.1 하드웨어 실행 (사용자 본인 IBM Open Plan 계정)

자세한 설명과 명령: `OPERATOR_GUIDE_KO.md`(§ 번호). **[미확인-IBM]** = 시뮬레이션·오프라인 시험으로 확인하지 못한 항목. **[v4.1 초안]** = 동결 전 초안 값(동결 등록 값을 따른다). 환경 변수: `R6`, `G=$R6/w13_campaign_v4_1/package/guide/ref`, `PY`(운영 venv), `WS`(저장소 밖), `BK`, `CFG`(동결 값으로 채운 `v41_config_template.json` 사본).
`RF`·`OC`·`CA`·`CB`는 **공개 기록에서 다시 읽은 값**이다(작업 공간 파일이 아님).

## 준비 (QPU 없음)

- [ ] v4.1 등록이 **동결**되고 재검증(H1–H6, H8 + 개정 항목)이 끝났다. 그 sha256을 `CFG`에 넣었다 (§0.4)
- [ ] `CFG`의 `modules`·`v41`이 동결 등록의 고정 모듈(KF-G, 분석자 감싸개, 심판, PUB 순서, 사전 job 블록)을 가리키고, 그 설정으로 리허설을 다시 통과했다 (§0.4) **[미확인: 동결 전]**
- [ ] M4R 결정 1–7, M4H H-D1–H-D6, 별도 분석자 여부 결정 (§0.2). 분석자 없으면 "비블라인드" 표기
- [ ] U-1 백엔드, U-2 프로브, U-3 공개 장소, U-4 역할, U-5 도구 체인(R/T, 섞지 않음), U-6 재블라인드, U-7 cap 하향, U-8 영역 밖이면 중단, U-12 사전 job 재시도 (§0.2)
- [ ] 기존 ID는 노출된 것으로 본다. 블라인드를 주장하려면 재블라인드 → 파생 등록 sha256으로 설정·리허설 다시 (§0.4)
- [ ] 운영 venv(uv)에 qiskit 2.6.3 등 + qiskit-ibm-runtime 설치, 버전 기록 (§1.1) **[미확인-IBM: 호환 조합]**
- [ ] `selftest_offline.py --config-template $CFG`가 `"ok": true` (§1.2)
- [ ] 계정은 `save_account` + `getpass`로 `~/.qiskit/`에만, `chmod 600` (§1.3)
- [ ] `s0_preflight.py --config-template $CFG`: 작업 공간이 저장소 밖, pins 전부, 회로 13/13, CAL 4/4, run files 기록 (§1.4)
- [ ] **등록 sha256 + `publish/RUN_FILES.sha256`을 데이터 전에 공개**, 공개 기록에서 그 파일의 sha256을 다시 읽어 `RF`로 적음 (§0.1)

## 백엔드와 프로브

- [ ] `s2_backend.py --list`: $BK 제공·operational, 남은 사용량 **[미확인-IBM]** (§2.1)
- [ ] `s2_backend.py --backend $BK`: if_else, cz, T5 배치 ≥ 1, rep_delay 기록, cap 133/336/30 설정 가능, measure_2는 쓰지 않음 (§2.2)
- [ ] `s4a_layout.py`로 예비 배치 (§2.3)
- [ ] 남은 사용량 ≥ 553 s(프로브 모두) / ≥ 529 s(P1만) (§2.4, §5.5)
- [ ] 프로브 P1 build → submit → fetch: **PASS가 아니면 시작하지 않음** (§3) **[미확인-IBM: F3 메타데이터 반환 등]**

## 당일 — 사전 job

- [ ] 새 스냅샷 + `s4a_layout.py`: 필터 통과, **시뮬레이션 영역 안**. 밖이면 U-8에 따라 중단 (§4.1)
- [ ] 남은 사용량 ≥ 509 s (§2.4) [v4.1 초안]
- [ ] `s3c_calib.py build`: KF0 330 CZ 그대로, 구조 검사, **강화 감사 4/4 통과** (§3A.3)
- [ ] `s3c_calib.py submit --confirm PRE --public-run-files $RF` → `fetch`: **START**인가? (P0 무결성, P1 최빈 셀, P2 누설 S_leak ≤ 92, P3 비QND S_q0 ≤ 193, P4 비QND S_q1 ≤ 192, P5 U_PRE ≤ 35 s·남은 ≥ 479 s) [v4.1 초안] **DO_NOT_START이면 그날 시작하지 않음** (§3A)
- [ ] `publish/calib_report.json`, `publish/shots_PRE.sha256` 공개 (Job A 전)

## 당일 — 캠페인

- [ ] `s4b_prepare.py`: level 0/1, `qubits_initially_zero=False`, CZ 수 그대로 17/17, 배치 큐비트만 (§4.2) **[미확인-IBM: 실제 ISA 표현]**
- [ ] `s4p_order.py draw --job B` → **`PUB_ORDER_B.commitment` 공개**, 공개 기록에서 다시 읽어 `OC` (§4.2b)
- [ ] `s4c_audit.py --job A`, `--job B`: **등록 감사와 강화 감사 모두 깨끗**(`ALL_CIRCUITS_MATCH_SEALED_KEYS`, hardened `SUBMIT_ALLOWED`). 경보면 제출 안 함 (§4.3)
- [ ] 사전 job 판정 뒤 **2시간 안에** `s4d_submit.py --job A --submit --confirm A --public-run-files $RF`: cap 133 s, 남은 ≥ 479 s, 트월링·DD 끔, init_qubits=True, IBM job 하나. **job ID 적기** (§4.4)
- [ ] `s4e_fetch.py --job A`: U_A 기록, shots_A.json(메타데이터 필수), **shots_A sha256 공개** (§4.5)
- [ ] 분석 A → **약속값 공개**(동결 v4.1: KF-G 약속값도), 공개 기록에서 다시 읽어 `CA` (§4.6)
- [ ] `s4g_referee.py gate --public-commitment A=$CA`: RUN_B? **KF-G log E < 6.908?** U_A ≤ 138 s? STOP이면 결론 없음 (§4.6)
- [ ] `s4p_order.py release --job B` (관문 SUBMIT일 때만) (§4.7)
- [ ] A 결과 수신 후 **2시간 안에** `s4d_submit.py --job B --submit --confirm B --public-run-files $RF --public-order-commitment $OC` (§4.7)
- [ ] `s4e_fetch.py --job B` → shots_B sha256, `submission_B.json` 공개 → 분석 B → **약속값 공개** → `CB` (§4.8–4.9)
- [ ] `s4g_referee.py final --public-commitment A=$CA --public-commitment B=$CB` → 등록 결과표 그대로 보고 (KF-G·PUB 순서 불일치는 Job B 무효 = 결론 없음) (§4.10)
- [ ] `s4p_order.py open --job B` → 개봉 공개
- [ ] 재분석·샷 추가·다시 돌리기 없음. 편차는 기록

## 끝난 뒤

- [ ] `s6_package.py`: public / operator_side / referee_sealed + SHA256SUMS, 비밀 패턴 0, leakscan 0 (§6.1)
- [ ] 최종 판정·공개 뒤에만 `$WS/return/`을 `w13_campaign_v4_1/hw_run_<YYYYMMDD>/`로 복사 (autosync가 푸시함)
- [ ] **커밋 금지:** API 키·토큰, `~/.qiskit/qiskit-ibm.json`, 인스턴스 CRN, 계정 화면, 캠페인 도중의 `$WS`, `referee_sealed/` 밖의 ID–키 정보 (§6.2)
- [ ] 논문: 동결 v4.1 sha256, RUN_FILES 공개 시각, 사전 job 판정·보고 값, KF-G log E, PUB 순서 검증, 결과표, 한계(가정 모형, 표적에만 걸리는 키 무관 잡음은 v4.1도 막지 못함, KF-G 헛된 STOP은 몬테카를로만) (§6.1)

예산(R5 가정): PRE cap 30 s(캠페인 밖, 600 s 창), A cap 133 s, B cap 336 s, 캠페인 합 469 s ≤ 480 s. 전체 최악 552.7 s ≤ 600 s / 28일 (§5).

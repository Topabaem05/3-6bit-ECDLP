# 한 장 점검표 — 캠페인 v4 rev 1 하드웨어 실행 (사용자 본인 IBM Open Plan 계정)

자세한 설명과 명령: `OPERATOR_GUIDE_KO.md`(§ 번호). **[미확인-IBM]** = 시뮬레이션·오프라인 시험으로 확인하지 못한 항목. 환경 변수: `R6`, `G=$R6/w12_hw_package/guide/ref`, `PY`(운영 venv), `WS`(저장소 밖), `BK`.

## 준비 (QPU 없음)

- [ ] 등록 sha256 = `6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a` (rev 1) 확인, **데이터 전에 공개** (§0.1, U-3)
- [ ] M4R 결정 1–7, M4H H-D1–H-D5, 별도 분석자 여부 결정 (§0.2). 분석자 없으면 "비블라인드" 표기
- [ ] 새 결정 U-1 백엔드, U-2 프로브, U-4 역할, U-5 도구 체인(R/T, 섞지 않음), U-6 저장소 공개·재블라인드, U-7 cap 하향, U-8 영역 밖이면 중단, U-9 kf_gap·v4.1 대기 (§0.2)
- [ ] v4.1 개정이 나왔으면 개정 등록·재검증 뒤 설정 틀로 진행, 이 표의 sha256 대신 개정 sha256 사용 (§0.4)
- [ ] 기존 ID는 노출된 것으로 본다(secrets 파트). 블라인드를 주장하려면 재블라인드 → 파생 등록 sha256으로 설정·리허설 다시 (§0.2 U-6, §0.4)
- [ ] 개봉 전에는 job 기록·원시 결과·PUB별 실행 정보를 분석자에게 주지도, 공개하지도 않음 (§4.5)
- [ ] 운영 venv(uv)에 qiskit 2.6.3 등 + qiskit-ibm-runtime 설치, 버전 기록. 연구 venv·시스템 전역은 건드리지 않음 (§1.1) **[미확인-IBM: 호환 조합]**
- [ ] `selftest_offline.py` 리허설이 운영 venv에서 `"ok": true` (§1.2)
- [ ] 계정은 `save_account` + `getpass`로 `~/.qiskit/`에만, `chmod 600`. 토큰을 저장소·작업 공간·명령줄에 쓰지 않음 (§1.3) **[미확인-IBM: channel 이름]**
- [ ] `s0_preflight.py`: 작업 공간이 저장소 밖, pins 20/20, 회로 13/13, CAL 4/4 (§1.4)

## 백엔드와 프로브

- [ ] `s2_backend.py --list`: $BK 제공·operational, 남은 사용량 **[미확인-IBM: 필드, 대시보드로 확인]** (§2.1)
- [ ] `s2_backend.py --backend $BK`: if_else 있음, cz, T5 배치 ≥ 1, rep_delay 기록(≤ 500 µs), cap 133/336 옵션 설정 가능, measure_2는 쓰지 않음 (§2.2) **[미확인-IBM: 서버 쪽 cap 최솟값]**
- [ ] `s4a_layout.py`로 예비 배치 → 프로브 대상 제어 큐비트 (§2.3)
- [ ] 남은 사용량 ≥ 499 s(P1만) / ≥ 524 s(P1·P1b·P2) (§2.4)
- [ ] 프로브 P1 build → submit → fetch: **PASS가 아니면 시작하지 않음** (§3) **[미확인-IBM: F3 메타데이터 반환, F5 행 맞춤, F6 행 순서, F7 비트 규약, F8 회로 속 측정 오류, F9 사용량 보고, F10 sub-job, F11 cap 최솟값]**
- [ ] (선택) P1b 획득 순서 F13, P2 cap 준수 F12 **[미확인-IBM]**
- [ ] 프로브 뒤 남은 사용량 ≥ 479 s, Runtime 버전 그대로

## 당일

- [ ] 새 스냅샷 + `s4a_layout.py`: 필터 통과, **시뮬레이션 영역 안**(CZ ≤ 3.35e-3, 판독 ≤ 5e-2, T1 ≥ 177 µs, T2 ≥ 91 µs). 밖이면 U-8에 따라 중단 (§4.1)
- [ ] `s4b_prepare.py`: level 0/1, `qubits_initially_zero=False`, CZ 수 그대로 17/17, 배치 큐비트만 (§4.2) **[미확인-IBM: 실제 ISA 표현]**
- [ ] `s4c_audit.py --job A`, `--job B`: 둘 다 `ALL_CIRCUITS_MATCH_SEALED_KEYS`. 경보면 제출 안 함 (§4.3)
- [ ] `s4d_submit.py --job A` 시험 실행 → `--submit --confirm A`: cap 133 s, 남은 사용량 ≥ 479 s, 트월링·DD 끔, init_qubits=True, rep_delay 기본, IBM job 하나. **job ID 따로 적기** (§4.4) **[미확인-IBM: 옵션 이름]**
- [ ] `s4e_fetch.py --job A`: U_A 기록, shots_A.json 내보내기(메타데이터 필수), **shots_A sha256 공개**. 거부·중단이면 결론 없음 (§4.5)
- [ ] 분석 A(빈 디렉터리, 허용 목록 파일만, `-I -B`, `--campaign-sha256`) → **약속값 공개** (§4.6)
- [ ] `s4g_referee.py gate`: 관문 RUN_B? U_A ≤ 138 s? cap_B = min(336, floor(475 − U_A)). STOP이면 결론 없음, 두 번째 시도 없음 (§4.6)
- [ ] A 결과 수신 후 **2시간 안에** `s4d_submit.py --job B --submit --confirm B` (같은 ISA, B 감사 영수증) (§4.7)
- [ ] `s4e_fetch.py --job B` → shots_B sha256 공개 → 분석 B → **약속값 공개** (§4.8–4.9)
- [ ] `s4g_referee.py final` → 등록 결과표 그대로 보고: 성공 / **거짓 인증 = 실패**(다른 인증도 미확정) / 부분 / 결론 없음 (§4.10)
- [ ] 재분석·샷 추가·다시 돌리기 없음. 편차(프로브, 재제출, 2시간 초과)는 기록

## 끝난 뒤

- [ ] `s6_package.py`: public / operator_side / referee_sealed + SHA256SUMS, 비밀 패턴 0, leakscan 0 (§6.1)
- [ ] 최종 판정·공개 뒤에만 `$WS/return/`을 `w12_hw_package/hw_run_<YYYYMMDD>/`로 복사 (autosync가 푸시함)
- [ ] **커밋 금지:** API 키·토큰, `~/.qiskit/qiskit-ibm.json`, 인스턴스 CRN, 계정 화면, 캠페인 도중의 `$WS`, `referee_sealed/` 밖의 ID–키 정보 (§6.2)
- [ ] 논문: 등록 sha256과 개정 기록, 공개 시각, 프로브 결과, 백엔드·스냅샷·배치, 버전·옵션, job별 cap·사용량, A–B 간격, 샷·약속값 해시, 결과표, "가정 모형 결과는 하드웨어 성공을 보장하지 않음" (§6.1)

예산(R5 가정): A cap 133 s(예측 14.5–60.2 s), B cap 336 s(35.3–151.8 s), 합 469 s ≤ 480 s. 프로브 최악 약 45 s. 전체 최악 약 523 s ≤ 600 s / 28일. 샷당 비용이 2.18 ms를 넘으면 job이 cap에 걸려 결론 없음(예산은 지켜짐) (§5).

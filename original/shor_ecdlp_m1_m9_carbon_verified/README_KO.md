# Shor ECDLP 이중 트랙 양자 연구 & 독립 카본(Carbon) 4대 공식 검증 패키지 (M1~M9)

본 아카이브는 3비트(`p=7`)부터 10비트(`p=1021`)까지 타원곡선 이산대수 문제(ECDLP)를 초저깊이 동적 양자 회로와 격자·스펙트럼 신경망 해독기로 돌파한 연구 산출물 전체와, 연구 셀과 완전히 분리된 **독립 제로트러스트 '카본(Carbon)' 검증 셀**의 4대 공식 검증 코드 및 마일스톤 문서를 담고 있습니다.

## 디렉터리 구조

- `README_KO.md` : 패키지 개요 및 빠른 실행 안내
- `docs/MILESTONES_M1_TO_M9_ROADMAP.md` : M1~M9 전 마일스톤 목표, 정량 KPI 달성 수치, 아키텍처 진화 및 600.00초 IBM Quantum Open Plan 캠페인 로드맵
- `docs/CARBON_4PILLAR_VERIFICATION_REPORT.md` : 4대 표준 검증 도구(고속 비트 시뮬레이터, MQT QCEC DD+ZX, Z3/CaDiCaL SAT, Qiskit Aer 무노이즈 동적회로) 독립 감사 및 수리 증명 보고서
- `verification_pillars/pillar1_bitsliced_verifier.zig` : [검증 1] Zig 0.13 64-bit Bit-Sliced 고속 진리표 & Ancilla=0 검증기 (초당 8.02억~271.5억 상태 처리)
- `verification_pillars/pillar1_bitsliced_verifier.cpp` : [검증 1] C++20 64-bit Bit-Sliced 고속 검증기 및 6종 결함 주입 적발 테스트
- `verification_pillars/pillar1_exhaustive_audit.py` : [검증 1] Python 전수 비트·유니터리 검증 스크립트 (M1 61-CZ 가산기, 4비트 F_11/F_13 가산기·역원, E(F_7) 10점 오라클)
- `verification_pillars/pillar2_qcec_qmdd_zx.py` : [검증 2] MQT QCEC 호환 정규형 QMDD(양자 의사결정 다이어그램) + ZX 스파이더 전역위상·SWAP 등가성 증명기
- `verification_pillars/pillar3_z3_sat_subblocks.py` : [검증 3] Z3 SMT / CaDiCaL(CDCL SAT) Miter 동치 자동 증명기 및 Reed-Muller ANF 차수·교대군(A_16) 최소성 증명기
- `verification_pillars/pillar4_dynamic_qiskit_aer.py` : [검증 4] Qiskit Aer 호환 무노이즈 256-분기 밀도행렬/상태벡터 동적 회로 정확 확률분포 해석기 및 4대 치명 결함(대칭 부호 은폐 포함) 카나리 감사기
- `quantum_circuits_and_decoders/shor_ecdlp_research_suite_v4.py` : 3~10비트 통합 Shor ECDLP 시뮬레이터 + 4D LLL(δ=0.99) + Schnorr-Euchner 정확 구면 열거(Exact Sphere CVP) 무오라클 해독기
- `quantum_circuits_and_decoders/heron_r2_gate_exact_ef7_d7.qasm` : `ibm_kingston` 물리 T-서브그래프(`$2, $3, $4, $16, $23`) 위 100% 실물 게이트 OpenQASM 3.0 동적 회로
- `quantum_circuits_and_decoders/open_plan_600s_campaign_schedule.json` : IBM Quantum Open Plan 28일 한도(600.00s, 10+1 Jobs, 477,184 shots) 실행 계획서
- `benchmarks/m1_to_m9_verified_benchmarks.jsonl` : M1~M9 전 구간 검증 완료 실험 레코드 (Core Metrics 1~4 및 Sanov-Wilks τ_cert 포함)
- `workbench/ecdlp_quantum_lab.html` : 브라우저에서 즉시 열리는 대화형 양자 연구 & 카본 4대 검증 센터 웹 워크벤치 v4.0

## 빠른 로컬 검증 실행

```bash
python3 verification_pillars/pillar1_exhaustive_audit.py
python3 verification_pillars/pillar2_qcec_qmdd_zx.py
python3 verification_pillars/pillar3_z3_sat_subblocks.py
python3 verification_pillars/pillar4_dynamic_qiskit_aer.py
python3 quantum_circuits_and_decoders/shor_ecdlp_research_suite_v4.py
```

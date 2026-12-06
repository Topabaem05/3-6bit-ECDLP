# 3–6bit ECDLP — Shor ECDLP 패키지 재검증과 M4 재설계

이 저장소는 소형 타원곡선 이산대수 문제(ECDLP)를 대상으로 한 Shor 알고리즘 연구 기록입니다. 내용은 세 가지입니다.

1. 사용자 제공 패키지(`original/`)의 독립 재검증
2. 재검증 결과를 바탕으로 한 E(F₇) M4 동적 회로 재설계
3. 관련 선행연구 조사

## 구조

| 경로 | 내용 |
|:--|:--|
| `REPORT_v5_재검증과_연구진행.md` | 재검증 종합 보고서(M1–M9 판정, 새 결과, 수정 로드맵) |
| `original/` | 사용자 제공 원본 패키지(수정하지 않음) |
| `research/r1_qasm_audit` | M4 QASM 파싱, 오라클 검증, 정확 분기 잡음 시뮬레이터 |
| `research/r2_decoder_model` | 올바른 측정 모델, 주변분포 정리, 블라인드 디코더 |
| `research/r3_oracle_resources` | d를 쓰지 않는 룩업 오라클 합성과 자원 추정 |
| `research/r4_subblock_math` | M1·M3·M6 수학, SAT 최소 합성, 불일치 목록 |
| `research/r5_context` | IBM·문헌 사실, 예산 모델, 워크벤치 감사 |
| `research/r6_m4_redesign` | M4 재설계(SPEC.md, MILESTONE.md, 합성·디코더·평가·캠페인) |
| `research/r7_literature` | 선행연구 조사(DOI 확인, 오픈 액세스 경로) |
| `tools/autosync.sh` | 변경 사항 자동 커밋·푸시 스크립트 |

## 재현 환경

Python 3.11 가상환경을 만들고 아래 패키지를 설치합니다. 각 트랙의 재현 명령은 `research/<트랙>/RESULTS.md`에 있습니다.

```bash
uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python numpy scipy sympy matplotlib qiskit qiskit-aer qiskit-qasm3-import z3-solver python-sat mqt.qcec pyzx
```

## 주의

- 하드웨어 잡음 수치는 공개 자료에 근거한 가정입니다.
- IBM Quantum에 제출한 작업은 없습니다.
- 모든 회로는 11원소 군에서 동작하는 하드웨어 벤치마크입니다. 암호 해독 시연이 아닙니다.

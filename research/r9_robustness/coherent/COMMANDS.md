# r9 / coherent — 재현 명령

모든 명령은 이 디렉터리(`/Users/topamini/code/양자연구/research/r9_robustness/coherent/`)에서 실행한다. 시뮬레이션만 한다. IBM에는 아무것도 보내지 않는다. 자격 증명과 git을 쓰지 않는다. CPU는 2코어 이하(작업자 프로세스 2개, OMP_NUM_THREADS ≤ 2)로 제한했다. 다른 트랙의 파일은 읽기만 한다(`-B`와 `sys.dont_write_bytecode`로 `__pycache__`도 쓰지 않는다). `referee_sealed/`는 읽지 않는다.

```sh
PY=/Users/topamini/code/양자연구/.venv/bin/python
cd /Users/topamini/code/양자연구/research/r9_robustness/coherent

# 0. 자체 시험 (T1 dmsim 일치, T2 납품 법칙과 집합 일치(메모리 안), T3 독립 상태벡터 경로, T4 해석식, T5 훅 동작)
OMP_NUM_THREADS=2 $PY -I -B c0_selftest.py                          # -> out/c0_selftest.json, logs/c0_selftest.log

# 1. 거친 탐색(200회; 보고에서 제외, 격자 위치를 정하는 데만 씀; logs/c1_coarse_part1.log, logs/c1_coarse.log)
OMP_NUM_THREADS=1 $PY -I -B c1_scan.py coarse 200 2

# 2. 1단계 격자 파일과 스캔 (점마다 법칙 19개, 진단, 사전 job, 캠페인 2,000회; out/points/<hash>.json, 이어서 실행 가능)
$PY -I -B grids.py        # -> g_baseline.json g_kmedian.json g_none.json g_matched.json g_matched2.json g_variants2.json
OMP_NUM_THREADS=1 $PY -I -B c1_scan.py file:g_baseline.json 2000 2   # 비결맞음 기준선 K-median ×1 … ×2.5
OMP_NUM_THREADS=1 $PY -I -B c1_scan.py file:g_kmedian.json 2000 2    # OR / CP / RB 단독 + K-median, 양·음 부호
OMP_NUM_THREADS=1 $PY -I -B c1_scan.py file:g_none.json 2000 2       # OR / CP / RB 단독(비결맞음 잡음 없음)
OMP_NUM_THREADS=1 $PY -I -B c1_scan.py file:g_matched.json 2000 2    # 비결맞음 단일 변수 대조(e2, e1, e_ro만 올림)

# 3. 1차 집계 후 2단계 격자(결합은 K-median 위 단독 50 % 지점의 s배, 모형 변형, 잡음 0 점)
OMP_NUM_THREADS=2 $PY -I -B c4_results.py
$PY -I -B grids2.py                                                  # -> g_zero.json, g_combined.json, g_variants.json
OMP_NUM_THREADS=1 $PY -I -B c1_scan.py file:g_zero.json 2000 2
OMP_NUM_THREADS=1 $PY -I -B c1_scan.py file:g_combined.json 2000 2
OMP_NUM_THREADS=1 $PY -I -B c1_scan.py file:g_variants.json 2000 2
OMP_NUM_THREADS=1 $PY -I -B c1_scan.py file:g_matched2.json 2000 2   # 대조 세분(e1 1.25–1.75e-3, e2 5.5e-3/7e-3, e_ro 0.2/0.25)
OMP_NUM_THREADS=1 $PY -I -B c1_scan.py file:g_variants2.json 2000 2  # RBx θ = 1.0 … 2.5

# 4. 독립 경로(qiskit-aer density_matrix) 교차 검증
OMP_NUM_THREADS=2 $PY -I -B c2_aer.py 200000                         # -> out/c2_aer.json, logs/c2_aer.log

# 5. 틀린 키가 유리한 법칙의 거짓 인증 부하 시험(표 단위, 관문 없음; 400표 훑기 + 상위 12쌍 × 20,000표)
OMP_NUM_THREADS=2 $PY -I -B c3_fcstress.py 12 20000                  # -> out/c3_fcstress.json, logs/c3_fcstress.log

# 6. 최종 집계와 보고서 표
OMP_NUM_THREADS=2 $PY -I -B c4_results.py                            # -> results.json
$PY -I -B c5_report.py                                               # -> out/tables.md (RESULTS.md §3에 그대로 붙임)
```

- RESULTS.md는 사람이 쓴 설명(§0–§2, §4–§7)과 `out/tables.md`(§3, 스크립트 생성)를 이어 붙인 것이다. §0–§2, §4–§7의 수치는 `results.json`, `out/c0_selftest.json`, `out/c2_aer.json`, `out/c3_fcstress.json`에서 옮겼다.
- 난수: 캠페인 묶음의 시드는 `sha256("r9coh|<점 태그>|<묶음 번호>")`, 사전 job 몬테카를로는 `sha256("pre|<점 태그>")`, Aer는 `sha256("aer|<점 태그>|<회로>")`, 부하 시험은 `sha256("c3_fcstress")`에서 나온다. 같은 명령은 같은 수를 낸다(라이브러리 판이 같을 때).
- 실행 시간(이 기계, 다른 작업과 공유, 2코어): 점당 약 18–35초(법칙 19개 약 2초, 캠페인 2,000회, 사전 job 20,000표본). 전체 약 2시간.

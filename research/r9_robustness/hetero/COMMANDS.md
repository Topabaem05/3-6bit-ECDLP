# r9 robustness / hetero — 재현 명령

모든 명령은 `/Users/topamini/code/양자연구/research/r9_robustness/hetero/`에서 실행한다. CPU는 최대 2코어(작업 프로세스 2개, 스레드 1개씩)만 쓴다.

```zsh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
PY=/Users/topamini/code/양자연구/.venv/bin/python

# 0. 자체 검증 (컴파일 회로, 동질 매개변수에서 dmsim과 일치, 납품 파일 법칙과 집합 일치, 비대칭 판독, 큐비트 배치, 사전 job 평균)
$PY -I -B v0_validate.py                      # -> out/v0_validate.json, logs/v0_validate.log

# 1. 시나리오 실행 (재개 가능, 호출 한 번은 최대 840 s; 끝날 때까지 반복)
./run_all.sh B_Kmedian B_x1.5 B_x2 A_ro1.5_r3 A_ro3_r3 A_ro5_r3 "A_ro5_r1/3" A_ro5_sym
./run_all.sh H1_ln0.2 H2_ln0.4 H3_ln0.6 H4_ln0.4_asym H5_ln0.4_asym_bad5 H6_ln0.4_asym_bad15 \
             H7_bad5_day0.25 H8_heron_mix H9_heron_select10 H10_heron_driftAB
#   한 시나리오만: $PY -I -B s1_run.py <scenario> 0 2 10 840   (0 = 기본 크기: 고정 시나리오 T, 무작위 시나리오 250 장치)

# 2. 집계
$PY -I -B s2_aggregate.py                     # -> out/s2_summary.json

# 3. Aer 독립 재시뮬레이션 (이질 장치 1개, 회로 3개; 음성 대조 2개)
OMP_NUM_THREADS=2 $PY -I -B v1_aer.py 200000   # -> out/v1_aer.json

# 4. results.json
$PY -I -B s3_results.py                       # -> results.json
```

- 난수: 모든 시드는 `hlib.seed_of(tag)` (sha256 앞 15자리)로 태그에서 정해진다. 장치 i의 태그는 `hetero|dev|<scenario>|i`, 캠페인은 `hetero|camp|<scenario>|i|<stage>`, 사전 job 표본은 `hetero|pre|<scenario>|i|<stage>`, 고정 시나리오는 `hetero|fixed|<scenario>|<chunk>`.
- 산출물: `out/runs/<scenario>/chunk_*.json`(장치별 집계, 키 순서만), `out/s2_summary.json`, `out/v0_validate.json`, `out/v1_aer.json`, `results.json`.

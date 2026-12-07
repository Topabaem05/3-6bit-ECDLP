# r9 robustness / hetero — 재현 명령

모든 명령은 `/Users/topamini/code/양자연구/research/r9_robustness/hetero/`에서 실행한다. CPU는 최대 2코어만 쓴다(작업 프로세스 2개, 스레드 1개씩). 호출 한 번은 최대 840 s이고, 끝나지 않으면 같은 명령을 다시 실행해 재개한다.

```zsh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
PY=/Users/topamini/code/양자연구/.venv/bin/python

# 0. 자체 검증: 컴파일 회로, 동질 매개변수에서 dmsim과 일치, 납품 파일 법칙과 집합 일치(메모리 안), 비대칭 판독,
#    큐비트 배치, 사전 job 평균
$PY -I -B v0_validate.py                       # -> out/v0_validate.json  (logs/v0_validate.log)

# 1. 고정 시나리오 (기준선, 판독 비대칭, 단일 결함)
./run_all.sh B_Kmedian B_x1.5 B_x2 A_ro1.5_r3 A_ro3_r3 A_ro5_r3 "A_ro5_r1/3" A_ro5_sym
./run_all.sh D_tls_q0 D_tls_q1 D_tls_q2 D_tls_q3 D_tls_q4 D_cz_01 D_cz_12 D_cz_13 D_cz_34 D_ro_ctrl10_r3
./run_all.sh D2_tls_q0 D2_tls_q1 D2_tls_q2 D2_tls_q3 D2_tls_q4 D2_cz_01 D2_cz_12 D2_cz_13 D2_cz_34 D2_ro_ctrl20_r3

# 2. 무작위 장치 시나리오 (기본 250 장치; NDEV=150이면 150 장치)
./run_all.sh H2_ln0.4 H5_ln0.4_asym_bad5 H8_heron_mix
NDEV=150 ./run_all.sh H1_ln0.2 H3_ln0.6 H4_ln0.4_asym H6_ln0.4_asym_bad15 H7_bad5_day0.25 H9_heron_select10 H10_heron_driftAB
NDEV=150 ./run_all.sh H11_heron_day0.4 H12_pessimistic
#   한 시나리오만: $PY -I -B s1_run.py <시나리오> <장치 수 또는 캠페인 수, 0 = 기본> 2 10 840

# 3. Aer 독립 재시뮬레이션 (이질 장치 1개, 회로 3개, 각 200,000샷; 음성 대조 2개)
OMP_NUM_THREADS=2 $PY -I -B v1_aer.py 200000   # -> out/v1_aer.json  (logs/v1_aer.log)

# 4. 집계, 표, results.json
$PY -I -B s2_aggregate.py                      # -> out/s2_summary.json  (logs/s2_aggregate.log)
$PY -I -B s4_tables.py                         # -> out/tables.md (RESULTS.md 부록 표)
$PY -I -B s3_results.py                        # -> results.json
```

- 난수: 모든 시드는 `hlib.seed_of(tag)`(sha256 앞 15자리)로 태그에서 정해진다.
  - 장치 i: `hetero|dev|<시나리오>|i`
  - 캠페인: `hetero|camp|<시나리오>|i|<단계>`
  - 사전 job 표본: `hetero|pre|<시나리오>|i|<단계>`
  - 고정 시나리오 덩어리: `hetero|fixed|<시나리오>|<덩어리>`, `hetero|fixedpre|<시나리오>|<덩어리>`
  - 같은 명령은 같은 수치를 낸다.
- 시나리오 정의: `scenarios.py`. 판정 경로: 고정 `w13_campaign_v4_1/protocol/v41sim.run_batch`(`hlib.run_campaigns`). 등록 sha256 `ef50bd3b…4a56487`은 불러올 때 확인한다.
- 수치별 출처:
  - 표 A–G: `out/s2_summary.json` → `out/tables.md`
  - 검증: `out/v0_validate.json`, `out/v1_aer.json`
  - 합계: `results.json`의 `false_certifications_total`

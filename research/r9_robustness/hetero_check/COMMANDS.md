# r9 robustness / hetero_check — 재현 명령 (독립 검증자)

모든 명령은 `/Users/topamini/code/양자연구/research/r9_robustness/hetero_check/`에서 실행한다. CPU는 작업 프로세스 2개(스레드 1개씩)만 쓴다. 호출 한 번은 840 s 이하이고, 끝나지 않으면 같은 명령을 다시 실행해 이어 간다(이미 있는 결과 파일은 건너뛴다).

```zsh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
PY=/Users/topamini/code/양자연구/.venv/bin/python

# 0. 자체 시뮬레이터 검증 -> out/ck_v0.json (logs/ck_v0.log)
$PY -I -B ck_v0.py

# 1. 고정 시나리오 9개(각 2,000 캠페인)와 무작위 시나리오 9개(장치 150-400개), 작업자 2개
./run_worker.sh 0 &      # 로그: logs/run_<시나리오>_w0.log
./run_worker.sh 1 &      # 로그: logs/run_<시나리오>_w1.log
#   한 시나리오만: $PY -I -B ck_run.py <시나리오> <장치 수 또는 캠페인 수> <작업자> 2 840

# 2. 집계와 생산자 수치 비교 -> out/ck_summary.json
$PY -I -B ck_agg.py

# 3. Aer 교차 확인(생산자의 극단 이질 장치, CALT / KF / d5, 각 200,000샷) -> out/ck_v1_aer.json
OMP_NUM_THREADS=2 $PY -I -B ck_v1_aer.py 200000

# 4. results.json
$PY -I -B ck_results.py
```

- 난수: 모든 시드는 `ck_lib.seed_of(tag)`(sha256 앞 15자리, 접두사 `hetero_check|`)로 정한다. 생산자 시드와 겹치지 않는다.
  - 장치 i: `dev|<시나리오>|i`, 장치별 사전 job 표본: `pre|<시나리오>|i`, 캠페인: `camp|<시나리오>|i|<단계>`, 고정 시나리오 덩어리: `fixed|<시나리오>|<덩어리>`.
- 시나리오 정의: `ck_lib.SC`(무작위), `ck_run.fixed_dev`(고정). H9s는 생산자에게 없는 검증자 추가 시나리오다(후보 10개가 같은 날 인자를 공유).
- 생산자 파일은 비교용으로만 읽는다: `../hetero/out/s2_summary.json`, `../hetero/out/runs/*/chunk_*.json`(장치 군집 신뢰구간 재계산), `../hetero/out/v1_aer.json`. `ck_v0.py`의 4번 검사는 생산자 시뮬레이터(`../hetero/hlib.py`)를 비교용으로만 불러온다. 다른 모든 수치는 검증자 코드로 계산했다.

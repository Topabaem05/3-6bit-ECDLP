# r9 robustness / hetero_check — 재현 명령 (독립 검증자)

모든 명령은 `/Users/topamini/code/양자연구/research/r9_robustness/hetero_check/`에서 실행한다. CPU는 작업 프로세스 2개(스레드 1개씩)만 쓴다. 호출 한 번은 840 s 이하이고, 끝나지 않으면 같은 명령을 다시 실행해 이어 간다(이미 있는 결과 파일은 건너뛴다).

```zsh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
PY=/Users/topamini/code/양자연구/.venv/bin/python

# 0. 자체 시뮬레이터 검증 -> out/ck_v0.json (logs/ck_v0.log)
$PY -I -B ck_v0.py

# 1. 실행은 세 단계로 했다(00:50경 공유 기계가 과부하되어 작업자당 CPU가 10-20 %로 떨어졌기 때문). 결과 파일은 장치/덩어리 단위라 단계가 바뀌어도 같은 시드로 이어진다.
./run_worker.sh 0 & ./run_worker.sh 1 &     # 1단계: 고정 9개(각 2,000 캠페인), H8 400대, H5 300대, H9 34대에서 중단(pkill)
./run_worker2.sh 0 & ./run_worker2.sh 1 &   # 2단계: H9 60→100, H9s 60→100, H10 50→80, H2 50, H3 50→60, H6 50, H12 50
./run_worker3.sh 0 & ./run_worker3.sh 1 &   # 3단계: 작업자 0은 먼저 ck_v1_aer.py 30000; H9s 200, H9 200, H10 150, H3 150, H6 100, H12 100
$PY -I -B ck_run.py H12 100 0 2 840; $PY -I -B ck_run.py H6 100 0 2 840   # 3단계 끝: 작업자 1이 끝난 뒤 남은 짝수 장치 보조(동시 2개 이하)
#   최종 장치 수: H2 50, H3 150, H5 300, H6 100, H8 400, H9 200, H9s 200, H10 150, H12 100 (합 1,650대)
#   한 시나리오만: $PY -I -B ck_run.py <시나리오> <장치 수 또는 캠페인 수> <작업자> 2 840

# 2. 집계와 생산자 수치 비교 -> out/ck_summary.json
$PY -I -B ck_agg.py

# 3. Aer 교차 확인(생산자의 극단 이질 장치, CALT / KF / d5, 각 30,000샷, 스레드 1개; run_worker3.sh 0 안에서 실행) -> out/ck_v1_aer.json
$PY -I -B ck_v1_aer.py 30000
#   참고: shot_branching_enable=True로 돌린 20,000샷 시험은 틀린 법칙을 냈다(CALT TVD 0.92) -> out/ck_v1_aer_branching_failed_20000.json. 최종 결과는 분기 끔.

# 4. results.json
$PY -I -B ck_results.py
```

- 난수: 모든 시드는 `ck_lib.seed_of(tag)`(sha256 앞 15자리, 접두사 `hetero_check|`)로 정한다. 생산자 시드와 겹치지 않는다.
  - 장치 i: `dev|<시나리오>|i`, 장치별 사전 job 표본: `pre|<시나리오>|i`, 캠페인: `camp|<시나리오>|i|<단계>`, 고정 시나리오 덩어리: `fixed|<시나리오>|<덩어리>`.
- 시나리오 정의: `ck_lib.SC`(무작위), `ck_run.fixed_dev`(고정). H9s는 생산자에게 없는 검증자 추가 시나리오다(후보 10개가 같은 날 인자를 공유).
- 생산자 파일은 비교용으로만 읽는다: `../hetero/out/s2_summary.json`, `../hetero/out/runs/*/chunk_*.json`(장치 군집 신뢰구간 재계산), `../hetero/out/v1_aer.json`. `ck_v0.py`의 4번 검사는 생산자 시뮬레이터(`../hetero/hlib.py`)를 비교용으로만 불러온다. 다른 모든 수치는 검증자 코드로 계산했다.

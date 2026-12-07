# r9 / coherent_check — 재현 명령

모든 명령은 이 디렉터리(`/Users/topamini/code/양자연구/research/r9_robustness/coherent_check/`)에서 실행한다.
- 시뮬레이션만 한다. IBM, 자격 증명, git을 쓰지 않는다.
- 작업 프로세스는 2개 이하다. `-B`와 `sys.dont_write_bytecode`로 다른 트랙 디렉터리에 `__pycache__`를 쓰지 않는다.
- `referee_sealed/`는 읽지 않는다.
- 생산자 디렉터리 `../coherent/`는 k2, k3, k6, k7에서 비교용으로 읽기만 한다.

```sh
PY=/Users/topamini/code/양자연구/.venv/bin/python
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
cd /Users/topamini/code/양자연구/research/r9_robustness/coherent_check

# 0. 자체 시험 S1–S5 -> out/k0_selftest.json, logs/k0_selftest.log
$PY -I -B k0_selftest.py

# 1. 스캔(점마다 법칙 19개 + 캠페인 2,000회 + 사전 job 20,000표본; out/points/<sha>.json, laws/<sha>.npz; 이어서 실행 가능)
#    K-median과 K-median x1.5는 행 방식(순서 감시 포함)으로 먼저 계산했다(logs/k1_p1.log).
#    나머지는 다항 D0/D1 방식이다. 'EXACT' 대조 2점은 행 방식이다.
$PY -I -B k1_scan.py pre 2 2000     # 사전 job 전용 28점      -> logs/k1_pre.log
$PY -I -B k1_scan.py p1 2 2000      # 기준선, OR/CP/RB, 결합 -> logs/k1_p1b.log
$PY -I -B k1_scan.py p2 2 2000      # 순수, 대조, 먼 점, 혼합, OR+CP, RBx -> logs/k1_p2.log
$PY -I -B k1_scan.py p3 1 2000      # 혼합 부호 세분 0.55/0.6/0.65 -> logs/k1_p3.log

# 2. 거짓 인증 부하 시험(틀린 키가 유리한 법칙, 법칙당 2,000표) -> out/k5_fcstress.json
$PY -I -B k5_fcstress.py 2000

# 3. 생산자 법칙과 비교 -> out/k2_lawcmp.json
$PY -I -B k2_lawcmp.py

# 4. F8 / F9 / 게이트 수 -> out/k4_misc.json
$PY -I -B k4_misc.py

# 5. 집계와 문턱값 -> results_raw.json
$PY -I -B k3_results.py

# 6. 점별 비교 -> out/k6_pointcmp.json
$PY -I -B k6_pointcmp.py

# 7. 판정 -> results.json
$PY -I -B k7_final.py
```

- 난수 시드:
  - 캠페인(행 방식): `sha256("ck|<점 태그>")`.
  - 캠페인(다항 방식): `sha256("ckf|<점 태그>")`.
  - 사전 job: `sha256("ckpre|<점 태그>")`.
  - 부하 시험: 812. F8: 20261208.
- 실행 시간: 이 기계는 다른 작업과 공유했고 부하 평균이 14–100이었다. 행 방식은 점당 약 7분, 다항 방식은 점당 약 0.5–5분이 걸렸다. 사전 job 전용 점은 약 10초가 걸렸다.
- 고정된 상류 파일(읽기만 함):
  - 규칙 S v3와 prereg: `w11lib.rule()`로 sha256을 확인한다.
  - `kfg_v41.py`
  - `prejob_v41.py`: k4에서 sha256 `d015a0e3…`을 확인한다.
  - `campaign_v4_1.json`: sha256 `ef50bd3b…4a56487`을 확인한다.
  - `compile_hdirect.py`와 라이브러리: 라이브러리 sha256을 확인한다.
  - `kf_build.py`

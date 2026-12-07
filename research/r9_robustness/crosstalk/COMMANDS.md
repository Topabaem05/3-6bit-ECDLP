# COMMANDS — r9 robustness / crosstalk

모든 명령은 이 디렉터리(`research/r9_robustness/crosstalk/`)에서 실행한다. 시뮬레이션만 한다. IBM에 아무것도 보내지 않는다. 자격 증명과 git은 쓰지 않는다.
CPU는 2코어 이하로 쓴다(`OMP_NUM_THREADS`, 작업자 2개 이하). `-B`로 바이트코드 쓰기를 끈다(상류 디렉터리 `kf_gap/`, `w8_hdirect/` 등에 `__pycache__`를 만들지 않기 위해서다).

```sh
PY=/Users/topamini/code/양자연구/.venv/bin/python

# 0. 시뮬레이터 자체 점검 (T1–T6) -> out/x0_selftest.json, logs/x0_selftest.log  (약 100 s)
OMP_NUM_THREADS=2 $PY -I -B x0_selftest.py | tee logs/x0_selftest.log

# 1. 시나리오 65개 x 회로 19개의 정확 법칙 -> out/laws/<slug>.npz  (약 10분, 이미 있는 파일은 건너뜀)
OMP_NUM_THREADS=1 $PY -I -B x1_laws.py 2 > logs/x1_laws.log 2>&1

# 2. 법칙 수준의 정확한 값: 클래스 (ii) 여유, f_eq, KF 진단, 사전 job 판정 확률 -> out/x2_exact.json
OMP_NUM_THREADS=2 $PY -I -B x2_exact.py | tee logs/x2_exact.log

# 3. 캠페인 v4.1 끝에서 끝까지 몬테카를로 (1,000개 단위 조각, 다시 시작 가능) -> out/camp/<slug>/c*.npz
#    한 번 실행은 780 s 예산 뒤 새 조각을 시작하지 않는다. 'remaining 0'이 나올 때까지 반복한다.
OMP_NUM_THREADS=1 $PY -I -B x3_campaign.py 2 780 >> logs/x3_campaign.log 2>&1

# 4. 클래스 (ii)가 깨지는 곳: 넓은 정확 법칙 훑기 + 가장 나쁜 법칙 3개에서 키마다 8,192샷 표 2,000개 -> out/x4_worst.json  (약 130 s)
OMP_NUM_THREADS=2 $PY -I -B x4_worst.py 2000 | tee logs/x4_worst.log

# 9. 결과 모음 -> results.json, out/tables.md
OMP_NUM_THREADS=2 $PY -I -B x9_results.py | tee logs/x9_results.log
```

## 각 수치의 출처

| 수치 | 스크립트 | 파일 |
|:--|:--|:--|
| 자체 점검 T1–T6 | `x0_selftest.py` | `out/x0_selftest.json` |
| 시나리오 정의(모든 크기는 가정) | `xtscen.py` | — |
| 키별 정확 법칙 | `x1_laws.py` (`xtlib.law`) | `out/laws/<slug>.npz` |
| 최소 여유, 틀린 키 우위, f_eq, KF I(u;v), 사전 job P(DO_NOT_START), κ 추정 | `x2_exact.py` | `out/x2_exact.json` |
| P(RUN_B), P(B 유효), P(10개 모두), E[정답 인증], 거짓 인증과 95 % 상한, 중단 사유, 원시 거짓 인증과 막은 관문 | `x3_campaign.py` → `xtcamp.summarize` | `out/camp/`, `results.json` |
| 클래스 (ii) 깨짐 영역, 틀린 키 우위, 표당 규칙 S 틀린 키 인증 | `x4_worst.py` | `out/x4_worst.json` |
| 표, 전체 합계(headline) | `x9_results.py` | `out/tables.md`, `results.json` |

x9는 x0, x2, x4의 출력과 캠페인 조각이 모두 있어야 돈다.

난수 씨앗: x4는 `r9xt|x4_worst`, 캠페인 조각마다 `r9xt|<slug>|chunk<i>|T<T>` 문자열의 sha256(앞 15자리 16진수)을 `v41lib.seed_of`로 쓴다. 사전 job 몬테카를로 씨앗은 `r9xt|x2_exact|prejob`이다.

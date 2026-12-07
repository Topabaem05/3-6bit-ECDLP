# V-H7+ 독립 검증자 재현 명령

모든 명령은 이 디렉터리에서 실행한다. CPU는 2코어까지만 썼다(계산 프로세스 동시 2개 이하).

```
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_h7plus_check
P=/Users/topamini/code/양자연구/.venv/bin/python
export OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
```

| 단계 | 명령 | 출력 | RESULTS.md |
|:--|:--|:--|:--|
| 사전 점검 A, B, E, F (설정, 컴파일 회로 = 납품 회로, Aer 시드, 시간) | `$P -I s1_validate.py A,B,E,F` | `out/s1_validate.json` (A·B·E·F 부분은 `out/s1_validate_ABEF.json`에도 사본) | §1 |
| 사전 점검 C (자체 컴파일 회로의 dmsim 법칙 = W8 법칙) | `$P -I s1_validate.py C` | `out/s1_validate.json`, `out/laws/*.npy` | §1 |
| 사전 점검 D (자체 Aer 구성 대 dmsim, 음성 대조 2개) | `CK_OUT=out/s1_validate_D.json $P -I s1_validate.py D` | `out/s1_validate_D.json` | §1 |
| 자체 Aer 개수 (39구성) | `$P -I s2_aer.py 4.8e6 2.4e6 2e5 0 2` 와 `$P -I s2_aer.py 4.8e6 2.4e6 2e5 1 2` (동시) | `out/aer/<설정>/<라벨>/c*.npy` | §2 |
| 58점과 N = 8,192 | `$P -I s3_points.py 20000 3000 0 2` 와 `... 1 2` (동시) | `out/points/*.json`, `out/n8192/*.json` | §3, §4 |
| 법칙 수준 비교와 η | `$P -I s4_configs.py 200` | `out/s4_configs.json` | §2 |
| 사전 작업: 자체 누설 Aer 모형 검증 | `$P -I s5_prejob.py V` | `out/prejob/V_validate.json` | §5 |
| 사전 작업: 정확 법칙과 문턱 재도출 | `$P -I s5_prejob.py X` | `out/prejob/X_exact.json`, `out/prejob/laws/*.npy` | §5 |
| 사전 작업: 자체 Aer 72구성 | `$P -I s5_prejob.py R 1e6 2.5e5 0 2` 와 `... 1 2` | `out/aer_pre/<기제>/<설정>/<회로>/c*.npy` | §5 |
| 사전 작업 분석 (자체 / 생산자 개수) | `$P -I s5_prejob.py A mine`, `$P -I s5_prejob.py A prod` | `out/prejob/A_mine.json`, `out/prejob/A_prod.json` | §5 |
| 공통 난수 가짜 Aer 검사 (F3) | `$P -I s7_crn_check.py R T M 설정:라벨:N` (실제 인자는 RESULTS.md §6) | `out/s7_crn_check.json` | §6 |
| 생산자 규칙 코드 대 고정 규칙 | `$P -I s8_rulecheck.py T` | `out/s8_rulecheck.json` | §3 |
| 집계 | `$P -I s6_aggregate.py` | `results.json` | 전체 |

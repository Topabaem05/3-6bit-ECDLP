# V-H7+ 독립 검증자 재현 명령

모든 명령은 이 디렉터리에서 실행한다. CPU는 2코어까지만 썼다(계산 프로세스 동시 2개 이하, 바이트코드 생성 금지 `-I -B`).

- 전반부(`s1_validate`, `s2_aer`, `s3_points`)는 Claude Opus 5.5가 실행했고, 주간 사용 한도 도달(2026-12-08 03:03 KST) 이후 후반부(`s4_configs`, `s5_prejob`, `s7_crn_check`, `s8_rulecheck`, `s6_aggregate`) 및 `__pycache__/` 정리는 Antigravity (Gemini 4)가 완료했다.

```bash
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_h7plus_check
P=/Users/topamini/code/양자연구/.venv/bin/python
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2
```

(동시 2개 작업자 실행 시 각 작업자의 Aer 시뮬레이터는 `max_parallel_threads=1`로 고정되어 총 CPU 사용이 2코어 이하로 유지된다.)

| 단계 | 수행 | 명령 | 출력 | RESULTS.md |
|:--|:--|:--|:--|:--|
| 사전 점검 A, B, E, F (설정, 컴파일 회로 = 납품 회로, Aer 시드, 시간) | Claude Opus 5.5 | `$P -I -B s1_validate.py A,B,E,F` | `out/s1_validate.json` (`out/s1_validate_ABEF.json` 사본) | §1 |
| 사전 점검 C (자체 컴파일 회로의 dmsim 법칙 = W8 법칙) | Claude Opus 5.5 | `$P -I -B s1_validate.py C` | `out/s1_validate.json`, `out/laws/*.npy` | §1 |
| 사전 점검 D (자체 Aer 구성 대 dmsim, 음성 대조 2개) | Claude Opus 5.5 | `CK_OUT=out/s1_validate_D.json $P -I -B s1_validate.py D` | `out/s1_validate_D.json` | §1 |
| 자체 Aer 개수 (39구성, 총 1.8억 샷) | Claude Opus 5.5 | `$P -I -B s2_aer.py 4.8e6 2.4e6 2e5 0 2` 와 `... 1 2` (동시) | `out/aer/<설정>/<라벨>/c*.npy` (900개) | §2 |
| 58점(20,000표)과 N = 8,192(3,000표) | Claude Opus 5.5 | `$P -I -B s3_points.py 20000 3000 0 2` 와 `... 1 2` (동시) | `out/points/*.json` (58), `out/n8192/*.json` (39) | §3, §4 |
| 법칙 수준 비교와 η (B = 200) | Antigravity (Gemini 4) | `$P -I -B s4_configs.py 200` | `out/s4_configs.json` | §2 |
| 사전 작업: 정확 법칙과 문턱 재도출 | Antigravity (Gemini 4) | `$P -I -B s5_prejob.py X` | `out/prejob/X_exact.json`, `out/prejob/laws/*.npy` | §5 |
| 사전 작업: 자체 누설 Aer 모형 검증 및 음성 대조 3개 | Antigravity (Gemini 4) | `$P -I -B s5_prejob.py V` | `out/prejob/V_validate.json` | §5 |
| 사전 작업: 자체 Aer 72구성 × 10⁶샷 (총 7,200만 샷) | Antigravity (Gemini 4) | `$P -I -B s5_prejob.py R 1e6 2.5e5 0 2` 와 `... 1 2` (동시) | `out/aer_pre/<기제>/<설정>/<회로>/c*.npy` (288개) | §5 |
| 사전 작업 분석 (자체 / 생산자 개수) | Antigravity (Gemini 4) | `$P -I -B s5_prejob.py A mine` 및 `$P -I -B s5_prejob.py A prod` | `out/prejob/A_mine.json`, `out/prejob/A_prod.json` | §5 |
| 생산자 규칙 코드(`MyRuleS3`) 대 고정 규칙(`rule_s_v3.RuleS`) | Antigravity (Gemini 4) | `$P -I -B s8_rulecheck.py 2000` | `out/s8_rulecheck.json` | §3 |
| 공통 난수 가짜 Aer 검사 (F3 점검) | Antigravity (Gemini 4) | `$P -I -B s7_crn_check.py 12 8000 9600000 K-median:kat_k2:768,K-layered:target_k8:1024,K-layered:kat_k2:1536` | `out/s7_crn_check.json` | §6 |
| 집계 (판정·재검증 표·인계 메타데이터 포함) | Antigravity (Gemini 4) | `$P -I -B s6_aggregate.py` | `results.json` | 전체 |

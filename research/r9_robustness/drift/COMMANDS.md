# COMMANDS — r9_robustness / drift (드리프트·비정상성 트랙)

모든 계산은 시뮬레이션이다. IBM 제출, 자격 증명, git은 쓰지 않았다. 바이트코드 쓰기는 껐다(`-B`, `sys.dont_write_bytecode`). 다른 디렉터리의 파일은 sha256을 확인한 뒤 읽기 전용으로 불러온다(`driftlib.PINS`). `referee_sealed/`는 열지 않았다. 회로는 이 트랙이 키로 직접 컴파일했다(`compile_hdirect.compile_public`, Q = [d]G). 파일 ID와 키의 대응은 어디에도 쓰지 않았다.

공통 설정:

```
cd /Users/topamini/code/양자연구/research/r9_robustness/drift
P=/Users/topamini/code/양자연구/.venv/bin/python
```

CPU는 2코어까지만 쓴다. 작업자 2개를 쓰는 스크립트는 `OMP_NUM_THREADS=1`로, 단일 프로세스 스크립트는 `OMP_NUM_THREADS=2`로 돌렸다. 시간은 공유 기계(부하 평균 20–36)에서 잰 값이다.

| 순서 | 명령 | 출력 | 시간 | 내용 |
|--:|:--|:--|--:|:--|
| 0 | `OMP_NUM_THREADS=2 $P -I -B d0_selftest.py` | `out/d0_selftest.json` | 4 s | 고정 파일 해시, 등록 job 구조, 무잡음 법칙(TVD ≤ 1.5e-15), DriftDM = dmsim(차이 ≤ 2.8e-17), 비대칭 판독 = physlib(≤ 6.3e-15), 벡터 분석 = 고정 analyst/kfg(표 36개, 불일치 0) |
| 1a | `OMP_NUM_THREADS=1 $P -I -B d1_margins.py families` | `out/d1_families.json` | 95 s | 클래스 (ii) 여유의 1-모수 주사(SPEC ×f, T1, T2, 판독, 비대칭 판독, e1, e2, 시간, 큐비트별 TLS) |
| 1b | `OMP_NUM_THREADS=1 $P -I -B d1_margins.py random_wide_0` | `out/d1_random_wide_0.json` | 507 s | 넓은 상자 무작위 1,000점(주 1) |
| 1c | `OMP_NUM_THREADS=1 $P -I -B d1_margins.py random_plausible_0` | `out/d1_random_plausible_0.json` | 646 s | 개연 상자 무작위 1,000점 |
| 1d | `OMP_NUM_THREADS=1 $P -I -B d1_margins.py random_tls_0` | `out/d1_random_tls_0.json` | 707 s | 개연 상자 + TLS 큐비트 1개, 1,000점 |
| 1e | `OMP_NUM_THREADS=1 $P -I -B d1_margins.py detuning` | `out/d1_detuning.json` | 75 s | 결맞는 Z 이조(SPEC 밖), 큐비트별 ±1 kHz–500 kHz |
| 1f | `OMP_NUM_THREADS=1 $P -I -B d1_margins.py refine` | `out/d1_refine.json` | 237 s | 개연 상자 안 언덕 오르기(최악 4점, 10회 × 12후보) |
| 2a | `OMP_NUM_THREADS=1 $P -I -B d2_extreme.py` | `out/d2_extreme.json` | 195 s | 클래스 (ii) 밖 법칙 32개, 키별 독립동일 표 1,000개, λ*, 정확한 log E[E] |
| 2b | `OMP_NUM_THREADS=1 $P -I -B d2b_split_attack.py` | `out/d2b_split_attack.json` | 367 s | D0/D1 분할에 맞춘 적대 패턴(표 600,000개) |
| 2c | `OMP_NUM_THREADS=1 $P -I -B d2c_attack_refine.py` | `out/d2c_attack_refine.json` | 408 s | e01 0.35–0.45 근처의 정밀 탐색(표 700,000개) + 확인 4칸 × 4,000표 |
| 2d | `OMP_NUM_THREADS=1 $P -I -B d2d_mix_map.py` | `out/d2d_mix_map.json` | 255 s | 정렬 없는 두 상태 혼합의 거짓 인증 지도(11법칙 × 7λ × 5,000표) |
| 3a | `OMP_NUM_THREADS=1 $P -I -B d3_campaign.py within 1000` | `out/d3_within.json` | 580 s | job 안의 클래스 (ii) 드리프트 12개 시나리오 × 캠페인 1,000개 |
| 3b | `OMP_NUM_THREADS=1 $P -I -B d3_campaign.py ab 1000` | `out/d3_ab.json` | 298 s | Job A/B 잡음 차이 7개 × 1,000 |
| 3c | `OMP_NUM_THREADS=1 $P -I -B d3_campaign.py extreme 1000` | `out/d3_extreme.json` | 570 s | 클래스 (ii) 밖으로의 드리프트 12개 × 1,000 |
| 3d | `OMP_NUM_THREADS=1 $P -I -B d3_campaign.py adv 1000` | `out/d3_adv.json` | 698 s | 적대 행 패턴 16개 × 1,000 |
| 4a | `OMP_NUM_THREADS=1 $P -I -B d4_memory.py part1` | `out/d4_part1.json` | 44 s | 샷 사이 기억(리셋 실패)의 정확한 조건부 법칙 여유 |
| 4b | `OMP_NUM_THREADS=1 $P -I -B d4_memory.py part2` | `out/d4_part2.json` | 52 s | 기억 사슬 몬테카를로(r = 0.01, 0.05, 0.2; 표 400개) |
| 4c | `OMP_NUM_THREADS=1 $P -I -B d4_memory.py part3` | `out/d4_part3.json` | 13 s | 결과 의존(적응) 잡음 몬테카를로(표 400개) |
| 5 | `OMP_NUM_THREADS=2 $P -I -B d5_sensitivity.py` | `out/d5_sensitivity.json` | 13 s | 순서 가드 기대 초과/여유 비, KF-G의 n1·MI(정확 계산) |
| 6 | `OMP_NUM_THREADS=2 $P -I -B d6_witness.py` | `out/d6_witness.json` | 10 s | 거짓 인증 표 하나를 고정 analyst.analyze_table로 다시 판정 |
| 9 | `$P -I -B d9_results.py` | `results.json` | 2 s | 집계(엄격 JSON, 출력 파일 sha256 포함) |

3a–3d는 두 프로세스로 나누어 동시에 돌렸다(`within` 뒤 `ab`, `extreme` 뒤 `adv`). 각 시나리오는 끝날 때마다 저장되고, 다시 실행하면 끝난 시나리오를 건너뛴다(재개 가능). 2a–2d, 1b–1f, 4a는 작업자 2개를 쓴다.

주 1. `out/d1_random_wide_0.json`은 첫 판 `d1_margins.py`가 `d1_random_0.json`이라는 이름으로 썼다. 씨앗 태그(`d1-random-0`), 상자, 난수 호출 순서는 지금 코드의 `random_wide_0`과 같다. 파일 이름과 점 이름(`rand0-i` → `rand-wide0-i`)만 바꾸었고, 그 사실을 파일 안 `relabel_note`에 적었다.

주 2. `out/d3_*.json`의 `markov` 값 일부는 부동소수점 넘침으로 `Infinity`다(파이썬 json은 읽는다). `results.json`은 이것을 문자열 "inf"로 바꾼 엄격 JSON이다.

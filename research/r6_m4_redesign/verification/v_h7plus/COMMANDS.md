# V-H7+ 재현 명령

모든 명령은 이 디렉터리에서 실행한다. CPU는 2코어까지만 쓴다(다른 작업과 기계를 공유함). 모든 단계는 다시 시작할 수 있다: Aer 조각 파일과 s2 작업 파일이 이미 있으면 건너뛴다.

```
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_h7plus
P=/Users/topamini/code/양자연구/.venv/bin/python
export OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
```

## 결과를 만든 명령 (실제로 쓴 인자)

| 단계 | 명령 | 출력 | RESULTS.md |
|:--|:--|:--|:--|
| 파일럿(첫 점만 끝내고 중단) | `$P -I p0_pilot.py 20000 6 1e6,8e6` | `logs/p0_pilot.log` | §7.4 |
| Aer 개수, K-median·K-layered | `$P -I s1_aer.py 9.6e6,9.6e6,2.4e7,4e6 8e5 1 all` (중간에 중단; K-median, K-layered 완료) | `out/aer/<설정>/<라벨>/c*.npy` | §3–§5 |
| Aer 개수, K-median-x1.5 마무리 | `$P -I s1_aer.py 9.6e6,9.6e6,1.6e7,4e6 4e5 1 K-median-x1.5` | 같은 곳 (target_k1–k6 2.4·10⁷, k7 2.0·10⁷, 나머지 1.6·10⁷) | §3–§5 |
| 사전 점검 | `$P -I s0_validate.py A,B,D,F,G` | `out/s0_validate.json`, `out/points.json` | §2 |
| 설정별 비교와 점 | `$P -I s2_analyze.py 20000 6 1 config,point - K-median` (같은 명령을 `K-layered`, `K-median-x1.5`로) | `out/s2/config/*.json`, `out/s2/point/*.json` | §3–§5 |
| 오차 모형 검사 | `$P -I s5_check.py 8 8000` 와 `$P -I s5_check.py 16 8000 b K-layered:target_k8:1024,K-layered:kat_k2:1536` | `out/s5_check.json`, `out/s5_checkb.json` | §5.2 |
| 재현(새 시드) | `$P -I s6_replicate.py 9.6e6 4e5 K-layered:target_k10` | `out/s6_replicate.json` | §3 |
| 사전 작업 Aer | `$P -I s3_prejob.py aer 1e6 4e5 1` | `out/aer_pre/<기제>/<설정>/<회로>/c*.npy` | §6 |
| 사전 작업 비교 | `$P -I s3_prejob.py analyze` | `out/s3_prejob.json` | §6 |
| 사전 작업 재현(새 시드) | `$P -I s8_prejob_replicate.py 1e6 4e5 corner K-median KF0` | `out/s8_prejob_replicate.json` | §6.2 |
| 집계 | `$P -I s4_aggregate.py` | `results.json` | §0 |
| 표 | `$P -I s7_tables.py > out/tables.md` | `out/tables.md` | 표 A–C, E |

- 첫 K-median 점 실행(같은 난수 위 가짜 Aer 포함)의 파일은 `out/s2/point_v1_crn_pseudo/`에 있다. 그중 14개 점 파일을 `out/s2/point/`로 다시 복사해 썼다(P와 델타 SD는 같은 시드라 새 실행과 같다; b2 항만 없다).
- Aer 시드: `hplib.aer_seed(구성 번호, 조각 번호, 계열)` = 계열·10¹⁵ + (번호 + 1)·10¹² + 조각·10⁸. 계열 1 = 본 실행, 2 = 사전 작업, 3 = s6 재현, 4 = s8 재현, 7·8 = s0 D. Aer는 샷 i에 seed + i를 쓰므로 조각의 [seed, seed + 샷) 구간이 겹치지 않는다.
- 표의 공통 난수 시드: `hplib.seed_of("s2crn|<설정>|<라벨>|<N>")`. s0 G, s2, s6이 같은 시드로 같은 dmsim 표를 만든다.
- Aer 개수의 실제 실행 순서(로그 `logs/s1_aer_[a-h].log`): a = `1.2e7,1.2e7,1.2e7 4e5 1 all`(K-median target_k1 조각 7개 뒤 중단), b = 같은 인자 2스레드(조각 4개 더), c = `9.6e6,9.6e6,9.6e6,4e6 8e5 2 all`(K-median 전부, K-layered 일부), e = `9.6e6,9.6e6,2.4e7,4e6 8e5 1 all`(K-layered 나머지, K-median-x1.5 target_k1–k7), g = `9.6e6,1.44e7,2.4e7,4e6 4e5 1 all`(복호 중 중단, 조각 없음), h = 위 표의 마무리 명령. 실행기는 구성의 기존 조각 수를 읽어 다음 조각 번호부터 이어 붙이므로 시드가 겹치지 않는다.
- 조각 크기와 실행 순서를 바꾸면 조각 시드가 바뀌어 개수표 자체는 달라진다(통계적 성질은 같다). 똑같은 수치를 얻으려면 위 순서를 그대로 따라야 한다. 구성의 샷 수는 그 구성 조각 파일들의 개수 합이고 `results.json`의 `configs.per_config`에 있다.

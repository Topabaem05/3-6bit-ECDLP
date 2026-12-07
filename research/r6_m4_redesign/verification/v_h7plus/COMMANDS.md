# V-H7+ 재현 명령

모든 명령은 이 디렉터리에서 실행한다. CPU는 2코어까지만 쓴다(다른 작업과 기계를 공유함).

```
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_h7plus
P=/Users/topamini/code/양자연구/.venv/bin/python
export OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2
```

| 단계 | 명령 | 출력 | 결과의 어느 수치 |
|:--|:--|:--|:--|
| 표본 수 정하기(파일럿) | `$P -I p0_pilot.py 20000 6 1e6,8e6` | `logs/p0_pilot.log` (첫 점만 끝낸 뒤 중단함, §1.4) | 가짜 Aer 표본의 ΔP 산포 |
| Aer 개수(H-direct) | `$P -I s1_aer.py 9.6e6,9.6e6,9.6e6,4e6 8e5 2 all` | `out/aer/<설정>/<라벨>/c*.npy` | 모든 H-direct Aer 수치의 입력 |
| 사전 점검 | `$P -I s0_validate.py A,B,D,F,G` | `out/s0_validate.json`, `out/points.json` | §2 |
| 설정별 비교와 57점 | `$P -I s2_analyze.py 20000 6 2 config,point` | `out/s2/config/*.json`, `out/s2/point/*.json` | §3–§5 |
| 사전 작업 회로 Aer | `$P -I s3_prejob.py aer 2e6 4e5 2` | `out/aer_pre/<기제>/<설정>/<회로>/c*.npy` | §6의 입력 |
| 사전 작업 회로 비교 | `$P -I s3_prejob.py analyze` | `out/s3_prejob.json` | §6 |
| 집계 | `$P -I s4_aggregate.py` | `results.json` | §0 판정표 |

- 모든 단계는 다시 시작할 수 있다. Aer 조각 파일과 s2 작업 파일이 있으면 건너뛴다.
- Aer 시드: `hplib.aer_seed(설정 번호, 조각 번호)` = 계열·10¹⁵ + (번호 + 1)·10¹² + 조각·10⁸. Aer는 샷 i에 `seed + i`를 쓰므로(H7 발견) 조각의 [seed, seed + shots) 구간이 겹치지 않게 했다.
- 표의 공통 난수 시드: `hplib.seed_of("s2crn|<설정>|<라벨>|<N>")`. s0 G와 s2가 같은 시드를 써서 같은 dmsim 표를 만든다.

# COMMANDS — r9 / ldirect_backup_check (L-direct 예비 설계 추적의 독립 확인, 시뮬레이션만)

모든 명령은 이 디렉터리에서 실행한다. CPU는 2코어까지 쓴다(작업 프로세스 2개, BLAS 스레드는 프로세스마다 1개).
IBM에 아무것도 보내지 않았고 자격 증명과 git을 쓰지 않았다. `referee_sealed/`는 열지 않는다(`c1`, `c4`의 감사 훅이 그런 경로를 열면 예외를 낸다).

```
cd /Users/topamini/code/양자연구/research/r9_robustness/ldirect_backup_check
P=/Users/topamini/code/양자연구/.venv/bin/python

OMP_NUM_THREADS=2 $P -I -B c1_laws.py     # 키별 회로(고정 좌표 전용 컴파일러) -> dmsim 정확 법칙, eta*, 마진, 성장률, 납품 법칙과 다중집합 비교 (~45 s)
$P -I -B c5_budget.py                     # cap 규칙, cap 합, R5 비용, 손익분기, v4.2 변형 S (산술, ~1 s)
zsh run_all.sh                            # OC 전체: c2_oc.py를 되풀이해 부른다 (2 프로세스, 재개 가능, ~25 min)
OMP_NUM_THREADS=2 $P -I -B c4_checks.py   # KF-G 자체 구현 = 고정 kfg_v41, 샷 경로 = 개수 경로, 순서 감시 0건, 카나리아 여유 (~10 s)
OMP_NUM_THREADS=2 $P -I -B c4b_og_margin.py  # 순서 감시의 경험적 여유(SD 단위), KF·CAL (~1 min)
$P -I -B c3_summary.py                    # 조각 합치기, H3, 곱 추정, 생산자 값과 비교 (Fisher)
$P -I -B c9_results.py                    # results.json
```

- `c2_oc.py` 단독 실행: `$P -I -B c2_oc.py <L|H> <N> <설정 목록> <설정마다 회수> <시간 예산 s> <프로세스 수 ≤ 2>`. 조각은 250회씩 `out/chunks/`에 원자적으로 쓴다. 조각 시드는 `sha256("r9chk|<등록 sha256 앞 16자>|<설계>|<N>|<설정>|<시작 번호>")`의 앞 8바이트다.
- 생산자 파일은 비교에만 읽는다: `ldirect_backup/out/s4_summary.json`(c3), `laws_*_by_key.npz`(c1, 법칙 비교). 예외 하나: L-direct KF는 납품된 적이 없으므로 생산자의 KF-L 연산 목록 `ldirect_backup/out/kf_ldirect_ops.json`을 읽어 이 확인의 dmsim으로 직접 법칙을 계산해 썼다(RESULTS.md §1).

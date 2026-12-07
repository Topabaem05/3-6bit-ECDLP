# COMMANDS — r9 / ldirect_backup (L-direct 예비 설계 추적, 시뮬레이션만)

모든 명령은 이 디렉터리에서 실행한다. CPU는 2코어까지 쓴다(작업 프로세스 2개, BLAS 스레드 2개).

```
cd /Users/topamini/code/양자연구/research/r9_robustness/ldirect_backup
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2
P=/Users/topamini/code/양자연구/.venv/bin/python

$P -I -B s0_compile.py        # 키별 회로(좌표만 컴파일러), 납품 묶음과 다중집합 비교, 무잡음, 자원 (~1 s)
$P -I -B s1_kf_ldirect.py     # L-direct용 키 무관 대조 KF-L 만들기(시간 맞춤)와 검증, KF0-L (~30 s)
$P -I -B s2_laws.py           # dmsim 정확 법칙(두 설계 × 9 설정, KF 포함), 납품 법칙과 다중집합 비교, 진단 (~25 s)
$P -I -B s5_budget.py         # R5 비용, cap 규칙(v4.1, v4.2 변형 S), N 격자, 사전 job P2 (~1 s)
zsh run_oc.sh main            # OC: L·H × {K-median, K-layered, x1.5, x2, K-good} × 10,000회 (N = 8,192)
zsh run_oc.sh other           # OC: L × {K-slow, K-mcm3, K-mcm5, x2.5} × 4,000회, H × 같은 4개 × 2,000회
zsh run_oc.sh nscan           # OC: L, N = 16,384 / 24,576 / 32,768 / 36,864 / 40,960 (2,000회 또는 1,000회)
$P -I -B s3b_identity.py      # 이 트랙의 판정 경로 = 고정 w11sim 심판 함수 + v4.1 합성, 표 단위 경로와 같음
$P -I -B s4_summary.py        # 조각 합치기, H3 기준, 비교, 기대 QPU 사용량
$P -I -B s9_results.py        # results.json, 누설 검사(납품 ID 0건), 봉인 파일 열기 감사
```

- `run_oc.sh`는 `s3_oc.py`를 되풀이해 부른다. 한 번의 python 실행은 780 s가 지나면 새 조각을 시작하지 않고 끝난다. 끝난 조각(`out/chunks/*.npz`)은 다시 계산하지 않는다(재개 가능). 조각마다 난수 시드는 태그 문자열 `r9ld|<등록 sha256 앞 16자>|<설계>|<N>|<설정>|<시작 번호>`의 sha256에서 나온다.
- 단독 실행: `$P -I -B s3_oc.py L 8192 K-median,K-layered 10000 780 2` (설계 L 또는 H, N, 설정 목록, 설정마다 회수, 시간 예산 s, 작업 프로세스 수 ≤ 2).
- 이 트랙은 `referee_sealed/`를 열지 않는다. 납품 파일은 ID 없이 정렬된 다중집합으로만 비교한다(`s0`, `s2`). 출력은 키 순서이거나 합계다.

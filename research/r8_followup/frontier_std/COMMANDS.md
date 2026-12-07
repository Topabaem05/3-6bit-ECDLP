# COMMANDS — frontier_std (F-B 한계를 r = 11 하드웨어 기준으로 다시 계산)

모든 명령은 이 디렉터리에서 실행한다. Python은 `-I`로 실행하고, 각 스크립트는 자기 디렉터리를 `sys.path`에 넣고 바이트코드 쓰기를 끈다(다른 트랙 디렉터리에 `__pycache__`를 만들지 않음). CPU는 최대 2코어(작업자 2개, 작업자당 BLAS 1스레드)만 쓴다.

```bash
cd /Users/topamini/code/양자연구/research/r8_followup/frontier_std
P='/Users/topamini/code/양자연구/.venv/bin/python -I'

$P t0_selftest.py        # 구현 점검: r = 11에서 rule_s_v3와 비트 단위 동일, r = 13·17 교차 구현 일치, KF-G 동일, 빠른 시뮬레이터 동일, 무잡음 법칙 (약 4분)
$P t2_laws.py 2          # 모든 키 + KF 대리 법칙, 56개 그룹 (작업자 2개, 약 40분)
$P t3_margins.py         # 모든 키의 클래스 (ii) 여유, KF 여유, r = 11 납품 법칙 기준점 (약 1분)
$P t4_power.py 2         # 고정 N 캠페인 검정력과 N 선택 (작업자 2개, 설계마다 수 분 – 수십 분)
$P t5_feasibility.py     # 예산(사전 job 포함 cap 합), 판정, 카나리아 상한, 순서 가드 점검
$P t9_results.py         # results.json, 누설 검사
```

- `t4_power.py`는 설계별 결과를 `out/t4_parts/<설계>.json`에 저장하고, 이미 있는 설계는 건너뛴다(중단 뒤 재개). 특정 설계만 다시 돌리려면 그 파일을 지우고 이름 일부를 인자로 준다. 예: `$P t4_power.py 2 r17_m44`.
- `t2_laws.py`도 `out/t2_laws_index.json`에 있는 그룹은 건너뛴다.
- 난수 시드는 모두 태그 문자열의 sha256에서 정한다(`fs_lib.seed_of`). 같은 명령은 같은 결과를 낸다.
- 위 명령은 IBM에 아무것도 보내지 않는다. 자격 증명, git, 봉인 디렉터리(`referee_sealed/`)를 쓰지 않는다.

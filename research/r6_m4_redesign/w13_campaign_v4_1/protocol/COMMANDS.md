# w13 / PART protocol — 재현 명령

모든 명령은 시뮬레이션만 한다. IBM에 아무것도 제출하지 않는다. 자격 증명, 네트워크, git을 쓰지 않는다.

```
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w13_campaign_v4_1/protocol
PY="/Users/topamini/code/양자연구/.venv/bin/python -I -B"

$PY p0_selftest.py                                  # 출처(PROVENANCE.json), KF-G 동등성, 분할, PUB 순서, 스트레스 법칙   ~3 s
OMP_NUM_THREADS=4 $PY p1_prejob.py                  # 보정 사전 job 회로(circuits/), 정확 법칙, 문턱, 오판·검출력, 비용   ~35 s
$PY p6_budget.py                                    # cap 133/336 재계산, 경로 합, 600 s 사용 계획                       ~1 s
$PY p8_fragment.py                                  # 조각 초안, 허용 목록 초안, 봉인 시드(초안), 시험용 병합 등록          ~1 s
OMP_NUM_THREADS=4 $PY p2_kfg_honest.py 50000        # KF-G 정직 잡음 헛된 STOP, 9개 설정 + 물리 기제                     ~15 s
OMP_NUM_THREADS=1 $PY p3_oc.py 12 20000 4000        # 끝에서 끝까지 OC (rev 1과 v4.1, 같은 표본), 12 작업자               ~3 min
OMP_NUM_THREADS=1 $PY p4_stress.py 12               # kf_gap 스트레스 계열, 반사실 Job B, 12 작업자                       ~4 min
OMP_NUM_THREADS=2 $PY p5_chain.py                   # 고정 도구 + v4.1 감싸개와의 동일성, 변조, 사전 job 판정, 폐포 감사  ~20 s
$PY p8_fragment.py --with-screens                   # 조각에 설계 시뮬레이션 결과 sha256을 넣음
$PY p9_results.py                                   # results.json, 고정 leakscan(0건이어야 함)
```

- 순서: p5는 p8이 만든 `out/test_campaign_v4_1_SIMULATION_ONLY.json`을 읽는다. p8 `--with-screens`는 시험용 병합 등록을 바이트 그대로 다시 쓴다(sha256 `44db837b…6d69fd0`이 `out/p5_chain.json`의 값과 같아야 한다).
- 난수 씨앗은 작업 문자열의 sha256에서 정한다(`v41lib.seed_of`). PUB 순서 시드(초안)는 `referee_sealed/`에 한 번만 만들고 다시 쓰지 않는다. 이 디렉터리는 `.gitignore`(`*`)로 git에서 빠진다. 시뮬레이션 전용이다.
- 모든 단일 실행은 15분보다 훨씬 짧았다(가장 긴 것: p4 212 s, 12 작업자).
- 실행 기록: `logs/`. 단계별 결과: `out/`.

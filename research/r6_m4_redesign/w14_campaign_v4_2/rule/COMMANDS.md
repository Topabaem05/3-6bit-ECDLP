# COMMANDS — w14 / PART rule (캠페인 v4.2, H-D7 항목 (3))

모든 명령은 이 디렉터리(`research/r6_m4_redesign/w14_campaign_v4_2/rule/`)에서 실행했다. 파이썬은 `/Users/topamini/code/양자연구/.venv/bin/python -I -B`(격리 모드, 바이트코드 쓰지 않음)다. 시뮬레이션만 했고 IBM에 아무것도 내지 않았다. 자격 증명, 네트워크, git을 쓰지 않았다.

```text
PY="/Users/topamini/code/양자연구/.venv/bin/python -I -B"

# 0. 상류 트랙(w8–w13, kf_gap, verification) 파일 sha256 스냅샷 (봉인 경로는 크기만)
$PY r0_snapshot.py start                                   # logs/upstream_snapshot_start.json

# 1. 규칙 모듈 자체 시험: 정확 귀무(루크 다항식·영구식·10! 전수 열거), 규칙 (a) 보조정리, 입력 검사   (~35 s)
OMP_NUM_THREADS=4 $PY r1_selftest.py > logs/r1_selftest.log  # out/r1_selftest.json

# 2. 끝에서 끝까지 시뮬레이션 (v4.1 경로 + 규칙 (a), (b))
OMP_NUM_THREADS=1 $PY r2_sim.py honest 13 > logs/r2_honest.log   # out/r2_honest.json   (~3 분, 84,000 캠페인 + H0 사후 계열)
OMP_NUM_THREADS=1 $PY r2_sim.py stress 13 > logs/r2_stress.log   # out/r2_stress.json   (~6 분, 135,000 캠페인)

# 3. 등록 조각 초안 (자체 시험 통과와 모듈 sha256 일치를 확인한 뒤 씀)
$PY r8_fragment.py                                          # campaign_v4_2_rule_fragment.json

# 4. 끝 스냅샷, 누설 검사, 결과 수집
$PY r0_snapshot.py convert start                            # (한 번) 첫 판의 원시 sha256을 요약값 형식으로 바꿈: 누설 검사기가
                                                            #   ID 이름 QASM 파일의 원시 sha256을 봉인 속성으로 보았기 때문
$PY r0_snapshot.py end                                      # logs/upstream_snapshot_end.json (요약값 형식)
$PY r9_results.py                                           # results.json, out/r9_leakscan.json
```

- `r2_sim.py`는 w13 PART protocol의 `p3_oc.py`·`p4_stress.py`와 같은 난수 꼬리표를 쓰는 칸에서 v4.1 결과가 `out/p3_oc.json`·`out/p4_stress.json`과 같은지 확인한다(`reproduces_w13`).
- 첫 실행(규칙 모듈에 도우미 함수와 키 집합 검사를 더하기 전)의 출력은 `logs/first_run/`에 남겼다. 같은 난수이므로 집계가 같다. 최종 출력은 두 번째 실행이고, 그 실행이 쓴 모듈 sha256이 `out/r2_*.json`의 `rule_module_sha256`에 있다.
- 상류 코드(`w13_campaign_v4_1/protocol/v41sim.py`, `v41lib.py`, `kfg_v41.py`)는 제자리에서 읽기 전용으로 불러왔다(sha256 고정: `sim42.UPSTREAM_PINS`). `v41sim.simulate_job` 감싸개는 이 프로세스 메모리 안에서만 바뀐다. 파일은 바꾸지 않았다.
- 봉인 대응표는 v4.1 시뮬레이터의 심판 역할 코드(`v41lib.Truth` → `w11lib.sealed_truth`)와 고정 누설 검사기(`w10_tools/leakscan.py`)를 거쳐서만 읽었다. 결과 파일은 집계값이거나 키 순서다.

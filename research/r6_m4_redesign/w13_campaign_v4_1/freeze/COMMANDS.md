# w13 / PART freeze — 재현 명령

모두 시뮬레이션이다. IBM에 아무것도 제출하지 않는다. 자격 증명과 git을 쓰지 않는다. 각 명령은 1분 안에 끝났다(이 기계 기준).

```bash
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w13_campaign_v4_1/freeze
P=/Users/topamini/code/양자연구/.venv/bin/python

$P -I -B f0_snapshot.py before                 # 읽기 전용 트리(w8–w12, verification, kf_gap, 다른 w13 파트)의 집계 해시 (작업 전)
$P -I -B f1_seed.py                            # Job B 순서 시드를 저장소 밖 봉인 파일에 뽑고 약속값만 기록 (있으면 검증만)
$P -I -B f3_freeze.py                          # 등록 조립·검사·동결 (바뀐 내용은 --revise "이유" 없이는 거부)
OMP_NUM_THREADS=2 $P -I -B f4_chain.py         # 동결 등록으로 끝에서 끝까지 시뮬레이션, 변조, 사전 job 판정 (~25 s)
$P -I -B f0_snapshot.py after                  # 읽기 전용 트리 집계 해시 (작업 뒤)
$P -I -B f5_leakscan.py                        # 고정 leakscan: w13 전체 + 분석자 허용 목록 원본
$P -I -B f9_results.py                         # results.json + results.json 자체 누설 검사
```

- 로그: `logs/*.log`. 출력: `out/*.json`(ID·키·시드 없음).
- `f1_seed.py`는 한 번만 시드를 뽑는다. 봉인 파일 `~/r6_sealed_campaign_v4_1/referee_sealed/pub_order_seed_v4_1.json`이 있으면 약속값이 열리는지만 확인한다. 이 파일을 지우고 다시 돌리면 새 시드가 나오고 등록의 약속값과 맞지 않게 된다(그러면 등록 개정이 필요하다).
- `f3_freeze.py`를 다시 돌리면 같은 내용일 때 "unchanged"를 출력한다. 입력(기준 등록, protocol 조각, 고정 파일)이 바뀌었으면 거부한다.
- 등록 sha256 확인: `shasum -a 256 ../campaign_v4_1.json` → `../campaign_v4_1.sha256`의 값.

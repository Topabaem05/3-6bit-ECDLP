# V-eval4 / H2 — 재현 명령

모두 시뮬레이션이다. IBM 제출, 자격 증명, 네트워크, git을 쓰지 않는다. 파이썬은 항상 `-I`로 실행한다.

```sh
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval4_parts/H2
PY=/Users/topamini/code/양자연구/.venv/bin/python
shasum -a 256 ../../../w13_campaign_v4_1/campaign_v4_1.json      # 시작 sha256 -> sha256_start.txt
$PY -I h2_01_pins.py          > logs/h2_01_pins.log           # 등록 해시 88개 필드 전수, 교차 확인 (~1 분)
$PY -I h2_02_consts.py        > logs/h2_02_consts.log         # 상수 일관성, 내장 상수 (~5 초)
$PY -I h2_03_tamper.py        > logs/h2_03_tamper.log 2>&1    # 변조 시험 (임시 사본: 스크래치 패드, ./tmp_audit_mirror; 끝나면 지움)
$PY -I h2_04_leak.py          > logs/h2_04_leak.log 2>&1      # 저장소 전체 누설 검사 (~2 분)
$PY -I h2_05_leak_controls.py > logs/h2_05_leak_controls.log  # 검출기 양성·음성 대조
$PY -I h2_06_hash_recovery.py > logs/h2_06_hash_recovery.log  # ID별 회로 해시로 키 복원 가능성 (개수만)
$PY -I h2_09_results.py       > logs/h2_09_results.log        # results.json, 자기 디렉터리 재검사, 끝 sha256 -> sha256_end.txt
```

- 봉인 시드 파일(`~/r6_sealed_campaign_v4_1/referee_sealed/pub_order_seed_v4_1.json`)과 봉인 manifest(`w8_hdirect/referee_sealed/sealed_manifest.json`)는 메모리 안에서만 읽는다. 시드, 순서, ID와 키의 관계는 어떤 파일에도 쓰지 않는다.
- 진행 중인 다른 검증자 파일은 실행 시점에 따라 개수가 달라질 수 있다.

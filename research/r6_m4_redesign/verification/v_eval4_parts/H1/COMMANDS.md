# V-eval4 H1 — 재현 명령

```sh
P=/Users/topamini/code/양자연구/.venv/bin/python
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval4_parts/H1
shasum -a 256 ../../../w13_campaign_v4_1/campaign_v4_1.json      # 시작 해시 (ef50bd3b…a56487)
$P -I -B h1_a_pins.py      2>&1 | tee logs/h1_a_pins.log        # A: 고정값·바이트 동일성 (<1 s)
$P -I -B h1_b_delivery.py  2>&1 | tee logs/h1_b_delivery.log    # B: 파싱 2경로, 법칙 3경로, 블록 2경로, 컴파일러 대조, 돌연변이 (~22 s)
$P -I -B h1_c_prejob.py    2>&1 | tee logs/h1_c_prejob.log      # C: 사전 job 회로 KF0/CALZ/CALT/CALZXT (~2 s)
$P -I -B h1_results.py     2>&1 | tee logs/h1_results.log       # 종합, 자체 누설 검사, 끝 해시
shasum -a 256 ../../../w13_campaign_v4_1/campaign_v4_1.json      # 끝 해시 (같아야 함)
```

- `-B`와 `sys.dont_write_bytecode = True`로 생산자 디렉터리(w8_hdirect, w13 protocol)에 `__pycache__`를 쓰지 않는다.
- 환경: Python 3.11 venv, qiskit 2.6.3, numpy 2.4.6. 네트워크와 IBM 접속은 쓰지 않는다.

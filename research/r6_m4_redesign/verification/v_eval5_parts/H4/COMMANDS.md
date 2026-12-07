# V-eval5 H4 실행 명령

모든 명령은 이 디렉터리(`verification/v_eval5_parts/H4/`)에서 실행했다. 파이썬은 `/Users/topamini/code/양자연구/.venv/bin/python -I`(격리 모드)다. 네트워크와 IBM 호출은 없다.

```sh
# 등록 해시 (시작과 끝)
shasum -a 256 ../../../w14_campaign_v4_2/campaign_v4_2.json
#   6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3 (시작과 끝이 같음)

# 1. 등록 파일만 읽는 정확 재계산 (경로, R5 비용, 손익분기, caps_rule, 규칙 W 표, 음성 대조)
/Users/topamini/code/양자연구/.venv/bin/python -I h4_recompute.py | tee out_h4_recompute.log      # 1 s 미만

# 2. 문장에서 다시 구현한 규칙 U1/U2/H/W로 DFS(시도 하나)와 무작위 창 160,000개를 돌리고,
#    고정 budget_v42.py(해시 검사 뒤 불러옴)와 결정을 비교하고 U1/C5 탐침을 돌림
/Users/topamini/code/양자연구/.venv/bin/python -I h4_rules_sim.py | tee out_h4_rules_sim.log      # 약 19 s

# 3. HONOUR 밖 상한(B 상한 무시)과 R5 기록 비율에서의 경로 합
/Users/topamini/code/양자연구/.venv/bin/python -I h4_extra.py | tee out_h4_extra.log              # 1 s 미만
```

- 난수 씨앗: `h4_rules_sim.py`는 `random.Random(20261208)`을 쓴다.
- 읽기만 한 파일:
  - `w14_campaign_v4_2/campaign_v4_2.json`
  - `w14_campaign_v4_2/integrate/chain/guide/probe_circuits/probe_manifest.json`(sha256이 등록 고정값과 같음)
  - `w14_campaign_v4_2/integrate/chain/protocol42/budget_v42.py`(비교용으로 불러옴)
  - `w13_campaign_v4_1/campaign_v4_1.json`(v4.1 형식 수용 시험)
  - 대조용 코드 읽기: `s3_probe.py`, `hwlib.py`, `s0_preflight.py`, `s3c_calib.py`, `prejob_v41.py`
- 고치거나 봉인 파일을 읽은 일은 없다.

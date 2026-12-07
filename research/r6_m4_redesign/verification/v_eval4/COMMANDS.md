# V-eval4 판정자 — 재현 명령

모든 명령은 시뮬레이션만 한다. 네트워크, 자격 증명, git을 쓰지 않는다. 각 명령은 몇 초에서 1분 안에 끝난다.

```sh
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval4
PY=/Users/topamini/code/양자연구/.venv/bin/python   # 아래에서 "$PY" -I -B 로 실행

"$PY" -I -B j1_sha.py       > logs/j1_sha.log        # 부분 7개의 등록 sha256 기록 = 디스크 (out/j1_sha.json)
"$PY" -I -B j2_h7_carry.py  > logs/j2_h7_carry.log   # H7 이월 조건: 회로·고정값·블록이 rev 1과 같음 (out/j2_h7_carry.json)
"$PY" -I -B j3_kfg_aer.py   > logs/j3_kfg_aer.log    # 고정 KF-G를 rev 1 Aer KF 법칙과 정확 법칙에서 (out/j3_kfg_aer.json, 시드 20261207_4)
"$PY" -I -B j4_leak.py      > logs/j4_leak.log       # ID별 회로 해시 누설 재확인 + 자체 검사 (out/j4_leak.json, 개수만)
"$PY" -I -B j9_results.py                            # results.json
```

- 입력(읽기만): `w13_campaign_v4_1/campaign_v4_1.json`(+ `.sha256`, `_revisions.json`), `w11_campaign_v4/campaign_v4.json`, `verification/v_eval4_parts/H*/`, `verification/v_eval3/out/e8_aer_counts.npz`, `verification/v_eval3/out/e3_laws.npz`, `verification/v_eval3_parts/H7/RESULTS.md`, `w8_hdirect/qasm/`(manifest와 파일 해시), `w8_hdirect/ops/`, `w8_hdirect/ldirect/`(해시만, 메모리 안).
- 고정 모듈: `w13_campaign_v4_1/protocol/kfg_v41.py`만, sha256 = 등록 `kf_g.module_sha256` = pins 확인 뒤 해시한 바이트를 compile해서 실행.
- 봉인 파일은 열지 않는다. 출력에는 파일 ID, ID별 해시, ID와 키의 대응이 없다.

# H4 재현 명령 (V-eval4 파트 H4, 2026-12-07)

모든 명령은 이 디렉터리(`research/r6_m4_redesign/verification/v_eval4_parts/H4/`)에서 실행한다. 시뮬레이션과 산술만 한다. IBM에는 아무것도 보내지 않는다. 봉인 파일은 읽지 않는다.

```sh
PY=/Users/topamini/code/양자연구/.venv/bin/python
SHA=ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487   # campaign_v4_1.json

# 0. 시작 해시 기록
(cd ../../.. && { date '+%Y-%m-%dT%H:%M:%S%z'; shasum -a 256 w13_campaign_v4_1/campaign_v4_1.json w11_campaign_v4/campaign_v4.json \
  w13_campaign_v4_1/protocol/out/p6_budget.json w10_tools/budget/budget.py \
  w13_campaign_v4_1/package/tools/budget/budget_hw.py w13_campaign_v4_1/protocol/prejob_v41.py; }) > logs/h0_start_hashes.log

# 1. 독립 재계산 (생산자 코드 import 없음, 표준 라이브러리, 유리수 산술)
$PY -I -B h4_budget.py   $SHA | tee logs/h4_budget.log      # -> out/h4_budget.json
# 2. 독립 회로 길이 교차 확인 (ASAP, 보고용)
$PY -I -B h4_duration.py      | tee logs/h4_duration.log    # -> out/h4_duration.json
# 3. 생산자 출력·도구와 비교 (생산자 코드는 비교용으로만, sha256 확인 뒤 원위치에서 import, 바이트코드 쓰기 끔)
$PY -I -B h4_compare.py  $SHA | tee logs/h4_compare.log     # -> out/h4_compare.json (+ out/diag/ 진단용 사본)
# 4. 종합
$PY -I -B h4_results.py  $SHA | tee logs/h4_results.log     # -> results.json

# 5. 끝 해시 기록
(cd ../../.. && { date '+%Y-%m-%dT%H:%M:%S%z'; shasum -a 256 w13_campaign_v4_1/campaign_v4_1.json; }) > logs/h9_end_hashes.log
```

실행 시간: 단계마다 1초 미만.

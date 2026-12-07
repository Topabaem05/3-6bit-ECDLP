# PART caps 재현 명령 (캠페인 v4.2 초안, 결정 H-D7 (2), 2026-12-07)

모든 명령은 이 디렉터리(`research/r6_m4_redesign/w14_campaign_v4_2/caps/`)에서 실행한다. 산술과 시뮬레이션만 한다. IBM에는 아무것도 보내지 않는다. 자격 증명과 봉인 파일은 쓰지 않는다. 바이트코드를 쓰지 않는다(`-B`).

```sh
PY=/Users/topamini/code/양자연구/.venv/bin/python

# 0. 입력 해시 기록, 고정 w10 budget.py를 vendor/로 복사(sha256 = 등록 핀 확인)
{ date '+%Y-%m-%dT%H:%M:%S%z'; $PY -I -B c0_provenance.py; } 2>&1 | tee logs/c0_provenance.log    # -> vendor/, out/c0_inputs.json

# 1. 변형 S / P와 민감도: cap, R5 비용, 손익분기, 경로표, 선택 (고정 함수 + 정확한 유리수 재계산)
{ date '+%Y-%m-%dT%H:%M:%S%z'; $PY -I -B c1_caps.py; } 2>&1 | tee logs/c1_caps.log               # -> out/c1_caps.json

# 2. 초안 규칙(budget_rules_v42.py)의 전수 조합 시험, 반복 분석, 음성 대조 N1-N6 (약 10 s)
{ date '+%Y-%m-%dT%H:%M:%S%z'; $PY -I -B c2_sweep.py; } 2>&1 | tee logs/c2_sweep.log             # -> out/c2_sweep.json

# 3. 초안 등록 조각(예산 부분). c1/c2가 같은 등록과 같은 규칙 파일에서 나왔는지, 인용 수치가 바뀌지 않았는지 확인
{ date '+%Y-%m-%dT%H:%M:%S%z'; $PY -I -B c3_fragment.py; } 2>&1 | tee logs/c3_fragment.log       # -> out/campaign_v4_2_budget_fragment_DRAFT.json

# 9. 종합, 검사, 파일 sha256, PUB ID 누설 검사
{ date '+%Y-%m-%dT%H:%M:%S%z'; $PY -I -B c9_results.py; } 2>&1 | tee logs/c9_results.log         # -> results.json
```

순서가 중요하다: c3은 c1·c2 출력을, c9는 c1·c2·c3 출력을 읽는다. `budget_rules_v42.py`를 고치면 c2부터 다시 돌린다(c3이 규칙 파일 sha256 불일치를 거부한다).

기록용 파일(다시 만들지 않음): `logs/budget_rules_v42_draft1_with_dead_zone.py.txt`(초안 1 규칙), `out/c2_sweep_draft1_dead_zone.json`, `logs/c2_sweep_draft1_dead_zone.log`(초안 1의 데드 존 결과). 이 기록은 초안 1을 현재 c2_sweep.py로 다시 돌린 것이 아니라 그때의 c2 판으로 돌린 결과다.

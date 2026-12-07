# V-eval5 판정자 — 실행한 명령

모든 명령은 읽기 전용이다. 쓰기는 `verification/v_eval5/` 안에서만 했다. `-B`로 바이트코드를 쓰지 않았다.

```bash
R6=/Users/topamini/code/양자연구/research/r6_m4_redesign
PY=/Users/topamini/code/양자연구/.venv/bin/python

# 1. 디스크의 등록 sha256 (시작 2026-12-07T17:32:05Z)
shasum -a 256 $R6/w14_campaign_v4_2/campaign_v4_2.json $R6/w13_campaign_v4_1/campaign_v4_1.json
cat $R6/w14_campaign_v4_2/campaign_v4_2.sha256

# 2. 부분 결과의 등록 sha256 기록 대조 (H1H2, H3H5, H4, H6, H8, REHEARSE의 results.json)
#    registration / campaign_sha256_* / registration_sha256_* 필드를 읽음

# 3. 판정자 자체 확인 j1-j4 (약 10 s)
cd $R6/verification/v_eval5 && $PY -I -B j_checks.py      # -> out/j_checks.json

# 4. 탐침 F8 코드와 등록 문장 확인 (읽기)
sed -n 150,220p $R6/w14_campaign_v4_2/integrate/chain/guide/ref/s3_probe.py
grep -n "def cal_check" -A 25 $R6/w10_tools/analyst/analyst.py
cat $R6/w14_campaign_v4_2/integrate/chain/guide/probe_circuits/PRB_PAT.qasm

# 5. 고정 안내서 머리말, 인스턴스 재사용 문장(216행), -B 사용 수
shasum -a 256 $R6/w14_campaign_v4_2/integrate/chain/guide/OPERATOR_GUIDE_KO.md
sed -n 205,225p $R6/w14_campaign_v4_2/integrate/chain/guide/OPERATOR_GUIDE_KO.md
grep -c '\$PY -I ' $R6/w14_campaign_v4_2/integrate/chain/guide/OPERATOR_GUIDE_KO.md   # 86
grep -c '\-I -B'   $R6/w14_campaign_v4_2/integrate/chain/guide/OPERATOR_GUIDE_KO.md   # 3

# 6. w14 안 바이트코드 찾기 (지우지 않음)
find $R6/w14_campaign_v4_2 -name "__pycache__" -o -name "*.pyc"

# 7. results.json 작성 시 등록 sha256 다시 확인 (끝 2026-12-07T17:36:29Z, 같은 값)
```

- 봉인 디렉터리, 봉인 대응표, 시드 파일은 열지 않았다. 출력에 PUB ID, 키, 시드가 없다.
- 안전 분류기가 거부한 명령은 없다.

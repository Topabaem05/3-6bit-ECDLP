# V-eval6 H4/H6 독립 검증 실행 명령 기록

모든 Python 실행은 `-I -B` 및 `PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2` 환경에서 수행했다. IBM 접속·자격증명 읽기·git 명령은 일절 실행하지 않았다.

## 1. 대상 동결 파일 SHA-256 확인 및 작업 디렉터리 생성

```zsh
mkdir -p /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H4H6
shasum -a 256 \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/campaign_v4_3.json \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/analyst_allowlist_v4_3.json
```

관측 결과:
- `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48  campaign_v4_3.json`
- `d865c36b03d4f004667b4c0f0c72d305f110d71262ddb91c45851c6bab561004  analyst_allowlist_v4_3.json`

## 2. H4 독립 검증 스크립트 실행

```zsh
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H4H6/verify_h4.py
```

산출물: `verification/v_eval6_parts/H4H6/h4_raw.json` (종료 코드 `0`).

## 3. H6 독립 검증 스크립트 실행 (빈 디렉터리 + `sys.addaudithook` + `s4f_analyst.py` C3)

```zsh
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H4H6/verify_h6.py
```

산출물: `verification/v_eval6_parts/H4H6/h6_raw.json` (종료 코드 `0`; 내부 `finally`에서 `/tmp/v43_eval6_h4h6_*` 자동 삭제).

## 4. 통합 `results.json` 생성

`h4_raw.json`과 `h6_raw.json`을 결합해 `verification/v_eval6_parts/H4H6/results.json` 생성 (`verdicts: {"H4": "MET", "H6": "MET"}`).

## 5. 사후 정리 및 바이트코드·임시 디렉터리 위생 검사

```zsh
echo "TMP_LEFTOVERS=$(find /tmp -maxdepth 1 -name 'v43_eval6_h4h6_*' | wc -l | tr -d ' ')"
echo "W15_H4H6_PYC=$(find /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3 /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H4H6 \( -name '__pycache__' -o -name '*.pyc' -o -name '*.pyo' \) | wc -l | tr -d ' ')"
echo "RECENT_PYC_30MIN=$(find /Users/topamini/code/양자연구/research/r6_m4_redesign \( -name '__pycache__' -o -name '*.pyc' -o -name '*.pyo' \) -mmin -30 | wc -l | tr -d ' ')"
```

관측 결과: `TMP_LEFTOVERS=0`, `W15_H4H6_PYC=0`, `RECENT_PYC_30MIN=0`.

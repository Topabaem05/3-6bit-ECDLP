# H6 (v4.1) 검증 명령

작업 디렉터리: `/Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval4_parts/H6`
Python: `/Users/topamini/code/양자연구/.venv/bin/python -I -B` (R1). R2는 `h6_run.py`가 scratch에 만듭니다(같은 uv CPython 3.11.16, numpy 2.4.6 바이트 복사, 내려받기 없음).
scratch 작업 디렉터리(저장소 밖): `/private/tmp/claude-501/s/460337186513/scratchpad/h6v41`

```
PY=/Users/topamini/code/양자연구/.venv/bin/python
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval4_parts/H6

# 0. 시작 sha256 기록 (start_sha.json; 09:54:34 UTC에도 같은 값 확인)
shasum -a 256 ../../../w13_campaign_v4_1/campaign_v4_1.json

# 1. 정적 확인: 고정값, AST, JSON ID 구조, 금지 파일 sha256 대조, 봉인 디렉터리(이름·크기만)
$PY -I -B h6_static.py out/h6_static.json            > logs/h6_static.log 2>&1

# 2. 모든 실행: 깨끗한 실행 16회(감사 13회 + 감사 없는 CLI 3회), sandbox, 검출기 자체 시험 2회, 변조 27건,
#    생산자 referee_v41.kfg_check 비교. 약 10초.
$PY -I -B h6_run.py /private/tmp/claude-501/s/460337186513/scratchpad/h6v41 out/h6_raw.json > logs/h6_run.log 2>&1

# 3. 판정과 results.json
$PY -I -B h6_report.py out/h6_raw.json out/h6_static.json results.json > logs/h6_report.log 2>&1

# 4. 끝 sha256 기록 (end_sha.json; 등록 파일, 허용 목록, 고정 구성원 6개)
# 5. scratch의 합성 decode_*.json / kfg_*.json 109개 삭제(합성 키 4와 등록 ID가 짝지어진 파일이므로 남기지 않음)
```

- 감사 장치 `h6_driver.py`는 `h6_run.py`가 scratch의 `harness/`로 복사해서 `python -I -B`로 실행합니다(분석자 디렉터리 밖).
- sandbox 프로필: `(allow default) (deny network*) (deny file-read* file-write* (subpath 저장소 NFC) (subpath 저장소 NFD) (subpath ~/r6_sealed_campaign_v4_1))`. 파일은 scratch의 `sandbox_deny_repo.sb`.
- 각 실행의 감사 로그 원본(`*.log.json`)은 scratch의 `runs_20261207_191154/`에 있습니다. 경로와 사건만 담고 파일 ID는 없습니다.

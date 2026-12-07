# V-eval5 H6 — 실행한 명령

모든 명령은 `PY=/Users/topamini/code/양자연구/.venv/bin/python`, `H6=research/r6_m4_redesign/verification/v_eval5_parts/H6`에서 `-I -B`로 실행했다. scratch = `/private/tmp/claude-501/s/460337186513/scratchpad/h6v5`(저장소 밖, 끝에 지움).

```sh
# 0. 시작 sha256 (start_sha.json)
$PY -I -B -c "...sha256(w14_campaign_v4_2/campaign_v4_2.json) == campaign_v4_2.sha256..."

# 1. 정적 확인: 고정값, C3 규칙 문장, AST, ID-키 짝, 금지 범주 파일, 런타임 경로 훅 -> out/static.json
$PY -I -B $H6/h6_static.py

# 2. 깨끗한 디렉터리 실행 14회 + 검출기 자체 시험 3회 -> out/clean.json, logs/clean_*.json
#    (R2 런타임: uv CPython 3.11.16 -m venv --without-pip + numpy 2.4.6 바이트 복사; sandbox-exec 프로필은 h6_clean.profile())
$PY -I -B $H6/h6_clean.py

# 3. C3 거부 묶음 47건 + 바이트코드 공격 효력 확인 7건 -> out/c3.json
$PY -I -B $H6/h6_c3.py

# 4. 등록 운영 경로 25건 (s0_preflight --rehearsal, 미끼 봉인 대응표·시드; s4f prepare/run/pack) -> out/chain.json
$PY -I -B $H6/h6_chain.py
#    내부 호출 예:
#    $PY -I -B w14_campaign_v4_2/integrate/chain/guide/ref/s0_preflight.py --ws <scratch>/chain/ws_base --rehearsal \
#        --campaign <등록> --campaign-sha256 6a727ddac8c7...df3 --seed-file <미끼> --sealed-map <미끼>
#    $PY -I -B .../s4f_analyst.py --ws <사본> prepare --job A
#    $PY -I -B .../s4f_analyst.py --ws <사본> run --job A [--python <래퍼>]

# 5. 범위 탐침 K26 (record), K27/K27m (검사기 쪽 바이트코드, 바이트 동일 사본은 $H6/work/ 아래에 만들고 끝에 지움) -> out/chain2.json
$PY -I -B $H6/h6_chain2.py

# 6. 집계, 끝 sha256 -> results.json, end_sha.json
$PY -I -B $H6/h6_report.py

# 7. 가이드 호출 수 확인
grep -c '$PY -I $G/' w14_campaign_v4_2/integrate/chain/guide/OPERATOR_GUIDE_KO.md     # 77줄 (h6_report: 86회)
grep -c '$PY -I -B $G/' w14_campaign_v4_2/integrate/chain/guide/OPERATOR_GUIDE_KO.md  # 1

# 8. 보호 트리 확인 (w8–w14, kf_gap: 이 검증 시작 뒤 바뀐 파일)
find w8_hdirect w9_rules3 w10_tools w11_campaign_v4 w12_hw_package w13_campaign_v4_1 w14_campaign_v4_2 kf_gap \
     -newer $H6/start_sha.json
#    -> w14_campaign_v4_2/integrate/chain/protocol42/__pycache__/budget_v42.cpython-311.pyc (01:49:12 KST; 이 검증의
#       체인 호출보다 앞섬, 이 검증이 만든 것 아님; 그대로 둠)

# 9. scratch 정리 (합성 샷, 합성 decode 출력, 작업 공간)
rm -rf /private/tmp/claude-501/s/460337186513/scratchpad/h6v5 /private/tmp/claude-501/s/460337186513/scratchpad/sbtest
```

출처와 복사:
- 분석자 디렉터리의 구성원은 `analyst_allowlist_v4_2.json`의 `source`에서 바이트 복사했다(복사 전후 sha256 = 허용 목록).
- K27 사본: `w14_campaign_v4_2/integrate/chain/guide/ref/s4f_analyst.py`(f5057b11…), `hwlib.py`(fd825c81…)를 `$H6/work/chaincopy/guide/ref/`에 복사했다(sha256 = 등록 고정값, 스크립트가 확인). 시험 뒤 `work/`를 지웠다.
- 생산자 파일은 하나도 바꾸지 않았다.

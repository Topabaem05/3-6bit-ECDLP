# guide 파트 — 재현 명령

IBM에는 아무것도 제출하지 않는다. 자격 증명을 쓰지 않는다. git을 쓰지 않는다. 작업 공간은 저장소 밖(스크래치)에 둔다.

```bash
P=/Users/topamini/code/양자연구/.venv/bin/python
R6=/Users/topamini/code/양자연구/research/r6_m4_redesign
G=$R6/w13_campaign_v4_1/package/guide
S=/private/tmp/claude-501/s/460337186513/scratchpad          # 저장소 밖의 스크래치 (다른 기계에서는 아무 임시 디렉터리)
export OMP_NUM_THREADS=1

# 1) 등록 예산 표 (고정 budget.py, 읽기 전용)
$P -I $R6/w10_tools/budget/budget.py $R6/w11_campaign_v4/campaign_v4.json
for U in 14.5 60.2 133 138 150; do $P -I $R6/w10_tools/budget/budget.py $R6/w11_campaign_v4/campaign_v4.json --next-job B --spent $U; done

# 2) 오프라인 리허설: 안내서의 모든 명령 (가짜 heavy-hex 백엔드 + qiskit-aer 무잡음), 음성 대조 포함 (3–15분)
cd $G/ref && $P -I selftest_offline.py --ws $S/ws_selftest --out $G/out/selftest_offline.json > $G/logs/selftest_offline.log 2>&1

# 3) IBM 쪽 코드 경로를 가짜 qiskit_ibm_runtime(스크래치에 쓴 흉내 모듈)로 실행 (3–14분)
cd $G/ref && $P -I selftest_stub_runtime.py --ws $S/ws_stub --stub $S/stub_runtime --out $G/out/selftest_stub_runtime.json > $G/logs/selftest_stub_runtime.log 2>&1

# 4) 결과 요약과 누설 검사 (고정 leakscan.py, 봉인 대응표는 입력으로만)
cd $G && $P -I s9_results.py
```

- 2)와 3)은 봉인 대응표(`w8_hdirect/referee_sealed/sealed_manifest.json`)를 감사·심판 단계에서 메모리로 읽는다. ID–키 출력은 스크래치 작업 공간의 `referee_sealed/`에만 쓰인다. `out/*.json`에는 ID도 키도 없다.
- 2)는 일부러 저장소 안 경로(`guide/out/_ws_must_not_be_created`)로 사전 점검을 불러 거부되는지, 디렉터리가 만들어지지 않는지도 본다.
- 운영자가 실제로 쓰는 명령은 `OPERATOR_GUIDE_KO.md` 부록 A에 있다.

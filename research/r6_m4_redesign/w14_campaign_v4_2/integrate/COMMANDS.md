# PART integrate — 실행한 명령 (재현용)

- 위치: `research/r6_m4_redesign/w14_campaign_v4_2/integrate/`
- Python: `/Users/topamini/code/양자연구/.venv/bin/python` (3.11.16, qiskit 2.6.3, qiskit-aer 0.18.4, numpy 2.4.6). 모든 명령은 `-I -B`.
- 임시 영역(저장소 밖): `/private/tmp/claude-501/s/460337186513/scratchpad/w14integrate` (재블라인드 인스턴스, 작업 공간, 스텁, 봉인 대응표). 끝에 지웠다.
- IBM 제출, 자격 증명, IBM 계정 호출, git: 없음. 스텁 런타임만 썼다.

```bash
PY=/Users/topamini/code/양자연구/.venv/bin/python
I=/Users/topamini/code/양자연구/research/r6_m4_redesign/w14_campaign_v4_2/integrate
SC=/private/tmp/claude-501/s/460337186513/scratchpad/w14integrate
cd $I

# 0. 보호 트리 스냅숏, 체인 R 사본 (출처·sha256: PROVENANCE_COPY_INTEGRATE.json)
$PY -I -B i0_setup.py snapshot --tag before
$PY -I -B i0_setup.py copy

# 1. 초안 등록 조립 (고침 F1–F6을 넣은 뒤 마지막으로 다시 만든 것이 최종 초안)
$PY -I -B i1_build_draft.py                    # -> campaign_v4_2_DRAFT.json, .sha256, out/i1_build.json

# 2. 고침 기록
$PY -I -B i2_fixes.py                          # -> out/i2_fixes.json, out/i2_diffs/

# 3. 안내서 전체를 초안에 대해 끝까지 (스텁 IBM + Aer, Job A/B 반환은 정확 법칙)
$PY -I -B i3_e2e.py --phase honest --setting K-median      --reps 14 --base $SC/fin --out $SC/fin_honest_K-median.json
$PY -I -B i3_e2e.py --phase honest --setting K-layered     --reps 14 --base $SC/fin --out $SC/fin_honest_K-layered.json
$PY -I -B i3_e2e.py --phase honest --setting K-median-x1.5 --reps 14 --base $SC/fin --out $SC/fin_honest_K-median-x1.5.json
$PY -I -B i3_e2e.py --phase suite --base $SC/fin --out $SC/fin_suite.json   # 실패 분기·변조 (K-median 반환)

# 4. 상수는 등록에서만 (정적 검사 + 섭동 시험)
$PY -I -B i4_constants.py                      # -> out/i4_constants.json

# 5. 안내서·체크리스트의 숫자 = 초안에서 계산한 값
$PY -I -B i5_guide_numbers.py                  # -> out/i5_guide_numbers.json

# 6. 요약 복사 + 고정 누설 검사(w8 대응표 + 인스턴스 대응표 4개), 그 뒤 임시 영역 삭제
$PY -I -B i6_collect.py --scratch $SC \
    --run i3_honest_K-median.json=$SC/fin_honest_K-median.json \
    --run i3_honest_K-layered.json=$SC/fin_honest_K-layered.json \
    --run i3_honest_K-median-x1.5.json=$SC/fin_honest_K-median-x1.5.json \
    --run i3_suite.json=$SC/fin_suite.json \
    --instance $SC/fin/honest_K-median/inst --instance $SC/fin/honest_K-layered/inst \
    --instance $SC/fin/honest_K-median-x1.5/inst --instance $SC/fin/suite/inst
rm -rf $SC

# 7. 보호 트리 비교, 결과
$PY -I -B i0_setup.py snapshot --tag after && $PY -I -B i0_setup.py compare
$PY -I -B i9_results.py                        # -> results.json
```

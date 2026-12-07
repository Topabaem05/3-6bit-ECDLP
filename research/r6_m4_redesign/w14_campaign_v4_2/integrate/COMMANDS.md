# PART integrate — 실행한 명령 (재현용)

- 위치: `research/r6_m4_redesign/w14_campaign_v4_2/integrate/`
- Python: `/Users/topamini/code/양자연구/.venv/bin/python` (3.11.16, qiskit 2.6.3, qiskit-aer 0.18.4, numpy 2.4.6). 모든 명령은 `-I -B`.
- 임시 영역(저장소 밖): 1회차 `/private/tmp/claude-501/s/460337186513/scratchpad/w14integrate`, 2회차 `/private/tmp/claude-501/s/460337186513/scratchpad/w14i2` (재블라인드 인스턴스, 작업 공간, 스텁, 봉인). 끝에 지웠다.
- IBM 제출, 자격 증명, IBM 계정 호출, git: 없음. 스텁 런타임만 썼다.
- 1회차(고침 F1–F5)는 아래 0–2단계까지 했다. 2회차(오케스트레이터 항목 1–6, 고침 F6–F14)는 0b단계부터 다시 했다. 아래가 최종 순서다.

```bash
PY=/Users/topamini/code/양자연구/.venv/bin/python
I=/Users/topamini/code/양자연구/research/r6_m4_redesign/w14_campaign_v4_2/integrate
SC=/private/tmp/claude-501/s/460337186513/scratchpad/w14i2
cd $I

# 0. 보호 트리 스냅숏(2회차 시작 때 다시 찍음; 1회차 것은 out/i0_snapshot_before_2217.json), 체인 R 사본(1회차)
$PY -I -B i0_setup.py snapshot --tag before
$PY -I -B i0_setup.py copy                      # 1회차에 한 번 (PROVENANCE_COPY_INTEGRATE.json)

# 0b. PART rule 파일 사본 (2회차; PROVENANCE_COPY_RULE.json). w14_campaign_v4_2/rule/ 는 쓰지 않는다
$PY -I -B i0b_copy_rule.py

# 1. 규칙 모듈 판 2와 자체 시험 (고침 F10, F11), J ∩ DUP 집계 (고침 F12; 원본 r2_sim을 읽기 전용으로 불러 같은 표본 재실행)
$PY -I -B rule/r1_selftest.py                   # -> out/r1_selftest_v2.json (약 52 s)
OMP_NUM_THREADS=1 $PY -I -B rule/r3_jdup.py 8   # -> out/r3_jdup.json (약 2분)
$PY -I -B i7_rule_fragment.py                   # -> rule/campaign_v4_2_rule_fragment.json (원본에서 결정적으로 생성)

# 2. 초안 등록 조립 (판 2) 과 고침 기록
$PY -I -B i1_build_draft.py                     # -> campaign_v4_2_DRAFT.json, .sha256, out/i1_build.json
$PY -I -B i2_fixes.py                           # -> out/i2_fixes.json, out/i2_diffs/

# 3. σ 누설 회귀 시험과 음성 대조 (고침 F8; 10! x 2! 배정 전수 열거)
$PY -I -B i8_sigma_leak.py --base $SC/i8 --out out/i8_sigma_leak.json      # 약 1분

# 4. 안내서 전체를 초안에 대해 끝까지 (스텁 IBM + Aer, Job A/B 반환은 정확 법칙) — 7개 프로세스 병렬
for S in K-median K-layered K-median-x1.5; do
  $PY -I -B i3_e2e.py --phase honest --setting $S --reps 4 --base $SC/fin/h_$S --out $SC/fin_honest_$S.json &
done
$PY -I -B i3_e2e.py --phase suite --only B01,B02,B03,B04,B05,B06,B07,B08,B09,B11,B12,B13,B14,B16,B17,B18,B34 \
    --base $SC/fin/s1 --out $SC/fin_suite_1.json &
$PY -I -B i3_e2e.py --phase suite --only B19,B20,B21,B23,B24,B26,B27,B27b,B28,B29,B30,B31,B32,B37,B38,B10r,B15r,B25r \
    --base $SC/fin/s2 --out $SC/fin_suite_2.json &
$PY -I -B i3_e2e.py --phase suite --only I01,I02,I03,I04,I05,I05b,I05c,I06,I07,I08,I09,I10,I11,I12,I13,I14,I15,I16,I17,I18,I19,I20,I21,I37,I22,I23 \
    --base $SC/fin/s3 --out $SC/fin_suite_3.json &
$PY -I -B i3_e2e.py --phase suite --only I24,I25,I26,I27,I28,I29,I30,I32,I33,I34,I35,I38,I39,I40,I41,I42,I43,I44,I45,I46,I47 \
    --base $SC/fin/s4 --out $SC/fin_suite_4.json &
wait
#    (2회차 첫 전체 실행은 초안 c91c9e1b에서 같은 명령으로 했다(B34는 조각 2). 결과 78/82 -> 고침 F15와 하네스
#     수정 뒤 초안 4c30b57e에서 위 명령으로 다시 실행: 82/82. 요약 out/i3_discovery_run.json)

# 5. 상수는 등록에서만 (정적 검사 + 섭동 시험), 안내서·체크리스트의 숫자 = 초안 값
$PY -I -B i4_constants.py                       # -> out/i4_constants.json
$PY -I -B i5_guide_numbers.py                   # -> out/i5_guide_numbers.json

# 6. 요약 복사 + 스위트 조각 합치기 + 실행 인스턴스마다 σ 열거(공개 파일 + 실행 publish/) + 고정 누설 검사
#    (w8 대응표 + 인스턴스마다 PSI·SIGMA 대응표), 그 뒤 임시 영역 삭제
$PY -I -B i6_collect.py --scratch $SC \
    --run i3_honest_K-median.json=$SC/fin_honest_K-median.json \
    --run i3_honest_K-layered.json=$SC/fin_honest_K-layered.json \
    --run i3_honest_K-median-x1.5.json=$SC/fin_honest_K-median-x1.5.json \
    --merge-suite i3_suite.json=$SC/fin_suite_1.json,$SC/fin_suite_2.json,$SC/fin_suite_3.json,$SC/fin_suite_4.json \
    --enum h_K-median=$SC/fin/h_K-median/honest_K-median/inst:$SC/fin/h_K-median/honest_K-median/run/ws/happy/publish \
    --enum h_K-layered=$SC/fin/h_K-layered/honest_K-layered/inst:$SC/fin/h_K-layered/honest_K-layered/run/ws/happy/publish \
    --enum h_x1.5=$SC/fin/h_K-median-x1.5/honest_K-median-x1.5/inst:$SC/fin/h_K-median-x1.5/honest_K-median-x1.5/run/ws/happy/publish \
    --enum s1=$SC/fin/s1/suite/inst --enum s2=$SC/fin/s2/suite/inst --enum s3=$SC/fin/s3/suite/inst --enum s4=$SC/fin/s4/suite/inst \
    --instance $SC/fin/h_K-median/honest_K-median/inst --instance $SC/fin/h_K-layered/honest_K-layered/inst \
    --instance $SC/fin/h_K-median-x1.5/honest_K-median-x1.5/inst \
    --instance $SC/fin/s1/suite/inst --instance $SC/fin/s2/suite/inst --instance $SC/fin/s3/suite/inst --instance $SC/fin/s4/suite/inst
rm -rf $SC

# 7. 보호 트리 비교, 결과 (스냅숏은 경로 해시 키 형태; 앞서 찍은 두 스냅숏은 같은 규칙으로 변환)
$PY -I -B i0_setup.py convert out/i0_snapshot_before.json
$PY -I -B i0_setup.py convert out/i0_snapshot_before_2217.json
$PY -I -B i0_setup.py snapshot --tag after && $PY -I -B i0_setup.py compare
$PY -I -B i9_results.py                         # -> results.json
```

보조 기록:
- `out/orig_before_fixes/`: 2회차를 시작할 때의 사본 상태(1회차 고침 F1–F5까지 반영)와 하네스 스크립트. 2회차 고침 전후 비교용이다.
- 예비 실행: 초안 판 2 첫 빌드(`e3778b48…`)로 `i3_e2e.py --phase honest --setting K-median --reps 0` 한 번(성공, 단계 58개 모두 기대대로) 과 `tools/t_sigma_leak_enum.py` 시험. 결과는 임시 영역에만 있었고 지웠다.

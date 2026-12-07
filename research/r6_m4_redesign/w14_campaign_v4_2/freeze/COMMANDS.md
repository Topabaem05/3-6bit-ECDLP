# w14 / PART freeze — 재현 명령

- 위치: `research/r6_m4_redesign/w14_campaign_v4_2/freeze/`
- Python: `/Users/topamini/code/양자연구/.venv/bin/python` (3.11.16, qiskit 2.6.3, qiskit-aer 0.18.4, numpy 2.4.6). 모든 명령은 `-I -B`.
- 모두 시뮬레이션과 스텁이다. IBM에 아무것도 제출하지 않는다. 자격 증명, IBM 계정 호출, git을 쓰지 않는다.
- 임시 영역(저장소 밖): `/private/tmp/claude-501/s/460337186513/scratchpad/w14freeze` (재블라인드 인스턴스, 작업 공간, 스텁, 봉인). 끝에 지웠다.
- 봉인 파일(저장소 밖, 지우지 않음): `~/r6_sealed_campaign_v4_2/referee_sealed/pub_order_seed_v4_2.json` (파일 600, 디렉터리 700).

```bash
PY=/Users/topamini/code/양자연구/.venv/bin/python
FZ=/Users/topamini/code/양자연구/research/r6_m4_redesign/w14_campaign_v4_2/freeze
SC=/private/tmp/claude-501/s/460337186513/scratchpad/w14freeze
cd $FZ

# 0. 보호 트리 스냅숏 (작업 전; 경로 해시 키 형태)
$PY -I -B f0_snapshot.py snapshot before            # -> out/f0_snapshot_before.json

# 1. 새 Job B 순서 시드 (저장소 밖 봉인 파일, 약속값만 공개 기록). 있으면 검증만 한다
$PY -I -B f1_seed.py                                 # -> out/f1_seed_commitment.json

# 2. 동결: 초안의 모든 고정값·파일 해시를 다시 계산하고, 허용 목록 v4.2, 등록, sha256, 개정 기록을 쓴다
#    같은 입력이면 "unchanged". 입력이 바뀌었으면 --revise "이유" 없이는 거부
$PY -I -B f3_freeze.py                               # -> ../campaign_v4_2.json, ../campaign_v4_2.sha256,
                                                     #    ../campaign_v4_2_revisions.json, ../analyst_allowlist_v4_2.json,
                                                     #    out/f3_freeze.json

# 3. 동결 등록으로 안내서 전체를 끝에서 끝까지 (integrate 하네스를 읽기 전용으로 불러 등록 경로만 바꿈)
export OMP_NUM_THREADS=1
for S in K-median K-layered K-median-x1.5; do
  $PY -I -B f4_e2e.py --phase honest --setting $S --reps 1 --base $SC/h_$S --out $SC/f4_honest_$S.json &
done
$PY -I -B f4_e2e.py --phase suite --only B01,B02,B03,B04,B05,B06,B07,B08,B09,B11,B12,B13,B14,B16,B17,B18,B34 --base $SC/s1 --out $SC/f4_suite_1.json &
$PY -I -B f4_e2e.py --phase suite --only B19,B20,B21,B23,B24,B26,B27,B27b,B28,B29,B30,B31,B32,B37,B38,B10r,B15r,B25r --base $SC/s2 --out $SC/f4_suite_2.json &
$PY -I -B f4_e2e.py --phase suite --only I01,I02,I03,I04,I05,I05b,I05c,I06,I07,I08,I09,I10,I11,I12,I13,I14,I15,I16,I17,I18,I19,I20,I21,I37,I22 --base $SC/s3 --out $SC/f4_suite_3.json &
$PY -I -B f4_e2e.py --phase suite --only I23,I24,I25,I26,I27,I28 --base $SC/s4 --out $SC/f4_suite_4.json &
$PY -I -B f4_e2e.py --phase suite --only I29,I30,I32 --base $SC/s5 --out $SC/f4_suite_5.json &
$PY -I -B f4_e2e.py --phase suite --only I33,I34,I35 --base $SC/s6 --out $SC/f4_suite_6.json &
$PY -I -B f4_e2e.py --phase suite --only I38,I39,I40,I41,I42,I43,I44,I45,I46,I47 --base $SC/s7 --out $SC/f4_suite_7.json &
wait

# 4. 안내서 §1.2 (a)의 필수 예행연습 명령을 동결 등록에 그대로 (사용자가 하드웨어 전에 할 명령).
#    부하 때문에 --only로 두 조각으로 나눴다(각 조각이 정상 경로를 다시 돈다). 조각 둘이 모두 "ok"이면 한 번의 --phase all과 같다
SHA=$(cut -d' ' -f1 ../campaign_v4_2.sha256); G=../integrate/chain/guide/ref
$PY -I -B ../integrate/chain/secrets/reblind_v4x.py prepare --registration ../campaign_v4_2.json --registration-sha256 $SHA --out $SC/rh/inst
$PY -I -B ../integrate/chain/secrets/derive_check.py --instance $SC/rh/inst --mode public --json $SC/rh/dc_public.json
$PY -I -B ../integrate/chain/secrets/derive_check.py --instance $SC/rh/inst --mode psi --mode operator --json $SC/rh/dc_referee.json
$PY -I -B $G/rehearsal_v42.py --base $SC/rh/run1 --registration ../campaign_v4_2.json --registration-sha256 $SHA --instance $SC/rh/inst \
    --phase all --only B01,B02,B03,B04,B05,B06,B07,B08,B09,B10,B11,B12,B13,B14,B15,B16,B17,B18,B34 --out $SC/rh/rehearsal_1.json &
$PY -I -B $G/rehearsal_v42.py --base $SC/rh/run2 --registration ../campaign_v4_2.json --registration-sha256 $SHA --instance $SC/rh/inst \
    --phase all --only B19,B20,B21,B23,B24,B25,B26,B27,B27b,B28,B29,B30,B31,B32,B37,B38 --out $SC/rh/rehearsal_2.json &
wait
$PY -I -B f6_rehearsal.py --scratch $SC --instance $SC/rh/inst --json $SC/rh/rehearsal_1.json,$SC/rh/rehearsal_2.json \
    --note "..."                                      # -> out/f6_guide_rehearsal.json (요약만, 임시 경로 가림)

# 5. 수집 + σ 열거(모든 인스턴스, 공개·분석자 파일 전부) + 양성 대조 + 고정 누설 검사 (임시 영역을 지우기 전에)
$PY -I -B f5_leak.py --scratch $SC \
    --honest K-median=$SC/f4_honest_K-median.json --honest K-layered=$SC/f4_honest_K-layered.json \
    --honest K-median-x1.5=$SC/f4_honest_K-median-x1.5.json \
    --suite $SC/f4_suite_1.json,$SC/f4_suite_2.json,$SC/f4_suite_3.json,$SC/f4_suite_4.json,$SC/f4_suite_5.json,$SC/f4_suite_6.json,$SC/f4_suite_7.json \
    --instance h_K-median=$SC/h_K-median/honest_K-median/inst:$SC/h_K-median/honest_K-median/run/ws/happy/publish \
    --instance h_K-layered=$SC/h_K-layered/honest_K-layered/inst:$SC/h_K-layered/honest_K-layered/run/ws/happy/publish \
    --instance h_x1.5=$SC/h_K-median-x1.5/honest_K-median-x1.5/inst:$SC/h_K-median-x1.5/honest_K-median-x1.5/run/ws/happy/publish \
    --instance s1=$SC/s1/suite/inst:$SC/s1/suite/run/ws/happy/publish --instance s2=$SC/s2/suite/inst:$SC/s2/suite/run/ws/happy/publish \
    --instance s3=$SC/s3/suite/inst:$SC/s3/suite/run/ws/happy/publish --instance s4=$SC/s4/suite/inst:$SC/s4/suite/run/ws/happy/publish \
    --instance s5=$SC/s5/suite/inst:$SC/s5/suite/run/ws/happy/publish --instance s6=$SC/s6/suite/inst:$SC/s6/suite/run/ws/happy/publish \
    --instance s7=$SC/s7/suite/inst:$SC/s7/suite/run/ws/happy/publish \
    --instance rh1=$SC/rh/inst:$SC/rh/run1/ws/happy/publish --instance rh2=$SC/rh/inst:$SC/rh/run2/ws/happy/publish
rm -rf $SC

# 6. 보호 트리 비교, 동결 재실행(바뀌지 않음 확인), 결과
$PY -I -B f0_snapshot.py snapshot after && $PY -I -B f0_snapshot.py compare     # -> out/f0_compare.json
cp out/f3_freeze.json out/f3_freeze_first_run.json   # 첫 실행 기록 보존 ("written")
$PY -I -B f3_freeze.py                               # 기대: registration unchanged, allow-list unchanged
$PY -I -B f9_results.py                              # -> results.json; 고정 누설 검사(w8 대응표): freeze/ 전체 + 최상위 동결 파일 넷
```

- 등록 sha256 확인: `shasum -a 256 ../campaign_v4_2.json` → `../campaign_v4_2.sha256`의 값.
- `f1_seed.py`는 시드를 한 번만 뽑는다. 봉인 파일이 있으면 약속값이 열리는지만 확인한다. 봉인 파일을 지우고 다시 돌리면 새 시드가 나오고 등록의 약속값과 맞지 않게 된다(그러면 등록 개정이 필요하다). 하드웨어 실행은 이 시드를 쓰지 않는다(사용자의 재블라인드가 새 시드를 뽑는다).
- 실행 시간(이 기계, 다른 세션의 계산과 함께 돌아 부하 평균 24–52): f4 정직 실행 각 약 27분, 스위트 조각 7–33분, 예행연습 조각 각 25–27분. 15분을 넘긴 조각은 부하 때문이다(같은 조각이 integrate에서는 7–21분).
- 로그: `logs/*.log`. 출력: `out/*.json`(ID·키·시드 없음, 임시 경로는 `<scratch>`로 가림).

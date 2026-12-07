# w13 PART fixes — 재현 명령

시뮬레이션만 한다. IBM에는 아무것도 제출하지 않는다. 자격 증명을 쓰지 않는다. 실제 저장소에서 git을 실행하지 않는다.
파이썬: `/Users/topamini/code/양자연구/.venv/bin/python -I`(읽기 전용 디렉터리를 읽는 명령은 `-B`).

```sh
P=/Users/topamini/code/양자연구/.venv/bin/python
R6=/Users/topamini/code/양자연구/research/r6_m4_redesign
PKG=$R6/w13_campaign_v4_1/package

# 0) w12 파트 복사와 출처 기록 (이미 함; 다시 하면 사본을 덮어쓰므로 하지 않는다)
#    rsync -a --exclude __pycache__ --exclude '/out/' --exclude '/logs/' $R6/w12_hw_package/<part>/ $PKG/<part>/
cd $PKG && $P -I -B p0_provenance.py snapshot      # 복사 직후: 원본·사본 sha256 (PROVENANCE_COPY.json)

# 1) 보정 사전 job 회로와 모형 경계값 (w8 KF 빌더·CAL 틀, kf_gap/physics 읽기 전용; 약 2초)
cd $PKG/guide/calib && OMP_NUM_THREADS=4 $P -I -B build_calib.py

# 2) 안내서 오프라인 리허설 (저장소 밖 작업 공간; 각 5–15분)
cd $PKG/guide/ref
$P -I -B selftest_offline.py --ws /tmp/r6_rehearsal_r1 --out /tmp/r6_rehearsal_r1.json                      # rev-1 절차 + 수정
$P -I -B selftest_offline.py --ws /tmp/r6_rehearsal_v41 --config-template ../v41_rehearsal_config.json --out /tmp/r6_rehearsal_v41.json

# 3) w12 점검 묶음을 고친 사본으로 다시 + Aer 건식 실행 + 변조 + 직접 시험 (check/COMMANDS.md; 합계 약 40–60분)
cd $PKG/check   # check/COMMANDS.md의 명령을 차례로

# 4) 출처 최종 기록 (사본 중 바뀐 것·더한 것과 이유, w12 원본 불변 확인)
cd $PKG && $P -I -B p0_provenance.py final
```

- 결과: `RESULTS.md`(한국어), `results.json`, `check/results.json`, `check/out/*.json`, `PROVENANCE.json`.
- 작업 공간·미러·봉인 자료는 모두 저장소 밖 스크래치(`/private/tmp/claude-501/s/460337186513/scratchpad/w13chk`)에만 생겼다.

# check 파트 — 재현 명령

IBM에는 아무것도 제출하지 않는다. 자격 증명을 쓰지 않는다. qiskit-ibm-runtime을 설치하거나 불러오지 않는다.
실제 저장소에서는 git을 실행하지 않는다(git은 저장소 밖 스크래치 저장소에서만, `c3`).
봉인 자료(합성·재블라인드 대응표, ISA 회로, 심판 출력)는 저장소 밖 스크래치 디렉터리에만 생긴다.

```sh
P=/Users/topamini/code/양자연구/.venv/bin/python
R6=/Users/topamini/code/양자연구/research/r6_m4_redesign
C=$R6/w12_hw_package/check
S=/private/tmp/claude-501/s/460337186513/scratchpad/chk     # 저장소 밖 스크래치 (다른 기계: 아무 임시 디렉터리)
export OMP_NUM_THREADS=1 TMPDIR=$S/tmp
mkdir -p $S/tmp

# 0) 등록 고정값과 트리 스냅숏 (작업 전)
cd $C && $P -I -B c0_integrity.py snapshot before $S

# 1) 네 파트의 시험을 저장소 밖 미러에서 다시 실행 (원래 디렉터리에 쓰지 않음)
mkdir -p $S/mirror/research $S/mirror/tools
rsync -a --exclude __pycache__ $R6 $S/mirror/research/
cp -p /Users/topamini/code/양자연구/.gitignore $S/mirror/ && cp -p /Users/topamini/code/양자연구/tools/autosync.sh $S/mirror/tools/
rm -rf $S/mirror/research/r6_m4_redesign/w12_hw_package/check
sh $S/run_tools.sh; sh $S/run_tools_t8.sh       # tools: t1-t5, t7, t8 noiseless/frames/noisy (약 5분)
sh $S/run_secrets.sh                             # secrets: t1-t4 (약 1분)
zsh $S/run_audit.sh                              # audit_tests: s0, t0, t1, t2 prescreen/targets_a/others, t4, t5 (약 9분)
sh $S/run_guide.sh                               # guide: selftest_offline, selftest_stub (약 5분)
#   run_*.sh 의 내용: 각 파트 COMMANDS(commands.sh, run_all.sh, COMMANDS.md)의 명령을 미러 경로에서 그대로 실행
$P -I -B c6_rerun_summary.py $S/mirror/research/r6_m4_redesign out/c6_rerun_summary.json

# 2) tools: 추가 변조·개정 훅 부정 경로 (약 5초)
$P -I -B c1_tools_extra.py $S/mirror/research/r6_m4_redesign/w12_hw_package/tools out/c1_tools_extra.json

# 3) audit: 독립 재구현 감사로 ISA 오류 주입 표본 다시 판정 (12 작업자, 약 4분)
$P -I -B c2_own_audit.py $S/mirror/research/r6_m4_redesign/w12_hw_package/audit_tests out/c2_own_audit.json 12

# 4) secrets: 스크래치 git 저장소 + autosync 사본, 공격자 관점 분석, 추가 변조, 체인 R/T 통합 (약 4분)
rm -rf $S/c3 && mkdir -p $S/c3 && $P -I -B c3_secrets_check.py $S/c3 out/c3_secrets_check.json

# 5) guide: 부록 A 명령을 차례로 (IBM 호출 대신 Aer·가짜 백엔드), 누설 검사 (약 3분) + 추가 변조 (약 2분)
rm -rf $S/c4 && mkdir -p $S/c4 && $P -I -B c4_guide_dryrun.py $S/mirror/research/r6_m4_redesign $S/c4 out/c4_guide_dryrun.json
$P -I -B c4b_guide_tampers.py $S/mirror/research/r6_m4_redesign $S/c4 out/c4b_guide_tampers.json

# 6) ID 위생 (모든 w12 파트 + 이 파트), 작업 뒤 스냅숏 비교, 결과 요약
$P -I -B c5_id_hygiene.py $S out/c5_id_hygiene.json
$P -I -B c0_integrity.py snapshot after $S && $P -I -B c0_integrity.py compare before after $S
$P -I -B c9_results.py
```

- `c2`는 감사 파트의 `isa_audit.py`(강화 감사)와 등록 감사 `w10_tools/referee/circuit_audit.py`(등록 고정값과 sha256 대조 뒤 실행)를 비교 대상으로 부르지만, 판정 기준(정답)과 자체 감사는 이 파일의 독립 코드(자체 파서, 자체 분기 상태벡터 시뮬레이터, 해석적 이상 법칙, 자체 백엔드·배치·오류 생성)다.
- `c3`는 `reblind.py`를 스크래치 저장소 사본에서 실제 CLI로 돌린다. 원격은 로컬 bare 저장소다.
- 모든 출력(`out/`, `logs/`)은 개수·판정만 담는다. 파일 ID와 키를 잇는 정보는 없다(`c5`가 확인).

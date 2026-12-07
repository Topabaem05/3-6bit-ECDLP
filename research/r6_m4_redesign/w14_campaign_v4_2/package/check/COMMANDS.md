# w13 패키지 점검 — 재현 명령

IBM에는 아무것도 제출하지 않는다. 자격 증명을 쓰지 않는다. qiskit-ibm-runtime을 설치하거나 불러오지 않는다.
실제 저장소에서는 git을 실행하지 않는다(git은 `c3`·`c3c`·`c7`이 만드는 저장소 밖 스크래치 저장소에서만).
봉인 자료(재블라인드 대응표, ISA 회로, 심판 출력, PUB 순서 봉인)는 저장소 밖 스크래치 디렉터리에만 생긴다.
읽기 전용 디렉터리(w7–w12, verification, kf_gap, protocol 파트)는 `python -B`로 읽기만 한다.

```sh
P=/Users/topamini/code/양자연구/.venv/bin/python
C=/Users/topamini/code/양자연구/research/r6_m4_redesign/w13_campaign_v4_1/package/check
S=/private/tmp/claude-501/s/460337186513/scratchpad/w13chk     # 저장소 밖 스크래치 (다른 기계: W13CHK=<아무 임시 디렉터리>)
export OMP_NUM_THREADS=1 TMPDIR=$S/tmp
cd $C && mkdir -p out logs

# 0) 바이트 동일 미러 두 개(A: 파트 시험, B: 안내서 건식 실행·변조) + 작업 전 스냅숏
sh rerun/make_mirrors.sh
$P -I -B c0_integrity.py snapshot before $S

# 1) 네 파트의 자체 시험을 미러 A에서 (병렬, 각 15분 이내)
(sh rerun/run_tools.sh; sh rerun/run_tools_t8.sh) > logs/rerun_tools.log 2>&1 &   # t1-t5, t7, t8 noiseless/frames/noisy
sh rerun/run_secrets.sh > logs/rerun_secrets.log 2>&1 &                            # t1-t4
zsh rerun/run_audit.sh > logs/rerun_audit.log 2>&1 &                               # s0, t0, t1, t2 x3, t4, t5
sh rerun/run_guide.sh > logs/rerun_guide.log 2>&1 &                                # offline/stub x (rev-1 절차, v4.1 리허설)
wait

# 2) 안내서 부록 A(v4.1) 건식 실행(Aer 대역, 제출 직전까지) -> 변조 (미러 B)
rm -rf $S/c4 && mkdir -p $S/c4
$P -I -B c4_guide_dryrun.py $S/mirrorB/research/r6_m4_redesign $S/c4 out/c4_guide_dryrun.json
$P -I -B c4b_guide_tampers.py $S/mirrorB/research/r6_m4_redesign $S/c4 out/c4b_guide_tampers.json

# 3) secrets: 스크래치 git 저장소 (수정 2·3), 강화 감사 CLI (수정 4), 직접 시험 (수정 1·2·6, KF-G, 사전 job)
rm -rf $S/c3 && mkdir -p $S/c3
$P -I -B c3_secrets_check.py $S/c3 out/c3_secrets_check.json
$P -I -B c3b_hardened_audit_reblinded.py $S/mirrorA/research/r6_m4_redesign/w13_campaign_v4_1/package/audit_tests $S/c3 out/c3b_hardened_audit_reblinded.json
$P -I -B c3c_public_ignored.py $S/c3 out/c3c_public_ignored.json
$P -I -B c7_fixes.py $S/mirrorB/research/r6_m4_redesign $S/c3 out/c7_fixes.json

# 4) tools 추가 변조 (수정 1 포함), 독립 감사 재구현 (12 작업자)
$P -I -B c1_tools_extra.py $S/mirrorA/research/r6_m4_redesign/w13_campaign_v4_1/package/tools out/c1_tools_extra.json
$P -I -B c2_own_audit.py $S/mirrorA/research/r6_m4_redesign/w13_campaign_v4_1/package/audit_tests out/c2_own_audit.json 12

# 5) 재실행 요약(w12 원래 출력과 비교), ID 위생, 작업 뒤 스냅숏, 결과
$P -I -B c6_rerun_summary.py $S/mirrorA/research/r6_m4_redesign out/c6_rerun_summary.json
$P -I -B c5_id_hygiene.py $S out/c5_id_hygiene.json
$P -I -B c0_integrity.py snapshot after $S && $P -I -B c0_integrity.py compare before after $S
$P -I -B c9_results.py
```

- 모든 출력(`out/`, `logs/`)은 개수·판정만 담는다. 파일 ID와 키를 잇는 정보는 없다(`c5`가 확인).
- `c4b`의 H1은 미러 B의 참조 스크립트 하나를 잠시 고쳤다가 되돌린다(실제 패키지는 건드리지 않음).

- 네 파트 자체 시험의 재실행 출력(미러 A의 `out/`, `logs/`)은 `out/rerun_parts/<part>/`에 복사해 두었다(집계값만; `c5`가 ID 0을 확인). audit t4의 입력으로 쓴 w12 출력 `t2_targets_b/c`, `t2_placement_extra`는 복사하지 않았다(원본은 `w12_hw_package/audit_tests/out/`).
- 실제로 돈 순서(2026-12-07): 위 1)–5)를 한 번 돌린 뒤 안내서 파일 두 개(자체 시험의 KF-G 사례, 안내서 문장)를 고쳤고, 미러 A·B의 `guide/`를 다시 맞춘 다음(`diff -rq` 동일) 안내서 자체 시험 4개, c4, c4b를 다시 돌렸다. 그 뒤 `c0_integrity.py snapshot before2` → c3, c3b, c3c, c7, c5 → `snapshot after2` → `compare before2 after2`(모든 트리 불변). audit t4는 w12 점검의 미러처럼 w12의 `t2_targets_b/c`, `t2_placement_extra` 출력을 미러 A의 `audit_tests/out/`에 넣고 다시 돌렸다(이번에 그 t2 묶음은 다시 돌리지 않음). c9는 두 스냅숏 쌍을 모두 읽는다.

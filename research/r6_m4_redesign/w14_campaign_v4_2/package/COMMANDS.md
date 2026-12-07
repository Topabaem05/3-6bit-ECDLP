# PART chain — 실행한 명령 (2026-12-07)

모든 Python은 `/Users/topamini/code/양자연구/.venv/bin/python -I`(대부분 `-I -B`)로 실행했다. 아래에서 `$PY`.
`$S` = `/private/tmp/claude-501/s/460337186513/scratchpad/w14chain`(저장소 밖, git 작업 트리 밖의 임시 영역; 끝에 지움).
`$PK` = `research/r6_m4_redesign/w14_campaign_v4_2/package`. IBM 접속, 자격 증명, 패키지 설치·내려받기, git 명령은 쓰지 않았다
(복사 단계의 셸 한 줄에 인자 없는 `git mv`가 잘못 들어가 아무 일도 하지 않고 끝났다; 저장소 변경 없음).

## 1. 읽기 (변경 없음)
- `MILESTONE_H.md`(상단 상태, V-eval4, Fable 표, H-D7), `verification/fable_egm_v41/egm_v41_raw.json` reviews[2], `verification/v_eval4/VERIFICATION.md`(C1–C7),
  `w13_campaign_v4_1/campaign_v4_1.json`, `w13_campaign_v4_1/protocol/*.py`, `w13_campaign_v4_1/package/guide/ref/*.py`,
  `w13_campaign_v4_1/package/guide/OPERATOR_GUIDE_KO.md`, `w13_campaign_v4_1/package/secrets/reblind*.{py,json}`, `w10_tools/*`, `w11_campaign_v4/referee_v4.py`,
  `w14_campaign_v4_2/{api,caps,rule}/*`(다른 파트 결과; 읽기만).
- 봉인 대응표는 고정 referee 코드(`w10_tools/referee/referee.py load_sealed`)와 누설 검사기를 통해서만 읽었다. `~/r6_sealed_campaign_v4_1/`의 v4.1 시드는 존재만 확인했고 읽지 않았다.

## 2. 패키지 복사와 기록
```bash
# w13 package -> w14 package 바이트 복사 (208 파일, __pycache__ 제외), 기록: $PK/PROVENANCE_COPY_W14.json
$PY -I - <<EOF ... EOF                                   # (대화 기록의 복사 스크립트; sha256 대조 포함)
mv $PK/guide/ref/{selftest_offline.py,selftest_stub_runtime.py,kfg_v41.py} $PK/w13_records/replaced_ref/
mv $PK/guide/{v41_config_template.json,v41_rehearsal_config.json} $PK/w13_records/replaced_ref/
$PY -I $PK/guide/probe_circuits/make_probe_qasm.py         # 프로브 회로 4개 + probe_manifest.json
```

## 3. 등록 조각과 예행연습 등록 (저장소 밖)
```bash
$PY -I -B $PK/draft/c8_chain_fragment.py                   # -> $PK/draft/campaign_v4_2_chain_fragment.json
$PY -I -B $PK/draft/make_rehearsal_registration.py --out $S/reg    # v4.1 + caps + rule + chain 조각, 새 예행연습 시드
```

## 4. 시험
```bash
$PY -I -B $PK/check42/t1_budget_crosscheck.py --registration $S/reg/campaign_v4_2_REHEARSAL.json
$PY -I -B $PK/check42/t2_reblind_frozen_v41.py --scratch $S --repeats 1000     # 동결 v4.1, 버리는 디렉터리, 끝에 삭제
# 예행연습 (스텁 런타임 + qiskit-aer): 평범 등록 / 재블라인드 인스턴스
$PY -I -B $PK/guide/ref/rehearsal_v42.py --base $S/runD --registration $S/reg/campaign_v4_2_REHEARSAL.json \
    --registration-sha256 <sha> --seed-file $S/reg/referee_sealed/pub_order_seed_REHEARSAL.json --phase all --out $S/runD.json
$PY -I -B $PK/secrets/reblind_v4x.py prepare --registration $S/reg/campaign_v4_2_REHEARSAL.json --registration-sha256 <sha> --out $S/instE
$PY -I -B $PK/secrets/derive_check.py --instance $S/instE ; $PY -I -B $PK/secrets/derive_check.py --instance $S/instE --referee
$PY -I -B $PK/guide/ref/rehearsal_v42.py --base $S/runE --registration $S/reg/campaign_v4_2_REHEARSAL.json \
    --registration-sha256 <sha> --instance $S/instE --phase all --out $S/runE.json
# 결과 수집, 누설 검사, 기록
$PY -I -B $PK/check42/t8_collect.py --scratch $S --plain runD.json --instance-run runE.json --instance-dir $S/instE
$PY -I -B $PK/check42/t9_provenance.py
$PY -I -B $PK/check42/t9_results.py
rm -rf $S                                                  # 임시 영역 삭제 (봉인 사본 포함)
```
- 앞선 시도(runA: hwlib 수정 전 버그 B19 발견, 실행 중 hwlib 수정으로 B30/B31/B37 거부; runB, runC: 모두 통과)는 기록으로만 남기고 지웠다. 최종 판정은 runD, runE다.
- 예행연습 세부(단계별 종료 코드, 분기별 결과)는 `$PK/check42/out/rehearsal_{plain,instance}.json`.

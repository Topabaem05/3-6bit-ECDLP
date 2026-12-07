# H8 (campaign v4.1) 독립 검증 — 재현 명령

모든 명령은 시뮬레이션만 한다. IBM에 연결하지 않고 자격 증명을 쓰지 않는다. 임시 파일은 스크래치
`/private/tmp/claude-501/s/460337186513/scratchpad/h8v41/` 아래에 만들고 각 스크립트가 끝에 지운다.

```
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval4_parts/H8
PY=/Users/topamini/code/양자연구/.venv/bin/python

$PY -I -B t0_integrity.py before          # 등록 sha256, 핀 38개 + 블록 핀 39개, 읽기 전용 트리 스냅숏
$PY -I -B t1_laws.py                      # 자체 무잡음 법칙, 키 식별(메모리), 입력 잡음 법칙 점검, out/laws_by_key.npz
$PY -I -B t2_export.py                    # export_shots 행 결합·행 순서·거부, v4.1 Job B 경로(Aer)
$PY -I -B t3_budget.py                    # 예산 산술, w10 budget.py, package budget_hw.py(수정 1)
$PY -I -B t4_v41_modules.py               # KF-G, PUB 순서, 사전 job 평가기
$PY -I -B t5_referee_states.py 20000      # referee_v41 vs 자체 규칙, 무작위 상태 20,000개
$PY -I -B t8_chain.py main                # 고정 파일 사슬 vs 자체 에뮬레이션 + v4.1 변조 (96 캠페인)
$PY -I -B t8_chain.py mix400              # 무작위 혼합 400 캠페인
./run_t7.sh 1; ./run_t7.sh 2; ./run_t7.sh 3   # 파이프라인 오류·스트레스 계열 (그룹별 로그 logs/t7_*.log)
./run_t6.sh 1; ./run_t6.sh 2                  # 강화 ISA 감사: benign, wrong, faults1, faults2
$PY -I -B t0_integrity.py after           # 끝 sha256, 트리 비교
$PY -I -B t9_results.py                   # results.json
$PY -I /Users/topamini/code/양자연구/research/r6_m4_redesign/w10_tools/leakscan.py \
    --sealed ../../../w8_hdirect/referee_sealed/sealed_manifest.json . --json logs/leakscan.json
```

- `run_t7.sh` 그룹: lane 1 = stress2a·2b·2c, lane 2 = rec_med·rec_oth, lane 3 = perm·stress1·noncommon·honest.
- 처음 실행한 `rec`, `stress2` 그룹(그룹당 15분을 넘는 크기)은 도중에 멈추고 작은 그룹으로 나누어 다시 돌렸다.
  멈춘 실행의 로그 `logs/t7_rec.log`, `logs/t7_stress2.log`는 참고용으로만 남겼다(결과에 쓰지 않음).

# V-eval6 H8 + H7 Pin Continuity 재현 명령어 (COMMANDS.md)

모든 명령은 시뮬레이션·스텁 전용이며 IBM 접속, 자격증명 읽기, 제출, `git` 명령을 사용하지 않는다. 일회용 스크래치 디렉터리는 `/tmp/v43_eval6_h8_*`에만 생성되며 각 스크립트 종료 시 자동 삭제된다.

```bash
export PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=2
export VECLIB_MAXIMUM_THREADS=2
export OPENBLAS_NUM_THREADS=2
PY="/Users/topamini/code/양자연구/.venv/bin/python -I -B"
H8="/Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H8"

# 1. H7 핀 연속성 및 동결 v4.3 등록(668b8444...) 무결성 확인
$PY "$H8/t1_h7_continuity.py"

# 2. export_shots.py 행 순서 보존, 행 단위 ca/cb 결합 및 12종 오류 거부 시험
$PY "$H8/t2_export_shots.py"

# 3. C1 복호 무결성(12종) 및 F13 내보내기 충실도(refetch 선행 거부·일치·1비트 변조 거부)
$PY "$H8/t3_c1_f13_integrity.py"

# 4. 강화 ISA 감사(s4c_audit.py 정상 PRE/A/B + 12종 오류 주입) 및 C2 load_hardened 해시 검증(10종)
$PY "$H8/t4_isa_audit.py"

# 5. P1 탐침 오프라인 Qiskit Aer 실행(P1/P1b) 및 F8 6개 통계량 정확 경계 문턱 전이(thr vs thr+1)
$PY "$H8/t5_probe_f8.py"

# 6. 파이프라인 오류 시뮬레이션(8비트 순열 카나리아 + E2E 22종 + MC 28,000 캠페인) 및 p=NOT COMPUTED 폴백
$PY "$H8/t6_pipeline_faults.py"

# 7. 동결 v4.3 끝에서 끝까지 정상(48단계) + 중단(SIGMA chmod 000) 체인 검증
$PY "$H8/t7_frozen_e2e.py"

# 8. 결과 집계(results.json) 및 종료 시점 등록·핀·위생 최종 검증
$PY "$H8/t8_aggregate.py"

# 9. 스크래치 정리 및 바이트코드 0건 확인
rm -rf /tmp/v43_eval6_h8_*
find /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3 \
     /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H8 \
     \( -name "__pycache__" -o -name "*.pyc" -o -name "*.pyo" \) -print | wc -l
```

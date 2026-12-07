# FIXER probe — 재현 명령

모든 명령은 `/Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/fix_probe`에서 실행했고, Python은 항상 `-I -B`와 `PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2`(최대 2코어 ≤ 3코어)로 실행했다. IBM 호출·자격 증명·git·`referee_sealed/` 접근 없음.

```sh
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/fix_probe
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2
PY="/Users/topamini/code/양자연구/.venv/bin/python -I -B"

# 0. 기반 복사 및 출처 확인 (앞선 세션 실행, 해시 검증 완료)
$PY p0_setup.py

# 1. 정확 법칙 교차 검증(laws_own.npz, dmsim.BranchDM, analyst.cal_check), F8 합성곱 문턱 보정, 65개 검출력 표
$PY calib/p1_f8_calibrate.py | tee logs/p1_f8_calibrate.log

# 2. tree/ 패치 생성(hwlib.py, s3_probe.py, OPERATOR_GUIDE_KO.md) 뒤 patch.diff 및 registration_changes.json 생성
(
  diff -u base/chain/guide/OPERATOR_GUIDE_KO.md tree/chain/guide/OPERATOR_GUIDE_KO.md || true
  diff -u base/chain/guide/ref/hwlib.py tree/chain/guide/ref/hwlib.py || true
  diff -u base/chain/guide/ref/s3_probe.py tree/chain/guide/ref/s3_probe.py || true
) > patch.diff
$PY calib/p1b_make_reg_changes.py | tee logs/p1b_make_reg_changes.log

# 3. 단위·경계·음성대조·오프라인 Aer 통합 시험 (임시 디렉터리 /tmp/v43_fix_probe_unit_* 자동 삭제)
set -o pipefail
$PY tests/t_probe_unit.py | tee logs/t_probe_unit.log

# 4. 전체 등록 절차 90,000회 몬테카를로 OC (9개 SPEC 설정 × 각 10,000회, 작업자 2개 × 스레드 1개)
$PY sim/p2_full_oc.py --trials 10000 --chunk 250 --workers 2 | tee logs/p2_full_oc.log

# 5. results.json 집계
$PY sim/p3_write_results.py | tee logs/p3_write_results.log
```

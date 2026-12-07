# FIXER sigma (캠페인 v4.3, 결정 H-D8 항목 (3)) — 재현 명령

모든 명령은 시뮬레이션 전용이며 IBM 호출, 자격 증명, `git`을 사용하지 않는다. 임시 봉인 디렉터리(`/tmp/v43_fix_sigma_enum`)는 저장소 밖에 만들고 끝에 삭제한다.

```sh
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/fix_sigma
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2
PY=/Users/topamini/code/양자연구/.venv/bin/python
BASE=/tmp/v43_fix_sigma_enum

# 1. base/ 출처와 동결 v4.2 등록 핀 대조 (42/42 원본 일치, 33/33 핀 일치)
"$PY" -I -B tests/p0_provenance.py --out out/p0_provenance.json

# 2. 테스트 체인 조립 (testchain/chain + testchain/campaign_v4_3_sigmatest.json)
"$PY" -I -B tests/p1_build_testchain.py

# 3. 수정 체인 임시 인스턴스 생성 + 전체 예행연습(--phase all, package_all 포함) + 단위 시험 U1..U8
rm -rf "$BASE" && mkdir -p "$BASE/fixed" "$BASE/pc42"
TREG=testchain/campaign_v4_3_sigmatest.json
TSHA=2d1851e68555aa89ab0d959b9883de56eff7a1fbc4457c3f7f8f364a0c4954ec
"$PY" -I -B testchain/chain/secrets/reblind_v4x.py prepare \
  --registration "$TREG" --registration-sha256 "$TSHA" --out "$BASE/fixed/inst"

"$PY" -I -B testchain/chain/guide/ref/rehearsal_v42.py \
  --base "$BASE/fixed/run" --registration "$TREG" --registration-sha256 "$TSHA" \
  --instance "$BASE/fixed/inst" --phase all --out "$BASE/fixed/rehearsal_all.json" \
  > logs/r1_rehearsal_all.log 2>&1; echo "exit $?" >> logs/r1_rehearsal_all.log

"$PY" -I -B tests/t4_units.py \
  --run "$BASE/fixed/run" --instance "$BASE/fixed/inst" --scratch "$BASE/fixed/u_scratch" \
  --out out/t4_units.json > logs/t4_units.log 2>&1

# 4. 고정 v4.2 체인 양성 대조 (읽기 전용)
"$PY" -I -B tests/t2_v42_control.py \
  --base "$BASE/pc42" --out out/t2_v42_control.json > logs/t2_v42_control.log 2>&1
echo "exit $?" >> logs/t2_v42_control.log

# 5. 전체 7,257,600 배정 σ 열거 시험 (수정 체인 33개 패키징 작업 공간 + v4.2 양성 대조 2개)
"$PY" -I -B tests/t3_enum_all.py \
  --run "$BASE/fixed/run" --label fixed --workers 3 \
  --out out/t3_enum_fixed.json > logs/t3_enum_fixed.log 2>&1
echo "exit $?" >> logs/t3_enum_fixed.log

"$PY" -I -B tests/t3_enum_all.py \
  --run "$BASE/pc42/run" --label v42_control --workers 3 \
  --out out/t3_enum_v42.json > logs/t3_enum_v42.log 2>&1
echo "exit $?" >> logs/t3_enum_v42.log

# 6. 임시 봉인 디렉터리 삭제 및 바이트코드 0건 확인
rm -rf "$BASE"
find . -name '*.pyc' -o -name '__pycache__'
```

- 통합 패치 `patch.diff`는 `base/` 대비 `tree/` 10개 파일의 unified diff(`a/...`, `b/...`)로 생성하고 임시 사본에 `patch -p1` 적용 후 바이트 단위 일치를 검증한 뒤 임시 사본을 삭제했다.
- 등록 변경안(`out/registration_changes.json`)과 `THEOREM_v4_2.md` §B4 수정안(`out/theorem_b4_edits.json`)은 모든 `old_text`가 `w14_campaign_v4_2/theory/THEOREM_v4_2.md`에서 정확히 1회 일치함을 검증했고 원본 파일은 수정하지 않았다.

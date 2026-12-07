# FIXER integrity — 재현 명령

모든 파이썬 명령은 `-I -B`와 아래 환경변수로 실행했다. IBM·자격증명·git 명령은 실행하지 않았다.

```sh
export PY=/Users/topamini/code/양자연구/.venv/bin/python
export FI=/Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/fix_integrity
export BASE=/Users/topamini/code/양자연구/research/r6_m4_redesign/w14_campaign_v4_2/integrate
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2
```

## 1. 테스트 등록 갱신 (`test_reg/` 및 `out/t0_registration_changes.json`)

```sh
$PY -I -B "$FI/tests/t0_build_test_registration.py"
```

## 2. 변조·바이트코드·적재 시 무결성 시험 (`out/t2_tamper.json`)

```sh
rm -rf /tmp/v43_fix_integrity_t2
$PY -I -B "$FI/tests/t2_tamper.py" /tmp/v43_fix_integrity_t2
rm -rf /tmp/v43_fix_integrity_t2
```

## 3. p-값 예외 격리 시험 (`out/t3_pvalue.json`)

```sh
$PY -I -B "$FI/tests/t3_pvalue.py"
```

## 4. 최종 코드 스팟 리허설 (`out/t5_rehearsal_spot.json`)

```sh
rm -rf /tmp/v43_fix_integrity_reh && mkdir -p /tmp/v43_fix_integrity_reh
REG="$FI/test_reg/campaign_v4_3_fixintegrity_TEST.json"
RSHA=$(awk '{print $1}' "$FI/test_reg/campaign_v4_3_fixintegrity_TEST.sha256")
$PY -I -B "$FI/work/chain/secrets/reblind_v4x.py" prepare \
  --registration "$REG" --registration-sha256 "$RSHA" --out /tmp/v43_fix_integrity_reh/inst
$PY -I -B "$FI/work/chain/guide/ref/rehearsal_v42.py" \
  --base /tmp/v43_fix_integrity_reh/run \
  --registration "$REG" --registration-sha256 "$RSHA" \
  --instance /tmp/v43_fix_integrity_reh/inst \
  --phase all --only B05,B24,B26,B27,B30,B38 \
  --out "$FI/out/t5_rehearsal_spot.json"
rm -rf /tmp/v43_fix_integrity_reh
```

## 5. `patch.diff` 왕복 검증

```sh
rm -rf /tmp/v43_fix_integrity_patchcheck && mkdir -p /tmp/v43_fix_integrity_patchcheck
cp -R "$BASE/chain" /tmp/v43_fix_integrity_patchcheck/chain
cp -R "$BASE/rule" /tmp/v43_fix_integrity_patchcheck/rule
find /tmp/v43_fix_integrity_patchcheck -name '__pycache__' -exec rm -rf {} + 2>/dev/null || true
(cd /tmp/v43_fix_integrity_patchcheck && patch -p1 < "$FI/patch.diff")
diff -rq -x '__pycache__' /tmp/v43_fix_integrity_patchcheck/chain "$FI/work/chain"
diff -rq -x '__pycache__' /tmp/v43_fix_integrity_patchcheck/rule "$FI/work/rule"
rm -rf /tmp/v43_fix_integrity_patchcheck
```

## 6. `THEOREM_v4_2.md` 정정안 유일 일치 검증 (`out/theorem_v4_2_edits.json`)

```sh
$PY -I -B -c '
import json
txt = open("/Users/topamini/code/양자연구/research/r6_m4_redesign/w14_campaign_v4_2/theory/THEOREM_v4_2.md", encoding="utf-8").read()
ed = json.load(open("/Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/fix_integrity/out/theorem_v4_2_edits.json", encoding="utf-8"))
assert all(txt.count(e["old_text"]) == 1 for e in ed["edits"])
print("ALL", len(ed["edits"]), "THEOREM EDITS UNIQUE")
'
```

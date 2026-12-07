#!/bin/zsh
# v2_rehearsal.sh -- Run the mandatory rehearsal (OPERATOR_GUIDE_KO.md §1.2 (a)) literally through
# USER_PACKAGE/tools/r6env.sh and r6py on the integrated v4.3 USER_PACKAGE + campaign_v4_3_DRAFT.json.
# Usage: zsh v2_rehearsal.sh <scratch dir outside repo> <out json>
set -u
SCR=$1
OUT_JSON=$2
W15="/Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3"
mkdir -p "$SCR/home" "$SCR/tmp"
export HOME="$SCR/home"
export TMPDIR="$SCR/tmp"
export R6PKG="$W15/USER_PACKAGE"
export R6_TAG="v2"
export PY="/Users/topamini/code/양자연구/.venv/bin/python"
export REG="$W15/campaign_v4_3_DRAFT.json"
export PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=2
export VECLIB_MAXIMUM_THREADS=2
export OPENBLAS_NUM_THREADS=2

source "$R6PKG/tools/r6env.sh" || exit 2
export REG_SHA=$(cut -d' ' -f1 "$REG_SHA_FILE")
[ "$(shasum -a 256 "$REG" | cut -d' ' -f1)" = "$REG_SHA" ] || { echo "REG sha mismatch"; exit 2; }

r6py "$PKG/tools/check_user_package.py" --registration "$REG" --registration-sha256 "$REG_SHA" --show > "$SCR/v2_check.txt"
CHK_RC=$?
echo "check_user_package rc=$CHK_RC"
head -5 "$SCR/v2_check.txt"
[ "$CHK_RC" -eq 0 ] || exit "$CHK_RC"

rm -rf "$RH"
r6py "$PKG/secrets/reblind_v4x.py" prepare --registration "$REG" --registration-sha256 "$REG_SHA" --out "$RH/inst" > "$SCR/v2_reblind.json"
RB_RC=$?
echo "reblind rc=$RB_RC"
[ "$RB_RC" -eq 0 ] || exit "$RB_RC"

r6py "$G/rehearsal_v42.py" --base "$RH/run" --registration "$REG" --registration-sha256 "$REG_SHA" \
    --instance "$RH/inst" --phase all --out "$RH/rehearsal.json"
RH_RC=$?
echo "rehearsal rc=$RH_RC"
mkdir -p "$(dirname "$OUT_JSON")"
cp "$RH/rehearsal.json" "$OUT_JSON"
echo "files in R6_PYCACHE: $(ls -A "$R6_PYCACHE" | wc -l | tr -d ' ')"
echo "leftover r6_pyc dirs in TMPDIR: $(find "$TMPDIR" -maxdepth 1 -name 'r6_pyc_*' | wc -l | tr -d ' ')"
exit "$RH_RC"

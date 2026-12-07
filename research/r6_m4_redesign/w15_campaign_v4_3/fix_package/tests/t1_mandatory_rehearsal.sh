#!/bin/zsh
# t1: the guide's mandatory rehearsal (section 1.2 (a)) LITERALLY, through r6env.sh / r6py, on the TRIAL package +
# TRIAL registration (paths re-pointed into the package; every package file pinned).  Scratch HOME outside the repo.
# Usage: zsh t1_mandatory_rehearsal.sh <scratch dir>
set -u
SCR=$1
FP=${0:A:h:h}
export HOME=$SCR/home; mkdir -p $HOME
export R6PKG=$FP/trial/USER_PACKAGE R6_TAG=t1 PY=/Users/topamini/code/양자연구/.venv/bin/python
export REG=$FP/trial/campaign_v4_3_TRIAL.json
export PYTHONDONTWRITEBYTECODE=1
source $R6PKG/tools/r6env.sh || exit 2
export REG_SHA=$(cut -d' ' -f1 $REG_SHA_FILE)
[ "$(shasum -a 256 $REG | cut -d' ' -f1)" = "$REG_SHA" ] || { echo "REG sha mismatch"; exit 2; }
r6py $PKG/tools/check_user_package.py --registration $REG --registration-sha256 $REG_SHA --show > $SCR/t1_check.txt; echo "check rc=$?"
head -4 $SCR/t1_check.txt
rm -rf "$RH"
r6py $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 $REG_SHA --out $RH/inst > $SCR/t1_reblind.json; echo "reblind rc=$?"
time r6py $G/rehearsal_v42.py --base $RH/run --registration $REG --registration-sha256 $REG_SHA \
    --instance $RH/inst --phase all --out $RH/rehearsal.json
echo "rehearsal rc=$?"
cp $RH/rehearsal.json $SCR/t1_rehearsal.json
ls -A $R6_PYCACHE | wc -l | xargs echo "files in empty pycache prefix:"

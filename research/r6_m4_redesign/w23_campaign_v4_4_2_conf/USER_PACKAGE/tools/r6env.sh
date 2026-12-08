# r6env.sh -- campaign v4.4 operator environment (bash and zsh; guide OPERATOR_GUIDE_KO.md section 0.5).
# Usage (once per terminal, before any guide command):
#   export R6PKG=<this USER_PACKAGE directory>      # the ONLY package the user runs (pinned by the registration)
#   export R6_TAG=<one tag per attempt, e.g. 20261215a>
#   source "$R6PKG/tools/r6env.sh"
# It sets the guide's paths and defines r6py = "$PY" -I -B -X pycache_prefix=<empty directory>: isolated mode, no
# bytecode written, and no bytecode read next to a chain file (M4H decision H-D8 items 2 and 4; V-eval5 G7 / M4).
# A shell FUNCTION is used instead of a variable holding flags: zsh does not split an unquoted variable into words.
# Nothing here contacts IBM, reads a credential or writes inside the repository.

if [ -z "${R6PKG:-}" ] || [ ! -f "$R6PKG/guide/OPERATOR_GUIDE_KO.md" ] || [ ! -f "$R6PKG/tools/check_user_package.py" ]; then
  echo "r6env: set R6PKG to the USER_PACKAGE directory first (it holds guide/ and tools/)" >&2
  return 1 2>/dev/null || exit 1
fi
if [ -z "${R6_TAG:-}" ]; then
  echo "r6env: set R6_TAG first (one tag per attempt, letters/digits only, e.g. 20261215a)" >&2
  return 1 2>/dev/null || exit 1
fi
case "$R6_TAG" in
  *[!A-Za-z0-9_-]*) echo "r6env: R6_TAG may hold only letters, digits, _ and -" >&2; return 1 2>/dev/null || exit 1 ;;
esac

R6PKG="$(cd "$R6PKG" && pwd)"; export R6PKG
_r6_d="$R6PKG"
while [ "$_r6_d" != "/" ] && [ ! -f "$_r6_d/w11_campaign_v4/campaign_v4.json" ]; do _r6_d="$(dirname "$_r6_d")"; done
if [ "$_r6_d" = "/" ]; then
  echo "r6env: research/r6_m4_redesign not found above $R6PKG" >&2
  unset _r6_d; return 1 2>/dev/null || exit 1
fi
export R6="$_r6_d"; unset _r6_d
export PKG="$R6PKG"                                   # package root (guide, protocol44, secrets, rule, tools)
export G="$PKG/guide/ref"                             # reference scripts (chain R)
: "${REG:=$(dirname "$R6PKG")/campaign_v4_4_2_conf.json}" # frozen v4.4 registration (next to USER_PACKAGE)
export REG
export REG_SHA_FILE="${REG%.json}.sha256"            # its sha256 record (compare with the PUBLIC record too)
: "${PY:=$HOME/r6_hw_venv/bin/python}"; export PY  # operating venv (guide 1.1)
export INST="$HOME/r6_v442c_inst_$R6_TAG"              # re-blinded instance of this attempt (outside the repository)
export RB0="$HOME/r6_v442c_inst_${R6_TAG}_readback"    # downloads of the instance's public files (outside $INST)
export WS="$HOME/r6_v442c_ws_$R6_TAG"                  # workspace of this attempt (one workspace = one attempt)
export RB="$HOME/r6_v442c_ws_${R6_TAG}_readback"       # downloads of the attempt's public files (outside $WS and $INST)
export RH="$HOME/r6_v442c_rehearsal_tmp"               # rehearsal scratch (deleted after the rehearsal, guide 10.3)
: "${BK:=ibm_kingston}"; export BK                   # backend (U-1)
: "${R6_PYCACHE:=$HOME/.r6_empty_pycache}"; export R6_PYCACHE  # stays EMPTY: -B writes nothing, so nothing is read from it
mkdir -p "$R6_PYCACHE" && chmod 700 "$R6_PYCACHE"

r6py() { "$PY" -I -B -X "pycache_prefix=$R6_PYCACHE" "$@"; }

echo "r6env: PKG=$PKG"
echo "r6env: REG=$REG"
echo "r6env: PY=$PY   INST=$INST   WS=$WS   RB0=$RB0   RB=$RB   RH=$RH   BK=$BK"
echo "r6env: run every guide command as: r6py \$G/<script> ...   (first: r6py \$PKG/tools/check_user_package.py ...)"

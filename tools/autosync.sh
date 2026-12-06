#!/bin/bash
# autosync.sh — commit every change in this repository and push it to origin/main.
#
#   tools/autosync.sh loop [interval_sec]     poll for changes (default 30 s) and sync each time
#   tools/autosync.sh once ["commit message"] sync now (waits up to 60 s for a running sync)
#
# Untracked files that are executables/objects or larger than 50 MB are appended to
# .git/info/exclude instead of being committed. A mkdir lock (.git/autosync.lock) prevents
# two syncs from running at the same time; a lock older than 10 minutes is treated as stale.
# Log: .git/autosync.log (not committed).
set -u
REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO" || exit 1
LOCK="$REPO/.git/autosync.lock"
LOG="$REPO/.git/autosync.log"
TRAILER="Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
MAXSZ=$((50 * 1024 * 1024))

log() { echo "$(date '+%F %T') $*" >> "$LOG"; }

acquire() {
  if [ -d "$LOCK" ] && [ -n "$(find "$LOCK" -maxdepth 0 -mmin +10 2>/dev/null)" ]; then
    rmdir "$LOCK" 2>/dev/null && log "removed stale lock"
  fi
  mkdir "$LOCK" 2>/dev/null
}
release() { rmdir "$LOCK" 2>/dev/null; }

exclude_unwanted() {
  git ls-files --others --exclude-standard -z | while IFS= read -r -d '' f; do
    [ -f "$f" ] || continue
    sz=$(stat -f%z "$f" 2>/dev/null || echo 0)
    mt=$(file -b --mime-type "$f" 2>/dev/null)
    case "$mt" in
      application/x-mach-binary|application/x-executable|application/x-sharedlib|application/x-object) skip=1 ;;
      *) skip=0 ;;
    esac
    if [ "$skip" = 1 ] || [ "$sz" -gt "$MAXSZ" ]; then
      printf '/%s\n' "$f" >> .git/info/exclude
      log "excluded $f ($mt, $sz bytes)"
    fi
  done
}

push_main() {
  local i
  for i in 1 2 3; do
    if git push -q origin HEAD:main >> "$LOG" 2>&1; then
      git update-ref refs/remotes/origin/main HEAD
      log "pushed $(git rev-parse --short HEAD)"
      return 0
    fi
    log "push failed (attempt $i); trying pull --rebase"
    if ! git pull -q --rebase origin main >> "$LOG" 2>&1; then
      git rebase --abort > /dev/null 2>&1
      log "pull --rebase failed; manual attention needed"
      return 1
    fi
    sleep $((i * 5))
  done
  return 1
}

sync_once() {
  local msg="${1:-}" n
  exclude_unwanted
  git add -A > /dev/null 2>&1
  if ! git diff --cached --quiet; then
    n=$(git diff --cached --name-only | wc -l | tr -d ' ')
    [ -z "$msg" ] && msg="auto-sync: $(date '+%F %T') (${n} files)"
    if ! git commit -q -m "$msg" -m "$TRAILER" >> "$LOG" 2>&1; then
      log "commit failed"
      return 1
    fi
    log "committed $(git rev-parse --short HEAD): $msg"
  fi
  # push whenever local main is ahead of the last known remote state
  if [ "$(git rev-parse HEAD)" != "$(git rev-parse -q --verify refs/remotes/origin/main 2>/dev/null)" ]; then
    push_main
  fi
}

case "${1:-loop}" in
  once)
    for _ in $(seq 1 60); do
      if acquire; then sync_once "${2:-}"; rc=$?; release; exit $rc; fi
      sleep 1
    done
    log "once: lock busy for 60 s, giving up"; exit 2 ;;
  loop)
    iv="${2:-30}"
    log "loop start (every ${iv}s, pid $$)"
    while true; do
      if acquire; then sync_once ""; release; fi
      sleep "$iv"
    done ;;
  *) echo "usage: $0 loop [interval] | once [message]" >&2; exit 64 ;;
esac

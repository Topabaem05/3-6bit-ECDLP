#!/bin/bash
# Download public text/data files of geoAlpine/ai-quantum-cryptanalysis pinned to one commit.
# Usage: fetch_sources.sh <list_file> <dest_dir> <manifest_tsv>
# list lines: <repo_path>\t<kind>   kind in {text,data,code}; code is stored with a .txt suffix (never executed)
set -euo pipefail
LIST="$1"; DEST="$2"; MAN="$3"
SHA=5bfcf78f865963549fe85a66b5b1edddcdab5a9c
BASE="https://raw.githubusercontent.com/geoAlpine/ai-quantum-cryptanalysis/$SHA"
DATE=$(date -u +%Y-%m-%dT%H:%MZ)
while IFS=$'\t' read -r P KIND; do
  [ -z "$P" ] && continue
  if [ "$KIND" = code ]; then OUT="$DEST/code_text/$P.txt"; else OUT="$DEST/$P"; fi
  mkdir -p "$(dirname "$OUT")"
  curl -sS -f -L --max-filesize 104857600 -m 120 "$BASE/$P" -o "$OUT"
  SZ=$(stat -f %z "$OUT"); H=$(shasum -a 256 "$OUT" | cut -d' ' -f1)
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$BASE/$P" "${OUT#$DEST/}" "$SZ" "$H" "$DATE" "$KIND" >> "$MAN"
done < "$LIST"

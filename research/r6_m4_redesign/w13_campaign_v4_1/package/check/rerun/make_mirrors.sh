#!/bin/sh
# byte-identical scratch mirrors of research/r6_m4_redesign (+ the repository .gitignore and tools/autosync.sh)
. "$(dirname "$0")/env.sh"
R6=/Users/topamini/code/양자연구/research/r6_m4_redesign
for M in mirrorA mirrorB; do
  rm -rf $S/$M; mkdir -p $S/$M/research $S/$M/tools
  rsync -a --exclude __pycache__ --exclude "$PK/check/out" --exclude "$PK/check/logs" $R6 $S/$M/research/
  cp -p /Users/topamini/code/양자연구/.gitignore $S/$M/ && cp -p /Users/topamini/code/양자연구/tools/autosync.sh $S/$M/tools/
done
echo mirrors ready

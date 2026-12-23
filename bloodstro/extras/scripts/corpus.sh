#!/bin/bash
# Compress a corpus with the extras brotli/gzip/minify and verify against the reference tools.
# usage: scripts/corpus.sh <dist dir>   (gathers *.html *.css *.js *.svg *.json *.xml flat into a temp dir)
set -e
export PATH=$HOME/.blood/bin:$PATH
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=${1:?dist dir}
C=/tmp/bs-corpus; O=/tmp/bs-corpus-out
rm -rf $C $O; mkdir -p $C $O
i=0
find "$SRC" -type f \( -name '*.html' -o -name '*.css' -o -name '*.js' -o -name '*.svg' -o -name '*.json' -o -name '*.xml' \) | sort | while read f; do
  i=$((i+1)); cp "$f" "$C/$(printf %03d $i)_$(basename "$f")"
done
BS_CORPUS=$C BS_CORPUS_OUT=$O bash "$HERE/standalone.sh" test extras/src/compress_tests.blood -k corpus | tail -2
tot=0; br=0; gz=0; rbr=0; rgz=0; ok=0; n=0
for f in $C/*; do
  b=$(basename $f); n=$((n+1))
  brotli -dc $O/$b.br | cmp -s - $f || { echo "BROTLI MISMATCH $b"; exit 1; }
  gzip -dc $O/$b.gz | cmp -s - $f || { echo "GZIP MISMATCH $b"; exit 1; }
  s=$(stat -c%s $f); tot=$((tot+s))
  br=$((br+$(stat -c%s $O/$b.br))); gz=$((gz+$(stat -c%s $O/$b.gz)))
  rbr=$((rbr+$(brotli -c -q 11 $f | wc -c))); rgz=$((rgz+$(gzip -9c $f | wc -c)))
done
echo "files=$n raw=$tot bs_br=$br bs_gz=$gz ref_br11=$rbr ref_gz9=$rgz (all $n round-trip through reference brotli -d and gzip -d)"

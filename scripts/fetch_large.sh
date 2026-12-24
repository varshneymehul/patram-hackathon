#!/bin/sh
# Fetch one large Hugging Face file in 8 parallel chunks and check its SHA-256.
# usage: fetch_large.sh <repo> <revision> <file> <sha256> <output folder>
set -eu
url="https://huggingface.co/$1/resolve/$2/$3"; out="$5/$3"; n=8
size=$(curl -sIL "$url" | tr -d '\r' | awk 'tolower($1)=="content-length:"{s=$2} END{print s}')
step=$(( size / n + 1 )); i=0; pids=""
while [ $i -lt $n ]; do
  from=$(( i * step )); to=$(( from + step - 1 )); [ $to -ge $size ] && to=$(( size - 1 ))
  curl -sfL --retry 5 --retry-all-errors -r "$from-$to" "$url" -o "$out.part$i" & pids="$pids $!"
  i=$(( i + 1 ))
done
for p in $pids; do wait "$p"; done
i=0; : > "$out.tmp"
while [ $i -lt $n ]; do cat "$out.part$i" >> "$out.tmp"; rm "$out.part$i"; i=$(( i + 1 )); done
got=$(shasum -a 256 "$out.tmp" | cut -d' ' -f1)
[ "$got" = "$4" ] || { echo "checksum mismatch for $3" >&2; exit 1; }
mv "$out.tmp" "$out"; echo "ok $3"

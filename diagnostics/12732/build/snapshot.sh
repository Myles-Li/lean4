#!/usr/bin/env bash
set -euo pipefail
root=$(realpath "$1")
dest=$(realpath -m "$2")
mkdir "$dest"
mkdir "$dest"/{lib,src}
cd "$root/build/release/stage1"
cp -a --reflink=auto bin include "$dest/"
cp -a --reflink=auto lib/lean "$dest/lib/"
cp -a --reflink=auto "$root/src" "$dest/src/lean"
for f in bin/lean lib/lean/libleanshared.so lib/lean/Lean/Compiler/InitAttr.olean*; do
  cmp "$f" "$dest/$f"
done
"$dest/bin/lean" --version
"$dest/bin/lean" --print-prefix

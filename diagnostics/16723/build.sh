#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Usage from this directory: bash build.sh path/to/Specialize.lean new-directory
set -euo pipefail
test "$#" = 2
lean --version | grep -F '7ce91483473c10498e939add51e96b26f0008bbb'
sha=$(sha256sum < "$1" | cut -d' ' -f1)
case "$sha" in
  3ba441bcdc35180adf50739976686dccf30ecdc965adc74eaad802008fb56ddf) echo stock ;;
  e0287e9763960c82006113177e932d17555d0361791d103412cccc41ba77c43c) echo 7aad4c4 ;;
  bf5287db4dc032db61fdc62214aed6bcc5e69919749c66dd2865ca57d663750d) echo 5352f17 ;;
  *) echo "unexpected source digest $sha" >&2; exit 1 ;;
esac
lib=${LEAN_MODULE_DIR:-$(lean --print-prefix)/lib/lean}
export LEAN_NUM_THREADS=1
export LEAN_PATH="$lib"
mkdir -- "$2"
m=Lean/Compiler/LCNF/Specialize
mkdir -p "$2/Lean/Compiler/LCNF"
cp "$1" "$2/$m.lean"
cp Driver.lean "$2/"
cd "$2"
lean -j1 -Dcompiler.postponeCompile=false -c Driver.c Driver.lean
leanc -O3 -c Driver.c -o Driver.o
lean -j1 -Dcompiler.postponeCompile=false -c Pass.c -o "$m.olean" "$m.lean"
leanc -O3 -DLEAN_EXPORTING -c Pass.c -o Pass.o
leanc -rdynamic -Wl,--threads=1 Driver.o Pass.o -o driver
for sub in . Lean Lean/Compiler Lean/Compiler/LCNF; do
  for path in "$lib/$sub/"*; do
    name=$(basename "$path")
    if [[ "$sub" = Lean/Compiler/LCNF && "$name" = Specialize.* ]]; then continue; fi
    if [[ ! -e "$sub/$name" ]]; then ln -s "$path" "$sub/$name"; fi
  done
done
sha256sum Pass.o driver

#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Only after change.sh narrow fails at ByteArray.append_eq_fastAppend.
set -euo pipefail
pkg=$(cd "$(dirname "$0")/.." && pwd)
base=$(realpath "$1")
cd "$base/main"
array=src/Init/Data/Array/Lemmas.lean
byte=src/Init/Data/ByteArray/Basic.lean
newtest=tests/elab/arraySliceToList.lean
p1="$pkg/evidence/fix/array-slices.patch"
p2="$pkg/compat/bytearray.patch"
test ! -e "$base/narrow"
grep 'Built Init.Data.Array.Lemmas ' "$base/narrow.log"
grep 'error: Init/Data/ByteArray/Basic.lean:187:76: unsolved goals' "$base/narrow.log"
grep -F 'List.drop (a.data.size + b.data.size) a.data.toList = []' "$base/narrow.log"
cmp "$byte" "$base/source/$byte"
git apply --reverse --check "$p1"
git apply --check --whitespace=error "$p2"
git apply "$p2"
sha256sum "$array" "$byte" "$newtest"
bash "$pkg/build/stage1.sh" "$base" rebuild > "$base/narrow-rebuild.log" 2>&1 || {
  grep 'error:' "$base/narrow-rebuild.log" | head -20
  exit 1
}
grep 'Built Init.Data.ByteArray.Basic ' "$base/narrow-rebuild.log"
bash "$pkg/build/snapshot.sh" "$base/main" "$base/narrow"
"$base/narrow/bin/lean" -j1 -DwarningAsError=true "$newtest"
bash "$pkg/build/suite.sh" "$base" "$base/tests-narrow"
git apply --reverse --check "$p2" "$p1"
git apply --reverse "$p2" "$p1"
cmp "$array" "$base/source/$array"
cmp "$byte" "$base/source/$byte"
test ! -e "$newtest"

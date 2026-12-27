#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run after a clean stock build. Each candidate starts with the original source text.
set -euo pipefail
pkg=$(cd "$(dirname "$0")/.." && pwd)
base=$(realpath "$1")
which=$2
cd "$base/main"
target=src/Init/Data/Array/Lemmas.lean
case "$which" in
  suffix) patch=$pkg/compat/suffix.patch; testfile=tests/elab/arraySuffixToList.lean ;;
  narrow) patch=$pkg/evidence/fix/array-slices.patch; testfile=tests/elab/arraySliceToList.lean ;;
  *) echo 'Expected suffix or narrow' >&2; exit 2 ;;
esac
cmp "$target" "$base/source/$target"
test ! -e "$testfile"
test ! -e "$base/$which"
git apply --check --whitespace=error "$patch"
git apply "$patch"
sha256sum "$target" "$testfile"
bash "$pkg/build/stage1.sh" "$base" rebuild > "$base/$which.log" 2>&1 || {
  tail -40 "$base/$which.log"; exit 1;
}
grep 'Built Init.Data.Array.Lemmas ' "$base/$which.log"
bash "$pkg/build/snapshot.sh" "$base/main" "$base/$which"
"$base/$which/bin/lean" -j1 -DwarningAsError=true "$testfile"
bash "$pkg/build/suite.sh" "$base" "$base/tests-$which"
# Reverse only this script's patch in the disposable build source.
git apply --reverse --check "$patch"
git apply --reverse "$patch"
cmp "$target" "$base/source/$target"
test ! -e "$testfile"

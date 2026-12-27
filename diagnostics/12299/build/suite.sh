#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run the same set of existing tests for each build. Check new files separately.
set -euo pipefail
base=$(realpath "$1")
dest=$(realpath -m "$2")
mkdir -p "$dest"
unset LEAN_PATH LEAN_SYSROOT LEAN_WORKER_PATH
export LEAN_NUM_THREADS=2
cd "$base/main/build/release/stage1"
export PATH="$PWD/bin:$base/deps/tool/cmake/data/bin:$PATH"
{
  lean --version
  lake --version
  ctest --version
  sha256sum bin/lean lib/lean/libleanshared.so lib/lean/Init/Data/Array/Lemmas.olean* \
    ../../../src/Init/Data/Array/Lemmas.lean
} > "$dest/version.txt"
pattern='^(elab|elab_fail)/.*([aA]rray|[sS]lice|[vV]ector|[tT]ake[Dd]rop|[eE]xtract|[sS]imp_?[nN][fF]|[sS]imp_?[lL]oop)'
rc=0
nice -n 10 ctest --no-tests=error -j2 -R "$pattern" -E 'elab/array(Slice|Suffix)ToList.lean' \
  --output-on-failure --output-junit "$dest/results.xml" > "$dest/ctest.log" 2>&1 || rc=$?
tail -10 "$dest/ctest.log"
echo "$rc" > "$dest/exit.txt"
exit "$rc"

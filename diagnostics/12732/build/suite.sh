#!/usr/bin/env bash
# Run unchanged CTest cases in a built Lean tree, capturing per-test results.
set -euo pipefail
root=$(realpath "$1")
out=$(realpath -m "$2")
mkdir "$out"
unset LEAN_PATH LEAN_SYSROOT LEAN_WORKER_PATH
export LEAN_NUM_THREADS=2 TMPDIR="$out" LEAN_CC=/usr/bin/gcc
cd "$root/build/release/stage1"
export PATH="$PWD/bin:$root/../deps/tool/cmake/data/bin:$PATH"
{
  lean --version
  sha256sum bin/lean lib/lean/libleanshared.so lib/lean/Lean/Compiler/InitAttr.olean* \
    "$root/src/Lean/Compiler/InitAttr.lean"
  ctest --version
} >"$out/version.log"
ctest -j3 --output-on-failure --no-tests=error --output-junit "$out/results.xml" \
  -R '^(server_interactive/|pkg/(module|user_attr|user_attr_app|initialize|deprecated_option)$|elab/.*([oO]ption|[iI]nitialize|[tT]raceClass)|misc/.*(incr|option)|deprecated/elab/eqnOptions)' \
  >"$out/ctest.log" 2>&1 || { tail -25 "$out/ctest.log"; exit 1; }
tail -4 "$out/ctest.log"

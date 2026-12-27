#!/usr/bin/env bash
# Run unchanged CTest cases in a built Lean tree, capturing per-test results.
set -euo pipefail
root=$(realpath "$1")
out=$(realpath -m "$2")
mkdir "$out"
unset LEAN_PATH LEAN_SYSROOT LEAN_WORKER_PATH
export LEAN_NUM_THREADS=2
cd "$root/build/release/stage1"
export PATH="$PWD/bin:$PATH"
{
  lean --version
  sha256sum bin/lean lib/lean/libleanshared.so lib/lean/Lean/Elab/MutualDef.olean* \
    "$root/src/Lean/Elab/MutualDef.lean"
  ctest --version
} >"$out/version.log"
ctest -j3 --output-on-failure --no-tests=error --output-junit "$out/results.xml" \
  -R '^(server_interactive/|elab/.*([mM]utual|[pP]rotected|[aA]utoImplicit|[pP]ublic))' \
  >"$out/ctest.log" 2>&1 || { tail -25 "$out/ctest.log"; exit 1; }
tail -4 "$out/ctest.log"

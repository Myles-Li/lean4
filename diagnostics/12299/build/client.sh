#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail
pkg=$(cd "$(dirname "$0")/.." && pwd)
tool=$(realpath "$1")
bat=$(realpath "$2/work/.lake/build/lib/lean")
test -f "$bat/Batteries/Data/Array/Scan.olean"
unset LEAN_PATH LEAN_SYSROOT LEAN_WORKER_PATH
mkdir "$3"
cd "$3"
cp "$pkg/evidence/fix/staged/ArraySlice.lean" "$pkg/compat/BatteriesClient.lean" .
export LEAN_NUM_THREADS=1
"$tool/bin/lean" -j1 -DwarningAsError=true -o ArraySlice.olean ArraySlice.lean
LEAN_PATH="$PWD:$bat" "$tool/bin/lean" -j1 -DwarningAsError=true BatteriesClient.lean
sha256sum ArraySlice.lean BatteriesClient.lean

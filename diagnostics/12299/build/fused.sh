#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run after client.sh, including after its expected exit 1 with the migrated B build.
set -euo pipefail
pkg=$(cd "$(dirname "$0")/.." && pwd)
tool=$(realpath "$1")
bat=$(realpath "$2/work/.lake/build/lib/lean")
cd "$(realpath "$3")"
cmp ArraySlice.lean "$pkg/evidence/fix/staged/ArraySlice.lean"
cmp BatteriesClient.lean "$pkg/compat/BatteriesClient.lean"
unset LEAN_PATH LEAN_SYSROOT LEAN_WORKER_PATH
export LEAN_NUM_THREADS=1
test "$(grep -c 'simp_array_slices$' BatteriesClient.lean)" = 2
sed '13s/simp_array_slices$/simp only [Array.take_eq_extract, Array.drop_eq_extract, Array.extract_extract, Nat.add_zero]/' \
  BatteriesClient.lean > Fused.lean
grep 'simp only \[Array.take_eq_extract' Fused.lean
LEAN_PATH="$PWD:$bat" "$tool/bin/lean" -j1 -DwarningAsError=true Fused.lean
sha256sum ArraySlice.lean BatteriesClient.lean Fused.lean

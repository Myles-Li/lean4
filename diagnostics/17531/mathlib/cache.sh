#!/usr/bin/env bash
set -euo pipefail
# Run inside the pinned mathlib source tree, with its manifest dependencies
# unpacked under .lake/packages by name. No changes to the manifest.
export PATH="$1/bin:$PATH" LEAN_NUM_THREADS=1 RAYON_NUM_THREADS=1
export MATHLIB_CACHE_DIR="$2" MATHLIB_CACHE_PARALLEL_MAX=2
mkdir -p "$2" .probe/Upload .probe/Batteries/Tactic .probe/Cache/Upload
export LEAN_PATH="$PWD/.probe" LEAN_SRC_PATH="$PWD"
for p in "$PWD"/.lake/packages/*; do LEAN_SRC_PATH="$LEAN_SRC_PATH:$p"; done
lean -j1 -c .probe/OpenPrivate.c -R .lake/packages/batteries -o .probe/Batteries/Tactic/OpenPrivate.olean \
  .lake/packages/batteries/Batteries/Tactic/OpenPrivate.lean
for name in Cli Env Infra Location Lean IO Hashing Requests Marker Query \
            Upload/Curl Upload/Rclone Upload/Azure Upload/S3 Upload/Defs Upload Lake Warning; do
    lean -j1 -c ".probe/$name.c" -o ".probe/Cache/$name.olean" "Cache/$name.lean"
done
lean -j1 -c .probe/Main.c Cache/Main.lean
for src in .probe/*.c .probe/Upload/*.c; do
   leanc -O1 -c "$src" -o "$src.o"
done
leanc -Wl,--threads=1 .probe/*.c.o .probe/Upload/*.c.o -o .probe/cache
.probe/cache get- --repo=leanprover-community/mathlib4 --cache-from=master \
    Mathlib.Order.Bounds.Basic Mathlib.Basic.Real.Basic

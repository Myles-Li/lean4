#!/usr/bin/env bash
# Build fresh, native Lean workers from one Linux x86_64 release.
set -euo pipefail
pkg=$(cd "$(dirname "$0")/.." && pwd)
root=$(realpath "$1")
out=$(realpath -m "$2")
shift 2
mkdir "$out"
cd "$out"
export LEAN_NUM_THREADS=2 LEAN_PATH='' PATH="$root/bin:$PATH"
unset LEAN_SYSROOT LEAN_WORKER_PATH
export TMPDIR="$out"
target=Lean/Elab/MutualDef
lean --version
cp "$pkg/build/Worker.lean" .
lean -j2 -c Worker.c Worker.lean
leanc -O3 -c Worker.c -o Worker.o
for name in "$@"; do
  (
  echo "Building $name"
  mkdir -p "$name"/{bin,src/Lean/Elab,lib/lean/Lean/Elab}
  cd "$name"
  cp "$root/src/lean/$target.lean" "src/$target.lean"
  if [[ $name != stock ]]; then
    git apply --check --whitespace=error "$pkg/fix/$name.patch"
    git apply "$pkg/fix/$name.patch"
  fi
  (cd src && lean -j2 -o "../lib/lean/$target.olean" -c ../module.c "$target.lean")
  leanc -O3 -DLEAN_EXPORTING -c module.c -o module.o
  leanc -rdynamic -Wl,--threads=2 ../Worker.o module.o -o bin/worker
  for sub in '' /Lean /Lean/Elab; do
    for f in "$root/lib/lean$sub"/*; do
      dst="lib/lean$sub/${f##*/}"
      if [[ ! -e $dst && $dst != lib/lean/$target.* ]]; then ln -s "$f" "$dst"; fi
    done
  done
  sha256sum "src/$target.lean" module.o bin/worker
  )
done

#!/usr/bin/env bash
# Build matched native Lake front ends. No changes to the supplied installation.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd -P)
L=$(realpath "$1")
archive=$(realpath "$2")
mkdir "$3"
W=$(cd "$3" && pwd -P)
cd "$W"
export LEAN_NUM_THREADS=1 PATH="$L/bin:$PATH" TMPDIR="$W"
unset LEAN_PATH LEAN_SRC_PATH LEAN_SYSROOT LAKE_HOME LAKE LEAN LAKE_OVERRIDE_LEAN
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
export GIT_CEILING_DIRECTORIES="$W"
commit=10a199ed5bdc1a997d2c8f9775cda8db49d1159e
lean --version
lake --version
test "$(lean --githash)" = c2d55cda014646dd97e790743207ee6cdfb0f106
echo "923c76b9b8c642d1021b5301f998ce38e59398852b01c692961aadb2099676bf  $archive" | sha256sum --check
mkdir original
prefix=lean4-$commit
tar -xzf "$archive" --no-same-owner --strip-components=1 -C original \
  "$prefix/src/lake/Lake/CLI/Main.lean" "$prefix/src/lake/LakeMain.lean" \
  "$prefix/tests/lake/tests/common.sh" "$prefix/tests/lake/tests/shake" \
  "$prefix/tests/lake/tests/shakeAddDownstream"
cp -R original patched
(
  cd patched
  git apply --check "$here/shake.patch" "$here/regression.patch"
  git apply "$here/shake.patch" "$here/regression.patch"
  sha256sum --check <<'SUMS'
52a97e35eb86bfc84fc420ef96f144c1a1e61edc7fe2b50f088e353b5f6e1d68  src/lake/Lake/CLI/Main.lean
80edb898ce80fece77a21f66a793049ab239a4bff04fa1a264ac77fcd15b0949  tests/lake/tests/shake/test.sh
SUMS
)
echo "Lean CLI and regression patches applied to $commit"
# The release provides all imports and a static libLake. The two explicit
# objects go before that archive. LakeMain is the unchanged public entry.
for tree in original patched; do
  cd "$W/$tree/src/lake"
  bin="$W/$tree/bin"
  mkdir "$bin"
  for dir in lib include src/lean share; do
    if [[ -d "$L/$dir" ]]; then ln -s "$L/$dir" "$W/$tree/$dir"; fi
  done
  for f in "$L"/bin/*; do
    if [[ ${f##*/} != lake ]]; then ln -s "$f" "$bin/${f##*/}"; fi
  done
  echo "Building $tree"
  sha256sum Lake/CLI/Main.lean LakeMain.lean
  lean -j1 -c Main.c Lake/CLI/Main.lean
  lean -j1 -c LakeMain.c LakeMain.lean
  leanc -O1 -o "$bin/lake" LakeMain.c Main.c -Wl,--threads=1
  "$bin/lake" --version
  sha256sum "$bin/lake"
done
echo "PASS native build"

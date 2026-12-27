#!/usr/bin/env bash
# Reconstruct the stage1 build inputs on Linux x86-64. Use a new directory.
set -euo pipefail
if [[ $# != 1 || $1 = *" "* || $1 != /* ]]; then
  echo 'Usage: bash build/prepare.sh /absolute/new/directory' >&2
  exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
if [[ -n ${ARCHIVES:-} ]]; then ARCHIVES=$(realpath "$ARCHIVES"); fi
mkdir "$1"
cd "$1"
BASE=$PWD
mkdir main
mkdir -p latest source deps/{tool,uv,cad/src/cadical}
fetch() {
  local dst=$1 sha=$2 url=$3
  if [[ "$dst" == latest.tar.zst && -n ${BOOTSTRAP:-} ]]; then
    cp "$BOOTSTRAP" "$dst"
  elif [[ -f "${ARCHIVES:-/nonexistent}/$dst" ]]; then
    cp "$ARCHIVES/$dst" "$dst"
  else
    curl -fLsS --retry 3 "$url" -o "$dst"
  fi
  echo "$sha  $dst" | sha256sum -c -
}
fetch src.tar.gz 923c76b9b8c642d1021b5301f998ce38e59398852b01c692961aadb2099676bf \
  https://codeload.github.com/leanprover/lean4/tar.gz/10a199ed5bdc1a997d2c8f9775cda8db49d1159e
fetch latest.tar.zst 484f1fb6e6f8494b76bb70ebea86eaeab03705bf31f43ab109b63b4b097615c3 \
  https://github.com/leanprover/lean4-nightly/releases/download/nightly-2026-12-26/lean-4.39.0-nightly-2026-12-26-linux.tar.zst
fetch uv.tar.gz 27e55cf7083913bfb6826ca78cde9de7647cded648d35f24163f2d31bb9f51cd \
  https://codeload.github.com/libuv/libuv/tar.gz/refs/tags/v1.51.0
fetch cadical.tar.gz 0a8ea563b5a25f5aa064634814edab45cc0e45111ea0f5d412a565f806fd7e11 \
  https://codeload.github.com/arminbiere/cadical/tar.gz/refs/tags/rel-3.0.1
fetch cmake.whl 3c17bb24dba15f8ecc3fd706afe04264410ef88796f4115c119327c961d5dc57 \
  https://files.pythonhosted.org/packages/cc/0a/2f17b5cc0d3ac1ce2324364c044d170d06167f8d6b7464ee76857114d95e/cmake-3.31.10-py3-none-manylinux_2_12_x86_64.manylinux2010_x86_64.whl
tar xzf src.tar.gz --strip-components=1 -C main
tar xzf src.tar.gz --strip-components=1 -C source
python3 -B "$here/unzstd.py" <latest.tar.zst | tar -xf - --strip-components=1 -C latest
tar xzf uv.tar.gz --strip-components=1 -C deps/uv
tar xzf cadical.tar.gz --strip-components=1 -C deps/cad/src/cadical
python3 -m zipfile -e cmake.whl deps/tool
chmod +x deps/tool/cmake/data/bin/{cmake,ctest,cpack}
cmake -S deps/uv -B deps/uv-out -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
  -DLIBUV_BUILD_TESTS=OFF -DBUILD_TESTING=OFF
cmake --build deps/uv-out --target uv_a -j2
(cd deps/cad/src/cadical && nice -n 10 make -j2 -f "$BASE/main/src/cadical.mk" \
  CXXFLAGS="-DNCLOSEFROM -fPIC -fvisibility=hidden -O1")
latest/bin/lean --version
test "$(latest/bin/lean --githash)" = 7ce91483473c10498e939add51e96b26f0008bbb
deps/tool/cmake/data/bin/cmake --version
echo '5daa6e5f7f48d7e9a37428b846419406ff0fa1dd4eeb8d30251f2974689fa297  main/src/Init/Data/Array/Lemmas.lean' | sha256sum -c -

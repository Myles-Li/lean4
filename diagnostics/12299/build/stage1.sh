#!/usr/bin/env bash
export BASE=$(realpath "$1")
unset LEAN_PATH LEAN_SYSROOT LEAN_WORKER_PATH
set -eu
cd "$BASE/main"
export LEAN_NUM_THREADS=${JOBS:-4}
export PATH="$BASE/deps/tool/cmake/data/bin:$BASE/latest/bin:$PATH"
export XDG_CACHE_HOME="$BASE/cache"
export LAKE_HOME="$BASE/lake-home"
export CC=/usr/bin/gcc CXX=/usr/bin/g++
if [[ "$2" == configure ]]; then
cmake --preset release -DSTAGE1_PREV_STAGE="$BASE/latest" -DUSE_MIMALLOC=OFF \
 -DCADICAL="$BASE/deps/cad/cadical" -DCADICAL_LIB="$BASE/deps/cad/libcadical.a" \
 -DCADICAL_INCLUDE_DIR="$BASE/deps/cad/src/cadical/src" -DLEANTAR="$BASE/latest/bin/leantar" \
 -DLIBUV_LIB="$BASE/deps/uv-out/libuv.a" -DLIBUV_INCLUDE_DIR="$BASE/deps/uv/include" \
 -DLEAN_PLATFORM_TARGET=x86_64-unknown-linux-gnu -DLEANC_EXTRA_CC_FLAGS=-O1 -DWFAIL=OFF
fi
nice -n 10 taskset -c "${CPUS:-8-11}" bash -c 'make -j"$(nproc)" -C build/release'
build/release/stage1/bin/lean --version

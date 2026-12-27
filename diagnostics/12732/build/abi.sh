#!/usr/bin/env bash
# Check generated caller and C++ provider, then compile a separate caller and execute it.
set -euo pipefail
tree=$(realpath "$1")
stage=$tree/build/release/stage1
mkdir "$2"
cp "$(dirname "$0")/Probe.lean" "$2/"
cd "$2"
unset LEAN_PATH LEAN_SYSROOT LEAN_WORKER_PATH
export PATH="$stage/bin:$PATH" LEAN_NUM_THREADS=2
sha256sum "$stage/lib/lean/libleanshared.so" | cut -d ' ' -f 1
grep -Fx 'uint8_t lean_has_mod_init_core(lean_object*);' "$stage/lib/temp/Lean/Compiler/InitAttr.c"
grep -Fx 'extern "C" LEAN_EXPORT uint8_t lean_has_mod_init_core(b_obj_arg sym) {' "$tree/src/library/ir_interpreter.cpp"
lean -DwarningAsError=true -c Probe.c Probe.lean
grep -Fx 'uint8_t lean_has_mod_init_core(lean_object*);' Probe.c
gcc -I"$stage/include" -O1 -o probe Probe.c -L"$stage/lib/lean" -lleanshared
export LD_LIBRARY_PATH="$stage/lib/lean"
ldd ./probe > linkage.log
grep -Fq "libleanshared.so => $stage/lib/lean/libleanshared.so" linkage.log
./probe | tee result
grep -Fxq 'present=true absent=false' result

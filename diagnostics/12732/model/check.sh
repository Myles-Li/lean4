#!/usr/bin/env bash
# Check the pure projection lemma, then replay its exported dependencies into a fresh kernel.
set -euo pipefail
bin=$(realpath "$1")
mkdir "$2"
cp "$(dirname "$0")/Projection.lean" "$2/"
cd "$2"
export PATH="$bin:$PATH" LEAN_PATH="$PWD" LEAN_NUM_THREADS=2
unset LEAN_WORKER_PATH LEAN_SYSROOT
lean --version
sha256sum Projection.lean
lean -DwarningAsError=true -o Projection.olean Projection.lean | tee axioms.txt
grep -Fxq "'Projection12732.project_run' depends on axioms: [propext, Classical.choice, Quot.sound]" axioms.txt
leanexport Projection -- Projection12732.project_run > theorem.export
grep -q project_run theorem.export
sha256sum theorem.export
leanchecker --from-export theorem.export

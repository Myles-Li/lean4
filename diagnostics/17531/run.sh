#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -lt 2 ] || [ "$#" -gt 3 ]; then
    echo "usage: bash run.sh LEAN_ROOT NEW_OUTPUT [UPSTREAM_TEST_DIR]" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$1" && pwd)
mkdir "$2"
out=$(cd "$2" && pwd)
export LEAN_NUM_THREADS=1 LEAN_PATH='' TMPDIR="$out"
upstream=$(realpath -m "${3:-$out/upstream}")
cd "$here"
python3 -B build.py "$root" "$out/build" | tee "$out/build.log"
python3 -B collect.py "$root" "$out/build" "$upstream" "$out/run.jsonl"
python3 -B audit.py "$out/run.jsonl" "$out/build.log"

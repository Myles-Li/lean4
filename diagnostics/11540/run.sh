#!/usr/bin/env bash
# Linux x86-64. Run outside any other build. Each output directory is new.
set -euo pipefail
if (( $# < 2 || $# > 3 )); then
  echo "Usage: bash run.sh LEAN_SYSROOT NEW_OUTPUT [LEAN_SOURCE_TREE]" >&2
  exit 2
fi
L=$(realpath "$1")
O=$(realpath -m "$2")
A=()
X=()
if (( $# == 3 )); then
  U=$(realpath "$3")
  A+=(--upstream "$U")
fi
if [[ -n "${RUN_CACHE:-}" ]]; then A+=(--cache "$(realpath "$RUN_CACHE")"); fi
if [[ -n "${EXTERNAL_ROOT:-}" ]]; then X+=(--external "$(realpath "$EXTERNAL_ROOT")"); fi
mkdir "$O"
export TMPDIR="$O" LEAN_PATH='' LEAN_NUM_THREADS=1 PYTHONUTF8=1
cd "$(dirname "$0")"
python3 -B prepare.py
"$L/bin/lean" --version
if [[ -n "${U:-}" ]]; then
  sha256sum_expected=$(realpath upstream.sha256)
  (cd "$U/tests/elab" && sha256sum -c "$sha256sum_expected")
  for p in minimal.patch extended.patch; do
    git -C "$U" apply --check "$(realpath "$p")"
  done
fi
python3 -B history.py "$L" > "$O/history.log"
if "$L/bin/lean" --version | grep -Fq 16508196e0df; then
  python3 -B verify.py "$L" "$O/suite" | tee "$O/check.log"
  exit
fi
python3 -B build.py "$L" "$O/build" 2>&1 | tee "$O/build.log"
python3 -B verify.py "$L" "$O/suite" --build "$O/build" "${A[@]}" | tee "$O/check.log"
python3 -B replay.py "$L" "$O/build" "$O/replay" "${X[@]}" 2>&1 | tee "$O/replay.log"

#!/usr/bin/env bash
# Two stage1 variants, 197 existing tests and a new regression. Use a new absolute scratch root.
set -euo pipefail
pkg=$(cd "$(dirname "$0")/.." && pwd)
work=$1
[[ $work == /* && $work != *" "* ]] || { echo "Use a new absolute path without spaces"; exit 2; }
mkdir "$work"
work=$(realpath "$work")
cd "$work"
export TMPDIR="$work"
unset LEAN_PATH LEAN_SYSROOT LEAN_WORKER_PATH
tree=$work/run/main
stage=$tree/build/release/stage1
bash "$pkg/build/prepare.sh" "$work/run" > prepare.log 2>&1
{ time bash "$pkg/build/stage1.sh" "$work/run" configure; } >base.log 2>&1
bash "$pkg/build/snapshot.sh" "$tree" "$work/base"

suite() {
  local name=$1 prefix=$2 status=0
  bash "$pkg/build/suite.sh" "$tree" "$work/ct$name"
  bash "$pkg/build/extra.sh" "$tree" "$work/x$name"
  bash "$pkg/upstream/run.sh" "$tree" "$work/r$name" >"r$name.log" 2>&1 || status=$?
  if [[ "$name" == base ]]; then
    [[ $status == 1 ]]
    grep -Fxq 'TEST FAILED: Unexpected option diagnostics' "r$name.log"
  else
    [[ $status == 0 ]]
  fi
  bash "$pkg/model/check.sh" "$prefix/bin" "$work/m$name" >"m$name.log" 2>&1
  python3 -B "$pkg/build/collect.py" "$work" "$name" "$work/report-$name"
}
suite base "$work/base"

apply_diff() {
  (cd "$tree"
   git apply --check --whitespace=error "$pkg/fix/$1"
   git apply --whitespace=error "$pkg/fix/$1")
}
if [[ ${WITH_TRIAL:-0} == 1 ]]; then
  apply_diff trial.patch
  { time bash "$pkg/build/stage1.sh" "$work/run" rebuild; } > trial.log 2>&1
  python3 -B "$pkg/fix/native_snapshots.py" trial-native.json --expect patched --lean "$stage/bin/lean"
  apply_diff native-snapshot.patch
else
  apply_diff lean-12732.patch
fi
{ time bash "$pkg/build/stage1.sh" "$work/run" rebuild; } >patched.log 2>&1
bash "$pkg/build/abi.sh" "$tree" "$work/abi" > "$work/abi.log"
suite patched "$stage"
python3 -B "$pkg/build/source_check.py" "$work/run/src.tar.gz"
python3 -B - "$work" "$pkg" <<'PY'
import json
from pathlib import Path
import sys
work,pkg = map(Path,sys.argv[1:])
for name in ("base","patched"):
    got = json.loads((work/("report-"+name)/"receipt.json").read_bytes())
    reference = json.loads((pkg/"evidence"/name/"receipt.json").read_bytes())
    if got["source"] != reference["source"]:
        raise ValueError(name)
PY
echo "Stock prefix $work/base"
echo "Candidate prefix $stage"

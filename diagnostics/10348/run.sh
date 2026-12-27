#!/usr/bin/env bash
# One direct Lean binary, one expected behavior, one fresh output directory.
set -euo pipefail
if [[ $# -ne 3 || ( $2 != affected && $2 != fixed ) ]]; then
  echo "Usage: bash run.sh /path/to/bin/lean affected|fixed NEW_OUTPUT_DIR" >&2
  exit 2
fi
lean=$(realpath "$1")
test -x "$lean"
out=$(realpath -m "$3")
mkdir "$out"
cd "$(dirname "$0")"
unset LEAN_PATH LEAN_SYSROOT LEAN_WORKER_PATH
export LEAN_NUM_THREADS=2
code=0
python3 -B replay/replay.py --lean "$lean" --out "$out/core" >"$out/versions.log" || code=$?
want=0
if [[ $2 == affected ]]; then want=1; fi
if [[ $code != "$want" || ! -s "$out/core/summary.json" ]]; then
  tail -10 "$out/versions.log" >&2
  echo "Unexpected exit $code or missing summary" >&2
  exit 1
fi
python3 -B replay/verify.py --expect "$2" "$out/core"
python3 -B boundaries/boundaries.py --lean "$lean" --tail --case clean --case valid --case invalid \
  --out "$out/tail.json" >"$out/tail.log"
python3 - "$out/tail.json" "$2" <<'PY'
import json, sys
with open(sys.argv[1]) as f:
    result = json.load(f)
bad = sys.argv[2] == "affected"
if result["planned"] != ["clean", "valid", "invalid"] or list(result["cases"]) != result["planned"]:
    raise SystemExit("incomplete tail check")
for label, case in result["cases"].items():
    fwd, rev = case["comparisons"]
    body, value, sentinel = fwd["incrementalInfo"]
    expect = [label == ("valid" if bad else "invalid"), label == "invalid"]
    if (fwd["match"] == bad or not rev["match"] or sentinel != "Nat : Type"
            or body != "def f : Nat :=\n" + ("h" if bad else "g") or value != ("2" if bad else "1")
            or [len(r["incrementalErrors"]) for r in (fwd, rev)] != expect
            or any("Type mismatch" not in e for r in (fwd, rev) for e in r["incrementalErrors"])):
        raise SystemExit("unexpected tail result for " + label)
    print(label, "after deletion", body.splitlines()[-1], value, "errors", len(fwd["incrementalErrors"]))
print("Tail checks matched", sys.argv[2])
PY

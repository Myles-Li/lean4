#!/usr/bin/env bash
# Usage: bash run.sh LEAN_ROOT MASTER_TAR_GZ [core|full]
# Work in an automatically cleaned, fresh directory. Linux x86-64.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd -P)
L=$(realpath "$1")
source_archive=$(realpath "$2")
suite=${3:-core}
[[ "$suite" = core || "$suite" = full ]] || { echo "Expected core or full"; exit 2; }
unset LEAN_PATH LEAN_SRC_PATH LEAN_SYSROOT LAKE_HOME LAKE LEAN LAKE_OVERRIDE_LEAN
export LEAN_NUM_THREADS=1 PATH="$L/bin:$PATH" NO_COLOR=1
export LAKE_ARTIFACT_CACHE=false LAKE_CACHE_DIR=""
# TemporaryDirectory unlinks symlinks rather than following them into Lean.
python3 -B - "$here" "$L" "$source_archive" "$suite" <<'PY'
from pathlib import Path
import os, shlex, subprocess, sys, tempfile

here, tool, archive = map(Path, sys.argv[1:4])
full = sys.argv[4] == "full"


def run(*command, cwd=None, lake=None, expect=0, required=()):
    args = [str(x) for x in command]
    env = os.environ.copy()
    if lake:
        env["LAKE"] = str(lake)
    print("$", shlex.join(args), flush=True)
    p = subprocess.run(args, cwd=cwd or tmp, env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, encoding="utf-8")
    print(p.stdout.replace(str(tmp), "<work>").replace(str(tool), "<lean>"), end="")
    print(f"[runner exit {p.returncode}]", flush=True)
    if p.returncode != expect or any(t not in p.stdout for t in required):
        raise SystemExit("FAIL " + shlex.join(args))


with tempfile.TemporaryDirectory(prefix="lake16777-") as directory:
    tmp = Path(directory).resolve()
    os.environ["TMPDIR"] = str(tmp)
    w = tmp / "build"
    run("bash", here / "build.sh", tool, archive, w, required=("PASS native build",))
    orig, fixed = (w / tree / "bin/lake" for tree in ("original", "patched"))
    tests = Path("tests/lake/tests")
    reg = w / "patched" / tests / "shake"
    # The same new test has to fail on stock at the expected sibling.
    run("bash", "test.sh", cwd=reg, lake=orig, expect=1,
        required=("Building DepMain", "out of date oleans", "No match found"))
    run("bash", "test.sh", cwd=reg, lake=fixed,
        required=("Building Lib.Probe", "cmp before Lib/Probe.lean", "Output matched expectations"))
    py = [sys.executable, "-B"]
    run(*py, here / "independent.py", orig, fixed, tmp, required=("PASS: second-root",))
    if full:
        run(*py, here / "stock.py", "--lake", tool / "bin/lake", required=("PASS: both",))
        run(*py, here / "bodyedit.py", "--lake", tool / "bin/lake", required=("PASS:",))
        run(*py, here / "empty.py", orig, fixed, required=("PASS empty",))
        for exe, mode in [(orig, []), (fixed, ["--candidate"])]:
            run(*py, here / "postpone.py", exe, *mode, required=("PASS:",))
            run("bash", "test.sh", cwd=w / "original" / tests / "shakeAddDownstream", lake=exe)
        run(*py, here / "scope.py", orig, fixed, tool, required=("PASS scope",))
if tmp.exists():
    raise SystemExit("Temporary directory still present")
print("PASS clean replay", sys.argv[4])
PY

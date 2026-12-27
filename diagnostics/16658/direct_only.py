#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay test for leanprover/lean4#16658. Requires stock Lake and Lean on PATH.

Related work: #9053 (pre-resolution), #16591 (leftover artifacts) and
#17250 (search order). blinkybool describes transitive search fallback in
https://github.com/timaeus-research/lean4/pull/3 . Here we test one omission
in the same setup, comparing a clean build and an ordinary source move.
"""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(root, *args, code=0):
    p = subprocess.run(args, cwd=root, text=True, capture_output=True)
    print("$", *args, "->", p.returncode)
    print(p.stdout, end="")
    print(p.stderr, end="")
    check(p.returncode == code, f"expected exit {code}")
    return p.stdout.strip()


def write(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8")


def probe(root, moved):
    print("\n==", "after a source move" if moved else "fresh", "==")
    write(root, "two/Joint/Bridge.lean", """module
public import Joint.Leaf
public def next : Nat := counter + 1""")
    leaf = "module\npublic abbrev counter : Nat := "
    if moved:
        write(root, "two/lakefile.toml", """name = "two"
[[lean_lib]]
name = "BridgeLib"
roots = ["Joint.Bridge", "Joint.Leaf"]""")
        write(root, "two/Joint/Leaf.lean", leaf + "9")
        run(root / "two", "lake", "build", "Joint.Bridge")
        (root / "one/Joint").mkdir(parents=True)
        (root / "two/Joint/Leaf.lean").rename(root / "one/Joint/Leaf.lean")

    # Both histories end with identical sources and identical package definitions.
    write(root, "one/Joint/Leaf.lean", leaf + "7")
    write(root, "one/lakefile.toml", """name = "one"
[[lean_lib]]
name = "LeafLib"
roots = ["Joint.Leaf"]""")
    write(root, "two/lakefile.toml", """name = "two"
[[require]]
name = "one"
path = "../one"
[[lean_lib]]
name = "BridgeLib"
roots = ["Joint.Bridge"]""")
    write(root, "lakefile.toml", '''name = "outer"
[[require]]
name = "two"
path = "two"
[[require]]
name = "one"
path = "one"
[[lean_lib]]
name = "Use"''')
    write(root, "Use.lean", """module
import Joint.Bridge
public def finalValue : Nat := next + counter
#reduce counter""")
    for dep in ["one", "two"]:
        run(root / dep, "lake", "update")
    run(root, "lake", "build", "Use")
    run(root, "lake", "env", "printenv", "LEAN_PATH")
    stale = root / "two/.lake/build/lib/lean/Joint/Leaf.olean"
    check(stale.is_file() == moved, "unexpected leftover artifact state")

    setup = ".lake/build/ir/Use.setup.json"
    obj = json.loads((root / setup).read_bytes())
    check(set(obj["importArts"]) == {"Joint.Bridge", "Joint.Leaf"}, "unexpected setup")
    print(json.dumps(obj))
    write(root, "compact.json", json.dumps(obj, separators=(",", ":")))
    del obj["importArts"]["Joint.Leaf"]
    write(root, "direct.json", json.dumps(obj, separators=(",", ":")))
    for name, expected in [(setup, "7"), ("compact.json", "7"),
                           ("direct.json", "9" if moved else None)]:
        output = run(root, "lake", "env", "lean", "--setup", name, "Use.lean",
                     code=0 if expected else 1)
        if expected:
            check(output == expected, f"expected {expected}")
        else:
            check("two/.lake/build/lib/lean/Joint/Leaf.olean" in output and
                  "does not exist" in output, "unexpected diagnostic")
    if moved:
        held = root / "held.olean"
        stale.rename(held)
        try:
            missing = run(root, "lake", "env", "lean", "--setup", "direct.json",
                          "Use.lean", code=1)
            check("Joint/Leaf.olean" in missing and "does not exist" in missing,
                  "hiding just the old .olean should cause a missing-file error")
            check(run(root, "lake", "env", "lean", "--setup", setup, "Use.lean") == "7",
                  "full map should still work")
        finally:
            held.rename(stale)
        check(run(root, "lake", "env", "lean", "--setup", "direct.json", "Use.lean") == "9",
              "restoring the old .olean should restore the stale value")
    run(root, "lake", "build", "Use", "--no-build")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="l16658-") as tmp:
        # Use the SDK binaries on PATH, with no ambient project search path or cache.
        for key in ("LEAN_SYSROOT", "LEAN", "LEAN_SRC_PATH", "LAKE_HOME"):
            os.environ.pop(key, None)
        os.environ.update(LEAN_PATH="", LEAN_NUM_THREADS="1", HOME=tmp,
                          LAKE_CACHE_DIR=str(Path(tmp) / "cache"))
        run(tmp, "lean", "--version")
        run(tmp, "lake", "--version")
        for moved in (False, True):
            probe(Path(tmp) / ("moved" if moved else "fresh"), moved)
    print("PASS: full and compact gave 7. Direct only failed fresh and gave 9 after the move.")

#!/usr/bin/env python3
"""Reproduce both directions on an unpatched Lean installation (Python 3.9+).

Usage: python3 stock.py --lake /path/to/lean/bin/lake
All project files, including the --fix target, live in a fresh temporary directory.
The first control reconstructs jsmorph's example from
https://github.com/leanprover/lean4/issues/16777 with renamed declarations.
"""
import argparse
import difflib
import os
from pathlib import Path
import platform
import re
import subprocess
import tempfile

STALE = "there are out of date oleans"
SUGGEST = re.compile(r"remove[^\n]*\bB\.Leaf\b")
UNUSED = "module\n\nimport B.Leaf\n\npublic def valB : Nat := 1\n"
NEEDED = UNUSED.replace(":= 1", ":= leaf")


def project(root, name, libraries, sources):
    directory = root / name
    directory.mkdir()
    config = f'name = "{name}"\ndefaultTargets = ["{libraries[0]}"]\n'
    for lib in libraries:
        config += f'\n[[lean_lib]]\nname = "{lib}"\n'
    for rel, contents in {"lakefile.toml": config, **sources}.items():
        path = directory / rel
        path.parent.mkdir(exist_ok=True)
        path.write_text(contents, encoding="utf-8")
        print(f"--- {name}/{rel}\n{contents}", end="")
    return directory


def verify(lake, root):
    env = os.environ.copy()
    env.update(PATH=str(lake.parent) + os.pathsep + env["PATH"],
               LEAN_NUM_THREADS="1", NO_COLOR="1", TMPDIR=str(root))
    for key in ("LEAN_PATH", "LEAN_SRC_PATH", "LEAN_SYSROOT", "LAKE_HOME", "LAKE"):
        env.pop(key, None)
    failures = []

    def check(ok, description):
        print(f"[{'ok' if ok else 'FAIL'}] {description}")
        if not ok:
            failures.append(description)

    def run(cwd, args):
        print(f"\n[{cwd.name if cwd != root else 'version'}] $ lake {args}")
        result = subprocess.run([lake, *args.split()], cwd=cwd, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                encoding="utf-8")
        output = result.stdout.replace(str(root), "<tmp>").replace(str(lake.parent.parent), "<toolchain>")
        print(output, end="" if output.endswith("\n") or not output else "\n")
        print(f"[exit {result.returncode}]")
        return result.returncode, output

    print(platform.system(), platform.machine())
    check(run(root, "--version")[0] == 0, "Lake starts")
    s = project(root, "siblings", ["S"], {
        "S.lean": "module\n\npublic import S.B\npublic import S.C\n",
        "S/A.lean": "module\n\npublic section\nnamespace X\ndef input : Nat := 10\nend X\n",
        "S/B.lean": "module\n\nimport S.A\n\nopen X\n\npublic def output : Nat := 20\n",
        "S/C.lean": "module\n\npublic def sibling : Nat := 30\n",
    })
    check(run(s, "build S.B")[0] == 0, "S.B builds")
    code, out = run(s, "shake S.B")
    check(code != 0 and STALE in out and "S.C" in out, "unbuilt sibling S.C blocks S.B")
    check(run(s, "build")[0] == 0, "default S builds")
    code, out = run(s, "shake S.B")
    check(code in (0, 1) and STALE not in out and "error:" not in out,
          "S.B reaches analysis after the default build")

    b = project(root, "slice", ["A", "B"], {
        "A.lean": "module\n\npublic def mainA : Nat := 2\n",
        "B/Leaf.lean": "module\n\npublic def leaf : Nat := 7\n",
        "B/Target.lean": UNUSED,
    })
    target = b / "B/Target.lean"
    check(run(b, "build B.Target")[0] == 0, "B.Target builds")
    code, out = run(b, "shake B.Target")
    check(code != 0 and STALE in out, "unbuilt default blocks B.Target")
    check(run(b, "build A")[0] == 0, "default A builds")
    code, out = run(b, "shake B.Target")
    check(code == 1 and SUGGEST.search(out), "unused import is correctly reported")
    print("--- replace source without rebuilding\n" + NEEDED, end="")
    target.write_text(NEEDED, encoding="utf-8")
    code, out = run(b, "build --no-build B.Target")
    check(code != 0 and "out-of-date" in out, "explicit build check detects the stale module")
    code, out = run(b, "shake B.Target")
    check(code == 1 and SUGGEST.search(out) and STALE not in out,
          "stale recommendation still removes the now-required import")
    check(target.read_text(encoding="utf-8") == NEEDED, "preview leaves the source intact")
    code, _ = run(b, "shake --fix B.Target")
    edited = target.read_text(encoding="utf-8")
    print("".join(difflib.unified_diff(NEEDED.splitlines(True), edited.splitlines(True),
                                       "before/B/Target.lean", "after/B/Target.lean")), end="")
    check(code == 0 and "import B.Leaf" not in edited and ":= leaf" in edited,
          "--fix removes the import while preserving its use")
    code, out = run(b, "build B.Target")
    check(code != 0 and "leaf" in out and "unknown identifier" in out.lower(),
          "rebuilding after --fix fails on leaf")
    print("--- restore needed import")
    target.write_text(NEEDED, encoding="utf-8")
    check(run(b, "build B.Target")[0] == 0, "restored source builds")
    code, out = run(b, "shake B.Target")
    check(code == 0 and not SUGGEST.search(out), "recommendation disappears after rebuilding")
    if failures:
        raise SystemExit(f"FAILED {len(failures)} checks")
    print("PASS: both stock behaviors reproduced")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lake", required=True, type=Path, help="path to the installed Lake binary")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="shake-stock-", dir=Path.cwd()) as tmp:
        verify(args.lake.resolve(strict=True), Path(tmp).resolve())

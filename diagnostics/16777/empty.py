#!/usr/bin/env python3
"""Two Lean files. There is no default target to get out of date."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

stock, candidate = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
env = dict(os.environ, LEAN_NUM_THREADS="1", PATH=str(stock.parent) + ":" + os.environ["PATH"])


def run(tool, args, status, *required):
    print("$", "stock" if tool == stock else "candidate", args, flush=True)
    result = subprocess.run([tool, *args.split()], cwd=project, env=env, timeout=120,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    text = result.stdout.replace(str(project), "<project>")
    for path in [stock.parent.parent, candidate.parent.parent]:
        text = text.replace(str(path), "<toolchain>")
    print(text, end="")
    print("[exit", str(result.returncode) + "]", flush=True)
    if result.returncode != status or any(s not in text for s in required):
        raise SystemExit("Unexpected result")
    return text


with tempfile.TemporaryDirectory(dir=Path.cwd(), prefix="no-default-") as tmp:
    project = Path(tmp)
    (project / "lakefile.toml").write_text(
        'name = "empty"\ndefaultTargets = []\n[[lean_lib]]\nname = "B"\n')
    (project / "B").mkdir()
    (project / "B/Leaf.lean").write_text("module\npublic def leaf := 7\n")
    source = project / "B.lean"
    initial = "module\nimport B.Leaf\npublic def b : Nat := 1\n"
    edited = initial.replace(":= 1", ":= leaf")
    source.write_text(initial)
    run(stock, "build +B", 0)
    for exe in stock, candidate:
        if "remove " in run(exe, "shake B", 0):
            raise SystemExit("Unexpected removal of a nested import")
    source.unlink()
    source = project / "B/Target.lean"
    source.write_text(initial)
    run(stock, "build +B.Target", 0)
    for exe in stock, candidate:
        run(exe, "shake", 1, "no modules specified")
        run(exe, "shake B.Target", 1, "remove #[import B.Leaf]")
    source.write_text(edited)
    run(stock, "env lean B/Target.lean", 0)
    run(stock, "build --no-build", 0)
    run(stock, "build --no-build +B.Target:olean", 3, "out-of-date")
    run(stock, "shake B.Target", 1, "remove #[import B.Leaf]")
    msg = run(candidate, "shake --fix B.Target", 1, "out of date oleans")
    if "remove " in msg or source.read_text() != edited:
        raise SystemExit("Stale candidate suggestion or write")
    run(stock, "shake --fix B.Target", 0, "remove #[import B.Leaf]")
    if source.read_text() != edited.replace("import B.Leaf\n", ""):
        raise SystemExit("Stock edit differs")
    run(stock, "env lean B/Target.lean", 1, "Unknown identifier", "leaf")
    source.write_text(edited)
    run(stock, "build +B.Target:olean", 0)
    for exe in stock, candidate:
        run(exe, "shake --explain B.Target", 0, "because `b` refers to `leaf`")
print("PASS empty default target list")

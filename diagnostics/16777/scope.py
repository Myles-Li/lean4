#!/usr/bin/env python3
"""Compare two Lake executables against the same disposable build state."""
from pathlib import Path
import hashlib
import os
import shlex
import statistics
import subprocess
import sys
import tempfile
import time

base, trial, install = (Path(x).resolve(strict=True) for x in sys.argv[1:])
env = dict(os.environ, LEAN_NUM_THREADS="1", NO_COLOR="1",
           PATH=str(install / "bin") + os.pathsep + os.environ["PATH"])
for k in ["LEAN_PATH", "LEAN_SRC_PATH", "LEAN_SYSROOT", "LAKE_HOME", "LAKE", "LEAN"]:
    env.pop(k, None)
stale = "there are out of date oleans"
remove = "remove #[import B.Leaf]"
n = 0


def check(ok, why):
    if not ok:
        raise RuntimeError(why)


def run(tool, args, rc=0, *required, avoid=(), extra=None, exact=None):
    global n
    n += 1
    label = "base" if tool == base else "trial"
    print(f"\n[{n}] $ {label} {args}", flush=True)
    start = time.monotonic()
    r = subprocess.run([tool, *shlex.split(args)], cwd=root, env=env | (extra or {}),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=150)
    elapsed = time.monotonic() - start
    output = r.stdout
    for path in (root, base.parent.parent, trial.parent.parent, install):
        output = output.replace(str(path), "<dir>")
    print(output, end="")
    print(f"[exit {r.returncode}, {elapsed:.4f} s]", flush=True)
    check(r.returncode == rc, f"{args}: expected exit {rc}")
    if rc == 0:
        check("error:" not in output and "parse errors in file" not in output, "Hidden error")
    if exact is not None:
        check(output.strip() == exact, f"{args}: expected only {exact}")
    for msg in required:
        check(msg in output, f"{args}: expected {msg}")
    for msg in avoid:
        check(msg not in output, f"{args}: unexpected {msg}")
    return elapsed


def both(args, rc=0, *msgs, **kw):
    for tool in (base, trial):
        run(tool, args, rc, *msgs, **kw)


def write(name, data):
    print(f"--- {name}\n{data}", end="")
    (root / name).write_text(data)


def saved():
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*.lean")}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def exercise():
    (root / "B").mkdir()
    toml = ('name = "edge"\ndefaultTargets = ["A"]\n'
            '[[lean_lib]]\nname = "A"\n[[lean_lib]]\nname = "B"\n'
            '[[lean_exe]]\nname = "runner"\nroot = "Runner"\n')
    write("lakefile.toml", toml)
    a = "module\npublic def mainA : Nat := 2\n"
    write("A.lean", a)
    write("B/Leaf.lean", "module\npublic def leaf : Nat := 7\n")
    unused = "module\nimport B.Leaf\npublic def valB : Nat := 1\n"
    needed = unused.replace(":= 1", ":= leaf")
    write("B/Target.lean", unused)
    lib = root / ".lake/build/lib/lean"
    def inventory():
        items = {suffix: digest(lib / ("B/Target." + suffix)) for suffix in
                 ("olean", "olean.private", "olean.server", "ir", "ir.sig", "ilean", "trace")}
        items["c"] = digest(root / ".lake/build/ir/B/Target.c")
        for ext, sha in items.items():
            print(f"{sha}  Target.{ext}")
        return items

    write("Read.lean", "import B.Target\n#eval valB\n")
    target = root / "B/Target.lean"
    both("--version")
    run(base, "build B.Target")
    run(base, "build --no-build", 3, "Building A")
    run(base, "build --no-build +B.Target:olean")
    run(base, "shake B.Target", 1, stale, "Building A")
    run(trial, "shake B.Target", 1, remove, avoid=(stale,))
    both("shake", 1, stale)
    both("shake --only B.Target", 1, stale)
    both("shake --force B.Target", 1, remove)
    run(trial, "shake --only B.Target B.Target", 1, remove)
    check(not (lib / "A.olean").exists(), "unrelated default built")
    run(base, "build A")
    both("shake B.Target", 1, remove)
    both("shake --only B.Leaf B.Target", avoid=(remove,))
    both("shake --only B.Target", avoid=(remove,))
    both("shake", avoid=(remove,))
    run(base, "env lean Read.lean", exact="1")
    old = inventory()
    write("B/Target.lean", needed)
    # Use an ordinary importer for both evaluations. A #eval appended inside
    # a module would need a meta import, changing the fixture's imports.
    write("Fresh.lean", needed)
    check((root / "Fresh.lean").read_bytes() == target.read_bytes(), "different source")
    write("Probe.lean", "import Fresh\n#eval valB\n")
    before = saved()
    run(base, "env lean B/Target.lean")
    run(base, "env lean -o .lake/build/lib/lean/Fresh.olean Fresh.lean")
    run(base, "env lean Probe.lean", exact="7")
    run(base, "env lean Read.lean", exact="1")
    run(base, "build --no-build")
    run(base, "build --no-build +B.Target:olean", 3, "Building B.Target")
    for flags in ["", "--explain ", "--only B.Target "]:
        run(base, "shake " + flags + "B.Target", 1, remove)
        run(trial, "shake " + flags + "B.Target", 1, stale, "Building B.Target",
            avoid=("remove ", "applied"))
    both("shake --force B.Target", 1, remove)
    run(trial, "shake --only B.Leaf B.Target", 1, stale)
    run(trial, "shake --fix B.Target", 1, stale, avoid=("remove ", "applied"))
    check(saved() == before and inventory() == old, "trial changed stale input")
    print("PASS all sources and eight selected outputs unchanged")
    run(base, "shake --fix B.Target", 0, remove, "Successfully applied 1")
    check(target.read_text() == needed.replace("import B.Leaf\n", ""), "unexpected edit")
    run(base, "env lean B/Target.lean", 1, "Unknown identifier", "leaf")
    write("B/Target.lean", needed)
    run(base, "build +B.Target", 0, "Built B.Target")
    new = inventory()
    print("Changed outputs:", [k for k in old if old[k] != new[k]])
    # In module mode a public declaration need not expose its body.
    check(old["olean.private"] != new["olean.private"], "private data did not change")
    run(base, "build --no-build +B.Target:olean")
    run(base, "env lean Read.lean", exact="7")
    both("shake --explain B.Target", 0, "import B.Leaf", "because `valB` refers to `leaf`",
         avoid=("remove ",))
    both("shake B.Target B.Target")
    both("shake --fix B.Target", avoid=("remove ",))
    check(saved() == before, "changed a required import")
    # Timing is descriptive. Both executables see the same files and warm-up.
    times = {base: [], trial: []}
    for order in [(base, trial), (trial, base)] * 2:
        for tool in order:
            times[tool].append(run(tool, "shake B.Target", avoid=("error:", "remove ")))
    for key, tool in [("base", base), ("trial", trial)]:
        v = times[tool]
        print(f"{key} warm preview n=4 median {statistics.median(v):.4f} s "
              f"range [{min(v):.4f}, {max(v):.4f}]")
    # Invalid roots and missing sources must still fail.
    for mod in ["B", "B.Missing"]:
        run(base, "shake " + mod, 1, "does not exist")
        run(trial, "shake " + mod, 1, "no such file", mod.replace(".", "/") + ".lean")
        both("shake --force " + mod, 1, "does not exist")
    run(base, "shake Unknown.Nope", 1, "unknown module prefix")
    run(trial, "shake Unknown.Nope", 1, "unknown module", "Unknown.Nope")
    run(trial, "shake --fix B.Target Unknown.Nope", 1, "unknown module", avoid=("applied",))
    check(saved() == before, "unknown root changed source")
    # A real distribution module can be importable without a Lake build target.
    extra = {"LEAN_SRC_PATH": str(install / "src/lean")}
    check((install / "src/lean/Init/Prelude.lean").is_file(), "need Init source")
    run(base, "shake Init.Prelude", extra=extra, avoid=("error:",))
    run(trial, "shake Init.Prelude", 1, "unknown module", extra=extra)
    both("shake --force Init.Prelude", extra=extra, avoid=("error:",))
    # A genuine parent module is distinct from a child even in the same library.
    write("B.lean", "module\npublic def parent : Nat := 9\n")
    run(base, "build +B")
    write("B/Target.lean", needed.replace(":= leaf", ":= missingValue"))
    bad = saved()
    both("shake B", avoid=("error:",))
    run(trial, "shake B.Target", 1, stale, "B.Target")
    run(base, "build +B.Target", 1, "Unknown identifier", "missingValue")
    run(trial, "shake --fix B.Target", 1, stale, avoid=("applied",))
    check(saved() == bad, "invalid source edited")
    write("B/Target.lean", needed)
    run(base, "build +B.Target")
    write("B.lean", "module\npublic def parent : Nat := 10\n")
    run(trial, "shake B", 1, stale)
    both("shake B.Target", avoid=("error:",))
    # Executable-only root, a stale unrelated default and a valid automatic fix.
    write("Runner.lean", "module\npublic def main : IO Unit := pure ()\n")
    run(base, "build +Runner")
    write("A.lean", a.replace("2", "3"))
    run(base, "shake Runner", 1, stale)
    run(trial, "shake Runner", avoid=("error:",))
    check(not (root / ".lake/build/bin/runner").exists(), "executable linked")
    run(base, "shake B.Target", 1, stale)
    run(trial, "shake B.Target", avoid=("error:",))
    both("shake", 1, stale)
    write("B/Target.lean", unused)
    run(base, "build +B.Target")
    editable = saved()
    run(trial, "shake --fix B.Target Unknown.Nope", 1, "unknown module", avoid=("applied",))
    check(saved() == editable, "partial edit on bad second root")
    run(trial, "shake --fix B.Target", 0, remove, "Successfully applied 1")
    check(target.read_text() == unused.replace("import B.Leaf\n", ""), "valid fix failed")
    run(base, "build +B.Target")
    run(trial, "shake B.Target")
    write("lakefile.toml", toml.replace('["A"]', '[]'))
    both("shake", 1, "no modules specified")
    run(base, "build +B.Target")
    both("shake B.Target", avoid=("error:",))


with tempfile.TemporaryDirectory(prefix="scope-", dir=Path.cwd()) as tmp:
    root = Path(tmp)
    exercise()
print(f"PASS scope, {n} invocations")

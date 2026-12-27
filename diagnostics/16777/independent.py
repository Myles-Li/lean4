#!/usr/bin/env python3
"""Usage: python3 independent.py /absolute/stock-lake /absolute/candidate-lake /scratch"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

stock, candidate, scratch = map(Path, sys.argv[1:])
if not all(p.is_absolute() for p in (stock, candidate, scratch)):
    raise SystemExit("Please pass absolute paths.")
scratch.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, PATH=f"{stock.parent}{os.pathsep}{os.environ['PATH']}")
roots = ["Check.First", "Check.Last"]
stale = "out of date oleans"
remove = "remove #[import Check.Seed]"


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def exercise(lake, patched, work):
    def run(exe, args, success, *expected):
        role = "candidate" if patched and args[0] == "shake" else "stock"
        print("$", role, *args, flush=True)
        p = subprocess.run([exe, *args], env=env, cwd=work, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, encoding="utf-8", timeout=120)
        out = p.stdout
        for path in (work, scratch, stock.parent, candidate.parent, Path.home()):
            out = out.replace(str(path), "<dir>")
        print(out, end="")
        print(f"[exit {p.returncode}]", flush=True)
        check((p.returncode == 0) == success, "Unexpected exit status")
        for part in expected:
            check(part in out, f"Missing diagnostic: {part}")
        return out

    (work / "lakefile.toml").write_text(
        'name = "probe"\ndefaultTargets = ["Idle"]\n'
        '[[lean_lib]]\nname = "Idle"\n[[lean_lib]]\nname = "Check"\n')
    (work / "Check").mkdir()
    for mod, body in {
        "Idle": "public def idle : Nat := 40",
        "Check/First": "public def firstProbe : Nat := 20",
        "Check/Last": "import Check.Bridge\npublic def lastProbe : Nat := bridgeValue",
        "Check/Seed": "public def seedNeeded : Nat := 22",
        "Check/Bridge": "import Check.Seed\npublic def bridgeValue : Nat := 0",
    }.items():
        (work / f"{mod}.lean").write_text(f"module\n{body}\n")
    bridge = work / "Check/Bridge.lean"
    lean = ["env", "lean", "Check/Bridge.lean"]
    build = ["build", *("+" + root for root in roots)]
    run(stock, build, True)
    run(lake, ["shake", *roots], False, remove if patched else stale)
    check(not (work / ".lake/build/lib/lean/Idle.olean").exists(), "Idle was built")
    run(stock, ["build"], True)
    run(lake, ["shake", *roots], False, remove)

    # Only an imported module of the second root changes. Its header stays identical.
    edited = bridge.read_text().replace(":= 0", ":= seedNeeded")
    broken = edited.replace("import Check.Seed\n", "")
    bridge.write_text(edited)
    run(stock, lean, True)
    before = {p: p.read_bytes() for p in work.glob("**/*.lean")}
    report = run(lake, ["shake", *roots], False, stale if patched else remove)
    check(all(p.read_bytes() == old for p, old in before.items()), "Report modified a file")
    fixed = run(lake, ["shake", "--fix", *roots], not patched, stale if patched else remove)
    if not patched:
        before[bridge] = broken.encode()
    check(all(p.read_bytes() == old for p, old in before.items()), "Unexpected --fix result")
    if patched:
        check("remove " not in report + fixed, "Suggestion leaked past the stale check")
        run(stock, lean, True)
        bridge.write_text(broken)  # Deliberately apply the stock edit as a negative control.
    failure = run(stock, lean, False, "seedNeeded")
    check("unknown identifier" in failure.lower(), "Unrelated compiler failure")
    bridge.write_text(edited)
    run(stock, build, True)
    run(lake, ["shake", "--explain", *roots], True, "Check.Seed", "seedNeeded")


for exe, patched in [(stock, False), (candidate, True)]:
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        exercise(exe, patched, Path(directory))
print("PASS: second-root dependency, stale edit, compiler controls and rebuild")

#!/usr/bin/env python3
"""Probe stock or candidate Lake with compiler.postponeCompile."""
from pathlib import Path
import argparse
import json
import os
import shlex
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("lake", type=Path, help="Path to Lake, next to a matching lean binary")
parser.add_argument("--candidate", action="store_true", help="Expect the explicit module fix")
args = parser.parse_args()
LAKE = args.lake.resolve(strict=True)
MODE = "candidate" if args.candidate else "stock"
FILES = {
    "lakefile.toml": """name = "deferred"
defaultTargets = ["A"]
leanOptions.compiler.postponeCompile = true

[[lean_lib]]
name = "A"

[[lean_lib]]
name = "B"
""",
    "A.lean": "module\npublic def a : Nat := 0\n",
    "B/Base.lean": "module\npublic def base : Nat := 7\n",
    "B/Leaf.lean": "module\nimport B.Base\npublic def leaf : Nat := 1\n",
    "B/Middle.lean": "module\nimport B.Leaf\npublic def middle : Nat := leaf\n",
    "B/Target.lean": "module\nimport B.Middle\npublic def target : Nat := middle\n",
}


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def probe(root):
    (root / "B").mkdir()
    for path, src in FILES.items():
        (root / path).write_text(src, encoding="utf-8")
    env = dict(os.environ, LAKE_CACHE_DIR="", LAKE_ARTIFACT_CACHE="false")
    print("Expected behavior:", MODE)
    for name in ("LEAN_NUM_THREADS", "LAKE_CACHE_DIR", "LAKE_ARTIFACT_CACHE"):
        print(f"{name}={env.get(name)!r}")

    def run(*args, tool=LAKE, status=0, contains=()):
        command = shlex.join([tool.name, *args])
        print("$", command, flush=True)
        res = subprocess.run([tool, *args], cwd=root, env=env, text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
        out = res.stdout.replace(str(root), "<project>").replace(str(LAKE.parent.parent), "<toolchain>")
        print(out, end="")
        print(f"[exit {res.returncode}]", flush=True)
        check(res.returncode == status, f"{command} expected status {status}")
        for fragment in contains:
            check(fragment in out, f"{command} missing {fragment!r}")
        return out

    def inventory(ir):
        files = list((root / ".lake/build/lib/lean/B").glob("*"))
        outs = sorted(p.name for p in files if p.suffix in (".ir", ".olean", ".sig"))
        print("[B .olean/.ir/.sig files]", " ".join(outs))
        check(sum(p.suffix == ".olean" for p in files) == 4, "Missing .olean")
        check(sum(p.suffix == ".ir" for p in files) == (4 if ir else 0), "Unexpected .ir count")
        options = json.loads((root / ".lake/build/ir/B/Target.setup.json").read_text())["options"]
        check(options.get("compiler.postponeCompile") is True, "Code generation was not postponed")

    def checks(label, *, ir=False, stale=False, needs_base=False, default_built=True):
        print(f"\n=== {label} ===")
        inventory(ir)
        for facet in ("olean", "elabArts"):
            run("build", "--no-build", "+B.Target:" + facet, status=3 if stale else 0,
                contains=("B.Leaf",) if stale else ())
        # With two failures, either the stale source or missing IR may be reported first.
        run("build", "--no-build", "+B.Target", status=3 if stale or not ir else 0,
            contains=("B.Leaf",) if stale and ir else ("irArts",) if not ir and not stale else ())
        suggestion = "remove #[import B.Base]"
        notes = ("B/Leaf.lean:", suggestion) if not needs_base else ()
        result = 0 if needs_base else 1
        run("shake", "--force", "B.Target", status=result, contains=notes)
        if not ir:
            run("shake", "--force", "--explain", "B.Target", status=result,
                contains=("because `leaf` refers to `base`",) if needs_base else notes)
        if args.candidate and stale:
            out = run("shake", "B.Target", status=1, contains=("B.Leaf", "out of date oleans"))
            check(suggestion not in out, "Stale import advice escaped the check")
        elif not args.candidate and not default_built:
            run("shake", "B.Target", status=1, contains=("Building A", "out of date oleans"))
        else:
            out = run("shake", "B.Target", status=result, contains=notes)
            check("out of date oleans" not in out, "Unexpected stale-olean error")
        if not default_built:
            check(not (root / ".lake/build/lib/lean/A.olean").exists(), "Unexpected A.olean")
        inventory(ir)

    run("--version", tool=LAKE.with_name("lean"))
    run("--version")
    leaf = root / "B/Leaf.lean"
    original = FILES["B/Leaf.lean"]
    changed = original.replace(":= 1", ":= base")
    run("build", "+B.Target:olean")
    checks("Only +B.Target:olean built", default_built=False)
    run("build", "A")
    run("shake", "B.Target", status=1, contains=("B/Leaf.lean:", "remove #[import B.Base]"))
    leaf.write_text(changed, encoding="utf-8")
    checks("A current, only B.Leaf changed from 1 to base", stale=True)
    run("build", "+B.Target:olean")
    checks("Rebuilt +B.Target:olean, leaf now uses base", needs_base=True)
    leaf.write_text(original, encoding="utf-8")
    run("build", "+B.Target")
    checks("Original leaf, built +B.Target with IR", ir=True)
    leaf.write_text(changed, encoding="utf-8")
    checks("Only B.Leaf changed after full build", ir=True, stale=True)
    run("build", "+B.Target")
    checks("Rebuilt +B.Target with IR", ir=True, needs_base=True)


with tempfile.TemporaryDirectory(prefix="deferred-", dir=Path.cwd()) as tmp:
    probe(Path(tmp))
print(f"PASS: {MODE} Lake matched the expected diagnostics and facet checks.")

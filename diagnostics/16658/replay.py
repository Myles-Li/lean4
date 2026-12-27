#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Stock Lake setup lifetime probes for leanprover/lean4#16658.

Use a nightly toolchain on PATH, Python 3.10+, and a POSIX local filesystem.
Only a new temporary workspace is changed. JSON Lines include full diagnostics.
"""
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile


def check(ok, explanation):
    if not ok:
        raise RuntimeError(explanation)


def show(**data):
    print(json.dumps(data, ensure_ascii=False), flush=True)


def run(root, label, args, status=0, contains=()):
    home = root.parent / "home"
    home.mkdir(exist_ok=True)
    env = dict(PATH=os.environ["PATH"], LEAN_NUM_THREADS="1", LANG="C.UTF-8",
               LAKE_CACHE_DIR=str(home / "cache"), HOME=str(home), TMPDIR=str(home))
    env["LEAN_PATH"] = str(root / ".lake/build/lib/lean") if args[0] == "lean" else ""
    p = subprocess.run(args, env=env, cwd=root, text=True, capture_output=True)
    files = {}
    for f in sorted((root / ".lake/build").rglob("*")):
        if f.is_file() and f.suffix in (".json", ".olean", ".ltar", ".trace"):
            files[str(f.relative_to(root))] = hashlib.sha256(f.read_bytes()).hexdigest()
    show(label=label, cmd=shlex.join(args), code=p.returncode,
         stdout=p.stdout, stderr=p.stderr, files=files)
    check(p.returncode == status, f"{label} returned {p.returncode}, expected {status}")
    for token in contains:
        check(token in p.stdout + p.stderr, f"{label} expected {token!r}")
    return p.stdout + p.stderr if status else p.stdout


def warning(root):
    """Change the failure threshold on a warm build, with and without the setup file."""
    (root / "Probe").mkdir(parents=True)
    (root / "lakefile.toml").write_text('name = "probe"\n[[lean_lib]]\nname = "Probe"\n')
    src = root / "Probe/Warn.lean"
    src.write_text("def warn (unused : Nat) : Nat := 42\n")
    setup = root / ".lake/build/ir/Probe/Warn.setup.json"
    obj = root / ".lake/build/lib/lean/Probe/Warn.olean"
    target = "+Probe.Warn"
    normal = ["lake", "build", target]
    strict = normal + ["--wfail", "--no-build", "-v"]
    verify = ["lean", str(src), "--setup", str(setup), "--json"]
    run(root, "build", normal, contains=["unused"])
    original = json.loads(setup.read_text())
    expected = run(root, "warning-replay", strict, 1, ["unused", "--setup " + str(setup)])
    warning_text = run(root, "verify-present", verify, contains=["unused"])
    run(root, "pack-with-setup", ["lake", "build", target + ":ltar", "-v"],
        contains=["Warn.ltar"])
    old_obj = obj.read_bytes()
    setup.unlink()
    actual = run(root, "missing-replay", strict, 1, ["unused", "--setup " + str(setup)])
    check(expected == actual, "replayed diagnostics unexpectedly changed")
    run(root, "verify-missing", verify, 1, [str(setup)])
    run(root, "warm-build", normal, contains=["unused"])
    check(not setup.exists(), "warm build regenerated setup")
    obj.unlink()
    run(root, "restore-from-ltar", normal + ["-v"], contains=["leantar", "-x"])
    check(obj.read_bytes() == old_obj and not setup.exists(), "unexpected archive restoration")
    run(root, "after-restore", strict, 1, ["unused", "--setup " + str(setup)])
    query = run(root, "query-after-restore",
                ["lake", "query", target + ":setup", "--json", "--no-build"])
    check(json.loads(query) == original and not setup.exists(), "unexpected query behavior")
    setup.write_text(query)
    check(run(root, "verify-query", verify) == warning_text, "warning JSON changed after query")


def views(root):
    """Distinguish CLI elaboration, postponed leanir, and the language server."""
    (root / "Probe").mkdir(parents=True)
    (root / "lakefile.toml").write_text(
        'name = "probe"\n[leanOptions]\nexperimental.module = true\n'
        'compiler.postponeCompile = true\n[[lean_lib]]\nname = "Probe"\n')
    for name, body in {
        "Leaf": "public def leaf : Nat := 41",
        "Mid": "import Probe.Leaf\npublic def mid : Nat := leaf + 1",
        "Top": "import Probe.Mid\npublic def top : Nat := mid",
    }.items():
        (root / f"Probe/{name}.lean").write_text("module\n" + body + "\n")
    build = ["lake", "build", "+Probe.Top:c"]
    query = ["lake", "query", "+Probe.Top:setup", "--json", "--no-build"]
    lean = ["lean", "Probe/Top.lean", "--setup", "regen.json"]
    run(root, "postponed", build)
    setup = root / ".lake/build/ir/Probe/Top.setup.json"
    irsetup = setup.with_name("Top.irsetup.json")
    elab = json.loads(setup.read_text())
    codegen = json.loads(irsetup.read_text())
    server = json.loads(run(root, "server", ["lake", "setup-file", "Probe/Top.lean"]))
    show(label="views", elab=elab, codegen=codegen, server=server)
    check(set(elab["importArts"]) == set(codegen["importArts"]) == {"Probe.Mid"},
          "unexpected elaboration or codegen imports")
    check(set(server["importArts"]) == {"Probe.Mid", "Probe.Leaf"}, "unexpected server imports")
    check(elab["importArts"]["Probe.Mid"] != codegen["importArts"]["Probe.Mid"],
          "expected distinct elaboration and codegen artifacts")
    setup.unlink()
    irsetup.unlink()
    run(root, "postponed-warm", build + ["--no-build"])
    run(root, "strictly-trace", build + ["--no-build", "--fail-level=trace"], 1,
        ["Top.setup.json", "Top.irsetup.json"])
    check(not setup.exists() and not irsetup.exists(), "no-build recreated setup files")
    q = run(root, "query-elab", query)
    check(json.loads(q) == elab, "setup query differs from elaboration")
    run(root, "query-codegen", ["lake", "query", "+Probe.Top:irsetup", "--json"],
        1, ["unknown module facet"])
    (root / "regen.json").write_text(q)
    run(root, "verify-elab", lean)
    moved = root.with_name("relocated")
    root.rename(moved)
    run(moved, "relocated-warm", build + ["--no-build"])
    run(moved, "verify-stale", lean, 1, [str(root)])
    q2 = run(moved, "relocated-query", query)
    relocated = json.loads(q)
    for groups in relocated["importArts"].values():
        for paths in groups:
            for i, path in enumerate(paths):
                paths[i] = str(moved / Path(path).relative_to(root))
    check(json.loads(q2) == relocated, "expected only artifact paths to change")
    (moved / "regen.json").write_text(q2)
    run(moved, "verify-relocated", lean)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="lake-replay-") as tmp:
        base = Path(tmp).resolve()
        (base / "tools").mkdir()
        run(base / "tools", "lean-version", ["lean", "--version"])
        run(base / "tools", "lake-version", ["lake", "--version"])
        warning(base / "warnings")
        views(base / "modules")
        total = sum(p.stat().st_size for p in base.rglob("*") if p.is_file())
    check(not base.exists(), "temporary workspace was retained")
    show(result="PASS", cleaned_logical_bytes=total)

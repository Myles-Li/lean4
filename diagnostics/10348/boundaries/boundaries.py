#!/usr/bin/env python3
"""Compare each directed incremental edit with fresh LSP and batch checks.

Run with Python 3.10+ and ../replay/replay.py. No network access required.
"""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "replay"))
from replay import digest, env, session


def tail_inputs():
    source = """mutual
  def f : Nat := g
  def g : Nat := 1
  def h : Nat := 2
  def k : Nat := 3
end
#print f
#reduce f
#check Nat
"""
    shorter = source.replace("  def k : Nat := 3\n", "")

    def with_example(n):
        return tuple(s.replace("#check Nat", f"example : f = {n} := rfl\n#check Nat")
                     for s in (source, shorter))

    return {
        "clean": (source, shorter),
        "invalid": with_example(2),
        "valid": with_example(1),
        "module": ("module\n" + source, "module\n" + shorter),
        "without-reference": (source.replace(":= g", ":= 1"), shorter.replace(":= g", ":= 1")),
        "replace-body": (source, shorter.replace(":= g", ":= 1")),
        "edit-later-body": (source, shorter.replace(":= 2", ":= 8")),
        "space-control": (source.replace(":= g", ":= (g)"), shorter.replace(":= g", ":=  g ")),
    }


def inputs() -> dict[str, tuple[str, str]]:
    def block(*decls, pre="module\n"):
        return pre + "mutual\n" + "".join(f"  {d}\n" for d in decls) + "end\n#check Nat\n"

    alias = "module\nabbrev LocalT := Nat\n"
    f = "def f : LocalT := 0"
    g = "def g : Nat := 1"
    h = "def h : Nat := 2"
    bare = block(f, g, pre=alias)
    longer = block(f, g, h, pre=alias)
    exported = block(f, g, "public " + h, pre=alias)
    implicit = block("def f (x : α) : α := x", "def β : Nat := 1")
    dependent = block("def f : Nat := g", g)
    deletion = block("def f : Nat := h", g, h)
    # Move between explicit private and inferred public in a public section.
    inferred = block("private " + f, "private " + g, pre=alias + "public section\n")
    # Exposure of *values* is computed separately from header visibility.
    exposure = block("def f : Nat := hiddenValue", "public " + g,
                     pre="module\ndef hiddenValue : Nat := 0\n")
    # The first header is independent, only the changed header uses LocalT.
    suffix = block("def f : Nat := 0", "def g : LocalT := 1", pre=alias)
    suffix = suffix.replace("#check Nat", "#check LocalT\n#check Nat")
    protected = block("def f : Nat := 0", g, pre="namespace Demo\n")
    protected = protected.replace("#check Nat", "end Demo\nopen Demo\n#check g\n#check Nat")
    complete = block(f, "public " + g, pre=alias)
    return {
        "body": (longer, longer.replace(":= 2", ":= 3")),
        "length": (bare, longer),
        "visibility": (longer, exported),
        "both": (bare, exported),
        "implicit-name": (implicit, implicit.replace("def β", "def α")),
        "changed-header": (suffix, suffix.replace("def g", "public def g")),
        "protected": (protected, protected.replace("def g", "protected def g")),
        "missing": (complete, complete.replace(":= 1", ":=")),
        "inferred-public": (inferred, inferred.replace("private def g", "def g")),
        "value-exposure": (exposure, exposure.replace("public def", "@[expose] public def")),
        "same-group-public": (exported, exported.replace("def g", "public def g")),
        "tail-dependency": (dependent.replace("end\n", "  " + h + "\nend\n"), dependent),
        "tail-reference": (deletion, deletion.replace("  " + h + "\n", "")),
    }


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def cold(lean, path, src):
    path.write_text(src, encoding="utf-8")
    cmd = [lean, "-j1", "--json", path.name]
    p = subprocess.run(cmd, cwd=path.parent, env=env(lean), capture_output=True, text=True, timeout=90)
    check(p.returncode in (0, 1), f"batch Lean failed: {p.stderr} {p.stdout}")
    messages = [json.loads(line) for line in p.stdout.splitlines() if line]
    errors = [m for m in messages if m["severity"] == "error"]
    check(bool(errors) == bool(p.returncode), f"batch status disagrees with errors: {p.stdout}")
    return dict(exit=p.returncode, stdout=p.stdout, stderr=p.stderr), errors


def canonical(ds):
    return sorted(json.dumps(d, sort_keys=True, ensure_ascii=False) for d in ds)


def errors(ds):
    return [d for d in ds if d["severity"] == 1]


def pair(lean, path, a, b, tail=False):
    logs = []
    snapshots = []
    for start, end in [(a, b), (b, a)]:
        batch, expected = cold(lean, path, start)
        log = {}
        with session(lean, path, log, check_worker=True) as update:
            fresh = update(start)
            changed = update(end)
        if platform.system() == "Linux":
            check(digest(lean) in log["worker_sha256"].values(),
                  "worker differs from launcher, use the direct Lean binary")
        # All the test sources use BMP characters. Convert Lean's one-based line.
        def cli_error(m):
            return m["pos"]["line"] - 1, m["pos"]["column"], m["data"].strip()

        def lsp_error(d):
            pos = d["range"]["start"]
            # The standalone LSP gives the file an external module name.
            # Align only that precise private-name prefix in the CLI cross-check.
            message = d["message"].replace(f"_private.«external:{path.as_uri()}».", "_private.Probe.")
            return pos["line"], pos["character"], message.strip()

        check(sorted(map(cli_error, expected)) == sorted(map(lsp_error, errors(fresh))),
              f"batch/fresh error disagreement: {expected} vs {fresh}")
        if tail:
            msgs = [json.loads(line) for line in batch["stdout"].splitlines()]
            cli_info = [m["data"] for m in msgs if m["severity"] == "information"]
            fresh_info = [d["message"] for d in fresh if d["severity"] == 3]
            rhs = "1" if "def f : Nat := 1" in start else "g"
            prefix = "private " if start.startswith("module") else ""
            expected_info = [f"{prefix}def f : Nat :=\n{rhs}", "1", "Nat : Type"]
            check(cli_info == fresh_info == expected_info, f"unexpected f: {cli_info} {fresh_info}")
            invalid = "example : f = 2" in start
            check(len(expected) == int(invalid) and
                  (not invalid or "Type mismatch" in expected[0]["data"]),
                  f"unexpected batch result: {expected}")
        for src, ds in [(start, fresh), (end, changed)]:
            if src.endswith("#check Nat\n"):
                check(any(d["severity"] == 3 and d["message"].strip() == "Nat : Type"
                          and d["range"]["start"]["line"] == len(src.splitlines()) - 1 for d in ds),
                      f"missing sentinel: {ds}")
        snapshots.append((fresh, changed))
        logs.append(dict(batch=batch, lsp=log))
    reports = []
    for i, direction in enumerate(("forward", "reverse")):
        target = snapshots[1 - i][0]
        observed = snapshots[i][1]
        reports.append(dict(direction=direction,
                            match=canonical(observed) == canonical(target),
                            freshErrors=[d["message"] for d in errors(target)],
                            incrementalErrors=[d["message"] for d in errors(observed)]))
        if tail:
            reports[-1].update(freshInfo=[d["message"] for d in target if d["severity"] == 3],
                               incrementalInfo=[d["message"] for d in observed if d["severity"] == 3])
    return dict(comparisons=reports, runs=logs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", required=True, help="Lean executable")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--case", action="append", help="select a named pair (repeatable)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--neighbors", type=Path, help="use separate issue fixtures only")
    group.add_argument("--tail", action="store_true", help="test deleting an unrelated definition")
    parser.add_argument("--check", action="store_true", help="fail if any comparison differs")
    args = parser.parse_args()
    lean = Path(shutil.which(args.lean) or args.lean).absolute()
    cases = tail_inputs() if args.tail else inputs()
    if args.neighbors:
        fixtures = json.loads(args.neighbors.read_text(encoding="utf-8"))
        cases = {k: (v["initial"], v["edited"]) for k, v in fixtures.items()}
    if args.case:
        cases = {k: cases[k] for k in args.case}
    check(not args.out.exists(), "choose a new evidence file")
    report = dict(lean=subprocess.check_output([lean, "--version"], text=True).strip(),
                  launcher_sha256=digest(lean), script_sha256=digest(Path(__file__)),
                  replay_sha256=digest(HERE.parent / "replay" / "replay.py"),
                  python=platform.python_version(), system=platform.system(), machine=platform.machine(),
                  planned=list(cases), cases={})
    mismatches = 0
    with tempfile.TemporaryDirectory(prefix="mutual-boundary-") as work:
        path = Path(work) / "Probe.lean"
        for name, (a, b) in cases.items():
            print(name, flush=True)
            result = pair(lean, path, a, b, args.tail)
            report["cases"][name] = dict(initial=a, edited=b, **result)
            if platform.system() == "Linux":
                for run in result["runs"]:
                    worker = run["lsp"]["worker_sha256"]
                    check(worker == report.setdefault("worker_sha256", worker),
                          "worker or Lean libraries changed between sessions")
            for r in result["comparisons"]:
                if not r["match"]:
                    mismatches += 1
                print("  ", r, flush=True)
            report["mismatches"] = mismatches
            args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                encoding="utf-8")
    print(f"{mismatches}/{2 * len(cases)} incremental diagnostic lists differ from fresh")
    return int(args.check and mismatches > 0)


if __name__ == "__main__":
    sys.exit(main())

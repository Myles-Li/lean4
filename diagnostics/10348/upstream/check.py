"""Run Lean's server_interactive tests without writing in the source tree."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
MAIN = "issue10348"

# Each pair describes a complete line before and after the edit in one RESET section.
# These are independent of the runner's interpretation of the cursor directives.
G = "  def g : Nat := 1"
P = "  public def g : Nat := 1"
H = "  def h : Nat := 2"
B = "  def β : Nat := 1"
A = "  def α : Nat := 1"
EDITS = {
    MAIN: [(G, P), (P, G)],
    "issue10348Suffix": [(g.replace("Nat", "LocalT"), p.replace("Nat", "LocalT"))
                         for g, p in [(G, P), (P, G)]],
    "incrementalMutualNames": [(B, A), (A, B)],
    "incrementalMutualTail": [(H, "  "), (H, "  ")],
    "incrementalMutualValue": [("  def k : Nat := 3", "  ")],
}


def fresh_text(name, source):
    parts = source.split("-- RESET")
    if len(parts) != len(EDITS[name]):
        raise ValueError("unexpected number of edit sequences")
    for i, (before, after) in enumerate(EDITS[name]):
        lines = parts[i].split("\n")
        pos = lines.index(before)
        lines[pos] = after
        lines[pos + 1] = lines[pos + 2] = "--"
        if lines[pos + 3].strip() != "--^ collectDiagnostics":
            raise ValueError("expected a final diagnostic request")
        parts[i] = "\n".join(lines)
    return "-- RESET".join(parts)


def run(args, name, folder):
    suite = args.tree.resolve() / "tests"
    fixture = name + ".lean"
    refs = suite / "server_interactive"
    with tempfile.TemporaryDirectory(prefix="lean-issue10348-") as tmp:
        work = Path(tmp)
        for src in [suite / "util.sh", refs / "run_test.sh", refs / "run_test.lean",
                    folder / fixture, folder / (fixture + ".out.expected")]:
            shutil.copyfile(src, work / src.name)

        # Both the shell harness and Lean's runner invoke "lean" by name.
        shim = work / "lean"
        shim.write_text('''#!/bin/sh
"$TEST_LEAN_EXE" "$@"
rc=$?
printf '%s %s\\n' "$rc" "$*" >> "$TEST_LEAN_TRACE"
exit "$rc"
''')
        shim.chmod(0o700)
        trace = work / "invocations"
        env = dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"],
                   TEST_LEAN_EXE=str(args.lean.absolute()), TEST_LEAN_TRACE=str(trace),
                   LEAN_NUM_THREADS="1")
        source = work / fixture
        expected = (work / (fixture + ".out.expected")).read_bytes()
        result = subprocess.run(["bash", "-c", 'source ./util.sh; source ./run_test.sh "$1"',
                                 "check", fixture], cwd=work, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=120)
        produced = work / (fixture + ".out.produced")
        actual = produced.read_bytes() if produced.is_file() else b""
        calls = trace.read_text().splitlines() if trace.is_file() else []
        report = dict(test=fixture, input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                      expected_sha256=hashlib.sha256(expected).hexdigest(),
                      harness_exit=result.returncode, invocations=calls, produced=actual.decode())
        if result.returncode:
            report["harness_output"] = result.stdout.decode()
        print(json.dumps(report, ensure_ascii=False), flush=True)
        if (not any(" --run run_test.lean " in v for v in calls)
                or not any(v.startswith("0 --server ") for v in calls)
                or not all(v.startswith("0 ") for v in calls)):
            raise RuntimeError(f"unexpected Lean invocation or exit in {name}")
        if result.returncode != int(actual != expected):
            raise RuntimeError(f"unexpected test runner exit in {name}")

        if args.fresh and name in EDITS:
            source.write_text(fresh_text(name, source.read_text()))
            fresh = subprocess.check_output(["lean", "--run", "run_test.lean", fixture],
                                            cwd=work, env=env, stderr=subprocess.STDOUT, timeout=120)
            print(json.dumps(dict(test=fixture, fresh=fresh.decode()), ensure_ascii=False), flush=True)
            target = re.findall(rb'(?ms)^\{"version": 2,.*?(?=^\{|\Z)', expected)
            if (len(target) != len(EDITS[name])
                    or fresh.replace(b'"version": 1', b'"version": 2') != b"".join(target)):
                raise ValueError(f"fresh final texts disagree with expected output for {name}")
        return actual == expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path, help="Lean 4 source tree")
    parser.add_argument("lean", type=Path, help="Lean executable or wrapper")
    parser.add_argument("--fresh", action="store_true", help="open the edited texts afresh")
    parser.add_argument("--extra", action="store_true", help="include boundary cases and other controls")
    parser.add_argument("--only", choices=EDITS, help="run one new regression in isolation")
    args = parser.parse_args()
    version = subprocess.check_output([args.lean.absolute(), "--version"], text=True).strip()
    print(json.dumps(dict(version=version, LEAN_NUM_THREADS=1)), flush=True)
    cases = {MAIN: ROOT / "tests" / "server_interactive"}
    controls = ["incrementalMutual"]
    if args.extra:
        cases.update({n: ROOT / "extra" / "server_interactive" for n in EDITS if n != MAIN})
        controls += ["incrementalCommand", "incrementalCombinator", "incrementalDeprecatedIn",
                     "incrementalInduction", "incrementalTactic", "jumpMutual"]
    cases.update({n: args.tree.resolve() / "tests" / "server_interactive" for n in controls})
    if args.only:
        cases = {args.only: ROOT / ("tests" if args.only == MAIN else "extra") / "server_interactive"}
    failed = [n for n, folder in cases.items() if not run(args, n, folder)]
    print(json.dumps(dict(tested=len(cases), failed=failed)))
    raise SystemExit(int(bool(failed)))

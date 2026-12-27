# SPDX-License-Identifier: MIT
"""Measure only the independent extra contexts, retaining full Lean diagnostics."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from family import HEADER, HERE, TRAILER, attempt_line, build, freeze, inputs, validity, with_axioms
from run import audit, require, run


def attempt(lean, scoped, env):
    head = HEADER
    if scoped:
        head = HEADER.replace("import Init", "import Init\nimport ArraySlice\nopen scoped ArraySlice")
    lines = {n: attempt_line(n, c) for n, (c, _) in build().items()}
    if scoped:
        lines = {n: text.replace(":= by simp\n", ":= by simp_array_slices\n")
                 for n, text in lines.items()}
    text = head + "".join(lines.values()) + TRAILER
    require(scoped or text == inputs(), "plain input mismatch")
    report = run(lean, text, env)
    require(report["exit"] == 1, "expected deliberate negative controls")
    by_line = dict(enumerate(lines, len(head.splitlines()) + 1))
    status = dict.fromkeys(lines, "closed")
    for msg in report["messages"]:
        if msg["severity"] == "information" and msg["data"].startswith("Nat.succ "):
            continue
        n = by_line.get(msg["pos"]["line"])
        require(n and msg["severity"] == "error" and status[n] == "closed", msg)
        require(msg["pos"]["column"] >= lines[n].index(":= by"), msg)
        if msg["kind"] == "Tactic.unsolvedGoals" and msg["data"].startswith("unsolved goals"):
            status[n] = "open"
        elif msg["data"] == "`simp` made no progress":
            status[n] = "no_progress"
        else:
            raise ValueError(msg)
    accepted = [n for n in lines if status[n] == "closed"]
    require(all(build()[n][0].group != "negative" for n in accepted), "false positive")
    replay = run(lean, with_axioms(head + "".join(lines[n] for n in accepted), accepted), env)
    replay["axioms"] = audit(replay, accepted)
    print("true equations", len(accepted), "/ 36. Rejected all 4 false claims.")
    print("closed by group", Counter(build()[n][0].group for n in accepted))
    return dict(attempts=report, statuses=status, replay=replay)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    action = ap.add_mutually_exclusive_group(required=True)
    action.add_argument("--lean")
    action.add_argument("--emit", choices=["attempts", "validity"])
    action.add_argument("--compare", type=Path, nargs=2, metavar=("STOCK", "TEST"))
    ap.add_argument("--module", type=Path, help="optional ArraySlice.lean for a tactic check")
    ap.add_argument("--digest", help="expected module SHA-256")
    ap.add_argument("--tmp", type=Path, help="parent directory for the build")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    frozen = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    require(frozen == freeze(), "frozen input changed")
    if args.emit:
        text = inputs() if args.emit == "attempts" else validity()[0]
        sys.stdout.buffer.write(text.encode())
        return
    if args.compare:
        old, new = [json.loads(p.read_text(encoding="utf-8")) for p in args.compare]
        for report in (old, new):
            require(report["frozen"] == frozen and set(report["statuses"]) == set(build()), "bad report")
        for n, (c, _) in build().items():
            if old["statuses"][n] != new["statuses"][n]:
                print(n, c.group, old["statuses"][n], "->", new["statuses"][n], c.statement())
        return
    require(args.out and not args.out.exists(), "choose an unused output file")
    version = subprocess.check_output([args.lean, "--version"]).decode().strip()
    src, names = validity()
    verified = run(args.lean, src)
    verified["axioms"] = audit(verified, names)
    result = dict(version=version, frozen=frozen, validity=verified)
    if args.module:
        raw = args.module.read_bytes()
        require(sha256(raw).hexdigest() == args.digest, "unexpected module")
        result["module_sha256"] = args.digest
        with TemporaryDirectory(dir=args.tmp) as tmp:
            directory = Path(tmp).resolve()
            (directory / "ArraySlice.lean").write_bytes(raw)
            env = os.environ.copy()
            env["LEAN_PATH"] = str(directory) + (os.pathsep + env["LEAN_PATH"] if env.get("LEAN_PATH") else "")
            cmd = ["-j1", "-o", "ArraySlice.olean", "ArraySlice.lean"]
            p = subprocess.run([args.lean, *cmd], env=env, cwd=directory, capture_output=True, timeout=180)
            require(p.returncode == 0 and not p.stdout and not p.stderr, (p.returncode, p.stdout, p.stderr))
            result["compile"] = dict(args=cmd, exit=0, stdout="", stderr="")
            result.update(attempt(args.lean, True, env))
    else:
        result.update(attempt(args.lean, False, None))
    args.out.write_bytes((json.dumps(result, indent=1, ensure_ascii=False) + "\n").encode())


if __name__ == "__main__":
    main()

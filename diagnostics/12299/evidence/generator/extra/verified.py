# SPDX-License-Identifier: MIT
"""Preserve the original tests, supplying one missing equality in the proof file."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from family import HERE, freeze, validity
from measure import attempt
from run import audit, require, run
from scoped import STAGED_SHA


def corrected():
    src, names = validity()
    rows = src.splitlines(keepends=True)
    target = "theorem extra_36 "
    row = next(i for i, line in enumerate(rows) if line.startswith(target))
    require(rows[row].endswith("List.drop_take_self]\n"), "unexpected proof")
    rows[row] = rows[row].replace("List.drop_take_self]", "List.drop_take_self, List.head?_nil]")
    return "".join(rows), names


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--emit", action="store_true", help="print the corrected validity file")
    ap.add_argument("--lean")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--module", type=Path, help="optional staged tactic")
    ap.add_argument("--tmp", type=Path)
    args = ap.parse_args()
    frozen = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    require(freeze() == frozen, "input changed")
    src, names = corrected()
    if args.emit:
        sys.stdout.buffer.write(src.encode())
        return
    require(args.lean and args.out and not args.out.exists(), "give lean and an unused output name")
    version = subprocess.check_output([args.lean, "--version"]).decode().strip()
    verified = run(args.lean, src)
    verified["axioms"] = audit(verified, names)
    result = dict(frozen=frozen, version=version, validity=verified,
                  proof_change="Append List.head?_nil to the rewrites for extra_36.")
    if args.module:
        raw = args.module.read_bytes()
        require(sha256(raw).hexdigest() == STAGED_SHA, "wrong staged module")
        result["module_sha256"] = STAGED_SHA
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

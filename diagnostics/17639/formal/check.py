# SPDX-License-Identifier: MIT
"""Run each formal acceptance check with a new Linux Lean process."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(source):
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 -B check.py /absolute/path/to/bin/lean")
    binary = Path(sys.argv[1]).resolve()
    home = Path(__file__).resolve().parent
    env = dict(os.environ, LEAN_PATH="", LEAN_NUM_THREADS="1")
    print(subprocess.check_output([binary, "--version"], env=env, text=True).strip())
    source = (home / "Selection.lean").read_text(encoding="utf-8")
    prefix = source.split("-- Proofs\n")[0]
    expected = "3f7ec8411f0b1ab7f7e2a4fc25492cc642cedf667fabdb44314102a4291b49e1"
    require(digest(prefix) == expected, "specification changed")
    print("Claim prefix SHA256", expected)
    answer = "theorem accepted : Claim A B C := strong"
    require(source.count(answer) == 1, "acceptance theorem missing or repeated")
    start = source.index(answer)
    names = ("accepted", "sameLog", "fstLet", "throughRedex", "witness",
             "sameOther", "differentSelection", "differentKeys")
    wanted = [f"'Selection.{name}' does not depend on any axioms" for name in names]

    def run(label, body, tokens=()):
        require(body.startswith(prefix), "mutant changed the specification")
        cmd = [binary, "-j1", "-DElab.async=false", "--stdin"]
        proc = subprocess.run(cmd, cwd=home, env=env, input=body, capture_output=True,
                              encoding="utf-8", timeout=180)
        print(f"\n[{label}] source SHA256 {digest(body)}")
        print(f"exit {proc.returncode}\nstdout\n{proc.stdout}stderr\n{proc.stderr}", flush=True)
        require(proc.stderr == "", "unexpected stderr")
        if not tokens:
            require(proc.returncode == 0 and proc.stdout.splitlines() == wanted,
                    "axiom or compilation mismatch")
            return
        line = body[:start].count("\n") + 1
        require(proc.returncode == 1 and proc.stdout.count("error") == 1,
                "expected exactly one rejection")
        require(f":{line}:" in proc.stdout and all(t in proc.stdout for t in tokens),
                f"unexpected reason for {label}")

    run("original", source)
    # Suppress dependency queries on deliberately rejected declarations.
    def control(label, declaration, tokens):
        run(label, source[:start] + declaration + "\nend Selection\n", tokens)

    control("extra-premise", answer.replace("strong", "(@sameLog I A B C)"),
            ("Type mismatch", "sameLog", "l = l' →", "Claim A B C"))
    control("wrong-field",
            "theorem wrongField : (flat 1 2 0).selected = (flat 1 2 1).selected := sameOther",
            ("Type mismatch", "sameOther", ".selected"))
    control("untransported",
            "def noCast (a b : Row A B C) : Prop := a.selected = b.selected",
            ("Type mismatch", "b.selected", "B a.i a.x", "B b.i b.x"))
    run("restored", source)
    print("PASS")


if __name__ == "__main__":
    main()

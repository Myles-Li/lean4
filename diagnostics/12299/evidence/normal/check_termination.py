#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check the tree proof and reject a proof that ignores proper subterm rewrites."""
import argparse
from pathlib import Path
import re
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--lean", default="lean")
args = parser.parse_args()
source = Path(__file__).with_name("SliceTermination.lean").read_text(encoding="utf-8")
target = source.index("theorem accepted : Claim :=")
weak = source[:target] + """theorem weak : WellFounded (fun y x => Rule x y) :=
  WellFounded.subrelation (fun h => root_decreases h)
    (WellFoundedRelation.measure weight).wellFounded
#print axioms weak
theorem accepted : Claim := weak
end SlicePhase
"""


def check(label, contents, expected):
    process = subprocess.run([args.lean, "-j1", "--stdin"], input=contents, text=True,
                             encoding="utf-8", capture_output=True, timeout=180)
    print(label, "exit", process.returncode)
    print(process.stdout, end="")
    if process.returncode != expected or process.stderr or "warning:" in process.stdout:
        raise RuntimeError("unexpected Lean exit or diagnostics")
    return process.stdout


result = check("correct", source, 0)
for theorem in ("accepted", "rejected", "twoTerminalForms"):
    if f"'SlicePhase.{theorem}'" not in result:
        raise RuntimeError("missing theorem")
if "sorryAx" in result:
    raise RuntimeError("sorry dependency")
for axioms in re.findall(r"depends on axioms: \[(.*?)\]", result):
    if not set(axioms.split(", ")) <= {"propext", "Classical.choice", "Quot.sound"}:
        raise RuntimeError("unexpected axioms")
failure = check("intentional root-only proof", weak, 1)
line = weak[:weak.index("theorem accepted : Claim :=")].count("\n") + 1
if (failure.count("error:") != 1 or f"<stdin>:{line}:" not in failure or
        "Type mismatch" not in failure or "'SlicePhase.weak'" not in failure):
    raise RuntimeError("bad proof did not fail at the acceptance boundary")

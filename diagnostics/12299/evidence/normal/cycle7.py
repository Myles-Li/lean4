#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare a seven-argument variant with the pinned opt-in macro on a looping context."""
from hashlib import sha256
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

from four import SIX
from run import require

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("lean", type=Path)
parser.add_argument("module", type=Path)
args = parser.parse_args()
lean = args.lean.resolve()
raw = args.module.read_bytes()
require(sha256(raw).hexdigest() ==
        "777794e11ae3041bfdad0f74a9a26249f6be25bab5759655aac5a672d52fb836", "changed module")
# Defining each tactic as a macro gives the same linter treatment.
head = """import DirectSlices
open scoped DirectSlices
variable {α : Type} (xs : Array α) (ys : List α) (i j : Nat)
macro "seven" : tactic =>
  """ + chr(96) + """(tactic| solve | simp only [""" + ", ".join(SIX) + """] <;>
    simp [List.take_of_length_le] | simp)
"""
goal = """example : ((ys.drop i).toArray = ys.toArray.extract i) ∧
    ((xs.drop j).toList = xs.toList.drop j) := by """
with tempfile.TemporaryDirectory(prefix="direct-") as temp:
    work = Path(temp)
    (work / "DirectSlices.lean").write_bytes(raw)
    env = os.environ.copy()
    env["LEAN_PATH"] = str(work)
    subprocess.run([lean, "-j1", "-o", "DirectSlices.olean", "DirectSlices.lean"],
                   cwd=work, env=env, timeout=120, check=True)
    for tactic in ["simp_via_list", "seven"]:
        text = head + "attribute [local simp] List.toArray_drop\n" + goal + tactic + "\n"
        p = subprocess.run([lean, "-j1", "--stdin"], text=True, input=text, encoding="utf-8",
                           env=env, cwd=work, timeout=120, capture_output=True)
        print(tactic, "exit", p.returncode)
        print(p.stdout, end="")
        require(not p.stderr, p.stderr)
        if tactic == "seven":
            require(p.returncode == 1 and "maximum recursion depth" in p.stdout, p.stdout)
        else:
            require(p.returncode == 0 and not p.stdout, p.stdout)

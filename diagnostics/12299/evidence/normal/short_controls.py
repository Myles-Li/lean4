#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise the short recipe and two negative controls at Lean's normal recursion limit."""
from pathlib import Path
import argparse
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("lean")
args = parser.parse_args()
text = Path(__file__).with_name("Short.lean").read_text(encoding="utf-8")
head, tail = text.split("set_option trace.Meta.Tactic.simp.rewrite true in\n")
header = head.split("-- The isolated")[0]
for name, source, expected in [
    ("four", text, 0),
    ("omit List.extract", header + tail.replace(", List.extract,", ","), 1),
    ("omit only", header + tail.replace("simp only", "simp"), 1),
]:
    command = [args.lean, "-j1", "--stdin"]
    if expected == 0:
        command.insert(2, "-DwarningAsError=true")
    r = subprocess.run(command, input=source, capture_output=True, encoding="utf-8", timeout=120)
    if r.returncode != expected or r.stderr:
        raise RuntimeError((name, r.returncode, r.stdout, r.stderr))
    if name == "four" and r.stdout.count("← List.drop_eq_extract:") != 2:
        raise ValueError("missing reverse rewrites")
    if name.startswith("omit List") and "unsolved goals" not in r.stdout:
        raise ValueError("missing open goal")
    if name == "omit only" and not all(s in r.stdout for s in
            ["Possibly looping simp theorem", "Array.size_eq_length_toList",
             "Array.length_toList", "maximum recursion depth"]):
        raise ValueError("missing loop")
    print(name, "exit", r.returncode)
    print(r.stdout, end="")

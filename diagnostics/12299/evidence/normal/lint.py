#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run Batteries.Linter.simpNF on named declarations and verify their registration."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from phase import STRATEGIES, THEOREMS

MODULES = ("CodeAction/Deprecated", "Tactic/Alias", "Util/LibraryNote", "Linter/Basic", "Linter/Simp")
WATCH = """
Array.toList_extract Array.drop_eq_extract Array.take_eq_extract Array.toArray_toList
Array.extract_size Array.extract_extract Array.extract_zero Array.extract_of_size_lt
List.take_length List.take_zero List.take_nil List.take_replicate List.take_succ_cons
List.drop_drop List.drop_take_self List.take_eq_take_iff List.extract_eq_take_drop
List.take_eq_nil_iff Nat.min_assoc Nat.add_min_add_left Nat.add_min_add_right Nat.sub_add_min_cancel
""".split()
CASES = {
    "stock": [],
    "post": ["ds", "ts"],
    "conditional": ["List.take_of_length_le"],
    "low_conditional": ["List.take_of_length_le"],
    "pre_trim": ["ds", "ts", "cut"],
    "pre_trim_round": ["ds", "ts", "cut", "round"],
    "narrow": ["ds", "tx", "cut"],
    "narrow_bridge": ["ds", "tx", "cut", "knit"],
    "narrow_bound": ["ds", "tx", "cut", "bound"],
    "trim": ["cut"],
}
EXPECTED = {
    "post": {"Phase12299.ds", "Phase12299.ts"},
    "conditional": {"List.take_length", "List.take_nil"},
}


def source(strategy, names):
    preamble = "import Batteries.Linter.Simp\n"
    if strategy != "imported":
        preamble += THEOREMS + STRATEGIES[strategy]
    if not all(re.fullmatch(r"[\w.']+", n) for n in names):
        raise ValueError("unexpected Lean declaration name")
    return preamble + """
open Lean Meta Batteries.Linter
run_meta do
  for decl in [""" + ", ".join(chr(96)*2 + n for n in names) + """] do
    unless ← isSimpTheorem decl do throwError "Missing simp registration {decl}"
    if let some msg ← simpNF.test decl then
      logInfo m!"{decl} reject {msg}"
    else
      logInfo m!"{decl} pass"
"""


def invoke(lean, battery, tmp, actual, details):
    env = os.environ.copy()
    env["LEAN_PATH"] = os.pathsep.join(filter(None, [str(tmp), env.get("LEAN_PATH")]))
    for item in MODULES:
        path = Path("Batteries") / item
        output = tmp / path.with_suffix(".olean")
        output.parent.mkdir(exist_ok=True, parents=True)
        subprocess.run([lean, "-j1", "-o", output, path.with_suffix(".lean")], cwd=battery,
                       check=True, env=env, timeout=180)
    cases = {"imported": actual} if actual is not None else CASES
    print("strategy\tchecked\trejected")
    for label, extra in cases.items():
        watch = [n for n in WATCH if label != "pre_trim_round" or n != "Array.toArray_toList"]
        names = list(dict.fromkeys([*watch, *extra]))
        command = source(label, names)
        out = subprocess.run([lean, "-j1", "--stdin", "--json"], env=env, text=True,
                             capture_output=True, input=command, encoding="utf-8", timeout=180)
        if out.returncode or out.stderr:
            raise RuntimeError(out.stderr + out.stdout)
        seen, rejected = set(), set()
        for entry in map(json.loads, out.stdout.splitlines()):
            if entry["severity"] != "information":
                raise RuntimeError(entry)
            name, verdict, *rest = entry["data"].split(maxsplit=2)
            if name in seen or verdict not in {"reject", "pass"}:
                raise RuntimeError(entry)
            seen.add(name)
            if verdict == "reject":
                rejected.add(name)
                if details:
                    print(label, entry["data"])
        expected = {n if "." in n else "Phase12299." + n for n in names}
        if seen != expected:
            raise RuntimeError(f"declaration mismatch {seen ^ expected}")
        print(f"{label}\t{len(seen)}\t{','.join(sorted(rejected)) or '-'}")
        if rejected != EXPECTED.get(label, set()):
            raise RuntimeError(f"unexpected linter outcome for {label}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batteries", type=Path, help="source checkout of Batteries")
    parser.add_argument("--lean", type=Path, required=True, help="absolute path to Lean")
    parser.add_argument("--actual", nargs="*", help="lint extra declarations in the imported library")
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="lint12299-") as work:
        invoke(args.lean.resolve(), args.batteries.resolve(), Path(work), args.actual, args.details)


if __name__ == "__main__":
    main()

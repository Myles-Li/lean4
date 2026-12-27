#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise a downstream simp invocation with explicit List.toArray_drop."""
import argparse
import json
import subprocess

from phase import STRATEGIES, THEOREMS

EXAMPLE = """example {α : Type} (ys : List α) (i : Nat) :
    (ys.drop i).toArray = ys.toArray.extract i := by simp [List.toArray_drop]
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", default="lean")
    parser.add_argument("--actual", action="store_true", help="test the imported library alone")
    args = parser.parse_args()
    probes = ["imported"] if args.actual else [
        "stock", "conditional", "low_conditional", "pre_low_conditional", "pre_trim",
        "trim", "trim_bound", "narrow", "narrow_bound", "narrow_round",
    ]
    for label in probes:
        body = EXAMPLE if args.actual else THEOREMS + STRATEGIES[label] + EXAMPLE
        out = subprocess.run([args.lean, "-j1", "--stdin", "--json"], input=body,
                             text=True, encoding="utf-8", capture_output=True, timeout=60)
        messages = [json.loads(x) for x in out.stdout.splitlines()]
        if out.stderr:
            raise RuntimeError(out.stderr)
        if label in {"conditional", "low_conditional", "pre_low_conditional"}:
            warns = [m["data"] for m in messages if m["severity"] == "warning"]
            fails = [m["data"] for m in messages if m["severity"] == "error"]
            if not (out.returncode == 1 and len(warns) == len(fails) == 1 and len(messages) == 2
                    and "Possibly looping simp theorem" in warns[0]
                    and "List.toArray_drop" in warns[0] and "List.take_of_length_le" in warns[0]
                    and "maximum recursion depth" in fails[0]):
                raise RuntimeError((label, out.returncode, messages))
            print(label, "exit 1 (expected)")
            print(warns[0], fails[0], sep="\n")
        elif out.returncode or messages:
            raise RuntimeError((label, out.returncode, messages))
        else:
            print(label, "exit 0")


if __name__ == "__main__":
    main()

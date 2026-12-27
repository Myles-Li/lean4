#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare the unmodified test inputs and outcomes of two replay.py reports."""
import json
from pathlib import Path
import sys

from replay import CASES, GROUPS, LEGACY, require


def groups(report):
    return {"legacy": LEGACY} if "legacy" in report["totals"] else GROUPS


def load(path):
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = LEGACY if "legacy" in report["totals"] else CASES
    row = report["runs"]["default"]
    failures = set(row["failures"])
    require(failures <= cases.keys(), "unknown case")
    for err_id in row["failures"].values():
        require(report["errors"][err_id], "missing failure text")
    proved = [item for items in row["success_only"]["axioms"].values() for item in items]
    require(row["success_only"]["exit"] == 0 and
            sorted(proved) == sorted("test_" + k for k in cases.keys() - failures),
            "success-only declarations and failures do not partition the suite")
    for k, group in groups(report).items():
        require(report["totals"][k] == len(group) and
                row["passed"][k] == len(group.keys() - failures), "incorrect count")
    print(report["version"])
    return report, failures


def main(first, second):
    old, a = load(first)
    new, b = load(second)
    x, y = old["runs"]["default"], new["runs"]["default"]
    for key, left, right in [("Issue", old["Issue"], new["Issue"]),
                             ("Target", old["Target"], new["Target"]),
                             ("Shape", x["shape"], y["shape"]),
                             ("Suite", x, y)]:
        require(left["input_sha256"] == right["input_sha256"], f"{key} input mismatch")
        print(f"{key} exit {left['exit']} -> {right['exit']}")
    for k, group in groups(old).items():
        passed = group.keys()
        print(f"{k}   {len(passed-a)} / {len(group)} -> {len(passed-b)} / {len(group)}")
        print("  gains", len((a-b) & passed), "  losses", sorted((b-a) & passed))
        print("  still failing", len((a & b) & passed))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python3 -B compare.py BEFORE.json AFTER.json")
    main(*sys.argv[1:])

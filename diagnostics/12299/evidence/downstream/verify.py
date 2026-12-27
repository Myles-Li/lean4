#!/usr/bin/env python3
"""Compare a replay to a saved run or show diagnostic changes across two runs."""
import argparse
import json
from pathlib import Path
import re
import sys


def read(path):
    obj = json.loads(path.read_text(encoding="utf-8"))
    rows = {}
    for item in obj["files"]:
        key = (item["file"], item["role"])
        if key in rows or item["exit"] not in (0, 1):
            raise ValueError(f"malformed result {key}")
        log = item["output"]
        if item["exit"] == 0:
            if "sorryAx" in log or item["errors"] or ": error:" in log:
                raise ValueError(f"unexpected diagnostics for passing case {key}")
            if item["role"] in ("adaptation", "strict", "holdout_port") and key[0] != "NameCheck.lean":
                lists = re.findall(r"depends on axioms: \[([^\]]*)\]", log)
                count = 4 if key[0].startswith("HumanEval70") else 2 if key[0].startswith("Coeff") else 1
                if Path(key[0]).name.startswith("Operations"):
                    count = 3
                if len(lists) != count:
                    raise ValueError(f"missing axiom list {key}")
                for names in lists:
                    if set(re.split(r",\s*", names)) - {"propext", "Classical.choice", "Quot.sound"}:
                        raise ValueError(f"unexpected axiom in {key}")
        rows[key] = item
    if not rows:
        raise ValueError("empty result")
    return obj["lean"], rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    p.add_argument("observed", type=Path)
    p.add_argument("--changes", action="store_true",
                   help="report differences between toolchains instead of requiring exact output")
    a = p.parse_args()
    old, before = read(a.reference)
    new, after = read(a.observed)
    if before.keys() != after.keys():
        raise ValueError(f"case set changed: {before.keys() ^ after.keys()}")
    print(old)
    if old != new:
        print(new)
    different = []
    for key, b in before.items():
        c = after[key]
        if b["sha256"] != c["sha256"] or b["args"] != c["args"]:
            raise ValueError(f"input or options changed for {key}")
        if b == c:
            continue
        different.append(key)
        def label(i):
            return f"exit {i['exit']}, {i['errors']} errors, {i['warnings']} warnings"
        print(f"{key[0]} ({key[1]}): {label(b)} -> {label(c)}")
    print(f"Changed result records: {len(different)}/{len(before)}")
    return int(not a.changes and (old != new or bool(different)))


if __name__ == "__main__":
    sys.exit(main())

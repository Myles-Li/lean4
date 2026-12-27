#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare local Lean tactics on the two previously frozen sets. No global registration."""
from collections import Counter
import contextlib
import argparse
import io
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
GEN = HERE.parent / "generator"
sys.path.insert(0, str(GEN))
from cases import HEADER, TRAILER, manifest, named
from certify import with_axioms
from run import audit, compare, require, run

FOUR = ["Array.toList_extract", "Array.size_eq_length_toList", "List.extract", "← List.drop_eq_extract"]
TEN = ["↓ Array.toArray_toList", FOUR[1], FOUR[0], FOUR[2], "Nat.sub_zero", "List.drop_zero",
       FOUR[3], "Vector.toList_toArray", "List.take_of_length_le", "Nat.le_add_right"]
SIX = ["↓ Array.toArray_toList", *FOUR, "Vector.toList_toArray"]


def prove(name, c, attrs, fallback):
    simp = "simp only [" + ", ".join(attrs) + "]"
    if c.group.startswith("shape_"):
        tactic = simp + " at h <;> exact h"
    else:
        tactic = simp + " <;> simp"
        if attrs == SIX:
            tactic += " [List.take_of_length_le]"
        if fallback:
            tactic = "solve | " + tactic + " | simp"
    return f"theorem {name} {c.statement()} := by {tactic}\n"


def trial(split, lean, version, attrs, fallback):
    base = json.loads((GEN / f"{split}-stock.json").read_text(encoding="utf-8"))
    require(manifest() == json.loads((GEN / "freeze.json").read_text(encoding="utf-8")), "changed cases")
    require(base["version"] == version, "different version")
    with contextlib.redirect_stdout(io.StringIO()):
        compare(split, base, base)
    entries = named(split)
    lines = {n: prove(n, c, attrs, fallback) for n, c in entries.items()}
    source = HEADER + "".join(lines.values()) + TRAILER
    report = run(lean, source)
    require(report["exit"] == 1, "expected negative controls")
    row = dict(enumerate(entries, len(HEADER.splitlines()) + 1))
    status = dict.fromkeys(entries, "closed")
    warned = Counter()
    for msg in report["messages"]:
        if msg["severity"] == "information" and msg["data"].startswith("Nat.succ "):
            continue
        n = row.get(msg["pos"]["line"])
        require(n and msg["pos"]["column"] >= lines[n].index(":= by"), msg)
        if msg["severity"] == "warning" and msg["data"].startswith("This simp argument is unused:"):
            warned[n] += 1
            continue
        require(status[n] == "closed" and msg["severity"] == "error", msg)
        if msg["kind"] == "Tactic.unsolvedGoals" and msg["data"].startswith("unsolved goals"):
            status[n] = "open"
        elif msg["data"] == chr(96) + "simp" + chr(96) + " made no progress":
            status[n] = "no_progress"
        elif entries[n].group.startswith("shape_") and msg["data"].startswith("Type mismatch\n  h\n"):
            status[n] = "other_shape"
        else:
            raise ValueError(msg)

    passed = [n for n in entries if status[n] == "closed"]
    accepted = HEADER + "".join(lines[n] for n in passed)
    replay = run(lean, with_axioms(accepted, passed))
    # Literal simp calls can have redundant arguments on specific goals.
    # Retain every warning in the logs and allow only the unused-argument linter.
    replay_clean = dict(replay)
    kinds = [m for m in replay["messages"] if m["severity"] == "warning"]
    require(all(m["data"].startswith("This simp argument is unused:") for m in kinds), kinds)
    replay_clean["messages"] = [m for m in replay["messages"] if m["severity"] != "warning"]
    replay["axioms"] = audit(replay_clean, passed)
    groups = {}
    for g in sorted({e.group for e in entries.values()}) + ["all_true_equations"]:
        names = [n for n, e in entries.items() if
                 (e.group == g or (g == "all_true_equations"
                                  and e.group not in {"shape_drop", "shape_old", "negative"}))]
        old = {n for n in names if base["statuses"][n] == "closed"}
        new = {n for n in names if status[n] == "closed"}
        groups[g] = dict(total=len(names), stock=len(old), after=len(new),
                         gained=sorted(new-old), lost=sorted(old-new),
                         with_unused=sorted(new & set(warned)))
    require(groups["negative"]["after"] == 0 and groups["negative"]["total"] == 4,
            "a false goal was accepted")
    return dict(version=version, split=split, attrs=attrs, fallback=fallback,
                base_sha256=base["attempts"]["input_sha256"], groups=groups,
                statuses=status, unused=warned, attempts=report, replay=replay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lean")
    parser.add_argument("--mode", choices=["four", "four_fallback", "ten_fallback", "seven_fallback"],
                        required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    version = subprocess.check_output([args.lean, "--version"]).decode().strip()
    args.out.mkdir(parents=True, exist_ok=True)
    for split in ("dev", "held"):
        dest = args.out / f"{split}-{args.mode}.json"
        require(not dest.exists(), "choose a fresh output directory")
        attrs = {"ten_fallback": TEN, "seven_fallback": SIX}.get(args.mode, FOUR)
        report = trial(split, args.lean, version, attrs, args.mode.endswith("_fallback"))
        if attrs == SIX:
            report["second"] = "simp [List.take_of_length_le]"
        for label, summary in report["groups"].items():
            print(args.mode, split, label, summary["stock"], "->", summary["after"],
                  "/", summary["total"], "lost", len(summary["lost"]),
                  "with_unused", len(summary["with_unused"]))
        dest.write_bytes((json.dumps(report, ensure_ascii=False, indent=1) + "\n").encode())


if __name__ == "__main__":
    main()

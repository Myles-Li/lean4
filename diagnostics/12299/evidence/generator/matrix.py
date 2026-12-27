# SPDX-License-Identifier: MIT
"""Recompute a per-case table from the frozen sources and Lean diagnostics."""
import argparse
import contextlib
import csv
import io
import json
from pathlib import Path
import sys

from cases import TRAILER, manifest, named
from certify import with_axioms
from run import audit, compare, require, validate
from scoped import IMPORTED, LEMMAS, STAGED_SHA, declarations


def load(split, label):
    return json.loads(Path(f"{split}-{label}.json").read_text(encoding="utf-8"))


def check_staged(base, report):
    split = base["split"]
    require(report["module_sha256"] == STAGED_SHA and report["version"] == base["version"], "module or build")
    require(report["baseline_sha256"] == base["attempts"]["input_sha256"], "baseline digest")
    require(report["compile"]["exit"] == 0, "module did not compile")
    for key in ("ordinary", "tactic"):
        data = report[key]
        lines = declarations(split, key == "tactic")
        attempts = data["attempts"]
        validate(attempts, IMPORTED + "".join(lines.values()) + TRAILER)
        require(attempts["exit"] == 1, "expected failures")
        require(set(data["statuses"]) == set(lines), "incomplete case list")
        problems = [m for m in attempts["messages"] if m["severity"] == "error"]
        failed = {m["pos"]["line"] for m in problems}
        require(len(failed) == len(problems), "duplicate failure")
        pos = dict(enumerate(lines, len(IMPORTED.splitlines()) + 1))
        require(failed <= set(pos), "diagnostic outside a case")
        accepted = [n for row, n in pos.items() if row not in failed]
        require(set(accepted) == {n for n, s in data["statuses"].items() if s == "closed"}, "bad statuses")
        valid_src = IMPORTED + "".join(lines[n] for n in accepted)
        validate(data["replay"], with_axioms(valid_src, LEMMAS + accepted))
        require(audit(data["replay"], LEMMAS + accepted) == data["replay"]["axioms"], "axiom mismatch")
    ordinary = report["ordinary"]
    require(ordinary["statuses"] == base["statuses"], "ordinary simp changed")
    def normalized(record, offset):
        return sorted((m["pos"]["line"] - offset, m["severity"], m["kind"], m["data"])
                      for m in record["attempts"]["messages"])
    require(normalized(ordinary, 2) == normalized(base, 0), "ordinary diagnostics changed")
    tactic = report["tactic"]
    old = {n for n in tactic["statuses"] if base["statuses"][n] == "closed"}
    new = {n for n, s in tactic["statuses"].items() if s == "closed"}
    require(tactic["gained"] == sorted(new - old) and tactic["lost"] == sorted(old - new), "wrong deltas")


def emit(builds):
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    columns = ["stock", *builds, "imported", "tactic"]
    writer.writerow(["name", "group", *columns, "claim"])
    for split in ["dev", "held"]:
        entries = named(split)
        vanilla = load(split, "stock")
        states = {}
        for label in ["stock", *builds]:
            record = load(split, label)
            require("local_trim" not in record, "injected rule in built comparison")
            with contextlib.redirect_stdout(io.StringIO()):
                compare(split, vanilla, record)
            states[label] = record["statuses"]
        scoped = load(split, "staged")
        check_staged(vanilla, scoped)
        states["imported"] = scoped["ordinary"]["statuses"]
        states["tactic"] = scoped["tactic"]["statuses"]
        for name, case in entries.items():
            row = [states[label].get(name, "n/a") for label in columns]
            if case.group == "negative":
                require("closed" not in row, "false positive " + name)
            writer.writerow([name, case.group, *row, case.statement()])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--builds", nargs="*", default=["suffix", "narrow"], choices=["suffix", "narrow"])
    args = ap.parse_args()
    require(json.loads(Path("freeze.json").read_text(encoding="utf-8")) == manifest(), "input drift")
    emit(args.builds)

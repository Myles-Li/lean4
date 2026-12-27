# SPDX-License-Identifier: MIT
"""Offline check of the 15 recorded comparisons, with two in-memory negative controls."""
import contextlib
from copy import deepcopy
import io
import json
from pathlib import Path
from cases import HEADER, manifest
from direct import reference
from direct_matrix import direct_checks, extra_checks
from family import freeze
from matrix import check_staged
from run import compare, require
from scoped import IMPORTED

HERE = Path(__file__).resolve().parent


def raw_rows(report, expected, header):
    """Each unsuccessful case corresponds to one diagnostic in the same source row."""
    states = report["statuses"]
    require(set(states) == set(expected), "wrong declaration set")
    rows = dict(enumerate(expected, len(header.splitlines()) + 1))
    failed = {}
    require(report["attempts"]["exit"] == 1, "missing deliberate failures")
    for msg in report["attempts"]["messages"]:
        if msg["severity"] == "information" and msg["data"].startswith("Nat.succ "):
            continue
        name = rows.get(msg["pos"]["line"])
        require(name and name not in failed and msg["severity"] == "error", "unexpected diagnostic")
        if msg["kind"] == "Tactic.unsolvedGoals" and msg["data"].startswith("unsolved goals"):
            failed[name] = "open"
        elif msg["data"] == "`simp` made no progress":
            failed[name] = "no_progress"
        elif expected[name].group.startswith("shape_") and msg["data"].startswith("Type mismatch\n  h\n"):
            failed[name] = "other_shape"
        else:
            raise ValueError(msg)
    require(states == {n: failed.get(n, "closed") for n in expected}, "wrong per-case outcomes")
    false_ids = {n for n, c in expected.items() if c.group == "negative"}
    require(len(false_ids) == 4 and false_ids <= failed.keys(), "control failure")


def verify(split, reports):
    stock = reports["stock"]
    records = reference(split, stock)
    equations = {n: c for n, c in records.items() if not c.group.startswith("shape_")}
    require(len(equations) == {"dev": 76, "held": 84, "extra": 40}[split], "wrong denominator")
    for label in ("stock", "suffix", "narrow"):
        d = reports[label]
        require("local_trim" not in d and "module_sha256" not in d, "wrong comparison arm")
        raw_rows(d, records, HEADER)
        if split == "extra":
            extra_checks(d)
        else:
            with contextlib.redirect_stdout(io.StringIO()):
                compare(split, stock, d)
    staged = reports["staged"]
    if split == "extra":
        extra_checks(staged, True)
        raw_rows(staged, equations, IMPORTED)
    else:
        check_staged(stock, staged)
        raw_rows(staged["tactic"], equations, IMPORTED)
    direct_checks(stock, reports["direct"], records)


def main():
    require(manifest() == json.loads((HERE / "freeze.json").read_text(encoding="utf-8")), "wrong manifest")
    require(freeze() == json.loads((HERE / "extra/freeze.json").read_text(encoding="utf-8")), "wrong extra batch")
    for split in ("dev", "held", "extra"):
        prefix = "extra/" if split == "extra" else split + "-"
        reports = {k: json.loads((HERE / (prefix + k + ".json")).read_text(encoding="utf-8"))
                   for k in ("stock", "suffix", "narrow", "staged", "direct")}
        verify(split, reports)
        print(split, "five comparisons verified")
        if split == "dev":
            continue
        altered = deepcopy(reports)
        if split == "held":
            statuses = altered["narrow"]["statuses"]
            a, b = "held_010", "held_014"
            require((statuses[a], statuses[b]) == ("closed", "open"), "control inputs")
            statuses[a], statuses[b] = statuses[b], statuses[a]
            reason = "wrong per-case outcomes"
        else:
            messages = altered["direct"]["tactic"]["replay"]["messages"]
            target = next(m for m in messages if m["data"].startswith("'extra_21' "))
            target["data"] = "'extra_21' depends on axioms: [sorryAx]"
            reason = "sorryAx"
        try:
            verify(split, altered)
        except ValueError as error:
            require(reason in str(error), "wrong failure for control")
            print(split, "rejected altered record in memory")
        else:
            raise ValueError("missed change " + split)


if __name__ == "__main__":
    main()

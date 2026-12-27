#!/usr/bin/env python3
"""Recalculate timings from per-process records, including paired spreads."""
# SPDX-License-Identifier: MIT
import argparse
import csv
import json
from pathlib import Path
from statistics import median

from measure import GROUPS, run_order, sha, timed_source


def describe(values):
    return f"{median(values):.3f} [{min(values):.3f}, {max(values):.3f}]"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path, help="wall.csv with corresponding wall.json")
    p.add_argument("--sensitivity", action="store_true", help="also give leave-one-round-out medians")
    args = p.parse_args()
    path = args.csv
    metadata = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
    if metadata["mode"] != "wall":
        raise ValueError("Expected timing metadata")
    rounds, count = metadata["rounds"], metadata["count"]
    labels = metadata["labels"]
    plan = run_order(labels, rounds)
    if count < 1 or labels[0] != "stock" or set(labels) != set(metadata["versions"]):
        raise ValueError("Expected balanced rounds of nonempty sources")
    with path.open(encoding="utf8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != len(GROUPS) * len(labels) * (rounds + 1):
        raise ValueError("Unexpected row count")
    print(f"{count} declarations per process, {rounds} measured rounds per group")
    print("Medians [min, max]. Times in milliseconds, ratios calculated per pair.")
    print("| Group | Candidate | Stock | Candidate time | Candidate / stock | Faster pairs |")
    print("|---|---|---:|---:|---:|---:|")
    sensitivity = []
    for group in GROUPS:
        if sha(timed_source(group, count)) != metadata["inputs_sha256"][group]:
            raise ValueError("Source hash does not match")
        pair = {}
        for row in rows:
            if row["group"] != group:
                continue
            n, order = int(row["round"]), int(row["order"])
            v = row["variant"]
            if int(row["exit_code"]) or int(row["wall_ns"]) <= 0:
                raise ValueError("Failed process")
            if (not 0 <= n <= rounds or not 1 <= order <= len(labels)
                    or plan[n][order - 1] != v or (v, n) in pair):
                raise ValueError("Inconsistent process ordering")
            pair[v, n] = int(row["wall_ns"]) / 1e6
        for label in labels:
            if (label, 0) not in pair:
                raise ValueError("Missing warm-up")
        a = [pair["stock", n] for n in range(1, rounds+1)]
        for label in labels[1:]:
            b = [pair[label, n] for n in range(1, rounds+1)]
            ratios = [y/x for x, y in zip(a, b)]
            wins = sum(r < 1 for r in ratios)
            print(f"| {group} | {label} | {describe(a)} | {describe(b)} | {describe(ratios)} | {wins}/{rounds} |")
            omitted = [median(ratios[:i]+ratios[i+1:]) for i in range(rounds)]
            sensitivity.append(f"| {group} | {label} | {min(omitted):.3f} | {max(omitted):.3f} |")
    if args.sensitivity:
        print("\nRange of medians after omitting each measured round once")
        print("| Group | Candidate | Minimum | Maximum |\n|---|---|---:|---:|")
        print("\n".join(sensitivity))


if __name__ == "__main__":
    main()

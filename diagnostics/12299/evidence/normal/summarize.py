#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Summarize or compare UTF-8 four.py receipts. Warnings stay in the archive."""
import argparse
import csv
import json
from pathlib import Path
import sys


def verify_and_collect(folder, archive):
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(["mode", "split", "group", "total", "stock", "closed",
                     "closed_with_unused", "gained", "lost"])
    for mode in ("four", "four_fallback", "ten_fallback", "seven_fallback"):
        for split in ("dev", "held"):
            name = f"{split}-{mode}.json"
            data = json.loads((archive / name).read_text(encoding="utf-8"))
            if folder and json.loads((folder / name).read_text(encoding="utf-8")) != data:
                raise ValueError(f"changed report {name}")
            for group, values in data["groups"].items():
                writer.writerow([mode, split, group, values["total"], values["stock"],
                                 values["after"], len(values["with_unused"]),
                                 ",".join(values["gained"]) or "-", ",".join(values["lost"]) or "-"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--from-logs", type=Path, help="compare new logs with the archived JSON")
    args = parser.parse_args()
    verify_and_collect(args.from_logs, args.archive)

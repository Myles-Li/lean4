#!/usr/bin/env python3
"""Read a stress report without starting Lean. Recheck observations and paired times."""
import copy
import json
from pathlib import Path
import statistics
import sys

import check
from check import require, sha
import stress

# The historical report predates both the dual-view oracle and the post-import sweep.
EARLY = "2d07f84c277b8aec350f7e9afd3d504c75d932282db35e5aa7c2c6d13a72ba06"


def timing(rows):
    values = {"stock": [], "candidate": [], "candidate_minus_stock": []}
    for i in range(2, len(rows), 2):
        pair = {r["label"]: r["lsp"]["ms"] for r in rows[i:i+2]}
        for label, value in pair.items():
            values[label].append(value)
        values["candidate_minus_stock"].append(pair["candidate"] - pair["stock"])
    return {key: dict(n=len(x), low=min(x), high=max(x), median=statistics.median(x))
            for key, x in values.items()}


def validate(data):
    require(data["completed"], "Incomplete run")
    require(data["client_sha256"] == sha(Path(check.__file__).read_bytes()), "Changed client")
    historical = data["script_sha256"] == EARLY
    require(historical or data["script_sha256"] == sha(Path(stress.__file__).read_bytes()),
            "Changed runner")
    early = historical or data["early"]
    if data["worker_override"]:
        require(data["pairs"] == 0, "Diagnostic worker timings")
    labels = ["stock", "candidate"]
    count, width = data["count"], data["width"]
    for case in ["order", "stress"]:
        block = data[case]
        flag, mid, leaf = stress.sources(case, count, width)
        require(block["files"] == {**check.FILES, "Probe/Flag.lean": flag, "Probe/Mid.lean": mid,
                                   check.TARGET: leaf}, "Changed fixture")
        for key in labels:
            tools = block["tools"][key]
            if key == "candidate" and data["worker_override"]:
                require(tools["build"] == "shared stock build" and
                        tools["worker_sha256"] == data["order"]["tools"][key]["worker_sha256"],
                        "Diagnostic workers differ")
                continue
            b = tools["build"]
            require(tools["prebuild"]["rc"] == b["rc"] == 0 and
                    "127324 : Nat" in b["output"], b)
            if case == "stress":
                require("keep=true hidden=false stress=false" in b["output"] and
                        "Check.lean:10:0: false" in b["output"], b)
        rounds = 1 + data["pairs"] if case == "stress" else 1
        rows = block["rows"]
        schedule = [(n, k) for n in range(rounds) for k in (labels if n % 2 else labels[::-1])]
        require([(r["round"], r["label"]) for r in rows] == schedule, "Schedule changed")
        for row in rows:
            verdict = stress.validate(row, case, count, early)
            require(row["verdict"] == verdict, "Outcome changed")
            if historical and case == "order" and row["label"] == "candidate":
                require(verdict == "new error", "Missing early regression")
        if rounds > 1:
            require(block["summary_ms"] == timing(rows), "Incorrect timing summary")
    if early:
        return
    walk = data["stress"]["walk"]
    total = count * width
    expected = stress.WALK.replace("COUNT", str(count)).replace("WIDTH", str(width))
    require(walk["source"] == expected.replace("TOTAL", str(total)), "Changed late-read test")
    require([r["label"] for r in walk["rows"]] == labels, "Missing late-read observations")
    for row in walk["rows"]:
        if row["label"] == "stock" or not data["worker_override"]:
            b = row["build"]
            require(b["rc"] == 1 and b["output"].count("error: Probe/Check.lean:") == 1 and
                    "Check.lean:4:0: Unknown option `auditBuried`" in b["output"] and
                    "Check.lean:15:0: 127325 : Nat" in b["output"], b)
        stress.validate_walk(row, total)


def run(path):
    data = json.loads(path.read_text())
    validate(data)
    print(path.name, "validated")
    if "walk" not in data["stress"]:
        return
    for test in ("reordered", "wrong initializer view", "late read omitted",
                 "broken evaluation", "missing option error"):
        altered = copy.deepcopy(data)
        d = altered["stress"]["rows"][0]["lsp"]["final"]
        if test == "reordered":
            altered["order"]["rows"].reverse()
        elif test == "wrong initializer view":
            d[1]["message"] = "true"
        elif test == "late read omitted":
            d[0]["message"] = "keep=true hidden=false stress=false"
        elif test == "broken evaluation":
            d[2]["message"] = "0"
        else:
            altered["stress"]["walk"]["rows"][1]["lsp"]["final"].pop(0)
        try:
            validate(altered)
        except RuntimeError:
            print("Rejected", test)
        else:
            raise RuntimeError("Accepted corrupted report")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Specify one or more JSON files")
    for name in sys.argv[1:]:
        run(Path(name))

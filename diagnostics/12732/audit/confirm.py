#!/usr/bin/env python3
"""Recheck a saved audit, including deliberate corruptions in memory."""
from copy import deepcopy
from pathlib import Path
import json
import sys

import check
from check import require, sha


def main(path):
    data = json.loads(path.read_text())
    rows = data["rows"]
    require(data["validated"], "Incomplete file")
    require(data["script_sha256"] == sha(Path(check.__file__).read_bytes()), "Runner changed")
    require(data["fixture_sha256"] == {k: sha(v.encode()) for k, v in check.FILES.items()},
            "Fixtures changed")
    labels = ["stock"] + (["candidate"] if "candidate" in data["tools"] else [])
    expected = []
    serial = 0
    for n in range(data["pairs"] + 1):
        for case in (list(check.CASES) if n == 0 else ["private", "meta-repeated"]):
            serial += 1
            for key in (labels if n % 2 else labels[::-1]):
                expected.append((n, key, case, serial))
    require(expected == [(r["round"], r["label"], r["case"], r["serial"]) for r in rows],
            "Unexpected, missing or out-of-order observations")
    for row in rows:
        check.verify(row)
    require(data["summary_ms"] == check.summarize(rows), "Timing summary mismatch")
    print(f"{len(rows)} Lake/LSP comparisons rechecked")

    def must_fail(tag, row):
        try:
            check.verify(row)
        except RuntimeError:
            print("Rejected", tag)
        else:
            raise RuntimeError("Unexpectedly accepted " + tag)

    priv = next(r for r in rows if r["label"] == "stock" and r["case"] == "private")
    meta = next(r for r in rows if r["label"] == "stock" and r["case"] == "meta")
    must_fail("unchanged server behavior presented as a fix", dict(priv, label="candidate"))
    must_fail("unrelated build failure", dict(priv, build=dict(priv["build"], output="failure")))
    must_fail("missing diagnostics", dict(meta, lsp=dict(meta["lsp"], final=[])))
    must_fail("stale version", dict(meta, lsp=dict(meta["lsp"], version=0)))
    must_fail("wrong file", dict(meta, lsp=dict(meta["lsp"], uri="file:///Other.lean")))
    false_rejection = deepcopy(meta)
    false_rejection["lsp"]["final"].append(
        {"severity": 1, "range": {"start": {"line": 2}}, "message": check.UNKNOWN})
    must_fail("false rejection after meta import", false_rejection)


if __name__ == "__main__":
    main(Path(sys.argv[1]))

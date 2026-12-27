"""Check paired inputs and summarize retained or freshly reproduced PR observations."""
from pathlib import Path
from hashlib import sha256
import json
import sys

root = Path(__file__).resolve().parent
data = Path(sys.argv[1]) if len(sys.argv) > 1 else root
history = json.loads((root / "pr-history.json").read_bytes())
base = "333ab1c6f0ce11f33551d6a736054cb72812cad9"
head = "035baff73b4071e9dfd7c70810fe85a274ab3080"
for key in ("pinned_target", "reported_target"):
    c = history[key]
    if c["merge_base_commit"]["sha"] != base or c["head"] != head or c["ahead_by"] != 15:
        raise ValueError("wrong comparison")
if len(history["pinned_target"]["files"]) != 23:
    raise ValueError("unexpected file count")


def digest(text):
    return sha256(text.encode("utf8")).hexdigest()


def cases(part, fixture, standalone):
    preamble, *tests = (root / fixture).read_text(encoding="utf8").split("-- CASE ")
    inputs = {}
    for test in tests:
        name, body = test.split("\n", 1)
        inputs[name] = digest(preamble + body)
    inputs[standalone.lower()] = digest((root / (standalone + ".lean")).read_text(encoding="utf8"))
    runs = []
    for name, pin in [("prbase", base), ("pr", head)]:
        r = json.loads((data / f"{name}-{part}.json").read_bytes())
        if pin not in r.get("version", r.get("lean", "")):
            raise ValueError("wrong binary")
        rows = r["cases"]
        if {n: item["source"] for n, item in rows.items()} != inputs:
            raise ValueError("unmatched input")
        for label, item in rows.items():
            log = item["stdout"] + item["stderr"]
            if item["status"] != int("error:" in log) or (item["status"] == 0 and log):
                raise ValueError(f"check diagnostics for {label}")
        runs.append(rows)
    return runs


checks = cases("checks", "Checks.lean", "Contract")
extra = cases("extra", "PR12703.lean", "Migration")
for table, prefix, expected in [(checks, "legacy-", 7), (extra, "old-", 6),
                                (extra, "slice-", 8), (extra, "array-", 6),
                                (extra, "control-", 4)]:
    group = [n for n in table[0] if n.startswith(prefix)]
    if len(group) != expected:
        raise ValueError(prefix)
    print(prefix, *[f"{sum(run[n]['status'] == 0 for n in group)}/{len(group)}" for run in table])
for before, after in [checks, extra]:
    for name in before:
        print(name, *["pass" if t[name]["status"] == 0 else "fail" for t in (before, after)])

"""Verify saved inputs, diagnostics and the independent repeat. Python 3.10+."""
from collections import Counter
import json
from pathlib import Path
import sys
from build import HERE, digest
from audit import saved, audit, ORIGINAL, FIXED
from rc import verify
from history import messages, OK, FAIL


def compare(a, b):
    def load(p):
        data = list(map(json.loads, p.read_bytes().splitlines()))
        for r in data[1:]:
            del r["seconds"]
        return data
    assert load(a) == load(b)


def main():
    base = HERE / "records"
    paths = set()
    for line in (HERE / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        value, rel = line.split("  ", 1)
        path = HERE / rel
        assert path.resolve().is_relative_to(HERE) and rel not in paths
        assert digest(path) == value, rel
        paths.add(rel)
    print("PASS", len(paths), "file hashes")
    saved()
    verify(base / "rc.jsonl", base / "build-rc.log")
    audit(base / "repeat.jsonl", base / "repeat-build.log", "27")
    assert (base / "build27.log").read_bytes() == (base / "repeat-build.log").read_bytes()
    compare(base / "run27.jsonl", base / "repeat.jsonl")
    print("PASS independent repeat, identical except wall times")
    apply = (base / "apply.log").read_text(encoding="utf-8").splitlines()
    assert [line.split()[0] for line in apply[:3]] == [
        ORIGINAL, FIXED, digest(HERE / "cases/Regression.lean")]
    assert apply[3].startswith("PASS git apply")
    for file in ["run26", "run27", "repeat", "rc"]:
        data = list(map(json.loads, (base / (file + ".jsonl")).read_bytes().splitlines()))
        rows = [row for row in data if "role" in row]
        for role in ["official", "stock", "fixed"]:
            hits = [r for r in rows if r["role"] == role]
            flags = "".join("+" if m["data"].startswith(OK) else "-"
                            for r in hits if r.get("case", r.get("file")) in
                            {"Reported", "cases/Reported.lean"} for m in messages(r)
                            if m["data"].startswith((OK, FAIL)))
            assert flags == ("++++++--+++++++-----" if role == "fixed" else "-"*20)
            print(file, role, dict(Counter(r["status"] for r in hits)), flags,
                  "wall seconds", round(sum(r["seconds"] for r in hits), 2))


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable Python assertions")
    main()

"""Additional checks against the v4.38.0-rc1 distribution and matching mathlib."""
import json
import os
from pathlib import Path
import subprocess
import sys

from build import HERE, digest, MODULE
from history import ENV, invoke, messages, FAIL, OK
from audit import ORIGINAL, FIXED

RC = '4b0b4e960f459d46bcc702df65fcda065cba602f'
MATH = '59eeb892afd065d2c2235b764388c2ea2f47e00b'
FILES = ["mathlib/Bounds.lean", "cases/Flip.lean", "cases/Reported.lean",
         "cases/Regression.lean", "cases/Collision.lean", "cases/ApiExpected.lean",
         "cases/AutoClose.lean", "cases/Macro.lean", "cases/Pending.lean"]


def run(root, build, source, output):
    libs = [source / ".lake/build/lib/lean"]
    libs.extend(sorted(source.glob(".lake/packages/*/.lake/build/lib/lean")))
    lean = root / "bin/lean"
    assert subprocess.check_output([lean, "--githash"], env=ENV, text=True).strip() == RC
    with output.open("x", encoding="utf-8") as f:
        for name in FILES:
            content = (HERE / name).read_bytes()
            for role in ("official", "stock", "fixed"):
                paths = libs[:] if name.startswith("mathlib/") else []
                if role == "official":
                    cmd = [lean, "-j1", "--json", "--stdin"]
                else:
                    folder = build / role
                    assert digest(folder / MODULE) == (FIXED if role == "fixed" else ORIGINAL)
                    cmd = [folder / "driver", root]
                    paths.insert(0, folder)
                row = invoke(cmd, content, dict(ENV, LEAN_PATH=os.pathsep.join(map(str,paths))))
                print(name, role, row["status"], flush=True)
                print(json.dumps(dict(file=name, role=role, lean=RC, mathlib=MATH,
                    executable=digest(cmd[0]), **row), ensure_ascii=False), file=f, flush=True)


def verify(path, trace):
    rows = list(map(json.loads, path.read_text(encoding="utf-8").splitlines()))
    records = {(r["file"],r["role"]):r for r in rows}
    assert len(records) == len(rows) == len(FILES)*3
    log = trace.read_text(encoding="utf-8")
    assert RC in log and digest(HERE / "TryThis.patch") in log and FIXED in log
    for name in FILES:
        for role in ("official", "stock", "fixed"):
            row = records[name, role]
            fixed = role == "fixed"
            assert row["lean"] == RC and row["mathlib"] == MATH
            assert row["sha256"] == digest(HERE / name) and not row["stderr"]
            if role != "official":
                assert f"{role} driver {row['executable']}" in log
            if role == "stock":
                assert row["stdout"] == records[name, "official"]["stdout"]
            assert row["status"] == int(not fixed and name in
                                        ["cases/Regression.lean", "cases/ApiExpected.lean"]), name
            texts = [m["data"] for m in messages(row)]
            if name.endswith("Bounds.lean"):
                hits = [t for t in texts if "rw [mem_upperBounds] at h" in t]
                assert len(hits) == 2 and hits[0].startswith(OK if fixed else FAIL)
                assert hits[1].startswith(OK) and "Real.instPreorder" in texts[-1]
                assert "Real.instLE" in texts[-1]
            elif name.endswith("Reported.lean"):
                assert "rw [Nat.add_zero] at h" in texts[0]
                assert texts[0].startswith(OK if fixed else FAIL)
            elif name.endswith("Flip.lean"):
                assert texts[0].startswith(OK if fixed else FAIL) and texts[1].startswith(OK)
            elif name.endswith("Macro.lean"):
                assert texts[0].startswith(FAIL)
            elif name.endswith(("Collision.lean", "Pending.lean")) and fixed:
                assert texts[0].startswith(OK) and "(expose_names; rw [rule_1] at h)" in texts[0]
            elif name.endswith("AutoClose.lean"):
                assert sum(t.startswith(OK) for t in texts) == (2 if fixed else 0)
            elif name.endswith(("Regression.lean", "ApiExpected.lean")):
                assert not texts if fixed else any("#guard_msgs" in t for t in texts)
    print("PASS v4.38.0-rc1 including mathlib", len(rows), "runs")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable Python assertions")
    if len(sys.argv) == 1:
        verify(HERE / "records/rc.jsonl", HERE / "records/build-rc.log")
    else:
        root, build, source, output = (Path(p).resolve() for p in sys.argv[1:])
        run(root, build, source, output)
        verify(output, output.parent / "build-rc.log")

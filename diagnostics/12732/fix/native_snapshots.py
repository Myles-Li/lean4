#!/usr/bin/env python3
"""Test the subset of native initialization calls replayed by --incr-load."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from snapshots import invoke, check, SOURCES, MODES, KEYS


MODULES = {
    "Provider": SOURCES["Provider"],
    "Bridge": "module\nimport Provider\n",
    "InnerMeta": "module\nmeta import Provider\n",
    "Marked": "module\nmeta import Provider\nmeta initialize pure ()\n",
    "Relay": "module\nmeta import Bridge\n",
    "Stop": "module\nmeta import InnerMeta\n",
}
# Test the runtime option alone. A successful load exits 0 and a lost option exits 1.
# The boolean is the outcome expected in a fresh batch process.
CASES = {
    "import Bridge": False,
    "import InnerMeta": True,
    "import Marked": True,
    "import Relay": True,
    "import Stop": False,
    "import all Bridge": True,
    "meta import Bridge": True,
    "import Provider": False,
}
TAIL = "set_option snapshot12732Run true\n#check Unit\n"


def run(root, lean, policy):
    records = {"policy": policy, "sources": MODULES, "tail": TAIL, "modules": [],
               "cases": []}
    for mod, source in MODULES.items():
        (root / (mod + ".lean")).write_text(source)
        c = mod + ".c"
        build = invoke(root, lean, ["-o", mod + ".olean", "-c", c, mod + ".lean"])
        if build["exit"] or build["messages"]:
            raise ValueError(build)
        calls = [line for line in (root / c).read_text().splitlines()
                 if "initialize_" in line and ("res =" in line or "LEAN_EXPORT" in line)]
        records["modules"].append({"name": mod, "initializers": calls, **build})
    args = ["-shared", "-fPIC", "-O1", "-DLEAN_EXPORTING",
            *(mod + ".c" for mod in MODULES), "-o", "libprobe.so"]
    link = subprocess.run([lean.with_name("leanc"), *args], cwd=root, text=True,
                          capture_output=True, timeout=120, env={**os.environ, "TMPDIR": str(root)})
    if link.returncode != 0:
        raise ValueError(link.stderr[:1600])
    records["link"] = {"args": args, "exit": link.returncode, "stderr": link.stderr}
    src = root / "Check.lean"
    for imp, batch_ok in CASES.items():
        for mode, opts in MODES.items():
            args = [*opts, "--load-dynlib=./libprobe.so"]
            header = "module\n" + imp + "\n"
            src.write_text(header + TAIL)
            fresh = invoke(root, lean, [*args, src.name])
            missing = check(fresh, header + TAIL)
            expected = batch_ok or (mode == "server" and policy == "baseline")
            if missing != ([] if expected else KEYS[1:]):
                raise ValueError(("fresh", imp, mode, expected, fresh))
            case = {"header": imp, "mode": mode, "batch_ok": batch_ok, "fresh": fresh, "loads": []}
            records["cases"].append(case)
            for kind, flag in [("header", "--incr-header-save"), ("full", "--incr-save")]:
                src.write_text(header)
                save = invoke(root, lean, [*args, flag + "=cache.snap", src.name])
                if save["exit"] or save["messages"] or not (root / "cache.snap").stat().st_size:
                    raise ValueError(("save", imp, mode, save))
                src.write_text(header + TAIL)
                load = invoke(root, lean, [*args, "--incr-load=cache.snap", src.name])
                check(load, header + TAIL)
                same = load["messages"] == fresh["messages"] and load["exit"] == fresh["exit"]
                case["loads"].append({"kind": kind, "save": save, "matches_fresh": same, **load})
                (root / "cache.snap").unlink()
                (root / "cache.snap.deps").unlink()
    return records


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--lean", type=Path, required=True)
    p.add_argument("--expect", choices=["baseline", "patched", "revised"], required=True)
    args = p.parse_args()
    lean = args.lean.resolve()
    with tempfile.TemporaryDirectory(prefix="native-12732-") as d:
        records = run(Path(d), lean, args.expect)
    for path in [lean, Path(__file__), Path(__file__).with_name("snapshots.py")]:
        records[path.name + "_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    comparisons = [(c["header"], c["mode"], r["kind"], r["matches_fresh"])
                   for c in records["cases"] for r in c["loads"]]
    bad = [c[:3] for c in comparisons if not c[3]]
    records.update(loads=len(comparisons), mismatches=bad)
    args.output.write_text(json.dumps(records, indent=2) + "\n")
    print(f"{len(comparisons)-len(bad)}/{len(comparisons)} reloads match fresh diagnostics and status")
    print(json.dumps(bad))
    if args.expect == "revised" and bad:
        raise SystemExit("Native replay discrepancy")


if __name__ == "__main__":
    main()

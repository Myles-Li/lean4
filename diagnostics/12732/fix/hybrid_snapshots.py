#!/usr/bin/env python3
"""Regress a missing native entry point when only the provider is precompiled."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from snapshots import invoke, check, MODES, KEYS
from native_snapshots import MODULES, TAIL

CASES = ["import InnerMeta", "import Relay", "meta import Bridge", "import all Bridge"]


def run(root, lean):
    data = {"sources": MODULES, "tail": TAIL, "builds": [], "cases": []}
    for name, contents in MODULES.items():
        (root / (name + ".lean")).write_text(contents)
        emit = ["-c", "Provider.c"] if name == "Provider" else []
        result = invoke(root, lean, ["-o", name + ".olean", *emit, name + ".lean"])
        if result["exit"] or result["messages"]:
            raise ValueError(result)
        data["builds"].append(result)
    data["link_args"] = ["-shared", "-fPIC", "-O1", "-DLEAN_EXPORTING", "Provider.c",
                         "-o", "libprovider.so"]
    subprocess.run([lean.with_name("leanc"), *data["link_args"]], cwd=root, check=True, timeout=90)
    src = root / "Check.lean"
    for imp in CASES:
        for mode, flags in MODES.items():
            args = [*flags, "--load-dynlib=./libprovider.so"]
            header = "module\n" + imp + "\n"
            src.write_text(header)
            save = invoke(root, lean, [*args, "--incr-header-save=check.snap", src.name])
            if save["exit"] or save["messages"]:
                raise ValueError(save)
            src.write_text(header + TAIL)
            fresh = invoke(root, lean, [*args, src.name])
            load = invoke(root, lean, [*args, "--incr-load=check.snap", src.name])
            (root / "check.snap").unlink()
            (root / "check.snap.deps").unlink()
            expected = [] if imp == "meta import Bridge" else KEYS[1:]
            actual = check(fresh, header + TAIL)
            check(load, header + TAIL)
            matches = fresh["messages"] == load["messages"] and fresh["exit"] == load["exit"]
            data["cases"].append({"header": imp, "mode": mode, "expected_missing": expected,
                                  "fresh": fresh, "save": save, "load": load,
                                  "ok": actual == expected and matches})
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--lean", type=Path, required=True)
    args = p.parse_args()
    with tempfile.TemporaryDirectory(prefix="hybrid-12732-") as tmp:
        data = run(Path(tmp), args.lean.resolve())
    data["script_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args.output.write_text(json.dumps(data, indent=2) + "\n")
    ok = sum(c["ok"] for c in data["cases"])
    print(f"{ok}/{len(data['cases'])} mixed native/interpreted cases matched")
    if ok != len(data["cases"]):
        raise SystemExit("Mixed replay discrepancy")

#!/usr/bin/env python3
"""Replay #12732 with the CLI incremental loader. Python 3.10+, Linux, no packages."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


SOURCES = {
    "Provider": """module
public import Lean.Data.Options
public meta import Lean.Data.Options
public meta register_option snapshot12732Meta : Bool := { defValue := false }
public register_option snapshot12732Run : Bool := { defValue := false }
""",
    "Bridge": "module\nimport Provider\n",
}
IMPORTS = {
    "hidden": "import Bridge",
    "direct": "import Provider",
    "meta": "meta import Bridge",
    "removed": "import Init",
}
# Identical starts allow the full snapshot to reuse the IO action while checking a new tail.
SAVED_BODY = """#eval IO.FS.writeFile "ran" "1"
#check Nat
#check Bool
#check String

"""
TAIL = """set_option snapshot12732Meta true
set_option snapshot12732Run true
#check Unit
"""
KEYS = ["snapshot12732Meta", "snapshot12732Run"]
MODES = {"batch": [], "server": ["-DElab.inServer=true"]}
PLAN = {
    "hidden": ["hidden", "moved", "direct", "meta", "switch"],
    "direct": ["direct", "hidden", "meta", "removed", "switch"],
    "meta": ["meta", "hidden", "direct", "switch"],
}


def text(header, tail=False, moved=False):
    return (("-- moved\n" if moved else "") + "module\n" + IMPORTS[header] +
            "\nmeta import Init.System.IO\n\n" + SAVED_BODY + (TAIL if tail else ""))


def invoke(root, exe, args):
    p = subprocess.run([str(exe), "-j2", "--json", *args], cwd=root,
                       env={**os.environ, "LEAN_PATH": str(root), "LEAN_NUM_THREADS": "2",
                            "LEAN_IMPORT_WORKERS": "2"},
                       capture_output=True, text=True, timeout=90)
    if p.returncode not in (0, 1) or p.stderr:
        raise RuntimeError((args, p.returncode, p.stdout[:1600], p.stderr[:1600]))
    return {"args": ["-j2", "--json", *args], "exit": p.returncode,
            "messages": [json.loads(line) for line in p.stdout.splitlines()]}


def check(cmd, body, saving=False):
    info = [(n, line[7:] + " : Type") for n, line in enumerate(body.splitlines(), 1)
            if line.startswith("#check ")]
    actual = []
    missing = []
    for m in cmd["messages"]:
        if m["fileName"] != "Check.lean" or m["pos"]["column"] != 0:
            raise ValueError(cmd)
        line = m["pos"]["line"]
        if m["severity"] == "information":
            actual.append((line, m["data"]))
        elif m["severity"] == "error" and not saving:
            key = body.splitlines()[line - 1].split(" ")[1]
            if key not in KEYS or m["data"] != f"Unknown option `{key}`" or key in missing:
                raise ValueError(cmd)
            missing.append(key)
        else:
            raise ValueError(cmd)
    if sorted(info) != sorted(actual) or cmd["exit"] != int(bool(missing)):
        raise ValueError(cmd)
    return [key for key in KEYS if key in missing]


def run_suite(root, compiler, driver, policy):
    records = {"sources": SOURCES, "provider_builds": [], "fresh": [], "cases": []}
    for mod, source in SOURCES.items():
        (root / (mod + ".lean")).write_text(source)
        build = invoke(root, compiler, ["-o", mod + ".olean", mod + ".lean"])
        if build["exit"] or build["messages"]:
            raise ValueError(build)
        records["provider_builds"].append(build)

    source, marker = root / "Check.lean", root / "ran"
    snap, deps = root / "cache.snap", root / "cache.snap.deps"

    def probe(mode, body, extra=(), saving=False):
        source.write_text(body)
        marker.write_text("")
        result = invoke(root, driver, [*MODES[mode], *extra, source.name])
        result["missing"] = check(result, body, saving)
        result["ran"] = marker.read_text() == "1"
        return result

    fresh = {}
    for mode in MODES:
        for name in IMPORTS:
            for moved in ([False, True] if name == "hidden" else [False]):
                body = text(name, tail=True, moved=moved)
                result = probe(mode, body)
                expected = {"hidden": KEYS, "direct": KEYS[1:], "meta": [], "removed": KEYS}[name]
                if mode == "server" and policy == "baseline" and name != "removed":
                    expected = []
                if not result["ran"] or result["missing"] != expected:
                    raise ValueError(("fresh", mode, name, expected, result))
                fresh[mode, name, moved] = len(records["fresh"])
                records["fresh"].append({"mode": mode, "header": name, "moved": moved,
                                         "source": body, **result})

    for kind, flag in [("header", "--incr-header-save"), ("full", "--incr-save")]:
        for mode in MODES:
            for old, transitions in PLAN.items():
                if kind == "full" and old != "hidden":
                    continue
                saved = probe(mode, text(old), [f"{flag}={snap.name}"], saving=True)
                if not saved["ran"] or not snap.stat().st_size or not json.loads(deps.read_text()):
                    raise ValueError(("save", mode, old, saved))
                group = {"kind": kind, "mode": mode, "old": old, "source": text(old),
                         "save": saved, "bytes": snap.stat().st_size, "loads": []}
                records["cases"].append(group)
                for transition in transitions:
                    moved = transition == "moved"
                    new = old if transition in ("moved", "switch") else transition
                    new_mode = mode
                    if transition == "switch":
                        new_mode = "server" if mode == "batch" else "batch"
                    index = fresh[new_mode, new, moved]
                    target = records["fresh"][index]
                    try:
                        result = probe(new_mode, target["source"], [f"--incr-load={snap.name}"])
                    except Exception as e:
                        raise RuntimeError(("load", kind, mode, old, transition)) from e
                    same = (result["messages"] == target["messages"] and
                            result["exit"] == target["exit"])
                    expected_reuse = kind == "full" and transition == old
                    if result["ran"] == expected_reuse and (transition != "switch" or policy == "patched"):
                        raise ValueError(("unexpected command reuse", kind, mode, old, transition, result))
                    group["loads"].append({"transition": transition, "fresh_index": index,
                                           "matches_fresh": same, **result})
                snap.unlink()
                deps.unlink()
    return records


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--expect", choices=["baseline", "patched", "pilot"], required=True)
    p.add_argument("--lean", type=Path, default=shutil.which("lean"))
    p.add_argument("--driver", type=Path, help="Optional developer-only pilot executable")
    args = p.parse_args()
    compiler = args.lean.resolve()
    driver = (args.driver or compiler).resolve()
    with tempfile.TemporaryDirectory(prefix="snapshot-12732-") as d:
        records = run_suite(Path(d), compiler, driver, args.expect)
    records["compiler"] = subprocess.check_output([compiler, "--version"], text=True).strip()
    records["policy"] = args.expect
    records["custom_driver"] = compiler != driver
    digest = hashlib.sha256()
    with driver.open("rb") as exe:
        for block in iter(lambda: exe.read(1048576), b""):
            digest.update(block)
    records["driver_sha256"] = digest.hexdigest()
    records["script_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    mismatches = []
    total = 0
    for group in records["cases"]:
        for row in group["loads"]:
            total += 1
            if not row["matches_fresh"]:
                mismatches.append([group["kind"], group["mode"], group["old"], row["transition"]])
    records["mismatches"] = mismatches
    records["loads"] = total
    args.output.write_text(json.dumps(records, indent=2) + "\n")
    print(f"{total-len(mismatches)}/{total} reloads match fresh diagnostics and status")
    print(json.dumps(mismatches))
    if args.expect == "patched" and mismatches:
        raise SystemExit("Snapshot discrepancies remain")


if __name__ == "__main__":
    main()

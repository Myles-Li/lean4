#!/usr/bin/env python3
"""Hold the source header fixed while switching Lean --setup on disk."""

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from snapshots import KEYS, SAVED_BODY, SOURCES, TAIL, check, invoke


PREFACE = "import Bridge\n\n" + SAVED_BODY
BODY = PREFACE + TAIL + "#check snapshot12732Meta\n"
INIT = {"module": "Init", "isMeta": False, "isExported": True, "importAll": False}
BASE = [INIT, {**INIT, "isMeta": True}]
BRIDGE = {**INIT, "module": "Bridge"}
SETUP = {"name": "Check", "isModule": True, "options": {"Elab.inServer": True},
         "importArts": {}, "dynlibs": [], "plugins": []}
DIRECT = {**SETUP, "imports": BASE + [{**INIT, "module": "Provider"}]}
CONFIG = {
    "hidden": SETUP,
    "same": {**SETUP, "imports": BASE + [BRIDGE]},
    "direct": DIRECT,
    "meta": {**SETUP, "imports": BASE + [{**BRIDGE, "isMeta": True}]},
    "removed": {**SETUP, "imports": BASE},
    "batch": {**DIRECT, "options": {"Elab.inServer": False}},
    "legacy": {**SETUP, "isModule": False},
    "absent": None,
}
PLAN = {
    "hidden": ["hidden", "same", "direct", "meta", "legacy"],
    "direct": ["direct", "hidden", "meta", "removed", "batch", "absent"],
    "meta": ["meta", "direct", "hidden"],
    "batch": ["batch", "direct"],
    "legacy": ["hidden", "legacy", "absent"],
    "absent": ["direct"],
}


def run(root, lean, policy):
    records = {"sources": SOURCES, "setup": CONFIG, "saved": PREFACE, "loaded": BODY,
               "provider_builds": [], "fresh": {}, "cases": []}
    for mod, source in SOURCES.items():
        (root / (mod + ".lean")).write_text(source)
        build = invoke(root, lean, ["-o", mod + ".olean", mod + ".lean"])
        if build["exit"] or build["messages"]:
            raise ValueError(build)
        records["provider_builds"].append(build)

    def probe(name, extra=(), save=False):
        args = []
        if name in ("batch", "absent"):
            # The batch setup explicitly overrides this value.
            args.append("-DElab.inServer=true")
        if CONFIG[name] is not None:
            (root / "check.setup.json").write_text(json.dumps(CONFIG[name]))
            args.append("--setup=check.setup.json")
        marker = root / "ran"
        marker.write_text("")
        (root / "Check.lean").write_text(PREFACE if save else BODY)
        cmd = invoke(root, lean, [*args, *extra, "Check.lean"])
        cmd["ran"] = marker.read_text() == "1"
        if save:
            check(cmd, PREFACE, saving=True)
            return cmd
        last_line = len(BODY.splitlines())
        other = [m for m in cmd["messages"] if m["pos"]["line"] != last_line]
        last, = [m for m in cmd["messages"] if m["pos"]["line"] == last_line]
        visible = last["severity"] == "information"
        expected = ("snapshot12732Meta : Lean.Option Bool" if visible else
                    "Unknown identifier `snapshot12732Meta`")
        if last["data"] != expected or last["severity"] not in ("information", "error"):
            raise ValueError(cmd)
        errors = any(m["severity"] == "error" for m in other)
        if cmd["exit"] != int(errors or not visible):
            raise ValueError(cmd)
        cmd["missing"] = check({"messages": other, "exit": int(errors)}, PREFACE + TAIL)
        cmd["name_visible"] = visible
        return cmd

    for name in CONFIG:
        cmd = probe(name)
        expected = {"batch": KEYS[1:], "removed": KEYS}
        if policy == "patched":
            expected.update(hidden=KEYS, same=KEYS, direct=KEYS[1:])
        if (not cmd["ran"] or cmd["missing"] != expected.get(name, []) or
                cmd["name_visible"] != (name in ("direct", "batch", "legacy", "absent"))):
            raise ValueError(("fresh", name, cmd))
        records["fresh"][name] = cmd

    for kind, flag in [("header", "--incr-header-save"), ("full", "--incr-save")]:
        for old, targets in PLAN.items():
            save = probe(old, [flag + "=check.snap"], save=True)
            if not save["ran"] or not (root / "check.snap").stat().st_size:
                raise ValueError(("save", kind, old, save))
            group = {"kind": kind, "old": old, "save": save, "loads": []}
            records["cases"].append(group)
            for new in targets:
                load = probe(new, ["--incr-load=check.snap"])
                fresh = records["fresh"][new]
                same = load["messages"] == fresh["messages"] and load["exit"] == fresh["exit"]
                reuse = kind == "full" and (old == new or (old, new) in
                                             [("hidden", "same"), ("legacy", "absent")])
                group["loads"].append({"new": new, "matches_fresh": same,
                                       "expected_reuse": reuse, **load})
            (root / "check.snap").unlink()
            (root / "check.snap.deps").unlink()
    return records


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--lean", type=Path, required=True)
    p.add_argument("--expect", choices=["baseline", "patched"], required=True)
    args = p.parse_args()
    lean = args.lean.resolve()
    with tempfile.TemporaryDirectory(prefix="setup-12732-") as d:
        records = run(Path(d), lean, args.expect)
    records["policy"] = args.expect
    for path in [lean, Path(__file__), Path(__file__).with_name("snapshots.py")]:
        records[path.name + "_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    cases = [(g["kind"], g["old"], r["new"], r)
             for g in records["cases"] for r in g["loads"]]
    bad = [c[:3] for c in cases if not c[3]["matches_fresh"]]
    markers = [c[:3] for c in cases if c[3]["ran"] == c[3]["expected_reuse"]]
    records.update(loads=len(cases), mismatches=bad, unexpected_command_reuse=markers)
    args.output.write_text(json.dumps(records, indent=2) + "\n")
    print(f"{len(cases)-len(bad)}/{len(cases)} reloads match fresh diagnostics and status")
    print(f"{len(cases)-len(markers)}/{len(cases)} reloads match expected command reuse")
    print(json.dumps(bad))
    if args.expect == "patched" and (bad or markers):
        raise SystemExit("Setup discrepancies remain")


if __name__ == "__main__":
    main()

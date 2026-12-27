#!/usr/bin/env python3
"""Recompute snapshot agreement and regressions from the archived CLI messages, offline."""

import argparse
import hashlib
import json
from pathlib import Path

SUITES = ["snapshots", "setup-snapshots", "native-snapshots"]
BUILDS = ["base", "trial", "patched"]
SIZES = [38, 40, 32]
EXPECTED_MISMATCHES = {"base": [9, 26, 6], "trial": [0, 0, 12], "patched": [0, 0, 0]}
EXPECTED_MARKERS = {"base": [2, 13, 0], "trial": [0, 0, 0], "patched": [0, 0, 0]}
NATIVE_LOSSES = {"import InnerMeta", "import Relay", "import all Bridge"}


def require(ok, context):
    if not ok:
        raise ValueError(context)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def outcome(entry):
    err = [m for m in entry["messages"] if m["severity"] == "error"]
    require(entry["exit"] == int(bool(err)), ("wrong exit status", entry))
    require(any(m["data"] == "Unit : Type" and m["severity"] == "information"
                for m in entry["messages"]), ("missing sentinel", entry))
    return entry["exit"], entry["messages"]


def pairs(suite, d):
    for g in d["cases"]:
        for r in g["loads"]:
            if suite == 0:
                key = g["kind"], g["mode"], g["old"], r["transition"]
                save = g["save"]
                new = r["transition"]
                target = d["fresh"][r["fresh_index"]]
                mode = g["mode"]
                if new == "switch":
                    mode = "server" if mode == "batch" else "batch"
                header = g["old"] if new in ("moved", "switch") else new
                require((target["mode"], target["header"], target["moved"]) ==
                        (mode, header, new == "moved"), key)
                reuse = g["kind"] == "full" and new == g["old"]
            elif suite == 1:
                key = g["kind"], g["old"], r["new"]
                save = g["save"]
                target = d["fresh"][r["new"]]
                same = g["old"] == r["new"] or key[1:] in [("hidden", "same"), ("legacy", "absent")]
                reuse = g["kind"] == "full" and same
                require(reuse == r["expected_reuse"], key)
            else:
                key = g["header"], g["mode"], r["kind"]
                save, target, reuse = r["save"], g["fresh"], None
                require("--load-dynlib=./libprobe.so" in r["args"], key)
            require(save["exit"] == 0 and any(x.startswith("--incr-") and "save=" in x
                    for x in save["args"]), key)
            require(any(x.startswith("--incr-load=") for x in r["args"]), key)
            require([x for x in r["args"] if not x.startswith("--incr-load=")] ==
                    target["args"], ("fresh and load CLI flags differ", key))
            yield key, target, r, reuse


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", nargs="?", default=Path(__file__).parent, type=Path)
    p.add_argument("--trial-only", action="store_true", help="Check the two earlier builds only")
    args = p.parse_args()
    builds = BUILDS[:2] if args.trial_only else BUILDS
    results, hashes = {}, {}
    all_pairs = {}
    for i, suite in enumerate(SUITES):
        ref = None
        for version in builds:
            path = args.folder / f"{suite}-{version}.json"
            hashes[path.name] = digest(path)
            data = json.loads(path.read_text())
            script = Path(__file__).with_name(suite.replace("-", "_") + ".py")
            expected_hash = data.get("script_sha256") or data[script.name + "_sha256"]
            require(digest(script) == expected_hash, ("script changed", script))
            if i:
                require(digest(script.with_name("snapshots.py")) == data["snapshots.py_sha256"], path)
            entries, bad, reuse_bad = {}, [], []
            for key, target, row, reuse in pairs(i, data):
                require(key not in entries, ("duplicate", key))
                fresh, loaded = outcome(target), outcome(row)
                entries[key] = fresh, loaded
                if fresh != loaded:
                    bad.append(list(key))
                require(row["matches_fresh"] == (loaded == fresh), ("agreement flag", key))
                if reuse is not None and row["ran"] == reuse:
                    reuse_bad.append(list(key))
            require(len(entries) == data["loads"] == SIZES[i], path)
            require(bad == data["mismatches"] and len(bad) == EXPECTED_MISMATCHES[version][i], path)
            require(len(reuse_bad) == EXPECTED_MARKERS[version][i], path)
            if i == 1:
                require(reuse_bad == data["unexpected_command_reuse"], path)
            if i == 2:
                modes = {"base": ["batch"], "trial": ["batch", "server"], "patched": []}[version]
                predicted = {(imp, mode, kind) for imp in NATIVE_LOSSES for mode in modes
                             for kind in ("header", "full")}
                require(set(map(tuple, bad)) == predicted, ("unexpected native failure", path))
            current = (data["sources"], data.get("setup"), set(entries))
            if ref is None:
                ref = current
            require(ref == current, ("different inputs", path))
            all_pairs[i, version] = entries
            results[path.stem] = {"loads": len(entries), "matches": len(entries)-len(bad),
                                  "marker_mismatches": len(reuse_bad)}
        if "patched" in builds:
            for key, (fresh, loaded) in all_pairs[i, "patched"].items():
                require(fresh == all_pairs[i, "trial"][key][0], ("changed fresh result", key))
                require(fresh == loaded, ("remaining replay error", key))
    regressions = []
    for key, (fresh, loaded) in all_pairs[2, "trial"].items():
        if key[1] != "server" or key[0] not in NATIVE_LOSSES:
            continue
        base_fresh, base_load = all_pairs[2, "base"][key]
        require(base_load == base_fresh == fresh and fresh[0] == 0 and loaded[0] == 1, key)
        require(any(m["data"] == "Unknown option `snapshot12732Run`" for m in loaded[1]), key)
        regressions.append(key)
    require(len(regressions) == 6, regressions)
    print(json.dumps({"recomputed": results, "new_trial_false_rejections": regressions,
                      "sha256": hashes}, indent=2))


if __name__ == "__main__":
    main()

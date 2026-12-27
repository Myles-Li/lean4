#!/usr/bin/env python3
"""Offline companion to snapshot_check.py for three separately reported controls."""

import argparse
from hashlib import sha256
import json
from pathlib import Path


UPSTREAM = {
    "incr_header_positions": "990ddbe6004554bd9990fb5918b795c1dcd0f8c26a30ba9daef39c38646a1d7a",
    "incr_header_mismatch": "429e8d3c1fd344e96ac273a06316ab115222da29216303737c7708238fb85d66",
    "incr_cli_snapshot": "45a78c666318546e0c48d32f102103e75dccd243b517cf7d778e3b72f618328c",
}
# The archived 40-byte installation prefixes gave these lengths. Other build paths
# can change them. Each tuple lists base bytes, final bytes, sidecar bytes, imports,
# base replay entries and final replay entries, first for batch and then for server.
SIZE_OBSERVATIONS = {
    "import Init": [(14478237, 14478237, 187849, 690, 1, 1),
                    (14639837, 14639837, 259363, 690, 1, 1)],
    "import Lean": [(26811789, 26812925, 571327, 2407, 5, 38),
                    (28656421, 28657325, 980148, 2707, 14, 47)],
    "import InnerMeta": [(14485381, 14485389, 187986, 691, 1, 2),
                         (14748133, 14749045, 266261, 727, 2, 3)],
    "import Relay": [(14485349, 14485357, 187978, 691, 1, 2),
                     (14749637, 14750549, 266370, 728, 2, 3)],
    "import Marked": [(14490965, 14490965, 187980, 691, 2, 2),
                      (14748141, 14749045, 266249, 727, 3, 3)],
    "import all Bridge": [(14866749, 14867949, 198118, 727, 2, 3),
                          (15007853, 15009053, 273524, 727, 2, 3)],
}
MODES = ("batch", "server")
HYBRID = ("import InnerMeta", "import Relay", "meta import Bridge", "import all Bridge")


def require(ok, where):
    if not ok:
        raise ValueError(where)


def keyed(data, headers):
    rows = {(row["header"], row["mode"]): row for row in data["cases"]}
    require(len(data["cases"]) == len(rows) and
            set(rows) == {(h, m) for h in headers for m in MODES}, "case identity or count")
    return rows


def script_hash(data, name):
    expected = sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    require(expected == data["script_sha256"], ("script digest", name))


def hybrid(data):
    script_hash(data, "hybrid_snapshots.py")
    modules = ["Provider", "Bridge", "InnerMeta", "Marked", "Relay", "Stop"]
    require(set(data["sources"]) == set(modules), "hybrid source inventory")
    require(data["tail"] == "set_option snapshot12732Run true\n#check Unit\n", "hybrid tail")
    for name, build in zip(modules, data["builds"], strict=True):
        extra = ["-c", "Provider.c"] if name == "Provider" else []
        expected = ["-j2", "--json", "-o", name + ".olean", *extra, name + ".lean"]
        require(build == {"args": expected, "exit": 0, "messages": []}, name)
    require(data["link_args"] == ["-shared", "-fPIC", "-O1", "-DLEAN_EXPORTING",
                                  "Provider.c", "-o", "libprovider.so"], "hybrid linker inputs")
    rows = keyed(data, HYBRID)
    accepted = 0
    for (header, mode), row in rows.items():
        key = header, mode
        flags = ["-DElab.inServer=true"] if mode == "server" else []
        args = ["-j2", "--json", *flags, "--load-dynlib=./libprovider.so"]
        save = [*args, "--incr-header-save=check.snap", "Check.lean"]
        require(row["save"] == {"args": save, "exit": 0, "messages": []}, key)
        ok = header == "meta import Bridge"
        accepted += int(ok)
        require(row["expected_missing"] == ([] if ok else ["snapshot12732Run"]), key)
        expected = [("information", "Unit : Type", 4)]
        if not ok:
            expected.insert(0, ("error", "Unknown option `snapshot12732Run`", 3))
        for phase, opt in [("fresh", []), ("load", ["--incr-load=check.snap"])]:
            probe = row[phase]
            require(probe["args"] == [*args, *opt, "Check.lean"] and
                    probe["exit"] == int(not ok), (key, phase))
            actual = [(m["severity"], m["data"], m["pos"]["line"]) for m in probe["messages"]]
            require(actual == expected and all(m["fileName"] == "Check.lean" and
                    m["pos"]["column"] == 0 for m in probe["messages"]), (key, phase))
        require(row["fresh"]["messages"] == row["load"]["messages"] and row["ok"] is True, key)
    return {"passed": len(rows), "accepted": accepted, "rejected": len(rows) - accepted}


def sizes(base, final, sources):
    for data in [base, final]:
        script_hash(data, "snapshot_sizes.py")
        require(data["sources"] == sources and data["reader"] == base["reader"], "reader inputs")
    a = keyed(base, SIZE_OBSERVATIONS)
    b = keyed(final, SIZE_OBSERVATIONS)
    comparisons = []
    for key, old in a.items():
        new = b[key]
        header, mode = key
        observed = (old["bytes"], new["bytes"], old["deps_bytes"], old["imports"],
                    old["count"], new["count"])
        require(observed == SIZE_OBSERVATIONS[header][MODES.index(mode)], key)
        require((old["deps_bytes"], old["imports"]) == (new["deps_bytes"], new["imports"]), key)
        for row in [old, new]:
            require(row["count"] == len(row["modules"]) == len(set(row["modules"])), key)
        extra = set(new["modules"]) - set(old["modules"])
        require([m for m in new["modules"] if m not in extra] == old["modules"], key)
        if header != "import Lean":
            expected = set() if old["count"] == new["count"] else {header.split()[-1]}
            require(extra == expected, (key, extra))
        comparisons.append({"header": header, "mode": mode, "bytes": [old["bytes"], new["bytes"]],
                            "delta_bytes": new["bytes"] - old["bytes"],
                            "entries": [old["count"], new["count"]], "imports": old["imports"],
                            "deps_bytes_both": old["deps_bytes"]})
    return {"pairs": len(comparisons), "max_delta_bytes": max(c["delta_bytes"] for c in comparisons),
            "results": comparisons}


def upstream(rows):
    require(len(rows) == len(UPSTREAM), "upstream count")
    hashes = {r["name"]: r["source_sha256"] for r in rows}
    require(hashes == UPSTREAM, "upstream test identities")
    for row in rows:
        require((row["exit"], row["stdout"], row["stderr"]) == (0, "", ""), row["name"])
    return {"passed": len(rows), "tests": list(hashes)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", nargs="?", type=Path, default=Path(__file__).parent)
    args = p.parse_args()
    hashes = {}

    def read(name):
        raw = (args.folder / name).read_bytes()
        hashes[name] = sha256(raw).hexdigest()
        return json.loads(raw)

    mixed = read("hybrid-snapshots-patched.json")
    report = {
        "hybrid": hybrid(mixed),
        "header_storage": sizes(read("snapshot-sizes-equal-base.json"),
                                read("snapshot-sizes-equal-patched.json"), mixed["sources"]),
        "upstream": {v: upstream(read(f"snapshot-upstream-{v}.json")) for v in ["base", "patched"]},
        "sha256": hashes,
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

"""Compare pinned Batteries archives and their Lean versions. No build or checkout."""
# SPDX-License-Identifier: MIT
import argparse
import csv
from hashlib import sha256
from pathlib import Path
import tarfile

from audit_migration import HERE, LEMMAS, SCAN, SOURCES, require
from scan_terms import PATTERN

MAIN = SOURCES["batteries"]["commit"]
BUMP = "eeea0b81360cb5a05ee32301845ca71d0144fe0b"
PINS = ("leanprover/lean4:v4.38.0-rc2", "leanprover/lean4:nightly-2026-12-26")
TARGETS = {
    LEMMAS: "1a4e38a8f5cedb05b52570c29f03436dc3e97d306a03876ee875aa1e57955166",
    SCAN: "b64b27c8ea6f1b43ba1a6e5b41b16016bc2139c8ba198d386f04f85d1a85f341",
}
CHANGED = {
    "Batteries/Data/Bool.lean", "Batteries/Data/Char/AsciiCasing.lean",
    "Batteries/Data/Fin/Coding.lean", "Batteries/Data/Float/Bits.lean",
    "Batteries/Data/Float/Elementary.lean", "Batteries/Data/Nat/Lemmas.lean",
    "BatteriesTest/def_wanted_transparent.lean", "lean-toolchain",
}


def inventory():
    with (HERE / "archive-check.tsv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    require(len(rows) == len({r["sha256"] for r in rows}) == 12, "archive count")
    for row in rows:
        script = (HERE.parent.parent / "build" / row["runner"]).read_text(encoding="utf-8")
        require(row["sha256"] in script, "missing digest for " + row["archive"])
    print("12 distinct SHA-256 values found in the corresponding build scripts.")
    return {r["commit_or_version"]: r for r in rows}


def read(folder, row):
    rev = row["commit_or_version"]
    path = folder / (rev + ".tar.gz")
    require(path.name == row["archive"] and path.stat().st_size == int(row["bytes"]), path)
    require(sha256(path.read_bytes()).hexdigest() == row["sha256"], path)
    data = {}
    with tarfile.open(path) as archive:
        require(archive.pax_headers["comment"] == rev, "tar commit")
        for entry in archive:
            prefix, _, name = entry.name.partition("/")
            require(prefix == "batteries-" + rev and name not in data, entry.name)
            if entry.isfile():
                data[name] = archive.extractfile(entry).read()
    require(len(data) == 325, "regular file count")
    print(rev, len(data), "regular files", data["lean-toolchain"].decode().strip())
    return data


def compare(folder, rows):
    a, b = (read(folder, rows[k]) for k in (MAIN, BUMP))
    require(a.keys() == b.keys(), "different regular-file names")
    require({p for p in a if a[p] != b[p]} == CHANGED, "unexpected changes")
    require(tuple(t["lean-toolchain"].decode().strip() for t in (a, b)) == PINS, "toolchain")
    print("Changed files:", *sorted(CHANGED), sep="\n  ")
    for path, digest in TARGETS.items():
        require(sha256(b[path]).hexdigest() == digest, path)
        print("Identical", digest, path)
    count = 0
    for path, data in b.items():
        if path.endswith(".lean") and path.startswith(("Batteries/", "BatteriesTest/")):
            count += 1
            for line in data.decode().splitlines():
                require(PATTERN.search(line) is None, "new search hit at " + path)
    print(count, "Lean files in bump Batteries/ and BatteriesTest/, zero literal scan hits")


def compare_lean(nightly, stock):
    for path in ("Array/Basic", "Array/Lemmas", "List/Basic", "List/TakeDrop"):
        key = Path("Init/Data") / (path + ".lean")
        raw = (nightly / key).read_bytes()
        require(raw == (stock / key).read_bytes(), key)
        print("Identical", sha256(raw).hexdigest(), key.as_posix())


def lineage(rows):
    from check_sources import api
    repo = SOURCES["batteries"]["repo"]
    obj = api(repo, "commits/" + BUMP)
    require(obj["parents"][1]["sha"] == MAIN, "merge second parent")
    for name, owner, first, last, ahead in [
        ("Batteries", repo, MAIN, BUMP, 15),
        ("Lean", "leanprover/lean4", "7ce91483473c10498e939add51e96b26f0008bbb",
         "10a199ed5bdc1a997d2c8f9775cda8db49d1159e", 23),
    ]:
        diff = api(owner, f"compare/{first}...{last}")
        require((diff["merge_base_commit"]["sha"], diff["ahead_by"], diff["behind_by"])
                == (first, ahead, 0), name)
        if name == "Batteries":
            require({f["filename"] for f in diff["files"]} == CHANGED, "GitHub changed paths")
        else:
            require({rows[x]["archive"] for x in (first, last)} == {"latest.tar.zst", "src.tar.gz"},
                    "Lean archives")
        print(name, first, "to", last, ahead, "commits ahead, 0 behind")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="read the two December Batteries tarballs")
    parser.add_argument("--lean-sources", nargs=2, type=Path, metavar=("NIGHTLY_SRC", "STOCK_SRC"),
                        help="compare four files below the two roots containing Init/")
    parser.add_argument("--lineage", action="store_true", help="compare fixed commits via GitHub HTTPS")
    args = parser.parse_args()
    rows = inventory()
    if args.archives:
        compare(args.archives, rows)
    if args.lean_sources:
        compare_lean(*args.lean_sources)
    if args.lineage:
        lineage(rows)


if __name__ == "__main__":
    main()

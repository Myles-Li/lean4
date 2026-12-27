"""Offline checks for local Batteries migrations, independent of the Lean runner."""
# SPDX-License-Identifier: MIT
import argparse
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import tarfile

HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / "snapshot.json").read_bytes())["sources"]
OLD, NEW = (SOURCES[k] for k in ("batteries_march", "batteries_for_draft"))
TOOLS = {"prbase": SOURCES["march"]["commit"], "pr": SOURCES["draft_12703"]["commit"]}
TARS = ("c68f0005171fff30b77339187ca1f11b0f0811dd657aed32a0437017e595c7e1",
        "ce199f87839da588d4c8922f1ef83851f6ebebd9995790c9dbe9a5e0d2fbb2a5")
LEMMAS, SCAN = ("Batteries/Data/Array/" + n + ".lean" for n in ("Lemmas", "Scan"))
PINS = ("leanprover/lean4:nightly-2026-03-05", "leanprover/lean4-pr-releases:pr-release-12703-035baff")
DIGESTS = {
    LEMMAS: ("50d7401ad66b9563666b764fa5ea7093794c9eaf329a9cae6b7e97154d52d67d",
             "0e9974b2ede0c2aafdc2e8292145af7bd673ac50674a3727c964dfee76ab4d0b"),
    SCAN: ("5a627873d97aa788d64dbd8dc7175c014ada708326725415e2c95d053043f2cf",
           "a81fa117c8d5902ffe724a7274ef77b4190fe52339e8df7adce3a322406b8c2b"),
}
# The final field is an additional metadata change, recorded separately.
EDITS = {"original": (0, 0, 0), "name": (1, 0, 0), "scan": (0, 1, 0), "migrated": (1, 1, 1)}


def require(ok, where):
    if not ok:
        raise ValueError(where)


def tree(folder, idx, src):
    rev = src["commit"]
    path = folder / (rev + ".tar.gz")
    require(sha256(path.read_bytes()).hexdigest() == TARS[idx], path.name)
    entries = {}
    with tarfile.open(path, "r:gz") as archive:
        for entry in archive:
            prefix, _, name = entry.name.partition("/")
            require(prefix == "batteries-" + rev and name not in entries, entry.name)
            data = archive.extractfile(entry).read() if entry.isfile() else b""
            entries[name] = (entry.type, entry.mode, entry.linkname, data)
    for f in src["files"]:
        key = f["path"]
        raw = entries[key][-1]
        require(sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == f["blob"], key)
        if key in DIGESTS:
            require(sha256(raw).hexdigest() == DIGESTS[key][idx], key)
    return entries


def compare(folder):
    a, b = tree(folder, 0, OLD), tree(folder, 1, NEW)
    require(a.keys() == b.keys(), "archive paths")
    require(all(a[k][:-1] == b[k][:-1] for k in a), "entry type, mode, link")
    changed = {k for k in a if a[k] != b[k]}
    require(changed == {LEMMAS, SCAN, "lean-toolchain"}, changed)
    lines = a[LEMMAS][-1].splitlines(keepends=True)
    require(lines[43].startswith(b"theorem toList_drop "), "declaration")
    require(b"".join(lines[:43] + lines[47:]) == b[LEMMAS][-1], "deletion at 44-47")
    lines = a[SCAN][-1].splitlines(keepends=True)
    for pos in (90, 98):
        line = lines[pos - 1]
        require(line.startswith(b"  simp_all only [") and line.endswith(b"]\n"), pos)
        lines[pos - 1] = line[:-2] + b",\n    List.extract_eq_take_drop]\n"
    require(b"".join(lines) == b[SCAN][-1], "scan hints at 90 and 98")
    require([d["lean-toolchain"][-1].decode().strip() for d in (a, b)] == list(PINS), "pin files")
    print(f"Checked {len(a)} archive entries, three changes including lean-toolchain")
    print("Lemmas.lean deleted lines 44-47, Scan.lean added hints at original lines 90 and 98")


def expected(tool, remove, hints):
    if tool == "prbase" and remove:
        line = 294 if hints else 292
        return [f"{SCAN}:{line}:9: Unknown constant `toList_drop`"]
    if tool == "pr" and not remove:
        return [f"{LEMMAS}:44:8: `Array.toList_drop` has already been declared"]
    if tool == "pr" and not hints:
        return [f"{SCAN}:{i}:2: `grind` failed" for i in (91, 99)]
    return []


def check(folder, tool, label):
    remove, hints, pin = EDITS[label]
    base = folder / f"hist-{tool}-{label}"
    read = lambda name: (base / name).read_text(encoding="utf-8").splitlines()
    version = read("version.txt")
    require(len(version) == 5 and version[0].startswith("Lean (version "), base.name)
    require(version[0].endswith(f"x86_64-unknown-linux-gnu, commit {TOOLS[tool]}, Release)"), base.name)
    require(version[1].startswith("Lake version ") and version[2] == PINS[pin], base.name)
    require(version[3:] == [f"{DIGESTS[k][v]}  {k}" for k, v in ((LEMMAS, remove), (SCAN, hints))],
            f"{base.name} input hashes")
    tars = [f"{digest}  {src['commit']}.tar.gz" for digest, src in zip(TARS, (OLD, NEW))]
    require(read("hash.txt") == tars[:1 + max(remove, hints)], f"{base.name} archives")
    errors = expected(tool, remove, hints)
    status = [s for s in read("status.txt") if s.startswith("scan ")]
    require(status == [f"scan {int(bool(errors))}"], f"{base.name} exit")
    lines = read("scan.log")
    found = [x[7:] for x in lines if x.startswith("error: ")]
    wanted = errors + (["Lean exited with code 1", "build failed"] if errors else [])
    require(found == wanted, f"{base.name} errors {found}")
    if tool == "pr" and label == "name":
        for kind, bounds in (("scanlM", "start stop"), ("scanrM", "stop start")):
            for view in ("as.toList.extract " + bounds, "List.take "):
                require(any(f"List.{kind} f init ({view}" in line for line in lines),
                        f"{base.name} missing {kind} {view}")
    require(not any(re.search(r"warning:|sorryAx|Build failed with", line) for line in lines), base.name)
    require(("Build completed successfully (23 jobs)." in lines) == (not errors), base.name)
    for target in ("Lemmas", "Scan"):
        built = sum(f" Built Batteries.Data.Array.{target} (" in line for line in lines)
        require(built == int(not errors or (target == "Lemmas" and errors[0].startswith(SCAN))),
                f"{base.name} build state {target}")
    print(tool, label, f"remove={remove} hints={hints} pin={pin}", " | ".join(errors) or "pass")
    return version[:2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, default=HERE.parent / "main")
    parser.add_argument("--archives", type=Path, help="also check both pinned local .tar.gz files")
    args = parser.parse_args()
    if args.archives:
        compare(args.archives)
    for tool in TOOLS:
        versions = [check(args.logs, tool, label) for label in EDITS]
        require(all(x == versions[0] for x in versions), tool + " toolchain drift")
    print("8/8 cells consistent. The migrated checkout also switches the toolchain file.")


if __name__ == "__main__":
    main()

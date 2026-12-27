"""Audit the retained December Batteries builds offline. Does not invoke Lean."""
# SPDX-License-Identifier: MIT
import argparse
from hashlib import sha256
from pathlib import Path
import re

from audit_december import HERE, MAIN, BUMP, PINS, TARGETS, inventory, read, require

PKG = HERE.parent.parent
CONTROLS = ("current-stock", "bump-stock", "bump-latest")
CANDIDATES = tuple(f"{f}-{c}" for c in ("suffix", "narrow") for f in ("current", "bump"))
SOURCE = {
    "stock": "5daa6e5f7f48d7e9a37428b846419406ff0fa1dd4eeb8d30251f2974689fa297",
    "suffix": "f6cca70a5a82fb0cd7fadd66b8d7483188fc6944e09f092e2798233356e2bdaf",
    "narrow": "c4a0e80c9ac7e8cb91e33a740a1441e22fbd09d09a6c3d1b22d307a8db9fa75d",
}
SOURCE["latest"] = SOURCE["stock"]
SOURCE_PATH = "src/lean/Init/Data/Array/Lemmas.lean"
OLEAN = "lib/lean/Init/Data/Array/Lemmas.olean"
TOOL_FILES = [SOURCE_PATH, OLEAN, OLEAN + ".private", "bin/lean", "bin/lake"]
NIGHTLY = [
    "Lean (version 4.39.0-nightly-2026-12-26, x86_64-unknown-linux-gnu, "
    "commit 7ce91483473c10498e939add51e96b26f0008bbb, Release)",
    "Lake version 5.0.0-src (Lean version 4.39.0-nightly-2026-12-26)",
]
OFFICIAL = [
    SOURCE["latest"],
    "58bbd83b552d5da6ea2e205bbf7c7833beacd19980d05e6468681acba7934425",
    "37a391add19142f93c5b6a2c639f6e58664f16f682c5152d0478305dde484a1f",
    "f79edd623480783806074fe59bb1713856f94dccf1d82adad37f3204185f3c3a",
    "344458e875d7e20a3023c85e5fc9f38ac76450c4c0c7b91060bd85a08d0972cc",
]
# Hash sorted lines after discarding per-job counters and durations only.
# Keep module names, statuses, diagnostics, hints and aggregate job counts.
RECEIPTS = {
    "scan": "7a1ddcaa7e65eb5162ce29d2a11aea02cfb3ecd4dff666b75437bacfc975fe96",
    "current": "8ef47d8f8c266da6a0d178e39bf1ec3463bb39bf0eadc0ee9634144078967e79",
    "bump": "b00204143295f6305fb3a568a384a5c42b59758a898369bf63fa5ee102a281d0",
    "tests": "924e071ed606b204b8f062bc7b8d6e45e86663a9ac7fb8b442a21765dab8e68d",
}
CLIENT_SOURCES = {
    "evidence/fix/staged/ArraySlice.lean": "fc86fd89cc3a049720a39765e4bd01ea24e9a0abec2d3bff85f92b6c75e5c1d4",
    "compat/BatteriesClient.lean": "baaa1c8a67912abbd98a12ab29e772d9fd5a3adb10ba44f885f9232db1bd1c77",
}
CLIENT_OUTPUT = [
    "Array.toList_drop.{u_1} {α : Type u_1} (as : Array α) (n : Nat) : (as.drop n).toList = List.drop n as.toList",
    "'Array.getElem_scanr' depends on axioms: [propext, Classical.choice, Quot.sound]",
    "'ArraySlice.toList_drop_eq_drop' depends on axioms: [propext, Classical.choice, Quot.sound]",
]
CLIENT_FAILURE = [
    "BatteriesClient.lean:13:54: error: unsolved goals",
    "α : Type u",
    "xs : Array α",
    "i j : Nat",
    "⊢ min j (xs.size - i) = min (min (i + j) xs.size - i) (xs.size - i)",
]
FUSED = "simp only [Array.take_eq_extract, Array.drop_eq_extract, Array.extract_extract, Nat.add_zero]"
MODULES = {
    "Batteries": (208, "f225105cc61bcb385a556a545bc49a372a1787b8a9ab153944b7a6c5675ba270"),
    "BatteriesTest": (90, "13c1e40923fb5a7b5f96c8a59778d7bfbc5107126d099dffd9ff411eb4ba5752"),
}
MISSING = {"Batteries.Data." + s for s in ("Bool", "Float", "Float.Bits", "Float.Scale", "Float.Elementary")}
JOB = re.compile(r"^([✔⚠✖]) \[\d+/\d+\] (.+) \([\d.]+(?:ms|s|m)\)$")
LEAK = re.compile(r"(?<![\w./-])/(?!/)|\b[A-Za-z]:[/\\]|\\\\|\b(?:Users|mnt|tmp|home|root)/|"
                  r"lean12299|@\w+\.\w+|\x1b", re.I)


def digest(lines):
    return sha256("\n".join(sorted(lines)).encode("utf-8")).hexdigest()


def coverage(modules, prefix):
    count, expected = MODULES[prefix]
    require(len(modules) == count and digest(modules) == expected, prefix + " module inventory")


def toolchain(rows, compiler, logs, label):
    ver, tool = rows["version.txt"], rows["tool.txt"]
    require(ver[:2] == tool[:2] and len(tool) == 7, label + " Lean and Lake")
    sums = {}
    for row, path in zip(tool[2:], TOOL_FILES):
        require(re.fullmatch(r"[0-9a-f]{64}  " + re.escape(path), row), label + " " + path)
        sums[path] = row[:64]
    require(sums[SOURCE_PATH] == SOURCE[compiler], label + " Lean source")
    if compiler == "latest":
        require(tool[:2] == NIGHTLY and list(sums.values()) == OFFICIAL, label + " nightly")
    else:
        ref = (logs / compiler / "version.txt").read_text(encoding="utf-8").splitlines()
        require(ref[:2] == tool[:2] and "4.39.0-pre" in tool[0], label + " stage1")
        for path in TOOL_FILES[:-1]:
            other = "../../../src/Init/Data/Array/Lemmas.lean" if path == SOURCE_PATH else path
            require(ref.count(f"{sums[path]}  {other}") == 1, label + " CTest " + other)
    return sums


def client(rows, label):
    lines = rows["client.log"]
    checksums = []
    for rel, expected in CLIENT_SOURCES.items():
        path = PKG / rel
        actual = sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        require(actual == expected, "client source " + rel)
        checksums.append(f"{expected}  {path.name}")
    if label.startswith("bump-"):
        # Replay the one-line edit in memory. The logged source digest must cover the whole file.
        source = (PKG / "compat/BatteriesClient.lean").read_text(encoding="utf-8").splitlines(keepends=True)
        require(source[12].endswith("simp_array_slices\n"), label + " original line 13")
        source[12] = source[12].replace("simp_array_slices", FUSED)
        new_hash = sha256("".join(source).encode("utf-8")).hexdigest()
        expected = [source[12].rstrip("\n")] + CLIENT_OUTPUT + checksums + [new_hash + "  Fused.lean"]
        require(rows["fused.log"] == expected, label + " one-line replay")
    # client.sh stops at the failed Lean command before sha256sum in both narrow cells.
    if label in ("current-narrow", "bump-narrow"):
        require(lines == CLIENT_FAILURE + CLIENT_OUTPUT, label + " expected exact client diagnostic")
        return "client failed at 13:54"
    require(lines == CLIENT_OUTPUT + checksums, label + " client output or source digests")
    return "client passed"


def stage(rows, family, name):
    lines = rows[name + ".log"]
    normal = [JOB.sub(r"\1 \2", line) for line in lines]
    key = family if name == "library" else name
    require(digest(normal) == RECEIPTS[key], name + " module statuses or diagnostics changed")
    expected = {"current": (10, 18), "tests": (0, 1)}.get(key, (0, 0))
    counts = tuple(sum(row.startswith(prefix) for row in lines)
                   for prefix in ("error: Batteries/", "warning: "))
    require(counts == expected, name + " errors or warnings")
    if key == "current":
        require(lines[-1] == "error: build failed", "expected current failure")
    else:
        jobs = {"scan": 28, "bump": 421, "tests": 602}[key]
        require(lines[-1] == f"Build completed successfully ({jobs} jobs).", name + " completion")
    built = [row.split()[2] for row in normal if row.startswith(("✔ Built ", "⚠ Built "))]
    require(len(set(built)) == len(built), name + " duplicate Built marker")
    return set(built)


def check(logs, label, files):
    family, compiler = label.split("-")
    bump = family == "bump"
    root = logs / label
    names = ["scan", "library"] + (["tests"] if bump else []) + ["client"]
    expected = {"hash.txt", "tool.txt", "version.txt", "status.txt"} | {n + ".log" for n in names}
    if bump:
        expected.add("fused.log")
    require({p.name for p in root.iterdir()} == expected, label + " files")
    rows = {}
    for name in sorted(expected):
        text = (root / name).read_text(encoding="utf-8")
        require(LEAK.search(text) is None, label + " possible path or local identifier in " + name)
        rows[name] = text.splitlines()
    archive = files[BUMP if bump else MAIN]
    require(rows["hash.txt"] == [f"{archive['sha256']}  {archive['archive']}"], label + " archive")
    require(rows["version.txt"][2:] == [PINS[int(bump)]] + [f"{v}  {k}" for k, v in TARGETS.items()],
            label + " toolchain pin or Batteries sources")
    require(rows["status.txt"] == (["scan 0", "library 0", "tests 0"] if bump else ["scan 0", "library 1"]),
            label + " exit status")
    sums = toolchain(rows, compiler, logs, label)
    stages = {n: stage(rows, family, n) for n in names if n != "client"}
    client_status = client(rows, label)
    require({"Batteries.Data.Array.Lemmas", "Batteries.Data.Array.Scan"} <= stages["scan"], label)
    all_lib = stages["scan"] | stages["library"]
    if bump:
        require("Batteries" in all_lib, label + " root import")
        coverage(all_lib - {"Batteries"}, "Batteries")
        coverage(stages["tests"], "BatteriesTest")
        summary = "library 208/208 plus root, tests 90/90, one deprecation"
    else:
        require(len(all_lib) == 203, label + " built modules")
        coverage(all_lib | MISSING, "Batteries")
        summary = "library failed in Bool and Float.Bits, 203/208 built, tests absent"
    print(label, "scan passed,", summary + ",", client_status + (", fused replay passed" if bump else ""))
    return sums


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, default=HERE.parent / "main")
    parser.add_argument("--controls", action="store_true", help="only the three unpatched controls")
    parser.add_argument("--archives", type=Path, help="also verify module lists against both tarballs")
    args = parser.parse_args()
    files = inventory()
    if args.archives:
        for key in (MAIN, BUMP):
            tree = read(args.archives, files[key])
            for prefix in MODULES:
                names = {p[:-5].replace("/", ".") for p in tree
                         if p.startswith(prefix + "/") and p.endswith(".lean")}
                coverage(names, prefix)
    labels = CONTROLS if args.controls else CONTROLS + CANDIDATES
    by_tool = {}
    for label in labels:
        tool = label.split("-")[1]
        sums = check(args.logs, label, files)
        require(sums == by_tool.setdefault(tool, sums), label + " tool drift")
    for path in TOOL_FILES:
        a, b = (by_tool[c][path] for c in ("stock", "latest"))
        require((a == b) == (path in TOOL_FILES[:3]), path + " nightly/stock relation")
    for path in TOOL_FILES[:3]:
        hashes = {t[path] for k, t in by_tool.items() if k != "latest"}
        require(len(hashes) == len(by_tool) - 1, path + " indistinguishable rebuilds")
    print(len(labels), "receipts consistent including expected failures and warning sets.")
    print("Original client passed", "3/3" if args.controls else "5/7", "across both checkouts.")
    print("One-line replay passed", "2/2" if args.controls else "4/4", "on the bump checkout.")


if __name__ == "__main__":
    main()

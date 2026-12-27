#!/usr/bin/env python3
"""Offline package and evidence checks. No Lean execution or network access."""
import hashlib
from pathlib import Path
import re

root = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise SystemExit("FAIL " + message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def log(name):
    return (root / "logs" / (name + ".log")).read_text(encoding="utf-8")


def ordered(text, *needles):
    pos = 0
    for needle in needles:
        index = text.find(needle, pos)
        require(index >= 0, f"missing or misplaced {needle!r}")
        pos = index + len(needle)


names = set()
for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
    expected, name = line.split("  ", 1)
    path = root / name
    require(name not in names and root in path.resolve().parents, name)
    require(path.is_file() and not path.is_symlink() and sha(path) == expected, name)
    names.add(name)
actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
require(actual == names | {"SHA256SUMS"}, f"unexpected files {actual - names - {'SHA256SUMS'}}")
print(f"PASS {len(names)} file hashes and package inventory")
for path in root.glob("*.md"):
    for url in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
        if "://" not in url:
            require(url.split("#")[0] in names, f"{path.name} links to {url}")

for name, version in [("436", "4.36.0"), ("1125", "nightly-2026-11-25"),
                      ("1226", "nightly-2026-12-26"), ("1227", "nightly-2026-12-27")]:
    s = log("stock-" + name)
    require(s.count("[ok]") == 16 and "[FAIL]" not in s, "stock checks")
    require(re.findall(r"\[exit (\d+)\]", s) == "0 0 1 0 1 0 1 0 1 3 1 0 1 0 0".split(),
            "stock command sequence")
    ordered(s, version, "Building S.C", "Building A", ":= leaf", "out-of-date",
            "remove #[import B.Leaf]", "shake --fix", "-import B.Leaf",
            "Unknown identifier `leaf`", "restored source builds", "PASS: both")
print("PASS four release controls")

s = log("scope")
require([int(n) for n in re.findall(r"^\[(\d+)\] \$", s, re.M)] == list(range(1, 102)),
        "scope command sequence")
ordered(s, "base env lean Read.lean\n1\n", "base env lean Probe.lean\n7\n",
        "base env lean Read.lean\n1\n", "trial shake --fix B.Target", "out of date oleans",
        "PASS all sources and eight selected outputs unchanged",
        "base shake --fix B.Target", "Unknown identifier `leaf`", "Built B.Target",
        "base env lean Read.lean\n7\n", "because `valB` refers to `leaf`",
        "trial shake Init.Prelude", "unknown module `Init.Prelude`",
        "Unknown identifier `missingValue`", "trial shake Runner", "unknown module `Unknown.Nope`",
        "Successfully applied 1", "PASS scope, 101 invocations")
for ext, changed in {"olean": False, "olean.private": True, "olean.server": True,
                     "ir": True, "ir.sig": False, "ilean": True, "trace": True, "c": True}.items():
    digs = re.findall(r"^([0-9a-f]{64})  Target\." + re.escape(ext) + "$", s, re.M)
    require(len(digs) == 3 and digs[0] == digs[1] and (digs[1] != digs[2]) == changed, ext)
ordered(log("bodyedit"), "Target unchanged", "Plain unchanged", "Exposed changed",
        "Exposed unchanged", "PASS: a stable public")
ordered(log("empty"), "Nothing to build", "exit 3", "candidate shake --fix", "out of date oleans",
        "stock shake --fix", "Unknown identifier `leaf`", "PASS empty")
for variant in ["stock", "candidate"]:
    s = log("postpone-" + variant)
    require(s.count("[exit ") == 41, "deferred command count")
    ordered(s, "Base.olean Leaf.olean Middle.olean Target.olean", "B.Base:irArts",
            "Building B.Leaf", "because `leaf` refers to `base`", "PASS: " + variant)
print("PASS module scope, visibility, deferred compilation and empty defaults")

patch = root / "regression.patch"
lines = patch.read_bytes().splitlines(keepends=True)
second = b"".join(lines[:3] + lines[lines.index(b"@@ -19,6 +26,21 @@\n"):])
second = second.replace(b"+26,21", b"+19,21", 1)
ordered(log("red"), sha(patch), "Building DepMain", "No match found", "[exit 1]")
ordered(log("red-second"), hashlib.sha256(second).hexdigest(), "Successfully applied 1",
        "-import Lib.B", "Unknown identifier `valueB`")
ordered(log("green"), sha(patch), "Building DepMain", "cmp before Lib/Probe.lean",
        "Output matched", "[exit 0]")
for variant in ["stock", "trial"]:
    ordered(log("downstream-" + variant), "Successfully applied 4", "Successfully applied 5",
            "cannot add `Extra.Tool`", "[exit 0]")
ordered(log("independent"), "Unknown identifier `seedNeeded`", "candidate shake --fix",
        "Building Check.Bridge", "Unknown identifier `seedNeeded`", "PASS: second-root")
ordered(log("negative"), "AssertionError: Missing diagnostic", "[runner exit 1]")
draft = root / "Issue-comment.md"
snippet = draft.read_bytes().split(b"```sh\n", 1)[1].split(b"```", 1)[0]
ordered(log("draft"), sha(draft), hashlib.sha256(snippet).hexdigest(), "selected check exited 3",
        "preview exited 1", "Successfully applied 1", "Unknown identifier `leaf`",
        "because `valB` refers to `leaf`")
replay = log("replay")
require(re.findall(r"\[runner exit (\d+)\]", replay) == ["0", "1"] + ["0"] * 10,
        "full replay child statuses")
for pattern in (r"^\[\d+\] \$ .+$", r"^\[exit (\d+), [0-9.]+ s\]$"):
    require(re.findall(pattern, log("scope"), re.M) == re.findall(pattern, replay, re.M),
            "full replay disagrees with the paired scope run")
ordered(replay, "PASS native build", "No match found", "[runner exit 1]",
        "Output matched expectations", "PASS: second-root", "PASS: both stock",
        "PASS: a stable public", "PASS empty", "PASS: stock Lake", "PASS: candidate Lake",
        "PASS scope, 101 invocations", "PASS clean replay full")
print("PASS regression, negative controls, draft and saved full replay")
print("Offline checks only. Use run.sh for live builds.")

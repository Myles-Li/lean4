"""Check public import paths in the pinned Lean source trees. Does not run Lean."""
# SPDX-License-Identifier: MIT
import argparse
from collections import deque
from functools import lru_cache
from hashlib import sha1, sha256
from pathlib import Path
import re

from check_sources import api, fetch

REPO = "leanprover/lean4"
BEFORE = "96ef09186f1cfe31bf5af69adb6ead4fad218ced"
AFTER = "b4d4e371d263c827659efeaeb0f09d03e4fcfe19"
ROOT = "Init.Data.Array.Lemmas"
GOAL = "Init.Data.List.TakeDrop"
IMPORT = re.compile(r"^(public )?(?:meta )?import (?:all )?([\w.]+)\s*(?:--.*)?$")
RULE = "@[simp, grind =] theorem drop_length {l : List α} : l.drop l.length = []"
IFF = "theorem drop_eq_nil_iff {l : List α} {i : Nat} : l.drop i = [] ↔ l.length ≤ i"


def path(mod):
    return mod.replace(".", "/") + ".lean"


def header(text):
    # Pinned Init files use module, prelude and single-line, unindented imports.
    lines = text.splitlines()
    first = next(i for i, line in enumerate(lines) if re.match(r"^prelude\b", line))
    if not any(re.match(r"^module\b", line) for line in lines[:first]):
        raise ValueError("non-module in import closure")
    imports = []
    for i, line in enumerate(lines[first + 1:], first + 2):
        if not line.strip() or line.lstrip().startswith("--"):
            continue
        match = IMPORT.fullmatch(line)
        if not match:
            if any(re.match(r"^\s*(?:public\s+)?(?:meta\s+)?import\s+", x) for x in lines[i - 1:]):
                raise ValueError(f"noncontiguous import header near line {i}")
            break
        if match[1]:
            imports.append((i, match[2]))
    return imports


def check(label, read, target):
    text = lru_cache(maxsize=None)(read)
    todo = deque([ROOT])
    paths = {ROOT: ROOT}
    edges = []
    while todo:
        mod = todo.popleft()
        for line, dep in header(text(mod)):
            edges.append(f"{mod}:{line} {dep}")
            if dep not in paths:
                paths[dep] = f"{paths[mod]}:{line} -> {dep}"
                todo.append(dep)
    if (GOAL in paths) != target:
        raise ValueError(label + " unexpected public path")
    lines = text(GOAL).splitlines()
    rule = [i for i, line in enumerate(lines, 1) if line.startswith(RULE)]
    iff = [i for i, line in enumerate(lines, 1) if line.startswith(IFF) and lines[i - 2] == "@[simp]"]
    basic = "Init.Data.List.Basic"
    explicit = [i for i, line in enumerate(text(basic).splitlines(), 1)
                if line.startswith("theorem drop_eq_nil_of_le ")]
    if basic not in paths or any(len(items) != 1 for items in (rule, iff, explicit)):
        raise ValueError(label + " unexpected list declarations")
    print(label, len(paths), "modules including root,", len(edges), "public edges")
    print("  Sorted edges SHA-256", sha256("\n".join(sorted(edges)).encode()).hexdigest())
    print("  List.drop_eq_nil_iff and List.drop_length at", path(GOAL), iff[0], rule[0])
    print("  List.drop_eq_nil_of_le public via", path(basic), explicit[0])
    print(" ", paths.get(GOAL, "No public path to " + GOAL))


def git_sources(rev, roots):
    # Tree metadata only. Reuse identical local blobs before reading individual source files.
    key = rev
    for part in ("src", "Init"):
        tree = api(REPO, "git/trees/" + key)
        key = next(x["sha"] for x in tree["tree"] if x["path"] == part)
    tree = api(REPO, "git/trees/" + key + "?recursive=1")
    if tree["truncated"]:
        raise ValueError("incomplete Git tree")
    blobs = {"Init/" + x["path"]: x["sha"] for x in tree["tree"] if x["type"] == "blob"}

    def read(mod):
        name = path(mod)
        expected = blobs[name]

        def valid(data):
            return sha1(b"blob %d\0" % len(data) + data).hexdigest() == expected

        for root in roots:
            local = root / name
            if local.is_file():
                data = local.read_bytes()
                if valid(data):
                    return data.decode()
        data = fetch(f"https://raw.githubusercontent.com/{REPO}/{rev}/src/{name}")
        if not valid(data):
            raise ValueError(rev + " " + name)
        return data.decode()
    return read


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roots", type=Path, nargs=3, metavar=("REPORT", "MARCH", "DECEMBER"),
                        help="local source directories containing Init/ for the three unmodified trees")
    parser.add_argument("--transition", action="store_true", help="also check both sides of #12276 online")
    args = parser.parse_args()
    if not (args.roots or args.transition):
        parser.error("select --roots or --transition")
    if args.roots:
        for label, root in zip(("report", "march", "december"), args.roots):
            check(label, lambda mod: (root / path(mod)).read_text(encoding="utf-8"), label == "report")
    if args.transition:
        pr = api(REPO, "pulls/12276")
        obj = api(REPO, "commits/" + AFTER)
        if pr["merge_commit_sha"] != AFTER or [p["sha"] for p in obj["parents"]] != [BEFORE]:
            raise ValueError("unexpected PR or parent")
        for rev in (BEFORE, AFTER):
            check(rev, git_sources(rev, args.roots or []), rev == BEFORE)


if __name__ == "__main__":
    main()

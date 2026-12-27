"""Search pinned source archives for a few literal spellings. No Lean is run."""
# SPDX-License-Identifier: MIT
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import tarfile

TARGETS = [
    ("923c76b9b8c642d1021b5301f998ce38e59398852b01c692961aadb2099676bf", ("src/", "tests/")),
    ("c6e5eebb766f261921ee5ab6b70869d38d40306309c12953ba9eb89ba5381dc6", ("Batteries/", "BatteriesTest/")),
]
PATTERN = re.compile(
    r"simp\s*↓|↓\s*(?:List|Array)\.|take_size_sub_drop_toList|toList_take_extract|"
    r"toList_drop_eq_drop|simp_array_slices|←\s*(?:Array\.)?toList_(?:drop|take|extract)\b"
)


def scan(path, expected, roots):
    digest = sha256()
    with path.open("rb") as raw:
        for block in iter(lambda: raw.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError(f"unexpected source archive for {roots}")
    files, hits = 0, 0
    with tarfile.open(path, "r|gz") as archive:
        for entry in archive:
            name = entry.name.partition("/")[2]
            if not (entry.isfile() and name.startswith(roots) and name.endswith(".lean")):
                continue
            files += 1
            lines = archive.extractfile(entry).read().decode("utf-8", errors="replace").splitlines()
            for line, text in enumerate(lines, 1):
                match = PATTERN.search(text)
                if match:
                    print(name, line, match.group())
                    hits += 1
    print(expected, files, "files", hits, "matching lines")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, nargs=2, metavar=("LEAN_TAR_GZ", "BATTERIES_TAR_GZ"))
    parser.add_argument("--external", action="store_true", help="also fetch pinned files over HTTPS")
    args = parser.parse_args()
    if not (args.archives or args.external):
        parser.error("select --archives or --external")
    if args.archives:
        for path, (digest, roots) in zip(args.archives, TARGETS):
            scan(path, digest, roots)
    if args.external:
        from check_sources import check_source
        for row in json.loads(Path(__file__).with_name("prior_sources.json").read_bytes()):
            check_source(row, row, {})


if __name__ == "__main__":
    main()

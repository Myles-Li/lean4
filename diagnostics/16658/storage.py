#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Stock Lake and offline encodings of the same two kinds of manifests."""
import gzip
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def project(root):
    (root / "Sample").mkdir(parents=True)
    (root / "lakefile.toml").write_text("""name = "measure"
defaultTargets = ["Sample"]
[leanOptions]
experimental.module = true
compiler.postponeCompile = true
[[lean_lib]]
name = "Sample"
""")

    def add(name, imports):
        file = root / ("Sample.lean" if name == "Top" else f"Sample/{name}.lean")
        body = "module\n" + "".join(f"public import Sample.{m}\n" for m in imports)
        value = " + ".join(["v" + m for m in imports] + ["1"])
        file.write_text(body + f"public def v{name} : Nat := {value}\n")
        return name

    def chain(prefix, count, parent=None):
        for i in range(count):
            parent = add(f"{prefix}{i:04d}", [parent] if parent else [])
        return parent

    shared = chain("M", 14)
    left, right = chain("L", 5, shared), chain("R", 5, shared)
    deps = [[left], [right], [left, right]] * 5
    add("Top", [add(f"F{i:04d}", d) for i, d in enumerate(deps)])


def report(label, paths):
    stats = [p.stat() for p in paths]
    print(label, len(stats), sum(s.st_size for s in stats), sum(s.st_blocks * 512 for s in stats))


def measure(extra):
    with TemporaryDirectory(prefix="lake-") as d:
        base = Path(d).resolve()
        # Pad short ASCII scratch paths to make absolute path lengths comparable.
        root = base / ("x" * (max(1, 38 - len(os.fsencode(base))) + extra))
        print("project path bytes", len(os.fsencode(root)), flush=True)
        project(root)
        env = dict(PATH=os.environ["PATH"], LEAN_PATH="", LEAN_NUM_THREADS="2",
                   LAKE_CACHE_DIR=str(base / "cache"), HOME=d, LANG="C.UTF-8")
        for cmd in (["lean", "--version"], ["lake", "--version"],
                    ["lake", "build", "+Sample:irArts"]):
            subprocess.run(cmd, check=True, env=env, cwd=root)
        print("kind files logical_bytes allocated_bytes")
        for kind in ["setup", "irsetup"]:
            src = sorted((root / ".lake/build/ir").rglob(f"*.{kind}.json"))
            if len(src) != 40:
                raise RuntimeError(f"expected 40 {kind} files, got {len(src)}")
            compact, packed = [], []
            for i, p in enumerate(src):
                obj = json.loads(p.read_bytes())
                raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
                small = base / f"{kind}{i}.compact"
                archive = base / f"{kind}{i}.gz"
                small.write_bytes(raw)
                archive.write_bytes(gzip.compress(raw, compresslevel=1, mtime=0))
                if json.loads(small.read_bytes()) != obj or gzip.decompress(archive.read_bytes()) != raw:
                    raise RuntimeError("round trip failed")
                compact.append(small)
                packed.append(archive)
            report(kind, src)
            report(kind + "-compact", compact)
            report(kind + "-compact-gzip", packed)


if __name__ == "__main__":
    for extra in (0, 16):
        measure(extra)

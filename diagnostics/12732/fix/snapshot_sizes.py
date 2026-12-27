#!/usr/bin/env python3
"""Inspect snapshot size and the actual serialized initializer list on Linux."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from snapshots import invoke, MODES
from native_snapshots import MODULES

READ = """module
import all Lean.Elab.Frontend
import Lean

open Lean Lean.Elab

public unsafe def main (args : List String) : IO Unit := do
  let [path] := args | throw (IO.userError "expected one snapshot path")
  let incr ← loadIncrSnapshot path
  let some result := incr.snap.processedResult.get | throw (IO.userError "missing header")
  let h := result.cmdState.env.header
  let indices := incr.initModIdxs
  let modules := indices.map fun i => h.modules[i]!.module.toString
  IO.println (Json.compress <| Json.mkObj [("imports", toJson h.modules.size),
    ("count", toJson indices.size), ("modules", toJson modules)])
"""
HEADERS = ["import Init", "import Lean", "import InnerMeta", "import Relay",
           "import Marked", "import all Bridge"]


def measure(root, lean):
    (root / "Read.lean").write_text(READ)
    for mod, source in MODULES.items():
        (root / (mod + ".lean")).write_text(source)
        build = invoke(root, lean, ["-o", mod + ".olean", mod + ".lean"])
        if build["exit"] or build["messages"]:
            raise ValueError(build)
    for imp in HEADERS:
        (root / "Check.lean").write_text("module\n" + imp + "\n")
        snap, deps = root / "cache.snap", root / "cache.snap.deps"
        for mode, opts in MODES.items():
            save = invoke(root, lean, [*opts, "--incr-header-save=cache.snap", "Check.lean"])
            if save["exit"] or save["messages"]:
                raise ValueError(save)
            # Read only the trusted file created in this loop with the very same binary.
            read = subprocess.run([lean, "-j2", "--run", "Read.lean", snap.name], cwd=root,
                                  env={**os.environ, "LEAN_PATH": str(root), "LEAN_NUM_THREADS": "2",
                                       "LEAN_IMPORT_WORKERS": "2"},
                                  timeout=120, capture_output=True, text=True)
            if read.returncode or read.stderr:
                raise ValueError((imp, mode, read.stderr[:800], read.stdout[:800]))
            entry = json.loads(read.stdout)
            if entry["count"] != len(set(entry["modules"])):
                raise ValueError(("invalid replay list", imp, mode))
            yield {"header": imp, "mode": mode, "bytes": snap.stat().st_size,
                   "deps_bytes": deps.stat().st_size, **entry}
            snap.unlink()
            deps.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--lean", type=Path, required=True)
    args = p.parse_args()
    with tempfile.TemporaryDirectory(prefix="size-12732-") as d:
        rows = list(measure(Path(d), args.lean.resolve()))
    data = {"reader": READ, "sources": MODULES,
            "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "cases": rows}
    args.output.write_text(json.dumps(data, indent=2) + "\n")
    for r in rows:
        print(r["header"], r["mode"], r["bytes"], r["deps_bytes"], r["imports"], r["count"])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Run three unmodified upstream CLI snapshot tests with a specified Lean installation."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

TESTS = ["incr_header_positions", "incr_header_mismatch", "incr_cli_snapshot"]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("output", type=Path)
p.add_argument("--source", type=Path, required=True)
p.add_argument("--lean", type=Path, required=True)
args = p.parse_args()
lean = args.lean.resolve()
env = {**os.environ, "PATH": str(lean.parent) + os.pathsep + os.environ["PATH"],
       "LEAN_NUM_THREADS": "2", "LEAN_IMPORT_WORKERS": "2"}
env.pop("LEAN_PATH", None)
rows = []
with tempfile.TemporaryDirectory(prefix="upstream-12732-") as d:
    for name in TESTS:
        test = args.source.resolve() / "tests" / "compile" / (name + ".lean")
        out = subprocess.run([lean, "-j2", "--run", test], cwd=d, env=env, timeout=150,
                             text=True, capture_output=True)
        rows.append({"name": name, "source_sha256": hashlib.sha256(test.read_bytes()).hexdigest(),
                     "exit": out.returncode, "stdout": out.stdout, "stderr": out.stderr})
args.output.write_text(json.dumps(rows, indent=2) + "\n")
if any(row["exit"] for row in rows):
    raise SystemExit("Upstream test failure")
print(f"{len(rows)}/{len(TESTS)} upstream tests passed")

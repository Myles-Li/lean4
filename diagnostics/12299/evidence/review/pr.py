"""Reproduce the additional comparison with a single, explicitly chosen Lean binary."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

root = Path(__file__).resolve().parent
lean = Path(sys.argv[1]).resolve(strict=True)
env = dict(os.environ, LEAN_NUM_THREADS="1")
env.pop("LEAN_PATH", None)
env.pop("LEAN_SYSROOT", None)
result = {
    "version": subprocess.check_output([lean, "--version"], env=env, text=True).strip(),
    "binary_sha256": hashlib.sha256(lean.read_bytes()).hexdigest(),
    "cases": {},
}
prelude, *tests = (root / "PR12703.lean").read_text(encoding="utf8").split("-- CASE ")
sources = {}
for test in tests:
    label, body = test.split("\n", 1)
    sources[label] = prelude + body
if len(tests) != 24 or len(sources) != 24:
    raise ValueError("expected 24 distinct probes")
sources["migration"] = (root / "Migration.lean").read_text(encoding="utf8")
for name, source in sources.items():
    raw = source.encode()
    p = subprocess.run([lean, "-j1", "--stdin"], env=env, input=raw,
                       capture_output=True, timeout=60)
    row = dict(source=hashlib.sha256(raw).hexdigest(), status=p.returncode,
               stdout=p.stdout.decode(), stderr=p.stderr.decode())
    result["cases"][name] = row
    text = row["stdout"] + row["stderr"]
    errors = re.findall(r"^<stdin>:\d+:\d+: error: (.*)$", text, re.M)
    if not (p.returncode == len(errors) and p.returncode in {0, 1}
            and set(errors) <= {"unsolved goals", "`simp` made no progress"}
            and "warning" not in text and "sorry" not in text):
        raise RuntimeError(f"unexpected diagnostic in {name}\n{text}")
    if (name == "migration" or name.startswith("control-")) and p.returncode:
        raise RuntimeError(f"failed control {name}")
print(json.dumps(result, indent=2, ensure_ascii=False))

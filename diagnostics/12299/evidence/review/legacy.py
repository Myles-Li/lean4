"""Compare local forms of the trim rule in the same Lean environment."""
from pathlib import Path
import hashlib
import subprocess
import json
import os
import re
import sys

root = Path(__file__).resolve().parent
lean = sys.argv[1]
variants = {
    "post-array": "attribute [local simp] a",
    "pre-array": "attribute [local simp ↓] a",
    "pre-list": "attribute [local simp ↓] b",
    "pre-both": "attribute [local simp ↓] a b",
    "pre-conditional": "attribute [local simp ↓] c",
}
raw = (root / "Checks.lean").read_text(encoding="utf8").split("-- CASE ")
prefix = (root / "Legacy.lean").read_text(encoding="utf8")
prelude = raw[0][raw[0].index("universe u"):]
rows = [x.split("\n", 1) for x in raw[1:] if x.startswith("legacy-")]
if len(rows) != 7:
    raise ValueError("unexpected number of cases")
data = {"lean": subprocess.check_output([lean, "--version"], text=True).strip(), "runs": {}}
for name, attrs in variants.items():
    src = prefix + attrs + "\n" + prelude
    lines = {}
    for label, code in rows:
        code = " ".join(code.split())
        lines[src.count("\n") + 1] = label
        src += code + "\n"
    run = subprocess.run([lean, "-j1", "--stdin"], input=src.encode("utf8"), capture_output=True,
                         env=dict(os.environ, LEAN_NUM_THREADS="1"), timeout=60)
    out = run.stdout.decode("utf8") + run.stderr.decode("utf8")
    errors = re.findall(r"^<stdin>:(\d+):\d+: error: unsolved goals$", out, re.M)
    failures = [lines[int(i)] for i in errors]
    if (out.count("error") != len(errors) or run.returncode != int(len(errors) > 0)
            or "warning" in out):
        raise RuntimeError(out)
    data["runs"][name] = dict(source=hashlib.sha256(src.encode()).hexdigest(),
        status=run.returncode, passed=[x for x in lines.values() if x not in failures],
        failed=failures, diagnostics=out)
print(json.dumps(data, ensure_ascii=False, indent=2))

"""Replay the stock ZIP endpoint test with the reported, March and December nightlies."""
from pathlib import Path
from hashlib import sha256
import json
import os
import subprocess
import sys
from archive import inventory, verify

bundle, report, march, recent = sys.argv[1:]
raw = Path(bundle).read_bytes()
files = inventory(raw)
verify(files)
end = files["End.lean"].decode()
if end.count("example (xs : Array Nat)\n") != 2:
    raise ValueError("unexpected endpoint test")
traced = end.replace("example (xs : Array Nat)\n",
                     "set_option trace.Meta.Tactic.simp.rewrite true in\nexample (xs : Array Nat)\n", 1)
added = traced.replace("import Init.Data.Array.Lemmas",
                       "import Init.Data.Array.Lemmas\nimport Init.Data.List.TakeDrop")
base = (Path(__file__).parent / "ImportBoundary.lean").read_text(encoding="utf8")
env = dict(os.environ, LEAN_NUM_THREADS="1")
for key in ("LEAN_PATH", "LEAN_SYSROOT", "LEAN_WORKER_PATH"):
    env.pop(key, None)
data = dict(archive=sha256(raw).hexdigest(), builds={})
for pin, exe in [("e02a140080b8", report), ("333ab1c6f0ce", march), ("7ce91483473c", recent)]:
    version = subprocess.check_output([exe, "--version"], text=True, env=env).strip()
    if pin not in version:
        raise ValueError(version)
    rows = {"version": version}
    for label, src in [("independent", base), ("minimal", end), ("trace", traced), ("list", added)]:
        raw = src.encode()
        p = subprocess.run([exe, "-j1", "--stdin"], input=raw, capture_output=True,
                           env=env, timeout=60)
        out = (p.stdout + p.stderr).decode()
        code = int(exe != report and label in ("minimal", "trace"))
        if p.returncode != code or out.count("error:") != code or "warning" in out:
            raise ValueError(out)
        if code and "⊢ List.drop xs.size xs.toList = []" not in out:
            raise ValueError(out)
        if label in ("trace", "list"):
            if "↓d:1000" not in out or ("List.drop_eq_nil_iff:" in out) != (code == 0):
                raise ValueError(out)
        rows[label] = dict(sha256=sha256(raw).hexdigest(), status=code, log=out)
    data["builds"][pin] = rows
print(json.dumps(data, indent=2, ensure_ascii=False))

"""Check the same full ByteArray source with and without the one-line migration."""
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import sys

source, stock, suffix, narrow = sys.argv[1:]
original = Path(source).read_bytes()
if sha256(original).hexdigest() != "7c8048465b3dd312245f03c8b021b7fd57df419fe9a477d7e5dd9ba5820dd139":
    raise ValueError("supply the unchanged 10a199ed ByteArray/Basic.lean with LF line endings")
patch = (Path(__file__).resolve().parents[2] / "compat" / "bytearray.patch").read_bytes()
old, = [s[1:] for s in patch.splitlines() if s.startswith(b"- ")]
new, = [s[1:] for s in patch.splitlines() if s.startswith(b"+ ")]
if original.count(old) != 1 or new != old.replace(b"]", b", List.drop_eq_nil_of_le]"):
    raise ValueError("expected a single simp argument change")
changed = original.replace(old, new)
env = dict(os.environ, LEAN_NUM_THREADS="1")
for key in ("LEAN_PATH", "LEAN_SYSROOT", "LEAN_WORKER_PATH"):
    env.pop(key, None)
outputs = {}
for label, lean in [("stock", stock), ("A", suffix), ("B", narrow)]:
    lib = Path(subprocess.check_output([lean, "--print-libdir"], text=True, env=env).strip())
    row = dict(version=subprocess.check_output([lean, "--version"], text=True, env=env).strip(),
               lemmas_sha256=sha256((lib / "Init/Data/Array/Lemmas.olean").read_bytes()).hexdigest())
    for tag, body in [("original", original), ("migration", changed)]:
        p = subprocess.run([lean, "-j1", "--stdin"], env=env, input=body, timeout=90,
                           capture_output=True)
        text = (p.stdout + p.stderr).decode()
        expected = int(label == "B" and tag == "original")
        if (p.returncode != expected or (not expected and text)
                or (expected and (text.count("error:") != 1
                                  or "<stdin>:187:76: error: unsolved goals" not in text
                                  or "⊢ List.drop (a.data.size + b.data.size) a.data.toList = []" not in text))):
            raise ValueError(text)
        row[tag] = dict(source=sha256(body).hexdigest(), status=p.returncode, log=text)
    outputs[label] = row
if len({x["lemmas_sha256"] for x in outputs.values()}) != 3:
    raise ValueError("expected three distinct library builds")
print(json.dumps(outputs, ensure_ascii=False, indent=2))

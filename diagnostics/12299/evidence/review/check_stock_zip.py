"""Independent local release review. Run on a supplied binary in a private scratch space."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from archive import inventory, verify

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("bundle", type=Path)
parser.add_argument("sha256")
parser.add_argument("lean", type=Path)
parser.add_argument("profile", choices=["stock", "A", "B", "pr"])
parser.add_argument("scratch", type=Path)
args = parser.parse_args()
digest = lambda b: hashlib.sha256(b).hexdigest()
lean = str(args.lean.absolute())
content = args.bundle.read_bytes()
if digest(content) != args.sha256:
    raise ValueError("different bundle")
files = inventory(content)
links = verify(files)
for key in ("LEAN_SYSROOT", "LEAN_PATH", "LEAN_WORKER_PATH", "PYTHONOPTIMIZE"):
    os.environ.pop(key, None)
env = dict(os.environ, LEAN_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
version = subprocess.check_output([lean, "--version"], text=True, env=env).strip()
lib = Path(subprocess.check_output([lean, "--print-libdir"], text=True, env=env).strip())
lemma = lib / "Init/Data/Array/Lemmas.olean"
record = dict(archive=args.sha256, files=len(files), local_links=links, lean=version,
              profile=args.profile, lemmas_sha256=digest(lemma.read_bytes()), runs=[])


def run(label, cmd, expected=0, source=None, local=False):
    e = dict(env, LEAN_PATH=".") if local else env
    p = subprocess.run(cmd, cwd=wd, env=e, input=source, capture_output=True, timeout=320)
    out = p.stdout.decode()
    if p.returncode != expected or p.stderr:
        raise RuntimeError((label, p.returncode, out, p.stderr.decode()))
    record["runs"].append(dict(label=label, status=p.returncode, stdout=out,
                               sha256=digest(source) if source else None))
    return out


def success(label, args, **kw):
    result = run(label, [lean, "-j1", *args], **kw)
    if result:
        raise ValueError(result)


def challenge():
    # Recreate the bounded family by binary encoding, independently of itertools.
    lines = ["import ArraySlice", "open scoped ArraySlice",
             "variable {α : Type u} (xs ys : Array α) (i j k m n : Nat) "
             "(x : α) (l : List α) (f : α → α)"]
    boundaries = dict(line.split("\t") for line in files["boundaries.tsv"].decode().splitlines())
    words = []
    for code in range(2, 64):
        a, b = "xs", "xs.toList"
        for bit, index in zip(bin(code)[3:], "ijkmn"):
            op = "drop" if bit == "0" else "take"
            a, b = f"({a}.{op} {index})", f"({b}.{op} {index})"
        words.append(f"{a}.toList = {b}")
    if len(set(words)) != 62 or len(set(boundaries.values())) != 25:
        raise ValueError("family size mismatch")
    for i, stmt in enumerate(words + list(boundaries.values())):
        lines.extend([f"theorem witness{i} : {stmt} := by simp_array_slices",
                      f"#print axioms witness{i}"])
    src = ("\n".join(lines) + "\n").encode()
    out = run("87 named checks", [lean, "-j1", "--stdin"], source=src, local=True)
    found = re.findall(r"^'witness(\d+)' depends on axioms: \[([^\]]*)\]$", out, re.M)
    if {int(i) for i, _ in found} != set(range(87)) or len(out.splitlines()) != 87:
        raise ValueError(out)
    if any(set(names.split(", ")) - {"propext", "Classical.choice", "Quot.sound"}
           for _, names in found):
        raise ValueError("unknown proof dependency")


with tempfile.TemporaryDirectory(dir=args.scratch.resolve(), prefix="check-") as tmp:
    wd = Path(tmp)
    env["TMPDIR"] = tmp
    for name, data in files.items():
        out = wd / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    run("manifest", ["sha256sum", "-c", "SHA256SUMS"])
    direct = run("plain direct", [lean, "-j1", "Direct.lean"], 1)
    failures = [int(i) for i in re.findall(r"^Direct.lean:(\d+):\d+: error:", direct, re.M)]
    target = dict(stock=[8, 12, 17, 20], pr=[11, 14, 16, 18, 21, 25],
                  A=[12, 17, 19, 20, 25], B=[14, 16, 18, 19, 20, 25])[args.profile]
    if sorted(failures) != target or not direct.endswith("Bool.true : Bool\n"):
        raise ValueError(direct)
    driver = json.loads(run("direct driver", [sys.executable, "-B", "direct.py", lean, args.profile]))
    if driver["local"] or driver["failed"] != target or driver["clean"]["status"]:
        raise ValueError("wrong profile")
    if args.profile in ("stock", "A", "B"):
        end = files["End.lean"]
        expected = ([7, 11] if args.profile == "B" else
                    [] if "e02a140080b8" in version else [11])
        log = run("minimal import", [lean, "-j1", "End.lean"], int(bool(expected)))
        if ([int(i) for i in re.findall(r"^End.lean:(\d+):\d+: error:", log, re.M)] != expected
                or log.count("⊢ List.drop xs.size xs.toList = []") != len(expected)):
            raise ValueError(log)
        extended = end.replace(b"import Init.Data.Array.Lemmas",
                               b"import Init.Data.Array.Lemmas\nimport Init.Data.List.TakeDrop")
        success("list import", ["--stdin"], source=extended)
    if args.profile == "stock":
        run("package driver", [sys.executable, "-B", "check.py", lean])
        success("README build", ["-o", "ArraySlice.olean", "ArraySlice.lean"])
        success("README examples", ["Examples.lean"], local=True)
        success("README second build", ["-o", "DirectSlices.olean", "DirectSlices.lean"])
        success("README both tools", ["TryBoth.lean"], local=True)
        blocks = re.findall(br"```lean\n([^\x60]*)```", files["README.md"])
        if len(blocks) != 1:
            raise ValueError("expected one README Lean example")
        success("README verbatim", ["--stdin"], source=blocks[0], local=True)
        imported = files["Direct.lean"].replace(b"import Init", b"import ArraySlice")
        opened = imported.replace(b"\n\nexample ", b"\nopen scoped ArraySlice\nexample ", 1)
        both = re.sub(br"^-- Independent probes[^\n]*\nimport ArraySlice",
                      b"import ArraySlice\nimport DirectSlices", imported, flags=re.M)
        scopes = both.replace(b"\n\nexample ", b"\nopen scoped ArraySlice DirectSlices\nexample ", 1)
        for name, src in [("imported", imported), ("opened", opened),
                          ("both imported", both), ("both opened", scopes)]:
            x = run(name, [lean, "-j1", "--stdin"], 1, source=src, local=True)
            if x != direct.replace("Direct.lean:", "<stdin>:"):
                raise ValueError("changed default simp diagnostics")
        # Check the order-sensitive fallback in TryBoth and the second tool in isolation.
        sample = files["TryBoth.lean"]
        needle = b"first | simp_via_list | simp_array_slices"
        if sample.count(needle) != 1:
            raise ValueError("missing pop probe")
        success("pop staged", ["--stdin"], source=sample.replace(needle, b"simp_array_slices"), local=True)
        fail = run("pop direct", [lean, "-j1", "--stdin"], 1,
                   source=sample.replace(needle, b"simp_via_list"), local=True)
        line = 1 + sample.split(needle, 1)[0].count(b"\n")
        if (fail.count("error:") != 1 or f"<stdin>:{line}:" not in fail
                or "error: unsolved goals" not in fail):
            raise ValueError(fail)
        extra = (b"import DirectSlices\nopen scoped DirectSlices\n"
                 b"variable {a : Type u} (xs : Array a) (i j k : Nat)\n"
                 b"example : (((xs.drop i).extract j k).take i).toList = "
                 b"((xs.toList.drop i).extract j k).take i := by simp_via_list\n")
        success("second tool alone", ["--stdin"], source=extra, local=True)
        challenge()
    for name, data in files.items():
        if (wd / name).read_bytes() != data:
            raise ValueError(f"modified input {name}")
if wd.exists():
    raise RuntimeError("temporary workspace survived")
print(json.dumps(record, ensure_ascii=False, indent=2))

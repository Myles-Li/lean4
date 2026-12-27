"""Compare the installed proof of the ByteArray migration across three builds."""
# SPDX-License-Identifier: MIT
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
for label in ("stock", "suffix", "narrow"):
    parser.add_argument(label, type=Path)
args = parser.parse_args()
name = "ByteArray.append_eq_fastAppend"
source = f"""import Init
example : @ByteArray.append = @ByteArray.fastAppend := {name}
#print axioms {name}
set_option pp.proofs true in
#print {name}
"""
print(source)
exports = []
with tempfile.TemporaryDirectory(prefix="slice-append-") as root:
    for role, lean in vars(args).items():
        binary = lean.absolute()
        env = dict(os.environ, PATH=str(binary.parent) + os.pathsep + os.environ["PATH"],
                   LEAN_NUM_THREADS="1")
        env.pop("LEAN_PATH", None)
        env.pop("LEAN_SYSROOT", None)

        def run(tool, *params, src=None):
            print("$", tool, *params)
            result = subprocess.run([binary.with_name(tool), *params], cwd=root, env=env,
                                    input=src, timeout=120, capture_output=True, check=True)
            if result.stderr:
                raise SystemExit(result.stderr.decode("utf8", errors="replace"))
            print("Exit 0")
            return result.stdout

        print(role)
        print(run("lean", "--version").decode("utf8").strip())
        for path in ("Array/Lemmas.olean", "ByteArray/Basic.olean", "ByteArray/Basic.olean.private"):
            data = (binary.parent.parent / "lib/lean/Init/Data" / path).read_bytes()
            print(path, "SHA-256", sha256(data).hexdigest())
        proof = run("lean", "-j1", "--stdin", src=source.encode()).decode("utf8")
        ax = f"'{name}' depends on axioms: [propext, Classical.choice, Quot.sound]"
        if ax not in proof or "sorry" in proof or "warning:" in proof:
            raise SystemExit("Unexpected diagnostics or axiom list")
        print(ax)
        for marker in ("Array.toList_drop_eq_drop", "List.drop_eq_nil_of_le"):
            present = marker in proof
            print("Printed proof references", marker, present)
            if present != (role == "narrow"):
                raise SystemExit("Unexpected migrated proof")
        export = run("leanexport", "Init", "--", name)
        if not export:
            raise SystemExit("Empty export")
        print("Export bytes", len(export), "SHA-256", sha256(export).hexdigest())
        exports.append(sha256(export).digest())
        Path(root, "append.ndjson").write_bytes(export)
        run("leanchecker", "--silent", "--from-export", "append.ndjson")
if not exports[0] == exports[1] != exports[2]:
    raise SystemExit("Unexpected export comparison")
print("PASS")

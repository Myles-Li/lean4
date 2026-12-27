"""Check the installed rule statements and replay their actual proof dependencies."""
# SPDX-License-Identifier: MIT
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile

RULES = {
    "take_size_sub_drop_toList":
        "{i : Nat} : (xs.toList.drop i).take (xs.size - i) = xs.toList.drop i",
    "toList_drop_eq_drop":
        "{i : Nat} : (xs.drop i).toList = xs.toList.drop i",
    "toList_take_extract":
        "{i j k : Nat} : ((xs.extract i j).take k).toList = (xs.extract i j).toList.take k",
    "toList_take_eq_take":
        "{i : Nat} : (xs.take i).toList = xs.toList.take i",
}

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("lean", type=Path)
parser.add_argument("mode", choices=("suffix", "narrow", "staged"))
args = parser.parse_args()
binary = args.lean.absolute()
env = dict(os.environ, LEAN_NUM_THREADS="1", LEAN_PATH=".")
env["PATH"] = str(binary.parent) + os.pathsep + env["PATH"]


def run(*cmd, export=None):
    print("$", " ".join(cmd) + ((" > " + export) if export else ""))
    process = subprocess.run([binary.with_name(cmd[0]), *cmd[1:]], cwd=tmp, env=env,
                             capture_output=True, timeout=120)
    if process.stderr or process.returncode:
        raise SystemExit((process.stderr + process.stdout).decode("utf8", errors="replace"))
    if export:
        if not process.stdout:
            raise SystemExit("Empty export")
        Path(tmp, export).write_bytes(process.stdout)
        print("Export bytes", len(process.stdout), "SHA-256", sha256(process.stdout).hexdigest())
    else:
        out = process.stdout.decode("utf8")
        print(out, end="")
        if "sorry" in out or "warning:" in out or "error:" in out:
            raise SystemExit("Unexpected diagnostic")
    print("Exit 0")
    return process.stdout.decode("utf8") if not export else ""


with tempfile.TemporaryDirectory(prefix="slice-rules-") as tmp:
    run("lean", "--version")
    print("Mode", args.mode)
    lib = binary.parent.parent / "lib/lean/Init/Data/Array/Lemmas.olean"
    print("Array.Lemmas.olean SHA-256", sha256(lib.read_bytes()).hexdigest())
    staged = args.mode == "staged"
    if staged:
        path = Path(__file__).resolve().parent.parent / "fix/staged/ArraySlice.lean"
        data = path.read_bytes()
        print("ArraySlice.lean SHA-256", sha256(data).hexdigest())
        Path(tmp, "ArraySlice.lean").write_bytes(data)
        run("lean", "-j1", "-o", "ArraySlice.olean", "ArraySlice.lean")
    ns = "ArraySlice" if staged else "Array"
    lines = ["import ArraySlice" if staged else "import Init", "universe u"]
    targets = []
    number = {"suffix": 1, "narrow": 3, "staged": 4}[args.mode]
    for name, statement in list(RULES.items())[:number]:
        lines.append(f"theorem Audit.{name} {{α : Type u}} {{xs : Array α}} "
                     f"{statement} := {ns}.{name}")
        lines.append(f"#print axioms Audit.{name}")
        targets.append("Audit." + name)
    if staged:
        lines += ["open scoped ArraySlice",
                  "theorem Audit.mixed {α : Type u} (xs : Array α) (i j : Nat) :",
                  "    ((xs.drop i).take j).toList = (xs.toList.drop i).take j := by",
                  "  simp_array_slices", "#print axioms Audit.mixed"]
        targets.append("Audit.mixed")
    source = "\n".join(lines) + "\n"
    print(source, end="")
    Path(tmp, "Audit.lean").write_text(source, encoding="utf8")
    log = run("lean", "-j1", "-o", "Audit.olean", "Audit.lean")
    for name in targets:
        lines = [line for line in log.splitlines() if line.startswith(f"'{name}' ")]
        if len(lines) != 1 or lines[0].split("'", 2)[-1] not in {
                " does not depend on any axioms",
                " depends on axioms: [propext]",
                " depends on axioms: [propext, Classical.choice, Quot.sound]"}:
            raise SystemExit("Unexpected axioms for " + name)
    run("leanexport", "Audit", "--", *targets, export="rules.ndjson")
    run("leanchecker", "--silent", "--from-export", "rules.ndjson")
print("PASS")

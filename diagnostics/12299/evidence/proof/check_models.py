"""Recheck both input models, then require the audit to cover all depths."""
# SPDX-License-Identifier: MIT
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("lean", type=Path, help="path to the Lean executable")
parser.add_argument("--export-replay", action="store_true",
                    help="replay all named model claims with the source build's own tools")
args = parser.parse_args()
here = Path(__file__).resolve().parent
env = dict(os.environ, LEAN_NUM_THREADS="1")
env["LEAN_PATH"] = "." + (os.pathsep + env["LEAN_PATH"] if env.get("LEAN_PATH") else "")


def run(*args_, status=0):
    print("$ lean", *args_)
    p = subprocess.run([args.lean.absolute(), *args_], cwd=tmp, env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=120)
    print(p.stdout + p.stderr, end="")
    print("Exit", p.returncode)
    if p.returncode != status or p.stderr or "warning:" in p.stdout:
        raise SystemExit("Unexpected Lean status or output")
    return p.stdout


def build(name, src, status=0):
    print(name, "SHA-256 (LF)", sha256(src.encode()).hexdigest())
    Path(tmp, name + ".lean").write_text(src, encoding="utf-8")
    log = run("-j1", "-o", name + ".olean", name + ".lean", status=status)
    if status == 0 and ("sorry" in log or "error:" in log):
        raise SystemExit("Unexpected diagnostic or dependency")
    return log


with tempfile.TemporaryDirectory(prefix="models-") as tmp:
    run("--version")
    for path in (here.parent / "normal/SliceTermination.lean", here.parent / "cost/Growth.lean"):
        build(path.stem, path.read_text(encoding="utf-8"))
    source = (here / "ModelAudit.lean").read_text(encoding="utf-8")
    correct = build("ModelAudit", source)
    if ("'ModelAudit.collapse' does not depend on any axioms" not in correct or
            "'ModelAudit.accepted' depends on axioms: [propext, Classical.choice, Quot.sound]"
            not in correct):
        raise SystemExit("Unexpected axioms")
    weak = source.replace("accepted : Claim := allDepths", "accepted : Claim := oneDepth")
    error = build("FirstOnly", weak, status=1)
    if not (error.count("error:") == 1 and "Type mismatch" in error and
            "oneDepth" in error and "AtDepth 0" in error and "Claim" in error):
        raise SystemExit("The restricted proof failed for the wrong reason")
    if build("ModelAudit", source) != correct:
        raise SystemExit("Axiom list changed on replay")
    if args.export_replay:
        if env["LEAN_PATH"] != ".":
            raise SystemExit("Select the source build's own library")
        binary = args.lean.absolute()
        env["PATH"] = str(binary.parent) + os.pathsep + env["PATH"]
        lib = binary.parent.parent / "lib/lean/Init/Data/Array/Lemmas.olean"
        print("Array.Lemmas.olean SHA-256", sha256(lib.read_bytes()).hexdigest())
        targets = ["SlicePhase.accepted", "SlicePhase.rejected", "SlicePhase.twoTerminalForms",
                   "SliceGrowth.sizes", "SliceGrowth.meaning", "ModelAudit.accepted"]
        print("$ leanexport ModelAudit --", *targets, "> models.ndjson")
        proc = subprocess.run([binary.with_name("leanexport"), "ModelAudit", "--", *targets],
                              cwd=tmp, env=env, capture_output=True, timeout=120, check=True)
        if proc.stderr or not proc.stdout:
            raise SystemExit("Unexpected diagnostics or empty export")
        Path(tmp, "models.ndjson").write_bytes(proc.stdout)
        print("Exit 0")
        print("Export bytes", len(proc.stdout), "SHA-256", sha256(proc.stdout).hexdigest())
        print("$ leanchecker --silent --from-export models.ndjson")
        subprocess.run([binary.with_name("leanchecker"), "--silent", "--from-export",
                        "models.ndjson"], cwd=tmp, env=env, check=True, timeout=120)
        print("Exit 0")
print("PASS")

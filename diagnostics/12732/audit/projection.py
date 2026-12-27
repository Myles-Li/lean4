#!/usr/bin/env python3
"""Compile the positive model and replay two deliberately broken copies in memory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
MODEL = HERE.parent / "model" / "Projection.lean"
AUDIT = HERE / "ProjectionAudit.lean"
PATCH = HERE.parent / "fix" / "lean-12732.patch"
NAMES = ["Projection12732.project_run", "Audit12732.accept", "Audit12732.check_both"]
AXIOMS = "[propext, Classical.choice, Quot.sound]"
PRINTS = [f"'{name}' depends on axioms: {AXIOMS}" for name in NAMES]
CLEAN = '["absent/Bool", "Nat/Nat", "Nat/Nat", "duplicate"]'


def require(good, details):
    if not good:
        raise RuntimeError(details)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def exercise(prefix, folder, record):
    env = dict(PATH=str(prefix / "bin") + ":" + os.defpath, TMPDIR=str(folder),
               HOME=str(folder), LEAN_PATH=str(folder), LEAN_NUM_THREADS="2", LC_ALL="C.UTF-8")

    def execute(args, *, source=None, output=None, status=0):
        result = subprocess.run(args, cwd=folder, env=env, text=True, input=source,
                                stdout=output or subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
        messages = (result.stdout or "") + result.stderr
        require(result.returncode == status, messages)
        row = dict(argv=args, exit=result.returncode, messages=messages)
        if source is not None:
            row["input_sha256"] = digest(source.encode())
        record["steps"].append(row)
        return messages

    execute(["lean", "--version"])
    lean = ["lean", "-j2", "-DwarningAsError=true"]
    for file, expected in [(MODEL, PRINTS[:1]), (AUDIT, PRINTS[1:] + [CLEAN])]:
        (folder / file.name).write_bytes(file.read_bytes())
        log = execute(lean + ["-o", file.stem + ".olean", file.name])
        require(log.splitlines() == expected, log)
    exported = folder / "audit.export"
    with exported.open("w") as stream:
        execute(["leanexport", "ProjectionAudit", "--", *NAMES], output=stream)
    blob = exported.read_bytes()
    require(all(n.split(".")[-1].encode() in blob for n in NAMES), "Missing export")
    record["export"] = {"size": len(blob), "sha256": digest(blob)}
    execute(["leanchecker", "--from-export", exported.name])

    source = MODEL.read_text()
    audit = AUDIT.read_text()
    require(audit.startswith("import Projection\n"), "Unexpected import")
    combined = source + audit.removeprefix("import Projection\n")
    before = "⟨r.all.insert w.key w.decl, some (view r)⟩"
    require(combined.count(before) == 1, "Expected exactly one update site")
    clean = execute(lean + ["--stdin"], source=combined)
    require(clean.splitlines() == PRINTS + [CLEAN], clean)
    changes = {
        "pollute": ("⟨r.all.insert w.key w.decl, some ((view r).insert w.key w.decl)⟩",
                    '["Bool/Bool", "duplicate", "Nat/Nat", "duplicate"]', 2),
        "corrupt_raw": ("⟨r.all.insert w.key { w.decl with defValue := .ofNat 9 }, some (view r)⟩",
                        '["absent/Nat", "Nat/Nat", "Nat/Nat", "duplicate"]', 1),
    }
    for label, (after, observed, failures) in changes.items():
        mutated = combined.replace(before, after)
        log = execute(lean + ["--stdin"], source=mutated, status=1)
        record["steps"][-1].update(mutation=label, original=before, changed=after)
        errors = re.findall(r"(?m)^<stdin>:(\d+):\d+: error.*$", log)
        require(len(errors) == failures and log.count("case cons.true.false") == failures and
                log.count("Tactic `rfl` failed") == failures and log.splitlines()[-1] == observed, log)
        if label == "pollute":
            require(int(errors[0]) <= len(source.splitlines()) < int(errors[1]), log)
        else:
            require(int(errors[0]) > len(source.splitlines()) and
                    all(a in log for a in PRINTS[:2]), log)
    restored = execute(lean + ["--stdin"], source=combined)
    require(restored == clean, restored)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("prefix", type=Path, help="stock Lean installation with leanexport and leanchecker")
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    require(not args.out.exists(), "Use a fresh output file")
    args.work.mkdir(parents=True, exist_ok=True)
    files = [MODEL, AUDIT, PATCH, Path(__file__)]
    report = dict(files={f.name: digest(f.read_bytes()) for f in files}, steps=[])
    marker = b"diff --git a/src/Lean/Data/Options.lean b/src/Lean/Data/Options.lean\n"
    fragment = PATCH.read_bytes().split(marker)[1].split(b"\ndiff --git ")[0]
    report["options_diff_sha256"] = digest(fragment)
    require(report["options_diff_sha256"] ==
            "77bc6647ae43ce4bb6b69bcdc0c8673824f4e39989437984572538389c8ebcc8",
            "Review the changed Options.lean diff against the model before relying on this audit")
    with tempfile.TemporaryDirectory(dir=args.work.resolve()) as path:
        exercise(args.prefix.resolve(), Path(path), report)
        text = json.dumps(report, ensure_ascii=False, indent=2)
        text = text.replace(path, "<work>").replace(str(args.prefix.resolve()), "<prefix>")
        args.out.write_text(text + "\n")
    print("Positive cases and kernel replay passed. Both negative controls failed as expected.")


if __name__ == "__main__":
    main()

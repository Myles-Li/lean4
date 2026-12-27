# SPDX-License-Identifier: MIT
"""Test the scoped tactic and ordinary simp after importing its module."""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from cases import HEADER, TRAILER, attempt_line, manifest, named
from certify import with_axioms
from run import audit, compare, require, run


INITIAL_SHA = "27166cccef9a06a86fad958e14e3f6de288f8a72443a3705166011ceceb0ab99"
MODULE_SHA = "95f805b6a33827c15ce38d4bbb3194503a803f618a94cc431a91a187250c32fc"
STAGED_SHA = "fc86fd89cc3a049720a39765e4bd01ea24e9a0abec2d3bff85f92b6c75e5c1d4"
IMPORTED = HEADER.replace("import Init", "import Init\nimport ArraySlice\nopen scoped ArraySlice")
LEMMAS = ["ArraySlice." + lemma for lemma in ("toList_take_extract", "toList_take_eq_take",
                                           "toList_drop_eq_drop", "take_size_sub_drop_toList")]


def declarations(split, tactic):
    lines = {}
    for name, c in named(split).items():
        if tactic and c.group.startswith("shape_"):
            continue
        text = attempt_line(name, c)
        if tactic:
            require(text.endswith(":= by simp\n"), "unexpected proof script")
            text = text.replace(":= by simp\n", ":= by simp_array_slices\n")
        lines[name] = text
    return lines


def check(lean, env, base, tactic):
    split = base["split"]
    entries = named(split)
    lines = declarations(split, tactic)
    report = run(lean, IMPORTED + "".join(lines.values()) + TRAILER, env)
    require(report["exit"] == 1, "expected negative controls")
    rows = dict(enumerate(lines, len(IMPORTED.splitlines()) + 1))
    status = dict.fromkeys(lines, "closed")
    for msg in report["messages"]:
        if msg["severity"] == "information" and msg["data"].startswith("Nat.succ "):
            continue
        n = rows.get(msg["pos"]["line"])
        require(n and msg["severity"] == "error" and status[n] == "closed", msg)
        require(msg["pos"]["column"] >= lines[n].index(":= by"), msg)
        if msg["kind"] == "Tactic.unsolvedGoals" and msg["data"].startswith("unsolved goals"):
            status[n] = "open"
        elif msg["data"] == "`simp` made no progress":
            status[n] = "no_progress"
        elif entries[n].group.startswith("shape_") and msg["data"].startswith("Type mismatch\n  h\n"):
            status[n] = "other_shape"
        else:
            raise ValueError(msg)
    negatives = [n for n in lines if entries[n].group == "negative"]
    require(len(negatives) == 4 and all(status[n] != "closed" for n in negatives), "bad controls")
    accepted = [n for n in lines if status[n] == "closed"]
    text = IMPORTED + "".join(lines[n] for n in accepted)
    replay = run(lean, with_axioms(text, LEMMAS + accepted), env)
    replay["axioms"] = audit(replay, LEMMAS + accepted)
    result = dict(attempts=report, replay=replay, statuses=status)
    if not tactic:
        result["identical_statuses"] = status == base["statuses"]
        def normalize(messages, delta):
            return sorted((m["pos"]["line"] - delta, m["severity"], m["kind"], m["data"])
                          for m in messages)
        result["identical_diagnostics"] = (
            normalize(report["messages"], 2) == normalize(base["attempts"]["messages"], 0))
        print("ordinary simp", len(status), "cases, same statuses", result["identical_statuses"],
              "same diagnostics", result["identical_diagnostics"])
    else:
        equations = set(lines) - set(negatives)
        old = {n for n in equations if base["statuses"][n] == "closed"}
        new = set(accepted)
        result["gained"] = sorted(new - old)
        result["lost"] = sorted(old - new)
        print("true equations", len(old), "->", len(new), "/", len(equations),
              "gained", len(new-old), "lost", sorted(old-new), "false claims rejected", len(negatives))
        result["groups"] = {}
        for group in sorted({entries[n].group for n in equations}):
            items = {n for n in equations if entries[n].group == group}
            counts = dict(total=len(items), before=len(items & old), after=len(items & new))
            result["groups"][group] = counts
            print(group, counts)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lean", required=True)
    ap.add_argument("--base", type=Path, required=True, help="unmodified Lean report from run.py")
    ap.add_argument("--module", type=Path, required=True, help="the frozen ArraySlice.lean")
    ap.add_argument("--tmp", type=Path, help="parent directory for a temporary build")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    require(not args.out.exists(), "choose a new output file")
    expected = json.loads(Path(__file__).with_name("freeze.json").read_text(encoding="utf-8"))
    require(manifest() == expected, "test source changed")
    base = json.loads(args.base.read_text(encoding="utf-8"))
    require("local_trim" not in base, "use the unmodified baseline")
    with contextlib.redirect_stdout(io.StringIO()):
        compare(base["split"], base, base)
    version = subprocess.check_output([args.lean, "--version"]).decode().strip()
    require(version == base["version"], "different baseline compiler")
    module = args.module.read_bytes()
    digest = hashlib.sha256(module).hexdigest()
    allowed = [MODULE_SHA, INITIAL_SHA, STAGED_SHA] if base["split"] == "dev" else [MODULE_SHA, STAGED_SHA]
    require(digest in allowed, "ArraySlice.lean changed")
    result = dict(version=version, split=base["split"], module_sha256=digest,
                  baseline_sha256=base["attempts"]["input_sha256"])
    with TemporaryDirectory(dir=args.tmp) as root:
        directory = Path(root).resolve()
        (directory / "ArraySlice.lean").write_bytes(module)
        env = os.environ.copy()
        env["LEAN_PATH"] = str(directory) + (os.pathsep + env["LEAN_PATH"] if env.get("LEAN_PATH") else "")
        cmd = ["-j1", "-o", "ArraySlice.olean", "ArraySlice.lean"]
        p = subprocess.run([args.lean, *cmd], env=env, cwd=directory, capture_output=True, timeout=180)
        require(p.returncode == 0 and not p.stdout and not p.stderr, (p.returncode, p.stdout, p.stderr))
        result["compile"] = dict(args=cmd, exit=p.returncode, stdout="", stderr="")
        result["ordinary"] = check(args.lean, env, base, False)
        result["tactic"] = check(args.lean, env, base, True)
    args.out.write_bytes((json.dumps(result, ensure_ascii=False, indent=1) + "\n").encode())


if __name__ == "__main__":
    main()

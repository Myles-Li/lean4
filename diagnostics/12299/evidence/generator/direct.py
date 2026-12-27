# SPDX-License-Identifier: MIT
"""Independent replay for DirectSlices on the two earlier batches and the new one."""
import argparse
import contextlib
import io
import json
import os
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from cases import HEADER, TRAILER, attempt_line, named, manifest
from certify import with_axioms
from run import audit, compare, require, run, validate

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "extra"))
from family import build, freeze, inputs
from verified import corrected

SHA = "777794e11ae3041bfdad0f74a9a26249f6be25bab5759655aac5a672d52fb836"
OPEN = HEADER.replace("import Init", "import Init\nimport DirectSlices\nopen scoped DirectSlices")


def reference(split, base):
    if split == "extra":
        frozen = json.loads((HERE / "extra" / "freeze.json").read_text(encoding="utf-8"))
        require(frozen == freeze() == base["frozen"], "extra inputs changed")
        text, names = corrected()
        validate(base["validity"], text)
        audit(base["validity"], names)
        validate(base["attempts"], inputs())
        return {n: c for n, (c, _) in build().items()}
    require("local_trim" not in base, "stock comparison required")
    require(manifest() == json.loads((HERE / "freeze.json").read_text(encoding="utf-8")), "source drift")
    with contextlib.redirect_stdout(io.StringIO()):
        compare(split, base, base)
    return named(split)


def lines(cases, use_tactic):
    out = {}
    for n, c in cases.items():
        if use_tactic and c.group.startswith("shape_"):
            continue
        text = attempt_line(n, c)
        if use_tactic:
            require(text.endswith(":= by simp\n"), "wrong proof")
            text = text.replace(":= by simp\n", ":= by simp_via_list\n")
        out[n] = text
    return out


def outcomes(report, cases, decls):
    require(report["exit"] == 1, "expected failures")
    result = dict.fromkeys(decls, "closed")
    names = dict(enumerate(decls, len(OPEN.splitlines()) + 1))
    for msg in report["messages"]:
        if msg["severity"] == "information" and msg["data"].startswith("Nat.succ "):
            continue
        n = names.get(msg["pos"]["line"])
        require(n and result[n] == "closed" and msg["severity"] == "error", msg)
        require(msg["pos"]["column"] >= decls[n].index(":= by"), msg)
        if msg["kind"] == "Tactic.unsolvedGoals" and msg["data"].startswith("unsolved goals"):
            result[n] = "open"
        elif msg["data"] == "`simp` made no progress":
            result[n] = "no_progress"
        elif cases[n].group.startswith("shape_") and msg["data"].startswith("Type mismatch\n  h\n"):
            result[n] = "other_shape"
        else:
            raise ValueError(msg)
    bad = [n for n in result if cases[n].group == "negative"]
    require(len(bad) == 4 and all(result[n] != "closed" for n in bad), "negative control")
    return result


def check(lean, env, base, cases, use_tactic):
    decls = lines(cases, use_tactic)
    report = run(lean, OPEN + "".join(decls.values()) + TRAILER, env)
    status = outcomes(report, cases, decls)
    accepted = [n for n in decls if status[n] == "closed"]
    text = OPEN + "".join(decls[n] for n in accepted)
    replay = run(lean, with_axioms(text, accepted), env)
    replay["axioms"] = audit(replay, accepted)
    result = dict(attempts=report, replay=replay, statuses=status)
    if use_tactic:
        old = {n for n in decls if base["statuses"][n] == "closed"}
        result["gained"] = sorted(set(accepted) - old)
        result["lost"] = sorted(old - set(accepted))
        print(len(old), "->", len(accepted), "/", len(decls) - 4, "false claims rejected 4/4")
        print("gained", result["gained"], "lost", result["lost"])
    else:
        result["identical_statuses"] = status == base["statuses"]
        def normalize(data, offset):
            return sorted((m["pos"]["line"] - offset, m["severity"], m["kind"], m["data"])
                          for m in data["messages"])
        result["identical_diagnostics"] = normalize(report, 2) == normalize(base["attempts"], 0)
        print("ordinary", len(decls), "same statuses", result["identical_statuses"],
              "same diagnostics", result["identical_diagnostics"])
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("split", choices=["extra", "dev", "held"])
    ap.add_argument("--lean", required=True)
    ap.add_argument("--base", required=True, type=Path)
    ap.add_argument("--module", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--tmp", type=Path)
    args = ap.parse_args()
    require(not args.out.exists(), "choose a new output file")
    raw = args.module.read_bytes()
    require(sha256(raw).hexdigest() == SHA, "changed tactic source")
    base = json.loads(args.base.read_text(encoding="utf-8"))
    version = subprocess.check_output([args.lean, "--version"]).decode().strip()
    require(base["version"] == version, "different Lean version")
    cases = reference(args.split, base)
    result = dict(version=version, module_sha256=SHA, split=args.split,
                  baseline_sha256=base["attempts"]["input_sha256"])
    with TemporaryDirectory(dir=args.tmp) as tmp:
        directory = Path(tmp).resolve()
        (directory / "DirectSlices.lean").write_bytes(raw)
        env = os.environ.copy()
        env["LEAN_PATH"] = str(directory) + (os.pathsep + env["LEAN_PATH"] if env.get("LEAN_PATH") else "")
        cmd = ["-j1", "-o", "DirectSlices.olean", "DirectSlices.lean"]
        p = subprocess.run([args.lean, *cmd], env=env, cwd=directory, capture_output=True, timeout=180)
        require(p.returncode == 0 and not p.stderr and not p.stdout, (p.returncode, p.stderr, p.stdout))
        result["compile"] = dict(args=cmd, exit=0, stdout="", stderr="")
        result["ordinary"] = check(args.lean, env, base, cases, False)
        result["tactic"] = check(args.lean, env, base, cases, True)
    args.out.write_bytes((json.dumps(result, ensure_ascii=False, indent=1) + "\n").encode())


if __name__ == "__main__":
    main()

# SPDX-License-Identifier: MIT
"""Post hoc replay of the second-pass experiment. Without --lean, only inspect inputs."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
G = HERE.parent
sys.path.insert(0, str(G))
from cases import TRAILER
from certify import with_axioms
from direct import OPEN, SHA, lines, outcomes, reference
from run import audit, require, run, validate


LATE = "b8b48ee6b64c7d99ca0dbe9b425be19a1555cfd9d65029f4a4ee3b913ff71aec"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def variant(path):
    original = path.read_bytes()
    require(sha256(original).hexdigest() == SHA, "wrong original DirectSlices module")
    require(original.count(b"<;> simp\n") == 1, "unexpected number of replacements")
    changed = original.replace(b"<;> simp\n", "<;> simp [↓ List.length_take, List.dropLast_eq_take]\n".encode())
    previous = load(G.parent / "fix" / "direct-10a199ed.json")["runs"]["late"]
    require(sha256(changed).hexdigest() == previous["module_sha256"] == LATE, "variant drift")
    return changed


def prepare(split):
    prefix = "extra/" if split == "extra" else split + "-"
    stock = load(G / (prefix + "stock.json"))
    original = load(G / (prefix + "direct.json"))
    require(original["module_sha256"] == SHA, "comparison module")
    entries = reference(split, stock)
    decls = lines(entries, True)
    src = OPEN + "".join(decls.values()) + TRAILER
    previous = original["tactic"]
    validate(previous["attempts"], src)
    states = outcomes(previous["attempts"], entries, decls)
    require(states == previous["statuses"], "original outcomes inconsistent with diagnostics")
    success = [n for n in decls if states[n] == "closed"]
    text = with_axioms(OPEN + "".join(decls[n] for n in success), success)
    validate(previous["replay"], text)
    audit(previous["replay"], success)
    expected = {n for n in decls if entries[n].group != "negative"}
    require(len(expected) == {"dev": 72, "held": 80, "extra": 36}[split], "bad denominator")
    require(set(success) == expected and len(decls) - len(expected) == 4, "wrong original passing cases")
    print(split, len(expected), "equations plus four false controls", sha256(src.encode()).hexdigest())
    return dict(version=stock["version"], entries=entries, decls=decls, src=src,
                original=set(success), expected=expected)


def check(data, lean, env):
    src, decls = data["src"], data["decls"]
    attempts = run(lean, src, env)
    states = outcomes(attempts, data["entries"], decls)
    success = [n for n in decls if states[n] == "closed"]
    now = set(success)
    text = with_axioms(OPEN + "".join(decls[n] for n in success), success)
    replay = run(lean, text, env)
    axioms = audit(replay, success)
    # Preserve every failed goal, including the four deliberate controls.
    rows = dict(enumerate(decls, len(OPEN.splitlines()) + 1))
    failures = {}
    for msg in attempts["messages"]:
        if msg["severity"] != "error":
            continue
        n = rows[msg["pos"]["line"]]
        failures[n] = dict(group=data["entries"][n].group, declaration=decls[n].strip(),
                           status=states[n], diagnostic=msg)
    require(set(failures) == set(decls) - now, "incomplete diagnostics")
    return dict(true=len(data["expected"]), closed=len(success),
                controls=len(decls) - len(data["expected"]), false_closed=len(now - data["expected"]),
                gained=sorted(now - data["original"]), lost=sorted(data["original"] - now),
                attempts=dict(args=attempts["args"], exit=attempts["exit"],
                              input_sha256=attempts["input_sha256"], failures=failures),
                replay=dict(args=replay["args"], exit=replay["exit"], input_sha256=replay["input_sha256"],
                            proof_count=len(success), axioms=axioms,
                            reports=Counter(m["data"].split("' ")[-1] for m in replay["messages"]
                                            if m["data"].startswith("'"))))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--module", type=Path, default=G.parents[1] / "compat" / "DirectSlices.lean")
    ap.add_argument("--lean", type=Path, help="stock Lean executable")
    ap.add_argument("--tmp", type=Path, help="temporary build parent")
    ap.add_argument("--out", type=Path, help="new JSON report")
    args = ap.parse_args()
    changed = variant(args.module)
    ready = {s: prepare(s) for s in ("dev", "held", "extra")}
    print("variant SHA-256", LATE)
    if args.lean is None:
        return
    require(args.out and not args.out.exists(), "specify a fresh --out")
    lean = str(args.lean.resolve())
    version = subprocess.check_output([lean, "--version"]).decode().strip()
    require(all(d["version"] == version for d in ready.values()), "different Lean version")
    result = dict(design="post hoc", version=version, original_module_sha256=SHA, module_sha256=LATE)
    with TemporaryDirectory(dir=args.tmp) as temp:
        directory = Path(temp).resolve()
        (directory / "DirectSlices.lean").write_bytes(changed)
        env = dict(os.environ, LEAN_PATH=str(directory), LEAN_NUM_THREADS="1")
        cmd = ["-j1", "-DwarningAsError=true", "-o", "DirectSlices.olean", "DirectSlices.lean"]
        p = subprocess.run([lean, *cmd], env=env, cwd=directory, capture_output=True, timeout=180)
        require(p.returncode == 0 and not p.stdout and not p.stderr, (p.returncode, p.stdout, p.stderr))
        result["compile"] = dict(args=cmd, exit=0, stdout="", stderr="")
        for split, data in ready.items():
            r = result[split] = check(data, lean, env)
            print(split, r["closed"], "/", r["true"], "lost", r["lost"],
                  "false accepted", r["false_closed"])
    with args.out.open("x", encoding="utf-8", newline="\n") as file:
        print(json.dumps(result, ensure_ascii=False, indent=1), file=file)


if __name__ == "__main__":
    main()

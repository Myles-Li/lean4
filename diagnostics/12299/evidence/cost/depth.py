#!/usr/bin/env python3
"""Separate success, failure and proof-size probes for the scoped tactics."""
# SPDX-License-Identifier: MIT
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from measure import HERE, expression, library_sha, sha, trial
from optin import CASES, DIGEST, DIRECT, DIRECT_DIGEST, HEADER, MODULE, prepare


DEPTHS = (8, 16, 32)
TACTICS = {
    "explicit": "simp only [↓ ArraySlice.toList_drop_eq_drop, List.drop_drop]",
    "staged": "simp_array_slices",
    "direct": "simp_via_list",
}


def header():
    base = (HERE / "Probe.lean").read_text(encoding="utf8")
    base = base.replace("import Lean", "import Lean\nimport ArraySlice\nimport DirectSlices")
    return base + "\n" + (HERE / "Depth.lean.in").read_text(encoding="utf8") + "\n"


def statements(instrument):
    src = header() if instrument else HEADER
    for d in DEPTHS:
        ids = [f"i{k}" for k in range(d)]
        stmt = (f"example (xs : Array Nat) ({' '.join(ids)} : Nat) : "
                f"{expression('drop', d)} = xs.toList.drop ({' + '.join(ids)}) := by ")
        for label, tactic in TACTICS.items():
            tag = f"depth_hb {label}_{d} => " if instrument else ""
            src += stmt + tag + tactic + "\n"
    return src


def failed(lean, path, tag, stmt, tactic):
    src = header() + f"example (xs : Array Nat) {stmt} := by depth_hb {tag} => {tactic}\n"
    cp = subprocess.run([lean, "-j1", "--stdin"], env={**os.environ, "LEAN_PATH": path},
                        input=src, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
    m = re.findall(rf"^FAILED {tag} (\d+)$", cp.stdout, re.M)
    if cp.returncode != 1 or cp.stdout.count("error: unsolved goals") != 1 or len(m) != 1:
        raise ValueError(cp.stdout)
    return dict(sha256=sha(src), exit_code=cp.returncode, heartbeats_raw=int(m[0]), log=cp.stdout)


def run(lean, path):
    bare = statements(False)
    _, out = trial(lean, path, bare)
    if out.strip():
        raise ValueError(out)
    src = statements(True)
    _, out = trial(lean, path, src)
    rows = []
    keys = [f"{label}_{d}" for d in DEPTHS for label in TACTICS]
    for key, line in zip(keys, out.splitlines(), strict=True):
        status, name, raw, gt, gd, pt, pd = line.split()
        if (status, name) != ("PROVED", key):
            raise ValueError(line)
        rows.append(dict(case=name, heartbeats_raw=int(raw), goal_tree=int(gt),
                         goal_dag=int(gd), proof_tree=int(pt), proof_dag=int(pd)))
    bad = "(i : Nat) : (xs.drop i).toList = xs.toList"
    negative = failed(lean, path, "falseGoal", bad, "simp_via_list")
    witness = """theorem counterexample :
    ((#[17] : Array Nat).drop 1).toList ≠ (#[17] : Array Nat).toList := by decide
#print axioms counterexample
"""
    _, deps = trial(lean, path, witness)
    if "counterexample" not in deps or "sorry" in deps:
        raise ValueError(deps)
    pop = failed(lean, path, "pop", CASES["pop"][0], "simp_via_list")
    return dict(version=subprocess.check_output([lean, "--version"], text=True).strip(),
                array_lemmas_olean_sha256=library_sha(lean, ""), staged_sha256=DIGEST,
                direct_sha256=DIRECT_DIGEST, plain_sha256=sha(bare), probe_sha256=sha(src),
                solved=rows, failed_pop=pop, false_goal=negative, witness=witness, axioms=deps)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lean", default="lean")
    p.add_argument("--module", type=Path, default=MODULE)
    p.add_argument("--direct", type=Path, default=DIRECT)
    p.add_argument("--scratch", type=Path)
    p.add_argument("--emit", choices=("plain", "probe"))
    args = p.parse_args()
    if args.emit:
        print(statements(args.emit == "probe"), end="")
        return
    with tempfile.TemporaryDirectory(dir=args.scratch) as temp:
        root = Path(temp).resolve()
        path = prepare(args.lean, args.module, root)
        prepare(args.lean, args.direct, root, "DirectSlices", DIRECT_DIGEST)
        print(json.dumps(run(args.lean, path), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

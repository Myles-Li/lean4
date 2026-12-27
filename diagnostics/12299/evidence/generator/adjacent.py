# SPDX-License-Identifier: MIT
"""Follow-up on dev_007, intentionally separate from the frozen test."""
import argparse
import json
from pathlib import Path
from cases import Case, HEADER, TRAILER, attempt_line
from certify import with_axioms
from run import audit, prelude, require, run


def goals():
    for stem, u in (("plain", "a"), ("prefix", "(a.take i)"),
                    ("suffix", "(a.drop i)"), ("segment", "(a.extract i j)")):
        for suffix, delta, finish in (("full", "", ""), ("extra", " + 1", ""), ("pop", " - 1", ".pop")):
            goal = Case(suffix, f"({u}.take ({u}.size{delta})).toList", f"{u}{finish}.toList")
            yield f"{stem}_{suffix}", goal


def verify(lean):
    steps = dict(full="Array.extract_size",
                 extra="Array.extract_of_size_lt (Nat.lt_succ_self _), Array.extract_size",
                 pop="Array.extract_eq_pop rfl")
    text = HEADER
    names = []
    for n, c in goals():
        text += f"theorem {n} {c.statement()} := by rw [Array.take_eq_extract, {steps[c.group]}]\n"
        names.append(n)
    report = run(lean, with_axioms(text, names))
    report["axioms"] = audit(report, names)
    return report


def inputs(phase):
    head = prelude("dev", phase)
    return head, {n: attempt_line(n, c) for n, c in goals()}


def measure(lean, phase):
    head, attempts = inputs(phase)
    text = head + "".join(attempts.values()) + TRAILER
    report = run(lean, text)
    lines = dict(enumerate(attempts, len(head.splitlines()) + 1))
    errors = set()
    for msg in report["messages"]:
        if msg["severity"] == "information" and msg["data"].startswith("Nat.succ "):
            continue
        name = lines.get(msg["pos"]["line"])
        require(name and msg["severity"] == "error" and msg["kind"] == "Tactic.unsolvedGoals", msg)
        errors.add(name)
    require(report["exit"] == int(bool(errors)), report["exit"])
    accepted = [n for n in attempts if n not in errors]
    replay = run(lean, with_axioms(head + "".join(attempts[n] for n in accepted), accepted))
    replay["axioms"] = audit(replay, accepted)
    print(phase or "default", len(accepted), "/", len(attempts), "open", sorted(errors))
    return dict(attempts=report, closed=accepted, replay=replay)


if __name__ == "__main__":
    import subprocess
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lean", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--explore", action="store_true", help="also inject local rules, on stock Lean only")
    args = ap.parse_args()
    require(not args.out.exists(), "choose a new output file")
    data = dict(version=subprocess.check_output([args.lean, "--version"]).decode().strip(),
                validity=verify(args.lean), default=measure(args.lean, None))
    if args.explore:
        for phase in ["narrow", "pre", "bound", "protected"]:
            data[phase] = measure(args.lean, phase)
    args.out.write_bytes((json.dumps(data, ensure_ascii=False, indent=1) + "\n").encode())

# SPDX-License-Identifier: MIT
"""Run the frozen cases against one Lean environment at a time."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

from cases import HEADER, attempt_line, manifest, named, source
from certify import LEMMAS, certificate, with_axioms


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def prelude(split, phase):
    if not phase:
        return HEADER
    if split == "dev" and phase == "only-post":
        return prelude(split, "only").replace("attribute [local simp ↓]", "attribute [local simp]")
    if split == "dev" and phase == "only":
        return HEADER + """
theorem checkTrim {xs : Array α} {i : Nat} :
    (xs.toList.drop i).take (xs.size - i) = xs.toList.drop i :=
  List.take_of_length_le (by simp)
attribute [local simp ↓] checkTrim
"""
    if split == "dev" and phase == "protected":
        return prelude(split, "bound") + """
theorem checkPop (u : Array α) :
    List.take (u.size - 1) u.toList = u.toList.dropLast := by
  rw [List.dropLast_eq_take, Array.length_toList]
attribute [local simp ↓] checkPop
"""
    if split == "dev" and phase == "narrow":
        return HEADER + """
namespace Array
@[simp ↓] theorem toList_take_extract {xs : Array α} {i j k : Nat} :
    ((xs.extract i j).take k).toList = (xs.extract i j).toList.take k := by
  simp only [take_eq_extract, toList_extract, List.extract_eq_take_drop, Nat.sub_zero, List.drop_zero]

@[simp ↓] theorem toList_drop_eq_drop {xs : Array α} {i : Nat} :
    (xs.drop i).toList = xs.toList.drop i := by
  rw [drop_eq_extract, toList_extract]
  exact List.drop_eq_extract.symm

@[simp ↓] theorem take_size_sub_drop_toList {xs : Array α} {i : Nat} :
    (xs.toList.drop i).take (xs.size - i) = xs.toList.drop i :=
  List.take_of_length_le (by simp)
end Array
"""
    require(split == "dev" and phase in ("pre", "post", "bound"), "local exploration is development-only")
    arrow = "" if phase == "post" else " ↓"
    text = HEADER + LEMMAS + f"""
theorem checkTrim (u : Array α) (m : Nat) :
    List.take (u.size - m) (List.drop m u.toList) = List.drop m u.toList := by
  apply List.take_of_length_le
  rw [List.length_drop, Array.length_toList]
  exact Nat.le_refl _
attribute [local simp ↓] checkDrop checkTake
attribute [local simp{arrow}] checkTrim
"""
    if phase == "bound":
        text += """
theorem checkOverflow (u : Array α) (m : Nat) (h : u.size < m) :
    List.take m u.toList = u.toList := by
  apply List.take_of_length_le
  rw [Array.length_toList]
  exact Nat.le_of_lt h
attribute [local simp ↓] checkOverflow
"""
    return text


def inputs(split, phase):
    return prelude(split, phase) + source(split)[len(HEADER):]


def run(lean, text, env=None):
    args = ["-j1", "--stdin", "--json"]
    p = subprocess.run([lean] + args, input=text.encode(), capture_output=True, timeout=180, env=env)
    require(p.returncode in (0, 1) and not p.stderr, (p.returncode, p.stderr.decode()))
    messages = list(map(json.loads, p.stdout.decode().splitlines()))
    result = dict(args=args, input_sha256=hashlib.sha256(text.encode()).hexdigest(),
                  exit=p.returncode, messages=messages)
    validate(result, text)
    return result


def validate(report, text):
    require(report["args"] == ["-j1", "--stdin", "--json"], "unexpected arguments")
    require(report["input_sha256"] == hashlib.sha256(text.encode()).hexdigest(), "input digest mismatch")
    eof = [m for m in report["messages"] if m["data"].startswith("Nat.succ (n : Nat) : Nat")]
    require(len(eof) == 1 and eof[0]["pos"]["line"] == len(text.splitlines()), "missing final #check")


def audit(report, names):
    """A clean process must accept every named proof and report all its axioms."""
    errors = [m for m in report["messages"] if m["severity"] != "information"]
    require(report["exit"] == 0 and not errors, errors)
    found = {}
    for msg in report["messages"]:
        line = msg["data"]
        if line.startswith("Nat.succ "):
            continue
        m = re.fullmatch(r"'([.\w]+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]+)\])", line)
        require(m and m[1] not in found, line)
        axs = set(m[2].split(", ")) if m[2] else set()
        require(axs <= {"propext", "Classical.choice", "Quot.sound"}, line)
        found[m[1]] = axs
    require(set(found) == set(names), "missing or unexpected proof")
    return sorted(set().union(*found.values()))


def classify(split, report, phase=None):
    entries = named(split)
    statuses = dict.fromkeys(entries, "closed")
    lines = inputs(split, phase).splitlines()
    by_line = dict(enumerate(entries, len(prelude(split, phase).splitlines()) + 1))
    require(report["exit"] == 1, "expected deliberate failures")
    for msg in report["messages"]:
        if msg["severity"] == "information" and msg["data"].startswith("Nat.succ "):
            continue
        row = msg["pos"]["line"]
        name = by_line.get(row)
        require(name and msg["severity"] == "error" and statuses[name] == "closed", msg)
        require(msg["pos"]["column"] >= lines[row - 1].index(":= by"), msg)
        if msg["kind"] == "Tactic.unsolvedGoals" and msg["data"].startswith("unsolved goals"):
            statuses[name] = "open"
        elif msg["data"] == "`simp` made no progress":
            statuses[name] = "no_progress"
        elif entries[name].group.startswith("shape_") and msg["data"].startswith("Type mismatch\n  h\n"):
            statuses[name] = "other_shape"
        else:
            raise ValueError(msg)
    for name, case in entries.items():
        require(case.group != "negative" or statuses[name] != "closed", "false positive " + name)
    return statuses


def measure(split, lean, phase):
    version = subprocess.check_output([lean, "--version"]).decode().strip()
    valid, names = certificate(split)
    validity = run(lean, valid)
    validity["axioms"] = audit(validity, names)
    attempts = run(lean, inputs(split, phase))
    statuses = classify(split, attempts, phase)
    entries = named(split)
    successes = [n for n in entries if statuses[n] == "closed"]
    text = prelude(split, phase) + "".join(attempt_line(n, entries[n]) for n in successes)
    replay = run(lean, with_axioms(text, successes))
    replay["axioms"] = audit(replay, successes)
    result = dict(version=version, split=split, validity=validity, attempts=attempts,
                  replay=replay, statuses=statuses)
    if phase:
        result["local_trim"] = phase
    return result


def compare(split, first, second):
    entries = named(split)
    a, b = first["statuses"], second["statuses"]
    for r in (first, second):
        require(r["split"] == split and set(r["statuses"]) == set(entries), "mismatched inputs")
        phase = r.get("local_trim")
        validate(r["attempts"], inputs(split, phase))
        require(classify(split, r["attempts"], phase) == r["statuses"], "report disagrees with diagnostics")
        accepted = [n for n in entries if r["statuses"][n] == "closed"]
        text = prelude(split, phase) + "".join(attempt_line(n, entries[n]) for n in accepted)
        for stage, (src, names) in [("validity", certificate(split)),
                                    ("replay", (with_axioms(text, accepted), accepted))]:
            validate(r[stage], src)
            require(audit(r[stage], names) == r[stage]["axioms"], "inconsistent axiom report")
    true = [n for n, c in entries.items() if c.group not in {"shape_drop", "shape_old", "negative"}]
    print("group\ttotal\tbefore_closed\tafter_closed\tgains\tlosses")
    for group in sorted({c.group for c in entries.values()}) + ["all_true_equations"]:
        names = true if group == "all_true_equations" else [n for n, c in entries.items() if c.group == group]
        old = {n for n in names if a[n] == "closed"}
        new = {n for n in names if b[n] == "closed"}
        print(group, len(names), len(old), len(new), ",".join(sorted(new - old)) or "-",
              ",".join(sorted(old - new)) or "-", sep="\t")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["dev", "held"])
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--emit", choices=["attempts", "validity"])
    actions.add_argument("--compare", nargs=2, type=Path, metavar=("OLD", "NEW"))
    actions.add_argument("--lean")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--local-trim", choices=["pre", "post", "bound", "narrow", "protected", "only", "only-post"],
                        help="explore injected rules in dev only")
    args = parser.parse_args()
    expected = json.loads(Path(__file__).with_name("freeze.json").read_text(encoding="utf-8"))
    require(manifest() == expected, "generated corpus differs from freeze.json")
    if args.emit:
        text = inputs(args.split, args.local_trim) if args.emit == "attempts" else certificate(args.split)[0]
        sys.stdout.buffer.write(text.encode())
    elif args.compare:
        compare(args.split, *(json.loads(p.read_text(encoding="utf-8")) for p in args.compare))
    else:
        require(args.out and not args.out.exists(), "choose an unused --out file")
        result = measure(args.split, args.lean, args.local_trim)
        args.out.write_bytes((json.dumps(result, ensure_ascii=False, indent=1) + "\n").encode())
        print(result["version"], args.split, Counter(result["statuses"].values()))
        compare(args.split, result, result)


if __name__ == "__main__":
    main()

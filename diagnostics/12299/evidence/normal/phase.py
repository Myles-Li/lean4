#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare simp strategies under stock Init. Pass --actual for the imported library alone."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

HEAD = """variable {α : Type} (xs : Array α) (i j k : Nat) (ys : List α) (f : List α → Nat)
"""
THEOREMS = """namespace Phase12299
theorem ds {α : Type} {xs : Array α} {i : Nat} :
    (xs.drop i).toList = xs.toList.drop i := by
  simp only [Array.drop_eq_extract, Array.toList_extract, List.extract_eq_take_drop]
  exact List.take_of_length_le (by simp)
theorem ts {α : Type} {xs : Array α} {i : Nat} :
    (xs.take i).toList = xs.toList.take i := by simp
theorem cut {α : Type} {xs : Array α} {i : Nat} :
    (xs.toList.drop i).take (xs.size - i) = xs.toList.drop i :=
  List.take_of_length_le (by simp)
theorem td {α : Type} {xs : Array α} :
    xs.toList.take xs.size = xs.toList := List.take_of_length_le (by simp)
theorem dd {α : Type} {xs : Array α} :
    xs.toList.drop xs.size = [] := List.drop_of_length_le (by simp)
theorem dst {α : Type} {xs : Array α} {i : Nat} :
    (xs.extract i xs.size).toList = xs.toList.drop i := ds
theorem tst {α : Type} {xs : Array α} {i : Nat} :
    (xs.extract 0 i).toList = xs.toList.take i := ts
theorem dt {α : Type} {xs : Array α} {i : Nat} :
    xs.drop i = xs.extract i xs.size := rfl
theorem tt {α : Type} {xs : Array α} {i : Nat} :
    xs.take i = xs.extract 0 i := rfl
theorem edge {α : Type} {xs : Array α} {i j : Nat} :
    (xs.extract i j).toList = xs.toList.extract i j := Array.toList_extract
theorem round {α : Type} {xs : Array α} :
    xs.toList.toArray = xs := rfl
theorem tx {α : Type} {xs : Array α} {i j k : Nat} :
    ((xs.extract i j).take k).toList = (xs.extract i j).toList.take k :=
  Array.toList_extract
theorem knit (i n : Nat) : min (i + (n - i)) n = n := by omega
theorem bound (i n : Nat) : n ≤ i + (n - i) := Nat.sub_le_iff_le_add'.mp (Nat.le_refl _)
theorem onlySelf {α : Type} (ys : List α) {i : Nat} :
    ys.take i = ys ↔ ys.length ≤ i := by
  constructor
  · intro h
    have q := congrArg List.length h
    rw [List.length_take] at q
    omega
  · exact List.take_of_length_le
"""
LOW = """attribute [-simp] Array.drop_eq_extract Array.take_eq_extract
attribute [local simp low] dt tt
"""
POST = """attribute [local simp] ds ts
"""
PRE = """attribute [local simp ↓] ds ts
"""
COND = """attribute [local simp] List.take_of_length_le
"""
COND_LOW = """attribute [local simp low] List.take_of_length_le
"""
TRIM = """attribute [local simp] cut
"""
EXTRACT = """attribute [-simp] Array.toList_extract
attribute [local simp ↓] edge
"""
SIZES = """attribute [local simp] dd td
"""
TO_ARRAY = """attribute [-simp] Array.toArray_toList
attribute [local simp ↓] round
"""
MERGE = """attribute [local simp] List.take_take List.drop_take Nat.sub_sub Nat.add_sub_add_left
attribute [local simp ←] Nat.sub_min_sub_right
"""
NARROW = """attribute [local simp ↓] tx ds cut
"""
STRATEGIES = {
    "stock": "",
    "iff": "attribute [local simp] onlySelf\n",
    "post": POST,
    "high_post": "attribute [local simp high] ds ts\n",
    "low_post": LOW + POST,
    "conditional": COND,
    "low_conditional": COND_LOW,
    "low_post_conditional": LOW + POST + COND,
    "pre": PRE,
    "pre_conditional": PRE + COND,
    "pre_low_conditional": PRE + COND_LOW,
    "pre_trim": PRE + TRIM,
    "pre_trim_round": PRE + TRIM + TO_ARRAY,
    "pre_trim_sizes": PRE + TRIM + SIZES,
    "pre_trim_sizes_round": PRE + TRIM + SIZES + TO_ARRAY,
    "extract_pre_trim": EXTRACT + TRIM,
    "extract_pre_conditional": EXTRACT + COND,
    "exact_pre_trim": "attribute [local simp ↓] dst tst\n" + TRIM,
    "trim": TRIM,
    "trim_bound": TRIM + "attribute [local simp] bound\n",
    "trim_merge": TRIM + MERGE,
    "narrow": NARROW,
    "narrow_bridge": NARROW + "attribute [local simp] knit\n",
    "narrow_bound": NARROW + "attribute [local simp] bound\n",
    "narrow_round": NARROW + TO_ARRAY,
}

# D and T read from left to right. Each row is one independent goal.
CASES = {
    "D": "(xs.drop i).toList = xs.toList.drop i",
    "D_under_f": "f (xs.drop i).toList = f (xs.toList.drop i)",
    "D_under_f_old": "f (xs.drop i).toList = f ((xs.toList.drop i).take (xs.size - i))",
    "T": "(xs.take i).toList = xs.toList.take i",
    "DD": "((xs.drop i).drop j).toList = xs.toList.drop (i + j)",
    "DT": "((xs.drop i).take j).toList = (xs.toList.drop i).take j",
    "TD": "((xs.take i).drop j).toList = (xs.toList.take i).drop j",
    "TT": "((xs.take i).take j).toList = (xs.toList.take i).take j",
    "DDD": "(((xs.drop i).drop j).drop k).toList = ((xs.toList.drop i).drop j).drop k",
    "TTD": "(((xs.take i).take j).drop k).toList = ((xs.toList.take i).take j).drop k",
    "D_oversize": "(xs.drop (xs.size + 1)).toList = []",
    "T_oversize": "(xs.take (xs.size + 1)).toList = xs.toList",
    "T_pop": "(xs.take (xs.size - 1)).toList = xs.pop.toList",
    "D_size": "(xs.drop xs.size).toList = []",
    "T_size": "(xs.take xs.size).toList = xs.toList",
    "D_size_map": "((xs.map id).drop (xs.map id).size).toList = []",
    "D_size_inner": "((xs.take i).drop (xs.take i).size).toList = []",
    "T_size_inner": "((xs.drop i).take (xs.drop i).size).toList = (xs.drop i).toList",
    "D_round": "(xs.drop i).toList.toArray = xs.drop i",
    "T_round": "(xs.take i).toList.toArray = xs.take i",
    "round_map": "(xs.map id).toList.toArray = xs",
    "D_as_take": "(xs.drop i).toList = (xs.toList.drop i).take (xs.size - i)",
    "D_as_extract": "(xs.drop i).toList = (xs.extract i xs.size).toList",
    "T_as_extract": "(xs.take i).toList = (xs.extract 0 i).toList",
    "D_size_of_extract": "(xs.extract i xs.size).toList = xs.toList.drop i",
    "DD_as_extract": "((xs.drop i).drop j).toList = (xs.extract (i + j) (min (i + (xs.size - i)) xs.size)).toList",
    "DT_as_extract": "((xs.drop i).take j).toList = (xs.extract i (min (i + j) xs.size)).toList",
    "TD_as_extract": "((xs.take i).drop j).toList = (xs.extract j (min (min i xs.size) i)).toList",
    "TT_as_extract": "((xs.take i).take j).toList = (xs.extract 0 (min j i)).toList",
    "EX_D": "((xs.extract i j).drop k).toList = ((xs.extract i j).toList.drop k)",
    "D_EX": "((xs.drop i).extract j k).toList = (xs.toList.drop i).extract j k",
    "EX_D_as_extract": "((xs.extract i j).drop k).toList = (xs.extract (i + k) (min (i + (min j xs.size - i)) j)).toList",
    "D_EX_as_extract": "((xs.drop i).extract j k).toList = (xs.extract (i + j) (min (i + k) xs.size)).toList",
    "list_oversize": "ys.take (ys.length + 1) = ys",
    "list_old": "(ys.drop i).take (ys.length - i) = ys.drop i",
    "old_drop_twice": "((xs.toList.drop i).take (xs.size - i)).drop (xs.size - i) = []",
    "pure_drop_twice": "((ys.drop i).take (ys.length - i)).drop (ys.length - i) = []",
    "array_drop": "xs.drop i = xs.extract i xs.size",
    "array_size": "(xs.drop i).size = xs.size - i",
}


def render(strategies, actual=False, trace=None):
    lines = HEAD.splitlines() if actual else (HEAD + THEOREMS).splitlines()
    by_line = {}
    for name, attrs in strategies.items():
        lines.append(f"section {name}")
        lines.extend(attrs.splitlines())
        for key, body in CASES.items():
            if trace and trace != key:
                continue
            if trace:
                lines.append("set_option trace.Meta.Tactic.simp.rewrite true in")
            lines.append(f"example : {body} := by simp")
            by_line[len(lines)] = (name, key)
        lines.append(f"end {name}")
    if not actual:
        lines.append("end Phase12299")
    return "\n".join(lines) + "\n", by_line


def run(lean, source, by_line):
    p = subprocess.run([lean, "-j1", "--json", "--stdin"], input=source, text=True,
                       capture_output=True, timeout=180, encoding="utf-8")
    if p.returncode not in (0, 1) or p.stderr:
        raise RuntimeError(f"unexpected Lean exit {p.returncode}: {p.stderr}")
    failures = {}
    for msg in map(json.loads, p.stdout.splitlines()):
        if msg["severity"] != "error":
            raise RuntimeError(msg)
        line = msg["pos"]["line"]
        data = msg["data"]
        if line not in by_line or not (data.startswith("unsolved goals") or "made no progress" in data):
            raise RuntimeError(msg)
        case = by_line[line]
        if case in failures:
            raise RuntimeError(f"two errors in {case}")
        failures[case] = data.split("⊢ ")[-1].strip()
    if bool(failures) != bool(p.returncode):
        raise RuntimeError("Lean diagnostics disagree with exit code")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", default="lean")
    parser.add_argument("--actual", action="store_true")
    parser.add_argument("--source", help="print the Lean input of the named strategy and exit")
    parser.add_argument("--trace", choices=CASES, help="include only one example with --source")
    parser.add_argument("--select", nargs="+", choices=STRATEGIES, help="restrict local strategies")
    parser.add_argument("--details", action="store_true", help="emit residual goals instead of matrix")
    parser.add_argument("--check", type=Path, help="fail on any difference from a saved table")
    args = parser.parse_args()
    strategies = {"imported": ""} if args.actual else STRATEGIES
    if args.select:
        if args.actual:
            parser.error("--select and --actual are mutually exclusive")
        strategies = {name: STRATEGIES[name] for name in args.select}
    if args.trace and not args.source:
        parser.error("--trace requires --source")
    if args.source:
        if args.source not in strategies:
            parser.error("unknown strategy")
        source, _ = render({args.source: strategies[args.source]}, args.actual, args.trace)
        sys.stdout.write(source)
        return
    failures = {}
    for name, attrs in strategies.items():
        source, by_line = render({name: attrs}, args.actual)
        failures.update(run(args.lean, source, by_line))
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n", delimiter="\t")
    if args.details:
        writer.writerow(["strategy", "case", "residual"])
        for (name, key), msg in sorted(failures.items()):
            writer.writerow([name, key, msg])
    else:
        writer.writerow(["case", *strategies])
        for key in CASES:
            writer.writerow([key, *["-" if (n, key) in failures else "+" for n in strategies]])
    if args.check and args.check.read_text(encoding="utf-8") != out.getvalue():
        raise SystemExit("phase table mismatch")
    sys.stdout.write(out.getvalue())


if __name__ == "__main__":
    main()

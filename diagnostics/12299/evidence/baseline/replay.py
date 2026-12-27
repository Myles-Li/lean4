#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay #12299, local rule comparisons and two fixed development suites."""
from __future__ import annotations
import argparse
from collections import defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent
PILOT = {
    "p1_drop": "(xs.drop i).toList = xs.toList.drop i",
    "p2_take": "(xs.take i).toList = xs.toList.take i",
    "p3_dd": "((xs.drop i).drop j).toList = xs.toList.drop (i+j)",
    "p4_dt": "((xs.drop i).take j).toList = (xs.toList.drop i).take j",
    "p5_td": "((xs.take i).drop j).toList = (xs.toList.take i).drop j",
    "p6_old": "(xs.drop i).toList = List.take (xs.size - i) (List.drop i xs.toList)",
    "p7_extract": "(xs.extract i xs.size).toList = (xs.drop i).toList",
    "p8_size": "(xs.drop i).size = xs.size - i",
}
CONTROLS = {
    "extract_drop": "xs.drop i = xs.extract i xs.size",
    "extract_take": "xs.take i = xs.extract 0 i",
    "size_take": "(xs.take i).size = min i xs.size",
    "suffix": "(xs.extract i xs.size).toList = xs.toList.drop i",
    "round_trip": "xs.toList.toArray = xs",
    "round_drop": "(xs.drop i).toList.toArray = xs.drop i",
    "round_take": "(xs.take i).toList.toArray = xs.take i",
}


def chain(word):
    left, right = "xs", "xs.toList"
    for k, op in enumerate(word):
        suffix = f".{'drop' if op == 'D' else 'take'} n{k}"
        left, right = f"({left}{suffix})", f"({right}{suffix})"
    return f"{left}.toList = {right}"


WORDS = {"".join(w): chain(w) for n in range(1, 6) for w in product("DT", repeat=n)}


def legacy(word):
    """Use the nested extract endpoints as an explicit old-style right side."""
    start, end, arr = "0", None, "xs"
    for j, c in enumerate(word):
        idx = f"n{j}"
        stop = f"{arr}.size" if c == "D" else idx
        end = stop if end is None else f"(min ({start} + {stop}) {end})"
        if c == "D":
            start = idx if start == "0" else f"({start} + {idx})"
            arr = f"({arr}.drop {idx})"
        else:
            arr = f"({arr}.take {idx})"
    return f"{arr}.toList = List.take ({end} - {start}) (List.drop {start} xs.toList)"


LEGACY = {w: legacy(w) for w in WORDS}
GROUPS = {"pilot": PILOT, "chains": WORDS, "controls": CONTROLS}
CASES = PILOT | WORDS | CONTROLS
if len(WORDS) != 62 or len(CASES) != 77:
    raise RuntimeError("unexpected family size or duplicate labels")

# Trial declarations use test names to avoid colliding with downstream APIs.
TRIAL = """theorem tryDrop {α : Type} {a : Array α} {i : Nat} :
    (a.drop i).toList = a.toList.drop i := by
  simp only [Array.drop_eq_extract, Array.toList_extract, List.extract_eq_take_drop]
  exact List.take_of_length_le (by simp)
theorem tryTake {α : Type} {a : Array α} {i : Nat} :
    (a.take i).toList = a.toList.take i := by simp
theorem tryTrim {α : Type} {a : Array α} {i : Nat} :
    List.take (a.size - i) (List.drop i a.toList) = List.drop i a.toList :=
  List.take_of_length_le (by simp)
"""
OFF = "attribute [-simp] Array.drop_eq_extract Array.take_eq_extract\n"
POST = "attribute [local simp] tryDrop tryTake\n"
PRE = "attribute [local simp ↓] tryDrop tryTake\n"
DROP = "attribute [local simp ↓] tryDrop\n"
TRIM = "attribute [local simp] tryTrim\n"
MODES = {
    "default": "", "remove": OFF, "author": OFF + POST,
    "post": POST, "post_trim": POST + TRIM, "trim": TRIM,
    "pre_drop": DROP, "pre_drop_trim": DROP + TRIM,
    "pre": PRE, "pre_trim": PRE + TRIM,
}
EARLY_TRIM = """@[simp ↓] theorem tryTrim {α : Type u} {a : Array α} {i : Nat} :
    List.take (a.size - i) (List.drop i a.toList) = List.drop i a.toList :=
  List.take_of_length_le (by simp)
"""
MINIMUM = """@[simp] theorem tryMin (i n : Nat) : min (i + (n - i)) n = n := by omega
"""
TRIM_MODES = {
    "default": "", "minimum": MINIMUM, "early_trim": EARLY_TRIM,
    "early_trim_min": EARLY_TRIM + MINIMUM,
}


def require(test, message):
    if not test:
        raise RuntimeError(message)


def invoke(args, name, source, structured=False):
    if args.inputs:
        args.inputs.mkdir(parents=True, exist_ok=True)
        (args.inputs / f"{name}.lean").write_bytes(source.encode())
    cmd = [args.lean, "-j1", "--stdin"] + (["--json"] if structured else [])
    run = subprocess.run(cmd, input=source, encoding="utf-8", capture_output=True, timeout=120)
    require(run.returncode in (0, 1) and not run.stderr, f"{name}: {run}")
    data = {"input_sha256": sha256(source.encode()).hexdigest(), "exit": run.returncode}
    if structured:
        return data, [json.loads(row) for row in run.stdout.splitlines()]
    require((run.returncode == 0) == ("error:" not in run.stdout), f"{name}: {run}")
    return data | {"output": run.stdout.splitlines()}


def collect(args, mode, rules, catalog):
    groups = {"legacy": LEGACY} if args.legacy else GROUPS
    cases = LEGACY if args.legacy else CASES
    prefix = (TRIAL if rules and not args.trim_study else "") + rules
    if args.old:
        prefix = prefix.replace("List.extract_eq_take_drop", "List.extract_eq_drop_take")
    header = prefix + "variable {α : Type} (xs : Array α) (i j n0 n1 n2 n3 n4 : Nat)\n"
    if args.trim_study or args.legacy or args.universal:
        header = header.replace("{α : Type}", "{α : Type u}")
    lines = {idx: key for idx, key in enumerate(cases, start=header.count("\n") + 1)}
    src = header + "".join(f"example : {eq} := by simp\n" for eq in cases.values())
    src += "theorem endMarker : True := trivial\n#print axioms endMarker\n"
    result, messages = invoke(args, mode, src, True)
    failures = {}
    marker = 0
    for m in messages:
        line, data = m["pos"]["line"], m["data"]
        if m["severity"] == "information" and "endMarker" in data:
            marker += 1
            continue
        require(m["severity"] == "error" and line in lines, f"{mode}: {m}")
        require(data.startswith("unsolved goals") or "simp` made no progress" in data
                or "simp' made no progress" in data, f"{mode}: {m}")
        key = lines[line]
        require(key not in failures, f"duplicate diagnostics on {mode}/{key}")
        failures[key] = catalog.setdefault(data, f"e{len(catalog) + 1}")
    require(marker == 1 and result["exit"] == int(bool(failures)), f"{mode}: incomplete run")
    # Recheck every reported pass in a separate, error-free Lean process.
    positive = {k: v for k, v in cases.items() if k not in failures}
    clean = header + "".join(f"theorem test_{k} : {eq} := by simp\n" for k, eq in positive.items())
    names = [k for k in ("tryDrop", "tryTake", "tryTrim", "tryMin") if f"theorem {k} " in prefix]
    names += ["test_" + k for k in positive]
    clean += "".join(f"#print axioms {k}\n" for k in names)
    cert, messages = invoke(args, mode + "_success", clean, True)
    require(cert["exit"] == 0 and len(messages) == len(names), f"{mode}: {messages}")
    axioms = defaultdict(list)
    for m, name in zip(messages, names):
        declaration, sep, body = m["data"].partition("' ")
        require(m["severity"] == "information" and sep and declaration == "'" + name, m)
        allowed = {"propext", "Classical.choice", "Quot.sound"}
        dep = body.removeprefix("depends on axioms: [").removesuffix("]").split(", ")
        require(body == "does not depend on any axioms" or set(dep) <= allowed, m)
        axioms[body].append(name)
    cert["axioms"] = dict(axioms)
    result["success_only"] = cert
    result["failures"] = failures
    result["passed"] = {k: len(set(group) & positive.keys()) for k, group in groups.items()}
    if args.trim_study or mode in ("default", "post", "pre", "pre_trim", "author", "trim"):
        shape = (HERE / "Shape.lean").read_text(encoding="utf-8")
        # The pilot used Type 0. Keep it unchanged, and test the universe
        # mismatch separately against the same polymorphic input.
        if mode == "pre_trim":
            result["type_u_with_type_zero_rules"] = invoke(args, "mono", prefix + shape)
            polymorphic = prefix.replace("{α : Type}", "{α : Type u}")
            result["type_u_with_type_u_rules"] = invoke(args, "poly", polymorphic + shape)
        if rules and not args.trim_study:
            shape = shape.replace("{α : Type u}", "{α : Type}")
        result["shape"] = invoke(args, mode + "_shape", prefix + shape)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", default="lean", help="Lean executable")
    suite = parser.add_mutually_exclusive_group()
    suite.add_argument("--default-only", action="store_true", help="Skip local rule experiments")
    suite.add_argument("--universal", action="store_true", help="Default library, Type u matrix")
    suite.add_argument("--trim-study", action="store_true", help="Separate Type u cleanup comparison")
    parser.add_argument("--legacy", action="store_true", help="Use the 62 expanded targets, Type u")
    parser.add_argument("--inputs", type=Path, help="Retain the Lean inputs in this directory")
    dest = parser.add_mutually_exclusive_group()
    dest.add_argument("--out", type=Path, help="Write the report as JSON")
    dest.add_argument("--check", type=Path, help="Require a match to an existing JSON report")
    args = parser.parse_args()
    if args.universal:
        args.default_only = True
    report = {arg[2:]: subprocess.check_output([args.lean, arg], encoding="utf-8").strip()
              for arg in ("--version", "--githash")}
    args.old = report["githash"] == "e02a140080b8d7d4b598bffa23fb8bdf6e95e8eb"
    for item in ("Issue", "Target"):
        report[item] = invoke(args, item, (HERE / (item + ".lean")).read_text(encoding="utf-8"))
    report["totals"] = {"legacy": len(LEGACY)} if args.legacy else {k: len(v) for k, v in GROUPS.items()}
    catalog = {}
    modes = TRIM_MODES if args.trim_study else MODES
    if args.legacy:
        trial = TRIAL.replace("{α : Type}", "{α : Type u}") + PRE + TRIM
        modes = (TRIM_MODES | {"pilot_pre_trim": trial}) if args.trim_study else {"default": ""}
    report["runs"] = {k: collect(args, k, v, catalog) for k, v in modes.items()
                      if not args.default_only or k == "default"}
    report["errors"] = {v: k for k, v in catalog.items()}
    print(report["version"], file=sys.stderr)
    print("mode              " + "  ".join(report["totals"]), file=sys.stderr)
    for mode, row in report["runs"].items():
        print(f"{mode:17}", *(f"{n:2}/{report['totals'][k]:<3}" for k, n in row["passed"].items()),
              file=sys.stderr)
    if args.check:
        expected = json.loads(args.check.read_text(encoding="utf-8"))
        require(report == expected, "report mismatch, use --out and compare the two JSON files")
        print("Matched", args.check, file=sys.stderr)
    else:
        data = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
        if args.out:
            args.out.write_bytes(data.encode())
        else:
            sys.stdout.write(data)


if __name__ == "__main__":
    main()

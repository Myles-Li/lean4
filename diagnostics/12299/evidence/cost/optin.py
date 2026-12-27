#!/usr/bin/env python3
"""Compare explicit proofs and two scoped tactics under one stock build."""
# SPDX-License-Identifier: MIT
import argparse
import json
import os
from pathlib import Path
import platform
from statistics import median
import subprocess
import tempfile

from measure import HERE, library_sha, run_order, sha, timing_environment, trial


MODULE = HERE.parent / "fix/staged/ArraySlice.lean"
DIGEST = "fc86fd89cc3a049720a39765e4bd01ea24e9a0abec2d3bff85f92b6c75e5c1d4"
DIRECT = HERE.parent.parent / "compat/DirectSlices.lean"
DIRECT_DIGEST = "777794e11ae3041bfdad0f74a9a26249f6be25bab5759655aac5a672d52fb836"
CASES = {
    "single": (
        "(i : Nat) : (xs.drop i).toList = xs.toList.drop i",
        "simp only [↓ ArraySlice.toList_drop_eq_drop]"),
    "mixed": (
        "(i j k m : Nat) : ((((xs.drop i).take j).drop k).take m).toList = "
        "(((xs.toList.drop i).take j).drop k).take m",
        "simp only [↓ ArraySlice.toList_take_eq_take, ↓ ArraySlice.toList_drop_eq_drop]"),
    "fused": (
        "(i j : Nat) : ((xs.take i).take j).toList = (xs.extract 0 (min j i)).toList",
        "simp"),
    "pop": (
        "(i : Nat) : ((xs.take (xs.size - 1)).drop i).toList = xs.pop.toList.drop i",
        "simp only [↓ ArraySlice.toList_drop_eq_drop] <;> simp"),
}
IMPORTS = {
    "stock": "import Init\n",
    "staged": "import ArraySlice\nopen scoped ArraySlice\n",
    "direct": "import DirectSlices\nopen scoped DirectSlices\n",
    "both": "import ArraySlice\nimport DirectSlices\nopen scoped ArraySlice DirectSlices\n"
}
HEADER = IMPORTS["both"] + "set_option Elab.async false\n"
INSTRUMENT = """
open Lean Elab Tactic
elab "slice_hb " tag:ident " => " t:tacticSeq : tactic => do
  let before ← IO.getNumHeartbeats
  evalTactic t
  let raw := (← IO.getNumHeartbeats) - before
  unless (← getUnsolvedGoals).isEmpty do throwError "expected complete proof"
  logInfo m!"HB {tag.getId} {raw}"
"""
LABELS = ("explicit", "staged", "direct")


def eligible(key):
    return LABELS[:2] if key == "pop" else LABELS


def goals(key, label, count, instrument=False):
    stmt, hint = CASES[key]
    tactic = {"explicit": hint, "staged": "simp_array_slices", "direct": "simp_via_list"}[label]
    if instrument:
        tactic = f"slice_hb {key}_{label} => {tactic}"
    return f"example (xs : Array Nat) {stmt} := by {tactic}\n" * count


def heartbeat_input():
    text = "import Lean\n" + HEADER + INSTRUMENT
    # Reverse the in-file comparison order in a second block.
    for labels in (LABELS, LABELS[::-1]):
        for key in CASES:
            for label in labels:
                if label in eligible(key):
                    text += goals(key, label, 1, instrument=True)
    return text


def parse_heartbeats(log):
    values = {key: {label: [] for label in eligible(key)} for key in CASES}
    tags = [f"{key}_{l}" for labels in (LABELS, LABELS[::-1])
            for key in CASES for l in labels if l in eligible(key)]
    for expected, line in zip(tags, log.splitlines(), strict=True):
        head, tag, raw = line.split()
        if (head, tag) != ("HB", expected) or int(raw) <= 0:
            raise ValueError(line)
        key, label = tag.split("_")
        values[key][label].append(int(raw))
    return values


def prepare(lean, path, root, name="ArraySlice", digest=DIGEST):
    src = path.read_text(encoding="utf8")
    if sha(src) != digest:
        raise ValueError(f"{name}.lean differs from recorded hash")
    (root / f"{name}.lean").write_text(src, encoding="utf8")
    env = dict(os.environ)
    env.pop("LEAN_PATH", None)
    cp = subprocess.run([lean, "-j1", "-o", f"{name}.olean", f"{name}.lean"],
                        env=env, cwd=root, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, timeout=90)
    if cp.returncode != 0 or cp.stdout.strip():
        raise ValueError(cp.stdout.decode("utf8"))
    return str(root)


def check(lean, path):
    probe = heartbeat_input()
    _, log = trial(lean, path, probe)
    hb = parse_heartbeats(log)
    ok = HEADER + "".join(goals(k, v, 1) for k in CASES for v in eligible(k))
    _, diagnostics = trial(lean, path, ok)
    if diagnostics.strip():
        raise ValueError(diagnostics)
    bad = HEADER + goals("pop", "direct", 1)
    cp = subprocess.run([lean, "-j1", "--stdin"], env={**os.environ, "LEAN_PATH": path},
                        input=bad, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    if cp.returncode != 1 or cp.stdout.count("error: unsolved goals") != 1:
        raise ValueError(cp.stdout)
    return {"probe_sha256": sha(probe), "heartbeats_raw": hb, "plain_sha256": sha(ok),
            "failed_pop": {"sha256": sha(bad), "exit_code": cp.returncode, "log": cp.stdout}}


def import_order():
    labels = tuple(IMPORTS)
    return [labels] + [tuple(labels[(k+j) % 4] for j in (0, 1, 3, 2)) for k in range(4)]


def benchmark(lean, path, count, rounds):
    result = {"count": count, "rounds": rounds, "inputs_sha256": {}, "runs": [],
              "environment": timing_environment()}
    result["import_sha256"] = {k: sha(src) for k, src in IMPORTS.items()}
    result["import_runs"] = []
    for n, order in enumerate(import_order()):
        for pos, label in enumerate(order):
            load = os.getloadavg()[0] if hasattr(os, "getloadavg") else None
            ns, out = trial(lean, path, IMPORTS[label])
            if out.strip():
                raise ValueError(out)
            result["import_runs"].append(dict(variant=label, order=pos+1, round=n, wall_ns=ns,
                                              load1_before=load, exit_code=0))
    for key in CASES:
        inputs = {v: HEADER + goals(key, v, count) for v in eligible(key)}
        result["inputs_sha256"][key] = {v: sha(src) for v, src in inputs.items()}
        for n, order in enumerate(run_order(eligible(key), rounds)):
            for pos, variant in enumerate(order):
                load = os.getloadavg()[0] if hasattr(os, "getloadavg") else None
                ns, out = trial(lean, path, inputs[variant])
                if out.strip():
                    raise ValueError(out)
                result["runs"].append(dict(group=key, variant=variant, order=pos+1,
                                           round=n, wall_ns=ns, load1_before=load, exit_code=0))
    return result


def spread(xs):
    return f"{median(xs):.3f} [{min(xs):.3f}, {max(xs):.3f}]"


def summarize(result):
    if (result["module_sha256"] != DIGEST or result["direct_sha256"] != DIRECT_DIGEST
            or result["probe_sha256"] != sha(heartbeat_input())):
        raise ValueError("module or probe changed")
    if result["import_sha256"] != {k: sha(src) for k, src in IMPORTS.items()}:
        raise ValueError("import inputs changed")
    times = {v: [] for v in IMPORTS}
    imp = iter(result["import_runs"])
    for n, order in enumerate(import_order()):
        for pos, label in enumerate(order):
            row = next(imp)
            if ((row["round"], row["order"], row["variant"], row["exit_code"]) !=
                    (n, pos+1, label, 0) or row["wall_ns"] <= 0):
                raise ValueError("unbalanced import timing record")
            if n:
                times[label].append(row["wall_ns"] / 1e6)
    if next(imp, None) is not None:
        raise ValueError("extra import records")
    print("Startup with imports in ms, four rounds, median [min, max]")
    for key, data in times.items():
        print(key, spread(data))
    count, rounds = result["count"], result["rounds"]
    rows = iter(result["runs"])
    print(f"{count} declarations per process, {rounds} measured rounds, median [min, max]")
    print("| Goal | Candidate | Explicit ms | Candidate ms | Ratio | Explicit raw HB | Candidate raw HB |")
    print("|---|---|---:|---:|---:|---:|---:|")
    for key in CASES:
        plan = run_order(eligible(key), rounds)
        for v in eligible(key):
            if result["inputs_sha256"][key][v] != sha(HEADER + goals(key, v, count)):
                raise ValueError("timed input changed")
        t = {label: [] for label in eligible(key)}
        for n, order in enumerate(plan):
            for pos, label in enumerate(order):
                row = next(rows)
                if (row["group"], row["variant"], row["round"], row["order"],
                    row["exit_code"]) != (key, label, n, pos+1, 0) or row["wall_ns"] <= 0:
                    raise ValueError("unbalanced timing record")
                if n:
                    t[label].append(row["wall_ns"] / 1e6)
        for label in eligible(key)[1:]:
            a, b = t["explicit"], t[label]
            ratios = [y/x for x, y in zip(a, b)]
            h = result["heartbeats_raw"][key]
            print(f"| {key} | {label} | {spread(a)} | {spread(b)} | {spread(ratios)} "
                  f"| {h['explicit']} | {h[label]} |")
    if next(rows, None) is not None:
        raise ValueError("extra records")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("check", "wall", "summary", "emit"))
    p.add_argument("--lean", default="lean")
    p.add_argument("--module", type=Path, default=MODULE)
    p.add_argument("--direct", type=Path, default=DIRECT)
    p.add_argument("--scratch", type=Path)
    p.add_argument("--count", type=int, default=48)
    p.add_argument("--rounds", type=int, default=6)
    p.add_argument("--group", choices=[*CASES, "probe"], default="probe")
    p.add_argument("--variant", choices=LABELS, default="explicit")
    p.add_argument("--json", type=Path, default=HERE / "optin.json")
    args = p.parse_args()
    if args.count < 1 or args.rounds < 6 or args.rounds % 6:
        p.error("positive count and full blocks of six rounds required")
    if args.mode == "summary":
        summarize(json.loads(args.json.read_text(encoding="utf8")))
        return
    if args.mode == "emit":
        print(heartbeat_input() if args.group == "probe" else
              HEADER + goals(args.group, args.variant, args.count), end="")
        return
    version = subprocess.check_output([args.lean, "--version"], text=True).strip()
    result = dict(version=version, module_sha256=DIGEST, direct_sha256=DIRECT_DIGEST, python=platform.python_version(),
                  platform=platform.platform(), array_lemmas_olean_sha256=library_sha(args.lean, ""))
    with tempfile.TemporaryDirectory(dir=args.scratch) as temp:
        path = prepare(args.lean, args.module, Path(temp).resolve())
        prepare(args.lean, args.direct, Path(temp).resolve(), "DirectSlices", DIRECT_DIGEST)
        result.update(check(args.lean, path))
        if args.mode == "wall":
            result.update(benchmark(args.lean, path, args.count, args.rounds))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

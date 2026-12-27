#!/usr/bin/env python3
"""Probe expressions and time whole Lean processes separately."""
# SPDX-License-Identifier: MIT
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
FAMILIES = ("drop", "take", "mixed", "extract", "roundtrip", "size", "list", "near", "nat")
CONTROLS = ("list", "near", "nat")
GROUPS = ("legacy", "composed", "roundtrip", "lists", "unrelated")
DEPTHS = (1, 2, 4, 8, 16)


def expression(family, depth):
    e = "ys" if family in ("list", "near") else "xs"
    if family == "nat":
        e = "i0"
    for j in range(depth):
        i = f"i{j}"
        if family == "nat":
            e = f"(({e} + 0) + {i})"
        elif family == "near":
            # Deliberately mismatch the array in the subtraction and the list.
            e = f"List.take (xs.size - {i}) (List.drop {i} ({e}))"
        elif family == "roundtrip":
            e = f"({e}.drop {i}).toList.toArray"
        elif family == "extract":
            e = f"({e}.extract {i} xs.size)"
        else:
            op = family if family in ("drop", "take") else ("take" if j % 2 else "drop")
            e = f"({e}.{op} {i})"
    if family in ("nat", "near", "list", "roundtrip"):
        return e
    return e + (".size" if family == "size" else ".toList")


def cases(depths):
    for f, d in itertools.product(FAMILIES, depths):
        yield (f"{f}_{d}", expression(f, d))
    yield ("old_rhs", "List.take (xs.size - i0) (List.drop i0 xs.toList)")
    yield ("old_nested", "List.take ((xs.take i1).size - i0) (List.drop i0 (xs.take i1).toList)")
    yield ("old_extract", "(xs.extract i0 xs.size).toList")
    yield ("old_length", "(xs.drop i0).toList.length")
    yield ("from_list", "(ys.toArray.drop i0).toList")
    yield ("near_other_index", "List.take (xs.size - i1) (List.drop i0 xs.toList)")


def probe_source(depths):
    variables = " ".join(f"i{i}" for i in range(max(depths)))
    calls = "\n".join(f"#slice_cost {tag} : {e}" for tag, e in cases(depths))
    return (HERE / "Probe.lean").read_text(encoding="utf8") + (
        f"\nvariable (xs : Array Nat) (ys : List Nat) ({variables} : Nat)\n{calls}\n")


def timed_source(group, count):
    # No custom commands, imports, local attributes or tactic instrumentation.
    lines = ["set_option Elab.async false"]
    for j in range(count):
        k = f"i{j}"
        if group == "legacy":
            theorem = (f"(xs : Array Nat) ({k} : Nat) : (xs.drop {k}).toList = "
                       f"List.take (xs.size - {k}) (List.drop {k} xs.toList)")
        elif group in ("composed", "roundtrip"):
            lhs = expression("mixed" if group == "composed" else "roundtrip", 4)
            theorem = (f"(xs zs : Array Nat) (i0 i1 i2 i3 : Nat) (h : xs = zs) : "
                       f"{lhs} = {lhs.replace('xs', 'zs')}")
        elif group == "lists":
            theorem = (f"(xs : Array Nat) (ys zs : List Nat) ({k} : Nat) (h : ys = zs) : "
                       f"List.take (xs.size - {k}) (ys.drop {k}) = "
                       f"List.take (xs.size - {k}) (zs.drop {k})")
        elif group == "unrelated":
            theorem = (f"(ys : List Nat) ({k} : Nat) : "
                       f"((ys ++ [{k}]).reverse.reverse).length = ys.length + 1")
        else:
            raise ValueError(group)
        tactic = "simp [h]" if group in ("composed", "roundtrip", "lists") else "simp"
        lines.append(f"example {theorem} := by {tactic}")
    return "\n".join(lines) + "\n"


def sha(value):
    return hashlib.sha256(value.encode("utf8")).hexdigest()


def timing_environment():
    cpu = platform.processor()
    if Path("/proc/cpuinfo").is_file():
        cpu = next((line.split(":", 1)[1].strip() for line in
                    Path("/proc/cpuinfo").read_text().splitlines()
                    if line.startswith("model name")), cpu)
    return {"cpu": cpu, "logical_cpus": os.cpu_count(),
            "allowed_cpus": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
            "start_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def library_sha(lean, path):
    libdir = subprocess.check_output([lean, "--print-libdir"], text=True).strip()
    roots = (path.split(os.pathsep) if path else []) + [libdir]
    for root in roots:
        f = Path(root) / "Init/Data/Array/Lemmas.olean"
        if f.is_file():
            return hashlib.sha256(f.read_bytes()).hexdigest()
    raise FileNotFoundError("missing Init/Data/Array/Lemmas.olean")


def trial(lean, path, source):
    env = dict(os.environ)
    env.pop("LEAN_PATH", None)
    if path:
        env["LEAN_PATH"] = path
    data = source.encode("utf8")
    start = time.perf_counter_ns()
    cp = subprocess.run([lean, "-j1", "--stdin"], env=env, input=data,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
    duration = time.perf_counter_ns() - start
    out = cp.stdout.decode("utf8")
    if cp.returncode:
        sys.stderr.write(out)
        raise RuntimeError(f"Lean exited {cp.returncode}")
    return duration, out


def parse_probe(out, depths):
    rows = {}
    for line in out.splitlines():
        match = re.fullmatch(r"DATA (\w+) " + r"(\d+) " * 7 + r"(true|false) (.*)", line)
        if not match:
            raise ValueError(f"unexpected probe output {line!r}")
        key, *nums, stable, rendered = match.groups()
        if key in rows:
            raise ValueError(f"duplicate {key}")
        rows[key] = [*map(int, nums), stable, rendered]
    if list(rows) != [tag for tag, _ in cases(depths)]:
        raise ValueError("missing or reordered probe cases")
    return rows


def probe(variants, source, depths, out):
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["variant", "case", "heartbeats_raw", "steps", "steps_again", "input_tree",
                "output_tree", "output_dag", "proof_dag", "stable", "printed"])
    reference = None
    for label, (lean, path) in variants.items():
        _, result = trial(lean, path, source)
        rows = parse_probe(result, depths)
        for key, row in rows.items():
            w.writerow([label, key, *row])
            if row[-2] != "true":
                raise ValueError(f"second pass changed {key}")
            if key.startswith("drop_"):
                d = int(key.split("_")[1])
                short = label == "patched" or (label == "post" and d == 1)
                tree = 16*d - 5 if short else 38 * 2**d - 39
                if row[4] != tree:
                    raise ValueError(f"{label} {key} expected {tree} output nodes")
        if reference is not None:
            for key, row in rows.items():
                if key.split("_")[0] in CONTROLS and row[3:] != reference[key][3:]:
                    raise ValueError(f"control changed {key}")
        if label == "stock":
            reference = rows


def run_order(variants, rounds):
    orders = list(itertools.permutations(variants))
    if len(variants) not in (2, 3) or rounds < 1 or rounds % len(orders):
        raise ValueError("timing requires complete permutations of two or three variants")
    # Follow each ordering with its reverse for approximate local balance.
    paired = orders if len(variants) == 2 else [orders[i] for i in (0, 5, 3, 1, 4, 2)]
    return [orders[0]] + paired * (rounds // len(orders))


def wall(variants, sources, rounds, out):
    plan = run_order(variants, rounds)
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["group", "round", "order", "variant", "wall_ns", "load1_before", "exit_code"])
    for group, source in sources.items():
        for run, order in enumerate(plan):
            for pos, label in enumerate(order):
                load = os.getloadavg()[0] if hasattr(os, "getloadavg") else None
                ns, result = trial(*variants[label], source)
                if result.strip():
                    raise ValueError(f"unexpected diagnostic {result}")
                w.writerow([group, run, pos + 1, label, ns, load, 0])
                out.flush()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("probe", "wall", "smoke", "emit"))
    p.add_argument("--lean", default="lean")
    p.add_argument("--stock-path", default="")
    p.add_argument("--post-path")
    p.add_argument("--post-lean")
    p.add_argument("--patched-path")
    p.add_argument("--patched-lean")
    p.add_argument("--count", type=int, default=80)
    p.add_argument("--rounds", type=int, default=6)
    p.add_argument("--emit", choices=("probe", *GROUPS), default="probe")
    args = p.parse_args()
    if args.count < 1 or args.rounds < 1:
        p.error("count and rounds must be positive")
    variants = {"stock": (args.lean, args.stock_path)}
    if args.post_path is not None or args.post_lean is not None:
        variants["post"] = (args.post_lean or args.lean, args.post_path)
    if args.patched_path is not None or args.patched_lean is not None:
        variants["patched"] = (args.patched_lean or args.lean, args.patched_path)
    depths = (1, 2, 4) if args.mode == "smoke" else DEPTHS
    source = probe_source(depths)
    count = 2 if args.mode == "smoke" else args.count
    sources = {g: timed_source(g, count) for g in GROUPS}
    if args.mode == "emit":
        sys.stdout.write(source if args.emit == "probe" else sources[args.emit])
        return
    versions = {k: subprocess.check_output([v[0], "--version"], text=True).strip()
                for k, v in variants.items()}
    if len(set(versions.values())) != 1:
        raise ValueError("Lean versions differ")
    inputs = dict(probe=source) if args.mode != "wall" else {}
    if args.mode != "probe":
        inputs.update(sources)
    lib = {k: library_sha(*v) for k, v in variants.items()}
    if len(set(lib.values())) != len(lib):
        raise ValueError("variants have duplicate Array.Lemmas.olean")
    metadata = {"mode": args.mode, "versions": versions, "python": platform.python_version(),
                "platform": platform.platform(), "array_lemmas_olean_sha256": lib,
                "inputs_sha256": {k: sha(v) for k, v in inputs.items()}}
    if args.mode == "wall":
        metadata.update(count=args.count, rounds=args.rounds, labels=list(variants),
                        environment=timing_environment())
    print(json.dumps(metadata, sort_keys=True), file=sys.stderr)
    if args.mode in ("probe", "smoke"):
        probe(variants, source, depths, sys.stdout)
    if args.mode == "wall":
        wall(variants, sources, args.rounds, sys.stdout)
    if args.mode == "smoke":
        for v in variants.values():
            for s in sources.values():
                _, log = trial(*v, s)
                if log.strip():
                    raise ValueError(log)


if __name__ == "__main__":
    main()

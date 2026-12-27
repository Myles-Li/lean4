#!/usr/bin/env python3
"""Compare uninstrumented Lean 4 LSP edits using a diagnostic barrier."""
import argparse
import datetime
import gzip
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile

CLIENT_DIR = Path(__file__).resolve().parents[1] / "replay"
sys.path.insert(0, str(CLIENT_DIR))
from replay import session
sys.path.pop(0)


def edits():
    single = "module\ndef f : Nat := 1\n#check Nat\n"
    yield "single/body", single, single.replace(":= 1", ":= 2")
    recursive = """module
mutual
  def f : Nat → Nat
    | 0 => 2
    | n+1 => g n
  def g : Nat → Nat
    | 0 => 4
    | n+1 => f n
end
#check Nat
"""
    for label, old, new in [
        ("tail-body", "=> 4", "=> 5"),
        ("first-grow", "=> 2", "=> 20"),
        ("tail-public", "def g", "public def g"),
    ]:
        yield "rec/" + label, recursive, recursive.replace(old, new)
    for n in (3, 32):
        lines = ["module", "mutual"]
        lines += [f"  def f{i} : Nat := 1" for i in range(n)]
        base = "\n".join(lines + ["end", "#check Nat", ""])
        tail = lines[-1]
        for label, old, new in [
            ("tail-body", tail, tail[:-1] + "2"),
            ("first-body", lines[2], lines[2][:-1] + "2"),
            ("first-grow", lines[2], lines[2] + "0"),
            ("tail-type", tail, tail.replace("Nat", "Int")),
            ("tail-name", tail, tail.replace(" f", " g")),
            ("tail-public", tail, tail.replace("def", "public def")),
            ("first-name", "def f0", "def g0"),
        ]:
            yield str(n) + "/" + label, base, base.replace(old, new)
        if n == 32:
            yield "32/drop-tail", base, base.replace(tail + "\n", "")


def schedule(samples):
    previous = None
    for label, base, target in edits():
        if previous != base:
            yield label, "setup", base
        yield label, "warmup", target
        yield label, "warmup", base
        for i in range(samples):
            yield label, ("edit" if i % 2 == 0 else "undo"), (target if i % 2 == 0 else base)
        previous = base


def measure(path, label, block, sequence, flags, log):
    with tempfile.TemporaryDirectory(prefix="lean4-10348-07-") as tmp:
        with session(path, Path(tmp) / "Cost.lean", log, server_args=flags,
                     check_worker=True) as update:
            for i, (case, step, src) in enumerate(sequence, 1):
                diags = update(src)
                if [(d["severity"], d["message"].strip()) for d in diags] != [(3, "Nat : Type")]:
                    raise RuntimeError((label, block, i, case, step, diags))


def summary(data, by_direction=False):
    seq = list(schedule(data["samples"]))
    digest = hashlib.sha256(json.dumps(seq).encode()).hexdigest()
    if digest != data["inputs_sha256"]:
        raise RuntimeError("Workload definition changed")
    expected = [(i, name) for i, order in enumerate(data["order"]) for name in order]
    if [(r["block"], r["name"]) for r in data["runs"]] != expected:
        raise RuntimeError("Missing timing sessions")
    groups = {}
    for row in data["runs"]:
        log = row["log"]
        if log["exit"] or len(log["elapsed_ns"]) != len(seq):
            raise RuntimeError("Incomplete run")
        for (case, step, _), ns in zip(seq, log["elapsed_ns"]):
            if step in ("edit", "undo"):
                if by_direction:
                    case = f"{case}/{step}"
                group = groups.setdefault((case, row["name"]), {})
                group.setdefault(row["block"], []).append(ns / 1e6)
    print("case build n min_ms median_ms p90_ms max_ms block_medians_ms")
    for (case, name), blocks in sorted(groups.items()):
        values = sorted(itertools.chain.from_iterable(blocks.values()))
        stats = values[0], statistics.median(values), values[math.ceil(.9 * len(values)) - 1], values[-1]
        medians = [statistics.median(v) for _, v in sorted(blocks.items())]
        print(case, name, len(values), *(f"{x:.3f}" for x in (*stats, *medians)))


def run(args):
    for var in ("LEAN_WORKER_PATH", "LEAN_SYSROOT", "LEAN_PATH"):
        if os.getenv(var):
            raise ValueError(f"Unset {var} to measure each build's own worker and libraries")
    builds = {name: Path(path).absolute() for name, path in args.build}
    if not (1 <= len(builds) <= 3 and len(args.build) == len(builds)):
        raise ValueError("Use one to three uniquely named builds")
    if args.samples < 2 or args.samples % 2:
        raise ValueError("Choose a positive even number of measured edits per case")
    if args.out.exists():
        raise FileExistsError(args.out)
    os.environ["LEAN_NUM_THREADS"] = "2"
    order = list(itertools.permutations(builds))
    if len(builds) == 2:
        order *= 2
    seq = list(schedule(args.samples))
    flags = [] if args.defaults else ["-Dserver.reportDelayMs=0"]
    data = dict(samples=args.samples, server_args=flags, order=order, LEAN_NUM_THREADS=2,
                start_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                inputs_sha256=hashlib.sha256(json.dumps(seq).encode()).hexdigest(),
                schedule=[(case, step) for case, step, _ in seq],
                benchmark_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                client_sha256=hashlib.sha256((CLIENT_DIR / "replay.py").read_bytes()).hexdigest(),
                lean={name: subprocess.check_output([exe, "--version"], text=True).strip()
                      for name, exe in builds.items()},
                python=platform.python_version(), kernel=platform.release(),
                cpus=os.cpu_count(), affinity=sorted(os.sched_getaffinity(0)),
                load_initial=os.getloadavg(), runs=[])
    try:
        for block, names in enumerate(order):
            for name in names:
                print(f"block {block + 1} {name}", file=sys.stderr, flush=True)
                log = {}
                data["runs"].append({"name": name, "block": block, "log": log})
                measure(builds[name], name, block, seq, flags, log)
    finally:
        data["load_final"] = os.getloadavg()
        data["end_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with gzip.open(args.out, "xt", encoding="utf-8", compresslevel=6) as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="gzip JSON recording to create or summarize")
    parser.add_argument("--build", nargs=2, action="append", metavar=("NAME", "LEAN"))
    parser.add_argument("--samples", type=int, default=10)
    parser.add_argument("--defaults", action="store_true", help="Keep the default report delay")
    parser.add_argument("--by-direction", action="store_true", help="Separate edits and undos")
    args = parser.parse_args()
    if args.build:
        summary(run(args), args.by_direction)
    else:
        with gzip.open(args.out, "rt", encoding="utf-8") as f:
            summary(json.load(f), args.by_direction)

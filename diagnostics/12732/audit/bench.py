#!/usr/bin/env python3
"""Run the two matched experiments with a clean environment and record build identities."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

from check import require


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def binaries(prefix, env):
    paths = ("bin/lean", "bin/lake", "lib/lean/libleanshared.so", "lib/lean/libLake_shared.so")
    for command, libs in (("lean", paths[2:3]), ("lake", paths[2:])):
        output = subprocess.check_output(["ldd", prefix / "bin" / command], text=True, env=env)
        require("not found" not in output, output)
        for lib in libs:
            match = next((s.split(" => ")[1].split(" (0x")[0] for s in output.splitlines()
                          if s.strip().startswith(Path(lib).name + " => ")), None)
            require(match and (prefix / lib).samefile(match), output)
    return {s: digest(prefix / s) for s in paths}


def now():
    return datetime.now(timezone.utc).isoformat()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stock", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--pairs", type=int, default=6)
    args = p.parse_args()
    require(args.pairs > 0 and args.pairs % 2 == 0, "Use a positive even number of pairs")
    cpus = sorted(os.sched_getaffinity(0))
    require(len(cpus) == 2, "Select two available CPUs with taskset")
    prefixes = {key: getattr(args, key).resolve() for key in ("stock", "candidate")}
    require(not prefixes["stock"].samefile(prefixes["candidate"]), "Expected two installations")
    args.work.mkdir(parents=True, exist_ok=True)
    folder = Path(__file__).resolve().parent
    report = dict(affinity=cpus, kernel=platform.release(), pairs=args.pairs,
                  model=next((s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo")
                              .read_text().splitlines() if s.startswith("model name")), "unknown"))
    with tempfile.TemporaryDirectory(dir=args.work.resolve()) as work:
        env = dict(PATH=os.defpath, HOME=work, TMPDIR=work, LC_ALL="C.UTF-8")
        report["tools"] = {k: binaries(v, env) for k, v in prefixes.items()}
        lib = "lib/lean/libleanshared.so"
        require(report["tools"]["stock"][lib] != report["tools"]["candidate"][lib],
                "The Lean libraries have identical bytes")
        args.out.mkdir()
        for name, filename in [("check", "comparison.json"), ("stress", "stress-comparison.json")]:
            target = (args.out / filename).resolve()
            cmd = [sys.executable, "-B", folder / (name + ".py"), args.stock.resolve(),
                   "--candidate", args.candidate.resolve(), "--work", work,
                   "--out", target, "--pairs", str(args.pairs)]
            started = now()
            subprocess.run(cmd, cwd=work, env=env, check=True)
            report[filename] = dict(started=started, finished=now(), sha256=digest(target))
            raw = json.loads(target.read_text())
            require(raw["affinity"] == cpus and raw["pairs"] == args.pairs, "Mismatched settings")
            blocks = [raw] if name == "check" else [raw["order"], raw["stress"]]
            for block in blocks:
                for key in prefixes:
                    for tool in ("lean", "lake"):
                        actual = block["tools"][key][tool + "_sha256"]
                        require(actual == report["tools"][key]["bin/" + tool], "Executable changed")
            checker = "confirm.py" if name == "check" else "confirm_stress.py"
            subprocess.run([sys.executable, "-B", folder / checker, target], cwd=work,
                           env=env, check=True)
        require(report["tools"] == {k: binaries(v, env) for k, v in prefixes.items()},
                "Toolchain changed during run")
    (args.out / "conditions.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()

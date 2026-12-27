"""Small CLI cost control with no project plugins. Linux only, standard library."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import statistics
import subprocess
import tempfile
import time

HEADER = "module\nimport Lean\n"
BODY = "set_option pp.universes true\n#check Nat\n"
MODES = ("batch", "inServer")
PHASES = ("fresh", "save", "load")
ARMS = ("base", "patched")

def sha(f):
    return sha256(f.read_bytes()).hexdigest()

def invoke(root, prefix, mode, phase):
    src = root / "Consumer.lean"
    src.write_text(HEADER + ("" if phase == "save" else BODY))
    flags = ["-DElab.inServer=true"] if mode == "inServer" else []
    flags += {"fresh":[], "save":["--incr-header-save=h.snap"],
              "load":["--incr-load=h.snap"]}[phase]
    env = dict(TMPDIR=str(root), HOME=str(root), PATH=str(prefix/"bin")+":"+os.defpath,
               LEAN_NUM_THREADS="2")
    cmd = [prefix/"bin/lean", *flags, src.name]
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter_ns()
    p = subprocess.run(cmd, cwd=root, env=env, text=True, capture_output=True, timeout=90)
    wall = time.perf_counter_ns()-start
    end = resource.getrusage(resource.RUSAGE_CHILDREN)
    if p.returncode or p.stderr or p.stdout.strip() != ("" if phase == "save" else "Nat : Type"):
        raise ValueError((prefix,mode,phase,p.returncode,p.stdout,p.stderr))
    return dict(exit=p.returncode, output=p.stdout, wall_ms=wall/1e6,
                cpu_ms=round((end.ru_utime-before.ru_utime+end.ru_stime-before.ru_stime)*1000,4),
                minor_faults=end.ru_minflt-before.ru_minflt, major_faults=end.ru_majflt-before.ru_majflt)


def schedule():
    return [(n,p,m,a) for n in range(9) for p in PHASES for m in MODES
            for a in (ARMS if n%2 == 0 else ARMS[::-1])]

def run(root, prefixes, equal=False):
    data = dict(header=HEADER, body=BODY, cpus=sorted(os.sched_getaffinity(0)),
                start=datetime.now(timezone.utc).isoformat(),
                sha256={arm:sha(p/"lib/lean/libleanshared.so") for arm,p in prefixes.items()},
                runs=[])
    for n,phase,mode,arm in schedule():
        folder = root/("A" if arm=="base" else "B")/mode if equal else root/arm/mode
        folder.mkdir(parents=True, exist_ok=True)
        if phase == "save" and n:
            for suffix in ("h.snap", "h.snap.deps"):
                (folder/suffix).unlink()
        row = invoke(folder, prefixes[arm], mode, phase)
        data["runs"].append(dict(n=n, phase=phase, mode=mode, arm=arm, **row))
    data["end"] = datetime.now(timezone.utc).isoformat()
    return data

def check(d):
    if d["header"] != HEADER or d["body"] != BODY or len(set(d["sha256"].values())) != 2:
        raise ValueError("inputs")
    if [(r["n"],r["phase"],r["mode"],r["arm"]) for r in d["runs"]] != schedule():
        raise ValueError("schedule")
    for r in d["runs"]:
        if r["exit"] != 0 or r["output"].strip() != ("" if r["phase"]=="save" else "Nat : Type"):
            raise ValueError(r)
        if r["wall_ms"] <= 0 or r["cpu_ms"] <= 0:
            raise ValueError(r)
    for m in MODES:
        for p in PHASES:
            rows = [r for r in d["runs"] if r["n"] and r["mode"] == m and r["phase"] == p]
            for field in ("wall_ms", "cpu_ms", "minor_faults"):
                x,y = [[r[field] for r in rows if r["arm"] == a] for a in ARMS]
                delta = [j-i for i,j in zip(x,y)]
                print(m,p,field, *(round(f,2) for f in
                    (statistics.median(x),statistics.median(y),statistics.median(delta),
                     min(delta),max(delta))), "increased",sum(o>0 for o in delta),"/ 8")

if __name__ == "__main__":
    par = argparse.ArgumentParser(description=__doc__)
    par.add_argument("file", type=Path)
    par.add_argument("--run", nargs=2, type=Path, metavar=("BASE","CANDIDATE"))
    args = par.parse_args()
    if args.run:
        if args.file.exists():
            par.error("choose a new result file")
        with tempfile.TemporaryDirectory(prefix="cli12732-") as tmp:
            d = run(Path(tmp), dict(zip(ARMS, [x.resolve() for x in args.run])))
        args.file.write_text(json.dumps(d,indent=2)+"\n")
    check(json.loads(args.file.read_bytes()))

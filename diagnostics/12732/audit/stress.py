#!/usr/bin/env python3
"""Exercise runtime initializers and expose order-sensitive changes."""
import argparse
import json
import os
import platform
import signal
import statistics
import tempfile
from pathlib import Path

import check as runner
from check import require, sha


ORDER_FLAG = """module
public import Lean
initialize
  if (← Lean.getOptionDecls).contains `auditKeep then
    throw (IO.userError "unexpected early registration")
"""
MID = """module
public import Lean
import Probe.Flag
public meta register_option auditKeep : Bool := { defValue := false }
"""
ORDER_LEAF = """module
import Probe.Mid
set_option auditKeep true
#check 127324
"""

STRESS_FLAG = """module
public import Lean
public meta register_option auditBuried : Bool := { defValue := false }
public initialize start12732 : Nat ← do
  let _ ← Lean.getOptionDecl `auditBuried
  return 1
"""
STRESS_MID = MID + """public meta initialize sawBuried : Bool ← do
  return (← Lean.getOptionDecls).contains `auditBuried

def step12732 (base : Lean.Name) (n : Nat) : IO Nat := do
  for i in [0:WIDTH] do
    let name := Lean.Name.num base i
    Lean.registerOption name { name, declName := name, defValue := .ofNat n }
    let decl ← Lean.getOptionDecl name
    unless decl.defValue == .ofNat n do
      throw (IO.userError "missing runtime registration")
  return n + 10
"""
STRESS_LEAF = """module
import Probe.Mid
set_option auditKeep true
run_cmd do
  let d ← Lean.getOptionDecls
  let keep := (← Lean.getOptions).getBool `auditKeep false
  let hidden := d.contains `auditBuried
  let stress := d.contains (.num `auditStressLAST INDEX)
  Lean.logInfo m!"keep={keep} hidden={hidden} stress={stress}"
#eval sawBuried
run_cmd do
  if Lean.Elab.inServer.get (← Lean.getOptions) then
    Lean.Elab.Command.elabCommand (← `(#eval $(Lean.mkIdent `stageLAST)))
#check 127324
"""


def sources(case, count, width):
    if case == "order":
        return ORDER_FLAG, MID, ORDER_LEAF
    mid = STRESS_MID.replace("WIDTH", str(width))
    prev = "start12732"
    for i in range(count):
        mid += f"public initialize stage{i} : Nat ← step12732 `auditStress{i} {prev}\n"
        prev = f"stage{i}"
    leaf = STRESS_LEAF.replace("LAST", str(count - 1)).replace("INDEX", str(width - 1))
    return STRESS_FLAG, mid, leaf


def validate(row, case, count, early=False):
    d = row["lsp"]
    require(d["rc"] == 0 and d["barrier"] == {} and d["updates"] > 0 and
            d["version"] == 1 and d["uri"].endswith("/" + runner.TARGET), d)
    messages = [(e["severity"], e["message"].strip()) for e in d["final"]]
    tail = (3, "127324 : Nat")
    if case == "order":
        if messages == [tail]:
            return "ok"
        require(early and row["label"] == "candidate" and
                messages == [(1, "unexpected early registration")], d)
        return "new error"
    state = "true" if row["label"] == "stock" else "false"
    raw = state if early else "true"
    require(messages == [(3, f"keep=true hidden={raw} stress={raw}"), (3, state),
                         (3, str(count * 10 + 1)), tail], d)
    return "ok"


WALK = """module
import Probe.Mid
set_option auditKeep true
set_option auditBuried true
run_cmd do
  if Lean.Elab.inServer.get (← Lean.getOptions) then
    let _ ← Lean.getOptionDecl `auditBuried
    for i in [0:COUNT] do
      for j in [0:WIDTH] do
        let key := Lean.Name.num (Lean.Name.mkSimple ("auditStress" ++ toString i)) j
        let decl ← Lean.getOptionDecl key
        unless decl.defValue == .ofNat (1 + 10 * i) do
          throwError "bad default after import"
    Lean.logInfo "checked TOTAL late reads"
#check 127325
"""


def validate_walk(row, total):
    d = row["lsp"]
    require(d["rc"] == 0 and d["barrier"] == {} and d["updates"] > 0 and
            d["version"] == 1 and d["uri"].endswith("/" + runner.TARGET), d)
    messages = [(e["severity"], e["range"]["start"]["line"] + 1, e["message"].strip())
                for e in d["final"]]
    errors = [(1, 4, "Unknown option `auditBuried`")] if row["label"] == "candidate" else []
    require(messages == errors + [(3, 5, f"checked {total} late reads"),
                                  (3, 15, "127325 : Nat")], d)


def walk(args, result, roots, envs):
    total = args.count * args.width
    source = WALK.replace("COUNT", str(args.count)).replace("WIDTH", str(args.width))
    source = source.replace("TOTAL", str(total))
    result["walk"] = dict(source=source, rows=[])
    for key, project in roots.items():
        (project / runner.TARGET).write_text(source)
        r = dict(label=key)
        if key == "stock" or not args.worker:
            b = runner.run(project, envs[key], runner.BUILD)
            require(b["rc"] == 1 and b["output"].count("error: Probe/Check.lean:") == 1 and
                    "Check.lean:4:0: Unknown option `auditBuried`" in b["output"] and
                    "Check.lean:15:0: 127325 : Nat" in b["output"], b)
            r["build"] = b
        r["lsp"] = runner.launch_lsp(project, envs[key], source)
        result["walk"]["rows"].append(r)
        validate_walk(r, total)
        print("walk", key, "ok", flush=True)


def measure(args, report, work, case):
    flag, mid, source = sources(case, args.count, args.width)
    runner.FILES.update({"Probe/Flag.lean": flag, "Probe/Mid.lean": mid})
    prefixes = {"stock": args.stock.resolve(),
                "candidate": (args.candidate or args.stock).resolve()}
    roots, envs = {}, {}
    result = dict(files={**runner.FILES, runner.TARGET: source}, tools={}, rows=[])
    report[case] = result
    for key, prefix in prefixes.items():
        project = work / (case + key)
        roots[key] = project
        if key == "candidate" and args.worker:
            roots[key] = roots["stock"]
            envs[key] = dict(envs["stock"], LEAN_WORKER_PATH=str(args.worker.resolve()))
            result["tools"][key] = {"worker_sha256": sha(args.worker.read_bytes()),
                                    "build": "shared stock build"}
            continue
        env, meta = runner.setup(project, prefix)
        envs[key] = env
        (project / runner.TARGET).write_text(source)
        build = runner.run(project, env, runner.BUILD)
        require(build["rc"] == 0 and "127324 : Nat" in build["output"], build)
        if case == "stress":
            require("keep=true hidden=false stress=false" in build["output"] and
                    "Check.lean:10:0: false" in build["output"], build)
        result["tools"][key] = dict(meta, build=build)

    rounds = 1 + args.pairs if case == "stress" else 1
    for n in range(rounds):
        for key in (prefixes if n % 2 else reversed(prefixes)):
            project = roots[key]
            require((project / runner.TARGET).read_text() == source, "source changed")
            r = dict(round=n, label=key, load=os.getloadavg(),
                     lsp=runner.launch_lsp(project, envs[key], source))
            result["rows"].append(r)
            r["verdict"] = validate(r, case, args.count, args.early)
            print(case, n, key, r["verdict"], flush=True)
    if rounds > 1:
        timings = {k: [r["lsp"]["ms"] for r in result["rows"]
                       if r["round"] > 0 and r["label"] == k] for k in prefixes}
        timings["candidate_minus_stock"] = [b - a for a, b in zip(
            timings["stock"], timings["candidate"], strict=True)]
        result["summary_ms"] = {k: dict(n=len(v), median=statistics.median(v),
                                        low=min(v), high=max(v)) for k, v in timings.items()}
    if case == "stress" and not args.early:
        walk(args, result, roots, envs)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stock", type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--candidate", type=Path, help="full installation prefix")
    g.add_argument("--worker", type=Path, help="diagnostic worker on stock Lake and watchdog")
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--count", type=int, default=128)
    p.add_argument("--width", type=int, default=32)
    p.add_argument("--pairs", type=int, default=0)
    p.add_argument("--early", action="store_true",
                   help="diagnose the rejected two-pass worker with a temporary registry")
    args = p.parse_args()
    require(args.pairs >= 0 and args.count > 0 and args.width > 0, "invalid size")
    require(not (args.worker and args.pairs), "Use matching full builds for timing")
    require(not args.early or args.worker, "Use --early only for the rejected worker")
    require(not args.out.exists(), "Use a fresh output path")
    args.work.mkdir(parents=True, exist_ok=True)
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) > 2:
        os.sched_setaffinity(0, [cpus[0], cpus[2]])

    def timeout(*_):
        raise TimeoutError("Server exceeded 90 seconds")
    signal.signal(signal.SIGALRM, timeout)
    report = dict(script_sha256=sha(Path(__file__).read_bytes()),
                  client_sha256=sha(Path(runner.__file__).read_bytes()),
                  count=args.count, width=args.width, pairs=args.pairs, early=args.early,
                  affinity=sorted(os.sched_getaffinity(0)), kernel=platform.release(),
                  worker_override=bool(args.worker), python=platform.python_version())
    with tempfile.TemporaryDirectory(dir=args.work.resolve()) as work:
        try:
            for case in ("order", "stress"):
                measure(args, report, Path(work), case)
            report["completed"] = True
        finally:
            data = json.dumps(report, ensure_ascii=False, indent=2).replace(work, "<work>")
            data = data.replace(str(args.stock.resolve()), "<stock-prefix>")
            if args.candidate:
                data = data.replace(str(args.candidate.resolve()), "<candidate-prefix>")
            if args.worker:
                data = data.replace(str(args.worker.resolve()), "<worker>")
            args.out.write_text(data + "\n")
    if args.pairs:
        print(json.dumps(report["stress"]["summary_ms"], indent=2))
    if any(r["verdict"] == "new error" for r in report["order"]["rows"]):
        raise SystemExit("Order regression reproduced. See the saved evidence.")


if __name__ == "__main__":
    main()

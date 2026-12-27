#!/usr/bin/env python3
"""Show the local names attached to free-variable IDs across a tail deletion."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "replay"))
from replay import session
sys.path.pop(0)


BASE = '''module
public import Lean
/-! Record local declarations when elaborating f and h. -/
elab "observed" t:term : term => do
  let e ← Lean.Elab.Term.elabTerm t (some (Lean.mkConst `Nat))
  let mut names := #[]
  for d in (← Lean.getLCtx) do
    names := names.push s!"{d.userName}={d.fvarId.name}"
  let ref := match e.find? (·.isFVar) with
    | some x => toString x.fvarId!.name
    | none => "no-fvar"
  IO.FS.withFile "ids" .append fun h => h.putStrLn s!"{ref} {names}"
  return e
mutual
  def f : Nat := observed g
  def g : Nat := 1
  def h : Nat := observed 2
  def k : Nat := 3
end
#print f
#reduce f
#check Nat
'''


def plan():
    short = BASE.replace("  def k : Nat := 3\n", "")
    return [BASE, short, short.replace("observed g", "observed (g)")]


def run(lean, root):
    log = {}
    hits = root / "ids"
    hits.touch()
    consumed = 0
    rows = []
    with session(lean, root / "Witness.lean", log, server_args=["-Dserver.reportDelayMs=0"],
                 check_worker=True) as update:
        for i, src in enumerate(plan(), 1):
            ds = update(src)
            events = hits.read_text().splitlines()
            new = events[consumed:]
            consumed = len(events)
            print(i, new, [d["message"] for d in ds], flush=True)
            rows.append(dict(version=i, events=new, diagnostics=ds))
    return dict(lean=subprocess.check_output([lean, "--version"], text=True).strip(),
                rows=rows, lsp=log)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lean", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    os.environ.setdefault("LEAN_NUM_THREADS", "2")
    with tempfile.TemporaryDirectory(prefix="lean4-10348-07-") as tmp:
        result = run(args.lean.absolute(), Path(tmp))
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")

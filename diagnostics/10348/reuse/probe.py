#!/usr/bin/env python3
"""Observe header and body execution in one Lean LSP worker after each edit."""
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


PREAMBLE = '''module
public import Lean
/-! Observe elaboration of declaration headers and bodies for #10348. -/
elab "logged" tag:str : term => do
  let t := tag.getString
  let flag := (← Lean.getEnv).isExporting
  IO.FS.withFile "hits" .append fun h => h.putStrLn s!"{t} {flag}"
  if t == "HT" then return Lean.mkConst `Int
  return if t.startsWith "H" then Lean.mkConst `Nat else Lean.mkNatLit 0
'''


def program(a="a", c="c", first="f", last="k", ty="HC", pub="", tail=True):
    lines = [PREAMBLE, "mutual"]
    for x, name, typ, val in [("A", first, "HA", a), ("B", "g", "HB", "b"),
                              ("C", last, ty, c)]:
        if x == "C" and not tail:
            break
        modifier = "public " if x in pub else ""
        lines.append(f'  {modifier}def {name} : logged "{typ}" := logged "{val}"')
    return "\n".join(lines + ["end", "#check Nat", ""])


def plan():
    yield "open", program()
    yield "tail body", program(c="d")
    yield "first body", program(a="x", c="d")
    yield "first body grows", program(a="xx", c="d")
    yield "tail name", program(a="xx", c="d", last="l")
    yield "tail type", program(a="xx", c="d", last="l", ty="HT")
    yield "drop tail", program(a="xx", tail=False)
    yield "restore tail", program(a="xx")
    yield "publish tail", program(a="xx", pub="C")
    yield "publish middle", program(a="xx", pub="BC")
    yield "unpublish tail", program(a="xx", pub="B")
    yield "unpublish middle", program(a="xx")
    yield "reset first", program(first="z")
    yield "publish tail only", program(first="z", pub="C")
    yield "force public", program(first="f", pub="C")
    yield "unpublish tail only", program(first="f")
    yield "force private", program(first="z")
    yield "force middle public", program(first="f", pub="B")
    yield "publish tail, still exporting", program(pub="BC")
    yield "unpublish tail, still exporting", program(pub="B")
    yield "tail body grows", program(pub="B", c="cc")


def run(lean, root):
    log = {}
    hits = root / "hits"
    hits.touch()
    consumed = 0
    rows = []
    with session(lean, root / "Observe.lean", log, check_worker=True) as update:
        for i, (edit, src) in enumerate(plan(), start=1):
            diags = update(src)
            events = hits.read_text().splitlines()
            new = events[consumed:]
            consumed = len(events)
            print(i, edit, new, flush=True)
            rows.append(dict(version=i, edit=edit, events=new, diagnostics=diags))
            if [(d["severity"], d["message"].strip()) for d in diags] != [(3, "Nat : Type")]:
                raise RuntimeError((edit, diags))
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

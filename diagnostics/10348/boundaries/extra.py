#!/usr/bin/env python3
"""Held-out checks for the mutual-header candidate, Linux and Python 3.10+."""
import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
from boundaries import HERE, canonical, check, cold, digest, session


def challenges():
    instance = """class Token (α : Type) where
  val : Nat
mutual
  def identify (x : instTokenBool) : instTokenBool := x
  instance : Token Nat := ⟨1⟩
end
"""
    singleton = """module
abbrev TVal := Nat
mutual
  def f : TVal := 7
end
"""
    dependency = """mutual
  def f : Nat := g
  def g : Nat := 1
end
"""
    meta = """module
mutual
  def f : Nat := 0
  def g : Nat := 1
end
def h : Nat := g
#print g
"""
    noncomp = """axiom obstacle : Nat
mutual
  noncomputable def f : Nat := 0
  noncomputable def g : Nat := obstacle
end
"""
    section = """namespace Sandbox
section
variable (n : Nat)
mutual
  def f : Nat := n
  def g : Nat := 1
end
end
end Sandbox
open Sandbox
#check g
#reduce f 9
"""
    section_one = section.replace("#check g\n", "")
    signature = """namespace Echo
section
variable (α : Type)
mutual
  def id2 (x : α) : α := x
  def rhs : Nat := 0
end
end
end Echo
#check Echo.id2
"""
    # The initial endpoint is always valid. The final entry counts errors
    # expected in the edited version from a clean elaboration.
    return {
        "generated-name": (instance, instance.replace("Token Nat", "Token Bool"), 2),
        "singleton-export": (singleton, singleton.replace("end", "  public def g : Nat := 2\nend"), 1),
        "singleton-reference": (dependency, dependency.replace("  def g : Nat := 1\n", ""), 1),
        "meta": (meta, meta.replace("def g", "meta def g"), 1),
        "noncomputable": (noncomp, noncomp.replace("noncomputable def g", "def g"), 1),
        "section-protected": (section, section.replace("def g", "protected def g"), 1),
        "section-singleton": (section_one, section_one.replace("  def g : Nat := 1\n", ""), 0),
        "section-signature": (signature, signature.replace("rhs : Nat", "rhs : Int"), 0),
    }


def batch_messages(batch):
    severity = {"error": 1, "warning": 2, "information": 3}
    return sorted((severity[m["severity"]], m["pos"]["line"] - 1, m["pos"]["column"], m["data"])
                  for m in map(json.loads, batch["stdout"].splitlines()) if not m["isSilent"])


def lsp_messages(ds):
    return sorted((m["severity"], m["range"]["start"]["line"],
                   m["range"]["start"]["character"], m["message"]) for m in ds)


def one_direction(lean, override, path, start, end, expected):
    batch, errors = cold(lean, path, start)
    check(len(errors) == expected, f"unexpected batch error count: {batch}")
    target = override or lean
    log = {}
    try:
        if override:
            os.environ["LEAN_WORKER_PATH"] = str(override)
        with session(lean, path, log, check_worker=True) as update:
            fresh = update(start)
            changed = update(end)
            pid = log["worker_pid_and_start_ticks"][-1][0]
            actual = (Path("/proc") / pid / "exe").resolve(strict=True)
            check(actual.samefile(target), f"unexpected worker {actual.name}")
            check(log["worker_sha256"].get(actual.name) == digest(target), "worker hash mismatch")
    finally:
        os.environ.pop("LEAN_WORKER_PATH", None)
    check(batch_messages(batch) == lsp_messages(fresh),
          f"batch/fresh disagreement: {batch_messages(batch)} {lsp_messages(fresh)}")
    for text, ds in ((start, fresh), (end, changed)):
        check((3, len(text.splitlines()) - 1, 0, "Nat : Type") in lsp_messages(ds),
              f"missing sentinel: {ds}")
    return dict(batch=batch, lsp=log), fresh, changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", type=Path, required=True)
    parser.add_argument("--worker", type=Path, help="explicit candidate worker, otherwise stock")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="fail on incremental differences")
    args = parser.parse_args()
    check(platform.system() == "Linux", "requires /proc worker checks")
    check(not args.out.exists(), "choose a new evidence path")
    lean = args.lean.resolve(strict=True)
    override = args.worker.resolve(strict=True) if args.worker else None
    os.environ.pop("LEAN_WORKER_PATH", None)
    cases = challenges()
    report = dict(lean=subprocess.check_output([lean, "--version"], text=True).strip(),
                  launcher_sha256=digest(lean), worker_override=bool(override),
                  requested_worker_sha256=digest(override or lean),
                  scripts={p.name: digest(p) for p in (Path(__file__), HERE / "boundaries.py",
                                                       HERE.parent / "replay" / "replay.py")},
                  python=platform.python_version(), system=platform.system(), machine=platform.machine(),
                  planned=list(cases), cases={}, differences=0)
    with tempfile.TemporaryDirectory(prefix="mutual-extra-") as root:
        path = Path(root) / "Probe.lean"
        for name, (a, b, n) in cases.items():
            texts = [t + "#check Nat\n" for t in (a, b)]
            runs, fresh, changed, comparisons = [], [], [], []
            for i, expected in enumerate((0, n)):
                record, initial, final = one_direction(lean, override, path, texts[i], texts[1-i], expected)
                actual = record["lsp"]["worker_sha256"]
                check(actual == report.setdefault("worker_sha256", actual), "workers changed across sessions")
                runs.append(record)
                fresh.append(initial)
                changed.append(final)
            for i, direction in enumerate(("forward", "reverse")):
                match = canonical(changed[i]) == canonical(fresh[1-i])
                comparisons.append(dict(direction=direction, match=match, fresh=fresh[1-i],
                                        incremental=changed[i]))
                report["differences"] += int(not match)
            report["cases"][name] = dict(initial=texts[0], edited=texts[1],
                                          comparisons=comparisons, runs=runs)
            print(name, [r["match"] for r in comparisons], flush=True)
            args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(report["differences"], "differences in", len(cases) * 2, "directions")
    return int(args.check and report["differences"] != 0)


if __name__ == "__main__":
    sys.exit(main())

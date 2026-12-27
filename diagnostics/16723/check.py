#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate isolated cases. Print observations, including expected budget failures."""
import argparse
import os
import re
from pathlib import Path
import subprocess as sp
import tempfile

here = Path(__file__).resolve().parent
base = (here / "Tree12.lean").read_text(encoding="utf8")
hot = (here / "HotPrecise.lean").read_text(encoding="utf8")


def tree(n, mode):
    head = base.split("def tree ")[0]
    if mode == "Fixed":
        assert head.count("d.item") == 2
        head = head.replace("d.item", "Nat")
    if mode == "TreeRev":
        yes = "@unknown numbers f (s+3) (s+1)"
        no = "@certain numbers f s (s+1)"
        head = head.replace(f"== 1 then {yes} else {no}", f"== 0 then {no} else {yes}")
    names = [f"x{i}" for i in range(n)]
    body = "⟨fun y => y + " + " + ".join(names) + "⟩"
    for x in reversed(names):
        if mode == "Primed" and x == "x0":
            head += f"def prime (x0 s : Nat) : Nat :=\n  runJob (\n    {body}) s\n\n"
        body = f"branch (fun {x} =>\n    {body})"
    return head + f"def tree (s : Nat) : Nat :=\n  runJob (\n    {body}) s\n"


def cases():
    assert tree(12, "Tree") == base
    for n, modes in [(6, ("Tree", "Fixed", "TreeRev", "Primed")),
                     (12, ("Tree", "Fixed", "TreeRev")), (13, ("Tree", "Primed"))]:
        for mode in modes:
            yield mode + str(n), tree(n, mode)
    yield "HotPrecise", hot
    a = "  let a := @straight byOffset k x\n"
    b = "  let b := @pipeline UInt64 _ byOffset k n x\n"
    assert a + b in hot
    yield "HotErased", hot.replace(a + b, b + a)
    warm = "@[noinline] def warm (k : UInt64) (x : UInt64) : UInt64 :=\n  @spin (byOffset k) 3 x\n\n"
    yield "HotWarm", hot.replace("@[noinline] def runHot ", warm + "@[noinline] def runHot ")
    for name in ("Dep8", "Val8"):
        yield name, (here / (name + ".lean")).read_text(encoding="utf8")


def failure(name, r):
    budget = re.compile(
        r"Case\.lean:\d+:\d+: error: \(deterministic\) timeout at `[^`]+`, "
        r"maximum number of heartbeats \(200000\) has been reached")
    errors = []
    for line in r.stdout.splitlines():
        if budget.fullmatch(line):
            errors.append(line)
        elif (errors and name == "Val8" and line ==
              "Case.lean:15:4: error(lean.dependsOnNoncomputable): failed to compile definition, "
              "consider marking it as 'noncomputable' because it depends on 'mixed', which is 'noncomputable'"):
            errors.append(line)
        elif line and not line.startswith(("Note: ", "Hint: ")):
            raise SystemExit(f"{name} unexpected diagnostic ({r.returncode})\n{r.stdout}")
    if r.returncode != 1 or not errors or name.endswith("6") or name.startswith("Hot"):
        raise SystemExit(f"{name} failed ({r.returncode})\n{r.stdout}")
    return "\n             ".join(errors)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--emit", type=Path, help="only write inputs into a new directory")
    p.add_argument("--driver", type=Path, help="matched native driver from build.sh")
    p.add_argument("--plausible", action="store_true", help="also run Dep8 and Val8 using LEAN_PATH")
    p.add_argument("--out", type=Path, help="keep sources, logs and hot-loop C in a new directory")
    args = p.parse_args()
    if args.emit:
        args.emit.mkdir()
        for name, src in cases():
            (args.emit / (name + ".lean")).write_text(src, encoding="utf8")
        return
    os.environ["LEAN_NUM_THREADS"] = "1"
    sp.run(["lean", "--version"], check=True)
    root = sp.check_output(["lean", "--print-prefix"], text=True).strip()
    if args.driver:
        driver = args.driver.resolve(strict=True)
        path = os.environ.get("LEAN_PATH", "")
        os.environ["LEAN_PATH"] = str(driver.parent) + (os.pathsep + path if path else "")
    if args.out:
        args.out.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        for name, src in cases():
            if name in ("Dep8", "Val8") and not args.plausible:
                continue
            opts = ["Elab.async=false", "compiler.postponeCompile=false"]
            c = "-"
            if name.endswith("6"):
                opts += ["maxHeartbeats=0", "trace.Compiler.specialize.step=true", "trace.Compiler.result=true"]
            if name.startswith("Hot"):
                opts += ["trace.Compiler.specialize.step=true", "trace.Compiler.specialize.candidate=true",
                         "pp.funBinderTypes=true", "compiler.check=true"]
                c = str((args.out or Path(tmp)).resolve() / (name + ".c"))
            file = Path(tmp) / "Case.lean"
            file.write_text(src, encoding="utf8")
            if args.driver:
                cmd = [driver, root, file.name, c, *opts]
            else:
                cmd = ["lean", "-j1", *["-D" + x for x in opts], *(["-c", c] if c != "-" else []), file.name]
            r = sp.run(cmd, cwd=tmp, stdout=sp.PIPE, stderr=sp.STDOUT, encoding="utf8")
            if args.out:
                (args.out / (name + ".log")).write_text(r.stdout, encoding="utf8")
                (args.out / (name + ".lean")).write_text(src, encoding="utf8")
            if r.returncode:
                result = failure(name, r)
            elif "trace.Compiler.specialize.step=true" in opts:
                prefix = "[Compiler.specialize.step] "
                counts = [r.stdout.count(prefix + x) for x in ("new: ", "new: runJob.", "cached: ", "skipping ")]
                result = "ok   new={} runJob={} hits={} skipped={}".format(*counts)
            else:
                result = "ok"
            print(f"{name:12} {result}", flush=True)


if __name__ == "__main__":
    main()

# SPDX-License-Identifier: MIT
"""Check paired examples on unmodified Lean. Python 3.10+, standard library."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
lean = sys.argv[1] if len(sys.argv) > 1 else "lean"
print(subprocess.check_output([lean, "--version"], text=True).strip())
traces = ["ring.internalize", "debug.ring.impEq", "ematch.instance",
          "ring.assert.store", "debug.ring.check", "ring.impEq",
          "ring.assert.queue", "ring.assert.basis", "ring.assert.trivial"]

# Pin all declarations, including the successful controls. Normalize CRLF on read.
digests = {
    "Cost.lean": "c2f156872d09eeb2744593da6e2824faf9ec8b26973ce641ca1683319b40539b",
    "Proofs.lean": "8afa3c60c46b19ed0869bd4bbcafa475d7a4bc9d0cff5798685d5f6171c4e8dd",
    "Propagation.lean": "fa710cafc68700f13e9058c1723e14380f3a2b5c100dc6dd7b5c526bd809827e",
}


def require(ok, detail):
    if not ok:
        raise SystemExit(f"Unexpected result for {detail}")


def run(name, mode, trace=False, distrib=False):
    cmd = [lean, "-j1", "-DElab.async=false", "--json",
           f"-Dbackward.grind.normalizer={mode}"]
    if trace:
        cmd += [f"-Dtrace.grind.{t}=true" for t in traces]
    src = (here / name).read_text(encoding="utf8")
    require(hashlib.sha256(src.encode()).hexdigest() == digests[name], f"{name} source digest")
    if distrib:
        src = src.replace("by grind", "by grind +distrib")
    p = subprocess.run(cmd + ["--stdin"], input=src, encoding="utf8",
                       capture_output=True, env=dict(os.environ, LEAN_NUM_THREADS="1"))
    label = (name, mode, trace, distrib)
    messages = [json.loads(line) for line in p.stdout.splitlines()]
    errors = [m for m in messages if m["severity"] == "error"]
    expected = [i for i, line in enumerate(src.splitlines(), 1) if "-- expect:" in line]
    require(p.returncode == int(bool(expected)) and not p.stderr and
            [m["pos"]["line"] for m in errors] == expected and
            all(m["data"].startswith("`grind` failed") for m in errors) and
            not any(m["severity"] == "warning" for m in messages),
            (label, p.stdout, p.stderr))
    if name == "Proofs.lean":
        info = [m["data"] for m in messages]
        for thm in ["cube", "two", "predicate", "product"]:
            require(f"'RingChecks.{thm}' does not depend on any axioms" in info, label)
    elif name == "Cost.lean":
        require("maximum recursion depth" in errors[0]["data"] and
                "ringSteps := 100000" in errors[1]["data"] and
                "[prop] u * v = w" in errors[1]["data"], label)
    else:
        require("f x = g (x ^ 3)" in errors[0]["data"] and
                "[prop] 2 = 0" in errors[1]["data"], label)
        if trace:
            info = [m["data"] for m in messages if m["severity"] == "information"]
            require(len(info) == 4, label)
            early, late, empty, requeued = info
            scan = "[grind.debug.ring.impEq]"
            store = "[grind.ring.assert.store] 2 = 0"
            register = "]: x ^ 3"
            require(early.index(register) < early.index(scan + " x ^ 3, 1, x") and
                    "[grind.ring.impEq] x ^ 3 = x, 1, 0" in early, label)
            require(late.rindex(scan) < late.index("[grind.ematch.instance]") < late.index(register)
                    and scan + " x ^ 3," not in late, label)
            for k, log in [(4, empty), (2, requeued)]:
                first, rest = log.split("[grind.ematch.instance]")
                seed = f"{k} * (a * b) = 0"
                queued = "[grind.ring.assert.queue] " + seed
                trivial = "[grind.ring.assert.trivial] 0 = 0"
                basis = "[grind.ring.assert.basis]"
                require(queued in first and ", 1, y * z + 2 * x" in first and
                        scan + " y * z, 1, y * z" in first, label)
                require("P x → R" in rest and store in rest and "ring.internalize" not in rest, label)
                after = rest.split(store)[1]
                if k == 4:
                    require(trivial in first and basis not in first and scan not in rest, label)
                else:
                    require(basis + " " + seed in first and
                            after.index(queued) < after.index(trivial) < after.index(scan)
                            and "[grind.ring.impEq] y * z =" in after, label)
    print("OK", *label, "expected error lines", expected)


for setting in ["true", "false"]:
    run("Proofs.lean", setting)
    run("Propagation.lean", setting)
    run("Propagation.lean", setting, trace=True)
    run("Propagation.lean", setting, distrib=True)
    run("Propagation.lean", setting, trace=True, distrib=True)
    run("Cost.lean", setting)

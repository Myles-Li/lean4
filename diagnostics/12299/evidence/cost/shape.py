#!/usr/bin/env python3
"""Check actual drop-chain output against two independent syntax models."""
# SPDX-License-Identifier: MIT
import argparse
import os
import re
import subprocess

from measure import HERE, expression, sha, trial


def expected(d, start):
    parts = ["let b0 := xs.size", f"let s0 := {start}"]
    for i in range(1, d):
        j = i-1
        parts.extend([f"let b{i} := min (s{j} + (b{j} - s{j})) b{j}",
                      f"let s{i} := s{j} + i{i}"])
    k = d-1
    parts.append(f"List.take (b{k} - s{k}) (List.drop s{k} xs.toList)")
    long = "(" + "; ".join(parts) + ")"
    total = " + ".join([start] + [f"i{i}" for i in range(1, d)])
    return f"EXPECT {long} OR List.drop ({total}) xs.toList"


def sources(n):
    preamble = (HERE / "Shape.lean").read_text(encoding="utf8")
    idx = " ".join(f"i{i}" for i in range(n))
    body = f"\nvariable (xs : Array Nat) ({idx} : Nat)\n"
    for d in range(1, n + 1):
        body += f"#slice_shape d{d} : {expression('drop',d)} {expected(d,'i0')}\n"
    bad = "\nvariable (xs : Array Nat) (i0 i1 : Nat)\n"
    bad += f"#slice_shape bad : (xs.drop i0).toList {expected(1,'i1')}\n"
    return preamble + body, preamble + bad


def reject(lean, path, source, diagnostic):
    env = dict(os.environ)
    env.pop("LEAN_PATH", None)
    if path:
        env["LEAN_PATH"] = path
    cp = subprocess.run([lean, "-j1", "--stdin"], env=env, input=source.encode("utf8"),
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
    text = cp.stdout.decode("utf8")
    if cp.returncode != 1 or text.count("error") != 1 or diagnostic not in text:
        raise ValueError(text)
    print(f"Rejected, exit {cp.returncode}\n{text.rstrip()}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", choices=("long", "short", "post"))
    p.add_argument("--lean", default="lean")
    p.add_argument("--path", default="")
    args = p.parse_args()
    n = 16
    lean, path = args.lean, args.path
    print(subprocess.check_output([lean, "--version"], text=True).strip())
    proof = (HERE / "Growth.lean").read_text(encoding="utf8")
    # Dropping the second conjunct and allowing a loose upper bound is insufficient.
    weak = proof + """
theorem weak (k : Nat) : SliceGrowth.longNodes k + 39 ≤ 38 * 2 ^ (k+1) :=
  Nat.le_of_eq (SliceGrowth.sizes k).1
theorem reject : SliceGrowth.CostClaim := weak
"""
    nonempty = proof + """
open SliceGrowth
theorem restricted {α : Type} (xs : Array α) (idx : Nat → Nat) (k : Nat)
    (_hne : 0 < xs.size) :
    let val := Index.eval idx xs.size
    (chain xs idx k).toList = List.drop (val (start k)) xs.toList ∧
      List.take (val (stop k) - val (start k)) (List.drop (val (start k)) xs.toList) =
        List.drop (val (start k)) xs.toList := meaning xs idx k
theorem rejectMeaning : MeaningClaim := @restricted
"""
    src, bad = sources(n)
    print("Growth.lean SHA-256", sha(proof))
    print("Shape input SHA-256", sha(src))
    reject(lean, path, weak, "Type mismatch")
    reject(lean, path, nonempty, "Type mismatch")
    reject(lean, path, bad, "neither model matched bad")
    _, result = trial(lean, path, proof)
    print(result.rstrip())
    deps = re.findall(r"^'SliceGrowth\.(sizes|meaning)' depends on axioms: \[(.*?)\]$", result, re.M)
    allowed = {"Classical.choice", "propext", "Quot.sound"}
    if sorted(k for k, _ in deps) != ["meaning", "sizes"] or len(result.splitlines()) != 2:
        raise ValueError(result)
    if any(set(names.split(", ")) - allowed for _, names in deps):
        raise ValueError(result)
    _, result = trial(lean, path, src)
    def expected_model(d):
        return ("short" if d == 1 else "long") if args.model == "post" else args.model
    if result.splitlines() != [f"MATCH d{d} {expected_model(d)}" for d in range(1, n+1)]:
        raise ValueError(result)
    print(result.rstrip())
    print("Accepted, exit 0")


if __name__ == "__main__":
    main()

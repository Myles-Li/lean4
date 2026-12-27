"""Run independent one-sided checks with plain Init from the supplied search path."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("lean")
parser.add_argument("expect", choices=["stock", "candidate", "observe"])
args = parser.parse_args()
env = dict(os.environ, LEAN_NUM_THREADS="1")
version = subprocess.check_output([args.lean, "--version"], env=env, text=True).strip()
cases = {}


def check(label, source):
    if label in cases:
        raise ValueError(label)
    raw = source.encode("utf8")
    result = subprocess.run([args.lean, "-j1", "--stdin"], env=env, input=raw,
                            capture_output=True, timeout=60)
    row = dict(source=sha256(raw).hexdigest(), status=result.returncode,
               stdout=result.stdout.decode(), stderr=result.stderr.decode())
    cases[label] = row
    return row


data = (ROOT / "Checks.lean").read_text(encoding="utf8")
chunks = data.split("-- CASE ")
if len(chunks) != 17:
    raise SystemExit("expected 16 separate cases")
for case in chunks[1:]:
    name, code = case.split("\n", 1)
    check(name, chunks[0] + code)

body = (ROOT / "Contract.lean").read_text(encoding="utf8")
key = "theorem accepted : Claim.{u} := witness"
if body.count(key) != 1:
    raise SystemExit("cannot locate acceptance declaration")
contract = check("contract", body)
if contract["status"] == 0:
    check("extra-premise", body.replace(key, key.removesuffix("witness") + "restricted"))
    if check("restore", body) != contract:
        raise SystemExit("restored check differed")

print(json.dumps(dict(lean=version, mode=args.expect, cases=cases),
                 ensure_ascii=False, indent=2))
failures = []
for name, row in cases.items():
    status = row["status"]
    text = row["stdout"] + row["stderr"]
    if status not in (0, 1) or (status == 1) != ("error" in text):
        failures.append(name + " abnormal result")
    if re.search(r"unknown |unexpected token|timeout|recursion depth|heartbeats|missing data",
                 text, flags=re.IGNORECASE) or (status == 0 and "sorry" in text):
        failures.append(name + " unexpected diagnostic")
    if status == 1 and name != "extra-premise":
        expected_error = ("Hypothesis `h` has type" if name in
                          {"desired-drop", "old-drop", "desired-take", "desired-outer"}
                          else "Tactic `rewrite` failed" if name == "old-then-rw"
                          else "unsolved goals")
        errors = re.findall(r"^<stdin>:\d+:\d+: error: (.*)$", text, re.M)
        if not errors or any(not line.startswith(expected_error) for line in errors):
            failures.append(name + " wrong failure mode")
    if name == "extra-premise":
        if status != 1 or not all(s in text for s in ["Type mismatch", "restricted", "Claim"]):
            failures.append("expected a type mismatch at acceptance")
    if name == "contract" and status == 0:
        found = re.search(r"'Review12299.accepted' depends on axioms: \[([^\]]*)\]", text)
        if not found or set(found.group(1).split(", ")) - {"propext", "Classical.choice", "Quot.sound"}:
            failures.append("unexpected axiom report")

if args.expect != "observe":
    candidate = args.expect == "candidate"
    for name, expected in {
        "desired-drop": candidate, "old-drop": not candidate, "desired-take": True,
        "desired-outer": candidate, "old-then-rw": not candidate,
        "old-then-rw-pinned": True, "invalid-interval": False,
        "interval-counterexample": True, "size": True, "contract": candidate
    }.items():
        if (cases[name]["status"] == 0) != expected:
            failures.append(name + " unexpected outcome")
if failures:
    raise SystemExit(", ".join(failures))

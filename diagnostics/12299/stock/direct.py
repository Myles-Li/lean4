"""Run Direct.lean on a selected installation. Optional local rules model A and B."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import os
import re
import subprocess

EARLY = """@[simp ↓] theorem toList_take_extract {xs : Array α} {i j k : Nat} :
    ((xs.extract i j).take k).toList = (xs.extract i j).toList.take k :=
  toList_extract
@[simp ↓] theorem toList_drop_eq_drop {xs : Array α} {i : Nat} :
    (xs.drop i).toList = xs.toList.drop i :=
  toList_extract.trans List.drop_eq_extract.symm
"""
TRIM = """@[simp] theorem take_size_sub_drop_toList {xs : Array α} {i : Nat} :
    (xs.toList.drop i).take (xs.size - i) = xs.toList.drop i :=
  List.take_of_length_le (by simp)
"""
expected = {"stock": [8, 12, 17, 20], "pr": [11, 14, 16, 18, 21, 25],
            "A": [12, 17, 19, 20, 25], "B": [14, 16, 18, 19, 20, 25]}
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("lean")
parser.add_argument("profile", choices=expected)
parser.add_argument("--local", action="store_true")
args = parser.parse_args()
env = dict(os.environ, LEAN_NUM_THREADS="1")
text = Path(__file__).with_name("Direct.lean").read_text(encoding="utf8")
if args.local:
    if args.profile not in ("A", "B"):
        parser.error("--local requires A or B")
    rules = TRIM if args.profile == "A" else EARLY + TRIM.replace("@[simp]", "@[simp ↓]")
    text = text.replace("import Init\n", "import Init\nnamespace Array\n" + rules + "end Array\n")
lines = text.splitlines(keepends=True)
offset = len(lines) - 34
starts = [i for i, line in enumerate(lines, 1) if line.startswith("example ")]
if len(starts) != 14 or lines[-1] != "#check true\n":
    raise ValueError("unexpected fixture")


def run(source):
    p = subprocess.run([args.lean, "-j1", "--stdin"], env=env, input=source.encode(),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    return dict(source=sha256(source.encode()).hexdigest(), status=p.returncode, log=p.stdout.decode())


full = run(text)
errors = re.findall(r"^<stdin>:(\d+):\d+: error: (.*)$", full["log"], re.M)
failed = sorted(int(i)-offset for i, _ in errors)
if (failed != expected[args.profile] or full["status"] != 1 or "warning" in full["log"]
        or not full["log"].endswith("Bool.true : Bool\n")):
    raise ValueError(full["log"])
for i, diagnostic in errors:
    kind = {8: "Hypothesis `h` has type", 21: "`simp` made no progress",
            25: "Tactic `rewrite` failed"}.get(int(i)-offset, "unsolved goals")
    if not diagnostic.startswith(kind):
        raise ValueError(diagnostic)
for start, stop in zip(starts, starts[1:] + [len(lines)]):
    if any(start <= i + offset < stop for i in failed):
        lines[start-1:stop-1] = ["\n"] * (stop-start)
clean = run("".join(lines))
if clean["status"] or clean["log"] != "Bool.true : Bool\n":
    raise ValueError(clean)
print(json.dumps(dict(version=subprocess.check_output([args.lean, "--version"], text=True).strip(),
                      profile=args.profile, local=args.local, failed=failed, full=full, clean=clean),
                 ensure_ascii=False, indent=2))

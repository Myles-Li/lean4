# Earlier proof variants

Three small changes made a single Lean source and a short exported
dependency graph usable across the checks. These are observations about
the tested versions and proof dependencies. They do not diagnose the
cause of the simplification issue.

1. On `nightly-2026-02-03`, `#check List.extract_eq_take_drop` reports an
   unknown constant. In both tested nightlies,
   `example (l : List Nat) (i j : Nat) : l.extract i j = (l.drop i).take (j - i) := rfl`
   works by definition. The final proof uses this definitional equality.
2. The first proof used the library's `Array.toList_extract`. On
   `nightly-2026-12-26`, exporting just that theorem and its dependencies
   also reproduced an external replay limit. Both bundled comparers
   returned exit 2 at `Nat.gcd` with an unsupported division or modulus
   spelling. The final proof derives the result from the loop equations.
3. An overlapping pattern in the definition of `weight` led to a different
   export. On the same nightly Lean accepted it with `Classical.choice`
   and `propext`. Both comparers returned exit 1 with an application type
   mismatch at `Nat.land`. The final code separates the two matches and
   requires only `propext`. This observation concerns a specific dependency
   closure. It does not identify a defective definition or checker.

To reproduce the two external observations, put that nightly's `bin`
directory first on `PATH`. Run this in the directory containing
`SliceProof.lean`. The failing variants remain separate from the proof.

```python
import os
from pathlib import Path
import subprocess
import tempfile

source = Path("SliceProof.lean").read_text(encoding="utf-8")
variant = source[:source.index("def arrayWeight")] + """def weight : Atom → Nat
  | .list _ => 0
  | .array (.drop _) => 2
  | .array _ | .oldDrop _ => 1

""" + source[source.index("def potential"):]

with tempfile.TemporaryDirectory() as d:
    env = dict(os.environ, LEAN_PATH=".", LEAN_NUM_THREADS="1")
    Path(d, "Previous.lean").write_text(variant, encoding="utf-8")
    subprocess.run(["lean", "-j1", "-o", "Previous.olean", "Previous.lean"],
                   cwd=d, env=env, check=True)
    for module, target in [("Init", "Array.toList_extract"),
                           ("Previous", "Slice12299.accepted")]:
        with Path(d, "test.ndjson").open("wb") as output:
            subprocess.run(["leanexport", module, "--", target],
                           cwd=d, env=env, stdout=output, check=True)
        for tool in ("con-leche", "con-ron"):
            proc = subprocess.run([tool, "--verified", "--jobs=1", "test.ndjson"],
                                  cwd=d, env=env)
            print(module, tool, proc.returncode)
```

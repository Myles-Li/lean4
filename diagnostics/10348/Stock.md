# Editing a later Lean definition can hide an error in an earlier one

Copy the following text into a Lean file and open it. Wait for Lean after opening and after each edit. Insert `public ` before `def g` in one edit.

```lean
module
abbrev LocalT := Nat
mutual
  def f : LocalT := 0
  def g : Nat := 1
end
#check Nat
```

On [Lean nightly 2026-12-27 for Linux x86-64](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-27), only `Nat : Type` remains. A fresh session on the same text reveals an unknown identifier at `LocalT` in the type of `f`. Now delete `public ` from that fresh version. The error remains. Open the resulting private version in another fresh session and the error disappears.

[hargoniX's original issue](https://github.com/leanprover/lean4/issues/10348) shows false errors after closing a block. This example keeps the same two nonrecursive declarations, changes one modifier and exposes both directions. A different [tail deletion](boundaries/TAIL.md) can also change the definition displayed for `f` without any error. These tests concern the source interpreted by an incremental worker. They give no evidence of a kernel contradiction.

## Check both observations

Use Bash, Python 3.10 or newer with its standard library, and a direct Linux Lean executable with its standard library. Use a fresh output path. Run from a copy of `diagnostics/10348/` outside a Lake project in a shell without Lean overrides.

```sh
bash run.sh "$LEAN" affected before
```

Here `LEAN` names the absolute path to the unmodified `bin/lean`. The script returns zero only if it reproduces the expected affected profile. It checks 18 distinct texts against cold CLI and fresh server results. It then checks the exact discrepancies in **14 of 43** version snapshots across 13 histories. A separate deletion test checks six directions, including independent `rfl` checks of the two possible values. The three deletions disagree with fresh checks. The three insertions agree. These are selected tests, with no estimate of prevalence.

After the stock run, set `PATCHED_LEAN` to the corrected executable and run the following commands. The comparison requires the earlier `before/core` directory and checks that batch and fresh results agree between builds.

```sh
bash run.sh "$PATCHED_LEAN" fixed after
python3 -B replay/verify.py --expect fixed --baseline before/core after/core
```

The [protocol and controls](replay/README.md) include the optional original-report replay. The two suites use separate outputs. `core/raw.json` and `tail.json` contain parsed JSON-RPC frames, source texts and worker identities. Inspect `core/summary.json` and `tail.log` for comparisons. Local transcripts can contain file paths.

## Official runner

Set `TREE` to a clean [Lean source checkout](https://github.com/leanprover/lean4/tree/10a199ed5bdc1a997d2c8f9775cda8db49d1159e). The following command runs the [primary fixture](upstream/tests/server_interactive/issue10348.lean) and verifies its expected final states by opening them afresh.

```sh
python3 -B upstream/check.py "$TREE" "$LEAN" --only issue10348 --fresh
```

Expect exit 1 on the affected build. Check the last line for the named failure. A missing final summary invalidates the run. The expected error counts in order are 0, 1, 1, 0. Stock returns 0, 0, 1, 1.

Codex wrote and ran these checks. No human code review is claimed. See [attribution and licensing](Attribution.md) for the MIT terms for original code, CC BY 4.0 for original prose and exceptions for upstream material.

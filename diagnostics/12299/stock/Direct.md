# A 34-line check for Lean 4 issue 12299

Run [Direct.lean](Direct.lean) with stock Lean. It imports only Init.
Some examples should fail. Look at the error lines and the final
`Bool.true : Bool` marker.

```sh
lean --version
lean -j1 Direct.lean
```

The [February 3 report build](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-02-03),
[March 5 merge base](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-03-05)
and [December 26 nightly](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-26)
agree. [datokrat's draft #12703](https://github.com/leanprover/lean4/pull/12703)
at [035baff7](https://github.com/leanprover/lean4-pr-releases/releases/tag/pr-release-12703-035baff)
gets the short form and also composes list extracts. It changes the
preferred representation of `extract`.

| Examples by error line | Three stock builds | Draft | A | B |
|---|---|---|---|---|
| 8 · short hypothesis after `simp at h` | fail | pass | pass | pass |
| 11 · long equality from the issue | pass | fail | pass | pass |
| 12, 17 · mixed chain and double drop | fail | pass | fail | pass |
| 14, 16 · fused extract and its expansion | pass | fail | pass | fail |
| 18 · list converted to an array | pass | fail | pass | fail |
| 19 · drop the entire suffix after taking it | pass | pass | fail | fail |
| 20 · drop after a list extract | fail | pass | fail | fail |
| 21 · expand a list extract | pass | fail | pass | pass |
| 25 · rewrite the take left by `simp` | pass | fail | fail | fail |
| 30, 32, 33 · explicit fusion and arithmetic controls | pass | pass | pass | pass |

A removes the redundant take after simplifying its arguments. B uses
three pre-order rules for drop, take after an extract, and that same
redundant take. Each column agrees across local trials on the three stock
builds. These trials add declarations in the test file.

Lines 12 and 14 start with the same array. Stock and A leave the arithmetic
identity on line 32 in the mixed case. B leaves its reverse in the fused
case. The explicit expansion on line 30 still works. On line 19 the outer
drop used to see a take of exactly the same size. Both candidates erase
that take and leave the bound on line 33. On line 25 the following rewrite
has lost its target. These are constructed proof scripts. The counts do
not measure how often users depend on each representation.

For a machine check, set `STOCK` to the path to any of the three stock
executables and `PR` to the draft executable. With Python 3.9+ run

```sh
unset LEAN_PATH LEAN_SYSROOT
python3 -B direct.py "$STOCK" stock
python3 -B direct.py "$PR" pr
python3 -B direct.py "$STOCK" A --local
python3 -B direct.py "$STOCK" B --local
```

[direct.py](direct.py) checks error locations and kinds, then recompiles the
successful examples alone. Omit `--local` with an installed candidate.
Codex generated and ran these tests for [cmlsharp's report](https://github.com/leanprover/lean4/issues/12299).
No human review is claimed.

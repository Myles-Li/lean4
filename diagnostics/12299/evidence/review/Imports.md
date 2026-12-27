# Why an empty suffix breaks the ByteArray proof

The proposed three pre-order rules can break `ByteArray.append_eq_fastAppend`.
The [original theorem](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Data/ByteArray/Basic.lean#L187-L191)
unfolds [copySlice](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Data/ByteArray/Basic.lean#L155-L177).
Its final extract starts at the sum of the two sizes and ends at the first size.
An arbitrary array already suffices to see the difference. Keep the small
import set.

```lean
module
prelude
import Init.Data.Array.Lemmas

example (xs : Array Nat) : (xs.extract xs.size xs.size).toList = [] := by simp
```

[ImportBoundary.lean](ImportBoundary.lean) also checks the version with an
arbitrary extra length `n`, the corresponding drop and an explicit take.
The comparison below uses a separate [provider](RuleProvider.lean) to prove
the three proposed equalities on stock Lean. It privately imports
`Init.Data.List.TakeDrop`. The test module chooses which rules go into the
pre-order simp set. An additional test repeats the import list from
`Init.Data.ByteArray.Basic` and reconstructs the append equation on
arbitrary arrays. No byte type appears in that equation.

| Active pre-order rules | Both extracts | Drop | Explicit take | Reconstructed append |
|---|---|---|---|---|
| None or nested take alone | pass | pass | pass | pass |
| Direct suffix, with or without nested take | fail | fail | pass | fail |
| Redundant take removal, with any subset of the other two | fail | fail | fail | fail |

All eight subsets were tested independently. The same cases passed with
the extra import `Init.Data.List.TakeDrop`. Removing only
`List.drop_eq_nil_iff` from the simp call in the traced `xs.size + n`
case brought back the failure for each of the tested failing subsets.
The [traces](imports-matrix.json) show three paths.

* Stock first expands the list extract. The length subtraction reduces
  to zero, so `List.take_zero` closes the goal. The [installed post-order
  rule A](imports-A.json) follows this same path.
* The early suffix rule can match an array extract ending at `xs.size`.
  Even without that rule, the early trim can match the list extract
  produced by `Array.toList_extract` before the subtraction reduces.
  Either path leaves `List.drop (xs.size + n) xs.toList = []`.
* With [the list lemma](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Data/List/TakeDrop.lean#L129-L138),
  `Array.length_toList` and `Nat.le_add_right` finish the resulting
  inequality. Running only with the full Init obscures this distinction.

## Reproduce

Use Python 3.10+ and absolute paths to the appropriate pinned executables.
Set `SCRATCH` to an existing writable directory. The helper uses a new
temporary subdirectory and removes it on exit. It checks expected errors
and records the source hash and full output for each run.

```sh
python3 -B imports.py "$STOCK" matrix "$SCRATCH"
python3 -B imports.py "$STOCK" stock "$SCRATCH"
python3 -B imports.py "$A" A "$SCRATCH"
python3 -B imports.py "$B" B "$SCRATCH"
```

The [stock check](imports-stock.json) and A use the installed rules alone.
The matrix runs on unmodified stock. Each subset is compiled in a fresh
Lean process. The helper records 45 consumer runs for the matrix and seven
for each installed variant. The test concerns which proof scripts close
with the given imports. The mathematical identity is unchanged.

## Full source with and without the migration

The [installed B variant](imports-B.json) contains the three pre-order
rules and the [single-line migration](../../compat/bytearray.patch) to
`ByteArray.append_eq_fastAppend`. This migration adds
`List.drop_eq_nil_of_le` to that proof's `simp` arguments. It has no
effect on the four independent examples in ImportBoundary.lean. On B
they still fail under minimal imports and all pass with the additional
list import.

I also checked all 16,843 bytes of the original
[ByteArray source](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Data/ByteArray/Basic.lean)
under each installed variant. [The six checks](bytearray.json) give
the following results.

| Source sent to Lean | Stock | A | B |
|---|---|---|---|
| Unchanged | pass | pass | fail at 187 |
| With just the added simp argument | pass | pass | pass |

To reproduce this proof check, point `ORIGINAL` to the unchanged source
file with LF endings. [The driver](bytearray.py) verifies its hash, changes
the one argument list in memory and uses `lean -j1 --stdin` for both
inputs. This is a separate check from the stage 1 builds.

```sh
python3 -B bytearray.py "$ORIGINAL" "$STOCK" "$A" "$B"
```

## Why the reported nightly differs

The separate stock ZIP contains a short `End.lean` test. It adds the
suffix equation as a local hypothesis `d` and passes it to one `simp`
call. The [three nightly traces](end-versions.json) all show that `↓d`
matches the array extract. With only `Init.Data.Array.Lemmas` imported,
the February 3 nightly then applies `List.drop_eq_nil_iff` and succeeds.
On March 5 and December 26 the same proof gets stuck after `↓d`. Adding
`Init.Data.List.TakeDrop` restores the proof on both. The independent
four examples without the extra rule pass on all three stock nightlies.
No claim is made about the first commit that changed this behavior.

To replay, set `ZIP` to the path to that stock ZIP and supply the three
absolute executable paths in chronological order.

```sh
python3 -B end_versions.py "$ZIP" "$FEBRUARY" "$MARCH" "$DECEMBER"
```

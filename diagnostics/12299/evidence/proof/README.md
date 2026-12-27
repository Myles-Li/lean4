# What the equalities guarantee

[SliceProof.lean](SliceProof.lean) separates the value of a slice from the
expression Lean chooses to display. Its specification ends at line 88, before
the first proof. A separate AI reviewer read the target before seeing the
proofs. The acceptance theorem is `Slice12299.accepted`. The only reported
axiom for that theorem and each of its three parts is `propext`. The file
imports only `Init` and registers no simplification rules.

## Values and exact endpoints

* `semantics` covers every finite sequence of `take`, `drop` and two-index
  `extract`, including the empty sequence, over arrays of any element type
  in any universe. The same program is folded left to right on the array
  and on its list. Conversion at the end agrees with conversion before the
  fold. Converting the resulting list back also recovers the array result.
* `boundary` includes both single-step conversion equations and the old
  full-length `take` after `drop`. Its last conjunct, `cutoff`, gives the
  exact criterion for erasing the upper endpoint.

```lean
(xs.extract i j).toList = xs.toList.drop i ↔ xs.size ≤ j ∨ xs.size ≤ i
```

  No ordering assumption on the two indices is needed. When the start has
  already reached the end, both lists are empty. When both indices are
  strictly inside the array, the lists have different lengths. This rules
  out unconditional erasure of an arbitrary upper endpoint.

The proof of `loop` follows the
[library loop equations](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Data/Array/Lemmas.lean#L2736-L2745).
With accumulator `ys`, fuel `n` and start `i`, its result is the accumulator
followed by `(xs.toList.drop i).take n`. This gives a separate derivation
of the existing
[`Array.toList_extract` equality](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Data/Array/Lemmas.lean#L2864-L2871).
The desired suffix equation was already raised by
[cmlsharp](https://github.com/leanprover/lean4/issues/12299) and is available
in [Batteries](https://github.com/leanprover-community/batteries/blob/3424b3f227fd2cd7257cfb26a7f5ad44a6c0a470/Batteries/Data/Array/Lemmas.lean#L47-L49).
These proofs supply checks for rule selection. They make no priority claim
for the underlying equalities.

## Recovering an older fused expression

[SliceFusion.lean](SliceFusion.lean) imports the first file. It proves
`Slice12299.fused` for the same unrestricted programs, including programs
whose indices run past the array or give an empty result. Start with the
interval from 0 to the original size. The update uses the old lower and
upper endpoints `a` and `b`.

| Operation | New lower endpoint | New upper endpoint |
|---|---|---|
| `drop i` | `a + i` | `b` |
| `take j` | `a` | `min (a + j) b` |
| `extract i j` | `a + i` | `min (a + j) b` |

The final lower endpoint can exceed the upper one. For final endpoints
`lo` and `hi`, the result is `xs.extract lo hi` with size `hi - lo`
using natural subtraction. Looking up index `k` returns `xs[lo + k]?`
when `k < hi - lo` and `none` otherwise. The list is the suffix at
`lo` taken up to length `hi - lo`. That take is redundant exactly when
`hi = xs.size` or `xs.size ≤ lo`.

The one-step composition law is also reflected in the existing
[`Array.extract_extract`](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Data/Array/Extract.lean#L212-L220).
The separate proof here uses list laws. `fuseAll` exposes the interval
equality for use in proofs. `migrations` demonstrates how to reach the four
older two-operation expressions, including their unsimplified endpoints,
with explicit proofs. It adds no global attributes. For instance, for the
drop-then-take expression the following proof can be used after importing
`SliceFusion`.

```lean
example {α : Type u} (xs : Array α) (i j : Nat) :
    ((xs.drop i).take j).toList = (xs.extract i (min (i + j) xs.size)).toList :=
  (Slice12299.migrations xs i j).2.2.1
```

## A bound for an isolated rewrite system

`words` concerns words of operation labels, in execution order. Each array
label can be changed to the corresponding list label. An array drop can
also go through a label representing the longer expression, which bundles
the drop and the redundant take measured on the same input. That label
can then be reduced to the list drop. A step can act anywhere in a word.

The proof links the two pure words to the actual array and list folds,
checks preservation of values on arbitrary mixed words, and shows that
the word of list labels is reachable and is the unique normal form.
Assign weight 2 to an array drop, 0 to a list operation, and 1 to every
other label. Every step lowers the sum. A word of length `k` admits at
most `2*k` steps. The proof of `tight` reaches that bound by expanding
every drop before trimming.

Each step counts a whole operation in this small model. It treats
`extract` conversion as one step and allows trimming on every incoming
list. It omits the syntactic matching conditions on the proposed rules,
rewriting of nested indices, interaction with other list lemmas, real
simplifier traversal and resource limits. Neither the bound nor uniqueness
applies to Lean's full simplifier. Even a proved round trip can fail with
plain `by simp`. See the actual tactic tests elsewhere in this package.

## Relating the independent models

[ModelAudit.lean](ModelAudit.lean) checks the relation between
[Growth.lean](../cost/Growth.lean) and
[SliceTermination.lean](../normal/SliceTermination.lean). The former counts
expanded syntax with a fixed choice of node weights. The latter proves
termination of a larger set of tree rewrites. Its ranking function serves
a different purpose from the node count.

For any positive number of drops, `ModelAudit.collapse` constructs a
path from the long expression to the short one in that tree model.
Every nested upper bound has the form `min (s + (b - s)) b`. The model
includes an optional arithmetic rule called `minBound` that rewrites this
expression to `b`. Once the upper bound reaches the original array size,
`trim` applies. The proof requires no axioms. `ModelAudit.accepted` also
checks that a single extract using those bounds equals the array chain.
Its axiom list is `propext`, `Classical.choice` and `Quot.sound`.

Reachability here gives no guarantee about which rules `simp` will try
or whether it will revisit the term. A long stock output can admit a step
in the broader tree model. Likewise, the fork in `SlicePhase.twoTerminalForms`
uses a rule for moving an unrestricted take and omits a list rule for
combining two takes. The fork is specific to that relation. The word model
above omits the competing fusion step altogether.

The [audit log](model-audit.txt) includes rejection of a proof covering only
one drop. This check compiled both imported models and the audit with Lean.
It is separate from the external replays for the first two files.

## Replay

Run from this directory with Python 3.9+ and the absolute path to a Lean
executable with matching libraries. The helper uses the standard library,
a fresh temporary directory, and one worker at a time. Set `TMPDIR` to
select the parent directory. Clear stale Lean environment overrides.

```sh
"$STOCK" -j1 SliceProof.lean
python3 -B verify.py "$STOCK" --export-replay
python3 -B check_models.py "$STOCK" --export-replay
python3 -B verify.py "$REPORT" --module-replay
python3 -B verify.py "$NIGHTLY" --kernels
python3 -B check_models.py "$NIGHTLY"
```

* [Report version](report.txt) uses `nightly-2026-02-03` at
  [e02a1400](https://github.com/leanprover/lean4/commit/e02a140080b8d7d4b598bffa23fb8bdf6e95e8eb).
  Its `leanchecker` replays each module in the environment of its imports.
* The stock [proof log](stock.txt) and [model log](stock-models.txt)
  use the project's unmodified source build. Its version string gives
  `4.39.0-pre` without a commit hash. The logs record the library digest.
  The bundled `leanexport` and `leanchecker` accepted three exports. The
  first two select the same targets as the nightly checks below. The third
  selects `SlicePhase.accepted`, `SlicePhase.rejected`,
  `SlicePhase.twoTerminalForms`, `SliceGrowth.sizes`,
  `SliceGrowth.meaning` and `ModelAudit.accepted`. The source build has no
  bundled paranoid or external checkers. The source-build option
  `--export-replay` requires a direct binary path and no `LEAN_PATH`
  override.
* [Nightly](nightly.txt) uses `nightly-2026-12-26` at
  [7ce91483](https://github.com/leanprover/lean4/commit/7ce91483473c10498e939add51e96b26f0008bbb).
  Its bundled `leanexport` exports the named theorems and their dependencies.
  Both `leanchecker` and `leanchecker-paranoid` accepted both exports.
  In verified mode, `con-leche` and `con-ron` each accepted 508 declarations
  for `accepted` and 804 for `fused` together with `migrations`. The exports
  overlap. Each comparer also matched `accepted` and `fused` to separate
  challenges. The checkers were invoked directly, without Lake's project
  sandbox. These counts concern the named exports only.

[verify.py](verify.py) checks the SHA-256 digest of the pre-proof section.
It first compiles the solution. Control A substitutes a proof with the extra
premise `j = xs.size` at the original acceptance point. Lean must reject it
at that point. A temporary error-recovery `sorryAx` may appear in this
failed run. Control B, enabled by `--kernels`, weakens the declared target
as well. That variant compiles and has the same axiom list, yet both external
comparers must reject the mismatch. Control C requires Lean to reject a
fusion answer limited to programs of length at most five. The final run
rebuilds the original solutions. Only the separate challenges add an
axiom for each expected theorem, which the solutions must justify. The
solutions never import those challenges.

## Installed declarations

The independent proofs above can pass without any patch. To check the
actual declarations as well, [check_rules.py](check_rules.py) requires
each named theorem to inhabit its expected type, reports the resulting
axioms, exports those witnesses and replays the export with the matching
build's `leanchecker`. This verifies the rules' proofs separately from
the tests of their attributes and matching behavior. Set `SUFFIX` to the
binary for the one-rule build (A) and `NARROW` to the binary for the
three-rule build with the ByteArray proof migration (B).

```sh
python3 -B verify.py "$SUFFIX" --export-replay
python3 -B check_models.py "$SUFFIX" --export-replay
python3 -B check_rules.py "$SUFFIX" suffix
python3 -B verify.py "$NARROW" --export-replay
python3 -B check_models.py "$NARROW" --export-replay
python3 -B check_rules.py "$NARROW" narrow
python3 -B check_rules.py "$STOCK" staged
python3 -B check_bytearray.py "$STOCK" "$SUFFIX" "$NARROW"
```

* On the suffix-only build, the [independent proofs](suffix.txt)
  and [models](suffix-models.txt) yield the same three export hashes as
  stock despite the different `Array.Lemmas.olean` hash. The additional
  [rule replay](suffix-rules.txt) checks the installed
  `Array.take_size_sub_drop_toList` and reports only `propext`.
* The three-rule build also reproduced the three stock export hashes
  for the [independent proofs](narrow.txt) and [models](narrow-models.txt).
  The [rule replay](narrow-rules.txt) separately checks the three
  installed equations. The suffix rule uses `propext`. Both of the other
  rules use `propext`, `Classical.choice` and `Quot.sound`.
* The [opt-in replay](staged-rules.txt) compiles the
  [staged module](../fix/staged/ArraySlice.lean) on stock Lean. It checks
  its four equations and a mixed drop-then-take proof produced by
  `simp_array_slices`. The reported axioms are `propext`,
  `Classical.choice` and `Quot.sound`.

The [ByteArray check](check_bytearray.py) illustrates why comparing only
public module hashes can miss a change to a proof. The
[recorded builds](bytearray.txt) had identical
`Init/Data/ByteArray/Basic.olean` hashes and the same statement
`@ByteArray.append = @ByteArray.fastAppend`. The private module hash and
the exported proof of `ByteArray.append_eq_fastAppend` agreed between stock
and A. Both changed in B. Only B's printed proof referred to
`Array.toList_drop_eq_drop` and `List.drop_eq_nil_of_le`. Its matching
kernel replay passed, as did the other two. The observed digest comparison
and printed names are checks for these fixed builds. They may change with
other versions or build settings. This comparison checks proof terms and
does not benchmark the underlying byte array implementation.

[Development checks](development.md) record compatibility issues with
earlier proofs. The proof, script and review are AI-assisted. There has
been no human review.

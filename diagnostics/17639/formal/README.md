# What the selected field determines

The separate [substitution model](Model.md) addresses the stronger argument shortcut and lists its own axiom dependencies.

[Selection.lean](Selection.lean) isolates the mathematics of the first projection in [tamuratak's report](https://github.com/leanprover/lean4/issues/17639) and of a dependent field. The file imports only `Init.Core`.

* `Selection.fstLet` proves first-projection equality for arbitrary pairs with the same first value, even when the second types differ. `Selection.throughRedex` proves the corresponding reduction by `rfl` for a field whose type depends on two earlier fields. The right side uses an anonymous identity function and a nested projection.
* `Selection.accepted` checks the fixed proposition `Selection.Claim`. A row contains a log, an index `i`, a key component `x : A i`, a selected value `y : B i x`, and a tail of type `C i x y`. With `i`, `x` and `y` fixed, the two logs and tails vary independently. The constructors reduce to the stored field. Any two finite compositions of the modeled let, beta and nested-pair wrappers preserve the view consisting of the key and the value. Different logs imply unequal rows. `Selection.witness` instantiates the claim's setting with two `Fin` fields and a proof in the tail.
* For arbitrary rows, equality of these **views** is equivalent to equality of their keys together with equality of the selected values after transport along that key equality. The proof uses `Selection.pair_eq` for a general dependent pair. This statement concerns propositional equality. A constant field type can permit the same value at unequal keys, as `Selection.differentKeys` shows. Conversely, equal keys can accompany unequal selected values.

## Recheck

From this directory, set `LEAN` to the absolute path of a Linux release binary and run either command.

```sh
"$LEAN" -j1 -DElab.async=false Selection.lean
python3 -B check.py "$LEAN"
```

The first command checks the eight named results and prints their axiom dependencies. [check.py](check.py) also tests three deliberately invalid substitutions in separate processes using `--stdin`. It checks the SHA-256 of the UTF-8, LF-normalized specification through the blank line before `-- Proofs`. That prefix was checked before adding proofs. In the first control, `sameLog` adds only the premise that the two logs agree. The check rejects it as an answer to the unchanged claim. The other two controls substitute equality of a different field and attempt to compare values of arbitrary dependent types without transport. No control edits the file on disk.

The [4.37.1 log](stable.log) and [December 28 nightly log](night.log) give the binary revisions, input hashes, stdout, stderr and exit codes. Each has exits 0, 1, 1, 1, 0 in that order. The original and restored runs report no axiom dependencies. The diagnostics agree across these two releases. Each rejection is a source-level type error and may occur during elaboration.

These are Lean value-level proofs and acceptance tests. They establish no cost bound or correctness theorem for the C++ checker. The wrappers are mathematical operations on values. They do not model expression metadata, memory sharing, reduction order, caches or the resource budget. No separate kernel implementation or Comparator was used here.

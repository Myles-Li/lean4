# Downstream checks on Lean 4.39.0-pre

The unpatched build uses [10a199ed](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e). Its version string omits the commit. [The build record](stock.sha256) identifies the executable, the array lemma module and its source in this run. Each group compiles its own clients and dependencies in a fresh directory. All runs use one Lean worker.

Both candidate libraries allow shorter proofs in all four ported Vive targets. Only the ordinary suffix rule preserves all four old scripts under strict warnings. The stronger pre-rules also simplify a count after dropping one item, at the cost of new unused-argument diagnostics. [The comparison](#rebuilt-library-comparisons) includes an unchanged file that fails a strict build and a repair that checks on all three libraries.

## Reserved files, as first checked

The [frozen selection](selection.md) has four Vive target modules and three dependencies from [578b8cbd](https://github.com/vive-code-lang/vive/tree/578b8cbd47a40c5ce46f0ed8293ec93e4bf4254b/core/Vive). The project pins Lean 4.19.0. We opened the holdout on the unmodified mainline build after the patch and the optional aid had been fixed. The [original replay](stock.json) includes every diagnostic, including blocked imports. The whole-file denominator for regression testing of those targets is **one**.

| Target, with link to slice proof | Unmodified on mainline |
|---|---|
| [Cursor, `startAt_eq_startAtArray`](https://github.com/vive-code-lang/vive/blob/578b8cbd47a40c5ce46f0ed8293ec93e4bf4254b/core/Vive/Core/Compaction/Cursor.lean#L45-L55) | Passes without warnings |
| [Operations, `splice_eq_updateRun`](https://github.com/vive-code-lang/vive/blob/578b8cbd47a40c5ce46f0ed8293ec93e4bf4254b/core/Vive/Core/IndexedBuffer/Operations.lean#L78-L92) | First error at 147:20, unknown `Subarray.size`. The proof at line 151 also has a fold type mismatch |
| [Rotation, `rotateOccupied_eq`](https://github.com/vive-code-lang/vive/blob/578b8cbd47a40c5ce46f0ed8293ec93e4bf4254b/core/Vive/Core/IndexedBuffer/Rotation.lean#L23-L39) | Blocked by missing `Operations.olean` |
| [IndexedBuffer, `reverseRange_ok`](https://github.com/vive-code-lang/vive/blob/578b8cbd47a40c5ce46f0ed8293ec93e4bf4254b/core/Vive/Core/IndexedBuffer.lean#L105-L111) | Blocked by missing `Operations.olean` |

The three unchanged imports `Pack`, `PackProof` and `Unread` all pass. `PackProof` reports two deprecations. The two adjacent controls `ArraySpec` and `ByteArray` also pass. There is one existing unused-argument warning in `ArraySpec`. Neither control is a direct suffix example. HumanEval70 and LeviCivita fail as unmodified modules. The first errors are respectively a disallowed native evaluation at 12:63 and an unknown `Array.mem_toList.mp` at 1972:45. These failures exclude both from successful-module regression counts.

## A separate port to reach the blocked proofs

[The first port](stock-vive-port.json) changes only [Operations, lines 147 and 151](https://github.com/vive-code-lang/vive/blob/578b8cbd47a40c5ce46f0ed8293ec93e4bf4254b/core/Vive/Core/IndexedBuffer/Operations.lean#L143-L151), plus three axiom queries. The size proof uses `Subarray.size_eq`. The fold proof rewrites `materialize`, `← Subarray.foldl_toList`, `Subarray.toList_eq` and `Array.foldl_toList`. Operations now passes. Rotation also passes with that ported dependency. The next failure in IndexedBuffer is at 57:4 in `exchange_perm`, where `simpa` leaves list indexing in the type. None of these API changes edits a target slice proof.

For a [strict comparison](stock-vive-strict.json), [vive.py](vive.py) uses that port and changes `simpa using` to `simpa using!` at line 57. It removes an unrelated unused `Array.getElem?_replicate` hint at line 46 and updates deprecated `if_pos` calls in the clients. The script keeps every definition and theorem statement. Each client runs as a separate complete file with `-DwarningAsError=true` and axiom queries. Dependencies are precompiled under normal warning handling. Only the passing goals have evidential value. Their printed axiom lists contain at most `propext`, `Classical.choice` and `Quot.sound`.

| Four targets in each row, same project | Stock, strict |
|---|---|
| Old, keep the upstream slice proofs | 4/4 |
| Compact, remove explicit slice unfolding but keep `List.take_of_length_le` | 4/4 |
| Short, also remove that length hint | 0/4 |
| Import, keep the old proofs and add `import ArraySlice` and `open scoped ArraySlice` | 4/4 |
| Use, invoke the scoped macro in Cursor and the explicit pre-rule in the other three | 4/4 |

All four short failures expose `(cells.toList.drop i).take (cells.size - i)`. In Cursor the extra operation is inside a right fold. In Operations it is under two appends. In Rotation and IndexedBuffer it is the remaining equality goal. The four edits demonstrate the same issue in distinct surrounding expressions. The rows reuse the same four modules. They are neither independent samples nor additional projects.

For Cursor, after the existing `rw [←Array.foldr_toList]`, the compact line is `simp [Unread.ofList, List.take_of_length_le]`. The scoped variant unfolds `Unread.ofList` and then uses `simp_array_slices`. In the three splicing proofs the explicit variant replaces the length hint by `↓ ArraySlice.toList_drop_eq_drop` in the compact proof, retaining each application's arithmetic facts. The stock hint already gives a short repair in all four cases.

## Opt-in controls on the same compiler

[A separate direct tactic study](DIRECT.md) uses existing lemmas with no new theorem. Its four Vive applications all require help in preparing the goal.

The [staged aid](../fix/staged/ArraySlice.lean) has SHA-256 prefix `fc86fd89`. Its [mainline client checks](stock-staged.json) match the [December 26 nightly checks](nightly-staged.json) on all 20 records, including the module itself and intentional negative controls. See [the one-line comparisons](MIGRATION.md) for the HumanEval, split and coefficient checks. The macro alone cannot supply a pairwise hypothesis or a missing list count theorem.

## Rebuilt library comparisons

[Candidate A](../../compat/suffix.patch) adds an ordinary post-rewrite for a suffix of an array's list. Its [build record](suffix.sha256) has the same Lean executable digest as stock and different array source and module digests. The [default checks](suffix.json), [first Vive port](suffix-vive-port.json), [strict Vive checks](suffix-vive-strict.json) and [staged checks](suffix-staged.json) use the same input bytes and flags as their stock counterparts.

With A, all eleven whole-source records match stock including diagnostics. The four short Vive variants now pass under strict warnings. The short Pairwise drop, plain split and plain coefficient proofs also pass. The short count still fails. Its [diagnostic](suffix.json) shows `List.take (xs.size - 1) xs.toList.tail`. Once `drop 1` has been rewritten to `tail`, the post-rewrite on `drop` no longer matches. Keeping the old explicit hint still works, even with strict warnings. The complete port with all three shortcuts still fails, now only at count. None of the previously passing inputs in these comparisons starts failing with A.

[Candidate B](../fix/array-slices.patch) includes three pre-rules plus the [ByteArray proof migration](../../compat/bytearray.patch) adding `List.drop_eq_nil_of_le`. We used that combined build throughout. Its [build record](narrow.sha256) matches the stock executable digest. The ByteArray source and private module differ while the public module digest is unchanged. Compare the [default checks](narrow.json), [first Vive port](narrow-vive-port.json), [strict Vive checks](narrow-vive-strict.json) and [staged checks](narrow-staged.json).

| Same selected clients in each column | Stock | A | B with ByteArray migration |
|---|---:|---:|---:|
| Unmodified Vive target already passing on stock, normal warnings | 1/1 | 1/1 | 1/1, three new warnings |
| Same target, warnings as errors | 1/1 | 1/1 | 0/1 |
| Ported Vive, strict Old | 4/4 | 4/4 | 1/4 |
| Ported Vive, strict Compact | 4/4 | 4/4 | 1/4 |
| Ported Vive, strict Short | 0/4 | 4/4 | 4/4 |
| Ported Vive, strict Import | 4/4 | 4/4 | 1/4 |
| Ported Vive, strict Use | 4/4 | 4/4 | 2/4 |
| Three original HumanEval fragments, normal warnings | 3/3 | 3/3 | 3/3, one new warning |
| Three short HumanEval fragments, normal warnings | 1/3 | 2/3 | 3/3 |
| HumanEval count, strict old / short / explicit | pass / fail / pass | pass / fail / pass | fail / pass / pass |
| Plain split and plain coefficient, strict | 0/2 | 2/2 | 2/2 |
| Original coefficient chain, strict | pass | pass | pass |

The record sets overlap. We checked every newly failing record against stock. With B, each new failure is a strict unused simp argument error. In the default group, 5 of the 22 stock passes turn into failures. These are the original isolated count and the four alternatives HintCount, HintSplit, CoeffHint and CoeffPre, all of which explicitly pass `List.take_of_length_le`. None of the six previously passing unmodified files in that group changes its exit status under ordinary warnings. Of those six only Cursor is a direct target from the reserved project. The other five are its project's three imports and two adjacent controls. The strict staged count variant can also fail because the local `↓ ArraySlice.toList_drop_eq_drop` is redundant, which affects the complete imported port. Combining the strongest library with a local rule can thus require its own migration.

### Confirming the strict failures on unchanged files

After observing the warnings, we repeated the unchanged Cursor file with its unchanged Unread dependency, changing only the client warning flag. We also repeated the unchanged Rotation file against the previously described Operations port. Source hashes match the originals in both cases. See the [stock](stock-vive-warning.json), [A](suffix-vive-warning.json) and [B](narrow-vive-warning.json) follow-ups. These runs impose a warning policy for comparison. We make no claim about Vive's own CI policy.

* **Cursor** fails only on B. The three arguments at 55:25, 55:37 and 55:51 are `Array.drop`, `List.extract` and `List.take_of_length_le`.
* **Rotation** fails only on B. The argument at 36:52 is `List.take_of_length_le`. Rotation depends on the API port, so we exclude it from the unchanged-project denominator.
* **IndexedBuffer** in the separate ported comparison reports the same unused length hint at 111:74. Operations keeps passing under strict warnings with its original slice argument.

The three affected proofs can instead use the existing extract equalities. In Cursor, replace line 55 with the following command.

```lean
    simp only [Unread.ofList, Array.toList_extract, Array.size_eq_length_toList, ← List.drop_eq_extract]
```

In Rotation and IndexedBuffer, first use `simp only [splice, Array.toList_append, Array.toList_extract, Array.size_eq_length_toList, ← List.drop_eq_extract]`. Then use the existing list and arithmetic facts, as in [warning_clients](vive.py). All three explicit scripts pass strict checking on each library. They were chosen after seeing the diagnostic and use no local aid or linter suppression.

## Reproduction

Follow [the cache setup](README.md#reproduce). The default group already records each original Vive file. Run the groups separately to preserve each stage's diagnostics.

```sh
python3 -B replay.py --group vive-port --lean "$STOCK" --cache "$WORK" --output "$WORK/stock-vive-port.json"
python3 -B replay.py --group vive-strict --lean "$STOCK" --cache "$WORK" --output "$WORK/stock-vive-strict.json"
python3 -B replay.py --group vive-warning --lean "$STOCK" --cache "$WORK" --output "$WORK/stock-vive-warning.json"
python3 -B replay.py --group optin --lean "$STOCK" --cache "$WORK" --output "$WORK/stock-staged.json"
for stem in stock stock-vive-port stock-vive-strict stock-vive-warning stock-staged
do
  python3 -B verify.py "$stem.json" "$WORK/$stem.json"
done
```

Each exact comparison checks the whole result including negative controls. `verify.py --changes` instead requires identical source hashes and invocation flags, then reports any differences. Keep the staged module available for `vive-strict` and `optin`. `--aid` overrides its path.

For a rebuilt library set `PATCHED` to its Lean executable and `LABEL` to the corresponding result prefix. Use `suffix` for A and `narrow` for B with the ByteArray migration.

```sh
for group in all vive-port vive-strict vive-warning optin
do
  case "$group" in
    all) part= ;;
    optin) part=-staged ;;
    *) part="-$group" ;;
  esac
  out="$WORK/$LABEL$part.json"
  python3 -B replay.py --group "$group" --lean "$PATCHED" --cache "$WORK" --output "$out"
  python3 -B verify.py "$LABEL$part.json" "$out"
  python3 -B verify.py --changes "stock$part.json" "$out"
done
```

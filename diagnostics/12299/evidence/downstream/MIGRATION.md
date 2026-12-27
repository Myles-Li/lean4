# When a local hint is enough

Several real proof sites already have short alternatives on the stock library. In these cases a reason to opt in is to make the desired form available alongside existing proofs, without changing their default simplification. We tested compact proof bodies, with no search for a shortest possible proof.

## Evidence from the December 26 nightly

See [stock and supplementary checks](nightly-extra.json), the [initial aid](nightly-initial.json) and the [staged aid](nightly-staged.json). All supplementary fragments run with `-DwarningAsError=true`. The two aid versions have the same exit status in each of 19 client checks, including expected failures. Each aid also compiles under strict warnings. The diagnostics differ on the two unsuccessful attempts to use the macro alone. Compiling the entire port with its old slice proofs after importing the aid passes. Replacing the three slice proofs as shown below also passes. Both port runs check the axiom lists of the three slice proofs and the final sorting theorem. They list only `propext`, `Classical.choice` and `Quot.sound`.

| Target | Compact stock proof | After importing the aid |
|---|---|---|
| Pairwise take | `simpa using h.take (i := i)` | same |
| Pairwise drop | `simpa [List.take_of_length_le] using h.drop (i := i)` | `rw [ArraySlice.toList_drop_eq_drop]; exact h.drop` |
| Count after dropping one | `simp [← count_toList, List.take_of_length_le, List.count_tail, head?_toList]` | `simp [← count_toList, ↓ ArraySlice.toList_drop_eq_drop, List.count_tail, head?_toList]` |
| Split specification | `simp [splitArray, List.take_of_length_le]` | `unfold splitArray_postcond splitArray` then `simp_array_slices` |
| Fold over a suffix | `simp [coeffAtExp, ↓ ← Array.foldl_toList, List.take_of_length_le]` | `rw [coeffAtExp, ← Array.foldl_toList]` then `simp_array_slices` |

For the split tests in this table, the two unused parameters of the generated definitions were given leading underscores. The original theorem signature, including the precondition, is unchanged. The separate [SplitPort run](nightly-dev.json) preserves the two parameter names and records their warnings.

Three comparisons clarify where the simplifier needs help.

* **The macro has a limited job.** It cannot close the Pairwise and count proofs on its own. The proof still needs `h.drop` or the corresponding list count and head facts. Simply importing and opening the scope also leaves the two shorter default proofs failing as before.
* **The rewrite phase matters.** Dropping the down arrow in the count proof leaves a redundant `List.take` around the tail. On the split specification, one pre-rewrite alone after unfolding leaves the extra `take` on the second projection. The macro succeeds there.
* **Rewriting the enclosing fold first matters too.** In the stock one-line fold proof, omitting the down arrow on `← Array.foldl_toList` leaves a fold with its bound already simplified. A robust alternative across library versions uses `rw` on the coefficient definition and the fold, then converts the extract using `Array.toList_extract`, `Array.size_eq_length_toList` and the reverse of `List.drop_eq_extract`.

## A proof used by another proof

[Alok Singh's coefficient lemma](https://github.com/alok/LeviCivita/blob/107326874e9fbd12d514c26f72c8cfc9549db94b/LeviCivita/Core.lean#L1420-L1447) already removes exactly the extra `take` in the suffix formula. This is a later addition to our development examples, separate from the reserved Vive checks. The repository pins [the November 27, 2025 nightly](https://github.com/alok/LeviCivita/blob/107326874e9fbd12d514c26f72c8cfc9549db94b/lean-toolchain). The unchanged file contains unrelated placeholders and fails on the December 26, 2026 nightly, first at line 1972. It is excluded from any count of previously successful modules.

To test the actual local proof rather than infer its status from a large failing file, [extensions.py](extensions.py) reads the pinned file and keeps lines 1–2, 26–45, 69, 759, 1357–1358, 1364–1380, 1420–1431 and 1434–1447. These include the term representation, the coefficient definition, a supporting fold lemma, `coeffAtExp_extract` and its immediate client `coeffAtExp_extract_cons`. The script closes the section and namespaces and prints the axiom lists of both coefficient lemmas. The original excerpt passes. Alternatives replace only the proof body at lines 1423–1431. The [project's elaborator options](https://github.com/alok/LeviCivita/blob/107326874e9fbd12d514c26f72c8cfc9549db94b/lakefile.lean#L4-L9) are included for this project.

The short `rw` prefix followed by plain `simp` leaves the redundant take. Giving the same prefix and `simp [List.take_of_length_le]` works on stock. With the aid, both the two-step tactic in the table and `rw [coeffAtExp, ← Array.foldl_toList, ArraySlice.toList_drop_eq_drop]` work. The dependent proof is unchanged in all alternatives. Both checked declarations in the successful trials have only the three standard axioms listed above.

## Replay

Use the [source cache and executable setup](README.md#reproduce). Supply the pinned aid paths explicitly if the directory layout differs. The initial version has SHA-256 prefix `95f805b6`, the staged version `fc86fd89`.

```sh
python3 -B replay.py --group extra --lean "$NIGHTLY" --cache "$WORK" --output "$WORK/extra.json"
python3 -B replay.py --group optin --lean "$NIGHTLY" --cache "$WORK" --aid ../fix/ArraySlice.lean --output "$WORK/initial.json"
python3 -B replay.py --group optin --lean "$NIGHTLY" --cache "$WORK" --aid ../fix/staged/ArraySlice.lean --output "$WORK/staged.json"
python3 -B verify.py nightly-extra.json "$WORK/extra.json"
python3 -B verify.py nightly-initial.json "$WORK/initial.json"
python3 -B verify.py nightly-staged.json "$WORK/staged.json"
```

The default `all` group includes the supplementary stock checks. It does not import an aid. The `optin` group compiles the aid, imports it into each client and opens its scope. Keep results from these two modes separate.

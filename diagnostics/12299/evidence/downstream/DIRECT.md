# Using only existing lemmas in a scoped tactic

[DirectSlices.lean](../../compat/DirectSlices.lean) adds no conversion theorem. After `import DirectSlices` and `open scoped DirectSlices`, `simp_via_list` can close a goal by first using a small simp set and then ordinary simplification. This is a separate local alternative to [the staged aid](MIGRATION.md). The [strict replay](stock-direct.json) uses the [unmodified mainline build](stock.sha256) and the module with SHA-256 prefix `777794e1`.

## What the four Vive targets require

The same [four ported Vive clients](MAINLINE.md) pass with their original slice proofs after the import and scope opening. Direct substitution of the macro at the final proof step fails in **all four**. In Cursor we replace both the prefix and suffix steps. The prefix works and the suffix fails. The other three target the splicing arguments. [direct.py](direct.py) retains each failed attempt.

With application-specific steps, three of the first four variants pass. One follow-up also succeeds on Rotation. This last variant was selected after inspecting its failure. These are proofs with local preparation, with no claim that the macro alone solves these applications. The [stock length hint](MAINLINE.md#a-separate-port-to-reach-the-blocked-proofs) already suffices on all four and often takes less text.

| Client | Steps around the macro |
|---|---|
| Cursor | After the original fold rewrite, use `unfold Unread.ofList` and then `simp_via_list`. The macro also proves the prefix goal. |
| Operations | Use the macro to prove the local equation `tail` below. Keep the existing fold argument and index bound, with `↓ tail` in the `simpa` call. |
| IndexedBuffer | Use `simp only [splice, Array.toList_append, Array.toList_reverse]` and then `simp_via_list`. |
| Rotation | Prepare the spliced lists and index sums as shown below. The version omitting `List.drop_drop` is the recorded `RotationDirectUse` failure. The follow-up is `RotationDirectDropDrop`. |

The relevant replacement in Operations uses the existing witness `put`.

```lean
    have tail : (cells.drop (first + items.size)).toList =
        cells.toList.drop (first + items.size) := by simp_via_list
    simpa [splice, ↓ tail,
      Nat.min_eq_left (show first ≤ cells.size by omega)] using congrArg Array.toList put.symm
```

In Rotation, simplifying a nested drop first exposes the sums to the two existing arithmetic lemmas. Without that step the arguments for both sums are unused during the first pass. They are absent from the closing tactic.

```lean
    simp only [splice, Array.toList_append, List.drop_take, List.drop_drop, List.take_take,
      Nat.add_sub_of_le h.1, Nat.add_sub_of_le (Nat.le_trans h.1 h.2.1),
      show min (cut-first) (stop-first) = cut-first by omega,
      show stop-first-(cut-first)=stop-cut by omega]
    simp_via_list
```

## Other clients

* **HumanEval70**. The complete [port](README.md#what-each-input-measures) passes both after opening the scope and after changing the slice proofs. The macro by itself fails on the isolated Pairwise drop and count goals. In the successful port it establishes the local suffix equation for each proof. Rewriting by that equation allows `exact h.drop` in the first. In the second, use `simp [← count_toList, ↓ tail, List.count_tail, head?_toList]` where `tail` is the equation at index one. The take proof uses `simpa using h.take (i := i)`.
* **LJ0077**. For the [core split specification](MIGRATION.md), `unfold splitArray_postcond splitArray` followed by `simp_via_list` passes.
* **LeviCivita**. The [original coefficient proof chain](MIGRATION.md#a-proof-used-by-another-proof) passes after importing the tactic. So does the replacement `rw [coeffAtExp, ← Array.foldl_toList]` followed by `simp_via_list`. The proof of the next theorem remains unchanged.

## Replay

After [fetching the pinned sources](README.md#reproduce), run the following. Supply `--direct` if the tactic source is elsewhere.

```sh
python3 -B replay.py --group direct --lean "$STOCK" --cache "$WORK" --output "$WORK/stock-direct.json"
python3 -B verify.py stock-direct.json "$WORK/stock-direct.json"
```

The 25 records comprise the tactic, four dependencies, thirteen Vive client attempts and seven other attempts. All 20 client attempts use warnings as errors. Each accepted client's selected axiom lists are checked by [verify.py](verify.py). Failures are retained as limits of the attempted scripts. The trials reuse dependencies, modules, theorems and variants. An aggregate success rate would therefore be misleading.

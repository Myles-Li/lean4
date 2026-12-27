# A local four-rule simplification

On the [stock Lean revision](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e) the following line handles common mixed take, drop and extract goals using existing theorems. It needs no new import or global attribute. For example, try it on `((xs.drop i).take j).toList = (xs.toList.drop i).take j`.

```lean
simp only [Array.toList_extract, Array.size_eq_length_toList, List.extract, ← List.drop_eq_extract] <;> simp
```

For a single drop under a function, the shorter `simp only [Array.toList_extract, Array.size_eq_length_toList, ← List.drop_eq_extract]` works. For the bare equality `(xs.drop i).toList = xs.toList.drop i`, the term `Array.toList_extract.trans List.drop_eq_extract.symm` suffices. See [Short.lean](Short.lean) for the checked statements, including a one-sided guard.

## Why the first pass matters

The first pass uses [`Array.toList_extract`](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Data/Array/Lemmas.lean#L2864-L2869) and expresses array sizes as list lengths. Unfolding [`List.extract`](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Data/List/Basic.lean#L1093-L1104) exposes both inner conversions in the double-drop case. The reverse drop theorem then matches the full suffix twice, even in the expanded take/drop form. Finally ordinary `simp` merges the two list drops. This depends on current reducibility and matching behavior.

The [trace and negative controls](short/controls.log) show that omitting `List.extract` leaves nested takes. Omitting **`only`** enables `Array.length_toList` in the same pass as its inverse. Lean warns about a loop and exhausts the default recursion depth. The script checks for these failures explicitly.

## Which arguments can be removed?

[ablate.py](ablate.py) uses 23 development probes including mixed extract paths, bounds, lengths, round trips and vector inputs. In the [ablation table](short/ablation.tsv), 1 to 4 refer to the arguments in the one-line recipe, in order. Each of their 24 permutations closes the same 16 of 23 probes. The seven misses are two round trips, three oversize takes and two vector probes. On eight probes involving drop, all 41 shorter ordered subsets, including the empty list, close at most one. Only permutations of 1, 2 and 4 close that one probe, `D_under_f`. This comparison is confined to subsets of these four arguments in the displayed tactic.

The rows `remove-1` through `remove-11` delete one argument at a time from the first branch of [DirectSlices](../../compat/DirectSlices.lean), in its own source order. The fallback is disabled for this comparison. All eleven arguments have a witness that fails on removal. For example, the first protects round trips and the ninth projects vectors. The seventh rewrites a difference of lengths back to the length of the dropped list, allowing the eighth to cancel the take. Replacing that pair with `← List.drop_eq_extract` gives a ten-argument variant that still closes 23/23. The larger regression suite below distinguishes them.

## Regression on the previously evaluated batches

The [frozen suite](../generator/PROTOCOL.md) has 72 development and 80 held true equations. We reused both batches after earlier experiments, so this is a regression comparison. Each row also rejects all four false controls per batch. The [counts by family and case IDs](short/summary.tsv) show gains and losses against plain `simp`. A fallback means `solve | <two passes> | simp`, which tries ordinary simplification again on the original goal.

| Proof | Development | Held | Lost stock successes (dev, held) |
| --- | ---: | ---: | ---: |
| Plain `simp` | 26/72 | 31/80 | – |
| Four arguments | 55/72 | 64/80 | 1, 8 |
| Four with fallback | 56/72 | 72/80 | 0, 0 |
| Ten with fallback | 72/72 | 78/80 | 0, 0 |
| Seven with fallback | 72/72 | 80/80 | 0, 0 |
| [Eleven in the pinned macro](../generator/direct.py) | 72/72 | 80/80 | 0, 0 |

The four-argument line loses `dev_007` (take one past the array size) and eight held round trips. The ten-argument variant still misses `held_001` and `held_006` (drop zero or take the full size of an append). Both leave `List.take (a.size + b.size) a.toList = a.toList`. These are regressions relative to the eleven-argument macro. Plain `simp` also missed those two goals.

The seven-argument alternative was devised **after** inspecting these failures. It adds `↓ Array.toArray_toList` and `Vector.toList_toArray` to the first four arguments, then uses `simp [List.take_of_length_le]` in the second pass. A [separate test](cycle7.py) enables `List.toArray_drop` locally and conjoins a list-to-array equality with a drop goal. The seven-argument variant hits [maximum recursion depth](short/cycle7.log) even with the fallback. The pinned macro succeeds because it isolates the general cancellation in the restricted first pass. This is a reason to keep the longer version for reuse.

The first-pass rules of each inline variant also run separately on a hypothesis. They yield the requested short type on 8/8 and the previous type on 0/8 in each batch. These shape checks use `simp only [...] at h` followed by `exact h`, independent of the closing tactics. A successful proof can still have unused arguments. Among successful true equations, the four-argument recipe produced such warnings on 12/55 and 2/64, the fallback version on 13/56 and 2/72. The ten- and seven-argument inline lists produced them on every success. All warnings are retained. [Short.lean](Short.lean) gives warning-free examples. The ablation screen alone suppresses unused-argument warnings to compare intentionally redundant subsets.

## Replay

Run in this directory with Python 3.10 or later. Set `LEAN` to the absolute path of stock Lean at the revision above and `OUT` to a fresh output directory. The macro source must have SHA-256 `777794e11ae3041bfdad0f74a9a26249f6be25bab5759655aac5a672d52fb836`.

```sh
"$LEAN" -j1 -DwarningAsError=true Short.lean
python3 -B short_controls.py "$LEAN"
python3 -B ablate.py "$LEAN" ../../compat/DirectSlices.lean
python3 -B cycle7.py "$LEAN" ../../compat/DirectSlices.lean
for mode in four four_fallback ten_fallback seven_fallback
do
    python3 -B four.py "$LEAN" --mode "$mode" --out "$OUT"
done
python3 -B summarize.py --archive short --from-logs "$OUT"
```

The [regression runner](four.py) checks the input manifest and stock receipts, records the full diagnostics and rechecks positive proofs with their axioms in fresh processes. Each UTF-8 JSON file in [short](short) contains one mode and one split. The final command compares the regenerated JSON with the archive and prints the family table. Omit `--from-logs` to recount the archived table alone. The eleven-argument results are in the separate [development](../generator/dev-direct.json) and [held](../generator/held-direct.json) reports.

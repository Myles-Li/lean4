# Which rewrite fires first?

For an opt-in proof using only existing lemmas, see the [four-rule recipe and its failure cases](Short.md).

A proof of the desired equality can conceal a long intermediate term. On the [pinned nightly](https://github.com/leanprover/lean4/commit/7ce91483473c10498e939add51e96b26f0008bbb), a local version of [Mathlib's `List.take_eq_self_iff`](https://github.com/leanprover-community/mathlib4/blob/7add7c3c0f9542cc0b7111ba43b5473e48a228aa/Mathlib/Data/List/TakeDrop.lean#L42-L46) suffices to close the first example below. The second still fails. Its residual goal shows the extra `take` under the arbitrary function `f`. Our control proves the equivalence in core Lean without importing Mathlib.

```lean
variable {α : Type} (xs : Array α) (i : Nat) (f : List α → Nat)
example : (xs.drop i).toList = xs.toList.drop i := by simp
example : f (xs.drop i).toList = f (xs.toList.drop i) := by simp
```

## Priority and traversal order

[cmlsharp's report](https://github.com/leanprover/lean4/issues/12299) proposes direct conversion lemmas. In the [Zulip discussion](https://leanprover-community.github.io/archive/stream/113488-general/topic/Over.20eager.20simplification.20of.20Array.2Edrop.html), Kim Morrison suggests lowering the priority of both expansions while retaining the extract API. Eric Wieser suggests conditional cancellation of a long enough list take. Robin Arnez points out the role of abbreviations. [Batteries already provides the drop equation](https://github.com/leanprover-community/batteries/blob/3424b3f227fd2cd7257cfb26a7f5ad44a6c0a470/Batteries/Data/Array/Lemmas.lean#L47-L49).

[Lean's bottom-up traversal](https://lean-lang.org/doc/reference/latest/The-Simplifier/Simp-sets/) explains why priority alone is insufficient. The [rewrite traces](nightly/trace.log) show three effects.

* In `low_post`, even at priority 100 the child `drop` expands before its parent is considered. At the parent, `Array.toList_extract` wins.
* In `high_post`, a parent rule at priority 10000 can recognize the expansion of a **single** drop. For nested drops `Array.extract_extract` has already fused the children. The outer rule sees a bound containing `min`.
* The `narrow` rules run before the children. The second drop moves through `toList`, the first follows it, then `List.drop_drop` adds the indices. The old proof against a fused extract now has two different endpoints.

## Development comparisons

The [matrix](nightly/phase.tsv) tests 39 selected development goals under 25 strategies in separate Lean processes. Each entry asks if one `by simp` succeeds. A minus denotes an unsolved goal or no progress. Other diagnostics abort the script. Here D and T mean drop and take in execution order. The two-step column counts DD, DT, TD and TT. "Kept" counts the 23 stock successes. These rows include deliberate counterexamples and share some examples with the other checks. Do not pool the counts or infer a project-wide success rate.

| Local change | D under f | Two-step / 4 | Kept / 23 | All / 39 |
| --- | --- | ---: | ---: | ---: |
| stock | fails | 0 | 23 | 23 |
| iff | fails | 0 | 23 | 27 |
| low_post | fails | 0 | 23 | 23 |
| high_post | passes | 0 | 21 | 24 |
| conditional or low_post_conditional | passes | 0 | 21 | 26 |
| trim | passes | 0 | 22 | 25 |
| trim_bound | passes | 1 | 23 | 29 |
| trim_merge | passes | 4 | 22 | 32 |
| pre_trim | passes | 4 | 15 | 26 |
| narrow | passes | 4 | 17 | 28 |
| narrow_bridge | passes | 4 | 18 | 29 |
| narrow_bound | passes | 4 | 19 | 30 |
| narrow_round | passes | 4 | 17 | 30 |

The precise declarations and attributes are in [phase.py](phase.py). The local simulations use fresh names when changing a registered rule's priority or phase, avoiding interference from the erased name. Use the imported-library checks to evaluate actual patches.

* `trim` adds just the post-order cancellation of `(xs.toList.drop i).take (xs.size - i)`. This shortens a single drop and preserves the original issue's displayed equality. It breaks `old_drop_twice` because the cancellation hides a `List.drop_take_self` redex.
* `pre_trim` adds pre-order conversion for every array take and drop alongside the post-order cancellation. `narrow` restricts pre-order take conversion to an inner extract and moves cancellation to pre-order. This retains the single-take pop and oversize cases. It still loses five fused-extract equalities and `old_drop_twice`.
* `bridge` adds `min (i + (n - i)) n = n`, recovering the fused DD goal. `bound` instead adds `n ≤ i + (n - i)`, a corollary of `Nat.sub_le_iff_le_add'`. This both triggers `Nat.min_eq_right` and closes `old_drop_twice`. Global arithmetic changes would require wider testing. In particular, the observed retention for `trim_bound` breaks down on an additional goal outside this table, `((xs.toList.drop i).take (xs.size-i) = (xs.toList.drop i).take j) ↔ (xs.size-i = min j (xs.size-i))`.
* `round` moves `Array.toArray_toList` to pre-order. It resolves two round trips but changes traversal even for unrelated arrays. `trim_merge` activates five extra list and arithmetic rules. It handles the four two-step targets yet still fails DDD and TTD. Neither experiment justifies a global change of that reach.

## A cycle even when the linter passes

Run the following on the unmodified toolchain with and without the attribute.

```lean
attribute [local simp low] List.take_of_length_le
example {α : Type} (ys : List α) (i : Nat) :
    (ys.drop i).toArray = ys.toArray.extract i := by simp [List.toArray_drop]
```

The [actual diagnostics](nightly/loop.log) show a looping-theorem warning and recursion-depth failure only with the general cancellation enabled in the tested variants. This test explicitly supplies `List.toArray_drop`. It makes no claim of a loop in the default simp set. At low priority the cycle goes through `List.size_toArray`, `List.extract_toArray`, `List.extract_eq_take_drop` and conditional cancellation. `List.length_drop` discharges the condition. The last step returns the original `(ys.drop i).toArray`. The array-specific cancellation avoids matching this arbitrary list.

[lint.py](lint.py) executes [Batteries' actual `simpNF.test`](https://github.com/leanprover-community/batteries/blob/3424b3f227fd2cd7257cfb26a7f5ad44a6c0a470/Batteries/Linter/Simp.lean) after checking registration of each named theorem. The [results](nightly/lint.log) include both new rules and 22 selected neighbors. With default priority the general conditional rule shadows `List.take_length` and `List.take_nil`. Lowering the priority clears both reports while retaining the cycle above. Both ordinary post-order conversion lemmas fail the linter. The narrow simulation passes 25 checks, the one-rule trim passes 23. This is a targeted test of left-hand sides.

## What Lean proves about termination

[SliceTermination.lean](SliceTermination.lean) defines a first-order term language. Its 23 root rules include `extract_extract`, array expansion, the list projection and expansion, conversions, lengths, drop fusion and the proposed shortcuts. It also includes the optional arithmetic bridge and **all** takes for the conversion shortcut. Its set of root rules is deliberately broader than those specific proposals. In particular, expressions measured under stock simp need not be terminal here.

* `SlicePhase.accepted` proves well-foundedness under arbitrary subterm rewrites by assigning a strictly decreasing natural number to each tree. This covers duplication of indices and array subtrees. It uses `propext`, `Classical.choice` and `Quot.sound`. A proof for root rewrites alone is [rejected](nightly/termination.log) at the fixed claim.
* `SlicePhase.twoTerminalForms` exhibits two distinct terminal descendants of the same nested pair of expanded takes. One path moves the outer take first, the other fuses the extracts first. Both project a lone take via ordinary extraction. The missing list identity is `List.take_take`.
* `SlicePhase.rejected` proves failure of well-foundedness after two extensions, the drop-to-array rule and the exact suffix-length cancellation instance under `toArray`. Its witness is a five-step cycle for arbitrary terms. This result and the two-endpoint witness use no axioms.

The proof concerns exactly the displayed rewrite system. It omits unrelated simplifications, conditional rules such as `Array.extract_of_size_lt`, arbitrary definitional equality, discharger recursion and Lean's traversal policy. The weights give no runtime estimates.

## Replay

We also ran the checks on [mainline 10a199ed](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e). The [development matrix](main/stock/phase.tsv), [linter controls](main/stock/lint-local.log), [loop test](main/stock/loop-local.log) and [tree proof](main/stock/termination.log) match the corresponding nightly logs byte for byte. Running the 39 goals without any extra declarations on the compiled libraries gave the following results. Each column matched its corresponding simulation on every goal.

| Imported library | Closed / 39 | Linter checks passed | Explicit drop-to-array test |
| --- | ---: | ---: | --- |
| [Stock](main/stock/default.tsv) | 23 | [22/22](main/stock/lint.log) | [pass](main/stock/loop.log) |
| [A, post-order trim](main/suffix/default.tsv) | 25 | [23/23](main/suffix/lint.log) | [pass](main/suffix/loop.log) |
| [B, narrow pre-order rewrites](main/narrow/default.tsv) | 28 | [25/25](main/narrow/lint.log) | [pass](main/narrow/loop.log) |

[A](../../compat/suffix.patch) adds one post-order rule. [B](../fix/array-slices.patch) includes three pre-order rules and was tested with the [ByteArray proof migration](../../compat/bytearray.patch) in the compiled library. That proof adds `List.drop_eq_nil_of_le` to a local simp call. This evidence does not establish that B builds without the migration. The actual retained stock successes are 22/23 for A and 17/23 for B. The [stock](main/stock/residuals.tsv), [A](main/suffix/residuals.tsv) and [B](main/narrow/residuals.tsv) reports list the unsolved goals. All three binaries reproduced the [tree proof and rejection control](main/narrow/termination.log). The linter scope is the 22 names in `WATCH` plus the new declaration names, with no extra test theorems injected.

Use Python 3.10 or later and the Lean binary from the pinned nightly (Linux x86-64, 2026-12-26). Set `BATTERIES` to a checkout of `3424b3f227fd2cd7257cfb26a7f5ad44a6c0a470` and `LEAN` to the absolute executable path. Run in this directory. The linter compiles five Batteries modules in a temporary directory. Keep unrelated Lean modules off `LEAN_PATH`.

```sh
"$LEAN" --version
python3 -B phase.py --lean "$LEAN" --check nightly/phase.tsv
python3 -B lint.py "$BATTERIES" --lean "$LEAN" --details
python3 -B loop.py --lean "$LEAN"
python3 -B check_termination.py --lean "$LEAN"
python3 -B phase.py --source narrow_bound --trace DD_as_extract | "$LEAN" -j1 --stdin
```

Use `--select stock trim narrow` for a smaller local comparison and `--details` to print residual goals. To replay any entry of [trace.log](nightly/trace.log), substitute its strategy and goal in the last command. A failing goal gives Lean exit 1.

For each compiled candidate use its own Lean binary in place of `$PATCHED`. Supply the full names of the added simp lemmas to the linter. For stock use `--actual` alone. For A pass only `Array.take_size_sub_drop_toList`. The command below includes all three names for B.

```sh
python3 -B phase.py --lean "$PATCHED" --actual
python3 -B phase.py --lean "$PATCHED" --actual --details
python3 -B loop.py --lean "$PATCHED" --actual
python3 -B check_termination.py --lean "$PATCHED"
python3 -B lint.py "$BATTERIES" --lean "$PATCHED" --actual \
    Array.toList_take_extract Array.toList_drop_eq_drop Array.take_size_sub_drop_toList
```

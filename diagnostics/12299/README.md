# Lean 4 #12299 · Short array slices without changing old proofs

**Recommendation.** Keep the default rules unchanged for now. For a single suffix with the usual Init imports and simp set, use `simp [List.take_of_length_le]`. For mixed slices, [DirectSlices.lean](compat/DirectSlices.lean) supplies a scoped tactic made entirely from existing Lean lemmas. [ArraySlice.lean](evidence/fix/staged/ArraySlice.lean) offers explicit conversions and a different strategy that can preserve array-specific rewrites such as `pop`. Either module can be imported alone on stock Lean.

The most useful regression we found is an **empty interval**. An early rule for `Array.drop` can change a goal whose only slice operation is `extract`. Our three-rule library experiment broke [Lean's ByteArray append proof](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Data/ByteArray/Basic.lean#L187-L191). A test using the usual full imports misses the failure.

## Reproduce the failure on stock Lean

Run `lean -j1 compat/End.lean` on [10a199ed](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e). The following pair is enough. Keep the minimal import.

```lean
module
prelude
import Init.Data.Array.Lemmas

example (xs : Array Nat) : (xs.extract xs.size xs.size).toList = [] := by simp

example (xs : Array Nat)
    (d : ∀ (a : Array Nat) (i : Nat), (a.drop i).toList = a.toList.drop i) :
    (xs.extract xs.size xs.size).toList = [] := by simp [↓ d]
```

The first proof passes. The second leaves `List.drop xs.size xs.toList = []`. The premise models a single pre-order rewrite. [TryBoth.lean](compat/TryBoth.lean) proves it with full imports. A [separate provider](evidence/review/RuleProvider.lean) proves the conversion equations for clients with minimal imports. Adding `List.drop_eq_nil_of_le` to that simp call works. Importing `Init.Data.List.TakeDrop` also works. The [trace and ablations](evidence/review/Imports.md) show why.

* Without the early rule the subtraction becomes zero before Lean removes the take.
* An early drop conversion can match the array extract since drop is an abbreviation. An early full-suffix trim alone can instead match the resulting **list extract**. The drop route bypasses the take. The trim route removes it before the subtraction reduces to zero.
* With the wider import, `List.drop_eq_nil_iff` lets Lean prove the new goal. Removing just that lemma in the traced test with start `xs.size + n` brings back the failure.

The [original report](https://github.com/leanprover/lean4/issues/12299) concerns the extra `take` under ordinary imports. That behavior is present on February 3, March 5 and the December snapshot. The **new import-sensitive test** passes on the February nightly and fails on the latter two. The [public import graph](evidence/history/imports.md) changes at [#12276](https://github.com/leanprover/lean4/pull/12276). We checked the source boundary and did not bisect adjacent binaries.

## Use the local options

For example, copy [DirectSlices.lean](compat/DirectSlices.lean) to your source root, then run `lean -j1 -o DirectSlices.olean DirectSlices.lean`. In a second file use

```lean
import DirectSlices
open scoped DirectSlices

example (xs : Array Nat) (i j k : Nat) :
    (((xs.drop i).extract j k).take i).toList =
    ((xs.toList.drop i).extract j k).take i := by simp_via_list
```

Save this as `Use.lean` next to the module and run `LEAN_PATH=. lean -j1 Use.lean`.

The restricted first pass converts sizes to list lengths, unfolds extracts and uses `← List.length_drop` to recognize a suffix length. Then `List.take_length` removes the redundant take. It keeps general conditional cancellation separate from user simp rules and tries ordinary simp again on the original goal if needed. A [four-rule inline version](evidence/normal/Short.md) covers many common goals. Removing `only` can put opposite length rewrites together and exhaust the recursion limit.

| When | What to use |
|---|---|
| One drop under a predicate | `simp only [Array.toList_extract, Array.size_eq_length_toList, ← List.drop_eq_extract] at h` |
| Mixed slices, vector inputs or a size compared with a list length | `simp_via_list` |
| A prefix that should turn into `pop`, or an explicit local conversion | [Staged tactic and examples](evidence/fix/README.md) |
| An existing proof uses the fused extract or explicitly rewrites the remaining take | Keep its ordinary `simp` or [name the expansion](evidence/review/Migration.lean) |
| A stable, compact proof already exists | Keep it. Trying more rules can cost extra heartbeats. |

Both tactics attempt to close goals. Neither changes the default normal form. [TryBoth.lean](compat/TryBoth.lean) checks both imports, examples in either order and a following rewrite that needs the old form. The same module name also appears in an earlier [development variant](evidence/fix/ArraySlice.lean). Use the file under **staged** for normal use.

For a file that mixes the two styles, [SliceClient.lean](compat/SliceClient.lean) gives a file-local macro that tries the staged proof and falls back to the direct one. Both branches are useful in that file. In strict mode the five examples and the 113 old equalities passed with Init alone and with Batteries imported. A literal fallback repeated at every call site instead triggered 113 warnings with Batteries because the first branch already solved each of those old goals. Use the simpler tactic when one is enough.

## Compare like with like

[cmlsharp](https://github.com/leanprover/lean4/issues/12299) reported the long form and proposed conversions. The drop lemma already exists in [Batteries](https://github.com/leanprover-community/batteries/pull/1589). [Paul Reichert's draft #12703](https://github.com/leanprover/lean4/pull/12703) implements both conversions as part of a broader change. Our question is how much old proof behavior survives, including when core imports are smaller. See [prior work](evidence/history/README.md) and [credits](CREDITS.md).

### March draft against its merge base

On the matched March pair `333ab1c6 → 035baff7`, the draft improves the direct chain checks from 1/62 to 62/62. In [a separate comparison](evidence/review/PR.md), composition and observation of list extracts improve from 1/8 to 8/8. There is a tradeoff. Of 113 equations deliberately written against the old simplifier's results, 15 still close by ordinary simp on the draft. The draft also changes definitions and the list API. It cannot be modeled by toggling attributes alone.

In [eight local Batteries builds](evidence/history/migration.md) the undeleted `Array.toList_drop` conflicts with the draft. Deleting it alone exposes two failed scan proofs. Adding explicit list expansion in both proofs as in [the existing migration](https://github.com/leanprover-community/batteries/commit/41fed52f6d4aedca9a491a6c407ffd5bb19b786d) resolves them. The March baseline needs its original declaration. These local outcomes cannot establish what failed on the historical CI service.

We also ran [the same Vive files on both March builds](evidence/downstream/MarchVive.md) after the December comparison. All seven original records agree. Only one of the four targets, `Cursor.lean`, compiled directly. It stayed warning-free on the draft. After porting two unrelated API uses in a dependency, all four targets compiled on both builds. Among the shortened proof variants, the draft solved Cursor but left two list extracts in Rotation. The three new Cursor warnings described below belong to our December experiment B.

### December master against two experiments

* [A, suffix](compat/suffix.patch) registers a single post-order cancellation. It leaves take and drop abbreviations and the extract API in place.
* [B, narrow](evidence/fix/array-slices.patch) uses pre-order conversion of drop, takes applied to extracts and the redundant suffix bound. A standalone prefix remains available to array-specific rules. B alone [does not build](evidence/main/narrow-unadapted/narrow.log). All eight subsets were checked on the [complete ByteArray source](evidence/main/narrow-unadapted/edits.json). Either an early trim or an early drop suffices to fail. The nested take alone does not. B below includes the [one-line proof migration](compat/bytearray.patch). Neither candidate declares the Batteries name.

The [pilot comparison](evidence/baseline/README.md) reproduces the original eight examples and enumerates 62 nonempty words in take/drop of lengths one through five using fresh index variables. It measures proof closure against the corresponding sequence on lists. The [113 old-form checks](compat/legacy.py) instead freeze the output on one side under a predicate, then require a proof against that output. They reuse those 62 left sides and add 21 composed inputs, 20 surrounding contexts and 10 bounds. This is a targeted compatibility test biased toward the old behavior. Never add these counts or treat them as a frequency estimate.

| Build | Short form under a predicate | Direct chains | Equalities closed against frozen right sides | Held equations | Additional contexts |
|---|---|---:|---:|---:|---:|
| Stock | No | 1/62 | 113/113 | 31/80 | 4/36 |
| A | Yes | 2/62 | 113/113 | 31/80 | 10/36 |
| B with ByteArray migration | Yes | 62/62 | 34/113 | 45/80 | 32/36 |

The equality test lets simp rewrite both sides. In each of the development and held batches, a separate [one-sided check](evidence/generator/README.md) required the actual old syntax. It matched 8/8 on stock and 0/8 on both A and B, even though A closed all 113 two-sided equalities.

For **all 60 chains of length two through five** we tested the same left side against two equivalent right-hand sides. Stock and A close only the old expansion. B closes only the direct list chain. This [paired comparison](evidence/baseline/README.md) explains how a new rule can pass every direct test and still disrupt existing proofs.

On the held batch, B gains 22 equations and loses eight previously working [round trips](evidence/generator/RoundTrip.lean) through lists after array append. The net increase hides all eight regressions. Excluding the three new rules at the call site [restores 113/113](evidence/main/narrow-forms/pinned.json) old equalities. B fails line 16 of A's added test, which requires fusion of nested takes. A fails five mixed or nested examples in B's added test. The [same input bodies](build/probes.py) were used throughout.

See the [paired checks](evidence/generator/README.md), [case generator](evidence/generator/cases.py) and [quick failure table](evidence/review/Direct.md). A's perfect old-right-side score hides two important breaks. Both A and B lose a later `rw` that needs the take, and both can destroy the cancellation in `((xs.toList.drop i).take (xs.size-i)).drop (xs.size-i) = []`. In [25 adversarial examples](evidence/fix/README.md), stock closes 19. A loses two and gains one for 18/25. B loses ten and gains four for 13/25. The original issue's long equality alone would miss these regressions.

### Stock Lean with an explicit tactic

| Script | Development equations | Held equations | Additional contexts |
|---|---:|---:|---:|
| Ordinary simp | 26/72 | 31/80 | 4/36 |
| `simp_array_slices` | 54/72 | 57/80 | 34/36 |
| `simp_via_list` | 72/72 | 80/80 | 36/36 |

The held batch was unopened for A, B and the staged tactic. We developed `simp_via_list` after seeing its failures, so **only the additional contexts were fresh for that tactic**. Those [36 true equations and four false controls](evidence/generator/extra/RESULTS.md) were fixed separately. We corrected one certificate for the head of an empty list before scoring. No scored statement changed. Each tactic rejected all four false controls per batch. All successes were checked again without failing declarations. Each collection was deliberately selected. These scores cannot predict coverage on arbitrary goals or user projects.

[The two tactics](compat/TryBoth.lean) solve different examples. Both pass the 25 boundary equations. In [separate stress tests](evidence/fix/README.md#using-only-existing-lemmas), `simp_via_list` misses a `pop` example and a length example with a local inverse. The staged tactic handles both. A local inverse can also drive B into a [recursion failure](evidence/cost/patched-reverse.txt). Passing the [targeted simpNF checks](evidence/normal/README.md) alone cannot exclude such cycles.

One way to recover `pop` is to supply `List.dropLast_eq_take` in the second pass. With an extra length lemma this change still passes [all three generated batches of true equations](evidence/generator/late/README.md). A [new counterexample](evidence/fix/Late.lean) separates it from the original. It can lose `(xs.drop i).toList.reverse.dropLast = (xs.toList.drop i).tail.reverse` even without user rules. Adding a local inverse can also cause recursion. We kept the original tactic.

## Adoption checks

* The three completed stage1 configurations ran the same [52 existing tests](evidence/main/stock/results.xml) chosen by name. Each build passed 52/52. The two added regression files were each checked on every build. This is narrower than Lean CI.
* On the [Batteries branch for the December 26 nightly](evidence/history/batteries.md), all three builds and the pinned nightly compiled 208 library modules, the root and 90 test modules. Our [additional client](compat/BatteriesClient.lean) uses the existing `Array.toList_drop` alongside the staged tactic. Only B failed the fused-extract goal. One [explicit expansion](build/fused.sh) restored that proof across all four builds. Batteries' default branch pins Lean 4.38.0-rc2. Its array modules built, but only 203 of 208 library modules built on each of the three mainline configurations. The same ten Bool and Float errors appeared on all three.
* Among the four [reserved Vive targets](evidence/downstream/MAINLINE.md), only one compiled unchanged on stock. One hit unrelated API errors and two depended on it. The unchanged `Cursor.lean` compiled on all three under ordinary warnings. Treating warnings as errors, a policy we imposed for testing, it passed on stock and A. On B it failed at line 55 on three unused simp arguments.
* After separate API and warning fixes outside the slice proofs, all four old scripts passed strict checking on stock and A, and one passed on B. An [explicit rewrite in each of the three affected proofs](evidence/downstream/MAINLINE.md#confirming-the-strict-failures-on-unchanged-files) worked on all three builds. Shortened scripts without the length hint passed **0/4** on stock and **4/4** with either A or B. Keeping `List.take_of_length_le` gave **4/4** on stock. [The direct tactic](evidence/downstream/DIRECT.md) required preparing the goal in each case. The unmodified HumanEval70 and LeviCivita files already failed on stock. Only separate ports and excerpts enter their proof comparisons.
* Passing the new regression files or preserving the 113 old equality goals does not establish that the default simp set is safe for all clients. A separate opt-in proof avoids the need to migrate unrelated modules.

## What Lean established

[Slice12299.accepted](evidence/proof/SliceProof.lean) covers every finite sequence of take, drop and two-index extract, for arbitrary natural indices and arrays of any element type in any universe. Converting before or after the sequence gives the same value. For a standalone slice, `(xs.extract i j).toList = xs.toList.drop i` holds exactly when `xs.size ≤ j ∨ xs.size ≤ i`. This includes starting past the end. [Slice12299.fused](evidence/proof/SliceFusion.lean) recovers the same values with one interval. Both named results report only `propext`.

The [proof audit](evidence/proof/README.md) distinguishes compilation, export replay, separate checkers on the nightly, weakened-statement controls and the isolated rewrite model. Other checked proofs can also depend on `Classical.choice` and `Quot.sound`. The results concern values and specified models. They do not prove the actual simplifier always terminates, reaches a unique syntax or respects every local simp extension.

## Cost and limits

At depth 16 in the [repeated-drop probe](evidence/cost/README.md), stock and A each produce 2,490,329 expanded tree nodes and 161 distinct subexpressions under the probe's equality. B produces 251 and 64. [Growth.lean](evidence/cost/Growth.lean) proves two tree-size formulas for a syntax model. We checked expression shapes at every depth from 1 to 16 and sampled node counts at depths 1, 2, 4, 8 and 16. The tree sizes do not directly predict memory usage or runtime.

The [single-call data](evidence/cost/probe.csv) show 2,690,712 raw heartbeats on stock, 2,691,586 on A and 48,132 on B for that 16-drop expression. A shorter result can still cost more. For one drop A uses 28,431 raw heartbeats against 27,058 on stock.

We timed 202 successful processes, including 30 warm-ups, on a shared machine with a fixed CPU for these jobs. Each of six measured rounds used matched inputs. These [whole-process timings](evidence/cost/wall.csv) include startup. Across 80 proofs with four alternating slices, B took a median 0.098 times the stock time for a paired run. A's results varied widely on that group. On 80 proofs with four round trips A took **1.235 times** stock at the median, with all six ratios between 1.205 and 1.255. The timed goals substitute equal arrays on the two sides. They differ from the held round trips that stopped closing on B.

On [matched 48-proof batches](evidence/cost/optin.json) for the mixed chain, the paired median ratios to an explicit proof were 1.093 for the staged tactic and 1.591 for `simp_via_list`. The explicit comparators were faster in every timed opt-in pair. We excluded the unsolved `pop` case from timing the direct tactic. These experiments measure selected proofs. No whole-project speedup follows.

## Review and replay

Read the [reproduction guide](REPLAY.md) for compiler pins, expected failures, build recovery and offline checks. Start with `sha256sum -c SHA256SUMS` and `python3 -B validate.py` in the review archive. The smaller stock archive includes a self-contained driver. All comparisons here are local experiments. Codex and nine AI subagents developed and checked them. Human review remains outstanding. See [attribution and licenses](CREDITS.md).

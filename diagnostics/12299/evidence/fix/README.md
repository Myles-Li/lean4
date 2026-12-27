# Array slices and the default simplifier

**For unmodified Lean use [staged/ArraySlice.lean](staged/ArraySlice.lean).** It is a standalone module. Importing it registers no new global simp rule. [ArraySlice.lean](ArraySlice.lean) in this directory is an earlier comparison with the same module name. Choose only one.

[cmlsharp reported the extra take and proposed conversion lemmas](https://github.com/leanprover/lean4/issues/12299). Batteries already has the [drop equation](https://github.com/leanprover-community/batteries/blob/3424b3f227fd2cd7257cfb26a7f5ad44a6c0a470/Batteries/Data/Array/Lemmas.lean#L47-L49). See also [datokrat's broader change to the normal forms](https://github.com/leanprover/lean4/pull/12703). The contribution here is the phase comparison, the compatibility tests and an explicit way to use both directions of simplification in separate attempts.

## Try the opt-in tactic

Copy the preferred file to your source root as `ArraySlice.lean`. Here is a complete use in another file.

```lean
import ArraySlice
open scoped ArraySlice

example {α : Type u} (xs : Array α) (i j : Nat) :
    ((xs.drop i).take j).toList = (xs.toList.drop i).take j := by
  simp_array_slices
```

The tactic tries to close the current goal. For partial simplification, choose the equations explicitly. For example, `simp only [↓ ArraySlice.toList_drop_eq_drop] at h` rewrites a drop inside a hypothesis. [Examples.lean](Examples.lean) checks that form with `guard_hyp` and also shows a mixed conversion.

For a direct Linux run from this directory, set `LEAN` to an absolute path to a stock Lean binary and use a fresh scratch directory. Python commands below use only the standard library.

```sh
WORK=$(mktemp -d)
cp staged/ArraySlice.lean Examples.lean "$WORK/"
(
  cd "$WORK"
  "$LEAN" -j1 -o ArraySlice.olean ArraySlice.lean
  LEAN_PATH=. "$LEAN" -j1 Examples.lean
)
python3 -B staged/compare.py "$LEAN" --scratch "$WORK"
```

The Python command builds clean copies, checks the four rule combinations below and runs the complete opt-in checks on the staged version. The two direct commands leave their own small files in `$WORK`. The comparison uses a separate temporary directory for each version.

### What the staged tactic tries

1. Use `simp only` to cancel round trips, project prefixes and suffixes before extract fusion, remove a full-suffix take, combine drops and simplify lengths. Then allow ordinary `simp` to finish any remaining goal.
2. Try ordinary `simp` on the original goal, preserving access to identities involving a fused extract.
3. Try a narrower projection step that moves a take through `toList` only when it encloses another slice. This lets array rules recognize a standalone prefix as a `pop`. Again, run ordinary `simp` separately.

The usual simplifier is still available to each ordinary pass, including local rules. Termination, speed and success with arbitrary local attributes are open questions. The tactic can run several passes. It offers an explicit way to request a proof. It leaves default simplification of a lone term unchanged.

### Why separate the passes?

[ReverseLength.lean](staged/ReverseLength.lean) compares exactly the same length goal before and after installing an inverse rule called `window`. The inverse rule sends a specific list expression back to an array. In the earlier module, one pass can use both that rule and the new conversions. In the staged module, the added conversions only run inside `simp only`.

| Rule combination | Result with local inverse |
|---|---|
| Earlier combined module | Maximum recursion depth |
| Earlier module with length rules added to the first attempt | Closed |
| Staged module with the three length rules removed | Ordinary unsolved arithmetic goal |
| Staged module as delivered | Closed |

Adding the length rules is sufficient to close this particular example even in the earlier module. Staging alone avoids the observed recursion here. The two modules also differ in the order and number of attempts. This experiment establishes no general theorem about rewrite cycles.

### Checks on unmodified Lean

| Version | Staged outcome and diagnostics | Earlier module without the extra length attack |
|---|---|---|
| 4.29.0 nightly, 2026-02-03, `e02a1400` | [report](staged/compare-2026-02-03.json) | [control](optin-2026-02-03.json) |
| 4.30.0 nightly, 2026-03-05, `333ab1c6` | [report](staged/compare-2026-03-05.json) | [control](optin-2026-03-05.json) |
| 4.39.0 nightly, 2026-12-26, `7ce91483` | [report](staged/compare-2026-12-26.json) | [control](optin-2026-12-26.json) |
| 4.39.0-pre, local build of [10a199ed](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e) | [report](staged/compare-10a199ed.json) | [control](optin-10a199ed.json) |

On each version, ordinary `simp` passed 19 of the 25 [targeted equations](boundaries.tsv), with identical diagnostics before and after importing the module and opening its scope. Both explicit tactics passed 25/25, three more controls and the 62 take/drop words of lengths one through five with fresh index variables. The sets overlap. They are development checks chosen to expose differences. They cannot estimate a downstream success rate.

[check_optin.py](check_optin.py) also tests recovery of the original goal after an ordinary failed attempt and a direct goal with the local inverse. It asks Lean for the axioms of the four conversion lemmas. The union was `propext`, `Classical.choice` and `Quot.sound`. These lemmas quantify over arbitrary element types and natural indices with no bounds hypothesis. They prove the equations. They give no proof that a particular tactic always closes them. Run `python3 -B check_optin.py "$LEAN"` for the earlier module alone.

## Experimental change to core defaults

**The three-rule patch by itself fails to build Lean.** The [first build](../main/narrow-unadapted/narrow.log) stops at `ByteArray.append_eq_fastAppend` in [Init.Data.ByteArray.Basic](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Data/ByteArray/Basic.lean#L186-L191). The remaining goal is `List.drop (a.data.size + b.data.size) a.data.toList = []`. This is a real regression in the core library. All results for the installed three-rule variant use **both** the array diff and [bytearray.patch](../../compat/bytearray.patch), which explicitly supplies `List.drop_eq_nil_of_le` to that proof. The [rebuild](../main/narrow/narrow-rebuild.log) completed and [52 selected tests](../main/narrow/ctest.log) passed. The full test suite was outside this check.

[array-slices.patch](array-slices.patch) adds three pre-rules in [Init.Data.Array.Lemmas](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Data/Array/Lemmas.lean#L2864-L2904) and twelve examples in `tests/elab/arraySliceToList.lean`. The old extract attributes remain. A direct drop uses a name distinct from the Batteries theorem. The take rule applies to an outer take of an extract. The inner `take` and `drop` abbreviations match that pattern. The third rule recognizes the old explicit suffix before its size and list representation normalize separately.

The first regression checks the syntax of a hypothesis under an arbitrary predicate. Checking an equality between the new and old forms alone would allow either side to normalize to the other.

From this directory, with `TREE` pointing at a clean checkout of `10a199ed5bdc1a997d2c8f9775cda8db49d1159e`, check applicability and replay the local comparisons.

```sh
git -C "$TREE" apply --check --whitespace=error "$PWD/array-slices.patch" "$PWD/../../compat/bytearray.patch"
python3 -B boundaries.py "$LEAN"
```

The script extracts declarations from the patch. Local injection in a test file uses the same equations without rebuilding Lean. Set `PATCHED_LEAN` to the binary built with both diffs. To inspect its behavior run `python3 -B boundaries.py "$PATCHED_LEAN" --installed` with the rebuilt binary and its patched library search path. Run the patched test file with `"$PATCHED_LEAN" -j1 "$TREE/tests/elab/arraySliceToList.lean"`.

[Phases.lean](Phases.lean) checks the rewrite order and axioms. Run `"$PATCHED_LEAN" -j1 Phases.lean` on the patched installation. The [local trace](phases-local-2026-12-26.log) can also be generated on the stock nightly.

```sh
{
  echo 'namespace Array'
  sed -n '/^+-- Rewrite/,/^+  List.take_of_length_le/p' array-slices.patch | cut -c 2-
  echo 'end Array'
  cat Phases.lean
} | "$LEAN" -j1 --stdin
```

The trace shows `Array.toList_take_extract` firing with both inner abbreviations. The standalone prefix of size minus one still reaches `Array.extract_eq_pop`. The three added equations use only `propext`, `Classical.choice` and `Quot.sound` on this nightly.

The local build prints its version without a commit hash. Its unmodified `Init/Data/Array/Lemmas.olean` had SHA-256 `58bbd83b552d5da6ea2e205bbf7c7833beacd19980d05e6468681acba7934425`. Its [injected phase trace](phases-local-10a199ed.log) matched the nightly byte for byte. The [injected comparison](local-10a199ed.json) and both opt-in reports also matched field by field after omitting the Lean version string. These are local tests on unmodified binaries.

### Which changes lose old proofs?

The [local comparison on 2026-12-26 nightly](local-2026-12-26.json) records every residual goal. Every row uses the same 25 adversarial equations. The baseline closed 19. A lost proof is one of those 19 whose unmodified `by simp` stops working. A gain is one of the other six that now works.

| Rules used for `by simp` | Closed | Lost | Gained |
|---|---:|---:|---:|
| Stock | 19 | 0 | 0 |
| Three pre-rules in the patch | 13 | 10 | 4 |
| Replace the suffix rule with a conditional list rule | 13 | 10 | 4 |
| Project every take | 11 | 12 | 4 |
| Project every take and add pop and length guards | 15 | 8 | 4 |
| Three pre-rules plus early round-trip cancellation | 14 | 11 | 6 |

The conditional list rule recovers two old right-hand sides but loses two unrelated list goals. For instance, ordinary `simp` used to finish `((l.drop i).take (l.length - i)).drop (l.length - i) = []` via `List.drop_take_self`. Removing the middle take destroys the match. The narrow array patch leaves this pure list example alone, yet loses the corresponding array-shaped example. Early round-trip cancellation breaks an old proof equating two different ways to convert a prefix back to an array.

In the local injection experiment, this opt-out restored the stock outcome on all 25 rows.

```lean
simp [-Array.toList_take_extract, -Array.toList_drop_eq_drop, -Array.take_size_sub_drop_toList]
```

Trying the three-rule default first and then the opt-out closed 23/25 rows. A separate `simp only [Array.toArray_toList]` finished the two remaining round trips. These are migration aids. The default patch still changes previously working proofs, which is why the standalone tactic is preferred.

The code and notes were prepared with AI assistance. Human review is outstanding. Existing Lean and Batteries results retain their upstream attribution and license terms.

## Additional comparisons on the local mainline build

[installed.py](installed.py) runs the 25 boundary checks with an installed Lean library. It clears `LEAN_PATH`, records the hash of the loaded library file, checks that the trace actually fires the expected rule names and recompiles the passing rows alone with warnings treated as errors. Run the commands from this directory using absolute paths to the corresponding binaries.

```sh
python3 -B installed.py suffix "$SUFFIX_LEAN"
python3 -B installed.py narrow "$NARROW_LEAN"
python3 -B direct.py "$LEAN"
```

The [single suffix rule](../../compat/suffix.patch) is a separate post-rule experiment. Its [installed result](suffix-10a199ed.json) was 18/25, compared to 19/25 on the unmodified build. It gained `direct-drop`, lost `suffix-drop-all` and `suffix-take-eq`, and reproduced the old outcomes when disabled. Lean reported only `propext` for its new theorem. It can have different dependencies from the same theorem in a local experiment because the imported declarations available to the proof differ.

For the [three pre-rules with the ByteArray migration](narrow-10a199ed.json), ordinary `simp` closed 13/25. The identities of the ten losses and four gains matched the local trial. Disabling the three new rules restored the original results on all 25 rows. The [installed retry test](narrow-migration-10a199ed.json) closed 23/25 with the opt-out as a fallback and 25/25 with the extra round-trip attempt. The twelve examples added by the array diff passed on this migrated build with warnings treated as errors. These targeted examples do not cancel out the regressions.

The [installed trace](phases-narrow-10a199ed.log) reproduced every rewrite in the local trace. The axiom reports differ for the suffix rule. In core it uses only `propext`. In the injected test, later imports are available and the proof also uses `Classical.choice` and `Quot.sound`. The two projection rules use all three in both settings. The exported `Init/Data/ByteArray/Basic.olean` bytes match stock, but the corresponding `.olean.private` files differ. The installed report records the private hash as well as both input diffs.

### Using only existing lemmas

[DirectSlices.lean](../../compat/DirectSlices.lean) offers a shorter tactic. Its first pass recognizes a suffix by reversing `List.length_drop` and applying `List.take_length`. [direct.py](direct.py) uses unmodified Lean for all five comparisons and changes only temporary copies. It verifies each consumer in its own module environment and replays passing rows separately. The [results](direct-10a199ed.json) include the remaining goals. All five variants passed the 25 boundary examples and the failure rollback check.

| Variant | Additional controls / 3 | Targeted stress cases / 6 | Inverse checks / 3 |
|---|---:|---:|---:|
| Staged | 3 | 6 | 3 |
| Direct (`777794e1`) | 2 | 4 | 2 |
| Direct with early array pop and list length rules | 3 | 3 | 3 |
| Direct with early list length and dropLast rules | 2 | 2 | 3 |
| Direct with the same list rules in the next pass | 3 | 6 | 3 |

The three inverse checks consist of the length goal in isolation, the plain equation with the local reverse rule, and the length goal with the same rule. The last one leaves an unsolved arithmetic goal in Direct. The additional control that distinguishes Direct is

```lean
example {α : Type u} (xs : Array α) (i : Nat) :
    ((xs.take (xs.size - 1)).drop i).toList = xs.pop.toList.drop i := by
  simp_via_list
```

The [rewrite trace](direct-pop-trace.log) shows how Direct projects the inner prefix before the array rule can turn it into a pop. Enable `set_option trace.Meta.Tactic.simp.rewrite true` before the example to see the first pass rewrite the size subtraction as a list length. The staged tactic can retry with the standalone prefix left intact. An alternative on this test is to replace the second pass of Direct with `simp [↓ List.length_take, List.dropLast_eq_take]`. Giving those two lemmas to the first pass instead breaks the direct conversion of `(xs.take i).drop j`. A premature length simplification creates a minimum before the reversed `List.length_drop` can recognize the length of the suffix. The second-pass variant was developed using these cases and requires further testing.

### A tradeoff in the second pass

[Late.lean](Late.lean) checks the enhanced second pass above (`b8b48ee6`) on three selected goals. [late.py](late.py) varies only the two added arguments. Run `python3 -B late.py "$LEAN"` on the unmodified mainline build. The [recorded results](late-10a199ed.json) include every diagnostic. Each variant also rechecks all passing examples in isolation from the failed declarations, with warnings treated as errors.

| Second pass following the conversions | Prefix ending at pop, line 8 | Reversed suffix, line 9 | Local inverse, line 21 |
|---|---|---|---|
| Original `simp` | Open | Closed | Closed |
| Add `↓ List.length_take` | Open | Closed | Closed |
| Add `List.dropLast_eq_take` | Closed | Open | Recursion limit |
| Add both | Closed | Open | Recursion limit |

Line 9 requires no local rules. The original tactic closes `(xs.drop i).toList.reverse.dropLast = (xs.toList.drop i).tail.reverse`. Lines 12–13 isolate the issue on lists. Ordinary simp can apply `List.dropLast_reverse`. Supplying `List.dropLast_eq_take` instead leaves `l.reverse.take (l.length - 1) = l.tail.reverse`. The fallback to ordinary array simp cannot finish the original slice goal.

The recursion test deliberately gives simp the reverse direction as a local theorem, `trimOne`. Lines 22–23 repeat the conflict on lists alone. Both recursion failures include a loop warning. The test gives no evidence of a default loop. These examples were developed after seeing the earlier comparison.

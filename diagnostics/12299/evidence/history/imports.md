# When the list rule stopped reaching small array imports

Sebastian Ullrich's [PR #12276](https://github.com/leanprover/lean4/pull/12276), merged on 2026-02-05, changed which lemmas are re-exported by `Init.Data.Array.Lemmas`. The [small example](../../compat/End.lean) provides a direct drop conversion as a local **pre-order** simp rule. This probe concerns the proposed conversion. It is separate from the [original report](https://github.com/leanprover/lean4/issues/12299) about default simp.

## Source comparison

Starting from `Init.Data.Array.Lemmas`, the [source check](audit_imports.py) follows every public import. It verifies both sides of the merge using Git blob IDs and checks the released source snapshots separately. Counts include the starting module. The [receipt](imports.log) records digests of the sorted public edges with line numbers.

| Source | Reachable modules | Public edges | Public path to `Init.Data.List.TakeDrop` |
| --- | ---: | ---: | --- |
| [February 3 nightly](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-02-03) | 142 | 242 | yes |
| [Parent 96ef0918](https://github.com/leanprover/lean4/commit/96ef09186f1cfe31bf5af69adb6ead4fad218ced) | 142 | 242 | yes |
| [Merge b4d4e371](https://github.com/leanprover/lean4/commit/b4d4e371d263c827659efeaeb0f09d03e4fcfe19) | 81 | 150 | no |
| [March 5 nightly](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-03-05) | 82 | 153 | no |
| [December source 10a199ed](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e) | 84 | 159 | no |

One public chain in the parent ran through [Array.Lemmas line 12](https://github.com/leanprover/lean4/blob/96ef09186f1cfe31bf5af69adb6ead4fad218ced/src/Init/Data/Array/Lemmas.lean#L9-L16), [Range.Lemmas line 11](https://github.com/leanprover/lean4/blob/96ef09186f1cfe31bf5af69adb6ead4fad218ced/src/Init/Data/Range/Lemmas.lean#L9-L13), [List.Range line 10](https://github.com/leanprover/lean4/blob/96ef09186f1cfe31bf5af69adb6ead4fad218ced/src/Init/Data/List/Range.lean#L9-L10) and [List.Zip line 9](https://github.com/leanprover/lean4/blob/96ef09186f1cfe31bf5af69adb6ead4fad218ced/src/Init/Data/List/Zip.lean#L9-L10) to `List.TakeDrop`. Other paths existed as well. The [new Array.Lemmas header](https://github.com/leanprover/lean4/blob/b4d4e371d263c827659efeaeb0f09d03e4fcfe19/src/Init/Data/Array/Lemmas.lean#L9-L30) publicly imports only `List.ToArray`, `Nat.Lemmas` and `Nat.MinMax` under `Init.Data`. Its imports of `List.Range` and `List.Zip` are private. [List.ToArray](https://github.com/leanprover/lean4/blob/b4d4e371d263c827659efeaeb0f09d03e4fcfe19/src/Init/Data/List/ToArray.lean#L9-L29) imports `List.TakeDrop` privately. Lean's [module reference](https://lean-lang.org/doc/reference/latest/Source-Files-and-Modules/) explains why such imports provide lemmas for internal proofs without re-exporting them to clients.

## What the difference explains

The extract ending at `xs.size` matches the drop abbreviation in both [February](https://github.com/leanprover/lean4-nightly/blob/e02a140080b8d7d4b598bffa23fb8bdf6e95e8eb/src/Init/Data/Array/Basic.lean#L463-L465) and [March](https://github.com/leanprover/lean4-nightly/blob/333ab1c6f0ce11f33551d6a736054cb72812cad9/src/Init/Data/Array/Basic.lean#L479-L481). The early rule can therefore leave `List.drop xs.size xs.toList = []`. The simp theorem `List.drop_eq_nil_iff` turns this into `xs.toList.length ≤ xs.size`, which `Array.length_toList` reduces to reflexivity. The theorem has the same statement and simp annotation [before](https://github.com/leanprover/lean4/blob/96ef09186f1cfe31bf5af69adb6ead4fad218ced/src/Init/Data/List/TakeDrop.lean#L123-L125) and [after](https://github.com/leanprover/lean4/blob/b4d4e371d263c827659efeaeb0f09d03e4fcfe19/src/Init/Data/List/TakeDrop.lean#L129-L131). The same module also contains `List.drop_length`. Its presence alone does not establish which rewrite fired.

Adding `import Init.Data.List.TakeDrop` restores the list rules. The [separate Lean traces](../review/Imports.md) include a test removing `List.drop_eq_nil_iff` for the more general start `xs.size + n`. An explicit `List.drop_eq_nil_of_le` remains available through `Init.Data.List.Basic` in every checked source. The small example includes that alternative alongside the local rule. These observations locate the public import change at #12276. No binary bisection of the two adjacent February commits was performed.

## Replay

The first command reads three unmodified directories containing `Init/`. The second also checks the merge and parent online using Git tree metadata. For those two revisions the script reuses an identical local source blob whenever possible, reading any missing files individually. It assumes the single-line, contiguous import headers of these pinned modules. It neither compiles Lean nor downloads a source archive.

```sh
python3 -B audit_imports.py --roots "$REPORT/src/lean" "$PRBASE/src/lean" "$BASE/source/src"
python3 -B audit_imports.py --roots "$REPORT/src/lean" "$PRBASE/src/lean" "$BASE/source/src" --transition
```

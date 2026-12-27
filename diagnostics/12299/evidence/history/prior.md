# Earlier uses of the same expressions

The reusable part to evaluate is the choice and timing of rewrites, including the effect on existing proofs. The mathematical equalities already have precedents. This follow-up reviewed public code on 2026-12-27 UTC.

## Full suffix

Alok Singh's [December 2025 code](https://github.com/alok/LeviCivita/blob/107326874e9fbd12d514c26f72c8cfc9549db94b/LeviCivita/Core.lean#L1420-L1431) already records the exact subgoal `List.take (xs.size - i) (List.drop i xs.toList) = List.drop i xs.toList` inside a proof about a fold. It applies `List.take_of_length_le` there. This predates [issue #12299](https://github.com/leanprover/lean4/issues/12299). The proof uses an array of a concrete element type and an explicit extract. It supplies no default pre-order simp rule. A different project has an explicit [suffix-to-list theorem on arrays of bytes](https://github.com/scidonia/lean-llvm/blob/cb362a32a7b4fe73e8d2add3cf358a1c8cafec71/LeanLLVM/JSON/ByteString.lean#L430-L442).

## Window conversions and reverse rewrites

- A [scanner proof](https://github.com/diffblue/hw-cbmc/blob/c1549be7877fa695f8de13b96ef36bf66e5e5b1c/lean/tla_frontend/TlaFrontend/Proof/Scanner.lean#L575-L586) converts the array interval from `i` to `i + n` to a list drop followed by a take and then uses the conversion in the forward direction.
- GitHub Next's [array-of-strings lemma](https://github.com/githubnext/pdd-kit/blob/74543c6415e80b6c2c367ef8100eaeee650cc80d/packages/core/src/backends/verus/ascii-rules.spec.lean#L643-L644) connects an explicit extract to a list drop followed by a take. The same file uses it [in reverse](https://github.com/githubnext/pdd-kit/blob/74543c6415e80b6c2c367ef8100eaeee650cc80d/packages/core/src/backends/verus/ascii-rules.spec.lean#L939-L944) with a single `rw`. Another project [relates a list slice to array extraction](https://github.com/drcarney66/ecma-formal/blob/ed89848e02778dd4031c978184476b49dfc6fa2b/lean/Engine/Proofs/Parse/Code.lean#L47-L49) and [rewrites the lemma backwards](https://github.com/drcarney66/ecma-formal/blob/ed89848e02778dd4031c978184476b49dfc6fa2b/lean/Engine/Proofs/Parse/Code.lean#L2272-L2277).
- These uses explain why a proof may need the array expression back. They give no evidence of a simplifier loop in those projects. The [adversarial window](../cost/Reverse.lean) deliberately supplies a reverse rule to `simp` on a nested array operation. Its two operations use a common index. The published examples above use explicit extract and one-shot rewriting.

## Timing and scope of the search

In the [pinned Lean tree](https://github.com/leanprover/lean4/tree/10a199ed5bdc1a997d2c8f9775cda8db49d1159e), the literal pattern `simp\s*↓` occurs in [a declaration attribute](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/BinderNameHint.lean#L56) and [a documentation example](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Tactics.lean#L2653) under `src/`, and on six lines under `tests/`. A line-oriented pass through 8,747 Lean files in these two directories and 298 files under `Batteries/` and `BatteriesTest/` found no literal matches for the three candidate rule names or `simp_array_slices`. The search includes comments and misses multiline syntax, aliases, programmatic registrations and alternative spellings. These counts describe text matches.

Public GitHub code and Lean/Batteries PR searches used `take_size_sub_drop_toList`, `toList_take_extract`, `toList_drop_eq_drop` and `simp_array_slices`. Other public code queries included `"take (xs.size - i)"`, `"take (as.size - n)"`, `"List.take_of_length_le" "xs.toList.drop i"`, `".drop i).take" ".toList" "Array"`, `"← extract_toList"` and `"← Array.toList_drop"`. The search included up to 60 ranked code results per query. It yielded the cases above without an exact match for the three-rule registration. Indexing and ranking limit coverage. No first-use claim follows. The cited external source fragments were read without compiling those projects.

The archive arguments below are the Lean `10a199ed` and Batteries `3424b3f2` codeload archives. Each digest is checked before scanning. The optional network check verifies the seven [pinned external sources](prior_sources.json) in memory. The [receipt](prior.log) records both checks.

```sh
python3 -B scan_terms.py --archives "$LEAN_SOURCE_TAR_GZ" "$BATTERIES_TAR_GZ"
python3 -B scan_terms.py --external
```

# Evidence from prior work

Checked on 2026-12-27 UTC. [sgraf812's report](https://github.com/leanprover/lean4/issues/11540) was open with no comments at the time of the investigation, before this follow-up. Its last line only invokes the tactic. [#13509](https://github.com/leanprover/lean4/issues/13509) references this issue but reports a different failure, subsequently addressed by [#16589](https://github.com/leanprover/lean4/pull/16589). This contribution adds an order and arity experiment, a historical boundary, a usable workaround, checked proofs, and two experimental source changes.

## Historical control

Each row uses the original type and function definitions followed by `#print ConArgs.toList` and `#check ConArgs.toList.induct`. This works across the introduction of the tactic itself. The forced tests insert exactly one `termination_by structural` clause. The last column records a failure of the definition separately from a failure of induction.

| Linux nightly or master | Automatic choice and result | Force n | Force xs via `xs => xs` |
|---|---|---|---|
| [2024-07-22](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2024-07-22) | Nat, pass | Pass | Definition fails |
| [2024-07-23](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2024-07-23) | Nat, pass | Pass | Definition fails |
| [2024-10-18](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2024-10-18) | Nat, pass | Pass | Definition fails |
| [2024-10-19](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2024-10-19) | ConArgs, induction fails | Pass | Induction fails |
| [2025-11-30](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2025-11-30) | ConArgs, induction fails | Pass | Induction fails |
| [2026-12-26](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-26) | ConArgs, induction fails | Pass | Induction fails |
| [10a199ed](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e) | ConArgs, induction fails | Pass | Induction fails |

The two October traces show the same candidate order `[2, 0, 1]`. On October 18 the structural elaborator attempts argument 2, reports an invalid instantiation and falls back to argument 0. On October 19 it succeeds at argument 2. The new definition exposes a bug in the subsequent functional induction query. [The interval](https://github.com/leanprover/lean4/compare/a6243f6076e8c2b64c62baca572307d0069a4ca8...682173d7c084de77bd948b458ef9a7bf48bcb34e) spans six commits. Both versions have the same FunInd source blob, `a1f82e60598a40850b138207ed771de929d6acf9`. This is a measured adjacent-nightly boundary for this input. No commit-by-commit bisect was performed.

The closest change is [#5766](https://github.com/leanprover/lean4/commit/26df545598ad039c7274168807b1624d1ee1ec77). It fixed the corresponding selection in `inferBRecOnFTypes` for [#5726](https://github.com/leanprover/lean4/issues/5726) and also checked the number of domains in `arrowDomainsN`. It left the analogous query in FunInd unchanged. The [earlier regression test](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/elab/issue5726.lean) already combined a zero-index tree with a single-index vector. It checks elaboration of the recursive theorem and never requests `.mutual_induct`. Reverting the structural fix would lose legitimate structural definitions. The one-line candidate carries the same selection into the proof generator.

## Coverage of nearby changes

* [#4772](https://github.com/leanprover/lean4/pull/4772) introduced support for mutual structural induction and [already used slot zero](https://github.com/leanprover/lean4/blob/9f1eb479b01d96b360b18ebf00bae5b929c096f9/src/Lean/Meta/Tactic/FunInd.lean#L954-L956). Its auxiliary-first List/Tree example has zero indices on both types. [#4733](https://github.com/leanprover/lean4/pull/4733) includes a nested vector example with equal index counts and tests equations. Neither comparison exercises the combination here.
* [#7069](https://github.com/leanprover/lean4/pull/7069) introduced the tactic and [already tested selecting a Nat index](https://github.com/leanprover/lean4/blob/96c6f9dc96218ac06d14965dd81d2cc8a7752e3b/tests/lean/run/funInduction.lean#L355-L393). The workaround is its application to this example. [#8088](https://github.com/leanprover/lean4/pull/8088) and [#8104](https://github.com/leanprover/lean4/pull/8104) concern unfolding.
* [#8086](https://github.com/leanprover/lean4/pull/8086) handles case splitting with extra parameters. [#8094](https://github.com/leanprover/lean4/pull/8094) concerns nested well-founded recursion. [#16572](https://github.com/leanprover/lean4/pull/16572) isolates IHs between branches. The examples here fail before that transformation completes. The proposed changes retain those checks.
* Master differed from the [December 27 nightly source](https://github.com/leanprover/lean4/compare/c2d55cda014646dd97e790743207ee6cdfb0f106...10a199ed5bdc1a997d2c8f9775cda8db49d1159e) only in a CI workflow. The December 27 nightly binary was not run. The actual master CI toolchain and the December 26 nightly have identical FunInd sources.

Searches covered the issue, comments and timeline, open and closed GitHub issues and PRs including merged changes, relevant historical code, tests, public branch heads, the web and indexed Lean discussions. Queries included `11540`, `ConArgs.toList`, `fun_induction`, `functional induction mutual`, `FunInd nested`, `brecOn_1`, `indIdx brecOn`, `numIndices brecOn`, and the exact diagnostics. No equivalent active or merged repair was found in the inspected material. Unindexed work and other branches remain possible.

# Sources, rights and review

[pbevin](https://github.com/leanprover/lean4/issues/17531) reported the original behavior, the real-number example and the successful manual rewrite. [Reported.lean](cases/Reported.lean) renames variables in the core example. [Bounds.lean](mathlib/Bounds.lean) uses selected imports, finishes the proof and adds controls. Earlier public observations by Michael Stoll and Dan Abramov are linked in the [history review](Upstream.md). No claim to have first observed the symptom is intended.

## File scope

* [TryThis.patch](TryThis.patch) modifies [Lean's TryThis.lean](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Meta/Tactic/TryThis.lean), copyright 2021 Gabriel Ebner, authors Gabriel Ebner, Mario Carneiro and Thomas Murrills. The modification refactors saved-state replay and adds location-specific checks. Preserve the upstream notice and [Apache 2.0 license](Lean-LICENSE). The six upstream test inputs are retrieved from Lean separately. They retain their upstream terms.
* [Frontend.lean](Frontend.lean) is reused from an earlier investigation of [Lean issue 17527](https://github.com/leanprover/lean4/issues/17527). [build.py](build.py) adapts its relinking method. Both depend on the Lean distribution. Mathlib and its manifest dependencies are obtained separately from the [pinned Mathlib tree](https://github.com/leanprover-community/mathlib4/tree/59eeb892afd065d2c2235b764388c2ea2f47e00b). No toolchain, dependency archive or compiled library is included.
* To the extent the contributors hold the relevant rights, original Lean tests, the new test in [Regression.patch](Regression.patch), Python and shell code use [MIT](LICENSE-MIT). Original Markdown prose uses [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Attribute the title “Checking local rewrite suggestions in Lean 4”, date 2026-12-27, and the source link if available. Retain notices and indicate changes.
* No new license is asserted over examples taken from reports, third-party code or text, or Lean diagnostics in [records](records). Those materials retain their original rights.

## Review status

Codex produced the analysis, candidate, tests, scripts and prose and operated the tools. Five additional AI agents investigated prior reports, reproduced versions, reviewed the mechanism, developed counterexamples and checked the rerun. The independent rerun used the same machine, distribution and upstream test bytes in a fresh directory. It is an independent execution by another AI agent. No human author or maintainer has reviewed or endorsed this candidate.

# Attribution and scope

The original problem, suggested conversions and relevant mathematical identities predate this investigation. The [source review](evidence/history/README.md) records pinned revisions, archived messages and search limits. The [earlier examples](evidence/history/prior.md) include Alok Singh's proof of the precise redundant take in December 2025.

* cmlsharp supplied the [two-line example and proposed change](https://github.com/leanprover/lean4/issues/12299), contributed the [Batteries lemma](https://github.com/leanprover-community/batteries/pull/1589) and reported why an ordinary simp annotation can miss. The report is reproduced in [Issue.lean](evidence/baseline/Issue.lean).
* Kim Morrison, Eric Wieser, Robin Arnez, Wrenna Robson and cmlsharp discussed [rule priorities, cancellation, reducibility and the choice of normal form](https://leanprover-community.github.io/archive/stream/113488-general/topic/Over.20eager.20simplification.20of.20Array.2Edrop.html). The [extract policy](https://github.com/leanprover/lean4/pull/6860) was deliberate.
* Paul Reichert (datokrat) implemented direct conversions as part of [draft #12703](https://github.com/leanprover/lean4/pull/12703) and [adapted Batteries](https://github.com/leanprover-community/batteries/commit/41fed52f6d4aedca9a491a6c407ffd5bb19b786d). That work changes the API for list intervals too. We test it on its own base and head.
* Our additions include one-sided and paired proof checks, controlled migration experiments, two small experimental library diffs and their regression tests, a scoped tactic, finite-program semantics with endpoint and growth checks, and replay scripts. We make no first-use claim for the underlying lemmas or tactic techniques.

## Terms

New code and tests are under [MIT](LICENSE). Original prose is available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with credit to Lean 4 issue 12299 reproduction contributors. The Linux build helpers adapt scripts from the Lean 4 issue 10348 reproduction contributors. See their [MIT notice](build/LICENSE). Changes include the source version, build inputs, snapshots, comparisons and test selection.

Third-party material retains its authorship and license. The patch context is from the [Lean 4 source](https://github.com/leanprover/lean4/tree/10a199ed5bdc1a997d2c8f9775cda8db49d1159e) under [Apache 2.0](Lean-LICENSE). Both diffs change the simplification rules in `src/Init/Data/Array/Lemmas.lean` and add a test. No toolchains, full checkouts or generated object files are included. See [downstream notices](evidence/downstream/NOTICES.md) for original sources, ports and their respective terms. Linked posts and reports belong to their contributors.

## Review status

OpenAI Codex and nine AI subagents conducted the source review, wrote and tested code, analyzed results and drafted these notes. Separate automated reviews share tools and may share errors. No human review, upstream approval or deployment is claimed. For any proposed contribution, check the current [Lean contribution rules](https://github.com/leanprover/lean4/blob/master/CONTRIBUTING.md).

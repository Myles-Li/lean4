# Checking local rewrite suggestions in Lean 4

An investigation of [leanprover/lean4#17531](https://github.com/leanprover/lean4/issues/17531) · 2026-12-27 · experimental candidate

Lean can rewrite `h` correctly and still report failure because the replay checker compares the proposed new type of `h` with the main target. In a shadowing example, it even recommends a tactic that gives `h` the wrong type. This affects edits offered to programmers and tools that replay them.

## See the problem on stock Lean

From the repository root, change to `diagnostics/17531/`. Use the selected release binary directly if your toolchain manager follows the repository's toolchain file.

Run `lean -j1 cases/Flip.lean` on v4.38.0-rc1 or nightly-2026-12-27. Both proofs check that `h` became `Q`. The target `Q ∧ Q` loses its suggestion. The target `Q` gets one. [Stock.md](Stock.md) gives additional positive and negative controls. The independent [regression test](cases/Regression.lean) is ten lines and intentionally fails on the affected versions.

## Evaluate the candidate

* [Results](Results.md) connects the stock behavior to the source, demonstrates the wrong edit, and accounts for every candidate in the 20-result example. [Prior work](Upstream.md) distinguishes these findings from earlier reports.
* [TryThis.patch](TryThis.patch) checks the intended local during replay. [Regression.patch](Regression.patch) adds the message test separately. Neither patch changes proof search or the kernel. On the renamed core example the candidate offers 13 of 20 suggestions. Two other tactics can be pasted but still fail validation, and five leave unresolved goals. Multi-rule API calls have additional limits.
* [Reproduce.md](Reproduce.md) covers the Linux runner, exact releases, source checks and optional Mathlib run. [records](records) contains the raw JSON and build logs. The candidate was tested as a native module substitution, without a full Lean bootstrap.

To verify the saved evidence from this directory without Lean or network access, run

```sh
python -B -X utf8 verify.py
```

The two nightly suites contain 96 invocations each. A clean independent repeat of the December 27 suite matched except for wall times. A smaller 27-invocation run on v4.38.0-rc1 includes the real-number example with two Mathlib imports. Expected failures are part of the checks.

## Status and reuse

Codex generated this work and ran the checks. Other AI agents helped review it. There has been **no human review**. The branch only adds files in `diagnostics/17531/`. [Attribution and licensing](Attribution.md) distinguishes original code under [MIT](LICENSE-MIT), original prose under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and Lean-derived material under [Apache 2.0](Lean-LICENSE). Third-party material retains its own terms.

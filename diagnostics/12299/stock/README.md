# Reproducing Lean 4 #12299 and keeping old proofs working

Dropping the first `i` entries should leave a suffix. On the reported Lean nightly, converting that suffix to a list introduces a second instruction to take as many entries as could possibly remain. This package shows when the extra instruction matters and gives you a tool to solve mixed slice goals without changing the default rules.

## Run on unmodified Lean

Use Python 3.10 or later and the Linux x86-64 binary from [the reported nightly](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-02-03), [March 5](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-03-05) or [December 26](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-26). Run in the unpacked directory. Lean supplies all dependencies for the examples.

```sh
sha256sum -c SHA256SUMS
python3 -B check.py /absolute/path/to/bin/lean
```

The driver expects some examples to fail. [Issue.lean](Issue.lean) proves the longer equality. [Target.lean](Target.lean) fails on the short equality. [Shape.lean](Shape.lean) traces a single hypothesis under an arbitrary predicate and fails a syntactic check. If you only have Lean, run `lean -j1 Shape.lean` to see the problem directly.

## Use in a proof

Copy [ArraySlice.lean](ArraySlice.lean) into your project's source directory and build it with your usual tools. You can also test it directly.

```sh
lean -j1 -o ArraySlice.olean ArraySlice.lean
LEAN_PATH=. lean -j1 Examples.lean
```

```lean
import ArraySlice
open scoped ArraySlice
example (a : Array Nat) (i j : Nat) :
    ((a.drop i).take j).toList = (a.toList.drop i).take j := by
  simp_array_slices
```

The tactic tries to close the goal. It first uses an explicit set of conversions, then ordinary simplification. It can fall back to the ordinary proof or try a narrower conversion for nested prefixes. It registers no global simp lemmas. To change a hypothesis in place, use `simp only [↓ ArraySlice.toList_drop_eq_drop] at h`. See [Examples.lean](Examples.lean) and [the local inverse-rule test](ReverseLength.lean).

For just one drop, `simp [List.take_of_length_le]` often suffices on stock Lean. The optional tactic passed all 62 nonempty take/drop words of length up to five with fresh indices and 25 selected boundary tests. The two sets overlap. It cannot solve arbitrary slice arithmetic or protect against every user rule. The automatic check also compares ordinary simp diagnostics on the same 25 tests before and after import.


## Mixed extracts, lengths and vector inputs

[DirectSlices.lean](DirectSlices.lean) defines a second scoped tactic, `simp_via_list`. It uses only existing lemmas. It turns the size difference back into the length of the suffix with `← List.length_drop`, so `List.take_length` can remove the take. The initial `simp only` keeps opposing rules apart. Use the standalone module with `open scoped DirectSlices`. For both tools together, after building ArraySlice as above, run

```sh
lean -j1 -o DirectSlices.olean DirectSlices.lean
LEAN_PATH=. lean -j1 TryBoth.lean
```

[TryBoth.lean](TryBoth.lean) checks a mixed extract, a vector, a length and a case involving `pop`. For the last one, `simp_via_list` alone fails on the December snapshot. The staged `simp_array_slices` can finish it. Both tools can cost more than a known explicit proof.

## An import-sensitive regression

Run `lean -j1 End.lean` on the December snapshot. [End.lean](End.lean) uses a minimal import. Line 7 closes. Line 11 adds the proposed drop equation as a pre-order rewrite. The term mentions only `extract`, yet this rewrite matches it and leaves a drop of the full length. Line 15 adds a bound lemma and succeeds. [TryBoth.lean](TryBoth.lean) proves the quantified premise independently.

Adding `import Init.Data.List.TakeDrop` makes all three pass. The minimal file also passes on February 3 but fails at line 11 on March 5. This distinguishes a risk of the proposed change from the original problem. An experimental three-rule patch hit this problem while building Lean's own `ByteArray.append_eq_fastAppend`. The full review records separate tests for all eight subsets of the three rules.

## Where a change can break a script

Run `lean -j1 Direct.lean` for 14 short probes, including expected failures. [The table](Direct.md) identifies their lines. The Python driver first checks the precise stock failures, then models two changes **locally**. A trims the suffix after simplifying its arguments. B intercepts a drop and a nested take before they expand and trims the redundant bound early. Both solve the simple suffix. Both lose a proof that used to drop an entire bounded suffix and a script that rewrote the old result. B also loses the fused extract equality. Prefer the opt-in tactic when both styles of proof need to coexist.

For [Paul Reichert's draft #12703](https://github.com/leanprover/lean4/pull/12703), use only `python3 -B direct.py /path/to/draft/bin/lean pr` with [the pinned draft release](https://github.com/leanprover/lean4-pr-releases/releases/tag/pr-release-12703-035baff). It changes the definitions and list API. The opt-in module here targets the old definitions.

## Credits and terms

[cmlsharp's issue](https://github.com/leanprover/lean4/issues/12299) supplies the original example and proposed direction. The drop equation already appears in [Batteries](https://github.com/leanprover-community/batteries/pull/1589). See the [discussion of timing and definitions](https://leanprover-community.github.io/archive/stream/113488-general/topic/Over.20eager.20simplification.20of.20Array.2Edrop.html) and the [companion migration](https://github.com/leanprover-community/batteries/commit/41fed52f6d4aedca9a491a6c407ffd5bb19b786d). New code uses the [MIT license](LICENSE), new prose [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) credited to Lean 4 issue 12299 reproduction contributors. Upstream material retains its terms, including [Lean's license](Lean-LICENSE). Codex generated and ran the experiments and wrote this package with AI subagents. No human review is claimed.

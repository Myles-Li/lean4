# Two checks for nested instance search in Lean [#13063](https://github.com/leanprover/lean4/issues/13063)

A change to instance search can keep every query successful and still change the value a caller gets. These small files let you compare that value and the outcome of a rewrite before and after an edit to Lean. They use the prelude alone.

## Run

Save [ReturnOrdinary.lean](ReturnOrdinary.lean) and [RewritePair.lean](RewritePair.lean) in an empty directory. With the Lean binary you want to test on your path, run each file in a fresh process.

```sh
lean --version
lean ReturnOrdinary.lean
lean RewritePair.lean
```

Both commands that check a file should exit with status 0. Silence is expected. To reproduce a specific run, use the binary from one of the two Linux x86-64 archives below. The fork's root toolchain may select a different version.

## What the tests observe

**ReturnOrdinary.** The low-priority leaf gives a witness marked 0. The other route asks for a bundle built from a witness, then increments its mark if the local premises allow it. No instance reads the depth setting. The first four proofs use `rfl` to check the selected field.

| `maxSynthPendingDepth` | 0 | 1 (default here) | 2 | 3 |
| --- | --- | --- | --- | --- |
| `Witness.mark` | 1 | 2 | 0 | 1 |

At limit 0, the last two proofs check the mark with only a global `Allowed 0` instance and then with a local one as well. The marks are 0 and 1 respectively.

**RewritePair.** At limit 1, `rw [read_eq]` fails and `rw [read_eq x]` works. After adding a fallback, the bare rewrite still fails at 1 and works at 2. The two `fail_if_success` checks make an unexpected success visible. The failure by itself does not say which instance, if any, Lean selected.

These are observations at the specified limits. They leave open which behavior a future implementation should preserve and how to handle repeated searches. Neither example measures speed or fixes the loop.

## Reproduction record

Both files passed on both unmodified builds. The second build includes [#17567](https://github.com/leanprover/lean4/pull/17567). The examples use fixed universes and do not target the new fast path.

| Linux x86-64 release | Commit reported by Lean | Archive SHA-256 |
| --- | --- | --- |
| [4.39.0-nightly-2026-12-26](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-26) | [`7ce91483`](https://github.com/leanprover/lean4/commit/7ce91483473c10498e939add51e96b26f0008bbb) | `484f1fb6e6f8494b76bb70ebea86eaeab03705bf31f43ab109b63b4b097615c3` |
| [4.39.0-pre, pr-release-17582-57a7b01](https://github.com/leanprover/lean4-pr-releases/releases/tag/pr-release-17582-57a7b01) | [`57a7b011`](https://github.com/leanprover/lean4-pr-releases/commit/57a7b01186fd674c7bdfd7255695707c6071019d) | `f5812d5c3192e29533502738beef8ae936814be3b9597a9ee0789de91fbe28be` |

Three edits to separate copies gave the same results on both builds.

1. Set the second witness query's limit explicitly to 1. It still passed.
2. Change its expected mark from 2 to 1. Lean rejected the proof.
3. Remove both `fail_if_success` prefixes in the rewrite file. Both bare rewrites at limit 1 failed to match.

## Sources and review

[ReturnOrdinary](ReturnOrdinary.lean) adapts [Sébastien Gouëzel's report](https://github.com/leanprover/lean4/issues/13063) by adding observable fields, a premise and a fallback. His [Mathlib rewrite](https://github.com/leanprover-community/mathlib4/blob/3b6ff0bc4f55f495fb9abe1e09162a3be7bed6d4/Mathlib/Topology/VectorBundle/Riemannian.lean#L167-L178) inspired [RewritePair](RewritePair.lean). See also the earlier discussion of [depth and caching](https://github.com/leanprover/lean4/issues/2522).

The [MIT license](LICENSE) here covers independently written original code to the extent contributors can grant those rights. It excludes third-party material and adaptations of third-party examples. The original explanatory text is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit *Nested instance search examples* and link to this directory.

OpenAI Codex developed and ran the tests and prepared this note. No human has reviewed the code or results.

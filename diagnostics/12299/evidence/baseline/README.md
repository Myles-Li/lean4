# Reproducing the Array.drop example

[Issue #12299](https://github.com/leanprover/lean4/issues/12299) by cmlsharp asks for
`(xs.drop n).toList` to simplify to `xs.toList.drop n`. The two-line example
in [Issue.lean](Issue.lean) checks equality with the **longer** expression.
A rule that removes the redundant `take` on the right can keep that proof working.
To see what happens to the left alone, [Shape.lean](Shape.lean) uses an arbitrary
predicate, simplifies one hypothesis, and checks its syntax with `guard_hyp`.
[Target.lean](Target.lean) asks for the short equality by ordinary `simp`.

From this directory, run each command separately with the chosen Lean executable.

```sh
lean --version
lean -j1 --stdin < Issue.lean
lean -j1 --stdin < Target.lean
lean -j1 --stdin < Shape.lean
```

On the reported nightly, the exit codes are 0, 1 and 1. The residual equality is

```lean
List.take (as.size - n) (List.drop n as.toList) = List.drop n as.toList
```

The trace on that nightly goes through `Array.drop_eq_extract`,
`Array.toList_extract` and `List.extract_eq_drop_take`. The recent nightly
renames the last lemma to `List.extract_eq_take_drop`. Both reach the same term.
The pilot removes the first rule in the `author` mode. The trace then shows
`Array.toList_extract` rewriting `(as.drop n).toList` directly, consistent with
[Robin Arnez's observation about abbreviations](https://leanprover-community.github.io/archive/stream/113488-general/topic/Over.20eager.20simplification.20of.20Array.2Edrop.html).
The tested version of the proposal changes the simp attributes and keeps the definitions unchanged.

## Replaying the development cases

Python 3.10+ and Lean suffice. The program runs each group of checks in fresh Lean
processes, with the default imports, `-j1`, no `simp` arguments in the test
proofs, and no added imports. Use the matching executable for each command.
The script does not install toolchains.

| Lean build for `--lean` | Replay arguments after `--lean /path/to/bin/lean` |
| --- | --- |
| [Reported nightly, 2026-02-03](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-02-03) | `--check nightly-report.json` |
| [March nightly, 2026-03-05](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-03-05) | `--default-only --check prbase.json` |
| [PR #12703 build, 035baff](https://github.com/leanprover/lean4-pr-releases/releases/tag/pr-release-12703-035baff) | `--default-only --check pr12703.json` |
| [Recent nightly, 2026-12-26](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-26) | `--check nightly-recent.json` |

```sh
python3 -B replay.py --lean /path/to/bin/lean --check nightly-report.json
python3 -B compare.py prbase.json pr12703.json
```

For a new build, use `--default-only --out candidate.json` in place of `--check …`.
Add `--inputs DIRECTORY` to retain the exact Lean source for each invocation.
The source of each test is identical across modes after the optional trial declarations
and their attributes. The reported nightly uses the older lemma name in the trial proof.
The `default` rows use the executable's built-in rules with no trial declarations.
The reader can run the three standalone files even without Python.

Each report includes the version, commit, SHA-256 of every input, and exit statuses.
The matrix runs with `--json`. Each failure label indexes its full diagnostic text
in `errors`. The runner rejects unexpected diagnostics and requires a final marker.
A second process checks **only** the apparent successes as named theorems.
It must exit 0 with all requested `#print axioms` outputs and no other messages.
The only recorded axioms are drawn from `propext`, `Classical.choice`, and `Quot.sound`.
The initial matrix intentionally contains failures. Its exit 1 is expected even if
all 62 chain proofs pass. The standalone checks use plain text to capture full traces.
`--check` compares the full report, including platform and version strings.
`compare.py` requires identical default input hashes and checks that successes
and failures partition the suite before comparing the sets.

## Local rule comparison

The two nightlies from February and December give the same success sets and the same
text for every matrix error. The exact axiom sets and rewrite traces can differ.
The groups overlap, so keep the denominators separate. The 8 pilot cases and 62
chains reproduce development probes and carry no holdout claim.

| Mode | Changes relative to defaults | Pilot / 8 | Chains / 62 | Controls / 7 |
| --- | --- | ---: | ---: | ---: |
| `default` | None | 4 | 1 | 4 |
| `remove` | Remove both array-to-extract simp attributes | 4 | 1 | 4 |
| `author` | Remove both and add ordinary conversion rules | 4 | 1 | 4 |
| `post` | Ordinary conversion rules | 4 | 1 | 4 |
| `post_trim` | Ordinary conversions and cleanup | 5 | 2 | 5 |
| `trim` | Cleanup alone | 5 | 2 | 5 |
| `pre_drop` | Pre-order conversion for drop alone | 6 | 10 | 5 |
| `pre_drop_trim` | Pre-order drop and cleanup | 7 | 10 | 5 |
| `pre` | Pre-order conversion for both | 7 | 62 | 5 |
| `pre_trim` | Pre-order conversions and cleanup | 8 | 62 | 5 |

“Conversion” moves `toList` inside a `drop` or `take`.
“Cleanup” uses an ordinary simp rule to remove the outer `take` from
`List.take (xs.size - i) (List.drop i xs.toList)`. The local trial uses the drop identity already
present in [Batteries](https://github.com/leanprover-community/batteries/blob/3424b3f227fd2cd7257cfb26a7f5ad44a6c0a470/Batteries/Data/Array/Lemmas.lean#L47-L49).
See [replay.py](replay.py) for the exact declarations and attributes.
Each mode runs in its own process. These trials isolate choices during development.
The actual library patch can use different rules.

- **Pilot.** Cases p1–p5 cover drop, take, two drops with an added index, and both
  mixed pairs. Cases p6–p8 cover the old form from the issue, explicit suffix
  extraction versus drop after conversion, and the size of a drop.
  The `pre` mode loses p6. The `pre_trim` mode restores it.
- **Chains.** Each word in D (drop) and T (take) has one to five symbols, applied
  left to right with distinct fresh Nat variables. The right side converts first
  and applies the same word. Defaults prove only T. Of the 61 remaining goals,
  57 start with `List.take` on the left. DT, DDT, DDDT and DDDDT leave arithmetic
  equalities on minima and truncated subtraction. Even TT fails, leaving
  `List.take (min n1 n0) xs.toList = List.take n1 (List.take n0 xs.toList)`.
  A cleanup rule for a dropped suffix cannot close this example by itself.
- **Controls.** These test the two array-to-extract equalities, take size, explicit
  suffix conversion, and array/list/array round trips for `xs`, `xs.drop i` and
  `xs.take i`. Defaults fail the suffix and the two sliced round trips.
  The `pre_trim` trial fixes the suffix. Both sliced round trips still fail.
- **Universe check.** The trial declarations and matrix use `α : Type`.
  The standalone shape check uses `α : Type u`. Against this unchanged check,
  the Type 0 trial rules fail even after the 62 chain proofs succeed.
  Generalizing only the trial declarations to `Type u` passes. Both outcomes
  appear under `runs.pre_trim.type_u_with_…`. Other trial traces specialize
  the shape check to Type 0. The `default` trace always uses the original
  polymorphic file.

## Supplementary Type u comparison

This experiment leaves the original ten-mode reports intact. It changes the element
universe to `Type u` for every matrix case. The four new runs toggle two rules,
each tested alone and in combination. The first, `early_trim`, is the cleanup
equality with `@[simp ↓]`. The second, `minimum`, is an ordinary simp lemma for
natural numbers, `min (i + (n - i)) n = n`, proved by `omega`.

A second test set changes **only** the right-hand side for each of the 62 words.
It asks whether an explicit expansion, of the kind the old simplifier produced,
still works. The generator calculates endpoints using
[`Array.extract_extract`](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Data/Array/Extract.lean#L212-L213).
Write `s` and `e` for the current endpoints, initially `i` and `xs.size` for
drop or `0` and `i` for take. If `a` is the previous array expression, a new
drop by `n` replaces the pair by `(s+n, min (s+a.size) e)`.
A new take by `n` gives `(s, min (s+n) e)`. The target on the right is always
`List.take (e-s) (List.drop s xs.toList)`. For example, DD uses

```lean
List.take (min (i + (xs.drop i).size) xs.size - (i+j)) (List.drop (i+j) xs.toList)
```

This is a deliberate stress test of backwards compatibility using the **same** words.
It gives no estimate of the prevalence of these proofs in external libraries.

| 2026-12-26 nightly | Pilot / 8 | Chains / 62 | Controls / 7 | Expanded / 62 |
| --- | ---: | ---: | ---: | ---: |
| Default | 4 | 1 | 4 | 62 |
| `minimum` | 4 | 1 | 4 | 62 |
| `early_trim` | 5 | 2 | 5 | 62 |
| `early_trim_min` | 6 | 6 | 5 | 62 |

The arithmetic rule alone changes the residual DD goal but leaves a redundant
`take`. The combined rules gain DD, DDD, DDDD and DDDDD relative to cleanup
alone. Mixed chains and TT still fail. The single-sided trace for both cleanup
modes goes from `as.toList.extract n as.size` straight to `List.drop n as.toList`
via `↓ tryTrim`. Both preserve p6, p7 and the two old array-to-extract proofs.
A further comparison on the expanded targets uses the pilot's two pre-order
conversions and ordinary cleanup generalized to `Type u`. It preserves only
D and T (2/62). These are local experiments with the selected definitions.

```sh
python3 -B replay.py --lean /path/to/bin/lean --trim-study --check trim-study.json
python3 -B replay.py --lean /path/to/bin/lean --legacy --trim-study --check legacy-study.json
```

For a built library, use `--legacy --out expanded.json` without
`--trim-study` to test only its default behavior.

## Built library

The local release build of [Lean 4.39.0-pre, 10a199ed](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e)
reports an empty `--githash` because its input was a source archive.
For the unmodified library, `git hash-object` on the installed sources for
`Init/Data/Array/{Basic,Lemmas}.lean` and `Init/Data/List/{Basic,TakeDrop}.lean`
matched all four corresponding [upstream blob identifiers](../history/snapshot.json).
The stock report matches all ten December nightly rows, including the rewrite
traces, individual error texts and axioms. The unmodified build also passed all
62 expanded targets.

```sh
python3 -B replay.py --lean /path/to/stock/bin/lean --check stock.json
python3 -B replay.py --lean /path/to/stock/bin/lean --universal --check stock-u.json
python3 -B replay.py --lean /path/to/stock/bin/lean --legacy --check stock-legacy.json
```

The following comparisons run the built libraries with no local attributes or
trial lemmas. For each candidate, replace `NAME` with its report stem below.

```sh
python3 -B replay.py --lean /path/to/NAME/bin/lean --default-only --check NAME.json
python3 -B replay.py --lean /path/to/NAME/bin/lean --universal --check NAME-u.json
python3 -B replay.py --lean /path/to/NAME/bin/lean --legacy --check NAME-legacy.json
python3 -B compare.py stock.json NAME.json
python3 -B compare.py stock-u.json NAME-u.json
python3 -B compare.py stock-legacy.json NAME-legacy.json
```

| Built library | Issue, Target, Shape exit codes | Pilot / 8 | Chains / 62 | Controls / 7 | Expanded / 62 |
| --- | --- | ---: | ---: | ---: | ---: |
| `stock` | 0, 1, 1 | 4 | 1 | 4 | 62 |
| `suffix` (A) | 0, 0, 0 | 5 | 2 | 5 | 62 |
| `narrow` (B, with ByteArray migration) | 0, 0, 0 | 8 | 62 | 5 | 2 |

The first three groups give identical pass and failure sets at `Type` and at
`Type u` on all three builds. The expanded targets use `Type u` and the very
same 62 left sides as the universal chain tests. This isolates the choice of
right side. The expanded tests use a synthetic formula. The separate
[old-form capture](../../compat/legacy.py) derives its targets from recorded
simplifier output.

The [A](../../compat/suffix.patch) trace first creates the long form and then applies
`Array.take_size_sub_drop_toList` to remove the extra `take`.
Relative to stock, A gains p1, D and the explicit suffix control.
The first two are variants of the same identity. A retains every stock pass
in these suites. DD, DT, TD, TT and the two sliced round trips still fail.

The [B rules](../fix/array-slices.patch) run before the arguments simplify.
They cover conversion after drop, conversion after take of an extract, and
cleanup of the full suffix. The one-sided trace applies
`Array.toList_drop_eq_drop` in one step. Both sliced round trips still fail.
All results for B here include [one change to the existing ByteArray proof](../../compat/bytearray.patch).
The build with just the three rules failed on `ByteArray.append_eq_fastAppend`.
Adding `List.drop_eq_nil_of_le` to that proof's simp call lets the build finish.
This changes the proof locally and adds no other global rules.

For every word of length 2 through 5, B succeeds on the composed right side
and fails on the expanded one. Stock and A give the opposite results on those
same 60 words. For TT, B leaves the following residual goal on the expanded test.

```lean
List.take n1 (List.take n0 xs.toList) = List.take (min n1 n0) xs.toList
```

This demonstrates why preserving the single old spelling from the issue gives
limited evidence about existing composed proofs. The number 60 counts selected
syntactic tests, with no estimate of downstream incidence.

## Independent upstream implementation

datokrat's [draft PR #12703](https://github.com/leanprover/lean4/pull/12703)
already solves the direct example and all 62 chains. We tested its **prebuilt**
head and the [merge base](https://github.com/leanprover/lean4/compare/333ab1c6f0ce11f33551d6a736054cb72812cad9...035baff73b4071e9dfd7c70810fe85a274ab3080)
using identical inputs without local trial declarations. The 2026-03-05 nightly
reports the exact merge-base hash. The full branch spans 15 commits and touches
23 files. These measurements compare the whole branch with its base.

| Build | Issue, Target, Shape exit codes | Pilot / 8 | Chains / 62 | Controls / 7 |
| --- | --- | ---: | ---: | ---: |
| Merge base `333ab1c6` | 0, 1, 1 | 4 | 1 | 4 |
| PR head `035baff7` | 1, 0, 0 | 6 | 62 | 2 |

The PR trace uses `Array.toList_drop` directly. It gains four pilot proofs and
loses p6 and p7. The residual p7 goal is `xs.toList.extract i xs.size = List.drop i xs.toList`.
Two previously successful array equalities, `xs.drop i = xs.extract i xs.size`
and `xs.take i = xs.extract 0 i`, now report that `simp` made no progress.
These are changes in automation on specific statements. The comparison does
not assess the PR's broader goals or downstream compatibility.

The original two-line example belongs to cmlsharp and is included for attribution
and reproduction only. The original scripts and additional Lean examples here
are MIT-licensed where rights permit. Original explanatory text is under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

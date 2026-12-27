# Array slices in downstream proofs

The useful distinction here is between an unchanged proof still checking and an unchanged build still passing with warnings treated as errors. In [HumanEval70, lines 210–218](https://github.com/leanprover/human-eval-lean/blob/ebb161b8692fdf5059424f73d9d7389f389dd1a6/HumanEvalLean/HumanEval70.lean#L210-L218), a proof of a counting formula explicitly tells `simp` how to remove a redundant `List.take`. A rule that prevents the redundant `take` can turn that hint into an unused argument. The declaration then checks by default but a strict build fails.

## Reproduce

See [the mainline results](MAINLINE.md) for the reserved Vive checks and separate migration tests. For local changes, compare [the proof alternatives](MIGRATION.md) and [the tactic using only existing lemmas](DIRECT.md).

Use Python 3.10 or later on Linux with a Lean executable of the stated version. Run from this directory. The caller supplies paths in `WORK`, `STOCK`, and `PATCHED`. Use an empty scratch directory and distinct complete unpatched and patched toolchains. The commands only fetch the listed public source files. Review the scripts and cached files before compiling third-party code.

```sh
python3 -B replay.py --lean "$STOCK" --cache "$WORK" --fetch --download-only
python3 -B replay.py --lean "$STOCK" --cache "$WORK" --output "$WORK/stock.json"
python3 -B replay.py --lean "$PATCHED" --cache "$WORK" --output "$WORK/patched.json"
python3 -B verify.py --changes "$WORK/stock.json" "$WORK/patched.json"
```

Each Lean process uses `-j1`. The script builds Vive dependencies in a new temporary tree for each run. It clears ambient Lean path overrides. For a deliberate alternate library tree, pass `--overlay` with the root of the compiled modules. The input cache stores files by commit and path. [sources.json](sources.json), [controls.json](controls.json) and [extra.json](extra.json) pin Git blob IDs. The script checks those IDs and records SHA-256 for every compiled input. It retains the original combined diagnostics and exit codes, including expected failures. A zero script exit means the observations were collected. Use `verify.py` without `--changes` to require exact agreement with a saved run, including the compiler version, input hashes, options, diagnostics and return codes. The verifier also checks the printed axiom lists in passing adaptations. Failed elaborations can contain `sorryAx` in diagnostics. They provide no proof.

The earlier runs use smaller groups. With paths to the report nightly, the March 5 nightly, the PR release and the December 26 nightly in `REPORT`, `MARCH`, `PR` and `NIGHTLY`, respectively, run the following after fetching the inputs.

```sh
python3 -B replay.py --group count --lean "$REPORT" --cache "$WORK" --output "$WORK/count.json"
python3 -B replay.py --group isolated --lean "$MARCH" --cache "$WORK" --output "$WORK/march.json"
python3 -B replay.py --group isolated --lean "$PR" --cache "$WORK" --output "$WORK/pr.json"
python3 -B replay.py --group dev --lean "$NIGHTLY" --cache "$WORK" --output "$WORK/nightly.json"
python3 -B verify.py report-count.json "$WORK/count.json"
python3 -B verify.py prbase.json "$WORK/march.json"
python3 -B verify.py pr.json "$WORK/pr.json"
python3 -B verify.py nightly-dev.json "$WORK/nightly.json"
```

## What each input measures

The [selection record](selection.md) predates the first downstream Lean run. The same examples reappear in several settings to separate compatibility, optional proof shortening and strict-warning behavior. Do not add these counts. These are targeted source checks, with no estimate of prevalence across Lean repositories.

* **HumanEval70**. [datokrat contributed these proofs](https://github.com/leanprover/human-eval-lean/pull/276) and also proposed [Lean PR #12703](https://github.com/leanprover/lean4/pull/12703). The project is distinct from Batteries but shares the author of that proposal. It is a development example. Its complete upstream file targets a different nightly. The report nightly lacks `Array.mergeSort`. The December nightly rejects its nine `native_decide` tests by default and finds unrelated tactic errors at lines 228 and 306. We retain the complete unmodified file's diagnostics and exclude it from any count of previously compiling modules.
* **HumanEval70Port**. This migration leaves the original algorithm, all nine example statements and all three slice-related proofs unchanged. It replaces each `native_decide` with a Lean proof that checks a proposed sorted list for permutation and order using `decide +kernel`, then uses `cbv` for the rearrangement. It updates a deprecated name at line 123, uses `simp [strangeSortArray]` at line 228, and removes an extra tactic at line 306. Python proposes the witnesses. Lean checks them. No flag allows evaluation as axioms.
* **OldTake, OldDrop and OldCount**. In isolation, the original proof fragments at lines 188–193, 195–200 and 210–218 are followed by `#print axioms`. The pairwise proofs call `simp only` with explicit extract lemmas. The count proof uses the default simp set with extra hints.
* **ShortTake, ShortDrop, ShortCount and HumanEval70Short**. Try `simpa using h.take (i := i)` and its `drop` counterpart, and remove `List.take_of_length_le` from the count proof. Use the same changes in the complete port. All three statements remain identical.
* **StableCount**. Keep the count statement and use explicit rewrites for the array, extract and list conversions. This approach matches the `drop_eq_extract` conversion used in [Batteries](https://github.com/leanprover-community/batteries/blob/3424b3f227fd2cd7257cfb26a7f5ad44a6c0a470/Batteries/Data/Array/Lemmas.lean#L47-L49). Each count excerpt is run a second time with `-DwarningAsError=true` under the role `strict`.
* **NameCheck and SplitPort**. The [LJ0077 generated answer](https://github.com/Beneficial-AI-Foundation/vericoding/blob/b265a3b2bce31e09d264306f419e810d02f98f44/vericoded/lean/verified-cogen/claude-sonnet-4/LJ0077.lean) imports Mathlib. In one core-only probe, retain its two helper names and types, use `theorem` in place of `lemma` and supply explicit core proofs. In a second probe retain the split and specification definitions and theorem statement, omit the helpers and use plain `simp` after unfolding. It still has two unrelated unused-parameter warnings. This does not test a Mathlib build.
* **Two additional controls**. [IxCC](https://github.com/argumentcomputer/ix/blob/c160d10a6ef6959f48dbc7e68c3a400a0b361207/IxCC/IxCC/Src/ArraySpec.lean) and [Lanes](https://github.com/tacitresearch/lanes/blob/4d4488ebcc3dc89da4ae43463f02dfee09028e52/Lanes/Proof/ByteArray.lean) contain array and byte-array extract proofs. They were added after the initial selection. They check adjacent API behavior and should not be counted as direct `Array.drop` examples.
* **Vive**. The four named target modules and three imports are a separate project. The selection used filenames, headers and search fragments. They were reserved from testing until a candidate was chosen. The units are modules with shared dependencies in a single project.

## Historical comparison

The [report nightly](report-count.json) accepts the old and explicit count proofs even under strict warnings. The shorter proof fails on a residual `List.take`. The [March 5 nightly](prbase.json) and [PR release](pr.json) are distinct compiler builds. This comparison describes their behavior. It does not isolate a single source edit.

| Isolated checks | March 5 nightly, 333ab1c6 | PR release, 035baff7 |
|---|---|---|
| Three unchanged fragments | 3/3 pass | 3/3 pass, one new unused simp argument |
| Three shorter fragments | 1/3 pass | 3/3 pass |
| Strict count, old / short / explicit | pass / fail / pass | fail / pass / pass |
| Two helper names | both available for declarations | duplicate declaration errors for both |
| Core split specification without the helpers | fails | passes |

The [December 26 nightly](nightly-dev.json) has the same pass/fail outcomes on the isolated probes as the March 5 nightly. Both additional controls pass, with an existing unused-argument warning in IxCC. The complete HumanEval port passes, while the version using the three shorter proofs fails on the drop and count cases.

The PR already enables the shorter proofs in this comparison. A potential benefit of choosing different core names is to avoid taking those two names. Disabling an entire linter would hide the strict-build issue. For a mixed-version client a local alternative is to use the following body for `Array.count_drop_one` with the original helper `Array.head?_toList` in scope.

```lean
  rw [← count_toList, ← count_toList, drop_eq_extract, toList_extract,
    size_eq_length_toList, ← List.drop_eq_extract, List.drop_one, List.count_tail, head?_toList]
```

See [the opt-in and one-line comparisons](MIGRATION.md) for supplementary cases, including the LeviCivita proof chain, and [NOTICES.md](NOTICES.md) for sources and licenses. The selection, ports and scripts were prepared with AI assistance. No human review is claimed.

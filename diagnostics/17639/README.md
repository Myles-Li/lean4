# When a field comparison visits an unrelated list

These probes extend [tamuratak's report in Lean 4 #17639](https://github.com/leanprover/lean4/issues/17639). Two records agree on their middle field. Checking that equality can still traverse the first field, a long list. We found two places where the cost arises, and a case where moving the same reduction earlier makes things much worse.

**Experimental evidence only.** This branch adds files under `diagnostics/17639/` to [the tested nightly source](https://github.com/leanprover/lean4/commit/06736177e9d43ae9f1e5669e3cafe737ab182569). It leaves Lean's implementation unchanged. OpenAI Codex generated and ran the experiments and wrote these notes. The code and results have not undergone human review. Use unmodified Lean to check proofs.

## Reproduce the distinction on stock Lean

Use the Linux x86-64 executable from [nightly-2026-12-28](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-28) or [4.37.1](https://github.com/leanprover/lean4/releases/tag/v4.37.1). Set `LEAN` to its absolute path. The repository root's `lean-toolchain` selects a local stage1 build. From **this directory**, run in Bash

```sh
"$LEAN" --version
"$LEAN" Mini.lean
"$LEAN" -j1 -DElab.async=false --stdin < Routes.lean > routes.csv
grep -E '^128,(oneTag|arg|discardTag),' routes.csv
```

[Mini.lean](Mini.lean) gives a stand-alone three-case check. [Routes.lean](Routes.lean) adds controls for reduction order, nested projections, applications, different fields and dependent values. Neither needs Mathlib or a patched kernel.

### Raw allocation heartbeats in Routes, nightly, size 128

| Case | Stock | Retry | Focus | Early |
|---|---:|---:|---:|---:|
| `oneTag` | 123,397 | 37 | 38 | 34 |
| `arg` | 41,922 | 41,922 | 13 | 41,924 |
| `discardTag` | 25 | 23 | 23 | 41,914 |

All three comparisons return true. These counts measure allocation, not elapsed time. Counts can vary with the build.

* **`oneTag`** adds empty metadata to one record. Almost all the work occurs in the fallback that compares the whole records. Retry simplifies the operands at that fallback and tries the projection again on progress.
* **`arg`** passes the list as a function argument. Comparing arguments to the same definition consumes the work before the fallback. Focus adds a shortcut for a visible constructor field that is closed or supplied by the same argument.
* **`discardTag`** uses a function that ignores the list. Simplifying both operands before lazy delta exposes a costly argument comparison. This rejects the early ordering as a general solution.

These rows use raw projections and raw numerals. [Fields.lean](stock/Fields.lean) separately uses `mkNatLit` and both accessors and raw projections. Its **accessor** example goes from 109 directly to 123,487 with a tag and 44 with retry. [FirstDifference.lean](stock/FirstDifference.lean) keeps both list lengths at 129 and moves just the first difference.

## Evidence and experiments

[Results and limitations](Results.md) explain why the paths differ. [Measurements](Measurements.md) give both releases, timings, ranges, peak memory and regressions. Retry improved a targeted 96-proof batch. Two unmodified Init source files showed no consistent end-to-end benefit. The full OpenAI development was not rerun.

| Experiment | Nightly | Stable | Assessment |
|---|---|---|---|
| Retry | [patch](patches/night/retry.patch) | [patch](patches/stable/retry.patch) | Smallest experiment for discussion |
| Focus | [patch](patches/night/focus.patch) | [patch](patches/stable/focus.patch) | Includes retry and adds trusted logic requiring separate review |

The changes are alternatives against their respective clean sources. The `select.patch` files preserve a **rejected control** that speculatively instantiates an expensive body. Neither candidate is recommended for merging as is.

* [Reproduction instructions](Reproduce.md) pin builds and explain the [logs](logs/), paired measurements and isolated declaration budgets.
* [Smoke](Smoke.lean) gives ordinary proofs and a workaround through `7`. [Reject](Reject.lean) and [NegativeKernel](NegativeKernel.lean) exercise errors. [The proposed regression](kernelProjectionRetry.lean) intentionally fails its allocation check on both stock versions.
* [Lean proofs](formal/README.md) cover selected-field equalities and a small substitution model. They do not certify the C++ checker.
* [Prior work](Related.md) and [licensing and review](NOTICE.md) give attribution, scope and third-party exceptions.

## Check the recorded files offline

From this directory, with Python 3.10 or later and no Lean installation, run

```sh
python3 -B -X utf8 check_package.py
```

The check verifies [file hashes](SHA256SUMS), default-mode evidence, the comparison above and the [recomputed tables](Measurements.md). The Lean inputs and captured diagnostic streams are preserved byte for byte for replay. For interpretation and optional source-level checks see [Reproduce.md](Reproduce.md).

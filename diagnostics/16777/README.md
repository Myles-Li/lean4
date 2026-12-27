# When `lake shake` removes a required import

A Lean module used to return the constant `1`. Its author changes that expression to `leaf`, keeping the same import and type. An unforced `lake shake --fix B.Target` can then delete the very import that provides `leaf`. It exits successfully. The next compile fails.

[jsmorph's #16777](https://github.com/leanprover/lean4/issues/16777) identified the scope mismatch and showed that an unrelated default target could block analysis. The reverse case above occurs when the defaults are up to date but the selected module is stale. This package adds the destructive edit, a compiler control, a second-root dependency case, a comparison of Lean's module artifacts and an experimental repair. All edits below run in disposable projects.

The [standalone reproducer](Issue-comment.md) requires only an affected stock toolchain. The file preserves the exact input used for the recorded run. [Its transcript](logs/draft.log) shows the exact edit and the compiler error. [Results](Results.md) explains why an unchanged public `.olean` did not settle the question.

**Workaround.** Before using Shake, build each selected module explicitly, for example `lake build +B.Target`. Stock Lake may also require a default build. Preview the suggested edits and rebuild after applying them. The `--force` option skips the check.

Codex generated and ran these examples. No human technical review has been recorded. The experimental change is supplied as a diff. The branch leaves Lean and Lake sources unchanged.

## Reproduce

From the root of this branch on Linux, copy just the test package to a fresh writable directory. Keep LF line endings and the full inventory, including `logs/`. Run the commands below in the same shell.

```sh
work=$(mktemp -d) || exit 1
cp -R diagnostics/16777 "$work/16777" || exit 1
cd "$work/16777" || exit 1
```

Use Linux x86-64 with Python 3.10 or later, Bash, Git, GNU tar, zstd and standard command-line tools. The download commands use `curl` and `sha256sum`. Use a clean shell without Lean or Lake path overrides. Work in this package directory outside a Lean project and point `L` at an extracted Lean release, with `bin/lake` directly below it.

```sh
python3 -B verify.py
python3 -B stock.py --lake "$L/bin/lake"
```

The first command checks the saved package offline. The second reproduces both behaviors from scratch. It succeeds only when the expected failures occur and recovery works. The [version table](versions.md) gives four tested releases, binary downloads and checksums. No mathlib, project checkout, network access or candidate is needed once the release is present.

### Compare the fix

With the December 27 release and the pinned source archive below, one command builds the two native Lake front ends and runs the core regression and independent test.

```sh
bash run.sh "$L" "$src" core
```

Use `full` instead of `core` to add the December 27 release reproduction, body visibility checks, empty defaults, delayed compilation, the upstream downstream-import test on each binary and the wider CLI comparison. Both modes use fresh temporary directories and clean up on exit. Set `TMPDIR` to a writable, executable filesystem with symlink support. A nonzero result from the runner indicates failure. Within the output, a stock rejection and compiler errors are intentional controls.

To prepare the two inputs in a new directory, run the following from this package. The variables are usable in the same shell. Leave room for the extracted distribution, archives and two linked executables.

```sh
set -eu
T=$(mktemp -d)
L="$T/lean"
src="$T/lean4.tar.gz"
mkdir "$L"
curl -fL https://github.com/leanprover/lean4-nightly/releases/download/nightly-2026-12-27/lean-4.39.0-nightly-2026-12-27-linux.tar.zst -o "$T/lean.tar.zst"
echo "2c9ae34c7124cda0339de9f23785c88865a84a33c91e155168e9391449af154b  $T/lean.tar.zst" | sha256sum -c -
tar --zstd -xf "$T/lean.tar.zst" --strip-components=1 -C "$L"
curl -fL https://codeload.github.com/leanprover/lean4/tar.gz/10a199ed5bdc1a997d2c8f9775cda8db49d1159e -o "$src"
bash run.sh "$L" "$src" full
```

The driver pins the compressed source archive as well as the Lean commit. If GitHub regenerates the archive with different bytes, check the revision and contents before revising the archive digest. The downloaded inputs in `$T` are yours to keep. The driver does not alter the installation or an existing checkout.

## What to review

- [CLI patch](shake.patch) checks each explicit workspace module's `olean` facet. [Regression patch](regression.patch) extends the upstream Shake test. Apply them separately with `git apply` in a disposable checkout at [10a199ed](https://github.com/leanprover/lean4/tree/10a199ed5bdc1a997d2c8f9775cda8db49d1159e).
- [Prior work](Prior-work.md) credits the original investigation and earlier reports. The candidate changes behavior for names available only through the search path. This needs a maintainer decision.
- [Build details and limitations](Results.md) distinguish the released Lake, the two locally rebuilt front ends and the tests actually run. No full compiler bootstrap or all-repository CI run is claimed.
- [Attribution](Attribution.md) covers AI involvement, review status and licensing. The scripts use the [MIT license](LICENSE-MIT) where applicable. Original prose uses [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Upstream Lean files and the patches follow [Apache 2.0](Lean-LICENSE).

The [compatibility test](Results.md#boundaries-and-practical-advice) shows that the candidate rejects search-path-only modules such as `Init.Prelude` when stock Lake can analyze them. The two small timing comparisons yielded opposite orderings.

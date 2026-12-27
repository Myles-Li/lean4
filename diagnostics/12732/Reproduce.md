# Reproduction guide

## Pick a starting point

* [Six files on a stock installation](Stock.md) take the shortest route to the disagreement.
* [Original three source blocks](review/original.md) also check both hover strings. They require a separate copy of the issue JSON.
* `bash verify.sh` from this directory checks the recorded outcomes offline. In either extracted ZIP, verify all members first with `sha256sum -c SHA256SUMS`. The index detects changes relative to the supplied copy. It provides no external signature.
* To rebuild, use the pinned setup below. Keep each fresh run in a different directory. Preserve LF endings. Use trusted toolchains in a disposable Linux workspace. Build and test commands execute Lean code and load generated plugins.

## Build the two installations

The experiment used x86-64 Ubuntu 22.04 under WSL2, GCC and G++ 11.4, GNU Make, Git, system CMake for libuv, Bash, Python 3.10+, libzstd.so.1, tar, time, taskset, binutils, diffutils, curl and standard Linux utilities. Include the C/C++ development headers and `pkg-config`. No Python packages or GPU are required. Allow about 25 GiB of working space for the main experiment, plus space for any optional releases. Keep the working path outside a Git worktree and free of spaces. Use a host with a readable `/proc`. Adapt CPU sets below to the available CPUs.

From the review directory, choose a new absolute directory for `W`. Its parent must exist. The [driver](build/experiment.sh) combines the recorded build, snapshot and test steps. The existing build directory is retained. The stock copy relies on the build's local dependency paths.

```bash
pkg=$PWD
W=/absolute/path/to/new-study
CPUS=0-5 bash build/experiment.sh "$W"
STOCK="$W/base"
CANDIDATE="$W/run/main/build/release/stage1"
bash quick.sh stock "$STOCK/bin" "$W/six-stock"
bash quick.sh patched "$CANDIDATE/bin" "$W/six-patched"
```

[prepare.sh](build/prepare.sh) checks SHA-256 digests for the [source tree](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e), [nightly bootstrap](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-26), libuv 1.51.0, CaDiCaL 3.0.1 and a CMake 3.31.10 wheel. Set `ARCHIVES` to an absolute directory containing the five named files to reuse downloads. A changed download fails the check. The release archive provides the previous stage. The CMake build produces stage1, including the native interpreter and the standard library. There is no Git metadata in the tarball, hence the empty commit field in the version banner. See [stage1.sh](build/stage1.sh) for flags, including disabled mimalloc and the extra C optimization flag. Compiler warnings are retained. This study did not perform a self-bootstrap through stage2, a full CTest run, or a release build on macOS or Windows.

The default procedure applies just [the combined change](fix/lean-12732.patch). To include the intermediate failure, prefix the experiment command with `WITH_TRIAL=1` in a separate fresh run. This builds [the earlier trial](fix/trial.patch), runs the native snapshot probe, then applies the [caller-list correction](fix/native-snapshot.patch). Never apply the combined change on top of those two diffs. The recorded run executed the component scripts individually, including the intermediate build. A previous attempt had an incompatible C++ return type. We rebuilt both affected variants after correcting it and reran the candidate tests. [abi.sh](build/abi.sh) checks the generated C declaration, compiles a separate Lean caller with GCC, verifies linkage and queries both a present and a missing symbol. It used CPUs 16–21 for compilation and separate CPU sets for probes. The wrapper is supplied for convenience.

[snapshot.sh](build/snapshot.sh) preserves the unmodified installation before the in-place rebuild. [suite.sh](build/suite.sh) selects 191 tests by regular expression. [extra.sh](build/extra.sh) selects six more packages, including user options and plugins. The [additional regression](upstream/README.md) is expected to exit 1 on stock for two specific missing errors and exit 0 on the candidate. [collect.py](build/collect.py) checks those four publications, associates tests with the libraries and writes normalized logs and per-test results. The XML host field and verbose test stdout are omitted. The stored `receipt.json` files contain source and binary hashes. [source_check.py](build/source_check.py) independently reads the pinned archive, extracts just the 12 affected files, applies the combined diff with strict whitespace checking, and verifies both sets of source hashes. Binary digests identify these runs. Toolchain versions and build paths can affect them.

```bash
python3 -B build/source_check.py "$W/run/src.tar.gz"
```

## Compare the frontends

Run from the package root after building. Each `lake build` target, source hash, process identity check, final diagnostic publication, range, hover or completion has its own record. The [server notes](server/README.md) explain which LSP fields the comparator uses.

```bash
for profile in base patched; do
  bin="$STOCK/bin"
  if [ "$profile" = patched ]; then bin="$CANDIDATE/bin"; fi
  python3 -B lake/build.py --bin "$bin" --out "$W/$profile-lake.json"
  python3 -B server/replay.py --lake-serve --bin "$bin" --out "$W/$profile-server.json"
  python3 -B server/verify.py --self-test --profile "$profile" \
    --server "$W/$profile-server.json" --lake "$W/$profile-lake.json"
done
```

For the releases in the issue, in a separate scratch directory use `bash "$pkg/build/history.sh" rc` and `bash "$pkg/build/history.sh" feb`. Each verifies a release archive before extraction. Run `bash "$pkg/quick.sh" stock "$PWD/rc/bin" results-rc`, then repeat with `feb`. The two more distant dates require the [historical module configuration](history/window.md) and the corresponding `oct15` and `oct16` arguments.

## Separate probes

| Question | Commands and interpretation |
| --- | --- |
| Which registrations did native loading contribute? | [Lake configuration and plugin controls](lake/README.md), [import graphs, native calls and order](imports/README.md) |
| What happens to completion, hover, configuration syntax and raw IO? | [Editor and lookup probes](options/README.md) |
| Do legal settings, duplicate errors, traces and evaluation survive? | [Counterexamples and preservation tests](controls/README.md), [upstream linter](history/impact.md) |
| Does CLI snapshot reload behave like a fresh run? | [Three snapshot matrices](fix/SNAPSHOTS.md) |
| Which part was proved? | [Pure model](model/Projection.lean), [audit, negative controls and axiom inventory](audit/projection.md) |
| What about elapsed time? | [Independent package and timing procedures](audit/README.md), [CLI control](build/cli_cost.py) |

Run timings when other tests are stopped. The CLI control uses a fresh process for each invocation, with `module` and `import Lean`, no custom plugins, and a fixed type check on fresh and reloaded files. The server setting in this one control is a CLI option. LSP timings use actual server sessions in the independent package.

```bash
taskset -c 0,1 python3 -B build/cli_cost.py "$W/cli.json" --run "$STOCK" "$CANDIDATE"
python3 -B build/cli_cost.py "$W/cli.json"
```

For the additional equal-length path control, choose a temporary root on the same Linux filesystem as both installations. The [runner](build/equal_paths.py) creates disposable hard links and runs the same commands without writing to either build.

```bash
taskset -c 0,1 python3 -B build/equal_paths.py "$W/repeat.json" "$STOCK" "$CANDIDATE" --work "$W"
```

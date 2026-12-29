# Reproduction on Linux

The [short stock test](Mini.lean), the [saved measurements](Measurements.md) and the [Lean proofs](formal/README.md) are usable without building experimental binaries. Nothing in this package installs a replacement kernel. Use LF line endings and a temporary directory you own. Keep untrusted experimental binaries separate from your toolchains and proof projects.

## Check the release behavior

Use a real Linux SDK executable, e.g. the `bin/lean` in an extracted release. The repository's top-level toolchain file refers to a local stage1 build. Set `LEAN` to the **absolute path** of the release executable. From this directory run

```sh
set -eu
test -x "$LEAN"
"$LEAN" --version
python3 -B defaults.py "$LEAN"
python3 -B formal/check.py "$LEAN"
"$LEAN" -j1 -DElab.async=false Routes.lean
"$LEAN" -j1 -DElab.async=false stock/Fields.lean
"$LEAN" -j1 -DElab.async=false stock/FirstDifference.lean
"$LEAN" -j1 -DElab.async=false Matrix.lean
```

`defaults.py` runs the small files individually with **no CLI flags**. It checks the expected rejection of `Reject.lean`. The main comparative harness instead uses `-j1 -DElab.async=false --stdin`, with `--json` added for two controls. Keep invocation modes fixed when comparing diagnostics.

To see the isolated rechecks, each command below starts a new process. Keep the budgets distinct. There is no project configuration.

```sh
for h in 20000 2000000
do
  for k in direct localVal innerLet beta betaReverse betaVia betaUsingLemma
  do
    TEST_BUDGET=$h TEST_PROOF=$k "$LEAN" -j1 -DElab.async=false stock/Proofs.lean
  done
  for k in plain emptyMetadata
  do
    TEST_BUDGET=$h TEST_METADATA=$k "$LEAN" -j1 -DElab.async=false stock/Metadata.lean
  done
done
```

`kernelProjectionRetry.lean` is an intentionally red performance regression test on stock. Run it separately. `NegativeKernel.lean` with `FIELD_CASE=ok` exits zero. With `index` or `value` it must exit one and report a kernel declaration type mismatch. The front-end recursion controls also exit one. For a machine-checkable stock-only pass on Linux, use

```sh
BIN=$(dirname "$LEAN")
CPU=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
for mode in probe local budget extra
do
  python3 -B run.py "$mode" night "$BIN" . "$CPU" lean > "/tmp/lean17639-$mode.jsonl"
done
```

Choose `stable` in place of `night` for 4.37.1. The local mode excludes external source files. `run.py` verifies the binary revision and expected exits. `REPORT_LEAN` is optional for the standalone probe. Leave it unset to skip the reporter's external example.

## Pinned sources

| Tag | Official x86-64 Linux build | Source commit |
|---|---|---|
| stable | [4.37.1](https://github.com/leanprover/lean4/releases/tag/v4.37.1) | [6be762c4573d467cf3159beda61a8e74cc269a36](https://github.com/leanprover/lean4/tree/6be762c4573d467cf3159beda61a8e74cc269a36) |
| night | [4.39.0-nightly-2026-12-28](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-28) | [06736177e9d43ae9f1e5669e3cafe737ab182569](https://github.com/leanprover/lean4/tree/06736177e9d43ae9f1e5669e3cafe737ab182569) |
| source only | master at query time | [59ff962f3afae4d1db1993e2fab02d43a2f5c349](https://github.com/leanprover/lean4/tree/59ff962f3afae4d1db1993e2fab02d43a2f5c349) |

[fetch.sh](fetch.sh) lists the exact download URLs and [downloads.sha256](downloads.sha256) pins all seven archives or source files. The reporter's Lean example and diff are extracted locally by [upstream_input.py](upstream_input.py), which checks the author's handle and both text hashes. This is a read-only GitHub API request. The extracted inputs are excluded from the package. An edited issue or rotated package can require retrieval of the same historical files. Do not substitute a different source silently. Repacked archives can change checksums.

The input extractor writes LF bytes. An earlier local copy used CRLF on its last line and failed the later strict byte check. The original build step read text lines. Regenerating all 28 checker units with the pinned LF input matched their recorded hashes.

The test host was a Core i9-13900HX with 32 logical processors, Windows and Ubuntu 22.04 on WSL2, glibc 2.35, Python 3.10.12. The recorded runner logs include the guest kernel, load and command settings. Release Clang 23.1.3 was used with the SDK libraries, libc++ 23.1.9 development headers from apt.llvm.org, Ubuntu `libgmp-dev` 2:6.2.1+dfsg-3ubuntu1 and, for the nightly shell, libuv 1.53.0 headers. Use Bash, Python 3.10+, GNU tar with zstd, git, dpkg-deb, curl, standard Linux development headers and sufficient free disk. Allow approximately 22–26 GiB for two unpacked toolchains, full source trees and all rebuilt variants. A single tag can be run first.

## Rebuild and rerun

The scripts below assemble the recorded steps in a fresh tree. They require no root permissions. Use one allowed idle CPU instead of `6` if necessary. Avoid competing benchmark work.

```sh
set -euo pipefail
WORK=$(mktemp -d)
printf '%s\n' "$WORK"
bash fetch.sh "$WORK"
CPU=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
bash rebuild.sh "$WORK" stable "$CPU"
bash rebuild.sh "$WORK" night "$CPU"
python3 -B verify_sources.py "$WORK/rebuild-stable/tree" "$WORK/rebuild-night/tree" \
  "$WORK/59ff962f3afae4d1db1993e2fab02d43a2f5c349.cpp" "$WORK/reporter/report.diff"
```

The rebuilt results go under `$WORK/rebuild-*/results`. Each run requires a fresh target. The optional wrappers were assembled from the individual build and run commands. The original runs used a private staged copy of release libraries, binaries and headers for speed, and split the groups by available memory. Temporary sources and results were on disk. Timing inputs arrived via temporary files on tmpfs. The wrappers use disk paths, hard links inside the scratch SDK and the same comparison order within each timing block. Storage, linker paths and load can change timings and binary hashes. The new runs can be audited by copying this package to a fresh directory, putting **only** the new build logs and JSONL files under its `logs` in place of the reference build logs and JSONL files, then using `audit.py` there. Preserve the separate default-mode evidence if checking it against the delivered package. The audit uses the historical expectations and requires a complete run of both tagged suites unless `--only` is supplied.

[build.py](build.py) recompiles `shell/lean.cpp` and `util/shell.cpp` and links a fresh `kernel/type_checker.cpp` object before the static archives with the matching SDK's `leanc -rdynamic -Wl,--threads=1`. The modified shell executable is installed only in the private scratch SDK. This is a targeted relink, not a full bootstrap or a rebuild of the compiler's Lean library. All ordinary comparison binaries for a tag use the same flags, including `-O3 -DNDEBUG -std=c++20 -DLEAN_USE_GMP -DLEAN_EXPORTING -DLEAN_MULTI_THREAD -DLEAN_BUILD_TYPE="Release" -fPIC -ffunction-sections -fdata-sections`. Build logs include the original commands with paths abbreviated to `$SDK`, `$SRC`, `$BUILD` and `$LIBCXX`, followed by C++ source, object and binary hashes. The unmodified local `base` must match `lean` on the probes and controls. For the C++ changes, apply *one* patch to a fresh checkout, or let `build.py` generate and match its diff. No extra patch is needed for `focus`.

## Inspect an existing run

```sh
python3 -B audit.py > "$WORK/recomputed.md"
diff -u Measurements.md "$WORK/recomputed.md"
python3 -B audit.py --stable "$WORK/rebuild-stable/tree" --night "$WORK/rebuild-night/tree" > "$WORK/full.md"
```

The optional tree arguments hash every referenced upstream test file and apply each patch in a temporary copy, comparing the resulting checker source to the logged build hash. `verify_sources.py` also regenerates all 14 checker units per release and checks the source-only master comparison. If the original exploration snapshot is present alongside this directory, add `--snapshot ../baseline-20261229` to compare every one of the 162 original measurements per release. Without trees, external tests are checked for shared input hashes within a tag. Hashes support consistency checks. They cannot establish the origin of fabricated logs.

The main data files are newline-delimited JSON. Each starts with binary records and ends with a completion record. Suffixes `-trace`, `-focus` and `-rejected` split the same mode across groups. The rejected group contains disfavored performance approaches. A stable control subset was repeated when focus was added. Per-file records include input and stream hashes, both full output streams, exit, test environment, repetition, wall nanoseconds, CPU seconds, RSS KiB, faults and load. The runner pins affinity, polls `wait4` about every millisecond and imposes a 90-second process guard. Use a local Linux filesystem for the SDK. Slow mounted filesystems can dominate import time.

The separate `fresh-*.txt` records came from a clean copy with no extra Lean flags or thread setting. Run each official binary on Mini, Smoke, Reject and both formal files. Also run base, retry and focus on Smoke and Reject. The original lightweight supervisor sampled Linux VmHWM and RssAnon in KiB as `rss` and `anon` for resource coordination. These last runs do not enter the timing tables. The portable `defaults.py` performs the source and exit checks without the local supervisor. It accepts more executable paths after the first one for comparisons. Increase the external process timeout on slow mounted drives as needed.

* `probe` runs Routes, Fields and FirstDifference, plus the optional external input. The three trace builds add a boundary around `lean_kernel_is_def_eq` and use [trace.inc](trace.inc). Each stderr row begins `route,entries,path,wholeHB`. Paths 1, 2, 3 mark paired projection, whole fallback and delta equality. Zero means no recorded exit of those kinds. Three groups follow for the surrounding work, first loop's delta steps, and first whole fallback. Each group gives calls and outer raw HB for `is_def_eq_args`, then calls and outer raw HB for `is_def_eq_app`. Match rows to input order. No header row is traced.
* `controls` uses the cases named in [run.py](run.py), including upstream tests present in that exact tree. The local and upstream controls compare full stdout, stderr and exit within a fixed invocation mode. `budget` starts one process per declaration and limit. `extra` contains Body, Matrix, Pattern and the proposed regression.
* `bench` uses one discarded warmup (iteration −1) and six counterbalanced repetitions, with no tracing. `KernelTime` prints label, iteration count and total nanoseconds. `Batch` is generated by `run.batch` from the Smoke prefix and 96 declarations of sizes 33 through 128. `Init` controls are the complete corresponding source files without edits, fed through stdin.
* `count` instruments `environment::add` separately. Stderr gives `add,rawHB,entries,whole,paired,retries,focus` per checked addition. Counts can exceed the number of additions and include auxiliary declarations. These counters are excluded from timing. The package makes no claim about statistical significance, project-wide acceleration or memory at the reporter's large size.

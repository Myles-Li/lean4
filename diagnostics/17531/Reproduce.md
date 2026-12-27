# Reproducing the checks

## Fastest checks

Run the commands in this file from `diagnostics/17531/` in the checkout. Keep LF line endings to preserve file hashes. Use Python 3.10 or later with assertions enabled. No third-party Python packages are needed.

```sh
python -B -X utf8 verify.py
```

This verifies [SHA256SUMS](SHA256SUMS), rechecks the input and module hashes, the history samples, exact messages and error positions, and compares the independent repeat. It reads saved records. It does not run Lean. The manifest detects changes relative to the supplied copy and is not a signature. For live evidence on an installed stock version, start with [Stock.md](Stock.md).

## One command with an extracted distribution

Use Linux x86-64, Bash, Python 3.10+, Git, curl, GNU coreutils, and the full pinned Lean distribution including `src/lean`, `bin/leanc`, headers and libraries. Use a filesystem supporting symlinks and executable files. Supply a fresh output directory outside a Git checkout. Allow roughly 6 GiB of working space including the extracted distribution, plus the download. The output directory must not already exist.

```sh
bash run.sh /path/to/lean-4.39.0-nightly-2026-12-27-linux /tmp/rw17531-dec27
```

Expect `PASS nightly-2026-12-27 32 inputs, 96 runs`. The script writes `build.log` and `run.jsonl` in the output directory. It uses `curl` for six files under [tests/elab](https://github.com/leanprover/lean4/tree/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/elab). To avoid network access, supply a third argument pointing to a directory with `3922.lean`, `5407.lean`, `5634.lean`, `5993.lean`, `rewrites.lean` and `rwa.lean`. [collect.py](collect.py) pins the revision and checks all six hashes. The recorded runs used pre-fetched copies.

For a fresh installation of the tested nightly, the following uses GNU tar with zstd. It creates the working directory in the current user's temporary space. Substitute `26` for `27` throughout to repeat the earlier nightly.

```sh
set -e
work=$(mktemp -d)
day=2026-12-27
base=lean-4.39.0-nightly-$day-linux
curl -fsSL --retry 3 -o "$work/$base.tar.zst" \
  "https://github.com/leanprover/lean4-nightly/releases/download/nightly-$day/$base.tar.zst"
grep -F "  $base.tar.zst" distributions.sha256 | (cd "$work" && sha256sum -c -)
tar --zstd --no-same-owner -xf "$work/$base.tar.zst" -C "$work"
bash run.sh "$work/$base" "$work/output"
```

The recorded builds ran in Ubuntu under WSL2 on x86-64 with Python 3.10.12, Git 2.34.1, low scheduling priority and one Lean thread per process. Local extraction used libzstd and GNU tar and omitted `.ilean` editor indexes. The full distribution also contains those indexes. There is no global toolchain change. The output tree contains links back to the distribution and must stay with it for manual reruns.

### What the runner actually builds

[build.py](build.py) checks the distributed `Lean/Meta/Tactic/TryThis.lean` against SHA-256 `4ad9d0d57a0fa6f95a52334c4ef37399a6304395961f87f44d174c286a5bc775`. It builds [Frontend.lean](Frontend.lean) once and the module twice with `lean -j1 -c`, `leanc -O3`, `-DLEAN_EXPORTING` for the module and a single linker thread. The experimental copy uses `git apply -p2` because the copied source starts at `Lean/`. The patched module has SHA-256 `a6afdba4ef6b864281a0d3d5abe6f8c24d5ac7ab6240690821e57117dd11f8ed`.

The two native drivers link the selected object with the release libraries. Each process sees the corresponding module artifacts through its own `LEAN_PATH`. A third command uses the distribution executable with an empty `LEAN_PATH`. All three use stdin and JSON diagnostics. [audit.py](audit.py) checks the unmodified relink against that official control. Replacing only an `.olean` would leave native code selection uncertain. The logs include source, object and driver hashes. Across machines, rely on matched input hashes, diagnostics and statuses. Binary and elapsed-time equality across environments is not required.

For a manual check after the build, with `root` pointing to the distribution and `out` to the output directory, run

```sh
LEAN_NUM_THREADS=1 LEAN_PATH="$out/build/fixed" \
  "$out/build/fixed/driver" "$root" < cases/Regression.lean
```

Expect an empty result and exit 0. Replace both occurrences of `fixed` with `stock` to observe the guarded message mismatch and exit 1. For a separate source-tree check from a clean [Lean checkout](https://github.com/leanprover/lean4/tree/10a199ed5bdc1a997d2c8f9775cda8db49d1159e), run `git apply --check /path/to/TryThis.patch /path/to/Regression.patch`. In the recorded check the relevant source was fetched at that commit into a clean tree and both patches were applied. [Regression.patch](Regression.patch) creates `tests/elab/rwAtHyp.lean`. Its bytes match [Regression.lean](cases/Regression.lean).

## Earlier releases

[distributions.sha256](distributions.sha256) records the Linux asset hashes. They are local fingerprints, including for the two older releases. [history.py](history.py) pins and checks the Lean git commits. For a version `v` such as `4.38.0-rc1` the release URL is `https://github.com/leanprover/lean4/releases/download/v$v/lean-$v-linux.tar.zst`. Tags and records are paired below.

| Release | Commit prefix | Stock-only JSON |
|---|---|---|
| [v4.19.0](https://github.com/leanprover/lean4/releases/tag/v4.19.0) | `6caaee842e94` | [4.19.0](records/history/4.19.0.json) |
| [v4.20.0-rc1](https://github.com/leanprover/lean4/releases/tag/v4.20.0-rc1) | `8185b79b7534` | [4.20.0-rc1](records/history/4.20.0-rc1.json) |
| [v4.37.0-rc2](https://github.com/leanprover/lean4/releases/tag/v4.37.0-rc2) | `97c12b4b3a30` | [4.37.0-rc2](records/history/4.37.0-rc2.json) |
| [v4.38.0-rc1](https://github.com/leanprover/lean4/releases/tag/v4.38.0-rc1) | `4b0b4e960f45` | [4.38.0-rc1](records/history/4.38.0-rc1.json) |

```sh
python3 -B -X utf8 history.py /path/to/lean-4.38.0-rc1-linux > fresh.json
python3 -B -X utf8 history.py fresh.json
```

This comparison uses four inputs per version. The historic records are independent of the candidate. The two nightlies use commits `7ce91483473c10498e939add51e96b26f0008bbb` and `c2d55cda014646dd97e790743207ee6cdfb0f106`, respectively.

## Optional Mathlib check

Use the extracted **v4.38.0-rc1** distribution. Allow additional space and network access for [Mathlib](https://github.com/leanprover-community/mathlib4/tree/59eeb892afd065d2c2235b764388c2ea2f47e00b) and its cache. From `diagnostics/17531/` run

```sh
bash mathlib/run.sh /path/to/lean-4.38.0-rc1-linux /tmp/rw17531-math
```

This takes the eight dependency pins from the verified Mathlib archive's Lake manifest. The [cache helper](mathlib/cache.sh) builds that revision's cache client with the supplied Lean and requests the dependency closure of just two imports. It uses the Mathlib master cache with two concurrent downloads. [sources.sha256](mathlib/sources.sha256) and [cache.sha256](mathlib/cache.sha256) cover nine source archives and 835 Lean archives respectively. The runner stops on changed archive bytes. External cache availability can change. No dependencies are bundled with this investigation.

To reuse previously downloaded inputs, provide two additional arguments, the source archive directory and the separate cache archive directory. The recorded experiment fetched the sources and compiled and ran the cache client separately. It then tested the final runner in this four-argument mode from fresh source and build directories. The combined two-argument online wrapper was not rerun end to end. [rc.py](rc.py) checks nine files under all three executables, including [Bounds.lean](mathlib/Bounds.lean). Expect `PASS v4.38.0-rc1 including mathlib 27 runs`.

For further inspection, each JSON row stores the input hash, status, elapsed seconds, stdout and stderr. Decode the lines in stdout as Lean JSON messages. The nightly files start with an additional metadata record. A passing audit requires the anticipated negative diagnostics, including errors by design.

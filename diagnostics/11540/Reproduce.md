# Reproduce on Linux x86-64

The full check uses Bash, Python 3.10 or later with assertions enabled, Git, coreutils and the selected Lean distribution, including its C compiler. Download examples also use curl, GNU tar, zstd and unzip. Use a filesystem supporting execution and symlinks. A single toolchain, source and build can require about 8 GiB. The scripts use one Lean thread and one linker thread. No Lake project, Mathlib or global installation is required. The recorded checks used Ubuntu 22.04.3 under WSL2 and Python 3.10.12.

From the root of this branch, enter `diagnostics/11540` and run `sha256sum -c SHA256SUMS`. Run the commands below from this directory or a writable copy of it. Preparation writes five Lean files here. [Minimal.lean](Minimal.lean) works by itself. [issue11540.lean](issue11540.lean) is a silent test intended for `tests/elab/`. It should fail on stock Lean and pass with either patch.

## Rebuild and compare

Use a new output directory outside any Git checkout. Both patch files are relative to the same upstream tree. Apply only one at a time. The script works on private copies. Supply an already extracted toolchain as L and a fresh scratch directory as T.

```sh
bash run.sh "$L" "$T/run"
```

This command uses [the issue](https://github.com/leanprover/lean4/issues/11540) for the original code if `Original.lean` is absent. To run entirely offline, first place that file next to the script, or run `python3 -B prepare.py /path/to/Original.lean`. Use exactly the first Lean code block, without fences, UTF-8 with a final LF. The SHA-256 is `579fe43fa3895180d6a68e46f19bdd4cba4dde7d35fd522e470c6ffb167d3463`. Preparation verifies the digest before using the code and creates Full, Both, Workaround and Direct. If the public GitHub API is rate-limited, supply the original file as described above. The three .inc files are source fragments.

To include the 24 upstream tests, supply a third argument as below. This also checks the test hashes and the applicability of both diffs. Do this in place of the shorter command, or change the output directory. The two modern versions use the same pinned source tests. Upstream builds may use different linter settings.

```sh
set -euo pipefail
T=$(mktemp -d)
mkdir "$T/night" "$T/tree"
rev=10a199ed5bdc1a997d2c8f9775cda8db49d1159e
curl -fL "https://codeload.github.com/leanprover/lean4/tar.gz/$rev" -o "$T/tree.tar.gz"
echo "923c76b9b8c642d1021b5301f998ce38e59398852b01c692961aadb2099676bf  $T/tree.tar.gz" | sha256sum -c -
tar -xzf "$T/tree.tar.gz" -C "$T/tree" --strip-components=1 "lean4-$rev/src/Lean" "lean4-$rev/tests/elab"
url=https://github.com/leanprover/lean4-nightly/releases/download
curl -fL "$url/nightly-2026-12-26/lean-4.39.0-nightly-2026-12-26-linux.tar.zst" -o "$T/night.tar.zst"
echo "484f1fb6e6f8494b76bb70ebea86eaeab03705bf31f43ab109b63b4b097615c3  $T/night.tar.zst" | sha256sum -c -
tar --zstd -xf "$T/night.tar.zst" -C "$T/night" --strip-components=1
L="$T/night"
bash run.sh "$L" "$T/run" "$T/tree"
```

Expect `PASS 276 process records` with the upstream tree, `PASS 180 process records` without, then `PASS replay`. The original 4.27 nightly takes a baseline-only path with 25 process records. Expected negative tests count as successful checks only when their exits and diagnostics match. To inspect the results directly, run each command below separately in a shell without `set -e`. The first two should fail on stock. The last two should succeed.

```sh
"$L/bin/lean" -j1 Original.lean
"$L/bin/lean" -j1 Full.lean
"$L/bin/lean" -j1 Workaround.lean
"$L/bin/lean" -j1 Direct.lean
```

[build.py](build.py) compiles [Frontend.lean](Frontend.lean) once, builds the unmodified, minimal and extended FunInd modules, and links each native object before the remaining release libraries. It checks the source hashes. Tests importing Lean see the corresponding module data plus symlinks to unchanged siblings. For files using only Init, the driver runs the native generator. The official executable is a fourth reference. [verify.py](verify.py) saves the full JSON diagnostics, stderr, status, input and executable hashes for each fresh process. `RUN_CACHE` may point to a fast existing directory with room for a temporary driver and module overlay. It changes file placement only. The local runs used a private memory cache for repeated module reads.

[replay.py](replay.py) writes new source and .olean files, exports only the requested theorem closures via stock leanexport, checks their names and axiom records, and runs the official leanchecker and available external kernels. Supply `EXTERNAL_ROOT` to select an installation with con-leche and con-ron. Check the replay log for any unavailable tools. See [Lean's external kernels](https://lean-lang.org/doc/reference/latest/External-Kernels/) for their relationship. Replay checks the generated proofs. No claim is made about other declarations or the whole compiler.

## Master snapshot and earlier versions

Use [CI artifact 17974033951](https://github.com/leanprover/lean4/actions/runs/52104487852/artifacts/17974033951) from [the pinned run](https://github.com/leanprover/lean4/actions/runs/52104487852). It can expire. Save it as `$T/ci.zip` and verify its digest even if using [the public mirror](https://nightly.link/leanprover/lean4/actions/artifacts/17974033951.zip). This CI package lacks the two external kernel binaries, so the recorded master run uses those from the nightly above. Keep all signature files in the archive.

```sh
echo "7a0fd0c2a1ecbe6b86d6adcedb10d7f9accc32287cbf1158e48cc62e410d6d36  $T/ci.zip" | sha256sum -c -
mkdir "$T/head"
unzip -p "$T/ci.zip" '*.tar.zst' | tar --zstd -xf - -C "$T/head" --strip-components=1
EXTERNAL_ROOT="$L" bash run.sh "$T/head" "$T/master-run" "$T/tree"
```

The old releases below follow `$url/nightly-DATE/lean-VERSION-nightly-DATE-linux.tar.zst`. The short commits are exactly what the early binaries report. Digests are measured locally. Extract each into a separate empty directory using the same tar command. On the original nightly run `bash run.sh "$OLD" "$T/old-run"` after preparation. For the other historical versions run `python3 -B history.py "$OLD"` from the prepared folder. To reproduce the October traces use the command below with each October toolchain.

```sh
sed '/^private theorem/,$d; /^def ConArgs/i set_option trace.Elab.definition.structural true in' Original.lean | "$OLD/bin/lean" -j1 --stdin
```

| Date | Version | Commit | Linux archive SHA-256 |
|---|---|---|---|
| 2024-07-22 | 4.11.0 | 22ae04f3e7ea | `3dc6834024b7b58ab4041ec74a601ac01a64c485b1d56237344a3083e40260c9` |
| 2024-07-23 | 4.11.0 | 5938dbbd1414 | `3c31437c886e6ba83ed7b9abcc57437c3451d854f3f120a2378ee42e352a3f28` |
| 2024-10-18 | 4.12.0 | a6243f6076e8 | `e240013f0fdd8afbb0e6667288bb7c9808ee930a3754fdb92e952f6593f54420` |
| 2024-10-19 | 4.12.0 | 682173d7c084 | `165babc398fcc36e80a207c56a69609613ce70fdceaa15e9938effe499db5e99` |
| 2025-11-30 | 4.27.0 | 16508196e0dfa0702868333eecf6f6dc8b58d632 | `6d32b6147cef565812af6ece049d316112a014483c53258f7fff7bce999ef8ce` |

For the two modern builds the source hash of FunInd.lean is `bf4a855955766b2aadf2708344f079cab94a822e64b6cc014198bfdbdaa08370`. The pinned commits are `7ce91483473c10498e939add51e96b26f0008bbb` and `10a199ed5bdc1a997d2c8f9775cda8db49d1159e`. A rebuild from source has its own identity. This experiment does not rebuild a full stage1 compiler or run all of CI.

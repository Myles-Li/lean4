# Reproducing the matched builds and tests

For a short reproduction with a prebuilt binary, start with [the two edits](Stock.md). This guide covers the longer comparison. The candidate is experimental. Use an isolated workspace outside any project.

## Match the toolchains

The recorded environment was Ubuntu 22.04 on Linux x86-64 under WSL2, GCC/G++ 11.4.0, Python 3.10.12, Ruby 3.0.2, system CMake 3.22.1 for libuv and CMake 3.31.10 for Lean and CTest. Use Bash, standard GNU tools including Make, tar, diff, patch, taskset, Perl, Git, curl, libzstd.so.1, Python 3.10+ and the usual Lean build dependencies including GMP development files. Ruby is optional for the independent client. Allow about 30 GiB of scratch space. The build uses six jobs and CPUs 2 through 7 by default. Export `CPUS` as an available CPU list on a smaller machine. The scripts neither install into system paths nor require a GPU.

The [preparation script](build/prepare.sh) pins source and release URLs and checks SHA-256 before extraction. It compiles libuv 1.51.0 and CaDiCaL 3.0.1. It uses a local CMake distribution for the Lean build because system CMake was too old here. To use a local cache export `ARCHIVES` with the value set to the absolute directory containing `src.tar.gz`, `latest.tar.zst`, `uv.tar.gz`, `cadical.tar.gz` and `cmake.whl` with the pinned checksums. The initial build used these same inputs. No second machine is involved.

From a copy of `diagnostics/10348/` outside the checkout, choose a new absolute output path without spaces. Use a clean shell and keep it open for the subsequent steps.

```sh
set -euo pipefail
unset LEAN_SYSROOT LEAN_PATH LEAN_WORKER_PATH
PKG=$PWD
BASE=$(mktemp -d)/work
bash build/prepare.sh "$BASE"
export PATH="$BASE/deps/tool/cmake/data/bin:$PATH"
bash build/stage1.sh "$BASE" configure > "$BASE/stock.log" 2>&1
bash build/snapshot.sh "$BASE/main" "$BASE/stock"
LEAN=$BASE/stock/bin/lean
bash build/suite.sh "$BASE/main" "$BASE/before"
```

This builds stage 1 from [10a199ed](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e) using [nightly 2026-12-27](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-27) as the previous compiler. Both use the same source for the target module. This is a release configuration with `USE_MIMALLOC=OFF`, `LEANC_EXTRA_CC_FLAGS=-O1`, no Lake cache and matching dependencies on both sides. A source archive has no Git metadata. Both builds report Lean 4.39.0-pre. Keep the input checksums and the shared-library hashes as well as the launcher hash.

```sh
(
  cd "$BASE/main"
  git apply --check --whitespace=error "$PKG/fix/shared.patch"
  git apply "$PKG/fix/shared.patch"
  echo '49a69fe0b3214364a60deef7a00002e6e986eab11f74271d504c980f37c862fb  src/Lean/Elab/MutualDef.lean' | sha256sum -c -
)
bash build/stage1.sh "$BASE" rebuild > "$BASE/fixed.log" 2>&1
grep 'Built Lean.Elab.MutualDef' "$BASE/fixed.log"
PATCHED_LEAN=$BASE/main/build/release/stage1/bin/lean
bash build/suite.sh "$BASE/main" "$BASE/after"
cat "$BASE"/{before,after}/version.log
```

The second command sequence rebuilds the affected module and its dependents in the same build tree and relinks the library. Stock stays frozen outside that tree. The unchanged tests are all `server_interactive/` cases and a selection of `elab/` tests matching mutual, protected, autoImplicit or public in the file name. Compare the two JUnit files by case name. CTest can schedule these tests in different orders.

## Compare the same histories

```sh
bash run.sh "$LEAN" affected "$BASE/first"
bash run.sh "$PATCHED_LEAN" fixed "$BASE/second"
python3 -B replay/verify.py --expect fixed --baseline "$BASE/first/core" "$BASE/second/core"
rc=0
python3 -B upstream/check.py "$BASE/source" "$LEAN" --extra --fresh > "$BASE/stock.jsonl" || rc=$?
test "$rc" = 1
tail -1 "$BASE/stock.jsonl"
python3 -B upstream/check.py "$BASE/source" "$PATCHED_LEAN" --extra --fresh > "$BASE/fixed.jsonl"
tail -1 "$BASE/fixed.jsonl"
```

Expect five named failures on stock, corresponding exactly to the five new tests, and a final summary reporting 12 tested on both sides. All seven existing controls should pass on both. The test script calls Lean's shell harness in a temporary directory. It checks the expected final states separately using v1 documents with the edit directives replaced by comment lines. The Python replay compares identical final texts. Supply the original issue separately to expand the latter as described in [the replay guide](replay/README.md).

```sh
for which in stock shared
do
  exe=$LEAN
  flags=()
  if [[ $which = shared ]]; then
    exe=$PATCHED_LEAN
    flags=(--check)
  fi
  out=$BASE/check-$which
  mkdir "$out"
  python3 -B boundaries/boundaries.py --lean "$exe" --out "$out/group.json" "${flags[@]}"
  python3 -B boundaries/boundaries.py --lean "$exe" --out "$out/tail.json" --tail "${flags[@]}"
  python3 -B boundaries/extra.py --lean "$exe" --out "$out/extra.json" "${flags[@]}"
  LEAN_NUM_THREADS=2 python3 -B reuse/probe.py "$exe" "$out/probe.json"
  LEAN_NUM_THREADS=2 python3 -B reuse/auxiliary.py "$exe" "$out/ids.json"
  python3 -B reuse/verify.py "$which" "$out/probe.json" "$out/ids.json"
done
```

On the affected build, expect 14 of 26 directions to differ in the first group, 5 of 16 in the deletion group and 7 of 16 additional directions. Each group includes its own controls. All three groups should agree with fresh results on the patched build. The execution probes check concrete header and body events. In the last step, `stock` requires the specific wrong outcomes and `shared` requires the corrected ones.

## Cost of edits that succeed on both sides

Use the same two executables without worker overrides and avoid concurrent build jobs. The benchmark includes one declaration, a recursive pair and independent blocks of 3 and 32. It verifies the informational sentinel and absence of errors after every version. It times stdio round trips from sending an edit until the corresponding diagnostics barrier. It excludes process startup and does not measure compiler CPU time in isolation.

```sh
python3 -B reuse/bench.py "$BASE/timing.json.gz" --build base "$LEAN" --build shared "$PATCHED_LEAN"
python3 -B reuse/verify.py timing "$BASE/timing.json.gz"
python3 -B reuse/verify.py timing --by-direction "$BASE/timing.json.gz"
python3 -B reuse/bench.py "$BASE/default.json.gz" --defaults --samples 2 --build base "$LEAN" --build shared "$PATCHED_LEAN"
python3 -B reuse/verify.py timing "$BASE/default.json.gz"
```

The first run sets the server report delay to zero, alternates AB, BA, AB, BA and measures ten changes per case per session after a warm-up edit and undo. The second keeps the default report delay and uses a smaller sample. Observations in the same worker are dependent. Look at direction and block medians before drawing conclusions.

## Two supplementary tools

The [Ruby client](audit/probe.rb) is independent of the Python replay. On a stock December 27 nightly, for example, use the following commands. Its inputs differ from the core replay.

```sh
out=$(mktemp -d)
ruby audit/probe.rb "$BASE/latest/bin/lean" "$out/alias.json.gz" alias
ruby audit/check.rb affected "$out/alias.json.gz"
ruby audit/reject.rb affected "$out/alias.json.gz"
```

[Worker-only builds](build/variants.sh) can shorten experiments. The following command compiles a fresh native worker for each version of one module.

```sh
bash build/variants.sh "$BASE/latest" "$BASE/workers" stock shared
```

These workers are selected through `LEAN_WORKER_PATH` in a client that permits overrides. The watchdog and batch compiler stay at the nightly version. The matched full builds above are preferable for comparing the complete toolchains. Do not substitute worker-only results for a full build.


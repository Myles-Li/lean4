# Reproduction guide

Run Bash from the unpacked review directory on x86-64 Linux. Python programs use the standard library. Use Python 3.10 or later, UTF-8, LF and enabled assertions. Use real binaries with matching libraries. An elan proxy can select a different version.

## Inspect the receipts offline

```sh
sha256sum -c SHA256SUMS
python3 -B validate.py
```

This checks internal consistency. To try the tactic on an unmodified Lean install, copy the **staged** [ArraySlice.lean](evidence/fix/staged/ArraySlice.lean) and [Examples.lean](evidence/fix/Examples.lean) into a fresh directory. Use `lean -j1 -o ArraySlice.olean ArraySlice.lean` followed by `LEAN_PATH=. lean -j1 Examples.lean`. The standalone archive includes a separate driver.

## Obtain the inputs

We used Ubuntu in WSL2, GCC/G++ 11.4.0, system CMake 3.22.1 for libuv and the pinned CMake 3.31.10 wheel for Lean. Install GNU build tools, git, curl, tar, gzip, libzstd.so.1, GMP and development headers, OpenSSL 3 headers, pkg-config, util-linux (taskset), Python and a system CMake. The build scripts fetch public archives over HTTPS and verify SHA-256. The downstream runner checks individual Git blob IDs and records the SHA-256 of each compiled input. To reuse downloads, set `ARCHIVES` to an absolute directory containing the names used by [prepare.sh](build/prepare.sh), [release.sh](build/release.sh) and [batteries.sh](build/batteries.sh). `BOOTSTRAP` may also point to the absolute path of the December 26 nightly archive. No global Lean installation is changed.

```sh
set -euo pipefail
unset LEAN_PATH LEAN_SYSROOT LEAN_WORKER_PATH
export P="$PWD"
W=$(mktemp -d)
export W
export TMPDIR=$W
export B="$W/compiler"
export OUT="$W/results"
mkdir "$OUT"
taskset -pc $$
# Pick four available CPUs. The recorded stage1 builds used 8-11.
export CPUS=8-11 JOBS=4
```

Keep the shell variables for later steps. Choose an executable scratch filesystem outside any Git tree and use a path with no spaces. Set `TMPDIR` before `mktemp` if the default location is mounted `noexec`. Allow about 40 GiB if retaining all toolchains. The December snapshot is an archive of [10a199ed](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e) with no Git metadata. Use the source archive digest, target-file digest and imported module digests to distinguish builds. An identical launcher or empty `--githash` does not identify a library. Binary digests can differ across machines. A [second preparation](evidence/main/prepare-repeat.txt) in fresh scratch matched the extracted Lean source trees, nightly and CMake executable. The rebuilt libuv archive and CaDiCaL artifacts differed in binary digest. All three measurements use the same first set of dependencies. We make no claim of bit-for-bit reproducible compiler builds.

## Rebuild the three mainline libraries

```sh
bash build/prepare.sh "$B" > "$W/prepare.log" 2>&1
bash build/stage1.sh "$B" configure > "$B/stock.log" 2>&1
bash build/snapshot.sh "$B/main" "$B/stock"
bash build/suite.sh "$B" "$B/tests-stock"
bash build/change.sh "$B" suffix > "$B/suffix-run.log" 2>&1
# The original B is expected to fail inside Lean. Require that failure.
if bash build/change.sh "$B" narrow > "$B/narrow-run.log" 2>&1; then
  echo 'Unexpected successful build of the original B' >&2
  exit 1
fi
grep -F 'error: Init/Data/ByteArray/Basic.lean:187:76: unsolved goals' "$B/narrow.log"
python3 -B build/bytecheck.py "$B" > "$OUT/edits.json"
bash build/recover.sh "$B" > "$B/narrow-recover.log" 2>&1
python3 -B build/check_recovery.py "$OUT/edits.json" "$B/narrow"
export STOCK="$B/stock/bin/lean" POST="$B/suffix/bin/lean" PATCHED="$B/narrow/bin/lean"
export NIGHTLY="$B/latest/bin/lean"
```

[stage1.sh](build/stage1.sh) selects the verified December 26 distribution as the previous stage. It uses a Release preset, mimalloc off, an extra `-O1` for generated C, local libuv 1.51.0 and CaDiCaL 3.0.1. The December 26 build is a development control. Mainline claims require the newly built stage1 library. Each snapshot copies bin, include, lib/lean and sources and checks the key copies byte for byte.

[change.sh](build/change.sh) checks pristine source, applies one patch, rebuilds incrementally, verifies a fresh build of `Init.Data.Array.Lemmas`, runs the added test under strict warnings, reruns the fixed selection of CTest cases and reverses the patch in the disposable tree. Run in sequence. A failure deliberately leaves the tree for inspection. The in-place build products after reversal may still correspond to the last patch. Use only the snapshots for later checks. [suite.sh](build/suite.sh) contains the regular expression and excludes both added tests. This covers a subset of Lean CI.

```sh
for v in stock suffix narrow; do
  lean="$B/$v/bin/lean"
  python3 -B build/probes.py "$lean" > "$OUT/$v-tests.json"
  case "$v" in stock) profile=stock ;; suffix) profile=A ;; narrow) profile=B ;; esac
  python3 -B evidence/review/direct.py "$lean" "$profile" > "$OUT/$v-direct.json"
done
(cd evidence/proof
 for lean in "$STOCK" "$POST" "$PATCHED"; do
   python3 -B verify.py "$lean" --export-replay
   python3 -B check_models.py "$lean" --export-replay
 done
 python3 -B check_rules.py "$POST" suffix
 python3 -B check_rules.py "$PATCHED" narrow
 python3 -B check_rules.py "$STOCK" staged
 python3 -B check_bytearray.py "$STOCK" "$POST" "$PATCHED"
 python3 -B verify.py "$NIGHTLY" --kernels
 python3 -B check_models.py "$NIGHTLY")
(cd evidence/fix
 python3 -B staged/compare.py "$STOCK" --scratch "$W")
```

[bytecheck.py](build/bytecheck.py) uses the bootstrap binary and the stage1 import setup from the failed step. It runs the full original ByteArray source on stdin with each combination of enabled rules, then tries a single extra lemma. Check any unexpected digest or diagnostic before proceeding. [recover.sh](build/recover.sh) requires the specific failure, applies only the [ByteArray migration](compat/bytearray.patch) on top of B, verifies a new build of that module and tests the resulting library before undoing both diffs. Every installed `narrow` result uses that migrated library.

[probes.py](build/probes.py) extracts the test bodies from both diffs, recording failures. [direct.py](evidence/review/direct.py) checks the error lines and recompiles successes alone. The [proof notes](evidence/proof/README.md) specify the exact kernel and comparator coverage. Generated failing variants intentionally weaken the theorem or the answer.

## Reproduce the earlier versions separately

```sh
for v in report prbase pr; do bash build/release.sh "$v" "$W/$v"; done
export REPORT="$W/report/bin/lean" BASE="$W/prbase/bin/lean" HEAD="$W/pr/bin/lean"
(cd evidence/proof
 python3 -B verify.py "$REPORT" --module-replay)
(cd evidence/baseline
 python3 -B replay.py --lean "$REPORT" --check nightly-report.json
 python3 -B replay.py --lean "$BASE" --default-only --check prbase.json
 python3 -B replay.py --lean "$HEAD" --default-only --check pr12703.json)
(cd evidence/review
 python3 -B direct.py "$BASE" stock
 python3 -B direct.py "$HEAD" pr)
```

See the [draft comparison](evidence/review/PR.md) for 24 additional probes. The March pair measures the complete draft. Its effect cannot be isolated by comparing March to December.

## Freeze and retest old right sides

```sh
capture () {
  python3 -B compat/legacy.py "$1" "$OUT/$2"
  python3 -B compat/verify.py "$1" "$OUT/$2" "$OUT/$2/forms.json" --optin
}
retest () {
  local exe=$1 dest=$2 base=$3
  shift 3
  python3 -B compat/legacy.py "$exe" "$OUT/$dest" --forms "$OUT/$base/forms.json" "$@"
  python3 -B compat/verify.py "$exe" "$OUT/$dest" "$OUT/$base/forms.json"
}
capture "$BASE" march-orig
retest "$HEAD" march-pr march-orig
capture "$STOCK" stock-forms
retest "$POST" suffix-forms stock-forms
retest "$PATCHED" narrow-forms stock-forms --disable-candidate
python3 -B compat/variants.py "$STOCK" "$OUT/stock-forms"
```

The [capture](compat/legacy.py) uses one hypothesis under an arbitrary predicate. It parses the printed right sides into new equality goals. Every goal must first reprove on its own source version. The [verification](compat/verify.py) matches the exact generated statements, recounts distinct failing lines and re-elaborates all successes with warnings as errors. `--optin` checks both ordinary simp after opening the scope and the new tactic on the same 113 goals. The final command injects local alternatives. Those runs are exploratory.

## Batteries and a client with both imports

```sh
for v in prbase pr; do
  for edit in original name scan migrated; do
    cell="hist-$v-$edit"
    bash build/batteries.sh "$W/$v" historic "$edit" "$W/$cell" "$OUT/$cell"
    cat "$OUT/$cell/status.txt"
  done
done
bash build/client.sh "$W/prbase" "$W/hist-prbase-original" "$W/client-march"
for v in stock suffix narrow latest; do
  for fam in current bump; do
    if [ "$v" = latest ] && [ "$fam" = current ]; then continue; fi
    cell="$fam-$v"
    mkdir -p "$OUT/$cell"
    bash build/identify.sh "$B/$v" > "$OUT/$cell/tool.txt"
    bash build/batteries.sh "$B/$v" "$fam" original "$W/$cell" "$OUT/$cell"
    cat "$OUT/$cell/status.txt"
    client_rc=0
    bash build/client.sh "$B/$v" "$W/$cell" "$W/client-$cell" > "$OUT/$cell/client.log" || client_rc=$?
    if [ "$v" = narrow ]; then
      test "$client_rc" = 1
      grep 'BatteriesClient.lean:13:54: error: unsolved goals' "$OUT/$cell/client.log"
    else
      test "$client_rc" = 0
    fi
    if [ "$fam" = bump ]; then
      bash build/fused.sh "$B/$v" "$W/$cell" "$W/client-$cell" > "$OUT/$cell/fused.log"
    fi
  done
done
```

Use fresh work and log paths. Read **status.txt** for every Lake exit code. The driver continues through intentional negative cells and keeps both streams in each log. It selects the binaries by absolute prefix, ignoring the project's normal toolchain selection. Historical cells target only the two array modules and their dependencies. The current cells also request the `Batteries` library. The [independent migration audit](evidence/history/migration.md) checks the retained historical matrix. Current Batteries pins 4.38.0-rc2, so this part is a cross-version check with the same source on all three compilers.

The [bump branch](evidence/history/december.md) matches the December 26 nightly and carries the same array sources. The `bump` runs also build all test modules with `lake build BatteriesTest`. See [module counts](evidence/history/batteries.md). The nightly control and December master use different compiler builds.

The additional client imports our staged helper alongside Batteries. B's defaults change one proof against a fused extract, even when invoked from a local helper. [fused.sh](build/fused.sh) replaces just that step with an explicit expansion. It retains all four statements. Confirm that the same [edited body](evidence/main/bump-narrow/fused.log) succeeds with each build.

## Try both local tools

```sh
cp compat/DirectSlices.lean compat/TryBoth.lean compat/SliceClient.lean evidence/fix/staged/ArraySlice.lean "$W/"
(cd "$W"
 "$STOCK" -j1 -o ArraySlice.olean ArraySlice.lean
 "$STOCK" -j1 -o DirectSlices.olean DirectSlices.lean
 LEAN_PATH=. "$STOCK" -j1 TryBoth.lean
 LEAN_PATH=. "$STOCK" -j1 -DwarningAsError=true SliceClient.lean)
python3 -B compat/clients.py "$STOCK" "$OUT/stock-forms/legacy.lean" > "$OUT/both.json"
python3 -B compat/clients.py "$STOCK" "$OUT/stock-forms/legacy.lean" \
  --batteries "$W/bump-stock/work/.lake/build/lib/lean" > "$OUT/both-batteries.json"
```

The [Init client](evidence/main/stock-forms/both.json) and [full Batteries client](evidence/main/stock-forms/both-batteries.json) each run with strict warnings. Modules compile separately. All 113 old equalities must recheck before and after both imports, and with each tactic individually. A negative control writes a literal `first | simp_array_slices | simp_via_list` in each proof. With all of Batteries imported, the unreachable-tactic linter rejects the unused second branch 113 times in strict mode. The driver raises the diagnostic count limit to 200 to collect the full set. The proof obligations already close on the first branch. A missing diagnostic or a different exception fails this replay.

The [file-local alternative](compat/SliceClient.lean) uses both tactics in one macro. The two extra driver checks first compile that example and then repeat it with all 113 old proofs using the local macro. They record the exact input hashes. No linter is disabled for the fallback. The old input header already disables unused variable warnings.

## Separate suites

Follow the individual readmes for full commands and interpretation. Use fresh output directories. Keep performance experiments separate from build activity. Use a subshell for section-specific variable names. For example, the proof notes call the two binaries `SUFFIX` and `NARROW`. The import tests use `A` and `B` for the binaries. Set these aliases from `$POST` and `$PATCHED` inside that subshell so that `$B` in the main shell remains a directory.

* [Report, pilot inputs and rule variants](evidence/baseline/README.md)
* [Phase, linter and cycle checks](evidence/normal/README.md)
* [Frozen equations, one-sided probes and negative controls](evidence/generator/README.md)
* [Adversarial scripts and the opt-in module](evidence/fix/README.md)
* [Real code and version exclusions](evidence/downstream/README.md) and [the separate March pair](evidence/downstream/MarchVive.md)
* [Second-pass comparison](evidence/generator/late/README.md) and [a regression on reversed lists](evidence/fix/README.md#a-tradeoff-in-the-second-pass)
* [Growth model, single calls and timed proof batches](evidence/cost/README.md)
* [Independent direct checks](evidence/review/README.md)
* [Prior work and optional source refresh](evidence/history/README.md)

For the downstream commands use `WORK="$W/downstream" MARCH="$BASE" PR="$HEAD"`. Set `LABEL=suffix PATCHED="$POST"` for A and `LABEL=narrow PATCHED="$B/narrow/bin/lean"` for migrated B before each set of comparisons. Restore `PATCHED` to the migrated binary for the cost checks.

Network checks use public GitHub sources. Current metadata and search results may drift. Preserve the pinned inputs when comparing with the recorded runs.

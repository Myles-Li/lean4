# Incremental snapshot checks for Lean #12732

These Linux CLI tests use Lean's experimental `--incr-header-save`, `--incr-save` and `--incr-load` paths. The base tree is Lean [10a199ed](https://github.com/leanprover/lean4/tree/10a199ed5bdc1a997d2c8f9775cda8db49d1159e). Each build creates and consumes its own snapshots. A server-mode run here means the CLI with `Elab.inServer=true`. Independent language-server tests are necessary to establish actual editor behavior.

## Reproduce

Use Python 3.10 or newer and matching Linux Lean installations, including `leanc` for the native probe. Run in the directory containing the scripts. Each builds the provider modules from embedded strings and uses a fresh temporary directory. The native test invokes the compiler shipped alongside the supplied Lean executable.

```sh
export LEAN_NUM_THREADS=2 LEAN_IMPORT_WORKERS=2
BASE=/path/to/basecore/bin/lean
PATCHED=/path/to/finalfix/bin/lean
python3 -B snapshots.py base.json --lean "$BASE" --expect baseline
python3 -B snapshots.py patched.json --lean "$PATCHED" --expect patched
python3 -B setup_snapshots.py setup-base.json --lean "$BASE" --expect baseline
python3 -B setup_snapshots.py setup-patched.json --lean "$PATCHED" --expect patched
python3 -B native_snapshots.py native-base.json --lean "$BASE" --expect baseline
python3 -B native_snapshots.py native-patched.json --lean "$PATCHED" --expect revised
python3 -B hybrid_snapshots.py hybrid-patched.json --lean "$PATCHED"
```

Run the upstream tests in an empty temporary directory. They invoke `lean` by name.

```sh
SOURCE=/path/to/lean4
for compiler in "$BASE" "$PATCHED"
do
  for test in incr_header_positions incr_header_mismatch incr_cli_snapshot
  do
    PATH="$(dirname "$compiler"):$PATH" "$compiler" -j2 --run "$SOURCE/tests/compile/$test.lean" || exit 1
  done
done
```

The archived trial uses `trial.patch` (SHA-256 `7c4e9540215edcb9cf4dc94256441c70fce83e339b1bb7d469fb4f925595b99c`). For that intermediate build use `--expect patched` for all three scripts. The final build uses `lean-12732.patch` (SHA-256 `f822a6d69f35f6f921840863e0d5ee2157970dcb384c3cf2f1577da40970042c`). The two patches are alternatives against the base commit.

### Offline verification

Run `python3 -B snapshot_check.py` beside the archived files. This reads nine JSON files, checks script digests and command lines, and recomputes all 330 fresh/replay comparisons from diagnostics. It identifies six newly lost successes in the trial, checks that no final fresh result changed relative to that trial, and checks final replay agreement. The archived output is `snapshot-crosscheck.json`. The check relies on the integrity of the archive and cannot establish that a particular executable originally emitted a message.

Run `python3 -B supplement_check.py` separately to check the eight mixed-backend controls, twelve matched storage observations and three upstream tests on each of two builds. Its archived report is `supplement-check.json`. It verifies the exact sizes reported here for these particular builds and checks the replay lists. Use `snapshot_sizes.py` to obtain new observations for a different installation.

### Storage and upstream checks

The following scripts record the upstream test results and inspect saved headers with the matching Lean CLI. The size probe generates one trusted snapshot at a time, reads back its serialized `initModIdxs` and deletes the temporary files. It uses interpreted fixtures with identical import edges in both builds. The native outcome matrix separately tests real shared-library execution.

```sh
python3 -B snapshot_sizes.py sizes-base.json --lean "$BASE"
python3 -B snapshot_sizes.py sizes-patched.json --lean "$PATCHED"
python3 -B snapshot_upstream.py upstream-base.json --source "$SOURCE" --lean "$BASE"
python3 -B snapshot_upstream.py upstream-patched.json --source "$SOURCE" --lean "$PATCHED"
```

## Reading the evidence

Each load is compared with a fresh invocation on the target source, settings and build. A match requires identical JSON diagnostics including source positions and the same exit status. A deliberate diagnostic can be a match. The scripts separately check fresh outcomes against explicit expectations. The output JSON records each input, invocation and diagnostic. Executable hashes identify the launcher file only. Dynamically linked libraries can differ even with identical launchers.

| Probe | What varies | Base matches | Trial matches | Patched matches |
| --- | --- | ---: | ---: | ---: |
| `snapshots.py` | Source header, offsets and CLI server mode | 29/38 | 38/38 | 38/38 |
| `setup_snapshots.py` | Setup overrides with a constant source header | 14/40 | 40/40 | 40/40 |
| `native_snapshots.py` | Native entries in one generated shared library | 26/32 | 20/32 | 32/32 |

In the first probe, 30 loads keep the previous mode and 8 switch it. The base compiler agrees with fresh diagnostics on 24/30 and 5/8 respectively. A provider can be hidden behind a private import, directly imported, reached by a meta import or removed. A prefix marker records whether an unchanged `#eval` actually ran. Full snapshots with an identical header and mode must reuse the prefix. Moved headers must yield the new line numbers.

The second probe keeps `import Bridge` in the source. It changes effective imports, the module-system flag or the merged `Elab.inServer` option via `--setup`. One setup explicitly overrides the command line. Another gives a list equivalent to the source header. The probe also checks the corresponding identifier. The base build exhibits expected command reuse on 27/40 loads. This check is separate from the comparison of diagnostics.

The native probe compiles six modules into one library and passes the same `--load-dynlib` flag to fresh, saving and loading processes. It sets only the ordinary runtime option. For each of eight headers, each mode contributes one header-only and one full replay. The JSON includes selected generated C calls. `--expect patched` reports native discrepancies for inspection. `--expect revised` also fails the script on a discrepancy.

### Mixed native and interpreted modules

An earlier implementation of the new C++ predicate returned a boxed IO result. The generated Lean caller expected a raw `uint8_t`. We discarded the affected candidate measurements. Both candidate builds reported here use the byte return type on both sides. The earlier exploratory driver runs are also excluded.

The separate `hybrid_snapshots.py` probe puts only `Provider` in the library. The intermediate module remains interpreted even when it has a private meta import. The missing native entry point must leave the ordinary option inaccessible in that case. A top-level `meta import Bridge` still permits it. Each of four headers is tested in batch and server mode, first fresh and then with a header snapshot. All eight controls passed on the final build. These controls are separate from the three matrices.

## Why compatibility is checked before replay

[Frontend.lean](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/Frontend.lean#L340-L364) originally ran the saved environment's initializers before deciding whether to reuse that environment. A later import could see stale registrations or find that a required initializer had already run under the previous mode. Saving a hidden dependency and then exposing it directly can incorrectly leave its meta option hidden after a visibility fix.

The candidate checks header compatibility before running the old initializers. Position-only changes still permit reuse of the imported environment when old header diagnostics are absent. The candidate also checks effective imports, the module-system flag and the merged server option. This check assumes compatible dependency artifacts, plugins and dynamic libraries. It does not fingerprint external state or support arbitrary changes to all options.

The native replay list poses a separate problem. [InitAttr.lean](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Compiler/InitAttr.lean#L255-L282) saves only indices of modules with regular initialization entries. A module with no such entry can still invoke another module's runtime initializer through generated C. `InnerMeta` has a private meta import, `Relay` adds another hop, and `import all Bridge` activates a runtime caller. On the base build all three fresh batch runs accept the option, while both kinds of batch replay reject it. `Marked` adds a local meta initializer to the first case, making the caller eligible for the original replay list.

The trial build resolves the two interpreted matrices but exposes an additional failure in those three native cases. Fresh runs in both modes accept the ordinary option and exit successfully. The original server-mode replays also succeed. The trial server-mode replays now fail for both snapshot kinds. These six new false rejections warrant keeping the native matrix separate. The final change to the replay list records callers with a possible runtime edge into a module absent from the header or loaded only for runtime. It assumes the dependency calls generated by the Lean C backend. The final build fixes all 12 mismatches in this matrix. All fresh outcomes agree with the trial. The two interpreted matrices also retain their command reuse behavior.

## Storage observations

All three upstream tests passed on both the original and the final build. For file size comparisons use installation paths of the same byte length. Absolute paths occur many times in the saved data, so a directory name change alone can produce misleading byte counts. The local checks used equal-length, 40-byte installation prefixes backed by hard links. The `snapshot-sizes-equal-*` records contain twelve cases per build, with one header-only save per case. The sidecar dependency list was the same size for each matched pair.

| Source and mode | Imported modules | Replay entries, base → final | Base bytes | Final bytes | Change |
| --- | ---: | ---: | ---: | ---: | ---: |
| `import Init`, batch | 690 | 1 → 1 | 14,478,237 | 14,478,237 | 0 |
| `import Init`, server | 690 | 1 → 1 | 14,639,837 | 14,639,837 | 0 |
| `import Lean`, batch | 2,407 | 5 → 38 | 26,811,789 | 26,812,925 | +1,136 |
| `import Lean`, server | 2,707 | 14 → 47 | 28,656,421 | 28,657,325 | +904 |

The largest observed increase among the twelve pairs was 1,200 bytes. These differences describe the entire snapshot, including changed compiler data. They cannot be attributed entirely to the replay list. The list gained one caller for each of `InnerMeta`, `Relay` and `import all Bridge`. The count for `Marked` stayed unchanged. Replay entry counts alone give no estimate of wall-clock time.

## Build fingerprints

The SHA-256 hashes below identify the corresponding `lib/lean/libleanshared.so` builds.

| Build | SHA-256 |
| --- | --- |
| Base | `0ea858f8a85c5790e0c4c2dda45369e9c1a756aa56f937fc6e61d3ef22c51045` |
| Trial | `974add51228704d963dd0612a648b123db6b61ed84bc6c7e4c44d2a3d4777c70` |
| Patched | `f0232309883bd80ae9c5738311762ecd7a15aad6e65f1fea0c457c79f9c037b5` |

## Pilot boundary

Two locally linked exploratory drivers used objects from a different nightly build. Each exited on SIGSEGV during one incremental load in an attempted matrix run. The exact failing transitions and cause were not established. Those runs provide no acceptance evidence. The table uses only stage1 CLIs from matched source trees with their own artifacts. The local driver prefix in `snapshot-pilot-failures-portable.json` has been replaced with a placeholder.

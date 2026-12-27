# Lean language server replay for issue 12732

The [original report](https://github.com/leanprover/lean4/issues/12732) by thorimur uses a private intermediate import. The input generator in [lake/cases.py](../lake/cases.py) changes the docstring and description for identification. The `Baz` target still contains just the module header, `import Bar` and `set_option foo true`. The two drivers share the source generator. They build in separate disposable projects and exchange no verdicts at run time.

## What changed in the pinned experiment

Each build used 27 targets in each of two modes on Linux x86-64. The reference for each verdict is the corresponding real Lake build. The last column counts cases where both rejected the file but gave different error summaries.

The candidate rows come from a complete rerun after correcting the native return convention. The SHA-256 of `libleanshared.so` in that run was `f0232309883bd80ae9c5738311762ecd7a15aad6e65f1fea0c457c79f9c037b5`. An earlier candidate also passed this matrix but failed a separate mixed-mode test. The two modes below set precompilation uniformly for the fixture package. They do not test mixed-mode initialization.

| Server build | Mode | Lake accepts | Lake rejects | Server alone accepts | Server alone rejects | Different errors |
|---|---|---:|---:|---:|---:|---:|
| [Baseline](base.json) | IR | 15 | 12 | 5 | 0 | 1 |
| [Baseline](base.json) | Native | 20 | 7 | 0 | 0 | 0 |
| [Candidate](patched.json) | IR | 15 | 12 | 0 | 0 | 0 |
| [Candidate](patched.json) | Native | 20 | 7 | 0 | 0 | 0 |

The five IR examples accepted only by the baseline server were `Baz`, `PrivateLocal`, `HiddenDiamond`, `Repeat` and `PrivateMetaEdge`. For `PrivateBadValue`, the baseline server checked the value against a Boolean option that Lake could not find. The candidate reported the same unknown-option error as Lake in all six cases. All 35 settings or controls accepted by Lake remained successful. Both server builds accepted the native `Baz` example with the project library for `Foo` mapped in the worker.

For each build, all 30 edited states had the same complete diagnostic objects as their corresponding fresh sessions. These states use 15 versions in each mode. The two 15-version sessions used one watchdog and six successive workers each. Header changes restarted the worker while body changes kept it. Across builds, the complete diagnostics matched outside the six affected IR cases. Those six retained all non-error diagnostics. The local stage 1 builds display the same version string. Their distinct `libleanshared.so` hashes appear in the reports. Session durations include host contention and should not be used to infer a speed change.

## Verify the saved evidence

From the package root, run the following with Python 3.10 or newer. This step only reads files in the package. It checks observations without invoking Lean.

```sh
python3 -B server/verify.py --self-test
```

The default check reads matching JSON files from `lake/` and `server/` for the two reported releases, the baseline and the candidate. It also compares baseline and candidate diagnostics outside the expected changes. To check a single saved pair, use the explicit form.

```sh
python3 -B server/verify.py --profile history \
  --server server/rc.json --lake lake/rc.json --self-test
```

The self-test mutates in-memory copies. One mutation changes both an original diagnostic and its summary to make the server reject the legal `Meta` example. Another changes the error category while keeping the rejection. These must fail the cross-check against the build. The scripts do not authenticate the provenance of the JSON.

## Reproduce with a compiler

Use Linux with readable `/proc`, the Python standard library and a complete Lean installation with its matching Lake executable. For native mode, use a working C compiler and linker for that installation. Set `BIN` to its absolute `bin` directory and `OUT` to a writable directory. Each report requires an unused filename. Full runs start one server at a time and set `LEAN_NUM_THREADS=2`.

```sh
python3 -B lake/build.py --bin "$BIN" --out "$OUT/lake.json"
python3 -B server/replay.py --lake-serve --bin "$BIN" --out "$OUT/server.json"
python3 -B server/verify.py --profile base \
  --server "$OUT/server.json" --lake "$OUT/lake.json" --self-test
```

Use `--profile patched` for the candidate. The `base` and `patched` profiles describe the pinned experiment. On a different Lean version the raw observations remain useful even if the profile check fails.

## Six-case replay

Only five files are needed for this replay. Keep `server/lsp.py`, `server/replay.py` and `server/verify.py` beside the sibling directory containing `lake/build.py` and `lake/cases.py`. Choose a separate output directory for each toolchain. This run checks six fresh servers in IR mode and omits edit sequences and native plugins.

```sh
set -- --bin "$BIN" --modes ir --modules Baz Meta Direct PrivateCheck MetaCheck Builtin
python3 -B lake/build.py "$@" --out "$OUT/lake.json"
python3 -B server/replay.py "$@" --lake-serve --no-edits --out "$OUT/server.json"
python3 -B server/verify.py --profile quick-stock \
  --server "$OUT/server.json" --lake "$OUT/lake.json" --self-test
```

Use `--profile quick-patched` in the last command for the candidate. It requires agreement on all six cases, including the unknown-option error in `Baz`. The stock profile requires the server alone to accept `Baz`. The `history` profile is an alias for `quick-stock` used with the two original releases. In the five-file package, always pass both reports and a profile explicitly. Checking the entire archive without filenames requires the saved JSON files.

On Linux x86-64, both [4.29.0-rc2](rc.json) and the [2026-02-25 nightly](feb.json) gave one server-only acceptance in the six cases, `Baz`. Both systems accepted the meta import. Both rejected `#check foo` through either private path. The original reporter used macOS.

The saved reports are from the initial project-aware runs. A separate rerun after narrowing the executable search path and clearing inherited compiler and linker overrides gave identical final diagnostic objects, synchronization replies, terminal progress and input and tool hashes across all 12 cases. Paths were normalized before comparison. That rerun is excluded from the case counts.

Omitting `--lake-serve` invokes a bare `lean --server` for launcher controls. On 4.29.0-rc2 this produced a [fatal import failure](rc-no-project-path.txt) in a clean environment. The first two diagnostic publications were empty. The final error concerns the missing search path and provides no verdict on the option. The normal replay uses [Lake's project environment](https://github.com/leanprover/lean4/blob/83e54b65b65d1d3ce31d99d820a7bd5f3e219295/src/lake/Lake/CLI/Serve.lean#L90-L103).

## How to read a record

- `results` contains one freshly launched Lean watchdog per target and mode. A watchdog starts a worker for the file. The worker runs the normal Lake setup process. Only dependencies were explicitly built by this driver.
- `edits` contains a separate 15-version sequence per mode. After opening `Baz.lean`, the client replaces the unsaved buffer with each indicated target's exact bytes. The URI stays fixed. The verifier compares all final diagnostics to the corresponding fresh run, checks worker continuity for body edits and requires a new worker at each import change. Repeated versions are observations of editing behavior and add no new build cases.
- The client serializes edits and [waits for diagnostics](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Data/Lsp/Extra.lean#L37-L56). Each accepted sample requires the exact URI and version in the final full publication and a completed progress notification. Fatal progress aborts a run. The report preserves the final diagnostic objects, counts for preceding matching publications, and the synchronization result. Paths are normalized after the protocol checks.
- LSP positions in `publishDiagnostics` are zero-based. For comparison to Lake, `errors` selects severity 1 and records a one-based line, zero-based column, and first message line. These fixtures use ASCII at the positions compared. The verifier also checks the multiline type details and successful output from `#check` and `#eval`. Timing in `sessions` includes launcher startup, synchronization, process observation and shutdown.
- Each worker observation compares its executable and mapped Lean shared library with the selected installation using filesystem identity. The top-level report hashes those files and the Lake executable and library. In native mode `Foo` must appear among mapped project libraries for every dependent case. In IR mode no project shared object should be mapped. The compiler itself has native code in both modes.
- A match across the selected fixtures cannot establish general equivalence of initialization order, user-defined registration side effects or all possible server configurations. This is a protocol replay through Lean's real server. No graphical editor extension is involved.

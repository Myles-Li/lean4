# Independent review of the two historical Linux runs

The [reported versions](https://github.com/leanprover/lean4/issues/12732) each reproduce **one difference in six consumer texts**. The [release candidate build](../lake/rc.json) and [server](../server/rc.json) are from `83e54b65b65d`. The [February nightly build](../lake/feb.json) and [server](../server/feb.json) are from `87ec768a509c`. All four reports specify Linux x86-64 and the same project with precompilation off. The two runs repeat the same six texts. The original reporter used macOS.

| Consumer | Command after the import | Lake | Fresh server |
| --- | --- | --- | --- |
| Baz, ordinary indirect | `set_option foo true` | Unknown option at 4:0 | No diagnostics |
| Meta, meta indirect | `set_option foo true` | Success | No diagnostics |
| Direct | `set_option foo true` | Success | No diagnostics |
| PrivateCheck, ordinary indirect | `#check foo` | Unknown identifier at 4:7 | Same error, range covers `foo` |
| MetaCheck, meta indirect | `#check foo` | Unknown identifier at 4:7 | Same error, range covers `foo` |
| Builtin, ordinary indirect | `set_option pp.universes true` followed by `#eval 3 + 2` | Success, prints 5 | Prints 5 |

Lines are one-based, columns zero-based. Each fresh check used `lake serve`. The [failed bare-server launch](../server/rc-no-project-path.txt) could not resolve a module. It supplies no option verdict and is excluded. Neither indirect case lists Foo in the saved subset of Lake setup inputs. Those entries cannot establish which initializers executed. The later module probes address that question separately.

## How this was checked

Run `python3 -B review/check_historical.py` from the research directory. The [reader](check_historical.py) imports neither driver. It reconstructs the six consumer texts, the six dependency inputs and the full Lake configuration in memory and compares their hashes with the reports. It reads the target and outcome from build stdout and the exact message, severity and source range from the final versioned diagnostic publication. It checks the process ledger, completed progress, synchronization reply and absence of mapped project libraries. The checks passed on 12 pairs. It rejected seven altered records in memory, including a duplicate historical version and a simultaneous library substitution in both halves of one pair.

Both releases have identical launcher hashes for `bin/lean` and `bin/lake`. Their respective SHA-256 prefixes for `libleanshared.so` are `ec630255ff70` and `da0931c23f57`, and for `libLake_shared.so` they are `e7e23ab794e0` and `c149d0ba4848`. The reader pins the full hashes from these records to detect accidental reuse. The recorded version strings and library identities distinguish the two runs. This check does not authenticate upstream binaries independently.

I also ran the project's paired checker below. It returned one server-only acceptance, zero server-only rejections and zero different error kinds in each run. It rejected 13 altered reports per version.

```sh
for name in rc feb
do
  python3 -B server/verify.py --profile history --self-test \
    --server "server/$name.json" --lake "lake/$name.json"
done
```

To replay the six cases with a separately installed historical Linux toolchain, set `BIN` to the absolute directory containing its `lean` and `lake` executables. Use Bash, Linux process information under `/proc` and Python 3.10 or later.

```sh
set -euo pipefail
out=$(mktemp -d)
args=(--bin "$BIN" --modes ir --modules Baz Meta Direct PrivateCheck MetaCheck Builtin)
python3 -B lake/build.py "${args[@]}" --out "$out/build.json"
python3 -B server/replay.py "${args[@]}" --lake-serve --no-edits --out "$out/server.json"
python3 -B server/verify.py --profile history --self-test \
  --server "$out/server.json" --lake "$out/build.json"
```

The generated fixtures use distinct module names and distinctive documentation strings. The historical runs check diagnostics, including separate name-resolution failures. They do not test native loading, completion, hover, editing or the proposed change. Codex reviewed these archived reports offline without a new historical Lean run or human review. The [original source replay](original.md) checks the reporter's verbatim example on the two later source builds.

## Cross-checks on the nightly window and import order

Run `python3 -B review/count_pairs.py` from the research directory. The [reader](count_pairs.py) derives the following counts directly from recorded build messages and LSP diagnostics. It imports neither test driver. Message comparisons use the first line of each error and its start position for the October runs. The separate order reports store the build messages without positions.

The [two October 2025 nightlies](../history/window.md) use identical consumer files and package configuration, including `experimental.module = true`. The three shared dependencies and all six consumer texts above match those in the October run by SHA-256. The historical runs use a different Lake configuration. On October 15 the two frontends both accepted five files and both rejected five. On October 16 they both accepted six, both rejected three and gave different answers on one. Comparing each fixed file and frontend across the two nightlies gives **3 changes in 20 outcomes**. Only the server began accepting `Baz`. Both began accepting `Meta`. The window alone cannot identify a single commit or prove when the problem first appeared.

In the [order controls](../imports/README.md), all three versions tested before the source build gave the same breakdown for the six cases. Each worker saw a different module sequence from its corresponding build in four cases. The relative order of `Watcher` and `Witness` changed in three of them. In `LateOnly` only the worker rejected the file. In `EarlyOnly` only Lake rejected it. For `HiddenFirst` they rejected different keys. In `WatcherFirst` the observed sequence changed but both rejected the same key. Thus the difference counts per version are **2/6 for acceptance** and **3/6 for error messages**. The trace gives the final module sequence, while the initializer's conditional registration provides a separate observation of ordering. The two report-era versions use a constant lookup in place of the December 2026 nightly's `hasData` probe.

## Separate inspection of the initial nightly tests

The first version of the offline UI checker accepted five altered reports in memory. Removing worker identity, dropping the source list, changing a completion detail, adding an unexpected error, and substituting unrelated hover text could all evade that checker. The original records showed none of these defects. After the [checker](../options/check_reports.py) was strengthened, an independent repeat rejected all five mutations against each of the two nightly reports. The extended self-test rejected 22 variants. The original interpreted report had eight diagnostic differences among 45 settings and seven differences among 40 file and key pairs for completion. The corresponding native counts were zero. Every UI file intentionally contains malformed option prefixes. These are row counts, not counts of successful files.

The [additional controls](../controls/nightly-ir.json) also show errors in the other direction. Two import orders, `Collision` and `Reverse`, build and read 23 from the visible registration. Both fresh workers report a duplicate before elaboration. The [native controls](../controls/nightly-native.json) instead show duplicate registration on both paths. The [first experimental worker](../controls/rejected/v1-ir.json) reached the desired result for these collisions but lost a late lookup during interactive evaluation and left inherited tracing enabled. Counting only which commands failed would miss the changed failure reason of `Late`. None of these extra controls enters the historical denominator.

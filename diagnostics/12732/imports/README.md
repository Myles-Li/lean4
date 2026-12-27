# Which option initializers actually ran?

The [original report by thorimur](https://github.com/leanprover/lean4/issues/12732) shows a false acceptance in the editor. These probes separate four observations for a provider module called `Witness`.

1. Does the environment contain the provider, its declaration data and its option constants?
2. Did compile-time and runtime initializers run in the process handling this file?
3. Which keys can a direct call to `Lean.getOptionDecls` read?
4. Which keys does `set_option` accept?

The answers depend on both the import graph and the way Lake loads compiled code. The comparison for each editor file uses the matching build with the **same Lake configuration**. This tests consistency. A language policy for arbitrary initializer effects would be a separate question.

## Measurements

The [original matrix](base.json) records **42 of 100 file pairs** with at least one disagreement. Counting both settings in each file gives **57 of 200** accepted only by the original editor. This matrix uses fixed, distinct keys. It is designed to distinguish mechanisms and supplies no estimate of frequency in existing projects.

| Loading mode | Both accept | Both reject | Editor alone accepts | Lake alone accepts | Files with a difference |
| --- | ---: | ---: | ---: | ---: | ---: |
| Interpreted | 27 | 2 | 21 | 0 | 15 / 25 |
| Module plugins | 48 | 2 | 0 | 0 | 0 / 25 |
| Shared provider library | 33 | 2 | 15 | 0 | 12 / 25 |
| Native provider and interpreted bridges | 27 | 2 | 21 | 0 | 15 / 25 |
| Total | 135 | 8 | 57 | 0 | 42 / 100 |

The [revised candidate](patched.json) agrees with Lake on **200 of 200 settings** in the matrix. It retains all 135 accepted settings and rejects all 65 that Lake rejects. The 100 build exit codes and recorded build diagnostics are unchanged. The server still executes both marker phases and reports both keys via the runtime API in all 96 files with a path to the provider. The candidate restricts which keys the command may use.

In the original matrix the 42 pairs that differ on at least one key also differ on file success. The [discarded candidate](abi.md) shows why these two counts can differ. The [separate order test](base-order.json) also finds a case accepted only by Lake. Its keys depend on earlier registrations. The revised candidate leaves this discrepancy in place. See the last section for details.

### Identifying the builds

The matrix and order JSON files record Lean versions. Both stage1 builds print the same version. The matrix hashes identify generated inputs. Neither experiment recorded a shared-library hash in its own reports. The two order reports are byte-identical, so they show the counterexample but cannot independently establish which binary produced each copy. The [main 54-pair comparison](../README.md) has separate [library hashes](../Costs.md). For a new run, record the SHA-256 of `$(lean --print-prefix)/lib/lean/libleanshared.so` after each toolchain switch.

## Reproduce on Linux

Use Python 3.10 or later and matching `lake`, `lean` and a working C toolchain on `PATH`. Run from this directory in a clean Lean environment. Set `TMPDIR` to a writable scratch directory if needed. Each mode creates and releases an isolated temporary Lake package. Only the output JSON persists. The scripts use the Python standard library.

```sh
# Short sample
python3 -B probe.py sample.json --mode shared --cases PrivatePath PrivateMeta DeepNative DeepMetaStop Direct

# Unmodified Lean
python3 -B probe.py original.json
python3 -B verify.py original.json
python3 -B order.py original-order.json

# After switching PATH to the experimental build
python3 -B probe.py trial.json
python3 -B verify.py original.json trial.json --raw
python3 -B order.py trial-order.json
```

The full matrix uses 25 files in each of four modes. It performs 100 `lake build <target>` runs and opens each of the same 100 files in a new `lake env lean --server` process. Each file tests two keys that share import state. The 200 option comparisons therefore represent **100 file pairs**. The import-order experiment uses six separate files outside this matrix.

`verify.py` checks the full matrix against a separately specified table. It checks SHA-256 digests of generated inputs, backend indicators, setup basenames, diagnostic text and source lines, the build exit code and a final `#check Nat` on both sides. A short sample does not satisfy this checker. With a second complete JSON file it also checks for changes in build diagnostics and setup. The `--raw` switch describes a candidate that retains editor-only keys in the runtime API while filtering command access. Without this switch the checker expects the registry itself to match the build. Both checks expect the server to keep executing its extra initializers.

Run `python3 -B verify.py base.json --negative-controls base-order.json` to exercise six deliberate mutations. They remove a row, drop a diagnostic, disable a marker, change an outcome, replace a library configuration and alter an import. The checker must reject all six.

Use `python3 -B verify.py base.json patched.json --raw` for an offline comparison of the two saved matrices. Both local builds report Lean 4.39.0-pre. Their [library identifiers](abi.md) distinguish the binaries.

## Four loading modes

| Mode | Library arrangement | Positive check |
| --- | --- | --- |
| `ir` | One library. No precompilation. | Loaded `Witness` enters `Lean.interpretedModInits`. |
| `native` | One library. Package-level `precompileModules = true`. | The consumer's setup lists a `Witness` plugin whenever it depends on that provider. |
| `shared` | The provider and bridges belong to a separate multi-root library with `precompileLibrary = true`. | Setup lists the provider library in `dynlibs`. The interpreter did not claim the loaded provider. |
| `hybrid` | Only `Witness` and an empty second root belong to that external library. The bridges are in the consumer's interpreted library. | Setup still lists the provider in `dynlibs`. In `Transitive` both bridges enter `interpretedModInits`. |

The second root prevents Lake treating the provider library as a single-root plugin. The same-library mode takes a different path. See [library plugin detection](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/Config/LeanLib.lean#L90-L94), [library selection](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/Build/Module.lean#L157-L176), [module plugin construction](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/Build/Module.lean#L1727-L1733) and [the separation in the build setup](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/Build/Module.lean#L225-L247). The JSON records the configurations and the basenames of the build setup's plugins and dynamic libraries.

## Reading a trace

`Witness` contains a public `meta register_option witnessMeta` and a public `register_option witnessRuntime`. Two additional initializers, one of each phase, write separate tiny marker files named with the current process ID. The consumer reads those markers in `run_cmd`. This distinguishes the worker's effects from a prerequisite built in another process. It establishes that a marker ran in each indicated phase. The option registry and the actual commands supply independent readings for the two registrations.

Each pair in `ran`, `registry`, `constants` and `accepted` gives the meta value first, then the ordinary value. `data` describes `Witness` as absent from the module table or gives `hasData/irPhases`. The `interpreted` field records membership in `interpretedModInits` for that provider. A false value alone cannot distinguish a native module from an absent module. `chain` gives the backends of `InnerMeta` and `Chain` in that order, with `I` for interpreter, `N` for present without an interpreter entry, and `-` for absent. `control` reports the independent `chainControl` option. The `Transitive` case sets that option too.

The language-server client waits for [`textDocument/waitForDiagnostics`](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Server/FileWorker/RequestHandling.lean#L627-L643). It retains the final diagnostics for the opened URI and version 1, including incremental additions, and checks severity 1 for errors. The experiments use fresh files. They do not test document reuse, editing, or a GUI.

## Why the cases differ

These source references use [Lean 10a199ed](https://github.com/leanprover/lean4/tree/10a199ed5bdc1a997d2c8f9775cda8db49d1159e).

* [Header processing](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/Import.lean#L142-L164) selects a loading level. [Import traversal](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Environment.lean#L2623-L2713) tracks module data and transitive IR separately. The server loads extra IR even when the import contributes no declarations. Combining an ordinary and a meta import of `Bridge` can thus leave `Witness` at `false/comptime` in the build and `false/all` in the server. The registration can be usable in both.
* [Initializer dispatch](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Compiler/InitAttr.lean#L183-L253) uses the server flag when deciding whether to initialize runtime code. For direct interpreted imports the build can run a meta initializer while omitting an ordinary one from the same module. [Option registration](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Data/Options.lean#L222-L257) expands to initialization, and [command elaboration](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/SetOption.lean#L58-L70) consults the [process-wide registry](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Data/Options.lean#L115-L131).
* [Plugins run before import traversal](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Environment.lean#L3005-L3015). Loading a [dynamic library and running a plugin](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/LoadDynlib.lean#L61-L116) have different effects. A `Witness` plugin can have already registered both options before the build skips that module.
* [Generated native initializers](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Compiler/LCNF/EmitC.lean#L1065-L1139) can call other initializers. In `PrivateMeta`, the consumer imports `InnerMeta`, whose private `meta import Witness` makes its compile-time initializer call the runtime initializer of `Witness`. In `DeepNative`, `Relay` privately meta-imports `Bridge`, which imports `Witness` normally. This adds a second runtime call. See `native_call.shared` for the generated C calls. In `ImportAll`, `import all Bridge` lets the runtime initializer of `Bridge` follow its ordinary import of `Witness`.
* `DeepMetaStop` is the negative control for `DeepNative`. `RelayStop` privately meta-imports `InnerMeta`, which privately meta-imports `Witness`. The generated code calls the runtime entry point of `InnerMeta`. Its meta edge to `Witness` belongs to its compile-time entry point, so this path stops there.
* In `Transitive`, `Chain` publicly imports `InnerMeta`. In hybrid mode this gives `Chain` a direct dependency already marked non-native, meeting the condition in `hasNonNativeImport` outside stage 0. Both bridges are interpreted and the control option remains available. The probe observes the resulting backend. It does not count avoided symbol lookups.

## A reverse error from first-visit order

`order.py` is a separate, deliberately order-sensitive example. `Watcher` uses `meta initialize` to look up the key `order12732` from `Witness`. If it is present, it registers `early12732`. Otherwise it registers `late12732`. The consumer imports `Bridge`, then `Watcher`, then `Witness`. `Bridge` itself privately imports `Witness`.

Both environments finish with `Witness` at `true/runtime`. A fresh build first sees `Witness` after `Watcher`. The server reaches it through `Bridge` before `Watcher`. The [post-order insertion and later flag updates](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Environment.lean#L2674-L2713) preserve that difference in the final module sequence. The probes print the sequence restricted to those three modules.

In the original `LateOnly` file, Lake accepts the setting and the editor rejects it. Changing just that key to `early12732` gives the opposite outcome. Putting `Watcher` first, putting `Witness` first or omitting `Bridge` provides three agreement controls. The two-key file checks both diagnostics together. This example has no duplicate registration. It exercises a custom initializer that observes the registration order of unrelated imports. An ordinary static `register_option` does not make that observation.

The [original](base-order.json) and [revised](patched-order.json) order reports compare byte-for-byte equal. Three of the six files disagree on the error set. Two of those three disagree on file success. In the third file each side rejects a different key. The candidate changes how a registration is classified. It keeps the server's order when running eligible initializers. This is a remaining limitation of the patch.

The same two directions appear on Linux in [4.29.0-rc2](rc-order.json), [nightly-2026-02-25](feb-order.json) and [nightly-2026-12-26](nightly-order.json). For either reported version use `python3 -B order.py old-order.json --legacy`. That variant measures the final visibility of the constant because the old `EffectiveImport` lacks `hasData`. No old version is credited with a measurement of that field. By default the order checker expects this discrepancy to remain. Use `--repaired` only when testing a proposal that also changes initializer order.

For an offline check, append `--verify-only` to any order command with the saved JSON as its argument. For example, run `python3 -B order.py rc-order.json --legacy --verify-only`.

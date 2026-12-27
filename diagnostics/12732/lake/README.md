# Replaying Lake's side of Lean 4 issue 12732

In [thorimur's example](https://github.com/leanprover/lean4/issues/12732), `Foo` registers a Boolean option, `Bar` imports `Foo` privately and `Baz` imports `Bar`. The option name is `foo`. The three files here keep that structure and give the documentation and fallback description distinct markers. Nothing depends on Mathlib.

## Minimum check

Use Linux, Python 3.10 or later and a real Lean installation containing both `bin/lean` and `bin/lake`. Run these commands from this directory with `BIN` set to that installation's absolute `bin` directory. The scripts use Python's standard library and create disposable Lake packages under `TMPDIR`. Choose new output names.

```sh
python3 -B build.py --bin "$BIN" --out quick.json --modes ir \
  --modules Baz Meta Direct PrivateCheck MetaCheck Builtin
```

The driver makes one dependency build and six separate target builds. It expects `lake build Baz` to fail with `Unknown option` on line 4, and `Meta` and `Direct` to succeed. The two `#check foo` probes must both fail with `Unknown identifier`. The built-in check must print 5. A zero exit from the driver means it observed the expected mix of successes and failures. The JSON contains the target commands, exit codes, merged output with local paths replaced, source hashes and selected fields from each Lake setup.

To inspect sources by hand, run `python3 -B cases.py DIR` for the default package or `python3 -B cases.py OTHER_DIR --mode native` for the precompiled variant. Use new directories. With the intended toolchain first on `PATH`, enter either directory and try `lake build Baz` and `lake build Meta`. Each command compiles the named module, including its imports as needed. The harness and the [server driver](../server/replay.py) use the same inputs in separate package directories.

## Full check and controls

```sh
python3 -B preflight.py --bin "$BIN" --out local-preflight.json
python3 -B build.py --bin "$BIN" --out local-build.json
python3 -B plugins.py --bin "$BIN" --out local-plugins.json
```

The full checks target the tested Linux x86-64 4.39 builds. `ir` sets `precompileModules = false`. `native` enables module precompilation in the same library. The names describe this package's modules. Both modes use native Lean and Lake executables. The native checks require a working compiler, linker and the dependencies of the selected Lean build.

* `preflight.py` checks the discovered sysroot, Linux loader resolutions with `ldd`, the actual compiler and linker commands for `lake -v build Baz`, and the linker response files. It records hashes of the selected binaries and external libraries. It is specific to these builds. The local stage 1 configuration embeds an absolute path to the build's libuv archive. Keep that dependency in place when using a copied toolchain. A tarball build can have a blank Git hash, so also check the build record.
* `build.py` tests the 27 targets in [cases.py](cases.py) in both modes. Each target has a separate source file and a separate Lake invocation. Within a mode the immutable dependencies and their build products are shared. The driver checks exit codes, target names, error locations and first lines, full type mismatch details and selected informational messages. The JSON preserves the output for the remaining details. The reported seconds include process launch, under shared machine load. Use the separate performance experiment for timing.
* `plugins.py` makes four native builds and then runs 16 fresh `lean --setup` processes. These are diagnostic interventions and are counted separately from the matrix. It reuses each generated setup with progressively shorter prefixes of the plugin list, leaving the rest of that setup fixed. It checks the hashes of the project files before and after all 16 invocations. Only the scratch setup file may change. Each process reads the same source for its module with no editor and no output file options. Setup hashes include absolute paths and are only comparable **within one run for the same module**.

The default matcher encodes the observed build behavior on these inputs. The tests would need review if upstream intentionally changes the import or initialization rules.

## Saved evidence

The original issue reports macOS. [rc.json](rc.json) and [feb.json](feb.json) repeat the six checks above on Linux x86-64 with Lean 4.29.0-rc2 (`83e54b65`) and nightly-2026-02-25 (`87ec768a`). Both give the outcomes listed above. The setup's `importArts` contains pre-resolved paths. In these two releases the `Meta` setup lists only `Bar` among local imports even though setting the option succeeds. This field alone cannot determine the final environment.

The 2026-12-26 nightly (`7ce91483`) was checked in two disjoint batches of [12 targets](nightly-smoke.json) and [15 targets](nightly-controls.json) per mode. Together they cover every target in [cases.py](cases.py). The IR configuration accepts 15 of 27 and native accepts 20 of 27. Five commands switch from unknown option to success, in `Baz`, `PrivateLocal`, `Repeat`, `HiddenDiamond` and `PrivateMetaEdge`. A sixth module, `PrivateBadValue`, is rejected under both configurations. The error changes from unknown option to a type mismatch. This is a deliberately selected test set.

In the [nightly plugin replay](plugins-nightly.json) the `Baz` setup lists only `Bar` in local `importArts`. With the Lake plugin alone, the setting fails. Adding just the `Foo` plugin suffices to change the result. Lean's [plugin loader](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/LoadDynlib.lean#L72-L111) invokes an initializer. These tests do not require, or test, loading a `Bar` plugin in isolation from its dependencies.

| Module | No plugins or Lake only | Lake + Foo, with or without Bar |
| --- | --- | --- |
| Baz | Unknown option | Success |
| PrivateBadValue | Unknown option | Wrong type |
| PrivateCheck | Unknown identifier | Unknown identifier |
| Meta | Success | Success |

To recheck these stored records without Lean, run `python3 -B check_reports.py --suite history nightly --self-test`. The nine negative checks modify in-memory copies of the data. They cover an extra error from another file, a changed exit, truncated type detail, a missing plugin, an erroneous rejection, a stale receipt, reordered targets and two changes to the plugin intervention records.

## A one-line change with identical library bytes

In [the stock stage 1 run](single-base.json), a library named `Provider` has a single root, `Foo`, with `precompileLibrary = true`. A second library contains `Bar` and the consumers. Run [single_root.py](single_root.py) to compare two fresh packages. Only one line of the package configuration changes.

| Provider `libName` | Provider's entry in the build setup | Build of Baz | Stock editor on Baz |
| --- | --- | --- | --- |
| `repro12732_Foo` | `plugins` | Succeeds | Accepts |
| `repro12732_Alternate` | `dynlibs` | Unknown option | Accepts |

Both libraries have SHA-256 `7bc7ca8b3bc1cfb281a87c66eee01b4c22d8839ef99a400398403e32fee4d360` in this stock run. Both export `initialize_repro12732_Foo`. Both appear in the editor worker's mapped libraries. The [single-root rule](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/Config/LeanLib.lean#L90-L94) checks the library name against the module initialization stem. [Lake uses this classification](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/Build/Module.lean#L238-L244) when constructing the setup. The [two loading paths](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/LoadDynlib.lean#L61-L116) differ in whether they invoke the plugin entry point.

There are eight build/editor pairs in this additional experiment, four per name. Only the `dynlibs` group produces a difference. `Baz` changes acceptance, `PrivateBadValue` changes the error category, `PrivateCheck` always reports an unknown identifier and `Meta` always succeeds. The script uses the [shared Linux LSP client](../server/lsp.py), `nm`, and separate `lake serve` processes. It requires the two builds of the provider to have identical hashes on the given system. In a toolchain with nondeterministic native output, inspect the saved report before drawing that conclusion.

```sh
python3 -B single_root.py --profile base --bin "$BIN" --out local-single.json
python3 -B single_root.py --profile base --out single-base.json
```

The second command checks the stored record. It does not start Lean. The single-root experiment is separate from the 54-case matrix and the 16 setup interventions. Use `--profile patched` for the candidate.

## Stock and patched stage 1

The [stock build](base.json) and [patched build](patched.json) give identical target error locations and first lines, exits and setup summaries in all 54 cases. Both accept 15 of the 27 IR cases and 20 of the 27 native cases. The [stock plugin replay](plugins-base.json) and [patched plugin replay](plugins-patched.json) give the outcomes in the table above for all 16 interventions. The [stock preflight](preflight-base.json) and [patched preflight](preflight-patched.json) resolve the selected Lean and Lake libraries, show different Lean shared runtime hashes, and use GCC 11.4.0 with matching libuv, libssl and libcrypto hashes. The candidate reports here use the corrected shared runtime with SHA-256 beginning `f0232309883b`.

In [the patched single-root run](single-patched.json), both provider files again have the same SHA-256 as the stock provider. The two stock discrepancies among eight build/editor pairs fall to zero. In particular, `Baz` still succeeds with the plugin and now receives an unknown-option diagnostic in the editor with the ordinary dynamic library. No Lake decision changes. The comparison is limited to these configurations on Linux.

### Minimal mixed-library regression

[hybrid.py](hybrid.py) reduces the `PrivateMeta` case from the [loading experiments](../imports/README.md) to four files. The single-root provider registers one ordinary Boolean option. Its shared library is loaded as a dynamic library. The interpreted `Bridge` privately uses `meta import Provider`. Two consumers differ by one modifier.

| Consumer | Import | Lake | Stock editor | Corrected editor |
| --- | --- | --- | --- | --- |
| PrivateMeta | `import Bridge` | Unknown option at line 3 | Accepts | Unknown option at line 3 |
| Allowed | `meta import Bridge` | Succeeds | Accepts | Accepts |

Both runs check physical loading of `libAlternate.so` in each worker and the absence of a bridge initializer from its exported symbols. The [stock](hybrid-base.json) and [corrected](hybrid-patched.json) runs give two additional pairs each. A [discarded candidate](../imports/abi.md) had a C++ return type mismatch when probing native initializers. The larger matrix caught it. This reduced regression checks the behavior that failed there. It has only been run against stock Lean and the corrected candidate.

```sh
python3 -B hybrid.py --profile base --bin "$BASE_BIN" --out local-hybrid-base.json
python3 -B hybrid.py --profile patched --bin "$PATCHED_BIN" --out local-hybrid-patched.json
```

Run `python3 -B check_reports.py --single --self-test` to recheck all saved evidence in this directory. Use the [server verifier](../server/verify.py) for the separately recorded 54 paired cases and edit sequences.

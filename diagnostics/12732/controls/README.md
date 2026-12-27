# Option registration controls for Lean 4 issue 12732

An editor can also **reject a successful build**. Two modules put a Boolean
and a natural number under the same option key. Their Lean declarations live
in different namespaces. One module is reachable only through a private
import. In interpreted mode Lake accepts the visible natural number and the
test reads back 23. A fresh stock editor reports a duplicate during import,
before it elaborates the setting. Exchanging the order of the imports leaves
the result unchanged.

These controls extend [thorimur's report](https://github.com/leanprover/lean4/issues/12732).
The runtime evaluation check is related to the [upstream private initialization test](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/pkg/module/Module/ImportedPrivateImported.lean).
The checks exercise compiler behavior. They contain no mathematical proofs.

## What changed in the integrated build

Run `python3 -B compare.py` here to check the stored `base-*.json` and
`patched-*.json` pairs offline. Each compiler ran **25 cases in each of
two modes**. The same 50 source and mode combinations ran through each
compiler's own Lake and language worker, with no worker override.

| Observation | Unmodified | Candidate |
| --- | ---: | ---: |
| Interpreted option or trace cases rejected only by Lake | 2/21 | 0/21 |
| Interpreted option or trace cases rejected only by the editor | 7/21 | 0/21 |
| Native option or trace cases with mismatched acceptance | 0/21 | 0/21 |
| Successful interactive evaluations across both modes | 8/8 | 8/8 |

All 50 Lake consumer message lists and exit codes were preserved. Exactly
9 of 50 editor diagnostic arrays changed. All nine changes corrected
acceptance in interpreted mode. The other 41 arrays were identical,
including the 25 native runs. This suite counts two module orders and
different registration methods separately. These targeted cases do not
estimate the frequency of this issue in real packages.

The correction is specific to configurable options. The raw
`Lean.getOptionDecls` query and the inherited trace flag in Trace still
report a child in the interpreted editor that Lake does not see. The
editor also continues to run Eval and Late under ordinary imports where
the batch compiler requires a meta import.

Both local builds identify themselves as Lean 4.39.0-pre. The SHA-256
digests of `libleanshared.so` distinguish the tested binaries.

| Build | Runtime digest |
| --- | --- |
| Unmodified | `0ea858f8a85c5790e0c4c2dda45369e9c1a756aa56f937fc6e61d3ef22c51045` |
| Candidate | `f0232309883bd80ae9c5738311762ecd7a15aad6e65f1fea0c457c79f9c037b5` |

The six driver calls took about 165 seconds for the unmodified compiler
and 178 seconds for the corrected candidate on a shared machine. Each suite ran once per build,
so these figures only estimate replay cost.

## Replay

Use Linux, Python 3.10 or newer and a matching Lean and Lake on `PATH`.
The precompiled cases require a working C compiler and linker for Lean.
Run from this directory. Set `TMPDIR` to a writable location with enough
space for a small temporary Lake package. Every invocation creates a fresh
package there and removes it on exit. Use new output names.

```sh
unset LEAN_PATH LEAN_WORKER_PATH LEAN_SYSROOT
python3 -B controls.py local-ir.json
python3 -B controls.py local-native.json --native
python3 -B same_key.py local-key-ir.json
python3 -B same_key.py local-key-native.json --native
python3 -B cross_key.py local-cross-ir.json
python3 -B cross_key.py local-cross-native.json --native
python3 -B check.py local-ir.json local-native.json
python3 -B check_key.py local-key-ir.json local-key-native.json
python3 -B check_key.py --cross local-cross-ir.json local-cross-native.json
```

Check the stored nightly evidence without installing Lean by replacing
`local-` with `nightly-` in the last three commands. The local run used Linux
x86-64, two logical CPUs and `LEAN_NUM_THREADS=2`. Each consumer has a
separate `lake build` and fresh `lake serve`. The client takes the last
full publication matching the file URI and version 1 when
`textDocument/waitForDiagnostics` returns, before closing the file. A final
`#eval 19003` marks processing through the end of the file. A duplicate key
instead produces a fatal import diagnostic and file progress kind 2.
The scripts check the diagnostic locations and messages, intended successes,
Lake exit codes, final progress and worker mappings in `/proc`. The main
matrix also records the libraries in Lake's setup file. A fatal import can
interrupt library loading. The evidence uses `<pkg>` and `<toolchain>` for
machine-specific paths.

## Unmodified compilers

The stored `nightly-*.json` runs used [7ce9148](https://github.com/leanprover/lean4/commit/7ce91483473c10498e939add51e96b26f0008bbb),
Lean 4.39.0 nightly 2026-12-26. We repeated the entire suite in
`base-*.json` on a local source build of
[10a199ed](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e).
Both unmodified toolchains agreed on all 50 sets of consumer messages
and exit codes from Lake, and all 50 final LSP diagnostic arrays.
Here `native` means that the project library
has `precompileModules = true`. The worker mapped project shared libraries
in all 25 native cases and none in the interpreted cases. Results refer to
this fixture and platform.

| File or group | Interpreted Lake | Interpreted editor | Native Lake and editor |
| --- | --- | --- | --- |
| Scope, MetaScope, LegacyScope | Pass | Pass | Pass |
| Mixed | Unknown runtime option | Pass | Pass |
| MixedMeta | Pass | Pass | Pass |
| Hidden | Five unknown keys | Pass | Pass |
| Guard | Pass | Expected error missing | Expected error missing |
| Eval, Late | Phase error | 12732, 12733 | Lake phase error, editor 12732 and 12733 |
| EvalMeta, LateMeta | 12732, 12733 | 12732, 12733 | 12732, 12733 |
| Trace | Child absent and off | Child present and on | Child present and on |
| TraceMeta | Child present and on | Child present and on | Child present and on |
| SecondOnly | Reads 23 | Reads 23 | Reads 23 |
| Collision, Reverse | Reads 23 | Duplicate key | Duplicate key |
| Both | Duplicate key | Duplicate key | Duplicate key |
| JustVisible | Child off | Child off | Child off |
| PrivateFirst, VisibleFirst | Child off | Duplicate key | Duplicate key |
| BothVisible | Duplicate key | Duplicate key | Duplicate key |

The last three rows each apply to two providers. `same_key.py` registers
the visible child via `registerTraceClass` with inheritance disabled.
`cross_key.py` changes only that line to
`public meta register_option trace.key12732.inner : Bool := { defValue := false }`.
The latter registration bypasses `registerTraceClass`. This catches a fix
that clears stale inheritance only when a visible trace class is registered.

The three suites use 21 option or trace cases per mode. This counts each
provider and consumer pairing separately. In interpreted mode, **2 of 21**
are rejected only by Lake and **7 of 21** only by the editor. One more case,
Trace, has different observed values on two successful runs. In native
mode all 21 have matching outcomes. The other four cases per mode probe
`#eval`. Two deliberately rely
on the editor's more permissive phase access, so their different outcomes
are separate from the option comparison.

* Scope reads the local setting, checks restoration, reads an option whose
  key differs from its declaration and another with an absent declaration,
  and checks the trace flag. MetaScope uses a private dependency reached via
  `meta import`. LegacyScope omits `module`.
* Mixed registers both options in one directly imported module. Only the
  ordinary runtime registration is missing in the interpreted build.
* Guard checks that the expected unknown-option diagnostic is generated.
  Dropping diagnostics causes this valid interpreted build to fail.
* Eval first reads the option registry **inside a runtime initializer**.
  The editor must still evaluate the resulting value through the private
  import. Late performs a fresh registry lookup during `#eval` itself.
  The two `Meta` variants remain buildable and must return the same values.
* Trace probes whether an inherited trace class and its registry entry
  agree. PrivateFirst and VisibleFirst make a visible non-inherited class
  share a key with a hidden inherited one. Enabling the parent must leave
  the visible child off in the interpreted build. Directly enabling the
  child must work. BothVisible makes the duplicate real via `meta import`.

## Candidate acceptance

For an integrated candidate, run the same six generation commands on
that toolchain. For a candidate that intentionally keeps the original
runtime view available to raw IO calls, use the following checks.

```sh
python3 -B check.py --fixed --runtime-view local-ir.json local-native.json
python3 -B check_key.py --profile fixed local-key-ir.json local-key-native.json
python3 -B check_key.py --profile fixed --cross local-cross-ir.json local-cross-native.json
```

The target requires unchanged Lake outcomes. With `--runtime-view` the
editor must continue reporting the otherwise hidden child as registered
and enabled in Trace, which uses the raw registry. In both collision suites,
the visible option must determine inheritance in either import order.
Omit `--runtime-view` to require the raw editor trace values to match Lake.
The explicit `--expect-late-loss` option records a narrower result. It
requires an exact unknown-option error from the interpreted editor in Late
while still requiring both meta cases to succeed. A clean default run
would also preserve the original editor-only lookup.

The cases are small, independent probes. They do not measure throughput or
guarantee that arbitrary initialization side effects are isolated.
The fixtures, drivers and review were AI-assisted. No human review is claimed.

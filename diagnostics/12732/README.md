# Lean 4 issue 12732 · Which options can a file set?

An editor can run code that the build never initializes. **The option registry records the effects of that extra code.** On the ordinary private path in [Thomas Murrills' report](https://github.com/leanprover/lean4/issues/12732), this lets the editor accept a setting that Lake rejects. Changing only the consumer to `meta import Bar` makes both accept it, even though `#check foo` still fails. This rules out a tempting fix based on declaration visibility.

[Six-file reproduction](Stock.md) · [Exact issue blocks](review/original.md) · [Build and verification](Reproduce.md) · [Experimental patch](fix/lean-12732.patch) · [Regression](upstream/README.md) · [Costs](Costs.md)

From `diagnostics/12732` in a checkout of this branch, run `bash verify.sh` on Linux to check the saved results offline. Run `python3 -B package.py` to create the small replay and full review ZIPs. See the [reproduction guide](Reproduce.md) for live tests.

## What changed in the experiment

The main comparison used [10a199ed5bdc](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e) on Linux x86-64. We built the same tree at stage1 before and after the change. The [inputs](lake/cases.py) are 27 consumers with and without Lake module precompilation. Each pair uses one real `lake build` result and a new `lake serve` session for identical bytes in a separate project. We compare acceptance, plus the position and first line of each error. The checker also validates multiline type errors and selected positive output. No GUI extension was involved.

| Loading mode | Build accepts | Build rejects | Server misses a rejection | Server rejects a valid build | Both reject with different errors |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock, interpreted | 15 | 12 | 5 | 0 | 1 |
| Stock, module plugins | 20 | 7 | 0 | 0 | 0 |
| Candidate, interpreted | 15 | 12 | 0 | 0 | 0 |
| Candidate, module plugins | 20 | 7 | 0 | 0 | 0 |

All 54 build decisions were preserved. Among the 19 build rejections, five missed errors and one wrong category were corrected. The server's type error in `PrivateBadValue` had revealed that the server knew the type of an option that the build did not even register. Of 35 build successes, both versions accepted all 35. The [build records](lake/README.md) and [server records](server/README.md) include the source and loaded-library checks. A separate 15-version edit sequence per mode matched the final fresh diagnostics for all 30 versions per build.

The [unmodified three files](review/original.md) also reproduce the reporter's hover. After the change, the editor reports the same unknown option at 4:0 and offers generic command help there. The setting in `Bar` keeps the full docstring. On the [two reported releases](review/historical-audit.md) each six-file Linux replay had just one disagreement. The reporter tested macOS. The [October 2025 window](history/window.md) narrows a behavioral change to two adjacent nightlies under an experimental flag. It does not establish a unique offending commit.

## Where the discrepancy comes from

1. [Import traversal](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Environment.lean#L2650-L2708) keeps runtime IR for interactive use, including dependencies whose declarations are hidden.
2. [Initializer dispatch](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Compiler/InitAttr.lean#L202-L245) can execute that code in the server. A usable option depends on which registrations actually run in the build. A meta import can make an initializer run without exposing its declaration. Even a direct ordinary import can expose a constant while skipping its runtime registration.
3. [Option lookup](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/SetOption.lean#L58-L70) consults a [global map](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Data/Options.lean#L115-L131) with no record of the distinction. A separate [plugin experiment](lake/README.md) changed the result with identical provider binary bytes. Starting a plugin runs its initializer. Loading the same library as a dynamic library leaves phase dispatch to the importer.

The [design](fix/DESIGN.md) preserves the original forward order. A preliminary reverse traversal predicts extra runtime calls reachable through C-generated native initializers. A small C++ helper tests for an existing symbol without invoking it. The registry keeps a runtime view and, only when they diverge, a separate map for configuring the file. The latter drives settings, completion, option documentation, configuration evaluation and option reparsing. A build-visible registration wins a same-key conflict in either order. Two visible registrations still fail. Runtime reads remain available for interactive evaluation. The [snapshot changes](fix/SNAPSHOTS.md) check compatibility before replaying old effects and retain native callers that can have effects even without a local registration.

## Other tests, kept separate

| Independent check or additional fixture | Stock | Candidate |
| --- | ---: | ---: |
| Loading modes, files with different decisions about at least one key | 42/100 | 0/100 |
| Same files, disagreements per setting | 57/200 | 0/200 |
| Preservation controls, disagreements on file acceptance across the 42 files without evaluation-only probes | 9/42 | 0/42 |
| Interpreted UI, diagnostic differences | 8/45 | 0/45 |
| Interpreted UI, option-specific hover differences | 8/45 | 0/45 |
| Interpreted UI, completion differences per file and key | 7/40 | 0/40 |
| CLI snapshot results matching fresh runs in the same build | 69/110 | 110/110 |
| Existing CTest selection passed | 197/197 | 197/197 |
| Additional upstream incremental programs passed | 3/3 | 3/3 |
| New [package regression](upstream/README.md), matching server publications | 2/4 | 4/4 |

Each row has its own denominator. Do not sum overlapping cases. Lake accepted 135 of the 200 individual settings and rejected 65. The candidate server matched each decision. The mixed-library tests motivated a [smaller regression](lake/hybrid.py). In the separate preservation controls, two false acceptances and seven false rejections were corrected. The eight evaluation controls preserved intended interactive behavior. The UI checks with module plugins retained zero differences. Eight further [mixed-mode reloads](fix/hybrid-snapshots-patched.json) agreed with fresh candidate runs.

The 54 main pairs include shared-library hashes for both builds. The separate 200-setting and six-file order reports record version strings without library hashes. Those reports alone cannot distinguish the stock and candidate binaries.

* The [module probe](imports/README.md) checks two keys per file in 25 files under four loading modes. It records markers written during initialization, module data and IR phase flags. The hybrid case, with an interpreted bridge and a native provider, caught an [incompatible C++ return type](imports/abi.md) missed by the main comparison. We discarded that build and added a [compiled symbol check](build/abi.sh).
* [Settings and tooling](options/README.md) compare error kind, option-specific hover and completion eligibility. A valid hover and a generic command hover count differently. [Additional controls](controls/README.md) target duplicate keys, false rejections and runtime evaluation. In particular, simply emptying the extra registry breaks late lookups. Moving the extra initialization to the end can break initializers that check earlier state.
* The [linter test](history/impact.md) reuses unmodified provider files from Lean's own tests and adds a private bridge. It tests an actual upstream registration on a new import graph. In a separate literal source survey, all 22 matched setting commands in the upstream tree used direct imports. These selected cases cannot estimate prevalence.
* The [incremental checks](fix/SNAPSHOTS.md) compare the CLI's saved and reloaded state with a fresh invocation of the same version and options. They include header changes, setup overrides and native calls. These are distinct from real LSP edits.
* [The proof](audit/projection.md) uses Lean's actual option table type in a pure model. Given the batch sequence after removing the calls classified as extra, the resulting configuration table or first duplicate key agrees. A second check covers the runtime table on success. The proofs use only `propext`, `Classical.choice` and `Quot.sound`. Exported declarations were replayed using Lean's default kernel. This supplies no proof of the C++ interface, IO implementation, classification or import order.

## Limits and assessment

The reproducer and the tests for legal use are suitable for independent review. **The change is experimental.** It touches 12 source files, assumes exclusive access during import and models the phase calls emitted by Lean's C backend. A general change to initialization order or the semantics of extensions needs its own design. Testing did not cover LLVM, arbitrary dynamic libraries, multiple arbitrary import environments in one process, changes to plugin or dependency artifacts under identical snapshot headers, or a full Mathlib build.

There are concrete remaining counterexamples. An [order-sensitive initializer](imports/README.md) tests for a key at a point when the two import traversals have visited different modules. In two of its six files the clients disagree on acceptance in opposite directions. [Other probes](options/README.md) expose a private initializer failure before lookup, and a third-party initializer that consults the raw trace inheritance set can still choose different names. Third-party code that reads the full runtime registry can see more keys than the editor offers for settings. The scope here is frontend configuration for registrations that do not depend on those extra effects. The broader issue includes other kinds of initialization.

See the [prior reports](history/README.md), [native implementation history](history/native.md) and [dated upstream check](history/status.md). An open change to snapshot reuse may require relocating the compatibility check. This package is an independent investigation. It carries no upstream acceptance or human review. At the user's request, OpenAI Codex wrote the experimental change, ran the tests and drafted the text. See [attribution and licensing](Attribution.md).

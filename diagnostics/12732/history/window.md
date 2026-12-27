# The behavior changed between two adjacent nightlies

On Linux x86-64 we tested the same ten consumer files with two official Lean 4.25.0 nightlies. Each row below gives the Lake result first, then the result of opening that file in a new language server. The public meta declaration in `Foo` registers the option from the example in [#12732](https://github.com/leanprover/lean4/issues/12732). `Bar` imports `Foo` privately. `Pub` imports it publicly.

| Consumer | 2025-10-15 | 2025-10-16 |
| --- | --- | --- |
| `import Bar` then `set_option foo true` | unknown option / unknown option | **unknown option / accepted** |
| `meta import Bar` then `set_option foo true` | unknown option / unknown option | **accepted / accepted** |
| Direct or public import then set the option (2 files) | accepted / accepted | accepted / accepted |
| Ordinary or meta import of `Bar` then `#check foo` (2 files) | unknown identifier / unknown identifier | unknown identifier / unknown identifier |
| Direct or public import then `#check foo` (2 files) | `Lean.Option Bool` / `Lean.Option Bool` | `Lean.Option Bool` / `Lean.Option Bool` |
| Unknown option after direct import | unknown option / unknown option | unknown option / unknown option |
| Built-in option and `#eval 3 + 2` | 5 / 5 | 5 / 5 |

Lake and the server agreed on 10/10 inputs on October 15 and 9/10 on October 16. Each nightly yielded 20 outcomes (10 files × 2 frontends). Comparing the same file and frontend across the two nights, 3 of 20 outcomes changed. The ordinary indirect case changed only on the server. The meta case changed on both. Reinstating every old result would remove the newly accepted meta case as well.

## What can be dated

The [26-commit interval](https://github.com/leanprover/lean4-nightly/compare/746206c5e6b5157aaf8548d4bca72bd1eb474bc8...effde06296ad42809aafe9d3667f4e6e46c6442f) includes [#10726](https://github.com/leanprover/lean4/pull/10726). The [earlier initializer loop](https://github.com/leanprover/lean4-nightly/blob/746206c5e6b5157aaf8548d4bca72bd1eb474bc8/src/Lean/Compiler/InitAttr.lean#L65-L94) lacked a server exception and skipped runtime declarations. The [later loop](https://github.com/leanprover/lean4-nightly/blob/effde06296ad42809aafe9d3667f4e6e46c6442f/src/Lean/Compiler/InitAttr.lean#L156-L182) merges IR entries and lets the server run additional initializers. [That PR](https://github.com/leanprover/lean4/commit/419982bd42a29970a8fb76a5fcde8b6b58a3d76a) introduced both changes and a regression test for evaluating a privately imported initialized value. This makes it a specific candidate for the observed change. We did not run the commit and its parent separately or rule out earlier occurrences. The nightly dates refer to tags, not local download or release publication time.

## Reproduction

The original [October 15 receipt](oct15.json) and [October 16 receipt](oct16.json) contain the exact package configuration and source texts, consumer hashes, dependency build summaries, build output and exit codes, synchronized final diagnostics, process IDs and worker checks. Machine-specific temporary paths were replaced after the live URI checks. Each version used separate fresh directories for the build and server runs, 10 separate `lake build` commands, and 10 new `lake serve` sessions. We waited for version 1 diagnostics and an empty final progress list before shutdown. The worker in each run used the specified Lean executable and shared library, with no project shared libraries loaded.

Run the offline check from the package root on Linux with Python 3.10+ and the sibling `lake/cases.py` and `server/lsp.py` drivers present.

```sh
python3 -B history/verify_window.py
```

The check validates 20 builds and 20 fresh sessions, then rejects a substituted diagnostic and a changed exit code in memory.

For an optional live replay, use extracted Linux x86-64 release trees from the two official releases. The publisher's SHA-256 values apply to the `-linux.tar.zst` assets.

| Tag | Commit | Published archive SHA-256 |
| --- | --- | --- |
| [nightly-2025-10-15](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2025-10-15) | `746206c5e6b5157aaf8548d4bca72bd1eb474bc8` | `c2c66eb252941c0b37e93316e0b747dc874e5fd47571d94ec254acfaeb32139f` |
| [nightly-2025-10-16](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2025-10-16) | `effde06296ad42809aafe9d3667f4e6e46c6442f` | `0e2c5e24b77ecdb04335d041d1e9234866585f7d0fb5d29daa82e953d771a34f` |

Set `OCT15` and `OCT16` to the corresponding directories containing `bin`. The local run used CPUs 22 and 23 via `taskset -c 22-23` before each Python command. Affinity is optional. The driver sets `LEAN_NUM_THREADS=2`, uses the selected sysroot, disables `precompileModules` and enables `experimental.module` on the test library as in the [historical module tests](https://github.com/leanprover/lean4-nightly/blob/746206c5e6b5157aaf8548d4bca72bd1eb474bc8/tests/pkg/module/lakefile.toml#L4-L7). We left `Elab.inServer` to the real frontend. A server-emulating CLI flag would defeat this comparison.

```sh
out=$(mktemp -d)
python3 -B history/window.py --bin "$OCT15/bin" --tag nightly-2025-10-15 --out "$out/oct15.json"
python3 -B history/window.py --bin "$OCT16/bin" --tag nightly-2025-10-16 --out "$out/oct16.json"
python3 -B history/verify_window.py "$out"
```

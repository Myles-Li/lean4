# Lean issue 12732 · Six files, two clients

One import modifier changes which settings work, even when the option declaration stays hidden. This is a small reproduction of [thorimur's report](https://github.com/leanprover/lean4/issues/12732) with controls. It uses an installed Lean toolchain. No compiler changes are needed.

## Quick run

Use Linux x86-64 with readable `/proc`, Bash, Python 3.10+ and a complete matching Lean and Lake installation. Specify its actual `bin` directory, **not** an elan shim. The drivers read worker identity from `/proc` and check the Linux shared libraries. The supported stock results were recorded for [v4.29.0-rc2](https://github.com/leanprover/lean4/releases/tag/v4.29.0-rc2), [nightly-2026-02-25](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-02-25) and a [pinned 4.39.0-pre build](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e). The original user reported macOS.

```bash
sha256sum -c SHA256SUMS   # from the extracted archive
BIN=/absolute/path/to/lean/bin
bash quick.sh stock "$BIN" fresh-results
```

Choose an unused output directory. A successful stock check **confirms the disagreement** and the five other outcomes below. The two drivers build dependencies in separate temporary projects. The first runs a real `lake build` for each target. The second opens identical source bytes in a fresh `lake serve` process per file. It waits for diagnostics and checks the final publication for the correct document and version. Inspect `fresh-results/lake.json` and `fresh-results/server.json` for the evidence. An unexpected verdict or a different diagnostic format can fail a profile. On a toolchain with the experimental change, use `bash quick.sh patched "$BIN" another-directory`. That profile expects the first row to agree on rejection.

## What to look for

`Foo` registers `foo` with `public meta register_option`. `Bar` imports `Foo` privately. Each consumer starts with `module`. Lake has `precompileModules = false`.

| Target | Import | Command | Stock Lake | Stock server |
| --- | --- | --- | --- | --- |
| Baz | import Bar | set_option foo true | Unknown option | OK |
| Meta | meta import Bar | set_option foo true | OK | OK |
| Direct | import Foo | set_option foo true | OK | OK |
| PrivateCheck | import Bar | #check foo | Unknown identifier | Unknown identifier |
| MetaCheck | meta import Bar | #check foo | Unknown identifier | Unknown identifier |
| Builtin | import Bar | set_option pp.universes true, then #eval 3 + 2 | 5 | 5 |

Requiring a declaration lookup would reject the valid second row. The worker can initialize additional code for evaluation, and the stock `set_option` consults a process-wide registry that includes keys from that code. Plugin settings can change which keys the build actually registers. This six-file experiment tests one loading mode.

To inspect the generated project or open the files in a client configured for the same toolchain, start in the extracted directory.

```bash
python3 -B lake/cases.py fresh-project
cd fresh-project
export PATH="$BIN:$PATH"
lake build Bar
lake build Meta
lake build Baz    # expected to fail in both builds
```

The [generator](lake/cases.py) includes additional fixtures for the larger investigation. The quick run selects only the six above. See the [provenance and reuse terms](Attribution.md). OpenAI Codex wrote and ran the tests at the user's request. No human has reviewed this work.

# Replaying the reporter's three source blocks

[thorimur's report](https://github.com/leanprover/lean4/issues/12732) describes a failed build of `Baz`, a successful server session, a hover that falls back to the description and a working setting in `Bar`. This small Linux test checks those observations separately from the larger case matrix.

The [driver](original.py) takes the three `lean4` blocks from the issue in order. It reads each block as UTF-8 with LF endings, including the last newline before the closing fence. It checks the issue number, URL, author and three SHA-256 digests **before** writing or executing any Lean source. The original blocks contain 136, 18 and 39 bytes respectively. The archive contains the checksums and observations. The source blocks remain in the original issue.

| Module | SHA-256 |
| --- | --- |
| Foo | `eaf6e06da9712e959ee97bfbd935795335870a16640dd49141fb34bdcd35ed51` |
| Bar | `3be81a3519f09624bfa437768d06f6b36131189dfe01276cde96dd77dd843993` |
| Baz | `630e18ec966324387596b741fdbb35b61ab6d5d6ada2f4abc50fc27f42e42cf5` |

Only these three modules appear as project sources. For the second test the driver appends one empty line and the final line of `Baz` to `Bar`. That modified file has digest `4e36fc4e370a44bf796b8826aa62d49cc15225f23b233e572934468efa1bb601`. This directly tests the additional setting suggested in the report.

We supplied a single Lake library and `precompileModules = false`. The issue specifies no Lake configuration. Each comparison uses a fresh directory for `lake build` and a separate fresh directory for `lake serve`. In the latter directory the driver builds only the target's prerequisites, checks for the absence of the target's compiled module, opens version 1, waits for diagnostics and completion of file processing, then requests a hover at line 3, character 12 in zero-based coordinates. It uses the shared [protocol client](../server/lsp.py). The records include the worker identity checks and the final diagnostic publication. A long generic command hover is reduced to its category and digest.

## Recorded results

On the [unmodified source build](base-original.json), `lake build Baz` exited 1 with `Unknown option` for `foo` at 4:0. The fresh server published no diagnostics and returned exactly “the descr”. With the additional setting in `Bar`, `lake build Bar` and the fresh server succeeded. The hover returned exactly “the docstring”. Both ranges covered just `foo`.

With the [experimental change](../fix/lean-12732.patch), [both frontends rejected Baz](patched-original.json) at the same location with the same error. The editor's hover gave generic `set_option` help over the whole command. Both frontends still accepted the setting in `Bar`, with the original docstring over `foo`. The two builds use Lean [10a199ed5bdc](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e). These are two targeted comparisons per build outside the 54-pair matrix. Its provider uses different documentation markers.

The recorded launchers have identical digests in these two builds. The SHA-256 prefixes of `lib/lean/libleanshared.so` distinguish the original run (`0ea858f8a85c`) from the rerun after the [native interface correction](../imports/abi.md) (`f0232309883b`). The [offline comparison](count_pairs.py) requires each run's tool hashes to agree with that build's main frontend pair, single-root experiment and test receipt.

## Repeat

Use Linux x86-64 with Python 3.10+, `/proc` and a local Lean toolchain. Run from the package root. To check the preserved run offline, use

```sh
python3 -B review/original.py --profile base --check review/base-original.json --self-test
python3 -B review/original.py --profile patched --check review/patched-original.json --self-test
```

For a new run, set `BASE_BIN` and `PATCHED_BIN` to the absolute directories containing the unmodified and modified `lean` and `lake` executables respectively. The last command is optional when testing only unmodified Lean. Obtain the public issue JSON or supply an existing copy. The original measurement used the GitHub connector. The command below uses the public REST endpoint. The test stops before invoking Lean if any source block has changed.

```sh
set -eu
out=$(mktemp -d)
curl -fsSL https://api.github.com/repos/leanprover/lean4/issues/12732 > "$out/issue.json"
python3 -B review/original.py --profile base --bin "$BASE_BIN" \
    --input "$out/issue.json" --out "$out/base.json" --self-test
python3 -B review/original.py --profile patched --bin "$PATCHED_BIN" \
    --input "$out/issue.json" --out "$out/patched.json" --self-test
```

The driver should exit zero when it observes the expected outcomes, including the intentional build failure. The self-test rejects eight altered reports. An offline check alone cannot authenticate a binary. Compare the recorded toolchain hashes against the companion runs for the same build. The reporter used macOS. This test covers Linux only.

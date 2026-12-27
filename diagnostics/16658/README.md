# What a smaller Lake setup must preserve

Omit one transitive binding and the same replay fails in a clean workspace but succeeds with a stale value after a source move. The unmodified Lake build gives the right value in both test histories. These stock-toolchain checks exercise two suggestions in [spike1236's #16658](https://github.com/leanprover/lean4/issues/16658) and separate JSON size from allocated space.

Run from this directory with Python 3.10+ on Linux. Put the bin directory of the **extracted Lean SDK** first on PATH, ahead of any Elan shims. No project checkout or package downloads are needed.

```sh
python3 -B direct_only.py
python3 -B replay.py
python3 -B storage.py
```

Tested with [nightly-2026-12-26](https://github.com/leanprover/lean4/commit/7ce91483473c10498e939add51e96b26f0008bbb) on Linux x86-64, Lake 5.0.0-src. The first check also passed with [the report's nightly-2026-11-20](https://github.com/leanprover/lean4/commit/82bff16a3463b011e17f58441ca99ded8a3b900d). Each script creates and removes its own temporary workspace. The second emits JSON Lines including intentional failures. The first two end in PASS. The last prints six rows for each of two path lengths.

## One missing binding

[direct_only.py](direct_only.py) builds `Use → Joint.Bridge → Joint.Leaf`. Two packages share the prefix `Joint`. Package two has Bridge, package one has Leaf. In the second history, Leaf used to live in two and its old object remains there. The final sources and package definitions agree. Lake supplies the search order in both runs.

| Replay of `#reduce counter` with `lake env lean --setup` | Fresh | After moving Leaf |
|---|---:|---:|
| Original setup | 7 | 7 |
| Compact JSON, same data | 7 | 7 |
| Compact copy omitting only Joint.Leaf | Missing object in two, exit 1 | 9, exit 0 |

Hiding just the old `.olean` restores the error. Putting it back restores 9. This tests a proposed change to the input. It makes no claim of a stock Lake miscompilation or that every direct-import scheme would fail. A different representation could reconstruct the same bindings before resolution.

A missing binding sends [module loading](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/Lean/Environment.lean#L2714-L2732) back to name lookup. The [first matching root](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/Lean/Util/Path.lean#L59-L70) already contains the Joint directory. See [the LupumLabs shadowing model](https://github.com/LupumLabs/lupum/blob/47cec329b638057cfe23d231df273b1f1a506899/proofs/tools/workspace-resolution/WorkspacePortability.lean#L660-L713), [tydeu's pre-resolution work](https://github.com/leanprover/lean4/pull/9053), [Kha's leftover artifacts](https://github.com/leanprover/lean4/issues/16591), [q5438722's shadowing report](https://github.com/leanprover/lean4/issues/17250), [blinkybool's transitive fallback example](https://github.com/timaeus-research/lean4/pull/3) and [the discussion of a restricted empty-map build](https://github.com/leanprover-community/riemann-hypothesis/pull/359#issuecomment-7100822161). [leanr](https://github.com/rahulmutt/leanr/blob/0ba5106040f8238fb991537a2af5662bda4eb1a3/crates/leanr_build/src/setup.rs#L112-L151) already pairs direct dependencies with search-path lookup in its own layout. We did not test that implementation. This probe isolates a single omission across two package histories.

## Replaying diagnostics after cleanup

[replay.py](replay.py) removes a setup in a disposable build. The initial build succeeds with a warning. A warm `--wfail --no-build -v` replays that warning from the trace and exits 1, with or without the setup file. Running Lean with the same setup path fails because the file is gone. Restoring the module from an archive recovers the object without recreating the setup. In this fixture `lake query +Probe.Warn:setup --json --no-build` recovers the current elaboration data. It cannot restore a historical snapshot.

For postponed compilation, the elaboration setup, the `leanir` input and the server's `setup-file` output differ. The query returns the first, and the tested Lake has no `:irsetup` facet. After relocating the workspace, old absolute paths fail and a fresh query works. Consider these cases alongside [existing cleanup](https://github.com/CBirkbeck/resolutionOfSingularities/blob/35194a3ea0eb25d45fab281b61c0c5dab68ecfb7/tools/cleanup_setups.py), [archive exclusions](https://github.com/cslib-community/cslib-frontier/pull/1697) and [Lake's own consumers](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/tests/lake/tests/moduleCodegen/test.sh#L24-L95). This probe simulates file absence. [PaperLean](https://github.com/qinz1yang/PaperLean/blob/3caabda9c243239e2ca9bf11e0e8e7df777da2f4/src/lake/Lake/PaperLean/SetupIndex.lean#L19-L31) is an example of sharing data across modules while retaining resolution information.

## How much reaches the block boundary?

[storage.py](storage.py) builds 40 modules with postponed compilation, then writes separate compact JSON and gzip level 1 copies. It checks decoded data and the gzip round trip. It measures regular-file lengths and `st_blocks × 512` after the build. These offline copies coexist with the originals. They do not lower build-time peak usage.

| 39-byte absolute project path, ext4 with 4 KiB blocks | Original allocated | Compact allocated | Compact + gzip allocated |
|---|---:|---:|---:|
| 40 setup files | 164 KiB | 164 KiB | 160 KiB |
| 40 irsetup files | 304 KiB | 300 KiB | 160 KiB |

Here compact JSON reduced the combined logical size from 303,874 to 286,670 bytes. Only one 4 KiB block was saved. Adding 16 bytes to the absolute path of the same project changes that saving to 44 KiB (520 → 476 KiB) even though the logical saving stays at 17,204 bytes. The script pads short scratch paths to 39 and 55 bytes. Check the lengths it prints when using a longer temporary directory. Graphs and filesystems also matter.

This is a Python encoding comparison related to [xukp20's #16956](https://github.com/leanprover/lean4/issues/16956). For earlier uses of gzip and indexed storage see [norm-arith](https://github.com/TomasOrtega/norm-arith/blob/177a21dfd81ef0e9be9188f91e8a39bea44fe4e4/scripts/census.py#L221-L233) and [MeTTapedia](https://github.com/zariuq/MeTTapedia/blob/e88138a2eb9871dce5c03c14583132fcf80283fd/tools/lean_setup_store.py). Stock Lean does not take gzip input here. The numbers exclude directory metadata, other outputs and write traffic.

## Scope and terms

AI agents wrote and ran these probes and prepared this text. The materials have not been human-reviewed. Only diagnostics are added. Original Python code and embedded test inputs here are offered under [MIT](LICENSE-MIT) to the extent the contributor holds rights. Original documentation is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Please credit Myles-Li with this title and the commit URL and indicate changes. Third-party materials retain their own terms, including [Lean's license](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/LICENSE).

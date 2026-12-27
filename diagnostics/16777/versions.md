# Stock Linux x86-64 releases

All four releases reproduced both failures. Run [stock.py](stock.py) with `python3 stock.py --lake /path/to/lean/bin/lake` once per extracted installation. The script creates disposable projects, sets `LEAN_NUM_THREADS=1` and runs 15 commands with 16 checks per installation.

## Recorded runs

The second column gives the progress counters when `shake S.B` stopped at `S.C` and `shake B.Target` stopped at `A`. Counters vary with task ordering. In the next three columns the numbers are exit codes after changing `valB` to use `leaf`.

| Release and log | S.C · A | Explicit no-build check | Stale preview | Fix → build → restored build → shake |
|---|---|---|---|---|
| [v4.36.0](logs/stock-436.log) | 4/10 · 2/4 | 3 | 1 | 0 → 1 → 0 → 0 |
| [nightly-2026-11-25](logs/stock-1125.log) | 5/11 · 3/5 | 3 | 1 | 0 → 1 → 0 → 0 |
| [nightly-2026-12-26](logs/stock-1226.log) | 5/11 · 3/5 | 3 | 1 | 0 → 1 → 0 → 0 |
| [nightly-2026-12-27](logs/stock-1227.log) | 5/11 · 3/5 | 3 | 1 | 0 → 1 → 0 → 0 |

1. In the reconstruction of [jsmorph’s report](https://github.com/leanprover/lean4/issues/16777), `build S.B` succeeds. The first preview exits 1 on a stale sibling. After the default build, the same command exits 1 with a suggestion to remove `S.A` (the separate [open case](https://github.com/leanprover/lean4/issues/12832)).
2. In the project without `open`, building `B.Target` leaves default `A` unbuilt. The check blocks the preview. Building `A` then yields the correct suggestion to remove unused `B.Leaf`.
3. After the edit, `build --no-build B.Target` detects stale output. The preview still recommends removal and leaves the source intact.
4. `shake --fix B.Target` removes just the import. The build fails at `B/Target.lean:4:25` with an unknown identifier `leaf`. Restoring the import and rebuilding clears the suggestion.

The logs agree byte for byte after removing version banners, progress counters, job counts and durations. These samples do not date the first failing release or support timing comparisons.

## Official archives

Each SHA-256 covers the compressed Linux archive. Release tags and published checksums were checked against GitHub. Each commit links to the empty target list passed to `parseTargetSpecs` in `Lake.CLI.Main`.

- [v4.36.0](https://github.com/leanprover/lean4/releases/tag/v4.36.0) · [Linux tar.zst](https://github.com/leanprover/lean4/releases/download/v4.36.0/lean-4.36.0-linux.tar.zst)
  - Commit [`611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9`](https://github.com/leanprover/lean4/blob/611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9/src/lake/Lake/CLI/Main.lean#L1203)
  - SHA-256 `2b7ab1ed8b92d2e6abfaf41344823b510064dbc9c0260cac73eb496ab2dea6eb`
- [nightly-2026-11-25](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-11-25) · [Linux tar.zst](https://github.com/leanprover/lean4-nightly/releases/download/nightly-2026-11-25/lean-4.38.0-nightly-2026-11-25-linux.tar.zst)
  - Commit [`b8d19876fd6ac4219123dced4eaa29f43b87e2b9`](https://github.com/leanprover/lean4/blob/b8d19876fd6ac4219123dced4eaa29f43b87e2b9/src/lake/Lake/CLI/Main.lean#L1288)
  - SHA-256 `000cbc34b06d3d1593b84c5d2fa57dc6b857f299cf43b50e6ceace7d38391cd0`
- [nightly-2026-12-26](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-26) · [Linux tar.zst](https://github.com/leanprover/lean4-nightly/releases/download/nightly-2026-12-26/lean-4.39.0-nightly-2026-12-26-linux.tar.zst)
  - Commit [`7ce91483473c10498e939add51e96b26f0008bbb`](https://github.com/leanprover/lean4/blob/7ce91483473c10498e939add51e96b26f0008bbb/src/lake/Lake/CLI/Main.lean#L1413)
  - SHA-256 `484f1fb6e6f8494b76bb70ebea86eaeab03705bf31f43ab109b63b4b097615c3`
- [nightly-2026-12-27](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-27) · [Linux tar.zst](https://github.com/leanprover/lean4-nightly/releases/download/nightly-2026-12-27/lean-4.39.0-nightly-2026-12-27-linux.tar.zst)
  - Commit [`c2d55cda014646dd97e790743207ee6cdfb0f106`](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/lake/Lake/CLI/Main.lean#L1413)
  - SHA-256 `2c9ae34c7124cda0339de9f23785c88865a84a33c91e155168e9391449af154b`

The two December versions include sandbox handling in the command. The check still uses the default targets. All four share the same [Shake.lean](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/lake/Lake/CLI/Shake.lean#L734-L797) Git blob `518a30d7704fc7913d78f27197d24a07ac6f90c1`.

# Costs and verification scope

## What the change adds

The [diff](fix/lean-12732.patch) changes 12 files, with 203 lines added and 68 removed. A modular server import constructs reachability flags, scans dependencies in reverse order and can resolve native initializer symbols. It avoids running those initializers during the scan. A later forward pass tags extra calls. Until a key needs separation, the two views share the same persistent map. Thereafter the first view can retain additional entries, and a normal registration can update both. Header snapshot saving now checks for potential native calls even in modules with no local initializer. The CLI discards unsafe reuse on incompatible headers or import options.

A long editor session can amortize the startup cost. We did not measure peak allocation by the registry, a full Mathlib session, sustained editing throughput, extension startup in VS Code or latency on macOS. Timing uses the installed tools on a shared WSL2 host. We kept this project's compilation and large test groups out of the measurement intervals. Other projects and OS caches were outside our control.

## Build identity

The [stock build](evidence/base/stage1.log) took 27 min 12 s from configuration. The working tree also went through a discarded ABI experiment. The [corrected intermediate rebuild](evidence/trial/stage1.log) took 3 min 26 s. The [final incremental rebuild](evidence/patched/stage1.log) took 3 min 17 s. These wall times describe the research run. They do not compare compiler performance. Three C++ array-bound warnings from the rebuild of the interpreter also occurred at the same lines in the unmodified build. The ABI bug was identified by comparing the generated C declaration with the C++ definition. The new [check](evidence/abi.log) exercises the linked function.

The launcher files are byte-identical between stages. The [baseline receipt](evidence/base/receipt.json) and [candidate receipt](evidence/patched/receipt.json) identify the shared libraries and changed sources. The decisive SHA-256 values for `libleanshared.so` are below.

| Variant | Digest |
| --- | --- |
| Stock | `0ea858f8a85c5790e0c4c2dda45369e9c1a756aa56f937fc6e61d3ef22c51045` |
| Trial with corrected ABI, incomplete snapshot list | `974add51228704d963dd0612a648b123db6b61ed84bc6c7e4c44d2a3d4777c70` |
| Candidate | `f0232309883bd80ae9c5738311762ecd7a15aad6e65f1fea0c457c79f9c037b5` |

## Fresh process measurements

The [independent driver](audit/README.md) uses separate source files and a separate protocol client. After warming each installation it alternates order over six pairs per workload. Lake timings include process launch through exit with a forced leaf rebuild. LSP covers launch through diagnostic synchronization. The private example adds a diagnostic in the candidate. The 128-setting meta example has an unchanged successful outcome. A separate stress case registers 4,096 keys. Values are milliseconds. The difference column summarizes within-pair differences, candidate minus stock. The difference of the two medians need not equal the median paired difference.

| Case | Stock median | Candidate median | Median paired change | Paired range | Slower pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Private · Lake | 287.5 | 284.5 | -5.5 | -130.3 to +105.1 | 1/6 |
| Private · LSP | 811.2 | 873.9 | +41.4 | -77.1 to +212.5 | 3/6 |
| 128 settings · Lake | 793.1 | 789.1 | -2.4 | -196.5 to +125.9 | 2/6 |
| 128 settings · LSP | 1043.2 | 1126.4 | -14.8 | -464.0 to +222.3 | 2/6 |
| 4,096 keys · LSP | 1072.0 | 1038.1 | +17.6 | -237.3 to +47.3 | 4/6 |

Read the [per-pair measurements](audit/stage1/comparison.json), [stress observations](audit/stage1/stress-comparison.json) and [conditions](audit/stage1/conditions.json). No workload was uniformly faster or slower in these six pairs. The visible private error changes the work performed. One warmup and six pairs on one shared host does not establish a stable slowdown or a speedup. The stress driver also reads the 4,096 registrations after import and checks a runtime-dependent evaluation.

## CLI and snapshot costs

[cli_cost.py](build/cli_cost.py) used CPUs 24 and 25 and two Lean threads. A warmup pair was followed by eight measured pairs in alternating order for each combination. Each record covers one new CLI process. The header was `module` followed by `import Lean`. The body sets a built-in option and checks the type of `Nat`. Saving used just the header. Each build loaded its own snapshot. `inServer` is the CLI flag here. These figures do not measure a real LSP session. See [all 108 observations](evidence/cli.json) including 12 warmups, process CPU time and page faults. Wall time in milliseconds follows.

| Case | Stock median | Candidate median | Median paired change | Paired range | Slower pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| batch · fresh | 305.1 | 311.9 | +6.2 | -3.0 to +33.3 | 5/8 |
| batch · save | 1296.9 | 1274.4 | -35.7 | -119.7 to +61.7 | 3/8 |
| batch · load | 168.5 | 171.5 | +4.2 | -3.3 to +65.1 | 6/8 |
| inServer · fresh | 392.1 | 392.8 | +3.3 | -17.9 to +30.4 | 5/8 |
| inServer · save | 1652.2 | 1672.0 | +5.6 | -225.7 to +89.1 | 4/8 |
| inServer · load | 214.2 | 220.2 | +9.6 | -68.6 to +77.1 | 5/8 |

The following table gives child process CPU milliseconds for the same commands.

| Case | Stock median | Candidate median | Median paired change | Paired range | Slower pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| batch · fresh | 304.7 | 312.2 | +9.1 | -1.3 to +30.3 | 6/8 |
| batch · save | 1292.4 | 1272.8 | -38.1 | -116.2 to +57.5 | 3/8 |
| batch · load | 201.1 | 207.9 | +6.3 | +0.1 to +72.4 | 8/8 |
| inServer · fresh | 392.3 | 391.3 | +5.2 | -18.9 to +26.1 | 6/8 |
| inServer · save | 1643.8 | 1667.5 | +3.6 | -221.8 to +89.0 | 4/8 |
| inServer · load | 269.8 | 274.8 | +7.6 | -68.1 to +77.4 | 5/8 |

Batch reload used more CPU in **8/8** pairs, a median paired increase of **6.3 ms**. Minor page faults increased in all eight corresponding pairs, by a paired median of 132. Wall time rose in six of those pairs, with a median paired increase of 4.2 ms. This is a cost worth investigating before adoption. The CLI used the original installation paths of different lengths. Snapshot layout, incidental page faults and other host activity can affect the results. These timings cannot attribute the delta to a particular change.

The [equal-length path control](fix/SNAPSHOTS.md) avoids counting differences in the encoded installation prefixes. The 12 pairs of header snapshots grew by 0 to 1,200 bytes. With `import Lean`, the replay list grew from 5 to 38 entries in batch mode and from 14 to 47 in server mode. Snapshot sizes grew by 1,136 and 904 bytes respectively. With `import Init` both modes kept one entry with no size growth. These measurements concern serialized size. Resident memory can change by more.

## Repeat with equal path lengths

We repeated the CLI experiment under temporary equal-length installation and source paths on the same filesystem. [The script](build/equal_paths.py) checks that the aliases refer to the original executable and library files and that Lean reports the intended prefix. These [108 additional observations](evidence/cli-equal.json) used the same two CPU IDs, schedule, commands and source text. The binary digests are unchanged. Wall time in milliseconds follows.

| Case | Stock median | Candidate median | Median paired change | Paired range | Slower pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| batch · fresh | 311.4 | 305.3 | -3.5 | -11.1 to +25.5 | 3/8 |
| batch · save | 1331.0 | 1321.7 | -14.5 | -62.6 to +93.9 | 3/8 |
| batch · load | 168.4 | 170.0 | -0.5 | -66.3 to +62.0 | 4/8 |
| inServer · fresh | 388.3 | 389.5 | +0.3 | -21.7 to +7.5 | 4/8 |
| inServer · save | 1699.3 | 1648.1 | -14.0 | -80.1 to +106.6 | 4/8 |
| inServer · load | 221.5 | 216.6 | -0.4 | -65.0 to +57.8 | 3/8 |

Child CPU time in milliseconds follows.

| Case | Stock median | Candidate median | Median paired change | Paired range | Slower pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| batch · fresh | 311.3 | 305.4 | -3.2 | -10.9 to +25.9 | 4/8 |
| batch · save | 1325.2 | 1320.6 | -9.3 | -62.4 to +85.9 | 3/8 |
| batch · load | 203.5 | 206.9 | +3.6 | -69.2 to +63.7 | 6/8 |
| inServer · fresh | 387.6 | 389.6 | +0.2 | -22.8 to +8.3 | 4/8 |
| inServer · save | 1697.1 | 1642.2 | -14.5 | -79.0 to +107.8 | 4/8 |
| inServer · load | 283.3 | 272.7 | -8.1 | -63.2 to +50.5 | 2/8 |

Batch reload CPU time increased in 6/8 pairs, with a median paired change of +3.6 ms. The corresponding wall-time change was −0.5 ms, with four increases and four decreases. The consistent 8/8 CPU pattern from the first series did not recur. This repeat cannot isolate path length from changes in host load or memory layout. It leaves a possible modest CPU cost, with no stable wall-time penalty demonstrated here.

Recompute the five timing tables with `python3 -B build/tables.py` from the package root. The [guide](Reproduce.md) links the full rerun commands.

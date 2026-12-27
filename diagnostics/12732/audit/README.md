# Independent checks for Lean issue 12732

[The original report](https://github.com/leanprover/lean4/issues/12732) describes an option that
the language server accepts through a private dependency even though Lake rejects it. This
check uses a separate Python client and its own Lean package. It follows the report's import
graph, changes the names and default value, and tests whether setting the flag has an effect.
The [separate Lean model audit](projection.md) checks the pure registration rule and its limits.

## Results with the rebuilt compiler

The two Release stage1 builds use the [pinned source](../Reproduce.md). The
[run record](stage1/conditions.json) identifies the stock and patched Lean shared libraries
by SHA-256 prefixes `0ea858f8` and `f0232309`. The two launchers and the Lake shared library
had matching hashes. All observations in this section used the installed workers.

The [first experiment](stage1/comparison.json) compared eight distinct leaves in each arm.
The stock server disagreed with Lake on one of eight, the option behind a private import.
The candidate matched Lake on all eight. Lake's verdicts stayed the same. The six further
pairs for each of two leaves reproduced the same outcomes. In particular the valid meta
case still read back the changed value after 128 settings. Those repeats count toward
timings only.

The [second experiment](stage1/stress-comparison.json) also passed the initializer order
control in both arms. In all seven server sessions per arm for the larger project, the
runtime evaluation returned 1281, the visible flag took effect and the raw registry
retained both the private key and the last generated key. The compile-time observer saw
the private key in all seven stock sessions and none of the seven candidate sessions.
Both builds agreed with the latter result. In a further file per arm, the candidate
server rejected the private setting at line 4, as both builds did. The stock server accepted
it. Both servers still read all 4,096 runtime keys with their expected defaults in that file.

### Measured latency

Each row uses six pairs after warmup, with each arm first three times. The host ran WSL2
on an Intel Core i9-13900HX, using logical CPUs 24 and 25 and two Lean threads. The two
experiments ran consecutively on 2026-12-27 between 16:30:52 and 16:32:36 UTC.
All times are in milliseconds. The paired difference subtracts the stock time from the
candidate time within each round and then takes the median. This can differ in sign from
subtracting the two arm medians.

| Workload | Stock median | Candidate median | Paired median difference | Paired min to max |
|---|---:|---:|---:|---:|
| Private import, Lake | 287.54 | 284.53 | −5.53 | −130.32 to +105.12 |
| Private import, server | 811.21 | 873.93 | +41.43 | −77.08 to +212.52 |
| Meta import, 128 settings, Lake | 793.13 | 789.10 | −2.41 | −196.49 to +125.92 |
| Meta import, 128 settings, server | 1043.20 | 1126.44 | −14.81 | −464.03 to +222.32 |
| 4,096 registrations, server | 1072.02 | 1038.09 | +17.61 | −237.33 to +47.28 |

Each workload included rounds in which the candidate was slower and rounds in which it
was faster. The wide ranges and small sample leave the magnitude of any cost uncertain.
The last row measures a fresh server with registration and immediate lookup. The separate
post-import sweep of all keys is outside that interval.

To check these two saved reports without launching Lean, run the following commands in
this directory.

```sh
python3 -B confirm.py stage1/comparison.json
python3 -B confirm_stress.py stage1/stress-comparison.json
```

## Replay

Use Linux, Python 3.10 or newer, and a complete Lean installation including Lake. Run in this
directory. Set `stock` to the installation prefix containing `bin/lean` and `bin/lake`.
The runner creates a fresh temporary package and requires a new output file. The result checker
expects the original LF bytes of `check.py`.

```sh
python3 -B check.py "$stock" --work ./scratch --out run.json
python3 -B confirm.py run.json
python3 -B confirm.py nightly.json
```

To test a build with the experimental change, set `candidate` to its prefix and use the same
commit and build configuration for both arms. Choose two available Linux CPU IDs when pinning.

```sh
taskset -c 0,2 python3 -B check.py "$stock" --candidate "$candidate" \
  --pairs 6 --work ./scratch --out comparison.json
python3 -B confirm.py comparison.json
```

The output records the executable hashes, tool versions, fixture hashes, target source hashes,
merged Lake log, exit codes, final LSP diagnostics and timings. Installation and temporary
paths are replaced with placeholders. The runner checks the active Lean prefix through
`lake env lean --print-prefix`. Executable hashes alone do not distinguish every shared-library
change, so retain the build and patch records as well.

## What the checks distinguish

`Probe.Flag` exports a Boolean option with default `false`. `Probe.Mid` imports it privately.
Every target begins with `module`. Each run first builds the dependencies. For every case the
runner writes a new leaf, invokes `lake build +Probe.Check`, then opens the same source in a
fresh `lake serve` process. Each target ends in a distinct numeric `#check` repeated across
arms. Both sides must emit the corresponding number on the final line. This guards against
stale builds, empty LSP output and incomplete elaboration.

The client requests full diagnostic sets, filters by document URI, checks version 1, and
uses the last set before the [diagnostic barrier](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Data/Lsp/Extra.lean#L34-L51).
The checker matches error severity, line and text. It also requires a clean server shutdown.
The six in-memory corruptions in `confirm.py` cover an unchanged server labeled fixed, a
different build failure, missing diagnostics, a stale version, a wrong file and a false
rejection of the meta case.

### Smoke test

[nightly.json](nightly.json) records Lean 4.39.0-nightly-2026-12-26, commit
[`7ce91483`](https://github.com/leanprover/lean4/commit/7ce91483473c10498e939add51e96b26f0008bbb),
on Linux x86-64 under WSL2. The observations below use eight pairs of fresh sessions.

| Leaf action | Lake | Server |
|---|---|---|
| Import Mid, set the flag | Unknown option | Accepted |
| Meta import Mid, set the flag | Accepted | Accepted |
| Import Mid, check the flag as a name | Unknown identifier | Unknown identifier |
| Meta import Mid, check the flag as a name | Unknown identifier | Unknown identifier |
| Import Flag directly, set, read and check its name | Accepted | Accepted |
| Import Mid, set an unregistered option | Unknown option | Unknown option |
| Meta import Mid, import Lean, set and read the flag | Accepted | Accepted |
| Same imports, alternate false and true 64 times, read the flag | Accepted | Accepted |

Only the first of eight pairs diverged. Both readback tests inspect the actual option map
through `Lean.getOptions` and require a true value, with false as the fallback. The two
shorter meta cases omit the extra Lean import. The smoke run shared CPU time with other work
and carries no performance claim.

## Timing protocol

Round zero checks all eight cases and warms both installations. Each additional round
times two leaves, the original private error and the 128-setting valid meta case. The order
alternates stock then candidate, candidate then stock. Dependencies stay warm in separate
project directories. The changing final number forces the leaf to rebuild. Within each pair
the source bytes match.

* Lake time includes launch, build, output collection and exit.
* LSP time runs from server launch through the response to `textDocument/waitForDiagnostics`,
  including initialization and file opening. Shutdown is checked separately.
* The report gives the median and range in milliseconds for each arm and for paired
  differences. A positive difference means the candidate took longer.

These small projects measure end-to-end latency in fresh processes. The private case changes
the expected diagnostic work. The valid case checks for cost on an unchanged outcome. The
experiment does not isolate a single lookup or measure steady-state interactive editing.

## Runtime initialization and order

[stress.py](stress.py) uses the same client with two additional projects. Both use interpreted
Lean modules. In the first, `Probe.Flag` has a runtime initializer that raises an error if a
later option is already present. `Probe.Mid` privately imports Flag and registers that key at
compile time. The leaf sets this legitimate key. This synthetic negative control tests whether
the later registration has moved ahead of the earlier initializer.

The second project amplifies one dependency and one direct import. It creates
128 dependent runtime initializers in Mid. Each registers 32
distinct keys and immediately checks their default values. The chain starts with a value
obtained from Flag, which must see its own option during initialization. A server-only
`#eval` must report 1281, the starting value of 1 plus 128 increments of 10. Lean permits
this runtime access in the [server evaluation path](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/BuiltinEvalCommand.lean#L96-L108).
The batch build skips just this evaluation, so valid inputs should still build. The other
checks read the effective setting, the registry after import and a value captured by a
compile-time initializer. A four-stage trial with eight keys per stage preceded the larger
case. The larger input increases both the deferred entry count and the number of registrations
while keeping the graph small.

### Diagnostic worker result

[pilot3.json](pilot3.json) records a diagnostic run using the stock 12/26 nightly build
and watchdog, with an experimental worker selected by `LEAN_WORKER_PATH`. Both source sets,
the corresponding Lake outputs, the worker hash and final diagnostics are in that file.
The two-pass temporary registry produced a **new editor error** on the order control.
The first initializer observed the later key and threw `unexpected early registration`.
Both Lake and the stock editor accepted the file. The stress case retained the 1281 result
and the visible option. The experimental worker hid the private and runtime-only keys from
the leaf. The compile-time initializer's observation switched from true to false, matching
Lake. This worker run provides behavioral evidence only. It was not a full compiler rebuild
and the competing load precludes comparing its elapsed times.

The following command expects that diagnostic worker. It writes the evidence and then exits
nonzero if the new error is present. The first project deliberately probes an effect across
phases. Such code can observe the difference between two execution orders, without establishing
which guarantees upstream intends for arbitrary initializer effects.
This source package omits the two diagnostic worker binaries. Their saved reports can be
checked offline. For a fresh stock and candidate comparison, use the complete installations
from the [build guide](../Reproduce.md).

```sh
taskset -c 0,2 python3 -B stress.py "$stock" --worker "$worker" --early \
  --work ./scratch --out pilot.json
```

### Separate views for configuration and runtime

[dual-worker.json](dual-worker.json) records a second diagnostic worker run, on the same
nightly. Its front end consults a separate registry while raw IO retains the additional
registrations after initialization. The order case now completes. During initialization,
the compile-time observer no longer sees the private key. After import the raw lookup sees
the private key and the final runtime key. The visible setting is true and the runtime
evaluation still returns 1281.

A separate, untimed check tries `set_option auditBuried true` in a file that then reads all
4,096 generated keys through `Lean.getOptionDecl`. It checks each default against its stage
number. Lake and the second worker report exactly the expected unknown option. The worker
also reports 4,096 successful reads and the final marker. The stock worker reads all keys
but accepts the setting. The narrower view thus affects commands even in a file that still
uses the wider raw view. The raw API can expose more keys in the editor than in a build.

Replay with the second worker by omitting `--early`. The two worker experiments are
diagnostics. Neither run uses a compiler rebuilt from the final patch. The
[offline checker](confirm_stress.py) validates generated sources, the order of samples,
diagnostics, expected setup and timing summaries. It recognizes the earlier runner digest
in `pilot3.json`, whose fixtures predate the 4,096-key sweep. The current runner reproduces
that case via `--early`. Five in-memory corruptions exercise the second worker's checks.

```sh
python3 -B confirm_stress.py pilot3.json dual-worker.json
taskset -c 0,2 python3 -B stress.py "$stock" --candidate "$candidate" --pairs 6 \
  --work ./scratch --out stress-comparison.json
python3 -B confirm_stress.py stress-comparison.json
```

For a matched full build, use the second command with prefixes containing the two builds.
The initial projects each build once per arm. Only the second project repeats, with a new
server for each observation and alternating order after one warmup per arm. Its measured
interval includes server startup, initialization, elaboration and diagnostic publication.
The extra file that reads every key runs once per arm outside the measured rounds.

## Matched timing driver

To run both matched experiments together, choose a new output directory. The
[timing driver](bench.py) uses a temporary home directory, a clean environment, the two
selected CPUs and two Lean threads. It checks `ldd` resolution for the Lean and Lake
libraries and hashes both libraries and both executables before and after the experiment.
It records the two reports and a `conditions.json` file with these identities, CPU model,
affinity, UTC intervals and report digests. The driver requires distinct Linux builds with
shared libraries. Use trusted binaries.

```sh
taskset -c 0,2 python3 -B bench.py "$stock" "$candidate" --pairs 6 \
  --work ./scratch --out ./new-results
```

This is an independent AI-generated replay within the project. It has no external human review.

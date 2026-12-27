# Recovery-only experiment

**AI disclosure.** Codex generated this local experiment, tests and documentation and ran the measurements. AI cross-checks and Lean compilation were the only review. No human has reviewed the patch. It is supplied as a [standalone diff](recovery.patch) for inspection.

## Change and failure modes

The diff changes one call in [SyntheticMVars.lean](../../../src/Lean/Elab/SyntheticMVars.lean#L552-L558) during tactic error recovery. It preserves the first instantiation and structural visit. It tries a shortcut only when exactly one distinct expression metavariable remains. Every assigned pending value must be free of level holes and yield just one distinct id. The walk rejects competing assignments and must reach an open leaf. An early test can reject wide terms. An accepted path returns all the delayed heads in order, including the final open goal.

On rejection the handler continues with the original visited set and ordered ids. [MechanismRecovery.lean](MechanismRecovery.lean) shows why this matters. In the constant-function example in [Mechanism.lean](../Mechanism.lean), beta reduction drops an argument. Direct readout gives two ids, stock collection one, and restarting from the root after the initial write-backs zero.

The change adapts the first step of [CollectMVars.lean](../../../src/Lean/Meta/CollectMVars.lean#L25-L39) by Leonardo de Moura and modifies the handler by Leonardo de Moura and Sebastian Ullrich. Both upstream sources are copyright 2020 Microsoft Corporation under [Apache 2.0](../../../LICENSE). The handler would need to track future changes to the collector. The early rejection relies for performance on the shared-expression fix in [PR 17332](https://github.com/leanprover/lean4/pull/17332).

## Check the helper and proofs

From this directory, using the pinned Linux distribution on PATH, run

```sh
set -eu
T=$(mktemp -d)
export LEAN_NUM_THREADS=1 LEAN_PATH="$T"
lean -j1 -o "$T/Recovery.olean" Recovery.lean
lean -j1 -o "$T/RecoveryProof.olean" RecoveryProof.lean
lean -j1 -o "$T/RecoveryBridge.olean" RecoveryBridge.lean
for f in RegressionMatrix MechanismRecovery MechanismRepeated WideMiss WideRepeat; do
  lean -j1 "$f.lean"
done
```

The matrix compares ordered results and expression, universe and delayed assignment maps. It covers 90 graphs, three domain cases and 64 sequences tested open and solved. The two mechanism suites add 30 cases. The wide controls probe early and late misses. These tests use the separate helper module. Use the native drivers below for frontend comparisons.

[RecoveryProof.lean](RecoveryProof.lean) proves the successful recognizer returns a path to an open leaf with no repeats in either the returned ids or the pending targets. [RecoveryBridge.lean](RecoveryBridge.lean) gives a conditional bounded replay result. It assumes stability of each stuck native step and preservation of fresh singleton visits with a shared visited set. Neither assumption has been proved. The four printed axiom lists contain `propext`, `Classical.choice` and `Quot.sound`. There is no full proof of the native implementation, fallback or error handler.

## Compare native frontends

Use [Linux release artifact 17961161674](https://github.com/leanprover/lean4/actions/runs/52072485598/artifacts/17961161674) from [c2d55cda0](https://github.com/leanprover/lean4/commit/c2d55cda014646dd97e790743207ee6cdfb0f106) if available. The ZIP SHA-256 was `14f36f88fdec8da1040fdc619b81a887546f4e180b50641d5c1926dd619fe145`. Use the extracted distribution's bin directory on PATH. The [driver builder](build.py) needs Linux, Python 3.10+, symlinks, Lean sources and static libraries. It checks the generated diff and builds the original and modified handler objects against the same release libraries. The installation is unchanged.

```sh
set -eu
export LEAN_NUM_THREADS=1 LEAN_PATH=''
L=$(lean --print-prefix)
W=$(mktemp -d)
python3 -B build.py "$L" "$W/bin"
sed 's/P 1000/P 2000/' ../Failure.lean > "$W/2000.lean"
for f in "$W/2000.lean" RealFailure.lean RegressionFailure.lean BudgetFailure.lean; do
  rc=0
  "$L/bin/lean" -j1 --json --stdin < "$f" > "$W/ref" || rc=$?
  test "$rc" -eq 1
  for v in stock fast; do
    rc=0
    LEAN_PATH="$W/bin/$v" "$W/bin/$v/driver" "$L" < "$f" > "$W/$v" || rc=$?
    test "$rc" -eq 1
    cmp "$W/ref" "$W/$v"
  done
done
```

All four inputs intentionally fail. [RealFailure.lean](RealFailure.lean) uses `assumption` with no suitable hypothesis. Expect an error at line 7, the failed declaration to depend on `sorryAx` and the next theorem to use no axioms. [RegressionFailure.lean](RegressionFailure.lean) exercises five errors including split goals and partial success. [BudgetFailure.lean](BudgetFailure.lean) uses a local heartbeat check, leaving the normal budget for recovery.

## Observations on c2d55cda0

Four fresh process pairs per input alternated the two drivers in opposite orders. Both used stdin, JSON and one worker on CPU 6 of a shared WSL2 host with an i9-13900HX. The reference process checked output separately. The entries below are elapsed seconds, median [min, max]. They include startup, checking and printing.

| Input | Original driver | Candidate driver |
| --- | ---: | ---: |
| Direct failure after 2,000 introductions | 7.447 [7.330, 7.468] | 0.324 [0.315, 0.349] |
| Failed assumption after 1,000 introductions | 1.707 [1.653, 1.787] | 0.273 [0.270, 0.327] |
| Split after 250 introductions | 0.264 [0.261, 0.268] | 0.261 [0.258, 0.267] |
| Success after 1,000 introductions | 0.353 [0.348, 0.369] | 0.366 [0.352, 0.381] |

The [per-process data](processes.csv) include input and stdout hashes. Pair 0 denotes the official reference. The main series uses the size in each label. The mixed case repeats introduction, reversion and reintroduction. The local case uses `all_goals` to catch the failure. [Build identity](build.txt) includes both driver digests.

The four-pair runs showed slightly slower successful proofs and very small failures. A separate 12-pair follow-up interleaved those two inputs. Success medians were 0.359 and 0.358 seconds, with the candidate faster in 5/12 pairs. Small regressions remain possible. A late split incurs extra work before fallback. In an isolated probe at 256 introductions it increased raw heartbeats from 270,557 to 272,861. There was no full Lean rebuild, repository-wide test suite, editor latency test or evidence of generally faster successful builds.

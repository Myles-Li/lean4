# Repeated introductions and tactic recovery

These probes follow [TWal's report in Lean 4 issue 17527](https://github.com/leanprover/lean4/issues/17527). They isolate a cost that occurs even when the proof succeeds. **Codex generated and ran the tests, developed the experimental patch and drafted the notes. No human has reviewed the code or results.**

## Run on unmodified Lean

Use the Lean binary from [c2d55cda0](https://github.com/leanprover/lean4/commit/c2d55cda014646dd97e790743207ee6cdfb0f106) or [nightly-2026-12-26](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-26). From this directory, with the selected binary on PATH, run

```sh
export LEAN_NUM_THREADS=1
lean --version
lean -j1 Issue17527.lean
lean -j1 MechanismPermutation.lean
lean -j1 Mechanism.lean
```

All three should exit 0. The [recorded output](stock.txt) is from c2d55cda0. Exact raw heartbeat counts may vary with the build.

1. [Issue17527.lean](Issue17527.lean) saves the original goal, runs `repeat intro`, calls `getMVars` on that original goal and finishes the proof. The collector took 1,013,435 raw heartbeats for 501 ids and 4,027,888 for 1,001 ids. Separate calls to instantiate the first, middle and last pending targets of the longer chain, each from the same saved context, cost 7,994, 3,994 and 6. These separate calls cannot give a percentage of elapsed time.
2. [MechanismPermutation.lean](MechanismPermutation.lean) holds the root, per-head incoming counts, pending expressions and ordered result fixed. Only the assignment of the pending expressions to targets changes. For 512 delayed heads the full collector found the same 513 ids in both layouts. The 16-head layouts coincide as a negative control.
3. [Mechanism.lean](Mechanism.lean) builds three delayed links with an extra argument. When beta reduction discards it, reading stored assignments after one root instantiation returns two ids and stock Lean returns one. Keeping the argument gives three for both. The mismatch is intentional.

| Shape at 512 heads | One root instantiation | Full collection |
| --- | ---: | ---: |
| Eight equally long paths | 4,095 | 140,875 |
| One long and seven short paths | 4,095 | 1,001,931 |

The [collector](../../src/Lean/Meta/CollectMVars.lean#L25-L39) instantiates before checking the structural visitor's visited set. It then calls itself on each newly discovered delayed head's pending target. The data support repeated traversal of unresolved suffixes. They do not establish a general complexity bound.

For the failing example run `lean -j1 --json Failure.lean` separately. Expect exit 1 with one `boom` at line 7, column 2. The [outer exception handler](../../src/Lean/Elab/SyntheticMVars.lean#L552-L558) collects from the original goal when reporting and admitting errors.

## Optional experiment

[Experiment, limitations and reproduction](experiment/README.md) covers a recovery-only patch, a counterexample to restarting from the root and matched measurements. This branch leaves the compiler sources untouched. All stock checks above are independent of that experiment.

## Attribution and terms

TWal supplied the original example and identified the [DyLean workload](https://github.com/BobDyLean/dylean/blob/b4dde8696cbb1f1bd56d2154628ff8780b06a5dd/Tests/Benchmark/Step.lean#L49-L62). The small goal family follows that example. Related work includes [single-call instantiation](https://github.com/leanprover/lean4/pull/12233), [grind proof summaries](https://github.com/leanprover/lean4/pull/16129) and [search on shared expressions](https://github.com/leanprover/lean4/pull/17332).

The original code and proofs in this directory are offered under the [MIT license](LICENSE-MIT) to the extent the contributor holds rights. Original documentation is available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Cite Myles-Li, this directory title and the commit URL, and identify changes. These grants exclude third-party material. The experiment's patch and the collector code adapted in `experiment/Recovery.lean` retain [Lean's Apache 2.0 terms](../../LICENSE). The repository outside this directory is unchanged.

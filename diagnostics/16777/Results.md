# What the freshness check actually covers

## The missing case

The [original report](https://github.com/leanprover/lean4/issues/16777) and the new failure are opposite sides of one choice of roots. In the small project, `A` is the only default target. The selected `B.Target` imports `B.Leaf` and neither module is reachable from `A`. The first version of `valB` returns `1`. The second returns `leaf`, which is defined in `B.Leaf`. Both have type `Nat`. There is no `open`, tactic, missing import or edit to the header.

| State at preview | Stock Lake | Candidate |
|---|---|---|
| Only `B.Target` built, import unused | Rejects on `A` | Reports the unused import and leaves `A.olean` absent |
| Both current, import unused | Reports it | Reports it |
| Only the body changed, defaults current | Still recommends removal. `--fix` deletes the import | Names stale `B.Target` and stops before edits |
| Rebuilt with `valB := leaf` | Keeps the import | Keeps the import |
| Forced while stale | Gives the old advice | Gives the old advice |

The [stock transcript](logs/stock-1227.log) includes the one-line deletion and the next build error. A preview with a finding and a failed check both return **1**. The diagnostic distinguishes them. The bad `--fix` returns **0**. The [short standalone transcript](logs/draft.log) additionally checks the edited file directly with Lean immediately before and after applying the suggestion. Both examples fail on the identifier `leaf`, at different lines because one includes blank lines.

[Four official binaries](versions.md) reproduce both directions. The [paired test](logs/scope.log) compares the rebuilt front ends on the same files, checks the default and selected build requests separately, and verifies an actual valid automatic fix as well as a rejected stale one.

## From source to observable behavior

1. [The CLI](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/CLI/Main.lean#L1398-L1421) records positional module names for analysis. When none are given, it uses workspace default roots. The original freshness check always passes an empty list to [target parsing](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/CLI/Build.lean#L224-L232), which resolves the package's default build targets. [`checkNoBuild`](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/Build/Run.lean#L439-L453) runs the resulting jobs with building disabled.
2. [Shake](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/CLI/Shake.lean#L697-L755) imports the requested modules from the compiled search path. It calculates dependencies using [constant types, bodies and recorded uses](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/CLI/Shake.lean#L257-L275). It separately reads current source headers. This allows the old body and current file to be used together. With [automatic editing](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/CLI/Shake.lean#L754-L797), the recommendation changes the current source.
3. The [experimental change](shake.patch) keeps the explicit names separately. An explicit root must resolve through `ws.findTargetModule?`. Its `mod.olean` request goes into the existing `buildSpecs` and `checkNoBuild` path. The error hint points to a module build, for example `lake build +B.Target`. No arguments retain the old default-target check. `--force` skips the entire gate as before. Neither the analysis nor the editing algorithm changes.

Two tempting shorter changes have distinct problems. [Unqualified target resolution](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/CLI/Build.lean#L131-L142) prefers declarations and packages. In the [upstream fixture](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/lake/tests/shake/input/lakefile.toml) the library `Main` has both `Main` and `DepMain` as roots. Only the first was built. Separately, `+M` selects a module but [normally requests IR](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/CLI/Build.lean#L70-L77). With `compiler.postponeCompile = true`, building just `+B.Target:olean` produced four oleans and no corresponding IR in our chain. The full `+B.Target` check failed on `B.Base:irArts`. Both `:olean` and `:elabArts` checks correctly went **0 → 3 → 0** on the original, edited and rebuilt source. The candidate accepted the complete elaboration outputs, caught the edit to transitive dependency `B.Leaf`, and accepted the rebuild. See [stock](logs/postpone-stock.log) and [candidate](logs/postpone-candidate.log), 41 commands each.

## Why one unchanged file fooled our first test

Our first harness rejected a successful rebuild because it required the SHA-256 of `B/Target.olean` to change. That assumption was wrong. With `module`, the ordinary `public def` used here exposes the name and signature while its value can remain hidden. See [Lean's module documentation](https://lean-lang.org/doc/reference/latest/Source-Files-and-Modules/), [the exported view](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/Lean/AddDecl.lean#L226-L230) and [the cumulative artifact levels](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/Lean/Environment.lean#L2504-L2517). Shake passes `isExported := true` to the loader and leaves [the global level](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/Lean/Environment.lean#L2576-L2587) at its private default. The [Lake olean facet](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/lake/Lake/Build/Module.lean#L1424-L1442) goes through elaboration artifacts. A check of that facet cannot be replaced with a comparison of a single file's digest.

| Body-only edit from `1` to `leaf` | Public `.olean` | `.olean.private` and `.olean.server` | `.ir`, `.ilean`, C and trace | `.ir.sig` |
|---|---|---|---|---|
| Ordinary definition, private import | Same | Changed | Changed | Same |
| Ordinary definition, public import | Same | Changed | Changed | Same |
| `@[expose]` definition, public import | Changed | Changed | Changed | Same |

These are observations for [three specific modules](bodyedit.py). A separate ordinary importing module tried `rfl` for each public-import case. Only the exposed definitions unfolded in that test, before and after the edit. The [transcript](logs/bodyedit.log) includes the intended failures. No conclusion requires all body edits to change a particular file in every Lean release.

The [revised check](scope.py) compiles a byte-identical copy of the edited source under a fresh module name. Its importer evaluates `valB` to **7**. A separate importer still obtains **1** from stale `B.Target` and obtains **7** after rebuilding. Separate importers avoid adding a meta import for evaluation to the module under test. We compare all eight selected outputs across the stale check, inspect the private data after rebuilding, rerun `--no-build +B.Target:olean`, and require the explanation naming the reference from `valB` to `leaf`. This distinguishes the current source, the loaded implementation and the dependency report.

## Independent checks

- [Two roots](independent.py) uses different names and edits only `Check.Bridge`, imported by the second root. The [stock edit](logs/independent.log) breaks compilation. The candidate leaves all source bytes unchanged. Manually making the same deletion also fails, and a rebuild restores the correct explanation. [Passing stock as the candidate](logs/negative.log) fails the test as intended.
- The new upstream test [fails on stock](logs/red.log) at the unrelated `DepMain` check. Applying [only its second hunk](logs/red-second.log) separately shows a real deletion and a failed rebuild on `valueB`. The [full patched test](logs/green.log) passes, including a byte comparison before and after the rejected edit. The unchanged `shakeAddDownstream` test passes on [stock](logs/downstream-stock.log) and [the candidate](logs/downstream-trial.log), including expected rewrites, rebuilds and invalid arguments.
- [Empty defaults](logs/empty.log) show why `B` and `B.Target` are different inputs. [Shake preserves a nested import](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/CLI/Shake.lean#L519-L527) in the parent. The sibling module can exhibit the stale deletion. Without positional names, both versions reject the absence of applicable defaults. On this build an empty `lake build --no-build` warns and returns zero. Its warning explicitly anticipates a future change.
- [`--only`](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/CLI/Shake.lean#L450-L452) restricts minimization. It does not supply analysis roots. With an explicit root, the candidate still checks that root even if `--only` names another module.

### Repeating the two additional negative controls

The full runner starts the modified upstream test on stock and expects it to stop at the first new check. The [separate stock run](logs/red-second.log) starts with only the second change so that it reaches the automatic edit. To reproduce the exact patch used in that run, filter this package's `regression.patch` as shown below. Its SHA-256 appears at the top of the transcript. Apply that output alone in a fresh temporary checkout at the pinned commit, then follow the test, diff and rebuild commands in the transcript.

```sh
sed -n '1,3p;/^@@ -19,/,$p' regression.patch | sed 's/^@@ -19,6 +26,21 @@/@@ -19,6 +19,21 @@/'
```

For the [independent negative control](logs/negative.log), pass the same stock Lake executable in both positions. With the absolute December 27 installation path in `L`, run `LEAN_NUM_THREADS=1 python3 -B independent.py "$L/bin/lake" "$L/bin/lake" "$PWD"` from a writable directory containing this script. Expect an assertion reporting the missing suggestion for `Check.Seed` when the second run instead stops at `Idle`.

## Build provenance and cost

Linux x86-64 on WSL2, Ubuntu 22.04.3, Python 3.10.12, `LEAN_NUM_THREADS=1`. The [source archive](https://codeload.github.com/leanprover/lean4/tar.gz/10a199ed5bdc1a997d2c8f9775cda8db49d1159e) had SHA-256 `923c76b9b8c642d1021b5301f998ce38e59398852b01c692961aadb2099676bf`. The pinned master differs from the December 27 nightly by [a CI workflow change](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e). A local comparison matched the 178 Lean files under `Lake/` and the two top-level files `Lake.lean` and `LakeMain.lean` in these trees.

[build.sh](build.sh) recompiles `Lake/CLI/Main.lean` and the unchanged `LakeMain.lean` into C using the release's imports and public interface. It links the two explicit objects ahead of the release libraries with `leanc -O1`. [The native build](logs/build.log) produced a matched original and patched executable. The separately built candidate used with the release in the independent, deferred and upstream checks had the same SHA-256 as the paired patched executable. The binaries share a version banner. The scope test used the paired front ends, with executable and library files cached in memory. The other four-version controls used the released binaries. No toolchain bootstrap, whole-repository test suite, macOS or Windows native run was performed.

The [full replay](logs/replay.log) ran the packaged scripts and patches from a fresh directory on the pinned December 27 installation. The runner rebuilt both front ends and finished with `PASS clean replay full`. Its one expected nonzero child status was the new upstream regression stopping at `DepMain` on the original. The four-version comparison, isolated second hunk, stock-as-candidate negative control and exact standalone example were separate runs. Paths in the saved transcript are abbreviated.

With both targets current, four warm `shake B.Target` previews per binary alternated order in pairs. Times below are process wall times in seconds, including workspace loading, checking and analysis. Each run used one logical CPU. Other work on the host varied.

| Run | Rebuilt original, median (range) | Candidate, median (range) |
|---|---|---|
| [Paired test](logs/scope.log) | 3.9518 (3.9226–4.1721) | 4.3432 (4.2383–4.4382) |
| [Fresh full replay](logs/replay.log) | 3.6100 (3.4758–3.6145) | 3.5600 (3.4942–3.6254) |

The original checked trivial `A` while the candidate checked a two-module chain. The order of the medians reversed between runs. These samples do not establish a speedup or a consistent overhead. They cannot isolate the cost of dispatch or predict performance on a large workspace. Both logs also record individual durations for failure paths.

## Boundaries and practical advice

* **A real compatibility change.** With `LEAN_SRC_PATH` pointing at the release sources, stock `shake Init.Prelude` completed. The candidate returned an unknown-module error because the module was outside the workspace. Both forced previews completed. There is no Lake freshness guarantee for search-path-only roots. A maintainer should decide how to handle them. Silently skipping unresolved roots would leave part of a mixed request unchecked.
* A declared library prefix with a missing file still fails, with an earlier missing-source diagnostic. A malformed body is rejected as stale, and a real build reports the offending identifier. Supplying a bad second root prevents even an otherwise valid first-root edit. A configured executable root passed without linking the executable. The preview tests also distinguish a missing parent file, a real parent, a stale sibling and duplicate roots.
* This change retains the existing no-argument default build behavior, including any extra default targets. It leaves `--force` as an explicit opt-out. It does not resolve [#12832](https://github.com/leanprover/lean4/issues/12832), [#17017](https://github.com/leanprover/lean4/issues/17017), ambiguous search paths, a concurrent source edit after validation, or the correctness of all import suggestions. The normal Lake checks can consult caches. An unchanged set of observed files is a local observation, not a global guarantee of no file activity.
* For unpatched Lake, explicitly rebuild all selected roots first, for example `lake build +B.Target`. On versions with this bug the default targets may also need building. Preview before editing, inspect the diff and rebuild afterwards. Building only the defaults or adding `--force` does not establish freshness for a non-default module. In the candidate's hint, `+<module>` is a placeholder. Substitute an actual module name for each requested root.

These are engineering tests. The small Lean examples check compilation, evaluation and definitional visibility. They do not constitute a formal proof of the patch.

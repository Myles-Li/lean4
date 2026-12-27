# Prior work on the scope of `lake shake` checks

At the pre-publication check on 2026-12-27, [Lean 4 issue #16777](https://github.com/leanprover/lean4/issues/16777) was open with no comments or linked development branches or pull requests.

## What was already known

On 2026-11-26, **jsmorph** showed that `lake shake S.B` can stop at unbuilt `S.C` even after `lake build S.B` succeeds. The report identified `parseTargetSpecs ws []` and explained that `--force` skips the check altogether. It also separated an unused `open` case covered by [#12832](https://github.com/leanprover/lean4/issues/12832).

There are earlier reports and workarounds.

- On 2024-03-21, [digama0 warned about incorrect results from stale oleans](https://github.com/leanprover-community/mathlib4/issues/11554#issuecomment-2011161191) in a discussion of the older `lake exe shake`.
- On 2026-05-16, [Michael Stoll described the broad check on Zulip](https://github.com/leanprover-community/archive/blob/4a4a212bfcfdc1bd0bc5c675224bb8476fc6a5b7/zulip_json/287929-mathlib4/shake.20without.20--add-public.json#L267-L277). His subsequent per-module experiment explicitly used `--force`.
- On 2026-11-02, [PerAlexandersson’s workaround for split CI in RealRooted](https://github.com/PerAlexandersson/RealRooted/pull/2388) was merged. The [script](https://github.com/PerAlexandersson/RealRooted/blob/bf0e46f0ccc9ecd87cc706f91a09cd23cdae4f05/scripts/check_private_imports.py#L83-L90) used `--force` for scoped runs where each job had built its own selected modules and dependencies.

## Source history

The [standalone script in Kha’s #10575](https://github.com/leanprover/lean4/blob/fd3f51012f0411701e1f1b7aa64eb1a2f09df6ad/script/Shake.lean#L489-L513) already ran `lake build --no-build` without module arguments on 2025-09-28. [kim-em’s #11921](https://github.com/leanprover/lean4/blob/99b26ce49e8071d541692eb52a86731f6addd28a/src/lake/Lake/CLI/Main.lean#L777-L786) brought the command into Lake on 2026-01-19 with an empty target list for the check.

The same split between selected modules and checked targets appears in [v4.36.0](https://github.com/leanprover/lean4/blob/611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9/src/lake/Lake/CLI/Main.lean#L1196-L1206), [nightly-2026-11-25](https://github.com/leanprover/lean4/blob/b8d19876fd6ac4219123dced4eaa29f43b87e2b9/src/lake/Lake/CLI/Main.lean#L1281-L1291), [nightly-2026-12-26](https://github.com/leanprover/lean4/blob/7ce91483473c10498e939add51e96b26f0008bbb/src/lake/Lake/CLI/Main.lean#L1406-L1419) and [master at 10a199ed](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/lake/Lake/CLI/Main.lean#L1406-L1419). The last two share the same `Main.lean` blob. The [nightly-2026-12-27 tag](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-27) resolves to [c2d55cda](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/lake/Lake/CLI/Main.lean#L1406-L1419). The checked `master` was exactly one commit ahead. [That commit, #17553](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e), changed only `.github/workflows/ci.yml`. These are source comparisons. They do not date the first failing binary.

Nearby merged changes include [`--only` (#12682)](https://github.com/leanprover/lean4/pull/12682), [`--explain` (#13740)](https://github.com/leanprover/lean4/pull/13740), [downstream imports (#15630)](https://github.com/leanprover/lean4/pull/15630) and [sandbox support (#16740)](https://github.com/leanprover/lean4/pull/16740). The [upstream Shake test](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/lake/tests/shake/test.sh#L11-L31) builds the default targets before checking explicit modules.

## Related changes and limits

On 2026-09-18, [tydeu’s #14906](https://github.com/leanprover/lean4/commit/44e28ae75d359eac3d177821c7c3d689fa1c689d) separated elaboration (`elabArts`) from IR generation (`irArts`). On 2026-12-03, [Kha’s #15576](https://github.com/leanprover/lean4/commit/d32dcc577ae22300b8a808400100d21525a51230) allowed modules with postponed compilation to elaborate without waiting for IR from plain imports. These changes matter when choosing a check. On nightly-2026-12-27, [`+M:olean` uses `elabArts`](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/lake/Lake/Build/Module.lean#L1424-L1442) and [the default facet for `+M` uses `irArts`](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/lake/Lake/CLI/Build.lean#L70-L77). The distinction can matter even when all the necessary oleans exist.

Lake’s [`findTargetModule?`](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/lake/Lake/Config/Workspace.lean#L276-L290) searches workspace packages for a buildable module. Shake [loads modules by name through Lean](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/lake/Lake/CLI/Shake.lean#L699-L710). A module on the search path need not be a Lake target, so checking targets raises a separate compatibility question.

In [#17017](https://github.com/leanprover/lean4/issues/17017), opened on 2026-12-07, david-christiansen reported that Shake could fail to locate oleans after local cache hits. The report used no explicit module and found that `LAKE_RESTORE_ARTIFACTS=1` helped. [#13949](https://github.com/leanprover/lean4/commit/78826043f2236359986a9fc5affd1d3276aeccc6) introduced that setting. At review time #17017 remained open with no comments or linked PR.

## What this investigation adds

The distinguishing test reverses the freshness conditions. Keep the default targets current, edit an explicitly selected module outside their dependency closure so that it now needs an import, and invoke Shake without `--force`. Compare the suggestion, the actual `--fix` edit in a disposable copy and the next build with a control that rebuilds the selected module first. The example omits `open` statements. The deferred-code-generation control explicitly sets `LAKE_ARTIFACT_CACHE=false`.

## Search limits

The review covered the issue and comments, open and closed Lean issues and PRs, merged changes, commit messages, public GitHub results outside Lean including mathlib, and the public Lean Zulip archive. Searches included `16777`, `parseTargetSpecs`, `shake` in titles, and `lake shake` paired with `default targets`, `no-build`, `out of date oleans`, `stale oleans`, `--fix` or `--force`. A second pass searched for `shake` alongside `mod.olean`, `compiler.postponeCompile`, `not a target`, `unknown module` and `LAKE_RESTORE_ARTIFACTS`, checked `default targets` with `--fix`, and traced `elabArts` and `irArts` through commit history. No matching upstream fix or public reproduction of that exact unforced edit sequence surfaced. Search indexes can miss fork branches, unpublished patches, private discussions and reports using different terms.

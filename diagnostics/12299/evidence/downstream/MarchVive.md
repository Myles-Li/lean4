# Vive on the two March toolchains

This is a **post hoc comparison**. We had already seen the [December Vive results](MAINLINE.md) and the [March isolated fragment comparison](README.md#historical-comparison). The Vive source was fixed before the December tests. These replays use the same files, variants and flags. They are separate from the earlier selection and cannot estimate the effect on all projects.

| Toolchain | Recorded release and commit | Original files | Minimal port | Strict variants |
|---|---|---|---|---|
| Base | Lean 4.30.0-nightly-2026-03-05, [333ab1c6](https://github.com/leanprover/lean4/commit/333ab1c6f0ce11f33551d6a736054cb72812cad9) | [Base raw](prbase-vive.json) | [Base port](prbase-vive-port.json) | [Base strict](prbase-vive-strict.json) |
| [Draft #12703](https://github.com/leanprover/lean4/pull/12703) | Lean 4.30.0-pre, [035baff7](https://github.com/leanprover/lean4/commit/035baff73b4071e9dfd7c70810fe85a274ab3080) | [Draft raw](pr-vive.json) | [Draft port](pr-vive-port.json) | [Draft strict](pr-vive-strict.json) |

The [Vive tree at 578b8cbd](https://github.com/vive-code-lang/vive/tree/578b8cbd47a40c5ce46f0ed8293ec93e4bf4254b/core/Vive) targets [Lean 4.19.0](https://github.com/vive-code-lang/vive/blob/578b8cbd47a40c5ce46f0ed8293ec93e4bf4254b/core/lean-toolchain). See [sources.json](sources.json) for Git blob IDs and [NOTICES.md](NOTICES.md) for licensing. The JSON records include input SHA-256, complete compiler version, flags, exit code, warning and error counts, and diagnostics. All results use `-j1`.

## Unchanged sources

Both toolchains have identical outcomes and diagnostics on **all seven records**. The three dependencies Pack, PackProof and Unread pass without warnings. Of the four targets, one passes, one fails and two are blocked. No warning is emitted.

| Target | Base exit | Draft exit | Diagnostic |
|---|---:|---:|---|
| Cursor | 0 | 0 | None |
| Operations | 1 | 1 | Three errors. Unknown `Subarray.size` at 147:20 and a remaining size goal, then a fold type mismatch at 151:2 |
| Rotation | 1 | 1 | Missing Operations module at 2:0 |
| IndexedBuffer | 1 | 1 | Missing Operations module at 2:0 |

**Cursor is the only originally successful target.** In particular, [its original suffix proof](https://github.com/vive-code-lang/vive/blob/578b8cbd47a40c5ce46f0ed8293ec93e4bf4254b/core/Vive/Core/Compaction/Cursor.lean#L45-L55) remains warning-free on the draft. The behavior of the separate December pre-rule experiment cannot be attributed to the March draft.

## Minimal dependency port

The existing `vive-port` group changes only the [two Subarray proofs](https://github.com/vive-code-lang/vive/blob/578b8cbd47a40c5ce46f0ed8293ec93e4bf4254b/core/Vive/Core/IndexedBuffer/Operations.lean#L143-L151) in Operations and adds axiom queries there. It keeps the original slice arguments in all four files. All **four targets and three dependencies** now exit 0 on each March build. Their diagnostics match across all seven records. Both report a single unrelated unused `Array.getElem?_replicate` hint at IndexedBuffer line 46. This replay uses ordinary warnings.

## Unchanged December strict scripts on March

We kept the [five variants per module](MAINLINE.md#a-separate-port-to-reach-the-blocked-proofs) without a March-specific port. Each set of 25 records includes the staged helper, four support builds and twenty strict client runs. The helper and all support builds pass on both versions. All client warnings are errors. Two of the four modules already fail with the old slice proofs under this harness. Operations uses the December replacement `ite_eq_left`, unknown in March. IndexedBuffer also rejects `simpa using!`. We retain these failures and exclude those two modules from conclusions about slice proofs.

| Variant | Base passes out of four | Draft passes out of four | Outcomes on the two comparable clients |
|---|---:|---:|---|
| Old | 2/4 | 2/4 | Cursor and Rotation pass on both |
| Compact | 2/4 | 0/4 | Both fail on the draft |
| Short | 0/4 | 1/4 | Cursor gains a pass. Rotation fails on both for different reasons |
| Import | 2/4 | 2/4 | Both pass after importing and opening the staged aid |
| Use | 2/4 | 1/4 | Cursor passes on both. Rotation fails on the draft |

The shorter Cursor proof succeeds on the draft. Keeping the compact variant's explicit length hint instead causes an unused-argument error. In [Rotation](https://github.com/vive-code-lang/vive/blob/578b8cbd47a40c5ce46f0ed8293ec93e4bf4254b/core/Vive/Core/IndexedBuffer/Rotation.lean#L23-L39), the short proof leaves a redundant suffix take on the base. The draft removes that take but keeps two interval expressions as `cells.toList.extract cut stop` and `cells.toList.extract first cut`. The other side of the equation uses explicit takes and drops. The compact and explicit pre-rule variants leave the same interval mismatch on the draft. The old script still supplies `List.extract` and passes. These strict regressions concern edited proof variants.

## Replay

Use the [March binaries](../../REPLAY.md#reproduce-the-earlier-versions-separately) as `BASE` and `HEAD`. Run in this directory with an empty writable `WORK` directory or the existing verified source cache and fresh result paths. The strict group also uses the [staged module](../fix/staged/ArraySlice.lean) with SHA-256 prefix `fc86fd89`.

```sh
python3 -B replay.py --group holdout --lean "$BASE" --cache "$WORK" --fetch --download-only
for group in holdout vive-port vive-strict
do
  case "$group" in
    holdout) tag=vive ;;
    *) tag=$group ;;
  esac
  for label in prbase pr
  do
    case "$label" in
      prbase) lean=$BASE ;;
      pr) lean=$HEAD ;;
    esac
    out="$WORK/$label-$tag.json"
    python3 -B replay.py --group "$group" --lean "$lean" --cache "$WORK" --output "$out"
    python3 -B verify.py "$label-$tag.json" "$out"
  done
  python3 -B verify.py --changes "$WORK/prbase-$tag.json" "$WORK/pr-$tag.json"
done
```

Expected changed records are 0/7 for unchanged sources, 0/7 for the minimal port and 6/25 for the strict harness. A changed record includes any difference in diagnostics, even when both exits are 1.

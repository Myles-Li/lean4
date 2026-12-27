# A later declaration can change an earlier header in Lean 4

Copy the [seven-line example](Stock.md) into a Lean file. Open it, wait for diagnostics and insert `public ` on the second definition. An affected server misses the error in the first definition. Start a fresh session with the modifier present, then remove it. The error now persists on valid text. A body edit leaves the stale result in place. Renaming the first definition clears it.

[hargoniX's report](https://github.com/leanprover/lean4/issues/10348) already suggests a role for the later public declaration and describes false errors after closing a mutual block. The small example keeps the block length fixed. It needs neither partial definitions nor recursion. On Linux x86-64 with [nightly 2026-12-27](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-27), set `LEAN` to the absolute path to `bin/lean` and run the following from `diagnostics/10348/` with a fresh output directory. Use Bash and Python 3.10 or newer. For isolation you can copy this directory out of the checkout first.

```sh
sha256sum -c SHA256SUMS
bash run.sh "$LEAN" affected before
```

The command checks the 43-version [core replay](replay/README.md) and six deletion and reinsertion directions. A zero exit means the specified affected behavior was reproduced. See [matched builds and tests](Reproduce.md) to check the experimental [single-file change](fix/shared.patch). The most focused upstream test is [issue10348.lean](upstream/tests/server_interactive/issue10348.lean) with [this expected output](upstream/tests/server_interactive/issue10348.lean.out.expected). It can be used independently of the patch.

The [experimental patch](fix/shared.patch) is included for discussion. This commit leaves the compiler sources unchanged. Codex generated and ran the tests and wrote the patch and documentation. The code and results have not been reviewed by a human. See [attribution and licenses](Attribution.md).

## What fails

[Header selection](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/MutualDef.lean#L1588-L1657) offers saved results for an unchanged prefix. Yet [before checking the first type](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/MutualDef.lean#L1254-L1269), Lean expands all the names, tags the environment and selects the exporting mode for the whole group. Restoring an earlier header can restore the previous environment and message log. This explains how a diagnostic for the right document version can describe the wrong state.

* On a separate [instrumented document](reuse/probe.py), the last header ran after insertion and read `isExporting = false`. After removal it ran and read `true`. A change to the first name forced new checks with the expected readings. When the only use of the private alias in the block is in the edited header, removal can also leave a false error [after the block](upstream/extra/server_interactive/issue10348Suffix.lean).
* At fixed length a later [name change](upstream/extra/server_interactive/incrementalMutualNames.lean) can affect which names may be auto-bound in earlier types. A `protected` edit can affect lookup outside the block. Comparing only the exporting flag misses both examples.
### Separate case involving deletion

A [separate deletion](boundaries/TAIL.md) changes what Lean prints and reduces without any error. With `f := g`, `g := 1`, `h := 2` and unused `k`, removing or commenting out `k` gives `f := h` and 2. A fresh check gives `f := g` and 1. The [local-context probe](reuse/auxiliary.py) records the original identifier for `g` assigned to `h` after deletion. The probe in the body of `f` does not execute again. This extends the unknown-free-variable examples in [#8223](https://github.com/leanprover/lean4/issues/8223) and [#9858](https://github.com/leanprover/lean4/issues/9858). It requires no visibility change. The observed equality checks follow the definition seen by the worker. These results give no evidence of a kernel contradiction.

## What the change does

A length mismatch prevents header reuse. For a group of two or more, the comparison records each declaration's modifier syntax, kind and declaration ID from the parsed view, including generated instance names. If a proper nonempty prefix matched, the code compares those inputs across the group in order, ignoring positions only in this secondary comparison. A changed shared input clears old offers while preserving the new reporting promises. The original stricter syntax and position checks still govern every reused header. A singleton retains its original key. The old tree receives a cancellation request on the first mismatch. The separate post-body cancellation stays in place.

Checking length alone fixes the reporter's split edit and the deletion example, but misses both directions of the fixed-length visibility edit. Demanding that every header match corrects the selected examples at the cost of failing Lean's existing [incrementalMutual test](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/server_interactive/incrementalMutual.lean). These comparisons used separately relinked workers. The final candidate below was also built into stage 1.

## Results on both sides

The original edit reproduces on the reported [2025-09-10 nightly](https://github.com/leanprover/lean4/commit/fc6a6cc4e2ed529abacae437447ef5206527a370) with `-Dexperimental.module=true` for standalone files. The full 51-version comparison used [2026-12-26](https://github.com/leanprover/lean4/commit/7ce91483473c10498e939add51e96b26f0008bbb), [2026-12-27](https://github.com/leanprover/lean4/commit/c2d55cda014646dd97e790743207ee6cdfb0f106) and a source build of [10a199ed](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e). Each unmodified build had the same 16 discrepancies. The table compares the source build before and after the change.

| Check | Stock | Patched |
|---|---:|---:|
| Core replay, versions disagreeing with fresh diagnostics | 14 / 43 | 0 / 43 |
| Same replay including the original issue, versions disagreeing | 16 / 51 | 0 / 51 |
| Different texts with CLI and fresh diagnostics in agreement | 21 / 21 | 21 / 21 |
| Visibility, naming and control edits, differing directions | 14 / 26 | 0 / 26 |
| Deletion series, differing directions | 5 / 16 | 0 / 16 |
| Additional cases including generated names, differing directions | 7 / 16 | 0 / 16 |
| Five new interactive tests passing | 0 / 5 | 5 / 5 |
| Unchanged interactive tests passing | 167 / 167 | 167 / 167 |
| Selected unchanged elaborator tests passing | 20 / 20 | 20 / 20 |

The default replay runs without issue text. Adding the original input separately expands the same set of histories from 43 to 51 versions. The 21 batch results and fresh diagnostic arrays remained unchanged. Of the 51 document versions (16 opens and 35 edits), only the 16 discrepant ones changed their diagnostics. The seven unchanged runner controls are included in the 167. Counts overlap across rows. These selected histories cannot estimate how often this happens in a project.

## Reuse and cost

On three declarations the patched build ran no header probes for an equal-width body edit. Growing the first body reran only the last two headers. Changing only the last type reran just that header. Renaming the last definition, changing its visibility or removing it reran all surviving headers. This includes some harmless modifier changes. Storing the extra syntax and relying on the first child of the header reference are implementation trade-offs.

Median local edit-to-diagnostics times in milliseconds, with the report delay set to zero. Each combined row uses 40 samples per build over four sessions. The final row isolates 20 forward edits. These valid documents have no intentional errors.

| Edit | Stock | Patched |
|---|---:|---:|
| Single definition, body | 7.81 | 7.98 |
| Recursive pair, last body | 17.89 | 18.06 |
| 32 declarations, first body, equal width | 48.82 | 48.81 |
| 32 declarations, last body | 43.52 | 44.01 |
| 32 declarations, last type | 48.25 | 48.99 |
| 32 declarations, toggle last visibility | 48.18 | 50.76 |
| Delete the last of 32 | 42.74 | 49.03 |

The deletion cost was visible across all four session pairs. With the default report delay, the combined deletion and undo medians were 212.13 and 212.48 ms respectively (eight samples each). These measurements include client and scheduling costs. There were individual outliers above 200 ms. They establish neither a general slowdown bound nor a speedup. The probes give stronger evidence of which elaborators actually ran. No project-scale timing, exhaustive race testing, full Lean test suite or proof of cache correctness is claimed.

The optional [Ruby client](audit/probe.rb) was run on both December nightlies and six separately relinked experimental workers. Its independent live checks were not repeated on the two full source builds. The matched-build comparisons above use the Python clients and Lean's interactive test runner.

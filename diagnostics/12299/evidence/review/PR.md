# A matched comparison for datokrat's draft #12703

[PR #12703](https://github.com/leanprover/lean4/pull/12703) already produces
the requested short suffix. It also chooses to keep `List.extract` as a
primitive in the simplifier and supplies a substantial API for that choice.
For example, the draft closes
`(l.extract i j).drop k = l.extract (i + k) j` with plain `simp`.
It stops closing `l.extract i j = (l.drop i).take (j - i)` the same way.
Explicit rewriting by `List.extract_eq_take_drop` works on both versions.

The [comparison with the pinned mainline](https://github.com/leanprover/lean4/compare/10a199ed5bdc1a997d2c8f9775cda8db49d1159e...035baff73b4071e9dfd7c70810fe85a274ab3080)
and [comparison with the PR's recorded target](https://github.com/leanprover/lean4/compare/007e082b1c04e2d2e168d146405f39e947412124...035baff73b4071e9dfd7c70810fe85a274ab3080)
both give **333ab1c6** as the merge base. The PR side contains 15 commits
and changes 23 files. See the [GitHub comparison metadata](pr-history.json).
The tested pair is the merge base and the PR head, both official Linux x86-64
release builds. The observations concern the whole change.

| Fixed input group | Base 333ab1c6 | Head 035baff7 |
|---|---:|---:|
| Long right sides in seven constructed contexts | 3/7 | 0/7 |
| Old expressions using extract or its expansion | 6/6 | 1/6 |
| List extract compositions and observations | 1/8 | 8/8 |
| Array operations including two round trips | 0/6 | 4/6 |
| Controls including explicit rewrites | 4/4 | 4/4 |

The first row is a subset of the 16 [independent checks](Checks.lean).
In that file, the one-sided shape tests change from long to short for drop
and from a bound containing `min` to a plain take after drop. A following
explicit rewrite of the deleted take loses its target. The three previously
closing long right sides used `push`, `map` or `List.toArray`. The
[conjunction](Contract.lean) fails on both builds for different reasons.
Only its final long equality fails on the draft.

The last four rows partition 24 [additional probes](PR12703.lean) selected
after reading [the draft's List lemmas](https://github.com/leanprover/lean4/blob/035baff73b4071e9dfd7c70810fe85a274ab3080/src/Init/Data/List/Extract.lean)
and [Array lemmas](https://github.com/leanprover/lean4/blob/035baff73b4071e9dfd7c70810fe85a274ab3080/src/Init/Data/Array/TakeDrop.lean).
The sole surviving old expression in that group uses `simpa using h`.
Both round trips fail on both builds. [Two migration examples](Migration.lean)
pass on both. These selected counts cannot estimate downstream incidence.
They are separate from the bounded chain survey and from performance tests.

## Recheck

Use the Linux tarballs in the [2026-03-05 nightly](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-03-05)
and [PR release](https://github.com/leanprover/lean4-pr-releases/releases/tag/pr-release-12703-035baff)
in separate directories. Set `BASE` and `HEAD` to the respective absolute
paths to `bin/lean`. The launchers have identical SHA-256 digests. Compare
`--version` and the archive hashes. SHA-256 for the base and head tarballs,
in that order, was

```text
1a0942f5943b31d6567cbdd393bb4bb051492614f1aa0ccf482bc2feee18340e  lean-4.30.0-nightly-2026-03-05-linux.tar.zst
1d07d10f0fc76e5d8c65eaa855e012178b6f524fd1c1033286f7e8b8eba19935  lean-4.30.0-pre-linux.tar.zst
```

From this directory run under Bash with Python 3.9+.

```sh
set -euo pipefail
unset LEAN_PATH LEAN_SYSROOT
out=$(mktemp -d)
python3 -B review.py "$BASE" observe > "$out/prbase-checks.json"
python3 -B review.py "$HEAD" observe > "$out/pr-checks.json"
python3 -B pr.py "$BASE" > "$out/prbase-extra.json"
python3 -B pr.py "$HEAD" > "$out/pr-extra.json"
python3 -B pr_summary.py "$out" | diff -u pr-summary.txt -
```

Each case runs alone with `lean -j1 --stdin` and default `Init`. The two
drivers recognize expected Lean failure modes. To check only the retained
source digests, versions and results, run `python3 -B pr_summary.py` and
compare with [the summary](pr-summary.txt). Full diagnostics are retained
for the [base checks](prbase-checks.json), [draft checks](pr-checks.json),
[base extra probes](prbase-extra.json) and [draft extra probes](pr-extra.json).
Codex performed the comparison. No human review is claimed.

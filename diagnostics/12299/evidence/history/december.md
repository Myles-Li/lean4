# Which Batteries checkout targets the December nightly?

The `bump/v4.39.0` branch at [eeea0b81](https://github.com/leanprover-community/batteries/commit/eeea0b81360cb5a05ee32301845ca71d0144fe0b) pins **Lean nightly-2026-12-26**. Its second parent is Batteries `main` at [3424b3f2](https://github.com/leanprover-community/batteries/commit/3424b3f227fd2cd7257cfb26a7f5ad44a6c0a470), which pins **v4.38.0-rc2**. These are two versions of one project. The relevant array proofs are identical. See the [build and client audit](batteries.md) for the observed outcomes.

| Batteries checkout | Lean pin in source | Relationship to the rebuilt Lean |
| --- | --- | --- |
| `current` at `3424b3f2` | v4.38.0-rc2 | Cross-version test |
| `bump` at `eeea0b81` | nightly-2026-12-26 at `7ce91483` | The pinned nightly bootstraps the rebuild. The rebuilt source is 23 commits ahead. |

The [Batteries comparison](https://github.com/leanprover-community/batteries/compare/3424b3f227fd2cd7257cfb26a7f5ad44a6c0a470...eeea0b81360cb5a05ee32301845ca71d0144fe0b) and the two local archives agree on the eight changed files among 325 regular files per tree. Six library files in Bool, Char, Fin, Float and Nat change, plus a diagnostic expectation and the toolchain pin. The [theorem](https://github.com/leanprover-community/batteries/blob/3424b3f227fd2cd7257cfb26a7f5ad44a6c0a470/Batteries/Data/Array/Lemmas.lean#L47-L49) and [scan proofs](https://github.com/leanprover-community/batteries/blob/3424b3f227fd2cd7257cfb26a7f5ad44a6c0a470/Batteries/Data/Array/Scan.lean#L85-L101) are byte-identical across these two trees, as are the Lake configuration and manifest. Thus a difference in library build outcomes across these checkouts alone cannot establish an effect of a slice rule.

The [Lean comparison](https://github.com/leanprover/lean4/compare/7ce91483473c10498e939add51e96b26f0008bbb...10a199ed5bdc1a997d2c8f9775cda8db49d1159e) includes changes to simp handling of match equations in [#17545](https://github.com/leanprover/lean4/pull/17545) and [#17549](https://github.com/leanprover/lean4/pull/17549). The four array and list files in the [receipt](december.log) are byte-identical between the released nightly sources and the unmodified tree at `10a199ed`. The nightly and the rebuilt compiler remain distinct controls. Compare a patched build against its unmodified source build with the same Batteries checkout.

## Search for an earlier change

On 2026-12-27 UTC, the GitHub query `base:bump/v4.39.0` returned four Batteries PRs, [#2158](https://github.com/leanprover-community/batteries/pull/2158), [#2162](https://github.com/leanprover-community/batteries/pull/2162), [#2172](https://github.com/leanprover-community/batteries/pull/2172) and [#2177](https://github.com/leanprover-community/batteries/pull/2177/files). None changes the array files. The last one advances the nightly and updates one diagnostic test. A repeat of the [literal term search](prior.md#timing-and-scope-of-the-search) over the 298 Lean files under `Batteries/` and `BatteriesTest/` in the bump tree returned no hits.

Searches of PR titles, descriptions and comments in `leanprover/downstream-lean4` for `12299`, `12703`, `"Array.drop"` or `"Array.toList"` returned no hits. The Lean and Batteries searches again identified [#12703](https://github.com/leanprover/lean4/pull/12703) and [#1589](https://github.com/leanprover-community/batteries/pull/1589). One nearby result, [Lean #17283](https://github.com/leanprover/lean4/pull/17283), describes a list drop followed by a take in a filter implementation. That proposal concerns kernel reduction and explicitly leaves `Array.extract` outside its scope. These searches yielded no additional implementation of the candidate slice rules. They cannot exclude unindexed or differently worded work.

## Recheck the comparison

From this directory, run [audit_december.py](audit_december.py) with Python 3.9 or later. The first invocation checks that all twelve [archive digests](archive-check.tsv) occur in their respective build scripts. The second reads the two local Batteries archives and the four Lean source files from each tree. `BASE` refers to the directory created by [prepare.sh](../../build/prepare.sh). The last command uses the public GitHub API to check both fixed commit ranges. These options can be combined.

```sh
python3 -B audit_december.py
python3 -B audit_december.py --archives "$ARCHIVES" \
  --lean-sources "$BASE/latest/src/lean" "$BASE/source/src"
python3 -B audit_december.py --lineage
```

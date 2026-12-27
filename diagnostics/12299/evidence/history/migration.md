# What changed in the two scan proofs

The [Batteries adaptation](https://github.com/leanprover-community/batteries/commit/41fed52f6d4aedca9a491a6c407ffd5bb19b786d) for [Lean PR #12703](https://github.com/leanprover/lean4/pull/12703) contains two kinds of source changes. Deleting the duplicate declaration alone reveals two further errors in the March draft build. The scan proofs still compare a list extract with a take of a drop.

## Eight local builds

Each cell runs Lake on `Batteries.Data.Array.Lemmas` and `Batteries.Data.Array.Scan` with their dependencies. The columns are the [March 5 nightly](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-03-05) and the [draft release](https://github.com/leanprover/lean4-pr-releases/releases/tag/pr-release-12703-035baff). The table links to the original build diagnostics. The 23 Lake jobs on a successful run include dependencies.

| Checkout | Delete local theorem | Expand in both scans | 333ab1c6 | 035baff7 |
| --- | --- | --- | --- | --- |
| original | no | no | [pass](../main/hist-prbase-original/scan.log) | [duplicate declaration, line 44](../main/hist-pr-original/scan.log) |
| name | yes | no | [unknown constant, line 292](../main/hist-prbase-name/scan.log) | [grind fails, lines 91 and 99](../main/hist-pr-name/scan.log) |
| scan | no | yes | [pass](../main/hist-prbase-scan/scan.log) | [duplicate declaration, line 44](../main/hist-pr-scan/scan.log) |
| migrated | yes | yes | [unknown constant, line 294](../main/hist-prbase-migrated/scan.log) | [pass](../main/hist-pr-migrated/scan.log) |

On `035baff7`, the duplicate declaration blocks the scan module in two cells. Those cells tell us nothing about whether their scan proofs would compile alone. The name-only edit exposes distinct failures at `scanlM_extract` and `scanrM_extract`. In that log, each failing goal contains both `as.toList.extract` and `List.take`. The adapted source adds `List.extract_eq_take_drop` to both existing lists of explicit rewrites. With the adaptation, the pair of modules compiles. On `333ab1c6`, deletion removes the declaration still referenced by `getElem_scanr`. The two added lines shift this failure from line 292 to line 294.

### What is controlled

The [runner](../../build/batteries.sh) extracts [62d8b46](https://github.com/leanprover-community/batteries/commit/62d8b462f0a9e25728779c692286e4e2ff287f21) separately for each cell. The [offline check](audit_migration.py) compares the two pinned archives without unpacking them. Across 316 entries the paths, types, modes and link targets agree. Exactly three files change.

- `Lemmas.lean` drops lines 44–47, the local declaration of `Array.toList_drop` and its trailing blank line. The `name` case performs this deletion alone.
- `Scan.lean` adds one hint at each of original lines 90 and 98. The `scan` case changes this file alone. It represents **two proof edits**. The pair is tested jointly.
- `lean-toolchain` changes in the fully migrated checkout to match [f5a814e](https://github.com/leanprover-community/batteries/commit/f5a814eb5689959d7cab58b7bf8f51955bd401aa). The runner checks the reconstructed tree against this second archive with `diff -qr`. The tool directory precedes other binaries on PATH. The first two lines of each `version.txt` show the actual Lean and Lake versions, which stay fixed within each column. The third line records checkout metadata. It differs from the active binary in the intentionally crossed cells.

The comparison therefore separates two **source-file** changes for each of two compiler distributions. Only the two single-file variants differ from the original checkout by one file apiece. It cannot identify the effect of a single declaration among all 15 PR commits. It does not count possible alternative migrations. The [archived CI reports](README.md#which-versions-actually-go-together) involved two successive draft builds and different Batteries sources. The local results provide evidence for these modules without assigning a cause to historical CI.

## Offline replay

From this directory run the first command to check the retained module logs, exact toolchain commits, checkout pins, archive and source hashes, exit codes, diagnostics and target completion markers. Use the second form to verify local copies of both codeload archives, named by full commit SHA plus `.tar.gz`. The checker reads archives in memory and never runs Lean. See the [recorded check](migration.log). A stand-alone copy of the logs can be selected with `--logs PATH`, where PATH contains the eight `hist-*` directories.

```sh
python3 -B audit_migration.py
python3 -B audit_migration.py --archives "$ARCHIVES"
```

## Checking the build inputs

The [input inventory](archive-check.tsv) covers all twelve archive pins in [release.sh](../../build/release.sh), [prepare.sh](../../build/prepare.sh) and [batteries.sh](../../build/batteries.sh). All twelve local archives matched their SHA-256 digests. The cached file `lean-4.39.0-nightly-2026-12-26-linux.tar.zst`, listed as `latest.tar.zst`, also matched the digest and size in the [December 26 nightly release metadata](https://api.github.com/repos/leanprover/lean4-nightly/releases/tags/nightly-2026-12-26). Its extracted compiler reported `7ce91483`. That compiler bootstraps a separate source tree pinned to `10a199ed`. All three historical compiler archives also matched the [release metadata check](verified.log) and their extracted binaries reported the listed commits.

The source revisions in all seven Git archives came from the Git PAX commit comment, readable with `gzip -dc FILE | git get-tar-commit-id`. The unmodified Lean source file `src/Init/Data/Array/Lemmas.lean` had SHA-256 `5daa6e5f7f48d7e9a37428b846419406ff0fa1dd4eeb8d30251f2974689fa297`. The tarball has no Git checkout. Use a build directory outside other repositories to avoid importing an unrelated parent repository's Git revision. The tested Ubuntu 22.04 build used system CMake 3.22.1 for libuv and the unpacked CMake 3.31.10 wheel for Lean.

To check a complete archive mirror from this directory, use the names in the first column and set `ARCHIVES` to an absolute path. The check needs no compiler.

```sh
awk -F '\t' 'NR > 1 { print $3 "  " $1 }' archive-check.tsv |
  (cd "$ARCHIVES" && sha256sum -c -)
```

Use fresh work and log directories for each Lake invocation. Read `status.txt` for the outcome of each requested build and `version.txt` for the compiler actually used. The runner records nonzero Lake statuses so the matrix can include expected failures. Checking only the runner's shell exit code can miss a failed build. The current Batteries checkout pins `v4.38.0-rc2`, so a forced run against a Lean master build is a cross-version compatibility test.

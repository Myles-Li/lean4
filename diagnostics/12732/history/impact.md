# An upstream linter with a private import added

This is a separate case study. Its consumers are new. Keep these counts separate from the main frontend matrix and from the historical nightly comparison.

## Source survey

At [10a199ed5bdc](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e), the literal search in [survey.py](survey.py) covered 2,896 regular `.lean` files in `src/` and 5,851 in `tests/`. It excluded symlinks and the stage 0 tree. Of 33 `register_option` tokens, 28 were declaration forms in 15 files with 26 distinct name spellings. Five other tokens occurred in the macro definition, a formatter and documentation. The sole declaration in `src/` was [`linter.unusedRCasesPattern`](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/Tactic/RCases.lean#L18-L26). Its two matching setting strings were in expected diagnostics.

Checking the 31 matching `set_option` strings by hand left 22 commands on nine keys across seven files. All seven test files imported the relevant provider directly. The remaining nine strings were in documentation or expected output. Counts include intentional warnings, repeated keys and multiple contexts within one file.

| Consumer | Literal settings | Examples |
| --- | ---: | --- |
| [UserOpt](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/pkg/user_opt/UserOpt.lean) | 2 | Boolean and natural-number options with evaluation checks |
| [DeprecatedOption.Use](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/pkg/deprecated_option/DeprecatedOption/Use.lean) | 13 | Scoped settings, tactics and deprecation messages |
| [LinterSet](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/pkg/linter_set/LinterSet.lean) | 1 | A local override within a set |
| [TestAsync](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/pkg/code_quality_log/CQTest/TestAsync.lean) and [TestSync](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/pkg/code_quality_log/CQTestSync/TestSync.lean) | 4 | Disable and re-enable a linter |
| [ExtraViolations](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/lake/tests/builtin-lint/ExtraViolations.lean) and [Violations](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/lake/tests/builtin-lint-code-quality/Violations.lean) | 2 | Per-declaration suppression |

We found no unchanged instance of the reported private path in these 22 settings. The search is textual and limited to simple names. It can miss generated commands, indirect registration APIs, quoted names and namespace changes. It excludes builtin options, other repositories and usages outside `.lean` files. These counts cannot estimate incidence.

## Adaptation

We reused the [module-system test](https://github.com/leanprover/lean4/tree/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/lake/tests/builtin-lint-module). Its [Linters.lean](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/tests/lake/tests/builtin-lint-module/Linters.lean#L7-L24) registers `linter.dummyMarker` in a meta section, adds it to the environment linter options and defines a linter that checks declaration names. This package has its own provider. A different test directory happens to use the same key.

[lint_module.py](lint_module.py) checks the hashes of the original `Linters.lean`, `Main.lean`, `Clean.lean` and `lakefile.toml`. It copies the three Lean files unchanged, appends library targets to the configuration and creates a module `Bridge` with a private `import Linters`. Each new consumer has four lines. The first is `module`, followed by its import, `set_option linter.dummyMarker false` and `#check Nat`. The public route uses the original `Main` module.

The [baseline report](lint-base.json) and [corrected patch report](lint-patched.json) each cover four `lake build` runs and four fresh `lake serve` sessions with matching input hashes. The latter uses the integrated [patch](../fix/lean-12732.patch) with SHA-256 starting `f822a6d69f35` and `libleanshared.so` starting `f0232309883b`. We discarded results from an earlier build with an incorrect native return type and reran the patched side after correcting it. The table shows agreement on whether the setting is accepted. An unknown-option diagnostic is on line 3 in every rejecting run.

| Consumer import | Lake, both versions | Baseline server | Patched server |
| --- | --- | --- | --- |
| `import Bridge` | Unknown option | Accepted | Unknown option |
| `meta import Bridge` | Accepted | Accepted | Accepted |
| `import Linters` | Accepted | Accepted | Accepted |
| `import Main` | Accepted | Accepted | Accepted |

The frontends agreed for 3/4 files on the baseline and 4/4 with the candidate. The sole changed outcome was the server diagnostic for the private route. All 16 runs reached the final `Nat : Type` message.

On both versions the unchanged `Clean` target passed `lake lint --builtin-only`. The original `Main` target correctly failed that check, reporting the public marker and both unused variables while leaving the private marker unreported. Those two lint checks exercise the existing linter separately from the new settings. The four consumers measure option acceptance only.

## Replay

Use a pristine checkout of the pinned Lean commit for `SOURCE`, a Linux Python 3 environment, the sibling [server client](../server/lsp.py), and separate built toolchains. Set `BASE` and `PATCHED` to the installation prefixes containing `bin/lean` and `bin/lake`. Run from the directory containing `history`. Use fresh output paths. No network access is needed. The recorded runs use CPUs 22–23 and two Lean threads. Adjust the CPU mask for the local machine.

```sh
python3 -B history/survey.py "$SOURCE"
taskset -c 22-23 python3 -B history/lint_module.py --source "$SOURCE" --bin "$BASE/bin" --out base-lint.json
taskset -c 22-23 python3 -B history/lint_module.py --source "$SOURCE" --bin "$PATCHED/bin" --patch fix/lean-12732.patch --out patched-lint.json
python3 -B history/verify_lint.py base-lint.json patched-lint.json --patch fix/lean-12732.patch
```

The recorded results can also be checked offline.

```sh
python3 -B history/verify_lint.py history/lint-base.json history/lint-patched.json --patch fix/lean-12732.patch
```

The checker verifies final progress, diagnostic locations, worker identity, the end marker and both linter controls. It checks that the supplied patch matches the candidate report and that the two installations differ in the shared library and option and initializer interfaces. These hashes identify the observed inputs. Rebuilding from documented sources is necessary to establish how a binary was produced.

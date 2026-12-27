# Final upstream check

After replaying the [linter case](impact.md) with the corrected candidate, we rechecked `master` and [#12732](https://github.com/leanprover/lean4/issues/12732) on 2026-12-27 at 16:26 UTC. The commit was still [10a199ed5bdc](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e). The issue remained open with labels `bug` and `P-high` and zero comments.

## Detailed search

The wider read-only check below ran on 2026-12-27 at 16:10–16:11 UTC, before the native return type was corrected. The later check covered only the master revision and the issue status.

* The GitHub commit lookup for `master` and a separate [Git reference query](https://api.github.com/repos/leanprover/lean4/git/ref/heads/master) both returned [10a199ed5bdc1a997d2c8f9775cda8db49d1159e](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e). This is the baseline used here. The API reference is live and can move.
* [#12732](https://github.com/leanprover/lean4/issues/12732) was open with labels `bug` and `P-high`. The [comments](https://api.github.com/repos/leanprover/lean4/issues/12732/comments) list was empty. The [timeline](https://api.github.com/repos/leanprover/lean4/issues/12732/timeline?per_page=100) had two label events, on February 28 and March 23 respectively, and no cross-reference to a fix.

| Related upstream item | State at check | Difference or interaction |
| --- | --- | --- |
| [#14326](https://github.com/leanprover/lean4/pull/14326) | Open, head `332cddd1287f` | Changes which shared objects run eager initializers. Only the two CI comments were visible. |
| [#14359](https://github.com/leanprover/lean4/issues/14359) and [#15158](https://github.com/leanprover/lean4/pull/15158) | Both open, PR head `3b07cd826566` | Concern native meta code accessing runtime data. Adding a call to the same module's runtime initializer would change which registrations a build can see. |
| [#17464](https://github.com/leanprover/lean4/pull/17464) and [#17465](https://github.com/leanprover/lean4/pull/17465) | First merged, second open at `6021d9a65b5f` | Header reuse when only source positions change. The open proposal changes where the compatibility decision occurs. |
| [#13613](https://github.com/leanprover/lean4/pull/13613) | Merged | Controls attribute availability. Transferring its declaration-data check to option keys would reject a tested setting accepted via `meta import`. |
| [#1783](https://github.com/leanprover/lean4/pull/1783) and [#13893](https://github.com/leanprover/lean4/pull/13893) | Both merged | Establish hover fallback and option-controlled environment linters respectively. Both behaviors predate these experiments. |
| [#16492](https://github.com/leanprover/lean4/pull/16492) | Closed without merging | A reproducer for repeated initialization of an already loaded module during bootstrapping. The private-import example requires neither duplicate keys nor a bootstrap build. |

We repeated searches of `leanprover/lean4` across issue and PR states and commit messages. The PR searches included `12732 in:title,body,comments`, `"set_option" "server" "import" in:title,body,comments`, `"register_option" "server" in:title,body,comments`, `"Unknown option" "import" in:title,body,comments`, `"private import" "option"`, `"getConfigurableOptionDecls"` and `"optionDeclsRef"`. We also searched the broader `"set_option" "server"` and `"register_option"` terms. We checked issues with the number and the three-term frontend query, and commits with the number, the two-term frontend query and the two registry names. Each refreshed query returned at most the top 10–15 results requested. GitHub indexing, wording and sample limits can hide related changes.

No reviewed result supplied a ready fix for this issue. This is a bounded search result. The original report and prior work already identify much of the mechanism. The contribution here is the [version comparison](window.md), explicit [native and registration boundaries](native.md), [adapted upstream linter](impact.md) and checks of a candidate with stated limitations. None establishes a universal equivalence between initialization in a language server and a build.

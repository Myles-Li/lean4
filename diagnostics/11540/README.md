# Functional induction over mutual inductives

In [Lean issue #11540](https://github.com/leanprover/lean4/issues/11540), a conversion from a length-indexed collection to a list is structurally recursive on the collection. Merely moving its type above the element type makes the length proof work on stock Lean. We traced the change to a mismatch between the selected recursor and the arguments used to infer its branches.

**Try it without a patch.** In `diagnostics/11540`, run `lean -j1 Minimal.lean` on unmodified Lean. With Tree first, `#check Forest.width.induct` fails with `does not have 2 parameters`. Move the Forest declaration above Tree and rerun the same command. The induction principle now prints successfully. In the original example, adding `termination_by structural n` after the equations also works on the reporter’s nightly, the December 26 nightly and pinned master. That choice changes the recursive definition and can affect definitional equality. A direct recursive proof is available if the definition must stay unchanged.

**For maintainers.** [The one-line diff](minimal.patch) fixes the reported failure. [The alternative diff](extended.patch) includes it and fixes an earlier argument split for auxiliary-first nested recursion. Each applies independently to [master 10a199ed](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e). This branch keeps both experimental diffs as files and leaves the compiler sources unchanged. The two silent regression files are [issue11540.lean](issue11540.lean) and [issue11540Nested.lean](issue11540Nested.lean). The second requires the extended version. No change to kernel code, error handling or tactic availability is proposed.

## Checks

[Reproduction instructions](Reproduce.md) cover the nightly, master artifact, earlier versions and one-command driver build. From this directory run

```sh
bash run.sh "$LEAN_SYSROOT" "$NEW_OUTPUT" "$LEAN_SOURCE"
```

The third argument enables the upstream test set and can be omitted. [prepare.py](prepare.py) retrieves the original example from GitHub on first use unless a matching local copy is supplied. It generates the standalone files `Workaround.lean` and `Direct.lean` along with the proof inputs. See [the analysis](Mechanism.md), [historical evidence](Upstream.md) and [attribution](Attribution.md).

Each modern comparison uses 45 local inputs and [24 upstream tests](tests.txt) in fresh processes. Stock means the official executable or the natively rebuilt original module. On the December 26 nightly and pinned master, the two stock programs have identical exit codes and byte-for-byte identical stdout and stderr for each input. The nightly used in the original report was checked separately on 25 inputs.

| Implementation | Exit 0 | Exit 1 | What still fails |
|---|---:|---:|---|
| Official or rebuilt stock | 46 | 23 | 13 resolved by the one-line change, 4 more by the extension, 6 controls |
| One-line change | 59 | 10 | 4 nested cases, 6 controls |
| Extended change | 63 | 6 | 6 controls |

Counts refer to inputs per implementation and per modern toolchain. Some probe several declarations, and some deliberately repeat a proof under changed conditions. All 24 upstream inputs exit zero and retain their diagnostics. Existing linter output in four files remains visible. These are local native comparisons using a rebuilt FunInd module linked into a small driver with the pinned release libraries. They exclude a full compiler rebuild, the rest of CI and performance measurement.

Stock Lean fails during principle generation on 20 inputs. After the extended change, 17 of those exit successfully. The other three reach the intended proof errors in the unfinished example, false length statement and swapped induction hypotheses (IHs). Together with three further negative controls, these account for the six remaining nonzero exits. The unmodified report ends immediately after induction and now leaves two goals. A weaker solution with the premise `n = 0` fails against the same [fixed claim](Claim.inc). A false length statement fails in the cons branch, swapped IHs fail at both joins, the tactic still rejects a mutually recursive function, and a bad equality still fails before a valid declaration. Failed elaborations may print recovery placeholders. None count as proofs.

## What Lean checked

For all `n : Nat`, `s : Unit` and `args : ConArgs n s`, the length of `ConArgs.toList args` equals `n`. The proofs handle both constructors and use only reflexivity and `congrArg Nat.succ` on the tail IH. The two tactic modes are run independently in the matrix. In the joint replay file they produce two named theorems, each assigned to the same claim.

| Exported module | Main statements | Axioms in selected closure | Declarations checked externally |
|---|---|---|---:|
| Both | `accepted`, `acceptedPlain` and both generated principles | None | 63 |
| [Pair](MutualIH.lean) | Mutual copy identities and count/fill lengths | `propext` | 93 |
| [Forks](Third.lean) | Two proofs of length with a binary join | `propext` | 88 |
| [Nested](NestedExtraIH.lean) | Both three-function copy identities | None | 80 |

The axiom column covers each exported closure as a whole. Within Pair, only the two count/fill theorems use `propext`. Both copy identities are axiom-free. The official kernel, con-leche and con-ron accepted each export. The latter two share design ancestry. The first three exports match byte for byte across both candidate drivers within each distribution. Only the extended change can generate the fourth. This validates selected proof terms. It does not establish correctness for all possible recursive definitions.

## Scope and reuse

OpenAI Codex generated and tested these materials, with separate AI cross-checks. The code and results have had no human technical review. [Original code and fragments](MIT-LICENSE) use MIT where rights are held, original prose uses [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and upstream changes retain [Apache 2.0](Lean-LICENSE). The issue example and other third-party materials remain separate. See [sources and exceptions](Attribution.md).

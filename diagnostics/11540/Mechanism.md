# Which recursor supplies the branch types?

## The failure before any tactic

[sgraf812's report](https://github.com/leanprover/lean4/issues/11540) defines two families in one inductive block. The function visits only the tail of `ConArgs`. The data types are mutual. The function is self-recursive. [Minimal.lean](Minimal.lean) asks for just one generated constant, omitting the length theorem, the tactic and simplification. [Reverse.lean](Reverse.lean) reverses the arity gap. Both reproduce failures on unpatched master.

Here is the full twelve-case experiment on each of the original nightly, December 26 nightly and pinned master. Keep `ConArgs` at two indices. Prepend zero, one or two Nat indices to `Term` before Unit and use zero at each new position. Each cell represents **two fresh processes**, default unfolding and `set_option tactic.fun_induction.unfolding false in`. The proof uses reflexivity and the actual tail IH via `congrArg Nat.succ`. The verdicts coincide across modes and stock versions.

| Type declared first | Term has 1 index | Term has 2 indices | Term has 3 indices |
|---|---|---|---|
| Term | Too few remaining arguments | Pass | First branch has too few parameters |
| ConArgs | Pass | Pass | Pass |

The two candidates each pass all twelve on the two builds where they were tested. A Bool in place of the extra Nat at equal arity also passes on stock. In isolation, agreement of index counts does not establish that the selected recursor is correct.

## Why order matters

In [deriveInductionStructural](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Meta/Tactic/FunInd.lean#L1197-L1385), Lean opens the body for the first function in its internal group. It recognizes the actual `.brecOn` constant, removes projections and separates the arguments. A [generated recursor](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Meta/Constructions/BRecOn.lean#L229-L285) takes fixed parameters, one motive per type former, that member's indices and major argument, then one functional per type former. A functional describes how to handle a value given recursive results for its subterms. Further function arguments can follow the application.

The common prefix suffices to infer the motive types at line 1276. At line 1335 the code also applies the targets. There the recursor has to match **the first function's decreasing argument**. The first zero of [group.brecOn](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/PreDefinition/Structural/IndGroupInfo.lean#L43-L83) sets the motive universe to Prop. The second selects a type former. A hard-coded zero always picks the group's first member.

* With Term first and one index, the actual three targets consume both Term targets and the first functional. [arrowDomainsN](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Meta/InferType.lean#L625-L639) can only find one of the two required domains.
* With three indices, one Term target remains. The next two domains begin with the major argument. The code treats this as a branch with no binders, where at least four were expected.
* With equal counts, [inferAppType](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Meta/InferType.lean#L106-L116) consumes binders without separately checking each supplied argument. The shared branch types line up in these tests. This temporary query does not become the proof term. Final applications already select the individual recursors using `positions`. The observations establish an elaboration failure. They give no evidence of kernel unsoundness.

[The narrow change](minimal.patch) reads `recArgInfos[0]!.indIdx` at that one application. [Structural recursion](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/PreDefinition/Structural/BRecOn.lean#L267-L304) uses that index to form the original call. [FindRecArg](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/PreDefinition/Structural/FindRecArg.lean#L186-L224) also maps nested arguments to auxiliary slots. Internal function order can differ from textual order.

[Third.lean](Third.lean) has index counts 0, 2, 1 and recurses on the third type. Joining two children needs both IHs. Swapping those IHs is rejected. [SecondSlot.lean](SecondSlot.lean) models a hard-coded second slot in the actual Lean metadata query. It gets branch arities 0, 2, 4 instead of 2, 4, 3. This check simulates the query without building another compiler. [MutualIH.lean](MutualIH.lean) applies two mutual principles directly, including two functions packed at one slot with different result types. The tactic's rejection of a genuinely mutually recursive function remains a separate negative control.

## An earlier failure for nested types

The narrow fix leaves [an auxiliary-first example](issue11540Nested.lean) broken. The body uses `T.brecOn_1`, while `mkRecName indName` describes the main `T.rec`. For a one-index T and an unindexed list the stock splitter demands one argument too many. For an unindexed T and an indexed vector it mistakes a functional for an extra argument. Switching just the function order makes both examples pass. Both orders of the equal-arity control pass.

[The extended alternative](extended.patch) also reads the arity of the actual, unapplied recursor constant. The type is explicitly quantified over parameters, motives, targets and functionals. It ends in an application of the motive. Thus the last `numMotives` binders of that constant delimit the functionals, even if the application returns a function. The existing variable checks and errors stay in place. This relies on the generated telescope shape. The change adds one type lookup and a binder scan. No performance measurement was made.

[NestedExtraIH.lean](NestedExtraIH.lean) exercises two auxiliary types, a varying accumulator, polymorphism and the third recursor `T.brecOn_2`. The two full copy identities need the IHs at different types. The extended version was checked on these examples. No general correctness theorem about all recursors is claimed.

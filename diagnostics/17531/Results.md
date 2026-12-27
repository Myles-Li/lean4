# Why `rw? at h` can suggest the wrong rewrite

The validator checks the main target against the expected new type of `h`. This can suppress a usable edit. It can also endorse an edit that rewrites `h` to the wrong type. The kernel continues to check the proof that actually runs.

## Change one thing

Run [Flip](cases/Flip.lean) with stock Lean on either December nightly.

```lean
example (P Q : Prop) (e : P = Q) (h : P) : Q ∧ Q := by
  rw? at h
  guard_hyp h : Q
  exact ⟨h, h⟩
```

Change the target to `Q` and the last line to `exact h`. The first example gets the failed-tactic message and the second gets `Try this`. Both pass `guard_hyp`. Only the target differs at the point of search. This case has one relevant rule, no overloaded arithmetic, no shadowing and no Mathlib.

The [arithmetic control](cases/Matrix.lean) avoids a trap in the original [`a + 0` example](cases/Reported.lean). For a variable `a`, `0 + a` does not reduce to `a` by definitional equality. The [negative proof](cases/Without.lean) fails at `exact h.2` without the rewrite. The four manual rewrites all work.

| Target after introducing `h : P ∧ 0 + a = b` | Stock `Nat.zero_add` | Candidate | Manual continuation |
|---|---|---|---|
| `True` | Failed message | Suggestion | `trivial` |
| `P ∧ a = b` | Suggestion | Suggestion | `exact h` |
| `a = b` | Failed message | Suggestion | `exact h.2` |
| `b = a` | Failed message | Suggestion | `exact h.2.symm` |

The table selects one specific candidate in each search. It makes no claim about the other search results.

### Even two identical displays can disagree

* [Metadata](cases/Metadata.lean) inserts `have n := 0` in the second proof. Both the target and hypothesis still print as `Q`. The target now carries `noImplicitLambda`. The two internal comparisons are false for the target and true for the local. The stock suggestion disappears. Manual `rw` reproduces the same comparison.
* [Bounds](mathlib/Bounds.lean) tests the actual [`mem_upperBounds` theorem](https://github.com/leanprover-community/mathlib4/blob/59eeb892afd065d2c2235b764388c2ea2f47e00b/Mathlib/Order/Bounds/Basic.lean#L35-L39) on v4.38.0-rc1. The ordinary target uses `Real.instLE`. The rewrite uses `@Preorder.toLE ℝ Real.instPreorder`. Replacing just the target's instance with the projection restores the stock suggestion. The candidate offers both. Structural guards, a definitional-equality guard and a fully explicit trace separate the expressions. Both proofs finish with `exact h`. The two imported Mathlib modules suffice. [Projection](cases/Projection.lean) isolates the same effect on `Nat` without Mathlib.
* [HeadBeta](cases/HeadBeta.lean) goes the other way. The preview can legitimately display `(fun y => Q y) x` while the new local contains `Q x`. A strict comparison to the unreduced preview alone missed both test cases in a previous candidate. Lean [introduces the local](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Meta/Tactic/Assert.lean#L76-L88) with [head beta reduction](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Meta/Tactic/Intro.lean#L47-L52). The candidate accepts either form explicitly.

## A false positive on stock Lean

In [Collision](cases/Collision.lean) a second `rule` shadows a local equation `box a = b`. When names are exposed, the equation can be written as `rule_1`. A global theorem already has that spelling and rewrites `box a` to `a`. The main target is `P b`.

| Input | Observed effect |
|---|---|
| Stock `rw? at h` | Applies the local rule internally. The first edit says `rw [rule_1] at h` and advertises `P b`. The proof finishes. |
| [Paste that text](cases/Pasted.lean) | The global rule yields `h : P a`. The proof fails at `rule h`. |
| [Expose the local first](cases/Exposed.lean) | `(expose_names; rw [rule_1] at h)` yields `P b`. The proof finishes. |
| Candidate `rw? at h` | Offers the exposed local with `P b` and explicitly qualified global with `P a`. |

[Pending](cases/Pending.lean) makes the similarly named global leave a [`False` obligation](cases/PendingPasted.lean) even though the predicted type of `h` is correct. The [exposed version](cases/PendingExposed.lean) succeeds. Validation must also account for remaining goals. These examples matter to an editor or an automated prover that replaces a search command with the suggested text. They do not demonstrate an unsound proof.

## Where the check goes wrong

1. [`Elab/Tactic/Rewrites.lean`](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/Tactic/Rewrites.lean#L45-L57) searches on the selected declaration. Each result supplies a saved state, the original local variable and `r.result.eNew`, the proposed new type of that local.
2. [`addRewriteSuggestion`](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Meta/Tactic/TryThis.lean#L404-L441) generates syntax under exposed names. [Validation](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Meta/Tactic/TryThis.lean#L190-L204) tries the plain tactic first and an `expose_names` prefix second.
3. In the stock [replay check](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Meta/Tactic/TryThis.lean#L155-L166), the tactic must elaborate without recovery. For this path there must then be a main goal, and its instantiated type must equal the instantiated expected expression under Lean's `Expr` comparison. Differences in metadata and instance arguments matter. Definitional equality alone does not suffice. Neither attempt checks the rewritten local. The message can therefore also mean a comparison failed after successful execution.
4. After reporting suggestions, the search tactic independently applies its first search result to the local with `replaceLocalDecl`. That explains why the proof may pass despite the failure message and why pasting a suggested edit can change the outcome.

## Candidate and checks

[TryThis.patch](TryThis.patch) changes one module. It keeps `isValidTactic`'s public signature, saved-state restoration and the generic target comparison. The specialized replay runs only with a saved state, a location and a known new type. The patch adds an import of `Lean.Elab.Tactic.ElabTerm` for `getFVarId`.

* Focus on the first goal. Resolve the location and check it against the intended original local. Run the proposed `rw` with error recovery and error-to-sorry conversion disabled. [Macro](cases/Macro.lean) makes the proposed text run `skip`. A prototype that only replayed `rewrite` accepted it.
* When no goals remain, [`rw`'s final reducible reflexivity check](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Init/Tactics.lean#L636-L641) can remove the context needed for inspection. Restore the pre-replay state and run the `rewrite` component of the recognized standard expansion. Do this also for multiple rules. [MultiRuleClose](cases/MultiRuleClose.lean) shows why a lone side goal carrying the intermediate `P b` cannot certify the final `P c`. A previous prototype misclassified it.
* Require exactly one remaining goal at inspection. Resolve the same local syntax again and require a changed variable id. [Replacement](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Meta/Tactic/Replace.lean#L76-L100) may leave the old declaration in the context when something depends on it. Compare the accessible successor's instantiated type with the expected type using `actual == expected || actual == expected.headBeta`. This is a test on expressions. It does not track an introduction event.
* Retry under `expose_names` if necessary. Preserve failure reporting when both checks fail. The search algorithm and its state transition are unchanged.

[Regression](cases/Regression.lean) catches the missing text. [Expected](cases/Expected.lean) covers an existential goal, shadowing and a dependent local. [ApiExpected](cases/ApiExpected.lean) gives the API an incorrect expected type already present as the target or another declaration, tests the sibling-goal trap, and includes a genuinely inapplicable rule. [HiddenLocation](cases/HiddenLocation.lean) selects an older shadowed `h` by id. [EditProbe](cases/EditProbe.lean) reads `TryThisInfo.edit`, checks exactly one replacement, its LSP range, text and absent snippet, then reparses and executes it in the restored proof state. Two controls work in stock Lean. The third gets zero edits in stock Lean and one working edit with the candidate. This checks produced edits in Lean, without exercising an editor or a running language server.

## Recorded evidence

| Stock distribution | `Flip` | `Nat.zero_add` across four targets | Suggestions among 20 in `Reported` |
|---|---|---|---|
| [4.19.0](records/history/4.19.0.json) | ++ | ++++ | 20 |
| [4.20.0-rc1](records/history/4.20.0-rc1.json) | −+ | −+−− | 0 |
| [4.37.0-rc2](records/history/4.37.0-rc2.json) | −+ | −+−− | 0 |
| [4.38.0-rc1](records/history/4.38.0-rc1.json) | −+ | −+−− | 0 |
| [December 26](records/run26.jsonl) and [December 27](records/run27.jsonl) nightlies | −+ | −+−− | 0 |
| Candidate on both nightlies | ++ | ++++ | 13 |

A plus means `Try this`. A minus means the failed-tactic information message. None of these marks is the exit status of the proof. The old 20/20 count says nothing about whether the 20 suggestions were valid. The [history review](Upstream.md) explains why validation was introduced.

**What happened to all 20?** On each nightly [collect.py](collect.py) also constructs `Paste20` by inserting each displayed tactic in its own copy of the renamed core example. It records the state before `trivial`. The three executables agree on that input. Candidate positions are one-based and apply only to this pinned example.

| Positions | Preview and replay |
|---|---|
| 1–6 and 9–15 | All 13 accepted suggestions, including `Nat.add_zero`, yield the displayed `h` and leave `True`. |
| 7–8 | Both rejected texts execute. The preview uses `Nat.zero` where the replay shows `0`. This is a remaining conservative rejection. |
| 16–20 | Each rejected text leaves two `Nat` goals. The five expected errors are verified by position and kind. |

On v4.38.0-rc1 the [separate nine-input run](records/rc.jsonl) checks the same 13/20 suggestion pattern and the real Mathlib pair. The 20-way paste experiment was run on the nightlies.

**Controls and repeatability.** Each nightly suite has 25 local files, six pinned upstream tests and the generated paste test. The official executable and unmodified relink agree on all 32 diagnostics and statuses. Each has 23 successful inputs and nine expected failures. The candidate has 27 successful inputs and five expected failures. The four changes in status are `Regression`, `Expected`, `ApiExpected` and `EditProbe`. The five remaining failures are `Missing`, `Without`, `Pasted`, `PendingPasted` and `Paste20`. All six upstream outputs and both target-only cases are unchanged. A second AI agent unpacked the frozen scripts, rebuilt both drivers in a fresh directory, and [repeated all 96 invocations](records/repeat.jsonl) on the same December 27 distribution. All recorded fields except elapsed seconds matched, including driver hashes.

**Cost.** Linux x86-64, one Lean thread, sequential fresh processes. The sums of per-input wall times include startup, imports and JSON output. They exclude builds and downloads. One December 26 suite took 33.69 s with the unmodified relink and 33.14 s with the candidate. The two December 27 suites measured 31.71 and 32.53 s for the unmodified relink, 31.99 and 32.71 s for the candidate. In those two pairs the candidate took 0.28 and 0.18 s longer, less than the run-to-run variation. This small shared-machine sample cannot establish a performance effect. Extra resolution, state handling and occasional repeated rewriting add work. A large project and interactive latency were not measured.

## Remaining limits

* The production hypothesis path supplies **one rule**. [MultiRule](cases/MultiRule.lean) and [Reintro](cases/Reintro.lean) call the more general API directly. In the latter, moving `c` after `h` causes the first replacement to reintroduce later variables with fresh ids. The final `P c` works manually, but comparison to the saved expression can fail. The candidate rejects both that valid result and the invalid intermediate `P b`. It does not transport arbitrary expressions through a sequence of local substitutions.
* [AutoClose](cases/AutoClose.lean) checks a reflexive goal with and without a sibling. A pasted `rw` can finish a goal that the search command leaves open. A trailing `rfl` may then be redundant. The patch validates the single edit, without checking its entire continuation.
* Requiring one goal at inspection is conservative for third-party callers that intend to leave premises. Nonstandard macros, changes to the shape of the `rw` expansion, and custom tactics that manufacture local declarations merit separate review. The identity check assumes ordinary replacement behavior. Expression equality does not establish that the same proof term was chosen.
* This is a compiled experiment on Lean's elaborator. Lean type-checked the positive examples and produced the recorded errors for the negative controls. There is no general correctness proof, full source bootstrap, complete Lean or Mathlib suite, or human review. The [minimal test](Regression.patch) stands alone even if maintainers prefer a different implementation.

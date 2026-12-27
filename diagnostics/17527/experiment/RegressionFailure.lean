import Lean

/-!
Intentional failures for Lean #17527. Run with `lean -j1 --json RegressionFailure.lean`.
Compare complete diagnostics with the same input path under both builds.
Only the direct single-goal proof has the homogeneous chain targeted by the experiment.
-/

open Lean Meta

namespace Recovery17527

set_option Elab.async false
set_option pp.proofs true

theorem single : Nat → Nat → Nat → True := by
  repeat intro
  fail "single"
  trace "unreachable after single failure"
  exact True.intro
#print single

theorem branch : Nat → Nat → True ∧ True := by
  repeat intro
  constructor
  fail "branch"
  trace "unreachable after branch failure"
  all_goals exact True.intro
#print branch

-- Local recovery handles each goal. This exercises a different tactic path.
theorem localBranch : Nat → Nat → True ∧ True := by
  repeat intro
  constructor
  all_goals fail "local"
  trace "unreachable after local failure"
  all_goals exact True.intro
#print localBranch

-- A solved branch must remain solved when the other branch fails.
theorem partialBranch : (Nat → True) ∧ (Nat → True) := by
  constructor
  · intro
    exact True.intro
  · intro
    fail "partial"
#print partialBranch

-- This successful proof is elaborated after the failures.
theorem recovered : Nat → Nat → True := by
  repeat intro
  first | fail "caught" | exact True.intro

run_meta do
  for name in [``single, ``branch, ``localBranch, ``partialBranch, ``recovered] do
    let .thmInfo info ← getConstInfo name | throwError "missing theorem {name}"
    if info.value.hasExprMVar then throwError "leaked an open hole in {name}"
    unless info.value.hasSorry == (name != ``recovered) do
      throwError "unexpected recovery state in {name}"

#print axioms recovered
end Recovery17527

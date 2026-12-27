import Lean
open Lean Elab Tactic

-- Compare internal expressions after the same rewrite. Pretty printing hides metadata.
elab "compare_types " h:ident " with " q:ident : tactic => withMainContext do
  let target ← instantiateMVars (← (← getMainGoal).getType)
  let hyp ← instantiateMVars (← (← getFVarId h).getType)
  let prop := mkFVar (← getFVarId q)
  logInfo m!"goal {target}, hypothesis {hyp}, expected {prop}"
  logInfo m!"goal == expected: {target == prop}, hypothesis == expected: {hyp == prop}"
  if let .mdata md body := target then
    logInfo m!"goal metadata {repr md}, body == expected: {body == prop}"

example (P Q : Prop) (e : P = Q) (h : P) : Q := by
  rw? at h
  compare_types h with Q
  exact h

example (P Q : Prop) (e : P = Q) (h : P) : Q := by
  have n := 0
  rw? at h
  compare_types h with Q
  exact h

example (P Q : Prop) (e : P = Q) (h : P) : Q := by
  have n := 0
  rw [e] at h
  compare_types h with Q
  exact h

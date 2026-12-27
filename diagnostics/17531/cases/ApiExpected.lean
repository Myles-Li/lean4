import Lean
open Lean Elab Tactic

set_option linter.unusedVariables false

-- A successful rewrite changes h to P b. The claimed P c is both the target
-- and the type of a different local. It must be rejected.
/--
info: found an applicable rewrite lemma, but the corresponding tactic failed:
  (expose_names; rw [e] at h)
  -- P c

It may be possible to correct this proof by adding type annotations, explicitly specifying implicit arguments, or eliminating unnecessary function abstractions.
-/
#guard_msgs in
example {α : Type} (P : α → Prop) (a b c : α) (e : a = b) (h : P a) (decoy : P c) : P c := by
  run_tac withMainContext do
    let some e := (← getLCtx).findFromUserName? `e | failure
    let some h := (← getLCtx).findFromUserName? `h | failure
    Lean.Meta.Tactic.TryThis.addRewriteSuggestion (← getRef) [(e.toExpr, false)]
      (type? := .some (← getMainTarget)) (loc? := some h.toExpr)
      (checkState? := some (← saveState))
  guard_hyp h : P a
  exact decoy

-- A successful rewrite changes h to P b. The claimed P c is in
-- a different local. A later successful rfl must not hide a mismatch.
/--
info: found an applicable rewrite lemma, but the corresponding tactic failed:
  (expose_names; rw [e] at h)
  -- P c

It may be possible to correct this proof by adding type annotations, explicitly specifying implicit arguments, or eliminating unnecessary function abstractions.
-/
#guard_msgs in
example {α : Type} (P : α → Prop) (a b c : α) (e : a = b) (h : P a) (decoy : P c) : a = a ∧ P c := by
  constructor
  run_tac withMainContext do
    let some e := (← getLCtx).findFromUserName? `e | failure
    let some h := (← getLCtx).findFromUserName? `h | failure
    let some d := (← getLCtx).findFromUserName? `decoy | failure
    Lean.Meta.Tactic.TryThis.addRewriteSuggestion (← getRef) [(e.toExpr, false)]
      (type? := .some d.type) (loc? := some h.toExpr)
      (checkState? := some (← saveState))
  guard_hyp h : P a
  rfl
  exact decoy

-- Even when the expected type already occurs, this rewrite does not apply.
/--
info: found an applicable rewrite lemma, but the corresponding tactic failed:
  (expose_names; rw [e] at h)
  -- P c

It may be possible to correct this proof by adding type annotations, explicitly specifying implicit arguments, or eliminating unnecessary function abstractions.
-/
#guard_msgs in
example {α : Type} (P : α → Prop) (a b c : α) (e : a = b) (h : P c) (decoy : P c) : P c := by
  run_tac withMainContext do
    let some e := (← getLCtx).findFromUserName? `e | failure
    let some h := (← getLCtx).findFromUserName? `h | failure
    Lean.Meta.Tactic.TryThis.addRewriteSuggestion (← getRef) [(e.toExpr, false)]
      (type? := .some (← getMainTarget)) (loc? := some h.toExpr)
      (checkState? := some (← saveState))
  guard_hyp h : P c
  exact decoy

import Lean
open Lean Elab Tactic

set_option linter.unusedVariables false

-- The first rule changes h to P b. The second changes it to P c and
-- creates a side goal whose own h still has type P b. Because rw closes
-- the reflexive main goal, the side goal is the only goal after replay.
-- Claiming P b should fail validation even though that goal has a fresh h.
example {α : Type} (P : α → Prop) (a b c : α) (e : a = b) (f : False → b = c)
    (h : P a) (mid : P b) : a = a := by
  run_tac withMainContext do
    let ctx ← getLCtx
    let some e := ctx.findFromUserName? `e | failure
    let some f := ctx.findFromUserName? `f | failure
    let some h := ctx.findFromUserName? `h | failure
    let some mid := ctx.findFromUserName? `mid | failure
    Lean.Meta.Tactic.TryThis.addRewriteSuggestion (← getRef) [(e.toExpr, false), (f.toExpr, false)]
      (type? := .some mid.type) (loc? := some h.toExpr)
      (checkState? := some (← saveState))
  guard_hyp h : P a
  rfl

-- Check the two contexts independently, before and after the final rfl.
-- Supplying the premise here only lets us finish the control proof.
example {α : Type} (P : α → Prop) (a b c : α) (e : a = b) (f : False → b = c)
    (h : P a) (w : False) : a = a := by
  rewrite [e, f] at h
  guard_hyp h : P c
  guard_target = a = a
  rfl
  guard_target = False
  guard_hyp h : P b
  exact w
